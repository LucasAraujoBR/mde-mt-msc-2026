# Docker Experiment Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Docker Compose application that runs all three handwritten-response approaches and validates them against human transcription, optional human grades, and two LLM judge conditions.

**Architecture:** A Python pipeline container owns data loading, Tesseract, orchestration, persistence, and metrics. It calls an Ollama container over the Compose network. Focused approach, validator, client, and storage classes share typed records; `main.py` wires them into one resumable full run.

**Tech Stack:** Python 3.12, pandas, Pillow, pytesseract, Tesseract `por`, Ollama HTTP API, Docker Compose, JSONL/JSON.

**Spec:** [2026-10-25-docker-experiment-pipeline-design.md](../specs/2026-10-25-docker-experiment-pipeline-design.md)

## Global Constraints

- The machine host needs Docker/Compose, not Tesseract, Python packages, or Ollama.
- Ollama runs on CPU inside Compose and stores model weights in a persistent named volume.
- The run default covers all discovered `data/Lote=*/imgs/` images and uses two repetitions.
- The three approaches share one rubric, score scale, text grader, and result schema.
- `words.csv` is used to calculate CER/WER for OCR outputs and is not passed to scoring approaches.
- Human grade metrics run only when validated real notes exist; synthetic notes are never labeled human.
- The judge compares all three approach pairs under visual and transcript-assisted conditions.
- Results are append-only and resumable by configuration hash; input data is mounted read-only.

## Review Focus

- A reference transcript is missing or blank for an image: count it, omit its OCR metric, and still run the approaches.
- `words.csv` has duplicate or malformed keys: reject ambiguous matches before model calls.
- Human notes are missing, duplicated, marked synthetic, or outside the configured scale: skip optional human-grade metrics or reject invalid supplied data; never report synthetic values as human validation.
- A model or Tesseract call fails: record the failed stage and continue other independent approaches; allow retry on resume.
- An interrupted run resumes with a changed rubric, model digest, input reference, or judge condition: detect the hash mismatch and refuse to mix results.

---

### Task 1: Define run configuration and shared records

**Files:**
- Create: `pipeline/__init__.py`
- Create: `pipeline/config.py`
- Create: `pipeline/types.py`

**Interfaces:**
- Produce `PipelineConfig` with dataset path, optional `notas_humanas.csv` path, output path, run name, grader model, judge model, Ollama URL, rubric, score bounds, repetitions, optional item limit, and `demo: bool`.
- Produce `Sample` with `lote: int`, `image_id: int`, `image_path: Path`, `transcricao_referencia: str | None`, and `nota_referencia: float | None`.
- Produce `ApproachResult` with sample key, repetition, approach name, transcript, score, justification, status, error, duration, input tokens, and output tokens.
- Produce `JudgeResult` with sample key, repetition, approach pair, condition, A/B order, preference, winner, justification, status, error, duration, and token counts.
- Defaults: grader `qwen3-vl:2b-instruct`, judge `gemma3:4b`, two repetitions, all matching images, and the notebook's provisional rubric with `demo=True`. Mark all outputs as demonstration until a real rubric and real human grades are configured.

- [ ] Create the package and dataclasses/enums in the listed files.
- [ ] Parse `--run-name`, `--repetitions`, `--limit`, `--rubric`, `--score-min`, `--score-max`, and `--resume` in a pure config factory callable by `main.py`.

### Task 2: Load and validate dataset references

**Files:**
- Create: `pipeline/data.py`

**Interfaces:**
- Implement `load_samples(config: PipelineConfig) -> list[Sample]`.
- Parse image keys only from `Lote=<integer>/imgs/<integer>.<supported image extension>`.
- Join `words.csv` by `(lote, image_id)`; allow extra reference rows without local images and report image/reference coverage.
- If `notas_humanas.csv` exists, accept `nota_referencia` or `nota_humana`; reject duplicate keys, null grades, synthetic origin markers, and grades outside the configured scale.
- A missing grade file leaves `nota_referencia=None`; it does not block OCR, scoring, OCR text validation, or judge comparisons.

- [ ] Implement deterministic image discovery, key extraction, and validated joins in `pipeline/data.py`.
- [ ] Keep source data read-only; return samples sorted by `(lote, image_id)`.

### Task 3: Add the Ollama client and common scoring operation

**Files:**
- Create: `pipeline/clients/__init__.py`
- Create: `pipeline/clients/ollama.py`
- Create: `pipeline/scoring.py`

**Interfaces:**
- Implement `OllamaClient.ensure_model(model: str) -> str` to check/pull the model and return its digest.
- Implement `OllamaClient.chat_text(model, prompt, schema=None) -> ModelResponse` and `OllamaClient.chat_image(model, prompt, image_bytes, schema=None) -> ModelResponse`.
- `ModelResponse` carries content, model digest/name, elapsed seconds, input tokens, and output tokens.
- Implement `score_text(client, config, transcript) -> ScoreResponse`; it validates JSON and returns numeric score, justification, and model usage metadata. It uses only rubric, score scale, and the supplied transcript.

- [ ] Implement local-network URL validation, Ollama readiness retries, model availability/pull, structured score parsing, token metadata, and call duration.
- [ ] Reject empty, truncated, nonnumeric, nonfinite, and out-of-range scores as explicit stage failures.

### Task 4: Implement one class per correction approach

**Files:**
- Create: `pipeline/approaches/__init__.py`
- Create: `pipeline/approaches/direct_multimodal.py`
- Create: `pipeline/approaches/model_ocr.py`
- Create: `pipeline/approaches/tesseract_ocr.py`

