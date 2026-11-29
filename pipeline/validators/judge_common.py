from __future__ import annotations

import json

from pipeline.approaches.common import normalized_image
from pipeline.clients.ollama import OllamaClient
from pipeline.config import PipelineConfig
from pipeline.types import ApproachResult, JudgeResult, Sample

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "preferencia": {"type": "string", "enum": ["A", "B", "empate", "indeterminavel"]},
        "justificativa": {"type": "string", "maxLength": 600},
    },
    "required": ["preferencia", "justificativa"],
    "additionalProperties": False,
}

BASE_PROMPT = (
    "Você é um avaliador independente de respostas manuscritas em português. Compare as duas "
    "avaliações com a rubrica e escolha a mais defensável com base no conteúdo legível e nos critérios. "
    "Não favoreça a primeira opção, uma justificativa mais longa ou uma nota mais alta. Use 'empate' "
    "se ambas forem igualmente defensáveis e 'indeterminavel' se não for possível decidir. "
    "Explique a evidência em até duas frases e responda somente no JSON do esquema."
)


def call_judge(
    client: OllamaClient,
    config: PipelineConfig,
    sample: Sample,
    left: ApproachResult,
    right: ApproachResult,
    repetition: int,
    order: tuple[str, str],
    condition: str,
    transcript_reference: str | None = None,
) -> JudgeResult:
    candidates = {left.approach: left, right.approach: right}
    if set(order) != set(candidates):
        raise ValueError("A ordem do juiz deve conter exatamente os dois caminhos do par.")
    if any(candidates[name].score is None or candidates[name].justification is None for name in order):
        raise ValueError("O juiz só pode receber duas avaliações completas.")
    approach_a, approach_b = order
    a, b = candidates[approach_a], candidates[approach_b]
    prompt = (
        f"{BASE_PROMPT}\n\nRubrica:\n{config.rubric}\n\n"
        f"Escala: {config.score_min:g} a {config.score_max:g}.\n"
        f"A: nota {a.score:g}. Justificativa: {a.justification}\n"
        f"B: nota {b.score:g}. Justificativa: {b.justification}"
    )
    if transcript_reference is not None:
        if not transcript_reference.strip():
            raise ValueError("Transcrição humana de referência ausente para o juiz assistido.")
        prompt += (
            "\n\nUma transcrição humana validada é fornecida para ajudar a ler o manuscrito. "
            "Use-a para esclarecer palavras; não a trate como nota ou indicação de vencedor.\n"
            f"Transcrição validada:\n{transcript_reference}"
        )

    image_bytes, _ = normalized_image(sample.image_path, config.max_image_side)
    response = client.chat_image(config.judge_model, prompt, image_bytes, schema=JUDGE_SCHEMA)
    try:
        decision = json.loads(response.content)
        preference = decision["preferencia"]
        justification = str(decision["justificativa"]).strip()
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError(f"Resposta do juiz fora do esquema: {error}") from error
    if preference not in {"A", "B", "empate", "indeterminavel"}:
        raise ValueError(f"Preferência inválida do juiz: {preference}")
    if not justification:
        raise ValueError("Justificativa do juiz vazia.")
    winner = approach_a if preference == "A" else approach_b if preference == "B" else preference
    pair = "|".join(sorted(candidates))
    return JudgeResult(
        lote=sample.lote,
        image_id=sample.image_id,
        repetition=repetition,
        pair=pair,
        condition=condition,
        approach_a=approach_a,
        approach_b=approach_b,
        preference=preference,
        winner=winner,
        justification=justification,
        duration_s=response.duration_s,
        input_tokens=response.input_tokens,
        output_tokens=response.output_tokens,
    )
