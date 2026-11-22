# Contexto para apresentação do experimento concluído

**Atualizado em 2 de novembro de 2026.** Este documento substitui, para fins de preparação da apresentação, o contexto anterior que ainda tratava o processamento principal como uma execução em andamento. A execução `all_lots_pipeline_01` foi concluída e seus resultados estão registrados. O texto abaixo distingue resultados observados de conclusões que ainda não podem ser feitas.

## 1. Mensagem central

Foi construída e executada uma pipeline local para comparar três caminhos de processamento de respostas manuscritas em 764 imagens de 23 lotes: correção multimodal direta, OCR com modelo visual seguido de correção textual e OCR clássico Tesseract seguido de correção textual. A execução em escala completa terminou, mas apresentou falhas operacionais relevantes. Entre as saídas transcritas, o OCR do modelo ficou mais próximo da transcrição humana validada do que o Tesseract. Ainda não é possível concluir qual caminho corrige melhor as respostas: a rodada usou rubrica de demonstração e não havia notas humanas de referência.

**Frase curta para a apresentação:** “Concluímos a execução da pipeline em todos os lotes disponíveis e encontramos uma diferença expressiva entre os dois métodos de transcrição; a qualidade das notas, porém, segue sem validação humana.”

## 2. Pergunta e objetivo do estudo

O estudo compara formas de interpretar respostas manuscritas e atribuir notas:

1. **Multimodal direta:** a imagem da resposta e uma rubrica são enviadas ao modelo, que retorna nota e justificativa.
2. **OCR do modelo + correção textual:** o modelo visual transcreve a resposta; depois, o texto transcrito é usado para atribuir a nota.
3. **Tesseract + correção textual:** o Tesseract transcreve a imagem; o texto é enviado ao avaliador para atribuir a nota.

As transcrições são comparadas a `data/words.csv`, que contém texto validado por humanos. A avaliação das notas exige uma referência distinta, com notas humanas e rubrica real. O juiz LLM foi incluído como análise exploratória de preferência entre pares de saídas.

## 3. Dados e configuração executada

- **764 imagens**, distribuídas em **23 lotes (7 a 29)**.
- **975 registros** de transcrição em `words.csv`; há 211 linhas sem imagem correspondente nesta cópia dos dados.
- Pareamento entre imagem e registros por lote e identificador da imagem.
- **Duas repetições** para cada imagem e abordagem.
- **4.584 inferências planejadas** (764 × 2 × 3).
- Modelo de visão/correção/transcrição: `qwen3-vl:2b-instruct`.
- Modelo usado como juiz: `gemma3:4b`.
- Execução local em containers Docker Compose, com Ollama e Tesseract.
- A rubrica era de demonstração. `data/notas_humanas.csv` não estava disponível.

## 4. Fluxo experimental

```text
Inventário e pareamento das imagens com words.csv
                 ↓
       764 respostas × 2 repetições
          ↙         ↓          ↘
 imagem → nota   imagem → OCR   imagem → Tesseract
                    ↓             ↓
                nota pelo      nota pelo
                texto OCR      texto OCR
          ↘         ↓          ↙
   validação das transcrições por CER/WER contra words.csv
                 ↓
 comparação pareada exploratória pelo juiz LLM
                 ↓
 registros, métricas, falhas e resumo da execução
```

O pipeline registra configuração e resultados por execução, incluindo saídas, duração, tokens, erros e julgamentos. Os artefatos da rodada estão em `data/experiments/pipeline/all_lots_pipeline_01/`.

## 5. Resultados observados

### Execução e cobertura

| Indicador | Resultado |
|---|---:|
| Inferências concluídas com sucesso | 3.811 / 4.584 (83,1%) |
| Inferências com erro | 773 (16,9%) |
| Saídas válidas no juiz | 6.270 |
| Erros do juiz | 154 |
| Julgamentos pulados por falta de uma ou ambas as saídas | 2.744 |

