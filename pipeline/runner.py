from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import fields
from typing import Any

from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm

from pipeline.config import PipelineConfig
from pipeline.storage import RunStore
from pipeline.types import ApproachResult, JudgeResult, RunSummary, Sample
from pipeline.validators.human_reference import HumanReferenceValidator

LOGGER = logging.getLogger(__name__)
APPROACH_PAIRS = (
    ("direct_multimodal", "model_ocr"),
    ("direct_multimodal", "tesseract_ocr"),
    ("model_ocr", "tesseract_ocr"),
)


def _from_record(record: dict, model):
    accepted = {field.name for field in fields(model)}
    return model(**{key: value for key, value in record.items() if key in accepted})


class PipelineRunner:
    def __init__(
        self,
        config: PipelineConfig,
        approaches: list,
        judges: list,
        human_validator: HumanReferenceValidator,
        store: RunStore,
        model_digests: dict[str, str],
        input_hashes: dict[str, Any],
    ) -> None:
        self.config = config
        self.approaches = approaches
        self.judges = judges
        self.human_validator = human_validator
        self.store = store
        self.model_digests = model_digests
        self.input_hashes = input_hashes

    def run(self, samples: list[Sample]) -> RunSummary:
        config_data = self._config_dict()
        self.store.write_manifest(config_data, self.model_digests, self.input_hashes)
        prediction_records = self.store.read_predictions()
        completed_predictions = self.store.completed_prediction_keys()
        if not self.config.retry_failed:
            completed_predictions |= {
                (int(row["lote"]), int(row["image_id"]), int(row["repetition"]), str(row["approach"]))
                for row in prediction_records
            }
        approach_by_name = {approach.name: approach for approach in self.approaches}

        total = len(samples) * self.config.repetitions * len(self.approaches)
        LOGGER.info("Iniciando abordagens: %d execuções previstas", total)
        with logging_redirect_tqdm(), tqdm(total=total, desc="Abordagens", unit="execução") as progress:
            for sample in samples:
                for repetition in range(1, self.config.repetitions + 1):
                    for name, approach in approach_by_name.items():
                        key = (sample.lote, sample.image_id, repetition, name)
                        if key in completed_predictions:
                            progress.update(1)
                            continue
                        start = time.perf_counter()
                        try:
                            result = approach.run(sample, repetition)
                        except Exception as error:
                            LOGGER.exception(
                                "Falha na abordagem %s, lote=%s, imagem=%s, repetição=%d",
                                name, sample.lote, sample.image_id, repetition,
                            )
                            result = ApproachResult(
                                lote=sample.lote,
                                image_id=sample.image_id,
                                repetition=repetition,
                                approach=name,
                                status="error",
                                stage="approach_run",
                                error=f"{type(error).__name__}: {error}",
                                duration_s=time.perf_counter() - start,
                            )
                        self.store.append_prediction(result)
                        prediction_records.append(result.to_dict())
                        if result.status == "ok":
                            completed_predictions.add(key)
                        progress.update(1)

        predictions = self._latest_predictions(prediction_records)
        metric_result = self.human_validator.evaluate(
            samples, predictions, self.config.score_min, self.config.score_max
        )
        LOGGER.info("Validação humana concluída para %d imagens", len(samples))
        human_metrics = {
            "reference": "words.csv (transcrição humana validada)",
            "grade_reference": "notas_humanas.csv" if metric_result.coverage["grade_metrics_available"] else None,
            "demo_rubric": self.config.demo,
            **metric_result.coverage,
            "transcription_rows": metric_result.transcription_rows,
            "transcription_metrics": metric_result.transcription_metrics,
            "grade_metrics": metric_result.grade_metrics,
        }
        self.store.write_human_metrics(human_metrics)

        if self.config.run_judge:
            pair_results, skipped_pairs = self._run_judges(samples, predictions)
        else:
            LOGGER.info("Juiz desativado por --no-judge.")
            pair_results, skipped_pairs = 0, 0
        all_judges = self.store.read_judges()
        latest_predictions = self._latest_by_key(prediction_records, ("lote", "image_id", "repetition", "approach"))
        latest_judges = self._latest_by_key(all_judges, ("lote", "image_id", "repetition", "pair", "condition"))
        approach_counts = self._status_counts(latest_predictions, "approach")
        judge_counts = self._status_counts(latest_judges, "condition")
        judge_vote_counts = self._judge_vote_counts(latest_judges)
        judge_position_counts = self._judge_position_counts(latest_judges)
        judge_condition_agreement = self._judge_condition_agreement(latest_judges)
        failure_counts_by_stage = self._failure_counts_by_stage(latest_predictions)
        length_stop_counts = self._length_stop_counts(latest_predictions)
        summary_data = {
            "run_name": self.config.run_name,
            "config_hash": self.store.config_hash,
            "image_count": len(samples),
            "lots": sorted({sample.lote for sample in samples}),
            "repetitions": self.config.repetitions,
            "demo_rubric": self.config.demo,
            "approach_counts": approach_counts,
            "failure_counts_by_stage": failure_counts_by_stage,
            "length_stop_counts": length_stop_counts,
            "judge_counts": judge_counts,
            "judge_vote_counts": judge_vote_counts,
            "judge_position_counts": judge_position_counts,
            "judge_condition_agreement": judge_condition_agreement,
            "judge_pairs_skipped_for_missing_outputs": skipped_pairs,
            "human_metrics": human_metrics,
            "judge_calls_current_run": pair_results,
        }
        self.store.write_summary(summary_data)
        return RunSummary(
            run_name=self.config.run_name,
            image_count=len(samples),
            repetitions=self.config.repetitions,
            approach_counts=approach_counts,
            failure_counts_by_stage=failure_counts_by_stage,
            judge_counts=judge_counts,
            judge_vote_counts=judge_vote_counts,
            judge_position_counts=judge_position_counts,
            judge_condition_agreement=judge_condition_agreement,
            human_metrics=human_metrics,
        )

    def _run_judges(self, samples: list[Sample], predictions: list[ApproachResult]) -> tuple[int, int]:
        by_key: dict[tuple[int, int, int, str], ApproachResult] = {
            (item.lote, item.image_id, item.repetition, item.approach): item for item in predictions
        }
        completed = self.store.completed_judge_keys()
        total_calls = len(samples) * self.config.repetitions * len(APPROACH_PAIRS) * len(self.judges)
        calls = skipped = 0
        LOGGER.info("Iniciando juízos: %d chamadas previstas", total_calls)
        with logging_redirect_tqdm(), tqdm(total=total_calls, desc="Juiz", unit="chamada") as progress:
            for sample in samples:
                for repetition in range(1, self.config.repetitions + 1):
                    for left_name, right_name in APPROACH_PAIRS:
                        left = by_key.get((sample.lote, sample.image_id, repetition, left_name))
                        right = by_key.get((sample.lote, sample.image_id, repetition, right_name))
                        if left is None or right is None or left.status != "ok" or right.status != "ok":
                            skipped += len(self.judges)
                            progress.update(len(self.judges))
                            continue
                        pair_name = "|".join(sorted((left_name, right_name)))
                        for judge in self.judges:
                            key = (sample.lote, sample.image_id, repetition, pair_name, judge.condition)
                            if key in completed:
                                progress.update(1)
                                continue
                            order = self._candidate_order(sample, repetition, left_name, right_name)
                            start = time.perf_counter()
                            try:
                                result = judge.judge_pair(sample, left, right, repetition, order)
                            except Exception as error:
                                LOGGER.exception(
                                    "Falha no juiz %s, lote=%s, imagem=%s, repetição=%d, par=%s",
                                    judge.condition, sample.lote, sample.image_id, repetition, pair_name,
                                )
                                approach_a, approach_b = order
                                result = JudgeResult(
                                    lote=sample.lote,
                                    image_id=sample.image_id,
                                    repetition=repetition,
                                    pair=pair_name,
                                    condition=judge.condition,
                                    approach_a=approach_a,
                                    approach_b=approach_b,
                                    status="error",
                                    error=f"{type(error).__name__}: {error}",
                                    duration_s=time.perf_counter() - start,
                                )
                            self.store.append_judge(result)
                            if result.status == "ok":
                                completed.add(result.key)
                            calls += 1
                            progress.update(1)
        LOGGER.info("Juízos concluídos nesta execução: %d; ignorados por falta de saídas: %d", calls, skipped)
        return calls, skipped

    def _candidate_order(self, sample: Sample, repetition: int,
                         left_name: str, right_name: str) -> tuple[str, str]:
        seed = f"{self.config.seed}:{sample.lote}:{sample.image_id}"
        first_bit = int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16) % 2
        first_bit = (first_bit + repetition) % 2
        return (left_name, right_name) if first_bit == 0 else (right_name, left_name)

    def _latest_predictions(self, records: list[dict]) -> list[ApproachResult]:
        latest: dict[tuple[int, int, int, str], ApproachResult] = {}
        for row in records:
            result = _from_record(row, ApproachResult)
            latest[result.key] = result
        return list(latest.values())

    @staticmethod
    def _latest_by_key(records: list[dict], key_fields: tuple[str, ...]) -> list[dict]:
        latest = {}
        for record in records:
            latest[tuple(record.get(field) for field in key_fields)] = record
        return list(latest.values())

    @staticmethod
    def _status_counts(records: list[dict], group_field: str) -> dict[str, dict[str, int]]:
        counts: dict[str, dict[str, int]] = {}
        for row in records:
            group = str(row.get(group_field, "unknown"))
            status = str(row.get("status", "unknown"))
            counts.setdefault(group, {})[status] = counts.setdefault(group, {}).get(status, 0) + 1
        return counts

    @staticmethod
    def _failure_counts_by_stage(records: list[dict]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in records:
            if row.get("status") != "ok":
                stage = str(row.get("stage") or "unknown")
                counts[stage] = counts.get(stage, 0) + 1
        return counts

    @staticmethod
    def _length_stop_counts(records: list[dict]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in records:
            if row.get("status") != "ok" and row.get("length_cause"):
                key = f"{row.get('stage')}:{row.get('length_cause')}"
                counts[key] = counts.get(key, 0) + 1
        return counts

    @staticmethod
    def _judge_vote_counts(records: list[dict]) -> list[dict]:
        counts: dict[tuple[str, str, str], int] = {}
        for row in records:
            if row.get("status") != "ok":
                continue
            key = (str(row.get("pair")), str(row.get("condition")), str(row.get("winner")))
            counts[key] = counts.get(key, 0) + 1
        return [
            {"pair": pair, "condition": condition, "winner": winner, "count": count}
            for (pair, condition, winner), count in sorted(counts.items())
        ]

    @staticmethod
    def _judge_position_counts(records: list[dict]) -> list[dict]:
        counts: dict[tuple[str, str, str], int] = {}
        for row in records:
            if row.get("status") != "ok":
                continue
            key = (str(row.get("pair")), str(row.get("condition")), str(row.get("preference")))
            counts[key] = counts.get(key, 0) + 1
        return [
            {"pair": pair, "condition": condition, "preference": preference, "count": count}
            for (pair, condition, preference), count in sorted(counts.items())
        ]

    @staticmethod
    def _judge_condition_agreement(records: list[dict]) -> dict[str, Any]:
        paired: dict[tuple, dict[str, str]] = {}
        for row in records:
            if row.get("status") != "ok":
                continue
            key = (row.get("lote"), row.get("image_id"), row.get("repetition"), row.get("pair"))
            paired.setdefault(key, {})[str(row.get("condition"))] = str(row.get("winner"))
        comparisons = [
            (conditions["visual"], conditions["assistido_transcricao"])
            for conditions in paired.values()
            if {"visual", "assistido_transcricao"}.issubset(conditions)
        ]
        same = sum(left == right for left, right in comparisons)
        cross_tab: dict[str, dict[str, int]] = {}
        for left, right in comparisons:
            cross_tab.setdefault(left, {})[right] = cross_tab.setdefault(left, {}).get(right, 0) + 1
        return {
            "paired_judgments": len(comparisons),
            "same_winner": same,
            "agreement_rate": same / len(comparisons) if comparisons else None,
            "visual_vs_assisted": cross_tab,
        }

    def _config_dict(self) -> dict:
        return {
            "run_name": self.config.run_name,
            "data_dir": str(self.config.data_dir),
            "human_notes_path": str(self.config.human_notes_path),
            "output_root": str(self.config.output_root),
            "grader_model": self.config.grader_model,
            "judge_model": self.config.judge_model,
            "ollama_url": self.config.ollama_url,
            "ollama_num_ctx": self.config.ollama_num_ctx,
            "num_predict": self.config.num_predict,
            "repeat_penalty": self.config.repeat_penalty,
            "max_image_side": self.config.max_image_side,
            "sample_file": str(self.config.sample_file) if self.config.sample_file else None,
            "rubric": self.config.rubric,
            "score_min": self.config.score_min,
            "score_max": self.config.score_max,
            "repetitions": self.config.repetitions,
            "limit": self.config.limit,
            "demo": self.config.demo,
            "seed": self.config.seed,
        }
