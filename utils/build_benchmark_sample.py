"""Build the fixed benchmark sample and the failure pilot sample.

The "dificil" stratum comes from the keys documented in
docs/analise_falhas_all_lots_pipeline_01.md: images with no successful model OCR
in either repetition plus images where Tesseract returned empty text. The
"representativo" stratum is drawn per lot, proportionally, from the remaining
images, so its means estimate the whole dataset.

Usage: python utils/build_benchmark_sample.py
"""
from __future__ import annotations

import csv
import random
import re
from collections import defaultdict
from pathlib import Path

SEED = 42
HARD_SIZE = 40
REPRESENTATIVE_SIZE = 80
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FAILURE_DOC = ROOT / "docs" / "analise_falhas_all_lots_pipeline_01.md"
TESSERACT_EMPTY = {(12, 33), (20, 15), (21, 20), (22, 1), (22, 2), (23, 13), (24, 11), (26, 40)}


def model_ocr_failures() -> set[tuple[int, int]]:
    text = FAILURE_DOC.read_text(encoding="utf-8")
    block = text.split("Chaves (lote, imagem):", 1)[1].split("```", 2)[1]
    return {(int(lote), int(image)) for lote, image in re.findall(r"\((\d+),(\d+)\)", block)}


def image_keys() -> list[tuple[int, int]]:
    keys = []
    for path in DATA.glob("Lote=*/imgs/*.jpeg"):
        lote = int(path.parent.parent.name.split("=", 1)[1])
        keys.append((lote, int(path.stem)))
    return sorted(keys)


def proportional_by_lot(keys: list[tuple[int, int]], size: int, rng: random.Random) -> list[tuple[int, int]]:
    by_lot: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for key in keys:
        by_lot[key[0]].append(key)
    total = len(keys)
    quotas = {lote: size * len(items) / total for lote, items in by_lot.items()}
    counts = {lote: int(quota) for lote, quota in quotas.items()}
    # Largest remainder keeps the total exact and every lot represented.
    for lote in sorted(quotas, key=lambda item: quotas[item] - counts[item], reverse=True):
        if sum(counts.values()) >= size:
            break
        counts[lote] += 1
    chosen = []
    for lote in sorted(by_lot):
        chosen.extend(rng.sample(sorted(by_lot[lote]), counts[lote]))
    return sorted(chosen)


def write(path: Path, rows: list[tuple[int, int, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["lote", "image_id", "estrato"])
        writer.writerows(rows)
    print(f"{path.relative_to(ROOT)}: {len(rows)} imagens")


def main() -> None:
    rng = random.Random(SEED)
    available = set(image_keys())
    hard = sorted((model_ocr_failures() | TESSERACT_EMPTY) & available)
    write(DATA / "amostra_piloto_falhas.csv", [(*key, "dificil") for key in hard])

    hard_sample = proportional_by_lot(hard, HARD_SIZE, rng)
    remaining = sorted(available - set(hard))
    representative = proportional_by_lot(remaining, REPRESENTATIVE_SIZE, rng)
    rows = [(*key, "dificil") for key in hard_sample] + [(*key, "representativo") for key in representative]
    write(DATA / "benchmark_amostra.csv", sorted(rows))


if __name__ == "__main__":
    main()
