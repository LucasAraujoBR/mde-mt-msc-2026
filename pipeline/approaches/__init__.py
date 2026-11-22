"""Correction approaches used for the paired experiment."""

from pipeline.approaches.direct_multimodal import DirectMultimodalApproach
from pipeline.approaches.model_ocr import ModelOCRApproach
from pipeline.approaches.tesseract_ocr import TesseractOCRApproach

__all__ = ["DirectMultimodalApproach", "ModelOCRApproach", "TesseractOCRApproach"]
