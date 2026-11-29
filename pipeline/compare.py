"""Compare benchmark runs (one per grader model) on the same fixed sample.

Usage (inside the pipeline image):
    python -m pipeline.compare /workspace/output/bench_a /workspace/output/bench_b \
        --sample-file /workspace/data/benchmark_amostra.csv
Writes benchmark_comparacao.csv and .md in the parent of the first run.

Similarity is reported twice: over successful transcripts only, and with every
failed OCR call counted as similarity 0, so a model cannot look better by
failing on the hardest images.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.data import _read_transcriptions, read_sample_keys
from pipeline.inspect_run import latest_predictions
from pipeline.text_checks import is_loop
from pipeline.similarity import character_similarity, similarity_grade
from pipeline.validators.human_reference import _error_rate

APPROACHES = ("direct_multimodal", "model_ocr", "tesseract_ocr")
OCR_STAGES = {"model_ocr", "tesseract_ocr", "image_preparation"}


def _mean(values) -> float | None:
    # pandas stores missing values as NaN, not None
    values = [value for value in values if value is not None and not pd.isna(value)]
    return float(np.mean(values)) if values else None


def summarize_run(run_dir: Path, strata: dict[tuple[int, int], str], references: dict) -> list[dict]:
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))["config"]
    score_min, score_max = config["score_min"], config["score_max"]
    rows = []
    for row in latest_predictions(run_dir / "predictions.jsonl"):
        key = (row["lote"], row["image_id"])
        if key not in strata:
            continue
        transcript = row.get("transcript")
        reference = references.get(key)
        ocr_failed = row["approach"] != "direct_multimodal" and not transcript
        similarity = character_similarity(reference, transcript) if reference and transcript else None
        rows.append({
            "approach": row["approach"],
            "estrato": strata[key],
            "ok": row.get("status") == "ok",
            "ocr_failed": ocr_failed if row["approach"] != "direct_multimodal" else None,
            "length_stop": bool(row.get("length_cause")),
            "loop": is_loop(transcript) or is_loop(row.get("partial_output")),
            "cer": _error_rate(reference, transcript, "character") if reference and transcript else None,
            "wer": _error_rate(reference, transcript, "word") if reference and transcript else None,
            "similarity": similarity,
            "similarity_itt": (0.0 if ocr_failed else similarity) if reference else None,
            "duration_s": row.get("duration_s"),
            "ocr_input_tokens": row.get("ocr_input_tokens"),
            "ocr_output_tokens": row.get("ocr_output_tokens"),
        })
    frame = pd.DataFrame(rows)
    summary = []
    for (approach, stratum), group in pd.concat([frame, frame.assign(estrato="todos")]).groupby(["approach", "estrato"]):
        itt = _mean(group["similarity_itt"].tolist())
        summary.append({
            "grader_model": config["grader_model"],
            "run_name": config["run_name"],
            "approach": approach,
            "estrato": stratum,
            "calls": len(group),
            "ok_rate": float(group["ok"].mean()),
            "ocr_failure_rate": float(group["ocr_failed"].mean()) if approach != "direct_multimodal" else None,
            "length_stops": int(group["length_stop"].sum()),
            "loops": int(group["loop"].sum()),
            "cer_mean": _mean(group["cer"].tolist()),
            "wer_mean": _mean(group["wer"].tolist()),
            "similarity_mean_ok": _mean(group["similarity"].tolist()),
            "similarity_mean_itt": itt,
            "similarity_grade_itt": similarity_grade(itt, score_min, score_max) if itt is not None else None,
            "duration_s_mean": _mean(group["duration_s"].tolist()),
            "ocr_input_tokens_mean": _mean(group["ocr_input_tokens"].tolist()),
            "ocr_output_tokens_mean": _mean(group["ocr_output_tokens"].tolist()),
        })
    return summary


def to_markdown(frame: pd.DataFrame) -> str:
    columns = ["grader_model", "approach", "estrato", "calls", "ok_rate", "ocr_failure_rate", "length_stops",
               "loops", "cer_mean", "wer_mean", "similarity_mean_ok", "similarity_mean_itt",
               "similarity_grade_itt", "duration_s_mean"]
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in frame[columns].itertuples(index=False):
        cells = [f"{value:.3f}" if isinstance(value, float) and not pd.isna(value) else
                 ("—" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value))
                 for value in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara execuções do benchmark na mesma amostra fixa.")
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--sample-file", type=Path, default=Path("/workspace/data/benchmark_amostra.csv"))
    parser.add_argument("--data-dir", type=Path, default=Path("/workspace/data"))
    args = parser.parse_args()

    sample = pd.read_csv(args.sample_file)
    read_sample_keys(args.sample_file)
    strata = {(int(row.lote), int(row.image_id)): str(getattr(row, "estrato", "todos"))
              for row in sample.itertuples(index=False)}
    references = _read_transcriptions(args.data_dir / "words.csv")
    frame = pd.DataFrame([item for run in args.runs for item in summarize_run(run, strata, references)])
    frame = frame.sort_values(["approach", "estrato", "grader_model"])
    output_root = args.runs[0].parent
    frame.to_csv(output_root / "benchmark_comparacao.csv", index=False)
    markdown = to_markdown(frame)
    (output_root / "benchmark_comparacao.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
