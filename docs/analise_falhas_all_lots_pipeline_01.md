# Análise das falhas — `all_lots_pipeline_01`

**Base da análise:** `predictions.jsonl`, `judge.jsonl`, `summary.json`, manifesto da execução e inspeção visual das imagens associadas às ausências de OCR e às saídas vazias do Tesseract. Os JSONL originais não foram alterados.

Os logs brutos do serviço/container não estão nesta cópia do workspace; os dados de `signal: killed` e `oom_kill=236` foram recuperados dos registros de atividade e do contexto anterior do experimento. As contagens de falhas e mensagens HTTP foram recalculadas diretamente dos JSONL.

## Reconciliação das falhas

| Grupo | Quantidade | Interpretação |
|---|---:|---|
| Inferências com `done_reason="length"` | 559 | Interrupção por comprimento. A API não informa se foi limite de contexto ou de saída. |
| HTTP 500: runner encerrado inesperadamente | 151 | 74 em `text_grading`, 53 em `model_ocr`, 24 em `direct_grading`; compatível com pressão de memória. |
| HTTP 500: `unexpected EOF` | 39 | 37 em `direct_grading`, 2 em `model_ocr`; conexão/runner interrompido antes de concluir. |
| Tesseract sem texto | 16 | Oito imagens, duas repetições por imagem. |
| Limite de repetição de tokens | 8 | Todos em `model_ocr`; não é uma falha de transporte e repetir a mesma chamada tende a reproduzi-la. |
| **Total de falhas de inferência** | **773** | Confere com o resumo da execução. |

O juiz teve mais **154 falhas**: 151 encerramentos inesperados do runner e 3 `unexpected EOF`. A métrica de cgroup registrou `oom_kill=236` e os logs registraram processos encerrados com `signal: killed`; isso sustenta pressão de memória como explicação operacional, mas não prova que cada HTTP 500 individual foi um OOM.

### Distribuição por etapa

| Etapa | Falhas |
|---|---:|
| `direct_grading` | 433 |
| `model_ocr` | 220 |
| `text_grading` | 104 |
| `tesseract_ocr` | 16 |

Há 72 chamadas de `model_ocr` com erro posterior em `text_grading` que ainda guardam o campo `transcript`. Elas contam como transcrições disponíveis para CER/WER; não devem ser agrupadas às chamadas que falharam durante o OCR.

## As 75 imagens sem OCR bem-sucedido do modelo

Contagem por imagem: 75 de 764 não tiveram texto em nenhuma das duas repetições. No nível de chamadas, isso corresponde a 150 resultados sem transcrição: **136 paradas por `length`** (68 imagens nas duas repetições), **8 encerramentos do runner** (4 imagens nas duas repetições) e **6 falhas restantes em três imagens** (uma repetição `length` e outra encerrada pelo runner). As outras 70 falhas da etapa `model_ocr` aconteceram em imagens que tiveram pelo menos uma repetição com transcrição.

As 75 imagens foram revistas em folhas de contato. Todas mostram uma resposta manuscrita visível; não há um padrão de imagens em branco ou arquivos visualmente corrompidos. Há variação de densidade, contraste, orientação e tamanho da resposta. Como 68 imagens falharam por comprimento nas duas tentativas, os registros apontam para uma limitação sistemática de geração/contexto nessas respostas, não para uma interrupção aleatória. A inspeção visual não permite determinar se o limite atingido foi o de contexto ou de saída.

Também foram comparadas transcrições disponíveis de CER baixo e alto com `words.csv`. O modelo visual tem exemplos exatos (lote 11, imagem 16; CER/WER 0) e um caso muito ruim no lote 18, imagem 18 (CER 0,851; WER 1,181). O último inclui erros fortes no cabeçalho e no tema, indicando que a média esconde casos individuais frágeis. No Tesseract, lote 10, imagem 41 tem CER/WER 0, enquanto lote 18, imagem 13 chega a CER 1,391 e WER 2,107, com erros extensos de leitura. Como a métrica compara todo o texto transcrito, erros do cabeçalho também entram no cálculo.

