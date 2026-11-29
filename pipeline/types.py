from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Sample:
    lote: int
    image_id: int
    image_path: Path
    transcricao_referencia: str | None = None
    nota_referencia: float | None = None

    @property
    def key(self) -> tuple[int, int]:
        return self.lote, self.image_id


@dataclass
class ModelResponse:
    content: str
    model: str | None = None
    duration_s: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    done_reason: str | None = None
    recovery: str | None = None


@dataclass
class ScoreResponse:
    score: float
    justification: str
    duration_s: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    model: str | None = None


@dataclass
class ApproachResult:
    lote: int
    image_id: int
    repetition: int
    approach: str
    transcript: str | None = None
    score: float | None = None
    justification: str | None = None
    status: str = "ok"
    stage: str | None = None
    error: str | None = None
    duration_s: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    image_sha256: str | None = None
    ocr_input_tokens: int | None = None
    ocr_output_tokens: int | None = None
    ocr_variant: str | None = None
    recovery: str | None = None
    length_cause: str | None = None
    partial_output: str | None = None

    @property
    def key(self) -> tuple[int, int, int, str]:
        return self.lote, self.image_id, self.repetition, self.approach

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class JudgeResult:
    lote: int
    image_id: int
    repetition: int
    pair: str
    condition: str
    approach_a: str
    approach_b: str
    preference: str | None = None
    winner: str | None = None
    justification: str | None = None
    status: str = "ok"
    error: str | None = None
    duration_s: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None

    @property
    def key(self) -> tuple[int, int, int, str, str]:
        return self.lote, self.image_id, self.repetition, self.pair, self.condition

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HumanMetrics:
    coverage: dict[str, Any]
    transcription_rows: list[dict[str, Any]]
    transcription_metrics: list[dict[str, Any]]
    grade_metrics: list[dict[str, Any]]


@dataclass
class RunSummary:
    run_name: str
    image_count: int
    repetitions: int
    approach_counts: dict[str, dict[str, int]]
    failure_counts_by_stage: dict[str, int]
    judge_counts: dict[str, dict[str, int]]
    judge_vote_counts: list[dict[str, Any]]
    judge_position_counts: list[dict[str, Any]]
    judge_condition_agreement: dict[str, Any]
    human_metrics: dict[str, Any]

