# Contexto do experimento para apresentação

**Atualizado após a conclusão, em 31 de outubro de 2026.** Este documento reúne o objetivo, os artefatos construídos e os resultados da execução para servir de contexto na preparação de uma apresentação.

## Objetivo

O projeto investiga caminhos locais para interpretar e corrigir respostas manuscritas. `data/words.csv` contém a transcrição validada por humanos e é a referência para comparar saídas de OCR. As notas atribuídas pelos modelos devem ser avaliadas contra notas humanas verificadas, quando disponíveis. O juiz LLM é uma avaliação complementar e não substitui a referência humana.

O conjunto referenciado na execução atual tem **764 imagens**, **975 linhas** em `words.csv` e imagens em **23 lotes** (Lotes 7–29). O pareamento usa `lote` e `image_id`. Existem mais transcrições que imagens porque algumas linhas de `words.csv` não têm imagem correspondente nesta cópia dos dados.

## O que foi construído

### Notebooks de análise e experimento

- **Notebook 01 — entendimento dos dados:** inventário de imagens, lotes, identificadores e transcrições; inspeção de imagens; verificação da cobertura e preparação das chaves de pareamento.
- **Notebook 02 — experimento de correção:** compara os caminhos de imagem direta e imagem → transcrição → nota. Registra configuração, saídas, tempos, tokens e repetições, com retomada de etapas concluídas.
- **Notebook 03 — resultados e juiz:** analisa notas e transcrições, calcula CER/WER contra o texto humano validado e compara julgamentos do modelo sob condições visuais e assistidas pela transcrição. Mantém os votos do juiz separados da validação humana.

### Pipeline em Python

A pasta `pipeline/` contém a execução fora dos notebooks, com classes separadas por abordagem e juiz:

1. **Direto multimodal:** imagem e rubrica entram no modelo para produzir nota e justificativa.
2. **OCR do modelo:** o modelo transcreve a imagem; a transcrição é usada na etapa de atribuição da nota.
3. **OCR clássico:** Tesseract produz a transcrição; o avaliador textual atribui a nota.

Depois das abordagens, a pipeline compara as transcrições com `words.csv`, calcula métricas de referência humana e realiza julgamentos em três pares de abordagens, em duas condições: visual e assistida pela transcrição humana. Os resultados são registrados em JSON/JSONL e a execução pode ser retomada.

### Execução e acompanhamento

- `compose.yaml` inicia o serviço Ollama e o container da pipeline.
- `pipeline/Dockerfile` instala o ambiente Python e Tesseract com idioma português.
- O `requirements.txt` da raiz é a fonte única das dependências Python.
- O runner usa barras `tqdm` para as inferências e os juízos; logs acompanham etapas, retomadas e falhas.
- Os pesos dos modelos ficam no volume Docker `ollama_models` e os artefatos da execução ficam sob `data/experiments/pipeline/`.

### Documentação e decisões de benchmark

`docs/execucao_local.md` descreve execução e dados; `docs/modelos_multimodais_locais.md` reúne candidatos de modelos para ampliar o benchmark no Mac M4 com 16 GB. Entre os candidatos pesquisados estão Qwen3-VL 4B, GLM-OCR, Qwen2.5-VL 3B, Gemma 3 4B e MiniCPM-V 4.6. Eles ainda não fazem parte da execução reportada aqui.

## Estado do processamento atual

| Indicador observado | Valor |
|---|---:|
| Execução | `all_lots_pipeline_01` |
| Estado do processamento | Concluído; `summary.json` foi gravado e o container temporário da pipeline não está mais ativo |
| Imagens selecionadas | 764 |
| Repetições por imagem | 2 |
| Abordagens de inferência | 3 |
| Inferências planejadas | 764 × 2 × 3 = **4.584** |
| Inferências com status `ok` | 3.811 (**83,1%**) |
| Inferências com status `error` | 773 (**16,9%**) |
| Julgamentos válidos | 6.270 |
| Julgamentos com erro | 154 |
| Julgamentos não executados por falta de saídas válidas | 2.744 |
| Métricas humanas e resumo final | Gerados em `human_metrics.json` e `summary.json` |

