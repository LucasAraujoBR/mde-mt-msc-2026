# Correção automática de respostas manuscritas

Projeto desenvolvido no âmbito das disciplinas de **Mineração de Dados Educacionais** e **Mineração de Texto**, do mestrado do **PPGIA/UFRPE**, turma de 2026.

## Objetivo

O projeto compara três caminhos para corrigir automaticamente respostas manuscritas:

1. enviar a imagem diretamente a um modelo multimodal, que interpreta a resposta e atribui uma nota;
2. transcrever a imagem com um modelo visual e atribuir a nota usando apenas a transcrição;
3. transcrever a imagem com OCR clássico (Tesseract) e atribuir a nota usando apenas a transcrição.

As transcrições geradas são comparadas ao texto humano validado em `words.csv`. As notas são comparadas às de dois avaliadores humanos, que corrigiram as redações com a rubrica do ENEM (`data/Redacoes_notas_completo.xlsx`). A análise também considera o juiz LLM em condições visual e assistida pela transcrição validada.

## Dados disponíveis

O diretório `data/` contém:

- imagens JPEG organizadas por lote em `data/Lote=*/imgs/`;
- transcrições humanas validadas em `data/words.csv`;
- uma versão em planilha das transcrições em `data/words.xlsx`;
- as notas humanas em `data/Redacoes_notas_completo.xlsx`.

Na inspeção inicial, foram encontradas 764 imagens e 975 transcrições. Todas as imagens disponíveis possuem uma transcrição correspondente. Também existem 211 transcrições de lotes que não estão presentes no conjunto atual de imagens.

As notas humanas seguem a escala do ENEM: cinco competências de 0 a 200 cada, total de 0 a 1000. Cada redação foi corrigida por dois avaliadores (`r1_*` e `r2_*`); `nota_final` é a média dos dois. A associação com as imagens usa `lote_id` e `img_id`. O par `Lote=19/9` aparece duas vezes, com a mesma `nota_final`.

## Estrutura do projeto

```text
.
├── data/
│   ├── Lote=*/imgs/*.jpeg
│   ├── words.csv
│   ├── words.xlsx
│   ├── Redacoes_notas_completo.xlsx
│   ├── notas_sinteticas_demo.csv
│   ├── benchmark_amostra.csv
│   └── amostra_piloto_falhas.csv
├── docs/
├── notebooks/
│   ├── 01_entendimento_dos_dados.ipynb
│   ├── 02_experimento_correcao.ipynb
│   └── 03_resultados_juiz.ipynb
├── pipeline/
│   ├── approaches/
│   ├── validators/
│   ├── main.py
│   ├── compare.py
│   ├── inspect_run.py
│   └── regrade.py
├── utils/
│   ├── build_benchmark_sample.py
│   ├── run_benchmark.sh
│   ├── run_all.sh
│   └── compare_human_grades.py
├── slide/
├── compose.yaml
├── compose.gpu.yaml
├── requirements.txt
└── README.md
```

## Notebook inicial

O notebook [01_entendimento_dos_dados.ipynb](notebooks/01_entendimento_dos_dados.ipynb) faz o inventário e a verificação inicial dos dados. Ele permite consultar:

- quantidade de imagens por lote;
- dimensões, formato, modo de cor e tamanho dos arquivos;
- orientação EXIF e imagens que precisam de rotação;
- imagens com resolução ou proporção atípica;
- duplicatas exatas;
- IDs não sequenciais e chaves duplicadas;
- cobertura das transcrições;
- equivalência entre `words.csv` e `words.xlsx`;
- possíveis arquivos ou colunas de notas humanas.

## Pipeline executável sem dependências locais

Com Docker Compose, o pipeline instala Tesseract e roda Ollama dentro dos containers. No host, é necessário ter Docker/Compose; não é preciso instalar Python, Tesseract ou Ollama.

```bash
docker compose run --rm pipeline
```

O comando executa todas as imagens disponíveis. A primeira execução baixa os modelos para um volume Docker persistente; no Mac, o Ollama do container usa CPU.

## Abrir os notebooks manualmente (opcional)

O ambiente virtual não faz parte do repositório. Para criar um ambiente local:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

No macOS com Homebrew, instale o Ollama e baixe o modelo visual leve:

```bash
brew install ollama
ollama serve
```

Deixe `ollama serve` aberto. Em outro terminal:

