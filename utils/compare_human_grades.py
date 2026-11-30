"""Compare the grades already recorded in each benchmark run with the human grades.

No model is called: the script reads predictions.jsonl from every bench_* run and
data/Redacoes_notas_completo.xlsx (ENEM scale, 0-1000, five competencies, two
raters; nota_final is the mean of r1_total and r2_total). Model scores (0-10) are
multiplied by 100. With --enem the script reads regrade_enem.jsonl instead (written
by pipeline.regrade, already on the 0-1000 scale) and adds the Spearman correlation
of each competency. The agreement between the two human raters on the same images
is reported as the reference ceiling.

Usage (inside the pipeline image, repository mounted at /workspace):
    python utils/compare_human_grades.py [--enem]
Writes notas_humanas_comparacao[_enem].csv and .md in data/experiments/pipeline/.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr

ROOT = Path(__file__).resolve().parent.parent
APPROACHES = ("direct_multimodal", "model_ocr", "tesseract_ocr")
COMPETENCIES = ("c1", "c2", "c3", "c4", "c5")


def read_human_grades(path: Path) -> pd.DataFrame:
    frame = pd.read_excel(path)
    frame = frame.rename(columns={"lote_id": "lote", "img_id": "image_id"})
    # Lote=19/9 appears twice with the same nota_final; keep the first rater pair.
    frame = frame.drop_duplicates(["lote", "image_id"])
    return frame[["lote", "image_id", "r1_total", "r2_total", "nota_final", "tema",
                  *[f"{rater}_{c}" for rater in ("r1", "r2", "media") for c in COMPETENCIES]]]


def read_predictions(run_dir: Path, enem: bool) -> pd.DataFrame | None:
    path = run_dir / ("regrade_enem.jsonl" if enem else "predictions.jsonl")
    if not path.is_file():
        return None
    frame = pd.DataFrame([json.loads(line) for line in path.open(encoding="utf-8")])
    frame = frame[(frame["status"] == "ok") & frame["score"].notna()]
    model = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))["config"]["grader_model"]
    columns = ["grader_model", "lote", "image_id", "repetition", "approach", "score"]
    return frame.assign(grader_model=model)[columns + (list(COMPETENCIES) if enem else [])]


def competency_rho(actual: pd.DataFrame, predicted: pd.DataFrame) -> dict:
    rho = {}
    for c in COMPETENCIES:
        varies = actual[c].nunique() > 1 and predicted[c].nunique() > 1
        rho[f"rho_{c}"] = spearmanr(actual[c], predicted[c]).statistic if varies else None
    return rho


def agreement(actual: pd.Series, predicted: pd.Series) -> dict:
    errors = predicted.to_numpy() - actual.to_numpy()
    varies = len(actual) >= 3 and actual.nunique() > 1 and predicted.nunique() > 1
    return {
        "responses": len(actual),
        "pearson_r": pearsonr(actual, predicted).statistic if varies else None,
        "spearman_rho": spearmanr(actual, predicted).statistic if varies else None,
        "mae": float(np.mean(np.abs(errors))),
        "rmse": float(np.sqrt(np.mean(errors ** 2))),
        "bias": float(np.mean(errors)),
        "pred_std": float(predicted.std()),
    }


def repetition_consistency(frame: pd.DataFrame) -> float | None:
    wide = frame.pivot_table(index=["lote", "image_id"], columns="repetition", values="score").dropna()
    if wide.shape[1] < 2 or len(wide) < 3:
        return None
    return spearmanr(wide.iloc[:, 0], wide.iloc[:, 1]).statistic


def to_markdown(frame: pd.DataFrame) -> str:
    lines = ["| " + " | ".join(frame.columns) + " |", "|" + "---|" * len(frame.columns)]
    for row in frame.itertuples(index=False):
        cells = ["—" if value is None or (isinstance(value, float) and pd.isna(value)) else
                 (f"{value:.3f}" if isinstance(value, float) else str(value)) for value in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--grades", type=Path, default=ROOT / "data" / "Redacoes_notas_completo.xlsx")
    parser.add_argument("--runs", type=Path, default=ROOT / "data" / "experiments" / "pipeline")
    parser.add_argument("--sample-file", type=Path, default=ROOT / "data" / "benchmark_amostra.csv")
    parser.add_argument("--enem", action="store_true", help="Usa as notas ENEM de regrade_enem.jsonl.")
    args = parser.parse_args()
    scale = 1 if args.enem else 100

    human = read_human_grades(args.grades)
    strata = pd.read_csv(args.sample_file)[["lote", "image_id", "estrato"]]
    human = human.merge(strata, on=["lote", "image_id"], how="inner")

    rows = []
    for stratum in ("todos", "dificil", "representativo"):
        subset = human if stratum == "todos" else human[human["estrato"] == stratum]
        row = {"grader_model": "avaliador humano 2", "approach": "referencia_humana",
               "estrato": stratum, **agreement(subset["r1_total"], subset["r2_total"])}
        if args.enem:
            row.update(competency_rho(subset[[f"r1_{c}" for c in COMPETENCIES]].set_axis(COMPETENCIES, axis=1),
                                      subset[[f"r2_{c}" for c in COMPETENCIES]].set_axis(COMPETENCIES, axis=1)))
        rows.append(row)

    for run_dir in sorted(args.runs.glob("bench_*")):
        predictions = read_predictions(run_dir, args.enem)
        if predictions is None:
            continue
        for approach in APPROACHES:
            calls = predictions[predictions["approach"] == approach]
            consistency = repetition_consistency(calls)
            value_columns = ["score", *COMPETENCIES] if args.enem else ["score"]
            per_response = (calls.groupby(["lote", "image_id"], as_index=False)[value_columns].mean()
                            .merge(human, on=["lote", "image_id"], how="inner"))
            for stratum in ("todos", "dificil", "representativo"):
                subset = per_response if stratum == "todos" else per_response[per_response["estrato"] == stratum]
                row = {"grader_model": calls["grader_model"].iloc[0], "approach": approach,
                       "estrato": stratum, **agreement(subset["nota_final"], subset["score"] * scale),
                       "rep_spearman": consistency}
                if args.enem:
                    row.update(competency_rho(
                        subset[[f"media_{c}" for c in COMPETENCIES]].set_axis(COMPETENCIES, axis=1),
                        subset[list(COMPETENCIES)]))
                rows.append(row)

    result = pd.DataFrame(rows)
    out_csv = args.runs / ("notas_humanas_comparacao_enem.csv" if args.enem else "notas_humanas_comparacao.csv")
    result.to_csv(out_csv, index=False)
    out_md = out_csv.with_suffix(".md")
    out_md.write_text(to_markdown(result), encoding="utf-8")
    print(result[result["estrato"] == "todos"].to_string(index=False, float_format="%.3f"))
    print(f"\nHuman nota_final on the sample: mean={human['nota_final'].mean():.1f} std={human['nota_final'].std():.1f}")
    print(f"Wrote {out_csv} and {out_md}")


if __name__ == "__main__":
    main()
