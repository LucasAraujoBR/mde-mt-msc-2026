from __future__ import annotations

from collections import defaultdict

import numpy as np
from scipy.stats import pearsonr, spearmanr

from pipeline.similarity import character_similarity, similarity_grade, word_similarity
from pipeline.types import ApproachResult, HumanMetrics, Sample


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _edit_distance(reference: list, hypothesis: list) -> int:
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference
    previous = list(range(len(hypothesis) + 1))
    for i, ref_item in enumerate(reference, start=1):
        current = [i]
        for j, hyp_item in enumerate(hypothesis, start=1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (ref_item != hyp_item)))
        previous = current
    return previous[-1]


def _error_rate(reference: str, hypothesis: str, unit: str) -> float | None:
    ref = _normalize(reference)
    hyp = _normalize(hypothesis)
    ref_units = list(ref) if unit == "character" else ref.split()
    hyp_units = list(hyp) if unit == "character" else hyp.split()
    if not ref_units:
        return None
    return _edit_distance(ref_units, hyp_units) / len(ref_units)


class HumanReferenceValidator:
    def evaluate(self, samples: list[Sample], results: list[ApproachResult],
                 score_min: float = 0.0, score_max: float = 10.0) -> HumanMetrics:
        by_key = {sample.key: sample for sample in samples}
        transcription_rows: list[dict] = []
        grade_rows: list[dict] = []
        response_errors: dict[str, dict[tuple[int, int], list[tuple[float, float, float]]]] = defaultdict(
            lambda: defaultdict(list)
        )

        for result in results:
            sample = by_key.get((result.lote, result.image_id))
            if sample is None:
                continue
            if result.approach in {"model_ocr", "tesseract_ocr"} and result.transcript is not None:
                if sample.transcricao_referencia:
                    cer = _error_rate(sample.transcricao_referencia, result.transcript, "character")
                    wer = _error_rate(sample.transcricao_referencia, result.transcript, "word")
                    if cer is not None and wer is not None:
                        similarity = character_similarity(sample.transcricao_referencia, result.transcript)
                        transcription_rows.append({
                            "lote": result.lote,
                            "image_id": result.image_id,
                            "repetition": result.repetition,
                            "approach": result.approach,
                            "cer": cer,
                            "wer": wer,
                            "character_similarity": similarity,
                            "word_similarity": word_similarity(sample.transcricao_referencia, result.transcript),
                            "similarity_grade": similarity_grade(similarity, score_min, score_max),
                        })
                        response_errors[result.approach][sample.key].append((cer, wer, similarity))
            if result.status == "ok" and sample.nota_referencia is not None and result.score is not None:
                grade_rows.append({
                    "lote": result.lote,
                    "image_id": result.image_id,
                    "repetition": result.repetition,
                    "approach": result.approach,
                    "human_score": sample.nota_referencia,
                    "predicted_score": result.score,
                })

        transcription_summary = []
        for approach in ("model_ocr", "tesseract_ocr"):
            rows = [row for row in transcription_rows if row["approach"] == approach]
            by_response = response_errors.get(approach, {})
            response_means = [
                tuple(float(np.mean([value[index] for value in values])) for index in range(3))
                for values in by_response.values()
            ]
            transcription_summary.append({
                "approach": approach,
                "calls": len(rows),
                "responses": len(by_response),
                "cer_mean_per_call": float(np.mean([row["cer"] for row in rows])) if rows else None,
                "wer_mean_per_call": float(np.mean([row["wer"] for row in rows])) if rows else None,
                "cer_mean_per_response": float(np.mean([value[0] for value in response_means])) if response_means else None,
                "wer_mean_per_response": float(np.mean([value[1] for value in response_means])) if response_means else None,
                "character_similarity_mean_per_call": float(np.mean([row["character_similarity"] for row in rows])) if rows else None,
                "word_similarity_mean_per_call": float(np.mean([row["word_similarity"] for row in rows])) if rows else None,
                "similarity_grade_mean_per_call": float(np.mean([row["similarity_grade"] for row in rows])) if rows else None,
                "character_similarity_mean_per_response": float(np.mean([value[2] for value in response_means])) if response_means else None,
                "similarity_grade_mean_per_response": float(np.mean([
                    similarity_grade(value[2], score_min, score_max) for value in response_means
                ])) if response_means else None,
            })

        grade_summary = []
        if grade_rows:
            for approach in ("direct_multimodal", "model_ocr", "tesseract_ocr"):
                rows = [row for row in grade_rows if row["approach"] == approach]
                grouped: dict[tuple[int, int], list[dict]] = defaultdict(list)
                for row in rows:
                    grouped[(row["lote"], row["image_id"])].append(row)
                actual = [float(np.mean([row["human_score"] for row in values])) for values in grouped.values()]
                predicted = [float(np.mean([row["predicted_score"] for row in values])) for values in grouped.values()]
                errors = np.asarray(predicted) - np.asarray(actual) if actual else np.asarray([])
                correlation_ok = len(actual) >= 2 and np.std(actual) > 0 and np.std(predicted) > 0
                grade_summary.append({
                    "approach": approach,
                    "responses": len(actual),
                    "mae": float(np.mean(np.abs(errors))) if len(errors) else None,
                    "rmse": float(np.sqrt(np.mean(errors ** 2))) if len(errors) else None,
                    "bias": float(np.mean(errors)) if len(errors) else None,
                    "pearson_r": float(pearsonr(actual, predicted).statistic) if correlation_ok else None,
                    "spearman_rho": float(spearmanr(actual, predicted).statistic) if correlation_ok else None,
                })

        with_reference = sum(sample.transcricao_referencia is not None for sample in samples)
        with_grade = sum(sample.nota_referencia is not None for sample in samples)
        return HumanMetrics(
            coverage={
                "samples": len(samples),
                "with_transcription_reference": with_reference,
                "without_transcription_reference": len(samples) - with_reference,
                "with_human_grade": with_grade,
                "grade_metrics_available": with_grade > 0,
            },
            transcription_rows=transcription_rows,
            transcription_metrics=transcription_summary,
            grade_metrics=grade_summary,
        )
