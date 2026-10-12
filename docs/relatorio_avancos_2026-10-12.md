# Avanços do experimento de correção de respostas manuscritas

**Relatório de progresso para discussão com o orientador**  
**Data:** 12 de outubro de 2026

## Objetivo

O experimento compara dois caminhos de correção automática da mesma resposta manuscrita:

| Caminho | Entrada para a atribuição da nota | Etapas por resposta |
| --- | --- | --- |
| Direto | Imagem da resposta | Imagem → modelo multimodal → nota e justificativa |
| Por transcrição | Texto gerado a partir da imagem | Imagem → transcrição → modelo → nota e justificativa |

A avaliação principal planejada é a comparação das notas automáticas com notas atribuídas por avaliadores humanos. Também serão examinados tempo, consumo de tokens, custo e estabilidade das notas. Um segundo modelo local foi acrescentado como juiz exploratório das duas avaliações. O julgamento desse modelo não substitui a referência humana.

## Pontos para apresentar na reunião

- **Dados:** foram inventariadas 764 imagens e 975 transcrições. A associação entre arquivos usa `lote` e `image_id`. Ainda faltam notas humanas verificadas.
- **Modelos:** `qwen3-vl:2b-instruct` faz a correção e a transcrição; `gemma3:4b` avalia os dois resultados como juiz. Ambos rodam no Ollama local.
- **Experimento:** os caminhos usam as mesmas três respostas no piloto, com duas repetições por resposta. Foram concluídas 18 inferências de correção e seis julgamentos.
- **Resultado observado:** as notas dos caminhos diferiram, mas a referência usada no piloto é aleatória. O juiz escolheu A em todas as consultas, mesmo após a inversão A/B.
- **Decisão pendente:** definir rubrica e avaliação humana para que MAE, correlação e demais medidas de concordância tenham significado.

## Trabalho realizado

### 1. Inventário e entendimento dos dados

O [notebook 01](../notebooks/01_entendimento_dos_dados.ipynb) inventaria as imagens e verifica dimensões, orientação EXIF, possíveis duplicatas, chaves e cobertura das transcrições. O conjunto disponível contém **764 imagens** em `data/Lote=*/imgs/` e **975 linhas de transcrição** em `data/words.csv`. Todas as imagens disponíveis têm uma linha de transcrição associada. Há 211 transcrições de lotes sem imagem no conjunto atual. `words.csv` e `words.xlsx` foram comparados no inventário.

| Item inspecionado | Resultado ou função no estudo |
| --- | --- |
| Imagens manuscritas | 764 arquivos disponíveis, organizados por lote. São a entrada dos dois caminhos. |
| `words.csv` | 975 linhas de transcrição. Permite examinar a saída do OCR, mas ainda não foi verificado como referência humana. |
| Cobertura das imagens | As 764 imagens possuem linha correspondente em `words.csv`. |
| Linhas sem imagem disponível | 211 transcrições de lotes ausentes do conjunto atual de imagens. |
| Chave de pareamento | `lote` + `image_id`, usada para reunir imagem, transcrição e futura nota humana. |
| Nota humana | Arquivo de referência ainda não disponível. |

A chave usada para associar imagem, transcrição e futura nota humana é o par `lote` + `image_id`. O inventário identificou pontos a conferir antes de ampliar a amostra, incluindo orientação da imagem, legibilidade, proporções atípicas e duplicatas. Ainda não há um arquivo de notas humanas verificadas no projeto.

### 2. Preparação do ambiente local

Foi escolhido o **Ollama local** porque o experimento precisa rodar sem chave de API. O piloto foi executado em um Mac mini M4 com 16 GB de memória, Ollama 0.40.3 e o modelo visual `qwen3-vl:2b-instruct`. O [guia de execução](execucao_local.md) registra a instalação, os comandos e a configuração do ambiente. O modelo juiz `gemma3:4b` também foi instalado e executado localmente.

| Componente usado | Função | Configuração registrada no piloto |
| --- | --- | --- |
| Ollama 0.40.3 | Servir os modelos na própria máquina | `127.0.0.1:11434` |
| `qwen3-vl:2b-instruct` | Corrigir a imagem, transcrever a imagem e corrigir somente o texto | Temperatura 0; contexto de 8.192 tokens; 18 chamadas bem-sucedidas |
| `gemma3:4b` | Julgar as duas avaliações com acesso à imagem, sem nomear os caminhos | Temperatura 0; contexto de 8.192 tokens; seis julgamentos válidos |

O uso do mesmo Qwen nas três etapas do notebook 02 mantém constante o modelo que atribui a nota. O Gemma foi escolhido como juiz de outra família, embora essa separação não torne seus votos uma medida independente de verdade. Os manifestos de execução guardam os digests dos modelos para identificar exatamente as versões usadas.