**Interfaces:**
- Each public class implements `run(sample: Sample, repetition: int) -> ApproachResult`.
- `DirectMultimodalApproach` sends the image and rubric to the grader vision model.
- `ModelOCRApproach` transcribes from the image, then calls `score_text`; it returns the OCR text with the grade result.
- `TesseractOCRApproach` runs `pytesseract.image_to_string(..., lang="por")`, then calls the same `score_text` as `ModelOCRApproach`.
- Approach names are stable strings: `direct_multimodal`, `model_ocr`, and `tesseract_ocr`.

- [ ] Implement each approach in its own module with independent stage errors and the shared result type.
- [ ] Ensure no approach receives `Sample.transcricao_referencia` or `Sample.nota_referencia` as model input.

### Task 5: Implement human reference metrics

**Files:**
- Create: `pipeline/validators/__init__.py`
- Create: `pipeline/validators/human_reference.py`

**Interfaces:**
- Implement `HumanReferenceValidator.evaluate(samples, results) -> HumanMetrics`.
- Calculate CER and WER for `model_ocr` and `tesseract_ocr` only, after lowercasing and collapsing whitespace; preserve punctuation and accents.
- Report both per-call values and means aggregated once per unique response.
- Calculate MAE, RMSE, bias, Pearson, and Spearman against real grades only when at least one valid human grade is present; omit correlation when sample count or variance is insufficient.
- Reject synthetic or demo-marked notes as a human-grade reference.

- [ ] Implement Levenshtein-based CER/WER and optional grade metrics, including coverage and excluded-reference counts.
- [ ] Label the human text benchmark separately from human score validation in the output schema.

### Task 6: Implement both LLM judge conditions

**Files:**
- Create: `pipeline/validators/visual_judge.py`
- Create: `pipeline/validators/transcript_assisted_judge.py`

**Interfaces:**
- Both classes implement `judge_pair(sample: Sample, left: ApproachResult, right: ApproachResult, repetition: int, order: tuple[str, str]) -> JudgeResult`.
- `VisualJudge` sends image, rubric, and anonymous A/B assessments only.
- `TranscriptAssistedJudge` sends the same content plus `Sample.transcricao_referencia` as reading aid; reject blank reference text.
- Both use the same schema and neutral prompt criteria; allowed outcomes are A, B, empate, and indeterminável.
- Judge a pair only when both approaches have successful scores; count pairs excluded because one approach failed.

- [ ] Implement identical candidate anonymization and order across the two conditions for the same pair and repetition.
- [ ] Keep the assisted condition explicitly labeled and include condition and transcript hash in run provenance.

### Task 7: Persist results and make stages resumable

**Files:**
- Create: `pipeline/storage.py`

**Interfaces:**
- Implement `RunStore(output_dir, config_hash)` with `write_manifest(config, model_digests, input_hashes)`, `append_prediction(result)`, `append_judge(result)`, and lookup methods for completed successful keys.
- Prediction resume key: `(lote, image_id, repetition, approach)`.
- Judge resume key: `(lote, image_id, repetition, pair, condition)`.
- Store run artifacts using `config.json`, `predictions.jsonl`, `human_metrics.json`, `judge.jsonl`, and `summary.json`.
- Include hashes of `words.csv` and image inputs in the manifest so changed references or images cannot silently reuse old records.

- [ ] Append each result immediately; preserve failures for audit and retry failed keys when resuming.
- [ ] Refuse to append when run name exists with a different config hash; do not rewrite completed results.

### Task 8: Orchestrate all approaches, metrics, and judge pairs

**Files:**
- Create: `pipeline/runner.py`

**Interfaces:**
- Implement `PipelineRunner.run(samples: list[Sample]) -> RunSummary`.
- Run each of three approaches for every sample and repetition, with stage-level resume.
- Judge pairs: `(direct_multimodal, model_ocr)`, `(direct_multimodal, tesseract_ocr)`, `(model_ocr, tesseract_ocr)`.
- Run both judge conditions for each pair; alternate A/B by deterministic hash of seed, key, and repetition, using the same order in both conditions.
- Compute human metrics from all successful OCR outputs and produce coverage/failure counts by approach and stage.

- [ ] Implement runner orchestration with independent error handling for each approach and judge call.
- [ ] Ensure a failed approach does not prevent other successful approaches on that image from being recorded or evaluated.

### Task 9: Add Docker Compose and single-command entry point

**Files:**
- Create: `compose.yaml`
- Create: `pipeline/Dockerfile`
- Create: `pipeline/requirements.txt`
- Create: `pipeline/main.py`
- Modify: `README.md`
- Modify: `docs/execucao_local.md`

**Interfaces:**
- `python -m pipeline.main` loads configuration, validates input coverage, ensures models, runs the pipeline, and prints the output directory and summary.
- Compose service `pipeline` builds Python 3.12 slim, installs dependencies from `pipeline/requirements.txt` plus `tesseract-ocr` and `tesseract-ocr-por`, mounts data read-only, and mounts run outputs writable.
- Compose service `ollama` uses a named persistent model volume and is reachable only on the Compose network.
- Document invocation as `docker compose run --rm pipeline`.

- [ ] Implement the image and Compose services, internal Ollama URL, readiness handling, persistent model volume, and output mounts.
- [ ] Update user documentation with first-run model downloads, CPU/runtime expectations, resume behavior, result paths, and the distinction between `words.csv` text validation and optional human-grade validation.

## Execution Note

This plan does not run the 764-image experiment. The full CPU run may make thousands of Ollama calls; execution should be started explicitly after implementation and configuration review. No test suite or test run is included unless requested.