```bash
ollama pull qwen3-vl:2b-instruct
ollama list
jupyter lab
```

O modelo ocupa cerca de 1,9 GB para download; a memória usada na inferência é maior. O Ollama deve ficar acessível somente em `127.0.0.1:11434`. Abra os notebooks em ordem no Jupyter.

O procedimento completo e os resultados do piloto estão em [docs/execucao_local.md](docs/execucao_local.md).

O [relatório de avanços](docs/relatorio_avancos_2026-10-12.md) reúne as decisões metodológicas, os resultados do piloto e os pontos pendentes para discussão com o orientador.

O [notebook 02](notebooks/02_experimento_correcao.ipynb) compara a correção direta da imagem com a correção da transcrição produzida pelo modelo. O padrão cobre as 764 imagens disponíveis em 23 lotes, com duas repetições. A demonstração usa notas aleatórias marcadas como `SIMULADA_ALEATORIA`; elas **não são avaliações humanas nem validam a qualidade das notas**. O OCR, por outro lado, é comparado à transcrição humana validada em `words.csv`.

`EXECUTAR_LOCAL` já está em `True`: ao executar o notebook, ele usa o Ollama local. A execução padrão gera até 4.584 inferências nas três etapas para as 764 imagens e duas repetições. Chamadas bem-sucedidas da mesma configuração são reaproveitadas. O custo de API é zero; energia e hardware não são contabilizados.

Para o estudo real, use `MODO_DEMONSTRACAO = False`, crie `data/notas_humanas.csv` com `lote,image_id,nota_referencia` (a coluna `nota_humana` também é aceita) e preencha a rubrica e a escala reais. Os resultados locais são gravados em `data/experiments/` e ignorados pelo Git.

O [notebook 03](notebooks/03_resultados_juiz.ipynb) lê os registros do notebook 02 e compara duas condições do juiz: visual e assistida pelo texto validado de `words.csv`. Esse texto ajuda a leitura, mas não fornece notas nem rótulos de preferência.

## Pipeline completa em Docker Compose

A pipeline executa as três abordagens, calcula CER/WER contra `words.csv` e compara cada par de abordagens nas duas condições do juiz. Tesseract com idioma português e Ollama ficam nos containers; os modelos são baixados na primeira execução e guardados em um volume persistente. No Mac, a inferência do container Ollama roda por CPU e pode levar bastante tempo.

```bash
docker compose run --rm pipeline
```

O padrão usa todas as imagens pareadas disponíveis e duas repetições. Para uma execução menor, por exemplo:

```bash
docker compose run --rm pipeline --run-name demo_3 --limit 3
```

Os resultados ficam em `data/experiments/pipeline/<run_name>/`. A rubrica padrão é de demonstração e fica marcada como tal. Para avaliar notas com referência humana, forneça `data/notas_humanas.csv` e uma rubrica real:

```bash
docker compose run --rm pipeline --real --rubric "Critérios reais de correção" --run-name estudo_01
```

`words.csv` valida transcrições; métricas de notas humanas só aparecem quando há notas reais correspondentes.

## Avaliação planejada

As notas automáticas serão comparadas às notas humanas usando métricas como correlação de Pearson ou Spearman, ICC, MAE, RMSE, viés médio e análise de Bland–Altman.

Também serão registrados:

- número de inferências locais e consumo de tokens;
- custo de API por resposta e por pipeline (zero no backend local);
- tempo total e tempo de cada etapa;
- variação das notas em execuções repetidas.

Antes dos testes com os modelos, as imagens devem ser normalizadas quanto à orientação EXIF. Imagens duplicadas, muito longas, de baixa resolução ou em escala de cinza devem ser identificadas para análise específica.

## Resultados do benchmark Qwen (pipeline 0.2.0)

A pipeline 0.2.0 corrige as falhas da primeira execução completa: os erros por comprimento eram loops de repetição da decodificação gulosa, agravados pelas fotos enviadas em resolução cheia. O plano da rodada está em [docs/superpowers/plans/2026-11-21-estabilizacao-e-benchmark-qwen.md](docs/superpowers/plans/2026-11-21-estabilizacao-e-benchmark-qwen.md).

A amostra fixa [data/benchmark_amostra.csv](data/benchmark_amostra.csv) tem 120 imagens: 40 do estrato `dificil` (imagens que falharam na primeira execução) e 80 do estrato `representativo` (sorteadas por lote, proporcionalmente). Cada modelo corretor rodou duas repetições (240 chamadas por abordagem), com `gemma3:4b` como juiz. A execução terminou em 29/11/2026, somente em CPU.

