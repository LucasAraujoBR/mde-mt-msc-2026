#!/usr/bin/env bash
# Full sequence: failure pilot, benchmark without judge, inspection, judge pass, comparison.
# Usage: utils/run_all.sh [--gpu] [--from pilot|benchmark|judge] [--skip-failed]
# Progress in data/experiments/pipeline/run_all.log. Every stage resumes from its
# predictions.jsonl/judge.jsonl; --skip-failed does not retry keys already recorded as errors.
set -uo pipefail
# Git Bash on Windows would rewrite /workspace/... into C:/Program Files/Git/workspace/...
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."

compose=(docker compose -f compose.yaml)
bench=()
pipeline_args=()
start=pilot
while [ $# -gt 0 ]; do
  case "$1" in
    --gpu) compose+=(-f compose.gpu.yaml); bench+=(--gpu) ;;
    --from) start="$2"; shift ;;
    --skip-failed) bench+=(--skip-failed); pipeline_args+=(--skip-failed) ;;
    *) bench+=("$1") ;;
  esac
  shift
done
case "$start" in pilot|benchmark|judge) ;; *) echo "--from deve ser pilot, benchmark ou judge"; exit 2 ;; esac
inspect() { "${compose[@]}" run --rm --no-deps --entrypoint python pipeline -m pipeline.inspect_run "/workspace/output/$1"; }
stamp() { echo "=== $(date '+%F %T') $*"; }

"${compose[@]}" build pipeline
if [ "$start" = pilot ]; then
  stamp "piloto das falhas (qwen3-vl:2b-instruct)"
  "${compose[@]}" run --rm pipeline --run-name piloto_falhas_v02 --sample-file amostra_piloto_falhas.csv     --no-judge "${pipeline_args[@]}"
  inspect piloto_falhas_v02
fi

if [ "$start" != judge ]; then
  stamp "benchmark sem juiz"
  utils/run_benchmark.sh "${bench[@]}" --no-judge
  for run in bench_qwen3-vl_2b-instruct bench_qwen3-vl_4b-instruct bench_qwen2_5vl_3b; do inspect "$run"; done
fi

stamp "passada do juiz (retoma as mesmas execuções)"
utils/run_benchmark.sh "${bench[@]}"
stamp "fim"
