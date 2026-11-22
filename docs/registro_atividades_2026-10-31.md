# Registro de atividades do experimento

**Período registrado:** 25–31 de outubro de 2026

**Estado ao fechar este registro:** execução `all_lots_pipeline_01` concluída; próximos trabalhos ficam pendentes.

Este documento atualiza o histórico do experimento desde o relatório de 12 de outubro. Para preparar uma apresentação, consulte também o [contexto consolidado do experimento](contexto_apresentacao_experimento.md), que contém o resumo dos resultados e a investigação dos erros.

## Atualizações e entregas

### Referência humana para transcrição

Foi esclarecido que `data/words.csv` contém transcrições validadas por humanos. O arquivo passa a ser o benchmark de OCR: as saídas de transcrição são comparadas a essa referência por CER e WER. A avaliação de transcrição permanece separada da avaliação das notas.

### Expansão do escopo experimental

A execução foi preparada para cobrir todos os lotes disponíveis, em vez do piloto anterior de três imagens. O conjunto usado na execução final contém 764 imagens de 23 lotes, com duas repetições para cada uma das três abordagens.

### Pipeline completa

Foi criada a pasta `pipeline/`, com classes organizadas por responsabilidade e um ponto de entrada em `pipeline/main.py`. As abordagens implementadas são:

1. **Multimodal direta:** imagem e rubrica são enviadas ao modelo para produzir nota e justificativa.
2. **OCR por modelo local:** o modelo transcreve a imagem e outro passo usa a transcrição para atribuir a nota.
3. **OCR clássico:** Tesseract transcreve a imagem e o avaliador textual atribui a nota.

A validação humana compara as transcrições com `words.csv`. A avaliação das notas pode usar `data/notas_humanas.csv`, quando fornecido. O juiz LLM realiza comparações pareadas entre abordagens, com condição visual e condição assistida pela transcrição humana.

### Execução em Docker Compose e acompanhamento

- `compose.yaml` configura a aplicação e o serviço Ollama em containers.
- `pipeline/Dockerfile` instala as ferramentas necessárias no container, incluindo Tesseract com idioma português.
- As dependências passaram a ser centralizadas no `requirements.txt` da raiz; o arquivo duplicado `pipeline/requirements.txt` foi removido.
- Foram adicionadas barras de progresso com `tqdm` nas inferências e nos julgamentos, junto de logs de início, retomada e falhas.
- Os modelos do Ollama ficam em volume persistente; os resultados são escritos em `data/experiments/pipeline/<run_name>/` e permitem retomada.

### Candidatos para ampliar o benchmark

Foi criado [modelos_multimodais_locais.md](modelos_multimodais_locais.md), com modelos locais candidatos adequados ao Mac mini M4 com 16 GB registrado na documentação. A lista inclui Qwen3-VL 4B, GLM-OCR, Qwen2.5-VL 3B, Gemma 3 4B, MiniCPM-V 4.6 e alternativas maiores para teste de compatibilidade. Esses candidatos foram pesquisados e documentados, mas **não foram incluídos na execução final desta rodada**.

## Execução final

| Item | Resultado |
|---|---:|
| Imagens | 764 |
| Lotes | 23 (7–29) |
| Repetições | 2 |
| Abordagens | 3 |
| Inferências previstas e registradas | 4.584 |
| Inferências bem-sucedidas | 3.811 (83,1%) |
| Inferências com erro | 773 (16,9%) |
| Juízos válidos | 6.270 |
| Juízos com erro | 154 |
| Julgamentos pulados por falta de saídas válidas | 2.744 |

Modelos usados nesta execução: `qwen3-vl:2b-instruct` para correção/transcrição e `gemma3:4b` para juiz. A configuração usou a rubrica de demonstração. Não havia `data/notas_humanas.csv`; por isso, não foram calculadas métricas de nota contra avaliadores humanos.

### Resultado de transcrição

As médias por resposta foram:

| Abordagem | CER | WER |
|---|---:|---:|
| OCR do modelo | 11,3% | 25,0% |
| Tesseract | 64,4% | 94,6% |

Nesta rodada, o OCR do modelo ficou mais próximo de `words.csv`. Esse resultado se refere à transcrição e não demonstra qualidade de atribuição de nota.

### Erros investigados

- **773 falhas de inferência:** 559 respostas vieram com `done_reason="length"` e foram classificadas pela pipeline como truncamento; 151 falhas HTTP 500 informaram encerramento inesperado do runner; 39 foram `unexpected EOF`; 16 foram transcrições vazias do Tesseract; e 8 foram interrompidas por limite de repetição de tokens.
- **154 falhas de juiz:** 151 encerramentos inesperados do runner e três `EOF`.
- **Memória:** logs do Ollama registraram `llama-server process no longer running` com `signal: killed`; o cgroup do serviço registrou `oom_kill=236`. Isso aponta para pressão de memória no ambiente Docker/VM. `memory.max` estava ilimitado, portanto não foi identificado um limite específico configurado no cgroup.
- **Interpretação de `length`:** a mensagem da pipeline diz “limite de contexto”, mas a API fornece apenas a razão de parada por comprimento. Ainda não foi determinado se essas gerações atingiram limite de contexto ou limite de saída.
- **Tesseract vazio:** as 16 imagens correspondentes ainda precisam de inspeção manual para determinar a causa.
- **Juiz:** os votos mostram forte preferência pela posição A; o juiz deve permanecer exploratório até que o protocolo trate esse viés.

Detalhes dos erros, contagens por etapa e cautelas estão em [contexto_apresentacao_experimento.md](contexto_apresentacao_experimento.md).

## Próximos passos registrados

1. Reduzir a pressão de memória e investigar as 559 gerações `length`; retomar as chaves com falha após os ajustes.
2. Inspecionar as transcrições vazias do Tesseract e casos com CER/WER altos.
3. Ajustar o protocolo do juiz para controlar a preferência pela opção A.
4. Fazer um piloto dos modelos listados em `modelos_multimodais_locais.md`, medir compatibilidade e memória e só então ampliar aos aprovados.
5. Criar `data/notas_humanas.csv` e uma rubrica real antes de avaliar a qualidade das notas.

## Arquivos entregues

- [Notebooks de análise e experimento](../notebooks/)
- [Pipeline e classes das abordagens](../pipeline/)
- [Configuração Docker Compose](../compose.yaml)
- [Dependências únicas](../requirements.txt)
- [Guia de execução](execucao_local.md)
- [Modelos candidatos](modelos_multimodais_locais.md)
- [Contexto para apresentação e investigação detalhada dos erros](contexto_apresentacao_experimento.md)

## Complemento de 16 de novembro de 2026

- A auditoria dos registros reconcilia as 773 falhas de inferência e as 154 falhas do juiz por etapa e classe de erro.
- Foram inspecionadas as 75 imagens sem OCR bem-sucedido do modelo e as oito imagens que produziram 16 saídas vazias do Tesseract. Todas contêm escrita manuscrita visível; os 68 casos de OCR do modelo falharam com `length` nas duas repetições.
- Foram revisados exemplos transcritos com CER/WER baixos e altos. O modelo visual teve exemplos exatos e casos com erro de caracteres acima de 0,85; o Tesseract variou de exato a CER acima de 1,3.
- A métrica por similaridade foi implementada como Levenshtein por caractere com normalização NFC, caixa e espaços, escala `[0,1]` e conversão linear para a escala de nota configurada.
- A configuração do Ollama agora limita modelos simultâneos, permite escolher o contexto inicial e tenta novamente falhas transitórias e respostas `length` de forma limitada. O experimento completo não foi reiniciado.
- Relatório detalhado: [análise das falhas da execução](analise_falhas_all_lots_pipeline_01.md).
