from __future__ import annotations

from pipeline.clients.ollama import OllamaClient
from pipeline.config import PipelineConfig
from pipeline.types import ApproachResult, JudgeResult, Sample
from pipeline.validators.judge_common import call_judge


class TranscriptAssistedJudge:
    condition = "assistido_transcricao"

    def __init__(self, client: OllamaClient, config: PipelineConfig) -> None:
        self.client = client
        self.config = config

    def judge_pair(
        self,
        sample: Sample,
        left: ApproachResult,
        right: ApproachResult,
        repetition: int,
        order: tuple[str, str],
    ) -> JudgeResult:
        return call_judge(self.client, self.config, sample, left, right,
                          repetition, order, self.condition,
                          transcript_reference=sample.transcricao_referencia)