### Transcrição (abordagem `model_ocr`, todos os estratos)

| Modelo | Falhas de OCR | Loops | CER | WER | Similaridade* | Tempo médio (s) |
|---|---|---|---|---|---|---|
| `qwen3-vl:2b-instruct` | 2,9% | 7 | **0,156** | **0,309** | **0,826** | 85,1 |
| `qwen2.5vl:3b` | 0,8% | 2 | 0,199 | 0,339 | 0,796 | **49,6** |
| `qwen3-vl:4b-instruct` | 0,8% | 2 | 0,320 | 0,457 | 0,732 | 104,6 |
| Tesseract (referência) | 0,0% | 0 | 0,672 | 0,969 | 0,344 | 10,2 |

\* Similaridade com a transcrição de `words.csv`, contando cada falha de OCR como 0.

No estrato `representativo`, o `qwen3-vl:2b-instruct` tem CER de 0,109 e o `qwen2.5vl:3b`, de 0,131. No estrato `dificil`, os valores sobem para 0,253 e 0,339. Nenhum modelo falhou na correção direta da imagem (`direct_multimodal`).

Principais conclusões:

- O `qwen3-vl:2b-instruct` transcreve melhor. Ele também concentra a maior parte dos loops que ainda restam (7 de 240 chamadas).
- O `qwen2.5vl:3b` fica perto em qualidade, é o mais estável e o mais rápido dos três.
- O `qwen3-vl:4b-instruct` é pior e mais lento que o 2b nesta tarefa: o tamanho maior não melhorou a transcrição.
- O Tesseract fica muito abaixo dos modelos visuais em letra manuscrita.

### Juiz LLM

Na condição `visual`, o juiz escolhe a resposta apresentada na posição A em cerca de 97% dos casos. Por isso, ele divide os votos quase meio a meio até no par `model_ocr` × `tesseract_ocr`, embora o CER do Tesseract seja muito maior. **Os votos dessa condição não devem ser usados como evidência.**

Na condição `assistido_transcricao`, o juiz discrimina. Ele prefere `model_ocr` ao Tesseract (129–147 contra 73–95 votos, conforme o modelo corretor) e `direct_multimodal` ao Tesseract (150–167 contra 61–77). Os votos entre `direct_multimodal` e `model_ocr` ficam próximos do empate. A concordância entre as duas condições fica entre 70% e 76%.

### Notas comparadas às dos avaliadores humanos (rubrica ENEM)

As notas do benchmark original usaram uma rubrica de demonstração (0 a 10). Para compará-las às notas humanas, `pipeline.regrade` refez apenas a etapa de correção com as cinco competências do ENEM e o tema de cada redação. As abordagens `model_ocr` e `tesseract_ocr` reaproveitaram as transcrições já gravadas; `direct_multimodal` reenviou a imagem. Foi feita uma repetição por modelo nas 120 imagens da amostra, com 1.075 chamadas e nenhum erro.

A referência é a `nota_final` humana. A primeira linha compara um avaliador com o outro e mostra quanto dois humanos concordam entre si.

| Corretor | Abordagem | Spearman | MAE | Viés |
|---|---|---|---|---|
| Avaliador 1 × avaliador 2 | — | 0,43 | 179 | +58 |
| `qwen3-vl:4b-instruct` | `direct_multimodal` | **0,43** | **158** | −63 |
| `qwen2.5vl:3b` | `direct_multimodal` | 0,41 | 433 | +433 |
| `qwen3-vl:4b-instruct` | `model_ocr` | 0,40 | 250 | −221 |
| `qwen3-vl:2b-instruct` | `model_ocr` | 0,36 | 188 | −74 |
| `qwen2.5vl:3b` | `model_ocr` | 0,35 | 238 | **+2** |
| `qwen3-vl:2b-instruct` | `direct_multimodal` | 0,13 | 356 | +355 |
| Todos os modelos | `tesseract_ocr` | ≈ 0 | 406–427 | ≈ −400 |

MAE e viés estão na escala de 0 a 1000. A `nota_final` humana tem média de 434 e desvio-padrão de 203 nessa amostra.

Principais conclusões:

