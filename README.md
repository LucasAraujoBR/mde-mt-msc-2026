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
│   └── words.xlsx
├── docs/
│   └── project.md
├── notebooks/
│   └── 01_entendimento_dos_dados.ipynb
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

O ambiente virtual não faz parte do repositório. Para criar um ambiente local e executar o notebook:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

Depois, abra `notebooks/01_entendimento_dos_dados.ipynb` no Jupyter.

## Avaliação planejada

As notas automáticas serão comparadas às notas humanas usando métricas como correlação de Pearson ou Spearman, ICC, MAE, RMSE, viés médio e análise de Bland–Altman.

Também serão registrados:

- número de chamadas à API e consumo de tokens;
- custo estimado por resposta e por pipeline;
- tempo total e tempo de cada etapa;
- variação das notas em execuções repetidas.

Antes dos testes com os modelos, as imagens devem ser normalizadas quanto à orientação EXIF. Imagens duplicadas, muito longas, de baixa resolução ou em escala de cinza devem ser identificadas para análise específica.

## Situação atual

O projeto está na etapa de entendimento e preparação dos dados. O próximo passo é incorporar as notas humanas e definir os prompts, modelos, parâmetros e número de repetições dos experimentos.
