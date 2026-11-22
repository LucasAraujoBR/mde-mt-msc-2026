# Pipeline Stability and Similarity Scoring Plan

> **For agentic workers:** Implement task by task in this session. The developer instruction prohibits adding or running tests unless the user requests testing/verification.

**Goal:** Improve Ollama failure handling and resumability, document all failures in `all_lots_pipeline_01`, and add a text-similarity score mapped to the configured grade scale.

**Architecture:** Keep request handling in `OllamaClient`, retry policy in the pipeline boundary, and character similarity as a deterministic scoring utility. Preserve successful OCR transcripts when downstream grading fails, and treat failed inference keys as resumable. Record a concise audit of the existing run without rewriting its raw records.

**Tech Stack:** Python 3, Ollama HTTP API, JSONL run artifacts, Docker Compose.

**Spec:** Approved in chat on 2026-11-16: handle `done_reason="length"` as a recoverable failure with bounded retries; keep resume behavior for unsuccessful keys; reduce memory pressure through sequential requests/configurable context; define Levenshtein character similarity normalized for Unicode, case, and whitespace; empty output scores 0; linearly map similarity to configured score bounds.

## Global Constraints

- Do not alter user-owned data, existing prediction/judge records, or unrelated dirty workspace files.
- Do not interpret `done_reason="length"` as proof of a context limit; the API only reports a length stop.
- Report the 75 image-level missing OCR cases separately from 220 failed OCR calls and downstream grading failures.
- Do not run tests unless requested by the user.

## Review Focus

- A length-stopped response remains an error and is retried only a bounded number of times.
- Empty OCR output maps to similarity 0 and the configured minimum grade.
- Unicode-equivalent text, case differences, and repeated whitespace normalize consistently.
- A saved transcript remains available if later text grading fails.
- Re-running the old run with changed config must not silently mix new outputs into its immutable manifest.

## Tasks

### Task 1: Audit existing run failures and outputs

**Files:** Create an audit document under `docs/`; read `predictions.jsonl`, `judge.jsonl`, `summary.json`, relevant image files, and available run documentation.

- [x] Reconcile all 773 inference errors and 154 judge errors by stage and API failure class.
- [x] List the 75 image keys without any successful model OCR transcript; distinguish OCR failures from text-grading failures.
- [x] Visually inspect the 16 empty Tesseract outputs and document only observable image properties, not assumed causes.
- [x] Review transcript examples and define any retry rationale using the recorded length/error patterns.

### Task 2: Recoverable Ollama requests and memory configuration

**Files:** Modify `pipeline/clients/ollama.py`, `pipeline/config.py`, `pipeline/runner.py`, `compose.yaml`, and the local execution guide.

- [x] Preserve stop reason and distinguish length stops from empty responses in error messages.
- [x] Add bounded retries for transient runner/EOF failures and length stops; keep final failure rows resumable.
- [x] Expose context size as a config value and use serialized calls (`OLLAMA_NUM_PARALLEL=1`).
- [x] Ensure downstream text-grading failure does not erase or misclassify an already generated transcript.

### Task 3: Character similarity and grade conversion

**Files:** Create `pipeline/similarity.py`; modify scoring/data configuration as required; document the metric.

- [x] Normalize Unicode with NFC, lowercase, and collapse whitespace while preserving accents and punctuation.
- [x] Compute `similarity = max(0, 1 - levenshtein_distance / max(len(reference), len(candidate)))`; an empty candidate receives 0.
- [x] Convert to `score_min + similarity * (score_max - score_min)`; clamp to configured bounds.
- [x] Make missing reference distinguishable from a zero score.

### Task 4: Update project-facing results and operating instructions

**Files:** Update the audit, `docs/execucao_local.md`, and relevant project context documents.

- [x] Explain when and how to resume failed rows without re-running successful rows.
- [x] State the similarity scale, preprocessing, formula, conversion, and scientific limitation that this score measures textual resemblance rather than pedagogical correctness.
- [x] Do not launch the resumed full experiment without explicit direction; provide the exact command for the user to run.

**Execution note:** No tests were added or run, per developer instruction. Full experiment was not launched.