O manifesto registra `qwen3-vl:2b-instruct` para corretor/transcritor e `gemma3:4b` para juiz, com digests registrados, duas repetições e rubrica de demonstração. A execução não encontrou `data/notas_humanas.csv`, então **não há validação de notas contra avaliadores humanos nesta rodada**. `words.csv` foi usada para avaliar as transcrições.

### Resultados de OCR contra `words.csv`

| Abordagem de transcrição | Respostas com transcrição | CER médio por resposta | WER médio por resposta |
|---|---:|---:|---:|
| OCR do modelo (`model_ocr`) | 689/764 | **0,113** (11,3%) | **0,250** (25,0%) |
| Tesseract (`tesseract_ocr`) | 764/764 | 0,644 (64,4%) | 0,946 (94,6%) |

Nesta execução, o OCR do modelo teve menor CER e WER médios que o Tesseract. As médias são calculadas sobre respostas com transcrição disponível; não são métricas de nota nem evidência de concordância de correção. A cobertura de notas humanas foi **0/764**, e `grade_metrics_available` está falso.

### Investigação dos erros

As contagens abaixo vêm dos registros finais em `predictions.jsonl` e `judge.jsonl`, agrupados pela última tentativa de cada chave. Foram comparadas com os logs do serviço Ollama e com os contadores de memória do container.

