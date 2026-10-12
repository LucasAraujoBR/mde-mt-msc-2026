# Correção automática de respostas manuscritas

Projeto desenvolvido no âmbito das disciplinas de **Mineração de Dados Educacionais** e **Mineração de Texto**, do mestrado do **PPGIA/UFRPE**, turma de 2026.

## Objetivo

O projeto compara dois caminhos para corrigir automaticamente respostas manuscritas:

1. enviar a imagem diretamente a um modelo multimodal, que interpreta a resposta e atribui uma nota;
2. transcrever a imagem para texto e atribuir a nota usando apenas a transcrição.

Os resultados serão comparados às notas de avaliadores humanos. A análise considera concordância, erro, custo, tempo de processamento e estabilidade entre execuções.

## Dados disponíveis

O diretório `data/` contém:

- imagens JPEG organizadas por lote em `data/Lote=*/imgs/`;
- transcrições em `data/words.csv`;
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

## Como executar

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

O [notebook 02](notebooks/02_experimento_correcao.ipynb) prepara a comparação pareada entre correção direta da imagem e correção da transcrição produzida por uma nova chamada ao modelo. Ele abre em **modo de demonstração** com `data/notas_sinteticas_demo.csv`: 764 notas aleatórias de 0 a 10, geradas com semente 42 e marcadas como `SIMULADA_ALEATORIA`. Elas servem apenas para testar o fluxo e **não são avaliações humanas nem validam o método**.

`EXECUTAR_LOCAL` já está em `True`: ao executar o notebook, ele usa o Ollama local. O piloto padrão usa 3 imagens, 2 repetições e 18 inferências; nenhuma chave de API é necessária. Chamadas bem-sucedidas da mesma configuração são reaproveitadas. O notebook registra tempo, tokens e estabilidade. O custo de API é zero; energia e hardware não são contabilizados.

Para o estudo real, use `MODO_DEMONSTRACAO = False`, crie `data/notas_humanas.csv` com `lote,image_id,nota_referencia` (a coluna `nota_humana` também é aceita) e preencha a rubrica e a escala reais. Os resultados locais são gravados em `data/experiments/` e ignorados pelo Git.

O [notebook 03](notebooks/03_resultados_juiz.ipynb) lê os registros do notebook 02, visualiza as diferenças entre os caminhos e usa um segundo modelo visual como juiz cego das duas avaliações. Instale o juiz com `ollama pull gemma3:4b`. Ele não recebe a nota de referência. No piloto, as notas sintéticas continuam servindo apenas para testar o fluxo.

## Avaliação planejada

As notas automáticas serão comparadas às notas humanas usando métricas como correlação de Pearson ou Spearman, ICC, MAE, RMSE, viés médio e análise de Bland–Altman.

Também serão registrados:

- número de inferências locais e consumo de tokens;
- custo de API por resposta e por pipeline (zero no backend local);
- tempo total e tempo de cada etapa;
- variação das notas em execuções repetidas.

Antes dos testes com os modelos, as imagens devem ser normalizadas quanto à orientação EXIF. Imagens duplicadas, muito longas, de baixa resolução ou em escala de cinza devem ser identificadas para análise específica.

## Situação atual

O inventário e o protocolo experimental estão prontos. Faltam as notas humanas e a rubrica para rodar e interpretar a avaliação.