As inferências bem-sucedidas por abordagem, somando as duas repetições, foram: multimodal direta **1.095/1.528**, OCR do modelo **1.236/1.528** e Tesseract **1.480/1.528**. A menor quantidade de sucesso do Tesseract também inclui falhas ocorridas na etapa posterior de correção textual; não significa que todas as 48 falhas tenham sido erros do mecanismo OCR.

### Transcrição contra referência humana

| Método | Respostas com transcrição | CER médio | WER médio |
|---|---:|---:|---:|
| OCR do modelo | 689/764 | **11,3%** | **25,0%** |
| Tesseract | 764/764 | 64,4% | 94,6% |

Nesta execução, o OCR do modelo teve menor erro de caracteres e palavras. As métricas são calculadas sobre respostas com transcrição disponível e medem proximidade textual em relação a `words.csv`; não medem a qualidade da nota atribuída.

### Juiz LLM

Nas 3.058 comparações em que as condições visual e assistida pela transcrição puderam ser pareadas, os vencedores coincidiram em 2.200 casos (**71,9%**). O registro também mostra forte preferência pela posição A, em especial na condição visual. Assim, esses votos são exploratórios: não constituem rótulo verdadeiro nem evidência confiável de superioridade de uma abordagem.

## 6. Problemas e limitações encontrados

### Falhas operacionais

- **559 gerações terminaram com `done_reason="length"`.** O registro da pipeline chama esses casos de truncamento/limite de contexto, mas a resposta do servidor confirma somente uma interrupção por comprimento. Não foi determinado se o limite atingido era de contexto ou de saída.
- **151 inferências e 151 julgamentos** receberam erros HTTP 500 associados ao encerramento inesperado do runner. Logs do Ollama registraram `signal: killed`; o contador de memória do container registrou `oom_kill=236`. Isso sustenta pressão de memória como causa operacional importante. O limite `memory.max` do cgroup estava ilimitado, portanto não foi identificado um limite específico do cgroup como causa.
- **39 inferências e três julgamentos** terminaram em `unexpected EOF`, compatível com conexão interrompida durante encerramento do runner.
- **16 transcrições do Tesseract ficaram vazias.** Correspondem a oito imagens. A inspeção visual mostra escrita nas oito; contraste e orientação variam, mas não foi possível atribuir uma causa única.
- **Oito inferências** pararam pelo limite de repetição de tokens, sem causa determinada.

As falhas de inferência foram registradas nas etapas `direct_grading` (433), `model_ocr` (220), `text_grading` (104) e `tesseract_ocr` (16). Portanto, o problema de estabilidade não ficou restrito a uma única abordagem.

### Limites de interpretação científica

- Não havia notas humanas verificadas: **0/764** respostas com referência de nota. Logo, não foram estimadas concordância, erro ou viés das notas em relação a avaliadores.
- A rubrica foi explicitamente de demonstração; as notas produzidas não sustentam conclusões sobre desempenho real de correção.
- O juiz LLM apresentou viés de posição e muitos casos indisponíveis por falta de saída dos candidatos.
- A análise CER/WER inclui somente saídas transcritas disponíveis; falhas e cobertura também devem ser consideradas na comparação.
- A execução relata um modelo principal e não compara os modelos candidatos ainda documentados.

## 7. Conclusões permitidas e não permitidas

**É possível afirmar:** a pipeline foi implementada e executada nos 23 lotes; a taxa de sucesso das inferências foi 83,1%; nessa rodada, o OCR do modelo apresentou CER/WER inferiores aos do Tesseract nas transcrições disponíveis; o ambiente sofreu falhas importantes associadas a encerramentos do runner e pressão de memória.

**Ainda não é possível afirmar:** que qualquer abordagem atribui notas mais corretas; que as notas automáticas concordam com professores; que o juiz identificou o melhor método; ou que o resultado de OCR se generaliza para outros modelos, configurações ou conjuntos de respostas.

## 8. Próximos planos do projeto

