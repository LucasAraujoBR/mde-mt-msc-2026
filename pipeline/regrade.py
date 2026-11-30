"""Regrade a finished benchmark run with the ENEM rubric, reusing its transcripts.

model_ocr and tesseract_ocr are graded from the transcripts already stored in
predictions.jsonl, so no OCR runs again; direct_multimodal has no transcript and
sends the image again. Each call returns the five ENEM competencies (0-200 in steps
of 40) and the total is their sum (0-1000). Results go to regrade_enem.jsonl inside
each run and resume from it.

Usage (inside the pipeline image):
    python -m pipeline.regrade /workspace/output/bench_a /workspace/output/bench_b [--repetitions 1]
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from pipeline.approaches.common import normalized_image
from pipeline.clients.ollama import OllamaClient

LOGGER = logging.getLogger("pipeline.regrade")
RUBRIC_VERSION = "enem_v1"
LEVELS = [0, 40, 80, 120, 160, 200]
COMPETENCIES = ("c1", "c2", "c3", "c4", "c5")

ENEM_RUBRIC = """Redação dissertativo-argumentativa avaliada pelas cinco competências do ENEM.
Cada competência recebe um destes níveis: 0, 40, 80, 120, 160 ou 200.
- c1: domínio da modalidade escrita formal da língua portuguesa (gramática, ortografia, acentuação, pontuação, escolha de registro).
- c2: compreensão da proposta e desenvolvimento do tema, com repertório de diversas áreas do conhecimento, dentro da estrutura do texto dissertativo-argumentativo em prosa.
- c3: seleção, relação, organização e interpretação de informações, fatos, opiniões e argumentos em defesa de um ponto de vista.
- c4: conhecimento dos mecanismos linguísticos necessários para a construção da argumentação (coesão entre frases e parágrafos, conectivos, referenciação).
- c5: proposta de intervenção para o problema abordado, detalhada (agente, ação, meio, efeito) e respeitando os direitos humanos.
Níveis: 200 excelente; 160 bom; 120 mediano; 80 insuficiente; 40 precário; 0 ausente ou não atende.
Fuga total ao tema, texto que não é dissertativo-argumentativo ou texto insuficiente recebe 0 em todas as competências."""

SCHEMA = {
    "type": "object",
    "properties": {
        **{name: {"type": "integer", "enum": LEVELS} for name in COMPETENCIES},
        "justificativa": {"type": "string", "maxLength": 600},
    },
    "required": [*COMPETENCIES, "justificativa"],
    "additionalProperties": False,
}


def _prompt(tema: str | None, transcript: str | None) -> str:
    header = (
        "Avalie a redação conforme a rubrica. Use somente o conteúdo fornecido; não infira trechos ausentes "
        "ou ilegíveis. Atribua um nível a cada competência e uma justificativa breve ligada aos critérios. "
        "Responda somente no JSON do esquema.\n\n"
        f"Rubrica:\n{ENEM_RUBRIC}\n\n"
        f"Tema da proposta: {tema or 'não informado'}\n"
    )
    if transcript is None:
        return header + "\nA redação manuscrita está na imagem. Não transcreva a redação no resultado."
    return header + f"\nRedação transcrita:\n{transcript}"


def _parse(content: str) -> tuple[dict, str]:
    parsed = json.loads(content)
    levels = {name: int(parsed[name]) for name in COMPETENCIES}
    if any(value not in LEVELS for value in levels.values()):
        raise ValueError(f"Nível fora da escala ENEM: {levels}")
    justification = str(parsed["justificativa"]).strip()
    if not justification:
        raise ValueError("A resposta de correção não contém justificativa.")
    return levels, justification


def _read_temas(data_dir: Path) -> dict[tuple[int, int], str]:
    frame = pd.read_excel(data_dir / "Redacoes_notas_completo.xlsx")
    frame = frame.drop_duplicates(["lote_id", "img_id"])
    return {(int(row.lote_id), int(row.img_id)): str(row.tema) for row in frame.itertuples(index=False)}


def _done_keys(path: Path, retry_failed: bool) -> set[tuple]:
    if not path.is_file():
        return set()
    done = set()
    for line in path.open(encoding="utf-8"):
        record = json.loads(line)
        if record["status"] == "ok" or not retry_failed:
            done.add((record["approach"], record["lote"], record["image_id"], record["repetition"]))
    return done


def regrade_run(client: OllamaClient, run_dir: Path, data_dir: Path, temas: dict, repetitions: int,
                max_image_side: int | None, retry_failed: bool, limit: int | None = None) -> None:
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))["config"]
    model = config["grader_model"]
    client.ensure_model(model)
    output = run_dir / "regrade_enem.jsonl"
    done = _done_keys(output, retry_failed)

    records = [json.loads(line) for line in (run_dir / "predictions.jsonl").open(encoding="utf-8")]
    # Keep only the original calls the new grading can reuse; failed OCR has no transcript to grade.
    todo = [record for record in records
            if record["repetition"] <= repetitions
            and (record["approach"] == "direct_multimodal" or record.get("transcript"))
            and (record["approach"], record["lote"], record["image_id"], record["repetition"]) not in done]
    todo.sort(key=lambda record: (record["repetition"], record["lote"], record["image_id"], record["approach"]))
    todo = todo[:limit]
    LOGGER.info("%s: %d chamadas pendentes (%d já gravadas).", model, len(todo), len(done))

    with output.open("a", encoding="utf-8") as handle:
        for index, record in enumerate(todo, start=1):
            key = (record["lote"], record["image_id"])
            row = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "rubric_version": RUBRIC_VERSION,
                "grader_model": model,
                "lote": record["lote"],
                "image_id": record["image_id"],
                "repetition": record["repetition"],
                "approach": record["approach"],
                "status": "ok",
                "error": None,
            }
            try:
                if record["approach"] == "direct_multimodal":
                    image_path = next((data_dir / f"Lote={key[0]}" / "imgs").glob(f"{key[1]}.*"))
                    image_bytes, _ = normalized_image(image_path, max_image_side)
                    response = client.chat_image(model, _prompt(temas.get(key), None), image_bytes, schema=SCHEMA)
                else:
                    response = client.chat_text(model, _prompt(temas.get(key), record["transcript"]), schema=SCHEMA)
                levels, justification = _parse(response.content)
                row.update(levels, score=sum(levels.values()), justification=justification,
                           duration_s=response.duration_s, input_tokens=response.input_tokens,
                           output_tokens=response.output_tokens)
            except Exception as error:
                row.update(status="error", error=str(error))
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            if index % 20 == 0 or index == len(todo):
                LOGGER.info("%s: %d/%d", model, index, len(todo))


def main() -> None:
    parser = argparse.ArgumentParser(description="Reavalia execuções do benchmark com a rubrica ENEM.")
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--data-dir", type=Path, default=Path(os.getenv("PIPELINE_DATA_DIR", "data")))
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--skip-failed", dest="retry_failed", action="store_false")
    parser.add_argument("--limit", type=int, default=None, help="Máximo de chamadas por execução (teste).")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    client = OllamaClient(os.getenv("OLLAMA_URL", "http://ollama:11434"),
                          context_size=int(os.getenv("OLLAMA_NUM_CTX", "8192")),
                          num_predict=int(os.getenv("OLLAMA_NUM_PREDICT", "2048")))
    max_image_side = int(os.getenv("PIPELINE_MAX_IMAGE_SIDE", "1600")) or None
    temas = _read_temas(args.data_dir)
    for run_dir in args.runs:
        regrade_run(client, run_dir, args.data_dir, temas, args.repetitions, max_image_side,
                    args.retry_failed, args.limit)


if __name__ == "__main__":
    main()