- O `qwen3-vl:4b-instruct` corrigindo pela imagem é a melhor configuração: ordena as redações tanto quanto um avaliador concorda com o outro e tem o menor erro médio. Na competência 5 (proposta de intervenção), chega a ρ 0,48, contra 0,47 entre os humanos.
- O `qwen2.5vl:3b` pela imagem ordena bem, mas dá notas muito altas. Uma calibração de escala poderia corrigir o viés sem mudar a ordenação.
- Com a transcrição do próprio modelo, os três ficam entre ρ 0,35 e 0,40; o `qwen2.5vl:3b` acerta a média humana.
- O `qwen3-vl:2b-instruct` pela imagem dá quase a mesma nota para todas as redações (desvio-padrão de 43).
- O Tesseract não serve para dar nota: a transcrição ilegível leva a notas perto de zero.

Os resultados vêm de uma repetição em 120 imagens, e a concordância entre os próprios avaliadores é baixa. Diferenças de poucos centésimos entre modelos não são significativas. Na mesma comparação com a rubrica de demonstração, o `qwen3-vl:4b-instruct` pela imagem tinha ρ 0,41 e viés de +135; com a rubrica ENEM, o viés caiu para −63.

### Como reproduzir

```bash
utils/run_all.sh                       # piloto, benchmark, inspeção, juiz e comparação
utils/run_all.sh --from judge --skip-failed   # retoma apenas a etapa do juiz
```

Use `--gpu` quando houver GPU NVIDIA. A comparação fica em `data/experiments/pipeline/benchmark_comparacao.md`; os votos do juiz ficam em `judge_vote_counts`, no `summary.json` de cada `bench_*`.

A reavaliação com a rubrica ENEM e a comparação com as notas humanas rodam sobre os resultados do benchmark, sem refazer o OCR:

```bash
export MSYS_NO_PATHCONV=1   # só no Git Bash do Windows
docker compose run --rm --no-deps -v ./pipeline:/app/pipeline:ro --entrypoint python pipeline   -m pipeline.regrade /workspace/output/bench_qwen3-vl_2b-instruct /workspace/output/bench_qwen2_5vl_3b   /workspace/output/bench_qwen3-vl_4b-instruct
docker run --rm -v "$PWD:/workspace" -w /workspace --entrypoint python mde-mt-pipeline:latest   utils/compare_human_grades.py --enem
```

A reavaliação leva cerca de 11 horas em CPU e grava `regrade_enem.jsonl` em cada `bench_*`, retomando de onde parou. A tabela completa, por estrato e por competência, fica em `data/experiments/pipeline/notas_humanas_comparacao_enem.md`.

## Próximos passos

- Calibrar a escala das notas pela imagem (sobretudo do `qwen2.5vl:3b`) e repetir a reavaliação ENEM com duas repetições.
- Estender a comparação com as notas humanas às 764 redações, a partir do melhor modelo.
- Corrigir o viés de posição do juiz na condição visual (por exemplo, alternar a ordem A/B e exigir consistência) ou trocar o modelo juiz.
- Reduzir os loops restantes do `qwen3-vl:2b-instruct` e testar novos parâmetros de decodificação.
- Avaliar o [Surya OCR](https://huggingface.co/datalab-to/surya-ocr-2.5) como alternativa de OCR em uma rodada posterior.

## Referências de modelos

- [Qwen3-VL no Ollama](https://ollama.com/library/qwen3-vl) — tags, tamanhos, capacidades visuais e runtime mínimo publicado.
- [GLM-OCR no Ollama](https://ollama.com/library/glm-ocr) — OCR multimodal e tags disponíveis.
- [Qwen2.5-VL no Ollama](https://ollama.com/library/qwen2.5vl) — variantes 3B/7B e compreensão de documentos.
- [Gemma 3 no Ollama](https://ollama.com/library/gemma3) — variantes multimodais e janela de contexto.
- [MiniCPM-V 4.6 no Ollama](https://ollama.com/library/minicpm-v4.6) — foco em execução de borda e suporte ao Ollama.
- [DeepSeek-OCR no Ollama](https://ollama.com/library/deepseek-ocr) — OCR especializado e requisito de versão.
- [Llama 3.2 Vision no Ollama](https://ollama.com/library/llama3.2-vision) — tamanhos e idioma documentado para entrada multimodal.
- [Mistral Small 3.1 no Ollama](https://ollama.com/library/mistral-small3.1) — tamanho e modalidade.
