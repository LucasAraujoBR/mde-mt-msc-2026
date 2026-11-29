from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

from pipeline.config import PipelineConfig
from pipeline.types import Sample

LOGGER = logging.getLogger(__name__)
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
REFERENCE_KEY = re.compile(
    r"(?:^|/)Lote=(?P<lote>\d+)/imgs/(?P<image_id>\d+)\.(?:jpg|jpeg|png|webp)$",
    re.IGNORECASE,
)


def _read_transcriptions(path: Path) -> dict[tuple[int, int], str]:
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de transcrições humanas não encontrado: {path}")
    frame = pd.read_csv(path, dtype={"path": "string", "word": "string"})
    if not {"path", "word"}.issubset(frame.columns):
        raise ValueError("words.csv precisa conter as colunas 'path' e 'word'.")

    refs: dict[tuple[int, int], str] = {}
    malformed: list[str] = []
    for row in frame[["path", "word"]].itertuples(index=False):
        path_value = str(row.path).replace("\\", "/")
        match = REFERENCE_KEY.search(path_value)
        if match is None:
            malformed.append(path_value)
            continue
        key = int(match.group("lote")), int(match.group("image_id"))
        if key in refs:
            raise ValueError(f"words.csv contém chave duplicada lote={key[0]}, image_id={key[1]}.")
        text = "" if pd.isna(row.word) else str(row.word).strip()
        refs[key] = text
    if malformed:
        example = ", ".join(malformed[:3])
        raise ValueError(f"words.csv contém {len(malformed)} caminhos sem chave reconhecida; exemplos: {example}")
    return refs


def _read_human_grades(config: PipelineConfig) -> dict[tuple[int, int], float]:
    path = config.human_notes_path
    if not path.is_file():
        LOGGER.info("Notas humanas ausentes; métricas de nota serão omitidas.")
        return {}
    frame = pd.read_csv(path)
    if "nota_referencia" not in frame and "nota_humana" in frame:
        frame = frame.rename(columns={"nota_humana": "nota_referencia"})
    required = {"lote", "image_id", "nota_referencia"}
    if not required.issubset(frame.columns):
        raise ValueError(f"{path.name} precisa conter: {', '.join(sorted(required))}.")
    if "origem_nota" in frame and frame["origem_nota"].astype(str).str.contains(
        r"SIMULADA|SINT[EÉ]TICA|DEMO", case=False, regex=True
    ).any():
        raise ValueError("Notas sintéticas/demo não podem ser usadas como referência humana.")

    frame["lote"] = pd.to_numeric(frame["lote"], errors="coerce")
    frame["image_id"] = pd.to_numeric(frame["image_id"], errors="coerce")
    frame["nota_referencia"] = pd.to_numeric(frame["nota_referencia"], errors="coerce")
    if frame[list(required)].isna().any().any():
        raise ValueError("notas_humanas.csv contém chaves ou notas ausentes/não numéricas.")
    if (frame["lote"] % 1 != 0).any() or (frame["image_id"] % 1 != 0).any():
        raise ValueError("notas_humanas.csv contém lote ou image_id não inteiro.")
    if (frame["lote"] < 0).any() or (frame["image_id"] < 0).any():
        raise ValueError("notas_humanas.csv contém lote ou image_id negativo.")
    if frame.duplicated(["lote", "image_id"]).any():
        raise ValueError("notas_humanas.csv contém chaves lote + image_id duplicadas.")
    if not frame["nota_referencia"].between(config.score_min, config.score_max).all():
        raise ValueError("notas_humanas.csv contém nota fora da escala configurada.")
    return {
        (int(row.lote), int(row.image_id)): float(row.nota_referencia)
        for row in frame[["lote", "image_id", "nota_referencia"]].itertuples(index=False)
    }


def read_sample_keys(path: Path) -> list[tuple[int, int]]:
    """Read the fixed benchmark sample (lote,image_id), keeping file order free of duplicates."""
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de amostra não encontrado: {path}")
    frame = pd.read_csv(path)
    if not {"lote", "image_id"}.issubset(frame.columns):
        raise ValueError(f"{path.name} precisa conter as colunas lote e image_id.")
    keys = [(int(row.lote), int(row.image_id)) for row in frame[["lote", "image_id"]].itertuples(index=False)]
    if len(keys) != len(set(keys)):
        raise ValueError(f"{path.name} contém chaves lote + image_id duplicadas.")
    return keys


def load_samples(config: PipelineConfig) -> list[Sample]:
    if not config.data_dir.is_dir():
        raise FileNotFoundError(f"Diretório de dados não encontrado: {config.data_dir}")
    words = _read_transcriptions(config.data_dir / "words.csv")
    grades = _read_human_grades(config)

    image_paths = sorted(
        path for path in config.data_dir.glob("Lote=*/imgs/*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS and path.stem.isdigit()
    )
    if not image_paths:
        raise ValueError(f"Nenhuma imagem Lote=*/imgs/<id> foi encontrada em {config.data_dir}.")

    samples: list[Sample] = []
    image_keys: set[tuple[int, int]] = set()
    for image_path in image_paths:
        match = re.fullmatch(r"Lote=(\d+)", image_path.parent.parent.name)
        if match is None:
            continue
        key = int(match.group(1)), int(image_path.stem)
        if key in image_keys:
            raise ValueError(f"Inventário contém imagens duplicadas para lote={key[0]}, image_id={key[1]}.")
        image_keys.add(key)
        text = words.get(key)
        samples.append(Sample(
            lote=key[0],
            image_id=key[1],
            image_path=image_path.resolve(),
            transcricao_referencia=text if text else None,
            nota_referencia=grades.get(key),
        ))

    grades_without_image = set(grades) - image_keys
    if grades_without_image:
        raise ValueError(f"notas_humanas.csv contém {len(grades_without_image)} referência(s) sem imagem local.")
    missing_text = sum(sample.transcricao_referencia is None for sample in samples)
    grade_count = sum(sample.nota_referencia is not None for sample in samples)
    LOGGER.info(
        "Dataset: %d imagens em %d lotes; %d sem texto de referência; %d com nota humana.",
        len(samples), len({sample.lote for sample in samples}), missing_text, grade_count,
    )
    if config.sample_file is not None:
        selected = set(read_sample_keys(config.sample_file))
        unknown = selected - image_keys
        if unknown:
            raise ValueError(f"{config.sample_file.name} contém {len(unknown)} chave(s) sem imagem local.")
        samples = [sample for sample in samples if sample.key in selected]
        LOGGER.info("Amostra fixa %s: %d respostas selecionadas.", config.sample_file.name, len(samples))
    if config.limit is not None:
        samples = samples[:config.limit]
        LOGGER.info("Limite aplicado: %d respostas selecionadas.", len(samples))
    return samples
