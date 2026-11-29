from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass
from pathlib import Path


DEMO_RUBRIC = (
    "Rubrica de demonstração, sem validade para o estudo: atribua de 0 a 10 "
    "considerando adequação ao tema, clareza e coerência do texto."
)


@dataclass(frozen=True)
class PipelineConfig:
    data_dir: Path
    output_root: Path
    run_name: str
    grader_model: str
    judge_model: str
    ollama_url: str
    ollama_num_ctx: int
    num_predict: int
    repeat_penalty: float | None
    max_image_side: int | None
    rubric: str
    score_min: float
    score_max: float
    repetitions: int
    limit: int | None
    demo: bool
    seed: int
    resume: bool
    human_notes_path: Path
    sample_file: Path | None = None
    run_judge: bool = True
    retry_failed: bool = True

    @property
    def output_dir(self) -> Path:
        return self.output_root / self.run_name


def parse_config(argv: list[str] | None = None) -> PipelineConfig:
    parser = argparse.ArgumentParser(description="Executa o experimento completo de respostas manuscritas.")
    parser.add_argument("--run-name", default=os.getenv("PIPELINE_RUN_NAME", "all_lots_pipeline_01"))
    parser.add_argument("--repetitions", type=int, default=int(os.getenv("PIPELINE_REPETITIONS", "2")))
    parser.add_argument("--limit", type=int, default=None, help="Limita respostas após ordenar por lote e id.")
    parser.add_argument("--rubric", default=os.getenv("PIPELINE_RUBRIC", DEMO_RUBRIC))
    parser.add_argument("--score-min", type=float, default=float(os.getenv("PIPELINE_SCORE_MIN", "0")))
    parser.add_argument("--score-max", type=float, default=float(os.getenv("PIPELINE_SCORE_MAX", "10")))
    parser.add_argument("--data-dir", type=Path, default=Path(os.getenv("PIPELINE_DATA_DIR", "data")))
    parser.add_argument("--output-root", type=Path,
                        default=Path(os.getenv("PIPELINE_OUTPUT_DIR", "data/experiments/pipeline")))
    parser.add_argument("--grader-model", default=os.getenv("PIPELINE_GRADER_MODEL", "qwen3-vl:2b-instruct"))
    parser.add_argument("--judge-model", default=os.getenv("PIPELINE_JUDGE_MODEL", "gemma3:4b"))
    parser.add_argument("--ollama-url", default=os.getenv("OLLAMA_URL", "http://ollama:11434"))
    parser.add_argument("--ollama-num-ctx", type=int, default=int(os.getenv("OLLAMA_NUM_CTX", "8192")),
                        help="Contexto inicial do Ollama; em done_reason=length há uma tentativa com +4096.")
    parser.add_argument("--num-predict", type=int, default=int(os.getenv("OLLAMA_NUM_PREDICT", "2048")),
                        help="Máximo de tokens gerados por chamada; evita loops até esgotar o contexto.")
    parser.add_argument("--repeat-penalty", type=float,
                        default=float(os.environ["OLLAMA_REPEAT_PENALTY"]) if os.getenv("OLLAMA_REPEAT_PENALTY") else None,
                        help="Penalidade de repetição enviada ao Ollama; omitida usa o padrão do modelo.")
    parser.add_argument("--max-image-side", type=int, default=int(os.getenv("PIPELINE_MAX_IMAGE_SIDE", "1600")),
                        help="Lado maior, em pixels, das imagens enviadas aos modelos; 0 mantém a resolução original.")
    parser.add_argument("--sample-file", type=Path,
                        default=Path(os.environ["PIPELINE_SAMPLE_FILE"]) if os.getenv("PIPELINE_SAMPLE_FILE") else None,
                        help="CSV com lote,image_id da amostra fixa; caminhos relativos partem do diretório de dados.")
    parser.add_argument("--no-judge", dest="run_judge", action="store_false",
                        help="Executa só as abordagens e as métricas de transcrição.")
    parser.add_argument("--skip-failed", dest="retry_failed", action="store_false",
                        help="Na retomada, não tenta de novo chaves que já terminaram com erro.")
    parser.add_argument("--seed", type=int, default=int(os.getenv("PIPELINE_SEED", "42")))
    parser.add_argument("--real", action="store_true", help="Marca a rubrica como real, não de demonstração.")
    resume = parser.add_mutually_exclusive_group()
    resume.add_argument("--resume", dest="resume", action="store_true", help="Retoma etapas bem-sucedidas (padrão).")
    resume.add_argument("--no-resume", dest="resume", action="store_false", help="Exige uma pasta de saída nova.")
    parser.set_defaults(resume=True)
    args = parser.parse_args(argv)

    if args.repetitions < 1:
        parser.error("--repetitions precisa ser maior que zero.")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit precisa ser maior que zero.")
    if not args.rubric.strip():
        parser.error("A rubrica não pode estar vazia.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", args.run_name):
        parser.error("--run-name deve conter até 80 letras, números, hífens ou sublinhados.")
    if args.score_max <= args.score_min:
        parser.error("--score-max precisa ser maior que --score-min.")
    if args.ollama_num_ctx < 1024 or args.ollama_num_ctx > 12288:
        parser.error("--ollama-num-ctx deve ficar entre 1024 e 12288; a tentativa adicional pode usar até 16384.")
    if args.num_predict < 256:
        parser.error("--num-predict precisa ser pelo menos 256.")
    if args.repeat_penalty is not None and not 0.5 <= args.repeat_penalty <= 2.0:
        parser.error("--repeat-penalty deve ficar entre 0.5 e 2.0.")
    if args.max_image_side < 0 or 0 < args.max_image_side < 448:
        parser.error("--max-image-side deve ser 0 (original) ou pelo menos 448.")
    if args.limit is not None and args.sample_file is not None:
        parser.error("Use --limit ou --sample-file, não ambos.")
    if args.real and args.rubric == DEMO_RUBRIC:
        parser.error("Informe uma rubrica real com --rubric ou PIPELINE_RUBRIC ao usar --real.")

    data_dir = args.data_dir.expanduser().resolve()
    output_root = args.output_root.expanduser().resolve()
    sample_file = None
    if args.sample_file is not None:
        sample_file = args.sample_file.expanduser()
        if not sample_file.is_absolute() and not sample_file.is_file():
            sample_file = data_dir / sample_file
        sample_file = sample_file.resolve()
    return PipelineConfig(
        data_dir=data_dir,
        output_root=output_root,
        run_name=args.run_name,
        grader_model=args.grader_model,
        judge_model=args.judge_model,
        ollama_url=args.ollama_url.rstrip("/"),
        ollama_num_ctx=args.ollama_num_ctx,
        num_predict=args.num_predict,
        repeat_penalty=args.repeat_penalty,
        max_image_side=args.max_image_side or None,
        rubric=args.rubric.strip(),
        score_min=args.score_min,
        score_max=args.score_max,
        repetitions=args.repetitions,
        limit=args.limit,
        demo=not args.real,
        seed=args.seed,
        resume=args.resume,
        human_notes_path=data_dir / "notas_humanas.csv",
        sample_file=sample_file,
        run_judge=args.run_judge,
        retry_failed=args.retry_failed,
    )
