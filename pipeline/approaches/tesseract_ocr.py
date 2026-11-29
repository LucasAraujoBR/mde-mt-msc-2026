from __future__ import annotations

from io import BytesIO
import time

import pytesseract
from PIL import Image, ImageOps

from pipeline.approaches.common import add_optional, normalized_image
from pipeline.clients.ollama import LengthStopError, OllamaClient
from pipeline.config import PipelineConfig
from pipeline.scoring import score_text
from pipeline.types import ApproachResult, Sample


def _osd_rotated(image: Image.Image) -> Image.Image | None:
    try:
        osd = pytesseract.image_to_osd(image, output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractError:
        return None
    angle = int(osd.get("rotate", 0))
    return image.rotate(-angle, expand=True) if angle else None


def transcribe_with_fallbacks(image: Image.Image) -> tuple[str, str]:
    """Run the default page segmentation; only an empty result tries rotation and a single text block."""
    text = pytesseract.image_to_string(image, lang="por").strip()
    if text:
        return text, "default"
    rotated = _osd_rotated(image)
    if rotated is not None:
        text = pytesseract.image_to_string(rotated, lang="por").strip()
        if text:
            return text, "osd_rotation"
    binary = ImageOps.autocontrast(ImageOps.grayscale(image)).point(lambda value: 255 if value > 160 else 0)
    text = pytesseract.image_to_string(binary, lang="por", config="--psm 6").strip()
    return text, "binarized_psm6"


class TesseractOCRApproach:
    name = "tesseract_ocr"

    def __init__(self, client: OllamaClient, config: PipelineConfig) -> None:
        self.client = client
        self.config = config

    def run(self, sample: Sample, repetition: int) -> ApproachResult:
        result = ApproachResult(sample.lote, sample.image_id, repetition, self.name)
        try:
            image_bytes, image_hash = normalized_image(sample.image_path)
            result.image_sha256 = image_hash
            ocr_start = time.perf_counter()
            with Image.open(BytesIO(image_bytes)) as image:
                result.transcript, result.ocr_variant = transcribe_with_fallbacks(image)
            ocr_duration = time.perf_counter() - ocr_start
            result.duration_s = ocr_duration
            if not result.transcript:
                raise ValueError("Tesseract retornou transcrição vazia.")
        except Exception as error:
            result.status, result.stage, result.error = "error", "tesseract_ocr", str(error)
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