| Erro observado | Ocorrências | Evidência examinada | Diagnóstico e confiança |
|---|---:|---|---|
| Geração terminou com `done_reason="length"` | 559 inferências | Resposta da API transformada pela pipeline em erro de truncamento | A geração foi interrompida por um limite de comprimento. **Não está confirmado** se o limite foi de contexto ou de saída: o código atualmente chama isso de “limite de contexto”, mas a API informa apenas que a geração parou por comprimento. [Definição de `DoneReason` no servidor Ollama](https://github.com/ollama/ollama/blob/main/llm/server.go). |
| Runner encerrou inesperadamente / `signal: killed` | 151 inferências + 151 juízos | HTTP 500 nos JSONL; logs com `llama-server process no longer running`, `signal: killed`; cgroup com `oom_kill=236` | Evidência forte de encerramento por pressão de memória. O contador é acumulado no container; `memory.max` estava ilimitado, então não foi identificado um limite específico do cgroup. A pressão pode vir da memória disponível para a VM do Docker no Mac. |
| `unexpected EOF` | 39 inferências + 3 juízos | HTTP 500 nos registros e logs do Ollama com EOF seguido de encerramento do processo | Compatível com conexão interrompida quando o runner é encerrado. A contagem de EOF não precisa corresponder um a um aos OOM kills, pois o contador cobre toda a vida do container e inclui outros processos. |
| Transcrição vazia do Tesseract | 16 inferências | Erro `Tesseract retornou transcrição vazia` em `predictions.jsonl`; inspeção visual de 8 imagens | As oito imagens têm escrita manuscrita visível. Há variação de contraste e orientação; a inspeção não identifica qual fator causou cada saída vazia. |
| Limite de repetição de tokens | 8 inferências | Erro `prediction aborted, token repeat limit reached` | O Ollama interrompeu uma geração repetitiva. Não há evidência suficiente para determinar se decorre do prompt, da imagem ou do comportamento do modelo. |

As falhas de inferência também se distribuem por etapa: 433 em `direct_grading`, 220 em `model_ocr`, 104 em `text_grading` e 16 em `tesseract_ocr`. Isso mostra que o impacto não ficou restrito ao caminho multimodal direto; o runner do modelo afetou também OCR e avaliação textual. No total, 773 das 4.584 chaves de inferência ficaram com status de erro. No juiz, 154 das 6.424 chamadas elegíveis terminaram com erro; as outras 2.744 posições previstas foram puladas por falta de saídas válidas para formar pares.

**Conclusão da investigação:** a principal causa operacional confirmada é a instabilidade do runner sob pressão de memória. Para `length`, a API confirma apenas interrupção por comprimento, sem distinguir contexto de saída. Das 764 imagens, 75 não tiveram OCR do modelo em nenhuma repetição; 68 dessas tiveram `length` nas duas repetições. As 75 imagens foram inspecionadas e mostram respostas manuscritas visíveis, sem um padrão de imagens em branco ou corrompidas. A análise detalhada, incluindo todas as chaves e a revisão dos casos CER/WER extremos, está em [analise_falhas_all_lots_pipeline_01.md](analise_falhas_all_lots_pipeline_01.md).

### Juiz LLM

O juiz produziu **6.270 votos válidos**. Outros **2.744 julgamentos foram pulados** porque uma ou ambas as abordagens do par não tinham saída válida. Entre os pares que tinham julgamento válido nas duas condições, a condição visual e a assistida por transcrição concordaram em 2.200 de 3.058 casos (**71,9%**).

Os registros também mostram forte preferência pela posição **A**, especialmente na condição visual. Portanto, os votos do juiz devem ser tratados como análise exploratória sujeita a viés de posição, não como medida independente de qualidade ou referência humana.

## Interpretação e limitações para apresentação

- A execução cobriu os 23 lotes, mas 773 das 4.584 inferências terminaram em erro. As métricas de OCR disponíveis cobrem as respostas que produziram transcrição.
- O OCR do modelo ficou mais próximo de `words.csv` que o Tesseract nesta execução, mas isso não indica qual abordagem atribui notas melhores.
- Sem notas humanas verificadas e rubrica definida, notas automáticas não podem ser avaliadas como concordantes ou válidas. O manifesto confirma que esta execução está no modo de demonstração.
- O juiz apresentou muitas chamadas puladas por falta de saída dos candidatos e forte preferência por A. Seus resultados não devem ser chamados de verdade de referência.
- O benchmark de OCR usa `words.csv`, informado no projeto como texto humano validado. CER/WER medem proximidade da transcrição, não a qualidade da nota.
- As falhas por `signal: killed`/OOM recomendam reduzir pressão de memória e repetir as falhas antes de consolidar resultados finais do benchmark.

## Próximos passos

1. Retomar as falhas após os ajustes de estabilidade e comparar contagens com a execução anterior.
2. Prosseguir com a revisão qualitativa de outras amostras CER/WER alto e baixo; os extremos foram inspecionados nesta etapa.
3. Reavaliar o protocolo do juiz para controlar a preferência pela opção A antes de interpretar seus votos.
4. Executar o benchmark dos modelos candidatos já listados em [modelos_multimodais_locais.md](modelos_multimodais_locais.md): primeiro um piloto de compatibilidade e memória com amostra fixa; depois, para os modelos aprovados, uma rodada ampliada sobre a mesma amostra, usando configurações comparáveis e execuções identificadas por modelo/tag.
5. Comparar candidatos pela transcrição contra `words.csv` (CER/WER), latência, falhas e memória observada; manter os resultados de cada modelo separados e registrar seus digests e a versão do Ollama.
6. Para validar notas, preparar `data/notas_humanas.csv`, definir a rubrica real e executar uma rodada identificada separadamente.
7. Atualizar os números deste documento imediatamente antes de montar os slides.

## Arquivos de referência

- [Notebook 01 — entendimento dos dados](../notebooks/01_entendimento_dos_dados.ipynb)
- [Notebook 02 — experimento de correção](../notebooks/02_experimento_correcao.ipynb)
- [Notebook 03 — resultados e juiz](../notebooks/03_resultados_juiz.ipynb)
- [Pipeline em Python](../pipeline/)
- [Execução local e Docker Compose](execucao_local.md)
- [Modelos locais candidatos](modelos_multimodais_locais.md)
- [Descrição do projeto](project.md)
