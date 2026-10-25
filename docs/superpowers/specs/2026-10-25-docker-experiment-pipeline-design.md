# Pipeline Docker para o experimento de respostas manuscritas

## Objetivo

Criar uma aplicação Python executável por Docker Compose que rode o experimento completo sobre as imagens disponíveis, compare três abordagens de correção e gere resultados reproduzíveis. A máquina hospedeira não precisa instalar Tesseract, pacotes Python nem Ollama; precisa ter Docker/Compose. O serviço Ollama roda em CPU dentro do Compose, com os modelos guardados em volume persistente.

## Escopo do experimento

Cada resposta é identificada por `(lote, image_id)` e processada em duas repetições por padrão, para manter o desenho atual. O inventário é descoberto dinamicamente em `data/Lote=*/imgs/`; no conjunto observado há 764 imagens nos lotes 7 a 29. `data/words.csv` tem transcrição humana associada a todas essas imagens, além de linhas de lotes sem imagem local.

As três abordagens compartilham rubrica, escala, corretor textual e formato de saída:

1. **Multimodal direto:** envia a imagem ao modelo visual local para obter nota e justificativa.
2. **OCR do modelo:** transcreve a imagem com o modelo local e envia a transcrição e a rubrica ao corretor textual.
3. **OCR clássico:** transcreve com Tesseract em português e envia a transcrição e a rubrica ao mesmo corretor textual.

O texto de referência de `words.csv` não é enviado às abordagens de correção. Ele é usado pelo validador humano para calcular CER e WER das transcrições produzidas pelos caminhos 2 e 3. Métricas de nota contra avaliadores humanos são calculadas somente quando `data/notas_humanas.csv` estiver disponível e for validado; esse arquivo não existe no estado atual do repositório. A rubrica e a escala são configuração explícita da execução. Notas sintéticas não são apresentadas como referência humana.

## Comparação com LLM juiz

O juiz avalia os três pares de abordagens: multimodal direto × OCR do modelo, multimodal direto × OCR clássico e OCR do modelo × OCR clássico. Cada par é julgado em duas condições pareadas:

- **Visual:** imagem, rubrica e avaliações anônimas A/B.
- **Assistido por transcrição:** mesmos dados mais o texto validado de `words.csv` como apoio para leitura.

A ordem A/B é igual nas duas condições e alterna entre repetições. Cada julgamento registra preferência, vencedor, justificativa, tokens, duração e condição. A condição assistida usa a transcrição como contexto; `words.csv` não contém rótulos de preferência e, portanto, não realiza fine-tuning ou validação da correção do juiz. As conclusões devem distinguir votos do juiz de validação humana.

Com 764 respostas e duas repetições, o máximo esperado é 9.168 chamadas ao juiz (764 × 2 × 3 pares × 2 condições), além das inferências das abordagens. Falhas são registradas e retomáveis.

## Arquitetura

### Serviços Docker

- `pipeline`: imagem Python slim com dependências do projeto, Tesseract e dados `por`. Lê o dataset montado e grava os resultados da execução.
- `ollama`: serviço local de inferência usando imagem oficial, exposto apenas na rede interna do Compose. Os pesos dos modelos ficam em volume nomeado e persistem entre execuções. O cliente verifica ou baixa os modelos configurados antes da inferência.

O `compose.yaml` na raiz oferece um comando único para executar `python -m pipeline.main`. O serviço Python aguarda o Ollama estar saudável. A execução em Mac usa CPU dentro do container; não depende do Ollama instalado no host nem do Metal.

### Módulos Python

```text
pipeline/
  __init__.py
  main.py
  config.py
  data.py
  runner.py
  storage.py
  clients/
    ollama.py
  approaches/
    direct_multimodal.py
    model_ocr.py
    tesseract_ocr.py
  validators/
    human_reference.py
    visual_judge.py
    transcript_assisted_judge.py
  Dockerfile
```

Cada arquivo de abordagem contém uma classe pública com uma interface comum de execução e resultado. `PipelineRunner` coordena abordagens e validadores sem incorporar detalhes de Ollama ou Tesseract. `HumanReferenceValidator` carrega e pareia o texto validado e, opcionalmente, notas humanas. As classes do juiz diferem apenas pelo acesso à transcrição de referência e compartilham o mesmo cliente Ollama.

### Entrada e saída

`config.py` centraliza caminhos, modelo corretor, modelo juiz, rubrica, escala, repetições, limite opcional e nome da execução. `main.py` expõe opções de linha de comando para a configuração do run e para continuar uma execução interrompida; os padrões cobrem todo o conjunto disponível e retomam registros concluídos.

Cada execução grava em `data/experiments/pipeline/<run_name>/`:

- `config.json`: parâmetros, modelos, hash de configuração e timestamp;
- `predictions.jsonl`: uma linha por resposta, repetição e abordagem, incluindo falhas;
- `human_metrics.json`: cobertura e CER/WER, mais métricas de nota quando houver notas humanas;
- `judge.jsonl`: uma linha por resposta, repetição, par de abordagens e condição;
- `summary.json`: cobertura e resumos agregados.

Os registros são anexados após cada etapa. Uma etapa bem-sucedida do mesmo hash de configuração não é repetida; uma etapa com erro pode ser retomada. O run não sobrescreve resultados de outra configuração.

## Validação e falhas

O carregador valida colunas, chaves duplicadas, imagens e pareamento com `words.csv`. Referências ausentes são contabilizadas e excluídas das métricas textuais, sem excluir a execução da abordagem. Erros de OCR, grading ou juiz ficam com status e mensagem e não apagam resultados anteriores.

CER/WER normalizam maiúsculas e espaços em branco, preservando acentos e pontuação, conforme os notebooks 02 e 03. As métricas são apresentadas por chamada e resumidas por resposta, evitando que repetições aparentem ser respostas independentes.

## Critérios de aceitação

- `docker compose run --rm pipeline` inicia toda a execução sem dependências de OCR ou inferência instaladas no host além de Docker/Compose.
- O run padrão descobre todas as imagens pareadas disponíveis e executa as três abordagens.
- Tesseract usa o idioma português dentro do container; Ollama usa volume persistente para pesos dos modelos.
- CER/WER são calculados contra `words.csv`; métricas de nota só são chamadas humanas quando a fonte de notas contém notas reais.
- O juiz produz registros para os três pares e duas condições, com controle de ordem e retomada independente por condição.
- Falhas e retomadas não misturam configurações e não alteram os dados de entrada.

## Fora de escopo

- Fine-tuning de pesos do modelo juiz.
- Criação de notas humanas ou edição de `words.csv`.
- Aceleração GPU no container Mac.
- Alterações nos notebooks para que dependam da nova implementação; eles continuam como material exploratório e de apresentação.
