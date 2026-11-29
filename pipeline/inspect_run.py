"""Classify every OCR output of a run: ok, empty, truncated, looping, hallucinated or transport error.

Usage (inside the pipeline image):
    python -m pipeline.inspect_run /workspace/output/<run_name> [--data-dir /workspace/data]
Writes inspecao_ocr.csv next to predictions.jsonl and prints the counts and worst cases.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import pandas as pd

from pipeline.data import _read_transcriptions
from pipeline.similarity import character_similarity
from pipeline.text_checks import is_loop, repeat_ratio
from pipeline.validators.human_reference import _error_rate

OCR_APPROACHES = ("model_ocr", "tesseract_ocr")


def classify(row: dict, cer: float | None) -> str:
    transcript = row.get("transcript")
    if transcript:
        if is_loop(transcript):
            return "loop"
        if cer is not None and cer > 1:
            return "alucinada"
        return "ok"
    if row.get("length_cause"):
        return "loop_truncada" if is_loop(row.get("partial_output")) else f"truncada_{row['length_cause']}"
    error = str(row.get("error") or "")
    if "vazi" in error:
        return "vazia"
    if "length" in error:
        return "truncada"
    if any(marker in error for marker in ("HTTP 500", "EOF", "indisponível", "Connection")):
        return "transporte"
    return "outro"


def latest_predictions(path: Path) -> list[dict]:
    latest: dict[tuple, dict] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                latest[(row["lote"], row["image_id"], row["repetition"], row["approach"])] = row
    return list(latest.values())


def inspect(run_dir: Path, data_dir: Path) -> pd.DataFrame:
    references = _read_transcriptions(data_dir / "words.csv")
    rows = []
    for row in latest_predictions(run_dir / "predictions.jsonl"):
        if row["approach"] not in OCR_APPROACHES:
            continue
        reference = references.get((row["lote"], row["image_id"]))
        transcript = row.get("transcript")
        cer = _error_rate(reference, transcript, "character") if reference and transcript else None
        rows.append({
            "lote": row["lote"],
            "image_id": row["image_id"],
            "repetition": row["repetition"],
            "approach": row["approach"],
            "classe": classify(row, cer),
            "status": row.get("status"),
            "stage": row.get("stage"),
            "cer": cer,
            "character_similarity": character_similarity(reference, transcript) if reference and transcript else None,
            "repeat_ratio": repeat_ratio(transcript or row.get("partial_output")),
            "ocr_input_tokens": row.get("ocr_input_tokens"),
            "ocr_output_tokens": row.get("ocr_output_tokens"),
            "ocr_variant": row.get("ocr_variant"),
            "length_cause": row.get("length_cause"),
            "error": row.get("error"),
            "preview": (transcript or row.get("partial_output") or "")[:160].replace("\n", " "),
        })
    return pd.DataFrame(rows).sort_values(["approach", "lote", "image_id", "repetition"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Classifica as saídas de OCR de uma execução.")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--data-dir", type=Path, default=Path("/workspace/data"))
    args = parser.parse_args()
    frame = inspect(args.run_dir, args.data_dir)
    output = args.run_dir / "inspecao_ocr.csv"
    frame.to_csv(output, index=False)
    print(f"{output}: {len(frame)} chamadas de OCR")
    for approach, group in frame.groupby("approach"):
        print(f"\n{approach}: {dict(Counter(group['classe']))}")
        worst = group.dropna(subset=["cer"]).nlargest(5, "cer")
        for item in worst.itertuples():
            print(f"  ({item.lote},{item.image_id}) rep {item.repetition}: CER {item.cer:.3f} | {item.preview[:80]}")


if __name__ == "__main__":
    main()
