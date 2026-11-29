from __future__ import annotations

import json
import math

from pipeline.clients.ollama import OllamaClient
from pipeline.config import PipelineConfig
from pipeline.types import ScoreResponse

SCORE_SCHEMA = {
    "type": "object",
    "properties": {
        "nota": {"type": "number"},
        # Bounded so a repetition loop cannot run until the token limit.
        "justificativa": {"type": "string", "maxLength": 800},
    },
    "required": ["nota", "justificativa"],
    "additionalProperties": False,
}


def score_text(client: OllamaClient, config: PipelineConfig, transcript: str) -> ScoreResponse:
    prompt = (
        "Avalie esta resposta conforme a rubrica. Use somente o conteúdo fornecido; "
        "não infira dados ausentes. Dê uma nota dentro da escala e uma justificativa breve "
        "ligada aos critérios. Responda somente no JSON do esquema.\n\n"
        f"Escala: {config.score_min:g} a {config.score_max:g}.\n"
        f"Rubrica:\n{config.rubric}\n\n"
        f"Resposta transcrita:\n{transcript}"
    )
    response = client.chat_text(config.grader_model, prompt, schema=SCORE_SCHEMA)
    return parse_score_response(response, config)


def parse_score_response(response, config: PipelineConfig) -> ScoreResponse:
    try:
        parsed = json.loads(response.content)
        score = float(parsed["nota"])
        justification = str(parsed["justificativa"]).strip()
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Resposta de correção não corresponde ao esquema: {error}") from error
    if not math.isfinite(score) or not config.score_min <= score <= config.score_max:
        raise ValueError(f"Nota fora da escala configurada: {score}.")
    if not justification:
        raise ValueError("A resposta de correção não contém justificativa.")
    return ScoreResponse(
        score=score,
        justification=justification,
        duration_s=response.duration_s,
        input_tokens=response.input_tokens,
        output_tokens=response.output_tokens,
        model=response.model,
    )
