from __future__ import annotations

from pipeline.approaches.common import normalized_image
from pipeline.clients.ollama import LengthStopError, OllamaClient
from pipeline.config import PipelineConfig
from pipeline.scoring import SCORE_SCHEMA, parse_score_response
from pipeline.types import ApproachResult, Sample


class DirectMultimodalApproach:
    name = "direct_multimodal"

    def __init__(self, client: OllamaClient, config: PipelineConfig) -> None:
        self.client = client
        self.config = config

    def run(self, sample: Sample, repetition: int) -> ApproachResult:
        result = ApproachResult(sample.lote, sample.image_id, repetition, self.name)
        try:
            image_bytes, image_hash = normalized_image(sample.image_path, self.config.max_image_side)
            result.image_sha256 = image_hash
        except Exception as error:
            result.status, result.stage, result.error = "error", "image_preparation", str(error)
            return result

        prompt = (
            "Avalie diretamente a resposta manuscrita conforme a rubrica. Leia o conteúdo visível, "
            "não transcreva a resposta no resultado, não infira conteúdo ilegível e justifique a nota "
            "com base nos critérios. Responda somente no JSON do esquema.\n\n"
            f"Escala: {self.config.score_min:g} a {self.config.score_max:g}.\n"
            f"Rubrica:\n{self.config.rubric}"
        )
        try:
            raw = self.client.chat_image(self.config.grader_model, prompt, image_bytes, schema=SCORE_SCHEMA)
            result.recovery = raw.recovery
            score = parse_score_response(raw, self.config)
            result.score = score.score
            result.justification = score.justification
            result.duration_s = score.duration_s
            result.input_tokens = score.input_tokens
            result.output_tokens = score.output_tokens
        except LengthStopError as error:
            result.status, result.stage, result.error = "error", "direct_grading", str(error)
            result.length_cause = error.cause
            result.partial_output = error.partial or None
            result.input_tokens, result.output_tokens = error.input_tokens, error.output_tokens
        except Exception as error:
            result.status, result.stage, result.error = "error", "direct_grading", str(error)
        return result
