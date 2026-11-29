#!/usr/bin/env bash
# Runs the fixed-sample benchmark once per Qwen model, then the comparison table.
# Usage: utils/run_benchmark.sh [--gpu] [--with-8b] [extra pipeline args...]
# qwen3-vl:8b-instruct is exploratory: include it only after a pilot without OOM.
set -euo pipefail
# Git Bash on Windows would rewrite /workspace/... into C:/Program Files/Git/workspace/...
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."

compose=(docker compose -f compose.yaml)
models=(qwen3-vl:2b-instruct qwen3-vl:4b-instruct qwen2.5vl:3b)
extra=()
for arg in "$@"; do
  case "$arg" in
    --gpu) compose+=(-f compose.gpu.yaml) ;;
    --with-8b) models+=(qwen3-vl:8b-instruct) ;;
    *) extra+=("$arg") ;;
  esac
done

runs=()
for model in "${models[@]}"; do
  run="bench_$(echo "$model" | tr ':.' '__')"
  runs+=("/workspace/output/$run")
  echo "=== $model -> $run"
  "${compose[@]}" run --rm pipeline --grader-model "$model" --run-name "$run" \
    --sample-file benchmark_amostra.csv "${extra[@]}"
done

"${compose[@]}" run --rm --no-deps --entrypoint python pipeline -m pipeline.compare "${runs[@]}"
