# Estabilização, inspeção, nota por similaridade e benchmark Qwen

**Decisões de 21/11/2026:** a execução `all_lots_pipeline_01` foi descartada; tudo é refeito nesta máquina com a pipeline 0.2.0. Amostra fixa de 120 imagens com 2 repetições. A nota por similaridade mantém cabeçalho e `[ilegível]` no texto comparado.

## Diagnóstico

- As falhas `done_reason="length"` são **loops de repetição** da decodificação gulosa (temperatura 0). No teste de fumaça, a justificativa da correção direta repetiu "A resposta é bem escrita e apresenta uma boa estrutura e coerência" até 2.048 tokens. Sem `num_predict`, a execução anterior seguia até esgotar o contexto de 8.192 tokens, o que também explica tempo e memória excessivos.
- As fotos (mediana 8,9 MP) chegavam em resolução cheia. O encoder do Qwen3-VL as limita a 4 MP (`image_max_pixels=4194304`), cerca de 4 mil tokens visuais por imagem. Com o lado maior em 1.600 px, o prompt da imagem cai para ~1,9 mil tokens.
- O driver NVIDIA desta máquina (512.89, CUDA 11.6) não atende ao Ollama (CUDA 12); a inferência roda em CPU (~11 tokens/s no 2B).

## Etapas

1. **Estabilizar** — imagem redimensionada (`--max-image-side 1600`), `num_predict=2048`, `maxLength` na justificativa do corretor (800) e do juiz (600), nova tentativa com `repeat_penalty=1.15` para OCR em loop, `num_predict` dobrado para saída realmente longa, contexto +4.096 só para estouro de contexto, retries de 5/15/45 s para HTTP 500/EOF, Ollama fixado em 0.40.17 com `mem_limit` e reinício automático. Tesseract vazio tenta rotação por OSD e binarização `--psm 6`.
2. **Piloto das falhas** — `data/amostra_piloto_falhas.csv` (81 imagens) com o 2B e `--no-judge`; meta: nenhum `length` restante nem HTTP 500.
3. **Inspecionar** — `python -m pipeline.inspect_run` classifica cada OCR (`ok`, `vazia`, `truncada_*`, `loop`, `loop_truncada`, `alucinada`, `transporte`, `outro`) e lista os piores CER.
4. **Nota por similaridade** — Levenshtein por caractere sobre texto NFC, minúsculo e com espaços colapsados, convertido linearmente para 0–10; também similaridade por palavra, média por resposta e, na comparação, versão que conta falhas de OCR como 0.
5. **Benchmark** — `utils/run_benchmark.sh` roda `qwen3-vl:2b-instruct`, `qwen3-vl:4b-instruct` e `qwen2.5vl:3b` sobre `data/benchmark_amostra.csv` (40 `dificil` + 80 `representativo`, por lote, semente 42); `qwen3-vl:8b-instruct` só com `--with-8b` após piloto sem OOM. `python -m pipeline.compare` gera `benchmark_comparacao.csv`/`.md` por modelo, abordagem e estrato. Juiz `gemma3:4b`.

## Pendências

- Notas humanas do professor → `data/notas_humanas.csv` e rubrica real (`--real --rubric`).
- Surya OCR fica para uma rodada posterior (fora do Ollama).
- Atualizar o driver NVIDIA permitiria usar `compose.gpu.yaml` (4 GB de VRAM cabem o 2B).