Essa escolha elimina cobrança por chamada de API neste piloto. Ela não elimina custo de máquina, energia ou manutenção, que ainda não foram medidos. Os tempos observados dependem deste equipamento, do carregamento dos modelos e da ordem das chamadas.

### 3. Implementação do experimento pareado

O [notebook 02](../notebooks/02_experimento_correcao.ipynb) aplica os dois caminhos às **mesmas imagens e repetições**. O modelo `qwen3-vl:2b-instruct` é usado tanto na correção direta quanto na transcrição e na correção do texto, para manter o modelo corretor constante. A chamada final do caminho por transcrição recebe apenas o texto produzido pela etapa anterior. A imagem é corrigida pela orientação EXIF, convertida para RGB e enviada como JPEG.

O protocolo registra modelo, configuração, rubrica, escala, amostra, hash da imagem, notas, justificativas, transcrição, duração e tokens. As respostas de nota são solicitadas em formato estruturado e notas fora da escala são rejeitadas. Cada etapa concluída é salva em `data/experiments/02_correcao/<RUN_NAME>/`, com possibilidade de retomada sem repetir chamadas bem-sucedidas da mesma configuração. A nota de referência não é enviada ao modelo.

No modo de demonstração, o notebook usa `data/notas_sinteticas_demo.csv`: **764 notas aleatórias entre 0 e 10**, geradas com semente 42 e marcadas como `SIMULADA_ALEATORIA`. A rubrica desse modo também é provisória. Esse arquivo foi criado para testar leitura, pareamento e cálculo de métricas. **Ele não contém validação humana e não pode sustentar conclusões sobre acurácia ou concordância.** O modo de estudo real exige `data/notas_humanas.csv`, uma rubrica definida e uma nova execução.

### 4. Notebook de resultados e juiz LLM

O [notebook 03](../notebooks/03_resultados_juiz.ipynb) lê os registros do notebook 02, forma pares completos e apresenta tabelas e gráficos de notas, diferenças, tempo, tokens, transcrição e estabilidade. Ele só calcula métricas contra avaliadores quando configurado para uma execução com notas humanas. Os três gráficos e as tabelas do piloto já estão gravados no notebook para apresentação.

Como análise complementar, `gemma3:4b` recebe a imagem, a rubrica e as duas notas com justificativas, identificadas apenas por **A** e **B**. O juiz não recebe o nome do caminho nem a nota de referência. A posição A/B é invertida entre as duas repetições de cada resposta. Cada julgamento, justificativa, tempo e consumo de tokens é registrado em `data/experiments/03_juiz/<RUN_JUIZ>/`. Foi escolhido um modelo de outra família para evitar que o corretor avalie diretamente as próprias saídas. Mesmo assim, a decisão do juiz continua sujeita a erros de leitura, preferência por posição e influência das justificativas.

## Resultados do piloto técnico

A execução `demo_local_02` usou **três respostas**, dos lotes 9, 16 e 18, com **duas repetições por resposta**. As 18 inferências previstas terminaram com sucesso: seis correções diretas, seis transcrições e seis correções do texto. Formaram-se seis pares completos.

| Medida nos seis pares | Caminho direto | Caminho por transcrição |
| --- | ---: | ---: |
| Nota média automática | 7,00 | 3,67 |
| Tempo total de parede | 60,74 s | 43,91 s |
| Tempo médio por par | 10,12 s | 7,32 s |
| Tokens totais de entrada e saída | 26.113 | 29.817 |
| Chamadas ao modelo | 6 | 12 |
| Custo de chamadas de API | US$ 0 | US$ 0 |

As notas por resposta, constantes nas duas repetições deste piloto, foram:

| Lote e imagem | Nota direta | Nota por transcrição | Diferença direta menos texto |
| --- | ---: | ---: | ---: |
| 9 / 34 | 7 | 3 | 4 |
| 16 / 17 | 7 | 2 | 5 |
| 18 / 4 | 7 | 6 | 1 |

![Gráficos das notas, diferenças e tempo médio dos dois caminhos](figuras/comparacao_caminhos.png)

*Figura 1. Saída da execução salva do notebook 03. Os pontos repetidos de uma mesma resposta coincidem porque as notas não mudaram entre as duas chamadas.*

O tempo do caminho por transcrição soma **25,57 s de transcrição** e **18,33 s de correção textual**. A primeira chamada pode incluir o carregamento do modelo, e a ordem das etapas foi fixa. Por isso, a diferença de tempo desta amostra não deve ser tomada como desempenho geral dos caminhos.

As notas automáticas das três respostas não mudaram entre as duas repetições do mesmo caminho, neste piloto. A amostra é pequena e as duas repetições não bastam para estimar estabilidade em outros textos ou configurações. Uma transcrição teve similaridade exploratória de **0,31** com a linha correspondente de `words.csv`; esse arquivo não foi verificado como transcrição humana de referência. O caso deve ser inspecionado, sem interpretar o valor como taxa de erro de OCR.

