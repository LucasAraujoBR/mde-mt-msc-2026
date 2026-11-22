# Contexto para apresentação: avaliação das transcrições

**Atualizado em 2 de novembro de 2026.** Este documento apresenta a avaliação central realizada nesta rodada: medir o quanto os textos produzidos pelos métodos automáticos se aproximam das transcrições humanas registradas em `data/words.csv`.

## Mensagem principal

O dataset contém uma referência humana para o **texto** das respostas: `words.csv` (e sua versão em planilha, `words.xlsx`). Essa referência foi usada para avaliar as transcrições produzidas pelo OCR do modelo visual e pelo Tesseract. Não encontramos notas atribuídas por avaliadores humanos. Portanto, os resultados desta rodada permitem comparar a qualidade da transcrição, mas não validar a qualidade das notas automáticas.

> **Distinção essencial:** existem transcrições humanas, mas não notas humanas. A avaliação apresentada aqui é de similaridade textual entre cada transcrição automática e o texto de referência em `words.csv`.

## O que está disponível no dataset

- `data/words.csv` e `data/words.xlsx`: transcrições humanas validadas, usadas como referência de texto.
- `data/notas_sinteticas_demo.csv`: 764 notas artificiais, marcadas como `SIMULADA_ALEATORIA`; foram criadas para testar o fluxo e não representam avaliação humana.
- `data/notas_humanas.csv`: não existe nesta cópia do projeto.

Os artefatos da execução confirmam 764 respostas com referência de transcrição e **0 respostas com nota humana**. As métricas de avaliação das notas estão indisponíveis. Esse fato não impede a avaliação do OCR: CER e WER foram calculados usando `words.csv`.

## Pergunta avaliada nesta apresentação

**Qual método automático produz transcrições mais próximas do texto humano de referência?**

Foram comparados dois métodos de transcrição:

1. **OCR do modelo visual** (`model_ocr`), com `qwen3-vl:2b-instruct`.
2. **OCR clássico Tesseract** (`tesseract_ocr`), configurado para português.

A correção multimodal direta produz notas sem uma transcrição intermediária comparável; por isso, não entra nesta comparação textual de CER/WER. O caminho Tesseract também alimenta uma etapa posterior de correção, mas os números apresentados abaixo avaliam somente o texto extraído pelo Tesseract.

## Métricas

- **CER (Character Error Rate):** taxa de erro de caracteres em relação à transcrição humana. Considera substituições, exclusões e inserções de caracteres. **Quanto menor, mais próxima a transcrição.**
- **WER (Word Error Rate):** taxa de erro de palavras em relação à transcrição humana. Considera substituições, exclusões e inserções de palavras. **Quanto menor, mais próxima a transcrição.**

Os resultados principais abaixo são médias por resposta: primeiro se calcula a média das repetições disponíveis daquela resposta e depois se calcula a média entre respostas. Assim, cada resposta tem o mesmo peso, independentemente de ter uma ou duas repetições com resultado disponível.

## Resultados encontrados

| Método | Respostas com saída avaliada | Cobertura | CER médio por resposta | WER médio por resposta |
|---|---:|---:|---:|---:|
| OCR do modelo visual | 689/764 | 90,2% | **11,3%** | **25,0%** |
| Tesseract | 764/764 | 100% | 64,4% | 94,6% |

**Leitura:** nas respostas em que produziu texto, o OCR do modelo teve taxas médias de erro menores: CER de 11,3% contra 64,4% do Tesseract; WER de 25,0% contra 94,6%. O Tesseract teve cobertura completa das 764 respostas, enquanto o OCR do modelo teve transcrição avaliada em 689 respostas. Logo, compare qualidade do texto junto com cobertura, e não apenas os erros médios.

Como forma intuitiva complementar, `1 − CER` corresponde a aproximadamente **88,7% de similaridade por caractere** para o OCR do modelo e **35,6%** para o Tesseract, nas respectivas respostas avaliadas. Para a apresentação, é preferível manter CER e WER como métricas principais, deixando claro que menor é melhor. WER não deve ser tratado como uma similaridade limitada a 0–100%: inserções podem fazer a taxa superar 100% em exemplos individuais.

### Nota sobre repetições e agregação

O experimento planejou duas repetições por imagem. O resumo por chamada registra 1.308 chamadas avaliáveis do OCR do modelo e 1.528 do Tesseract. As médias por chamada do modelo foram CER 11,2% e WER 24,9%; para o Tesseract, CER 64,4% e WER 94,6%. A pequena diferença entre a média por resposta e por chamada no modelo ocorre porque nem todas as respostas tiveram o mesmo número de repetições avaliáveis. Para comunicar o desempenho médio por resposta, use a tabela principal.