1. **Estabilizar e completar a execução:** investigar os casos `length`, reduzir pressão de memória e retomar falhas usando a retomada da pipeline; registrar configuração, versão e digest dos modelos.
2. **Inspecionar erros de OCR:** revisar visualmente as 16 saídas vazias do Tesseract e amostras de CER/WER alto e baixo, relacionando erros às características das imagens.
3. **Validar notas de forma adequada:** obter notas humanas associadas às respostas, definir a rubrica e escala reais e executar uma rodada em modo não demonstrativo.
4. **Revisar o protocolo do juiz:** randomizar ou alternar posição A/B, verificar viés de posição e manter o juiz como análise complementar.
5. **Comparar modelos locais candidatos:** executar primeiro um piloto de compatibilidade e memória com amostra fixa; depois ampliar para candidatos aprovados, mantendo parâmetros comparáveis e resultados separados por modelo.
6. **Consolidar avaliação:** reportar cobertura, CER/WER, métricas de nota contra avaliadores, tempo, tokens e falhas; distinguir resultados de transcrição dos resultados de correção.

**Atualização de 16 de novembro de 2026:** as 75 imagens sem OCR do modelo e as oito imagens associadas às saídas vazias do Tesseract foram inspecionadas. Os 75 casos concentram 68 imagens com duas interrupções `length`, quatro com encerramento do runner nas duas repetições e três com uma interrupção de cada tipo. A análise completa e os exemplos de transcrições CER/WER extremos estão em [analise_falhas_all_lots_pipeline_01.md](analise_falhas_all_lots_pipeline_01.md). A nota por similaridade implementada mede proximidade textual e não substitui validação pedagógica por notas humanas.

## 9. Sugestão de narrativa para os slides

1. **Problema e motivação:** corrigir respostas manuscritas é trabalhoso; investigar apoio automatizado com modelos locais.
2. **Pergunta experimental:** comparar três caminhos e separar a qualidade da transcrição da qualidade da nota.
3. **Dados e desenho:** 764 imagens, 23 lotes, duas repetições e referência de transcrição humana.
4. **Pipeline:** apresentar o diagrama do fluxo experimental e as três abordagens.
5. **Execução:** 4.584 inferências previstas, 3.811 sucessos e 773 falhas.
6. **Resultado de OCR:** comparar CER/WER do modelo visual e do Tesseract com gráfico de barras.
7. **Problemas encontrados:** pressão de memória, interrupções por comprimento, falhas e viés do juiz.
8. **O que podemos concluir:** vantagem observada do OCR do modelo para transcrição nesta rodada; nenhuma conclusão validada sobre as notas.
9. **Próximos passos:** estabilização, referência humana, rubrica real e benchmark de modelos.

## 10. Instrução para usar em outro chat

Use este documento como contexto para criar uma apresentação em português sobre o experimento concluído. Monte uma narrativa clara para público acadêmico, proponha títulos e conteúdo conciso por slide, sugira visuais adequados e notas de fala quando forem úteis. Preserve as distinções entre OCR e correção, entre resultado observado e hipótese, e entre avaliação exploratória do juiz e referência humana. Não apresente as notas desta execução como validadas: a rubrica era demonstrativa e não havia notas humanas. Use os números deste documento; se algum número parecer divergente, sinalize a divergência em vez de inventar ou harmonizar dados.

## Referências internas

- [Contexto anterior e detalhamento dos resultados](contexto_apresentacao_experimento.md)
- [Registro de atividades e conclusão da execução](registro_atividades_2026-10-31.md)
- [Guia de execução local](execucao_local.md)
- [Descrição do projeto](project.md)
- Artefatos da execução: `data/experiments/pipeline/all_lots_pipeline_01/`
- [Notebook 01](../notebooks/01_entendimento_dos_dados.ipynb), [Notebook 02](../notebooks/02_experimento_correcao.ipynb) e [Notebook 03](../notebooks/03_resultados_juiz.ipynb)