![Similaridade exploratória da transcrição e diferença de notas](figuras/similaridade_transcricao.png)

*Figura 2. Comparação exploratória com `words.csv`. Cada ponto representa uma resposta; as duas repetições coincidem no gráfico.*

### Resultado do juiz LLM

O Gemma 3 produziu **seis julgamentos válidos** sobre os seis pares. Escolheu a opção **A nas seis consultas**. Como A/B foi invertido, houve três votos para cada caminho, e a escolha mudou entre as duas repetições de **cada uma das três respostas**. O tempo médio foi **7,2 s por julgamento** (43,0 s no total), além do tempo dos caminhos de correção.

| Resposta | Repetição 1: opção A | Voto | Repetição 2: opção A | Voto |
| --- | --- | --- | --- | --- |
| Lote 9, imagem 34 | Texto | A | Direto | A |
| Lote 16, imagem 17 | Texto | A | Direto | A |
| Lote 18, imagem 4 | Texto | A | Direto | A |

![Votos por caminho e por posição do juiz LLM](figuras/juiz_llm.png)

*Figura 3. Os três votos por caminho decorrem da troca de posição. O juiz escolheu a primeira opção nas seis consultas.*

Esse resultado mostra uma forte preferência observada pela primeira posição neste piloto. **Não há vencedor identificável pelo juiz** nesta execução. A inversão de posição foi útil para detectar o problema; com apenas dois julgamentos por resposta, ela não separa completamente efeito de posição de variação entre chamadas.

## Decisões metodológicas e motivo

| Decisão | Motivo |
| --- | --- |
| Comparar os caminhos nas mesmas respostas | Evitar que diferenças entre imagens expliquem a diferença entre notas. |
| Manter o mesmo modelo corretor nos dois caminhos | Isolar, tanto quanto possível, o efeito de disponibilizar a imagem ou apenas a transcrição para a nota. |
| Fazer a transcrição em chamada separada | Medir o tempo e os tokens da etapa e examinar seu possível efeito na nota. |
| Repetir cada resposta | Observar se as notas e escolhas se mantêm entre execuções. |
| Registrar configuração, digest do modelo e resultados por chamada | Permitir auditoria e retomada sem misturar execuções distintas. |
| Usar notas sintéticas apenas no piloto técnico | Verificar o fluxo antes de obter a referência humana, sem atribuir validade científica a notas inventadas. |
| Usar juiz de outra família e inverter A/B | Acrescentar uma análise cega aos nomes dos caminhos e verificar sensibilidade à ordem. |

## O que ainda não pode ser concluído

Ainda não se pode dizer qual caminho concorda mais com avaliadores humanos. Faltam **notas humanas verificadas e uma rubrica real**. As diferenças entre notas automáticas mostram apenas que os caminhos responderam de forma diferente às três imagens testadas. A correlação e o erro em relação às notas aleatórias de demonstração não têm interpretação de validade. O juiz LLM apresentou viés de posição neste piloto e não resolve essa ausência de referência humana.

Os valores de tempo e tokens descrevem somente a execução local registrada. O custo de API é zero, mas o custo computacional completo não foi estimado. A transcrição existente em `words.csv` ainda precisa de verificação antes de servir como referência de OCR.

## Próxima etapa proposta

1. Definir com o orientador a rubrica, a escala e o procedimento de avaliação humana. Registrar quem avalia cada resposta e como divergências entre avaliadores serão tratadas.
2. Produzir `data/notas_humanas.csv` com `lote,image_id,nota_referencia`, sem substituir avaliações reais por notas sintéticas. Selecionar uma amostra maior e documentar sua composição por lote e qualidade da imagem.
3. Executar novamente o notebook 02 em modo real, com um novo nome de execução. Reportar cobertura, falhas, MAE, RMSE, viés e correlações sobre respostas com nota humana, agregando as repetições por resposta para evitar pseudorreplicação.
4. Executar o notebook 03 nessa nova execução. Manter a análise do juiz separada da avaliação contra humanos e revisar o protocolo de julgamento antes de usar seus votos como evidência comparativa.
5. Conferir manualmente uma amostra de transcrições e casos de maior divergência entre os caminhos para investigar se a diferença de nota vem da leitura da imagem, da transcrição ou do critério de correção.

## Arquivos para consulta durante a apresentação

- [Inventário dos dados](../notebooks/01_entendimento_dos_dados.ipynb)
- [Experimento de correção](../notebooks/02_experimento_correcao.ipynb)
- [Resultados, gráficos e juiz LLM](../notebooks/03_resultados_juiz.ipynb)
- [Guia de execução local](execucao_local.md)
- [Descrição do projeto](project.md)

Os registros brutos do piloto ficam em `data/experiments/` no ambiente local e são ignorados pelo Git. Para reproduzir os gráficos em outra máquina, é preciso levar esses registros ou executar novamente os notebooks com os modelos instalados.