Chaves (lote, imagem):

```text
(7,10) (7,15) (7,20) (7,26) (7,27)
(9,2) (9,5) (9,8) (9,21) (9,29) (9,30)
(10,15)
(12,5) (12,13) (12,18) (12,20) (12,29) (12,42)
(13,9) (13,35)
(14,2) (14,10) (14,16) (14,22)
(15,4) (15,10) (15,13) (15,24) (15,26) (15,34) (15,42)
(16,1) (16,11)
(17,15) (17,28)
(18,20) (18,26) (18,32) (18,33)
(19,21) (19,37) (19,41)
(20,12) (20,15) (20,23) (20,27) (20,42)
(21,2) (21,4) (21,14) (21,15) (21,32)
(22,25) (22,37)
(23,2) (23,3) (23,6) (23,17) (23,18) (23,30)
(24,2) (24,9) (24,14) (24,24) (24,28)
(25,1) (25,2) (25,14)
(26,7) (26,8) (26,32) (26,40)
(27,10)
(28,12)
(29,36)
```

## Saídas vazias do Tesseract

As 16 falhas correspondem a oito imagens: (12,33), (20,15), (21,20), (22,1), (22,2), (23,13), (24,11) e (26,40). A inspeção mostra escrita manuscrita legível nas oito; algumas imagens têm contraste mais baixo ou orientação diferente. Não há evidência de que estejam em branco. O padrão sugere investigar orientação, pré-processamento e segmentação do Tesseract; a imagem isolada não identifica qual fator causou cada saída vazia.

## Efeito das mudanças para retomada

- O cliente repete até duas vezes falhas HTTP 500/conexão, com espera crescente; não repete o erro conhecido de limite de repetição.
- Quando recebe `done_reason="length"`, refaz a chamada uma vez com contexto acrescido de 4.096 tokens, limitado a 16.384. Se falhar de novo, registra erro recuperável e a pipeline poderá tentar a chave na próxima retomada.
- O Compose permite somente um modelo Ollama carregado por vez e mantém o modelo por cinco minutos, reduzindo a chance de os modelos do corretor e juiz ocuparem memória simultaneamente. `OLLAMA_NUM_PARALLEL=1` mantém chamadas sequenciais.
- Defina `OLLAMA_NUM_CTX` (ou `--ollama-num-ctx`) para escolher o contexto inicial (padrão 8192, máximo 12288). O fallback para `length` é aplicado automaticamente e pode usar até 16384. Configurações diferentes do padrão são incluídas no hash da execução.

## Nota por similaridade textual

Para uma transcrição candidata e a referência humana, normalizar ambos com Unicode NFC, converter para minúsculas e colapsar espaços consecutivos. Acentos e pontuação permanecem. Calcular distância de Levenshtein por caractere e:

```text
similaridade = max(0, 1 - distância / max(comprimento_da_referência, comprimento_da_resposta))
nota = nota_mínima + similaridade × (nota_máxima - nota_mínima)
```

A similaridade fica em `[0, 1]`; a nota fica na escala configurada, padrão `[0, 10]`. Resposta candidata vazia recebe similaridade 0. Referência ausente não recebe nota. Essa nota quantifica proximidade textual da transcrição com `words.csv`; não mede mérito pedagógico ou correção conceitual. As notas do LLM continuam sendo calculadas pela rubrica e são distintas dessa métrica.

## Limite para retomar a execução antiga

A retomada existente só aceita a configuração e o hash do manifesto da execução. Alterar a versão/configuração requer um nome de execução novo, pois a pasta antiga não pode receber resultados de configuração incompatível. O contexto inicial padrão de 8192 permanece compatível com o manifesto legado; outros valores estão no hash e exigem outro `--run-name`. Para retomar esta execução com os mesmos parâmetros: `docker compose run --rm pipeline --run-name all_lots_pipeline_01 --resume --ollama-num-ctx 8192`. A execução completa não foi iniciada.
