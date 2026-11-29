# Correção automática de respostas manuscritas

Projeto desenvolvido no âmbito das disciplinas de **Mineração de Dados Educacionais** e **Mineração de Texto**, do mestrado do **PPGIA/UFRPE**, turma de 2026.

## Objetivo

O projeto compara três caminhos para corrigir automaticamente respostas manuscritas:

1. enviar a imagem diretamente a um modelo multimodal, que interpreta a resposta e atribui uma nota;
2. transcrever a imagem com um modelo visual e atribuir a nota usando apenas a transcrição;
3. transcrever a imagem com OCR clássico (Tesseract) e atribuir a nota usando apenas a transcrição.

As transcrições geradas são comparadas ao texto humano validado em `words.csv`. As notas serão comparadas às notas de avaliadores humanos quando `data/notas_humanas.csv` estiver disponível. A análise também considera o juiz LLM em condições visual e assistida pela transcrição validada.

## Dados disponíveis

O diretório `data/` contém:

- imagens JPEG organizadas por lote em `data/Lote=*/imgs/`;
- transcrições humanas validadas em `data/words.csv`;
- uma versão em planilha das transcrições em `data/words.xlsx`.

Na inspeção inicial, foram encontradas 764 imagens e 975 transcrições. Todas as imagens disponíveis possuem uma transcrição correspondente. Também existem 211 transcrições de lotes que não estão presentes no conjunto atual de imagens.

As notas dos avaliadores humanos ainda precisam ser adicionadas ao projeto. Elas deverão ser associadas a cada resposta por meio da chave formada por `lote` e `image_id`.

## Estrutura do projeto

```text
.
├── data/
│   ├── Lote=*/imgs/*.jpeg
│   ├── words.csv
│   ├── words.xlsx
│   └── notas_sinteticas_demo.csv
├── docs/
│   └── project.md
├── notebooks/
│   ├── 01_entendimento_dos_dados.ipynb
│   ├── 02_experimento_correcao.ipynb
│   └── 03_resultados_juiz.ipynb
├── pipeline/
│   ├── approaches/
│   ├── validators/
│   └── main.py
├── compose.yaml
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

## Situação atual

A pipeline 0.2.0 corrige as falhas da primeira execução completa: os erros por comprimento eram loops de repetição da decodificação gulosa, agravados pelas fotos enviadas em resolução cheia. O plano em andamento está em [docs/superpowers/plans/2026-11-21-estabilizacao-e-benchmark-qwen.md](docs/superpowers/plans/2026-11-21-estabilizacao-e-benchmark-qwen.md).

O benchmark compara `qwen3-vl:2b-instruct` (linha de base), `qwen3-vl:4b-instruct`, `qwen2.5vl:3b` e, de forma exploratória, `qwen3-vl:8b-instruct` na amostra fixa `data/benchmark_amostra.csv`:

```bash
utils/run_benchmark.sh            # acrescente --with-8b e/ou --gpu quando aplicável
```

Ainda faltam as notas humanas (`data/notas_humanas.csv`) e a rubrica real. O Surya OCR fica para uma rodada posterior.




# Novo modelo para testar https://huggingface.co/datalab-to/surya-ocr-2.5 e continuar benchmark apenas com os modelos qwen que mostrei para o professor. Ele também ficou de me mandar as notas. Vou seguir ajustando os modelos, testando novos parametros e o juiz. Alem disso ajustar os que tiverram erro no meu processamento 



- [Qwen3-VL no Ollama](https://ollama.com/library/qwen3-vl) — tags, tamanhos, capacidades visuais e runtime mínimo publicado.
- [GLM-OCR no Ollama](https://ollama.com/library/glm-ocr) — OCR multimodal e tags disponíveis.
- [Qwen2.5-VL no Ollama](https://ollama.com/library/qwen2.5vl) — variantes 3B/7B e compreensão de documentos.
- [Gemma 3 no Ollama](https://ollama.com/library/gemma3) — variantes multimodais e janela de contexto.
- [MiniCPM-V 4.6 no Ollama](https://ollama.com/library/minicpm-v4.6) — foco em execução de borda e suporte ao Ollama.
- [DeepSeek-OCR no Ollama](https://ollama.com/library/deepseek-ocr) — OCR especializado e requisito de versão.
- [Llama 3.2 Vision no Ollama](https://ollama.com/library/llama3.2-vision) — tamanhos e idioma documentado para entrada multimodal.
- [Mistral Small 3.1 no Ollama](https://ollama.com/library/mistral-small3.1) — tamanho e modalidade.
