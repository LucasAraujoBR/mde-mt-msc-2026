from __future__ import annotations

import base64
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import ProxyHandler, Request, build_opener

from pipeline.types import ModelResponse


class OllamaClient:
    def __init__(self, base_url: str, timeout_s: int = 1800, readiness_timeout_s: int = 600,
                 context_size: int | None = None) -> None:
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
        payload: dict = {"model": model, "messages": [message], "stream": False,
                         "options": {"temperature": 0, "num_ctx": self.context_size}}
        if schema is not None:
            payload["format"] = schema
        start = time.perf_counter()
        response = None
        transient_retries = 0
        length_retry_used = False
        while True:
            try:
                response = self._request("/api/chat", payload)
            except (ConnectionError, RuntimeError) as error:
                detail = str(error)
                transient = isinstance(error, ConnectionError) or (
                    "HTTP 500" in detail and "repeat limit reached" not in detail
                )
                if not transient or transient_retries >= 2:
                    raise
                time.sleep(2 ** transient_retries)
                transient_retries += 1
                continue
            if response.get("done_reason") != "length" or length_retry_used:
                break
            # A 4K larger context is tried once; cap memory exposure and retries.
            length_retry_used = True
            payload["options"]["num_ctx"] = min(self.context_size + 4096, 16384)
            time.sleep(1)
        elapsed = time.perf_counter() - start
        if response is None:
            raise RuntimeError("Ollama não retornou resposta após tentativas limitadas.")
        if response.get("done_reason") == "length":
            raise ValueError("Geração interrompida por comprimento (done_reason=length), mesmo após tentativas com contexto ampliado; a API não identifica se o limite foi de contexto ou de saída.")
        text = response.get("message", {}).get("content", "").strip()
        if not text:
            raise ValueError("Ollama retornou conteúdo vazio.")
        return ModelResponse(
            content=text,
            model=response.get("model"),
            duration_s=elapsed,
            input_tokens=response.get("prompt_eval_count"),
            output_tokens=response.get("eval_count"),
            done_reason=response.get("done_reason"),
        )