## Fluxo da avaliação

```text
Imagem da resposta
       ├── OCR do modelo visual ──┐
       └── OCR Tesseract ─────────┤
                                  ↓
                 Pareamento com a resposta em words.csv
                                  ↓
                    Cálculo de CER e WER
                                  ↓
           Comparação de erro e cobertura por método
```

O pareamento é feito pelas chaves de lote e identificador da imagem. CER/WER não usam as notas sintéticas e não avaliam a correção pedagógica da resposta.

## Resultado complementar do juiz LLM

O arquivo `judge.jsonl` permite identificar as abordagens escolhidas nos julgamentos válidos. Os totais abaixo contam vitórias atribuídas pelo juiz nos confrontos pareados; empates e casos indetermináveis aparecem separados.

| Condição do juiz | Correção multimodal direta | OCR do modelo | Tesseract | Empate | Indeterminável | Julgamentos válidos |
|---|---:|---:|---:|---:|---:|---:|
| Visual | 960 | 958 | 952 | 71 | 123 | 3.064 |
| Assistida pela transcrição humana | 1.353 | 945 | 645 | 192 | 71 | 3.206 |

Na condição **visual**, as contagens de vitória entre as três abordagens ficaram muito próximas. Na condição **assistida pela transcrição humana**, o juiz atribuiu mais vitórias à correção multimodal direta. Os resultados devem ser apresentados como votos exploratórios do juiz LLM, não como avaliação humana ou prova de superioridade: a rubrica era de demonstração, a condição assistida recebe a transcrição de `words.csv` e cada abordagem participa de comparações diferentes. Não se deve inferir, a partir desses votos, concordância com notas de professores.

Os totais foram calculados diretamente do `judge.jsonl`, considerando somente registros com `status="ok"` e agrupando pelo campo `winner` e pela condição. A apresentação não precisa se referir à posição A/B; os dados acima estão nomeados por abordagem vencedora.

## Como comunicar sem confundir as referências

Formulação recomendada:

> “Usamos as transcrições humanas de `words.csv` como referência para avaliar o OCR. O modelo visual apresentou menor erro textual médio que o Tesseract, embora tenha menor cobertura. O dataset não contém notas humanas; portanto, não avaliamos a concordância das notas automáticas com professores.”

Evitar dizer:

- “As notas foram comparadas com notas dos professores.”
- “A correção automática foi validada.”
- “O modelo obteve 88,7% de acurácia na correção.”

Essas afirmações não são suportadas pelos dados desta execução. Os 88,7% correspondem apenas ao complemento do CER médio por resposta do OCR do modelo, não à acurácia da correção nem à concordância de notas.

## Limitações e próximos passos

- O resultado do modelo cobre 689 das 764 respostas; investigar as saídas ausentes e reportar cobertura junto das métricas.
- Revisar exemplos com CER/WER altos e baixos para entender erros de leitura manuscrita, segmentação e conteúdo.
- A comparação é desta configuração e destes modelos; outros modelos e parâmetros podem produzir resultados diferentes.
- Para avaliar atribuição de notas, coletar notas humanas reais pareadas por lote e `image_id`, definir a rubrica e analisar essas notas separadamente da transcrição.
- O juiz LLM é uma comparação exploratória entre saídas e não substitui a referência humana de texto nem notas de avaliadores.

## Sugestão de sequência para os slides

1. **O que há no dataset:** imagens, texto humano em `words.csv` e ausência de notas humanas; distinguir as notas sintéticas de demonstração.
2. **Pergunta avaliada:** qual OCR se aproxima mais da transcrição humana?
3. **Método:** mostrar pareamento e cálculo de CER/WER.
4. **Resultados:** gráfico comparando CER e WER, acompanhado da cobertura (90,2% vs. 100%). Como as escalas e interpretações de CER/WER podem confundir, usar painéis separados ou valores rotulados.
5. **Interpretação:** OCR do modelo teve menor erro textual nas saídas avaliadas; não é resultado sobre qualidade de notas.
6. **Juiz LLM:** mostrar separadamente os votos por abordagem nas condições visual e assistida, com a ressalva de que são exploratórios.
7. **Limitação e continuação:** ainda são necessárias notas humanas reais para avaliar a correção.

## Artefatos consultados

- Resultados detalhados: `data/experiments/pipeline/all_lots_pipeline_01/human_metrics.json`
- Resumo da execução: `data/experiments/pipeline/all_lots_pipeline_01/summary.json`
- Referência de transcrições: `data/words.csv` e `data/words.xlsx`
- Notas sintéticas de demonstração: `data/notas_sinteticas_demo.csv`
- Implementação das métricas: `pipeline/validators/human_reference.py`
