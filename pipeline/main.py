from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import asdict
from pathlib import Path

import pytesseract

from pipeline import __version__
from pipeline.approaches import (
    DirectMultimodalApproach,
    ModelOCRApproach,
    TesseractOCRApproach,
)
from pipeline.clients.ollama import OllamaClient
from pipeline.config import parse_config
from pipeline.data import load_samples
from pipeline.runner import PipelineRunner
from pipeline.storage import RunStore
from pipeline.types import RunSummary
from pipeline.validators.human_reference import HumanReferenceValidator
from pipeline.validators.transcript_assisted_judge import TranscriptAssistedJudge
from pipeline.validators.visual_judge import VisualJudge

LOGGER = logging.getLogger("pipeline")


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _input_hashes(config, samples) -> dict:
    images = []
    for sample in samples:
        relative = sample.image_path.relative_to(config.data_dir).as_posix()
        images.append({"path": relative, "sha256": _hash_file(sample.image_path)})
    words_path = config.data_dir / "words.csv"
    notes_path = config.human_notes_path
    return {
        "words.csv": _hash_file(words_path),
        "notas_humanas.csv": _hash_file(notes_path) if notes_path.is_file() else None,
        "images": images,
    }


def _configuration_hash(config, model_digests: dict[str, str], input_hashes: dict) -> str:
    parameters = asdict(config)
    parameters.pop("resume", None)
    # The selected images are already covered by input_hashes, and skipping the
    # judge or failed keys does not change predictions; neither should split a run.
    parameters.pop("sample_file", None)
    parameters.pop("run_judge", None)
    parameters.pop("retry_failed", None)
    # Keep compatibility with existing default-context manifests; non-default
    # context settings are part of the run identity.
    if parameters.get("ollama_num_ctx") == 8192:
        parameters.pop("ollama_num_ctx")
    payload = {
        "pipeline_version": __version__,
        "config": parameters,
        "model_digests": model_digests,
        "input_hashes": input_hashes,
    }
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def run(config=None) -> RunSummary:
    config = config or parse_config()
    if config.grader_model == config.judge_model:
        raise ValueError("Use modelos diferentes para correção e juiz.")
    languages = pytesseract.get_languages()
    if "por" not in languages:
        raise RuntimeError("Tesseract sem idioma português ('por'); reconstrua a imagem da pipeline.")
    LOGGER.info("Tesseract %s com idiomas %s", pytesseract.get_tesseract_version(), ", ".join(languages))
    if config.demo:
        LOGGER.warning("Rubrica de demonstração ativa; as notas não têm validação humana.")
    LOGGER.info("Carregando imagens e referências de %s", config.data_dir)
    samples = load_samples(config)
    if not samples:
        raise ValueError("Nenhuma resposta foi selecionada para a execução.")
    LOGGER.info("Carregadas %d imagens de %d lotes", len(samples), len({sample.lote for sample in samples}))
    LOGGER.info("Calculando hashes das imagens e referências humanas")
    input_hashes = _input_hashes(config, samples)

    client = OllamaClient(config.ollama_url, context_size=config.ollama_num_ctx,
                          num_predict=config.num_predict, repeat_penalty=config.repeat_penalty)
    LOGGER.info("Conferindo modelos no Ollama: corretor=%s, juiz=%s", config.grader_model, config.judge_model)
    model_digests = {
        config.grader_model: client.ensure_model(config.grader_model),
        config.judge_model: client.ensure_model(config.judge_model),
    }
    config_hash = _configuration_hash(config, model_digests, input_hashes)
    store = RunStore(config.output_dir, config_hash, resume=config.resume)
    approaches = [
        DirectMultimodalApproach(client, config),
        ModelOCRApproach(client, config),
        TesseractOCRApproach(client, config),
    ]
    judges = [VisualJudge(client, config), TranscriptAssistedJudge(client, config)]
    runner = PipelineRunner(
        config=config,
        approaches=approaches,
        judges=judges,
        human_validator=HumanReferenceValidator(),
        store=store,
        model_digests=model_digests,
        input_hashes=input_hashes,
    )
    LOGGER.info("Iniciando execução %s; resultados em %s", config.run_name, config.output_dir)
    return runner.run(samples)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    summary = run()
    print(json.dumps(asdict(summary), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
