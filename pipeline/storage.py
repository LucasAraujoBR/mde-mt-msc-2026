from __future__ import annotations

import json
import logging
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.types import ApproachResult, JudgeResult

LOGGER = logging.getLogger(__name__)


def _json_default(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value):
        return asdict(value)
    raise TypeError(f"Tipo não serializável em JSON: {type(value).__name__}")


class RunStore:
    def __init__(self, output_dir: Path, config_hash: str, resume: bool = True) -> None:
        self.output_dir = output_dir
        self.config_hash = config_hash
        self.resume = resume
        self.manifest_path = output_dir / "config.json"
        self.predictions_path = output_dir / "predictions.jsonl"
        self.human_metrics_path = output_dir / "human_metrics.json"
        self.judges_path = output_dir / "judge.jsonl"
        self.summary_path = output_dir / "summary.json"

        if output_dir.exists() and not resume and any(output_dir.iterdir()):
            raise FileExistsError(f"{output_dir} já existe; use outro --run-name ou habilite retomada.")
        output_dir.mkdir(parents=True, exist_ok=True)
        if self.manifest_path.exists():
            prior = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if prior.get("config_hash") != config_hash:
                raise ValueError("A pasta de execução já contém outra configuração; use outro --run-name.")

    def write_manifest(self, config: dict, model_digests: dict[str, str], input_hashes: dict[str, Any]) -> None:
        document = {
            "config_hash": self.config_hash,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "config": config,
            "model_digests": model_digests,
            "input_hashes": input_hashes,
        }
        if self.manifest_path.exists():
            old = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if old.get("config_hash") != self.config_hash:
                raise ValueError("Manifesto de configuração divergente.")
            return
        self._atomic_json(self.manifest_path, document)

    def append_prediction(self, result: ApproachResult) -> None:
        self._append(self.predictions_path, result.to_dict())

    def append_judge(self, result: JudgeResult) -> None:
        self._append(self.judges_path, result.to_dict())

    def read_predictions(self) -> list[dict]:
        return self._read_jsonl(self.predictions_path)

    def read_judges(self) -> list[dict]:
        return self._read_jsonl(self.judges_path)

    def completed_prediction_keys(self) -> set[tuple[int, int, int, str]]:
        return {
            (int(row["lote"]), int(row["image_id"]), int(row["repetition"]), str(row["approach"]))
            for row in self.read_predictions() if row.get("status") == "ok"
        }

    def completed_judge_keys(self) -> set[tuple[int, int, int, str, str]]:
        return {
            (int(row["lote"]), int(row["image_id"]), int(row["repetition"]),
             str(row["pair"]), str(row["condition"]))
            for row in self.read_judges() if row.get("status") == "ok"
        }

    def write_human_metrics(self, metrics: dict) -> None:
        self._atomic_json(self.human_metrics_path, metrics)

    def write_summary(self, summary: dict) -> None:
        self._atomic_json(self.summary_path, summary)

    def _append(self, path: Path, item: dict) -> None:
        row = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "config_hash": self.config_hash,
            **item,
        }
        encoded = (json.dumps(row, ensure_ascii=False, default=_json_default) + "\n").encode("utf-8")
        with path.open("a+b") as handle:
            handle.seek(0, 2)
            size = handle.tell()
            if size:
                handle.seek(-1, 2)
                if handle.read(1) != b"\n":
                    handle.seek(0, 2)
                    handle.write(b"\n")
            handle.seek(0, 2)
            handle.write(encoded)
            handle.flush()

    def _read_jsonl(self, path: Path) -> list[dict]:
        if not path.exists():
            return []
        self._discard_incomplete_final_line(path)
        records = []
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"JSONL inválido em {path.name}, linha {line_number}.") from error
                if row.get("config_hash") != self.config_hash:
                    raise ValueError(f"Registro com hash divergente em {path.name}, linha {line_number}.")
                records.append(row)
        return records

    @staticmethod
    def _discard_incomplete_final_line(path: Path) -> None:
        with path.open("r+b") as handle:
            handle.seek(0, 2)
            size = handle.tell()
            if size == 0:
                return
            handle.seek(-1, 2)
            if handle.read(1) == b"\n":
                return
            end = size
            start = size - 1
            while start > 0:
                handle.seek(start - 1)
                if handle.read(1) == b"\n":
                    break
                start -= 1
            handle.seek(start)
            tail = handle.read(end - start)
            try:
                json.loads(tail.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                handle.truncate(start)
                LOGGER.warning("Descartando registro JSONL final incompleto em %s durante retomada.", path.name)

    @staticmethod
    def _atomic_json(path: Path, content: dict) -> None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(content, ensure_ascii=False, indent=2, default=_json_default) + "\n",
                             encoding="utf-8")
        temporary.replace(path)
