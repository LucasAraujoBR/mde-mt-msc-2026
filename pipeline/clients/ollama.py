from __future__ import annotations

import base64
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import ProxyHandler, Request, build_opener

from pipeline.text_checks import is_loop
from pipeline.types import ModelResponse

LOOP_REPEAT_PENALTY = 1.15


class LengthStopError(ValueError):
    """Generation stopped by length; keeps the partial output for inspection."""

    def __init__(self, message: str, partial: str, cause: str,
                 input_tokens: int | None, output_tokens: int | None) -> None:
        super().__init__(message)
        self.partial = partial
        self.cause = cause
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


class OllamaClient:
    def __init__(self, base_url: str, timeout_s: int = 1800, readiness_timeout_s: int = 600,
                 context_size: int | None = None, num_predict: int = 2048,
                 repeat_penalty: float | None = None) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme != "http" or not parsed.hostname:
            raise ValueError("OLLAMA_URL deve ser um endereço HTTP acessível pela pipeline.")
        if parsed.hostname not in {"ollama", "localhost", "127.0.0.1"}:
            raise ValueError("OLLAMA_URL deve apontar ao serviço local do Compose ou ao localhost.")
        self.base_url = base_url.rstrip("/")
        self._opener = build_opener(ProxyHandler({}))
        self.timeout_s = timeout_s
        self.readiness_timeout_s = readiness_timeout_s
        self.context_size = context_size or int(os.getenv("OLLAMA_NUM_CTX", "8192"))
        if self.context_size < 1024:
            raise ValueError("OLLAMA_NUM_CTX precisa ser pelo menos 1024.")
        self.num_predict = num_predict
        self.repeat_penalty = repeat_penalty

    def _request(self, endpoint: str, payload: dict | None = None, timeout_s: int | None = None) -> dict:
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(
            self.base_url + endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST" if body is not None else "GET",
        )
        try:
            with self._opener.open(request, timeout=timeout_s or self.timeout_s) as response:
                return json.load(response)
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(f"Ollama HTTP {error.code} em {endpoint}: {detail}") from error
        except URLError as error:
            raise ConnectionError(f"Ollama indisponível em {self.base_url}: {error.reason}") from error

    def wait_until_ready(self) -> None:
        deadline = time.monotonic() + self.readiness_timeout_s
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                self._request("/api/version", timeout_s=10)
                return
            except (ConnectionError, RuntimeError) as error:
                last_error = error
                time.sleep(2)
        raise TimeoutError(f"Ollama não ficou disponível em {self.readiness_timeout_s}s: {last_error}")

    def _models(self) -> list[dict]:
        return self._request("/api/tags").get("models", [])

    def ensure_model(self, model: str) -> str:
        self.wait_until_ready()
        models = self._models()
        installed = next((item for item in models
                          if item.get("name") == model or item.get("model") == model), None)
        if installed is None:
            self._request("/api/pull", {"name": model, "stream": False}, timeout_s=7200)
            models = self._models()
            installed = next((item for item in models
                              if item.get("name") == model or item.get("model") == model), None)
        if installed is None:
            raise FileNotFoundError(f"Ollama não disponibilizou o modelo após o pull: {model}")
        digest = installed.get("digest")
        if not digest:
            raise ValueError(f"Ollama não informou digest para o modelo {model}.")
        return str(digest)

    def chat_text(self, model: str, prompt: str, schema: dict | None = None) -> ModelResponse:
        return self._chat(model=model, content=prompt, image_bytes=None, schema=schema)

    def chat_image(self, model: str, prompt: str, image_bytes: bytes, schema: dict | None = None) -> ModelResponse:
        return self._chat(model=model, content=prompt, image_bytes=image_bytes, schema=schema)

    def _chat(self, model: str, content: str, image_bytes: bytes | None, schema: dict | None) -> ModelResponse:
        message: dict = {"role": "user", "content": content}
        if image_bytes is not None:
            message["images"] = [base64.b64encode(image_bytes).decode("ascii")]
        options: dict = {"temperature": 0, "num_ctx": self.context_size, "num_predict": self.num_predict}
        if self.repeat_penalty is not None:
            options["repeat_penalty"] = self.repeat_penalty
        payload: dict = {"model": model, "messages": [message], "stream": False, "options": options}
        if schema is not None:
            payload["format"] = schema
        start = time.perf_counter()
        response = None
        transient_retries = 0
        length_retry_used = False
        recovery = None
        while True:
            try:
                response = self._request("/api/chat", payload)
            except (ConnectionError, RuntimeError) as error:
                detail = str(error)
                transient = isinstance(error, ConnectionError) or (
                    "HTTP 500" in detail and "repeat limit reached" not in detail
                )
                if not transient or transient_retries >= 3:
                    raise
                # A killed runner or restarted container needs time to come back.
                time.sleep(5 * 3 ** transient_retries)
                transient_retries += 1
                self.wait_until_ready()
                continue
            if response.get("done_reason") != "length" or length_retry_used:
                break
            length_retry_used = True
            if self._length_cause(response) == "context":
                recovery = "context_expanded"
                payload["options"]["num_ctx"] = min(self.context_size + 4096, 16384)
            elif is_loop(response.get("message", {}).get("content", "")):
                # Greedy decoding stuck in a loop: retry once with a repetition penalty.
                recovery = "loop_repeat_penalty"
                payload["options"]["repeat_penalty"] = max(self.repeat_penalty or 1.0, LOOP_REPEAT_PENALTY)
            else:
                # Genuinely long output (the longest reference has ~6k characters).
                recovery = "num_predict_doubled"
                payload["options"]["num_predict"] = self.num_predict * 2
            time.sleep(1)
        elapsed = time.perf_counter() - start
        if response is None:
            raise RuntimeError("Ollama não retornou resposta após tentativas limitadas.")
        text = response.get("message", {}).get("content", "").strip()
        if response.get("done_reason") == "length":
            cause = self._length_cause(response)
            raise LengthStopError(
                f"Geração interrompida por comprimento (done_reason=length, causa provável: {cause}; "
                f"prompt_eval_count={response.get('prompt_eval_count')}, eval_count={response.get('eval_count')}, "
                f"recuperação tentada: {recovery}).",
                partial=text,
                cause=cause,
                input_tokens=response.get("prompt_eval_count"),
                output_tokens=response.get("eval_count"),
            )
        if not text:
            raise ValueError("Ollama retornou conteúdo vazio.")
        return ModelResponse(
            content=text,
            model=response.get("model"),
            duration_s=elapsed,
            input_tokens=response.get("prompt_eval_count"),
            output_tokens=response.get("eval_count"),
            done_reason=response.get("done_reason"),
            recovery=recovery,
        )

    def _length_cause(self, response: dict) -> str:
        """Classify a length stop: generation cap reached, otherwise context exhausted."""
        generated = response.get("eval_count") or 0
        return "num_predict" if generated >= self.num_predict else "context"
