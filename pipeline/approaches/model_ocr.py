from __future__ import annotations

from pipeline.approaches.common import add_optional, normalized_image
from pipeline.clients.ollama import LengthStopError, OllamaClient
from pipeline.config import PipelineConfig
from pipeline.scoring import score_text
from pipeline.types import ApproachResult, Sample

OCR_PROMPT = (
    "Transcreva fielmente a resposta manuscrita em português. Preserve erros, pontuação e parágrafos "
    "quando legíveis. Não corrija, resuma, avalie nem invente trechos. Marque partes ilegíveis com "
    "[ilegível]. Responda somente com a transcrição."
)


class ModelOCRApproach:
    name = "model_ocr"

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

        try:
            ocr = self.client.chat_image(self.config.grader_model, OCR_PROMPT, image_bytes)
            result.transcript = ocr.content.strip()
            result.duration_s = ocr.duration_s
            result.input_tokens = ocr.input_tokens
            result.output_tokens = ocr.output_tokens
            result.ocr_input_tokens = ocr.input_tokens
            result.ocr_output_tokens = ocr.output_tokens
            result.recovery = ocr.recovery
            if not result.transcript:
                raise ValueError("O modelo de OCR retornou texto vazio.")
        except LengthStopError as error:
            # A truncated transcript is kept apart so it never enters CER/WER as a valid output.
            result.status, result.stage, result.error = "error", "model_ocr", str(error)
            result.length_cause = error.cause
            result.partial_output = error.partial or None
            result.ocr_input_tokens = error.input_tokens
            result.ocr_output_tokens = error.output_tokens
            return result
        except Exception as error:
            result.status, result.stage, result.error = "error", "model_ocr", str(error)
            return result

        try:
            grade = score_text(self.client, self.config, result.transcript)
            result.score = grade.score
            result.justification = grade.justification
            result.duration_s += grade.duration_s
            result.input_tokens = add_optional(result.input_tokens, grade.input_tokens)
            result.output_tokens = add_optional(result.output_tokens, grade.output_tokens)
        except Exception as error:
            result.status, result.stage, result.error = "error", "text_grading", str(error)
            if isinstance(error, LengthStopError):
                result.length_cause = error.cause
        return result
