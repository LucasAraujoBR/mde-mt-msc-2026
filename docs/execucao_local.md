# Execução local do notebook 02

O [notebook 02](../notebooks/02_experimento_correcao.ipynb) usa o Ollama em `127.0.0.1:11434`. Nenhuma chave de API é necessária. O mesmo modelo visual, `qwen3-vl:2b-instruct`, executa as três etapas: correção direta da imagem, transcrição da imagem e correção apenas do texto transcrito. A nota de referência nunca é enviada ao modelo.

## Ambiente usado no piloto

O setup foi testado em um Mac mini com chip M4 e 16 GB de memória. O Ollama instalado era a versão `0.40.3`. O modelo `qwen3-vl:2b-instruct` ocupa cerca de 1,9 GB em disco e aceita entrada de imagem e texto, conforme o [catálogo do Ollama](https://ollama.com/library/qwen3-vl%3A2b-instruct). O digest usado no piloto foi `ea422f1e73652a95479954d8572d3c8c6022f628ce2d38a1a04aae1b7f2d5300`.

## Instalação e execução

No macOS com Homebrew, instale o Ollama e inicie o servidor:

```bash
brew install ollama
ollama serve
```

Se o servidor já estiver em execução, não inicie outra instância. Em outro terminal, baixe e confira o modelo:

```bash
ollama pull qwen3-vl:2b-instruct
ollama list
```

Instale as dependências Python e abra o Jupyter na raiz do projeto:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

Na célula de configuração do notebook 02, confirme `MODELO = "qwen3-vl:2b-instruct"` e `OLLAMA_URL = "http://127.0.0.1:11434"`. `EXECUTAR_LOCAL` já está em `True`; execute o notebook para rodar o Ollama local. Com os valores iniciais, o piloto usa 3 imagens, 2 repetições e 18 inferências. Chamadas bem-sucedidas da mesma configuração são reaproveitadas. A [API de chat do Ollama](https://docs.ollama.com/api/chat) retorna tokens e duração por inferência. O notebook registra esses valores junto com o tempo de parede.

## Dados de referência

O modo inicial usa `data/notas_sinteticas_demo.csv`, com 764 notas aleatórias de 0 a 10, identificadas como `SIMULADA_ALEATORIA`. Essas notas servem para testar o fluxo. Elas não foram atribuídas por um avaliador humano e as métricas obtidas com elas não validam a correção.

Para o estudo real:

1. Crie `data/notas_humanas.csv` com as colunas `lote,image_id,nota_referencia`, uma linha por resposta. A coluna `nota_humana` também é aceita.
2. Defina `MODO_DEMONSTRACAO = False`, a rubrica e a escala de notas reais na célula de configuração.
3. Execute o notebook. Se mudar o modelo, a rubrica, a amostra ou outros parâmetros, use um novo `RUN_NAME`.

O notebook rejeita notas marcadas como sintéticas no modo de estudo real. Os registros ficam em `data/experiments/02_correcao/<RUN_NAME>/`: `config.json` guarda a configuração e o digest do modelo; `chamadas.jsonl` guarda cada etapa, sua duração, tokens, resultado ou erro. A pasta `data/experiments/` é ignorada pelo Git. Ao reexecutar com a mesma configuração, as etapas bem-sucedidas são reaproveitadas; falhas podem ser tentadas novamente.

## Resultado do teste local

O piloto gerou 18 inferências bem-sucedidas, seis por etapa, e seis pares completos de notas. Nos seis casos, o tempo de parede somado foi 60,74 s para a correção direta, 25,57 s para a transcrição e 18,33 s para a correção textual. O tempo do caminho textual foi a soma das duas últimas etapas. Esses números descrevem este piloto de três imagens; a primeira chamada inclui o carregamento do modelo e a ordem fixa das etapas afeta a comparação de tempo.

O notebook registrou 24.978 tokens de entrada na correção direta, 24.798 na transcrição e 2.222 na correção textual. A comparação exploratória do piloto foi substituída por CER/WER contra as transcrições humanas validadas em `words.csv`; valores menores indicam maior proximidade textual. Esses indicadores medem OCR, não a qualidade da nota.

O custo de chamadas de API é zero porque as inferências usam o servidor local. O notebook não estima energia, compra de hardware ou manutenção. O modelo pequeno também pode perder conteúdo em manuscritos longos ou difíceis. Revise transcrições e justificativas antes de interpretar notas; para medir concordância com avaliadores, substitua as notas sintéticas por avaliações humanas reais.

## Visualização e juiz LLM no notebook 03

Baixe o segundo modelo visual com `ollama pull gemma3:4b` e execute o [notebook 03](../notebooks/03_resultados_juiz.ipynb). Ele compara o juiz visual à condição assistida pela transcrição humana validada. As duas condições recebem os mesmos candidatos A/B e a nota de referência fica fora dos prompts. A condição assistida também recebe `words.csv` para esclarecer trechos manuscritos; seus votos são apresentados separadamente e não são uma avaliação cega à referência textual.

Os resultados registrados acima descrevem apenas o piloto histórico de três respostas. Para validar notas com avaliadores humanos, execute o notebook 02 com notas reais e depois configure no notebook 03 a execução correspondente e `TIPO_REFERENCIA = "humana"`.

## Pipeline completa em Docker Compose

A aplicação também pode rodar fora dos notebooks. Docker Compose fornece o container Python com Tesseract e o serviço Ollama; o usuário não precisa instalar esses componentes no host. Os pesos dos modelos ficam em um volume persistente. No Mac, o Ollama dentro do container usa CPU.

```bash
docker compose run --rm pipeline
```

O padrão processa todas as imagens encontradas em `data/Lote=*/imgs/`, com duas repetições, e executa as abordagens multimodal direta, OCR do modelo e Tesseract seguido do avaliador textual. O juiz compara os três pares nas condições visual e assistida por transcrição. Com 764 imagens, são até 9.168 chamadas ao juiz, além das inferências das abordagens. A primeira execução baixa os modelos configurados.

Para executar somente três respostas:

```bash
docker compose run --rm pipeline --run-name demo_3 --limit 3
```

Os registros ficam em `data/experiments/pipeline/<run_name>/`. `words.csv` valida transcrições por CER/WER. As métricas de nota contra humanos só são produzidas se `data/notas_humanas.csv` estiver presente e válido; a rubrica padrão do pipeline é de demonstração e fica identificada nos resultados.
### Retomar uma execução interrompida

A pipeline ignora chaves já concluídas com sucesso e volta a tentar as que terminaram com erro. Use o mesmo `--run-name` e a mesma configuração registrada no manifesto. Se alterar parâmetros registrados, escolha um nome novo; a pipeline rejeita configurações incompatíveis para evitar misturar resultados.

Ollama usa a imagem fixada `ollama/ollama:0.40.17`, `OLLAMA_NUM_PARALLEL=1`, no máximo um modelo carregado, retenção de cinco minutos, `restart: unless-stopped` e limite de memória `OLLAMA_MEM_LIMIT` (padrão `9g`). A partir da versão 0.2.0 da pipeline:

- as imagens enviadas aos modelos têm o lado maior reduzido a `--max-image-side` (padrão 1600 px; `0` mantém o original). As fotos têm mediana de 8,9 MP, o que inflava tokens visuais e memória do encoder. O Tesseract continua recebendo a resolução original;
- cada chamada tem `--num-predict` (padrão 2048) tokens de saída; `--repeat-penalty` é opcional;
- uma parada `done_reason="length"` é classificada como `num_predict` (limite de saída, em geral loop) ou `context`. Só a segunda recebe a tentativa com contexto 4.096 maior (até 16.384). O texto parcial, `prompt_eval_count` e `eval_count` ficam em `partial_output`, `ocr_input_tokens` e `ocr_output_tokens`, sem entrar no CER/WER;
- falhas HTTP 500/EOF têm até três novas tentativas, com espera de 5, 15 e 45 s e checagem de prontidão do Ollama;
- quando o Tesseract retorna vazio, tenta rotação por OSD e depois binarização com `--psm 6`; a variante usada fica em `ocr_variant`.

A execução `all_lots_pipeline_01` foi descartada e não deve ser retomada: as mudanças acima alteram o hash.

### GPU NVIDIA

```bash
docker compose -f compose.yaml -f compose.gpu.yaml run --rm pipeline --run-name teste --limit 3
```

### Piloto das falhas e benchmark

`data/amostra_piloto_falhas.csv` reúne as 81 imagens que falharam na execução anterior (75 sem OCR do modelo e 8 com Tesseract vazio). `data/benchmark_amostra.csv` é a amostra fixa de 120 imagens: 40 do estrato `dificil` e 80 do estrato `representativo`, sorteadas proporcionalmente por lote com semente 42. Ambas são geradas por `python utils/build_benchmark_sample.py`.

```bash
docker compose -f compose.yaml -f compose.gpu.yaml run --rm pipeline   --run-name piloto_falhas_v02 --sample-file amostra_piloto_falhas.csv --no-judge
docker compose run --rm --entrypoint python pipeline -m pipeline.inspect_run /workspace/output/piloto_falhas_v02
```

`inspect_run` grava `inspecao_ocr.csv` e classifica cada OCR como `ok`, `vazia`, `truncada_*`, `loop`, `loop_truncada`, `alucinada` (CER > 1), `transporte` ou `outro`.

O benchmark roda uma execução por modelo (`qwen3-vl:2b-instruct`, `qwen3-vl:4b-instruct`, `qwen2.5vl:3b`; `qwen3-vl:8b-instruct` só com `--with-8b`) e depois gera `benchmark_comparacao.csv`/`.md`:

```bash
utils/run_benchmark.sh --gpu
```

`--no-judge` não altera o hash; o juiz pode ser executado depois com o mesmo `--run-name`.

### Similaridade de transcrição e nota

Cada transcrição com referência recebe uma similaridade de caracteres por distância de Levenshtein. Antes da comparação, o texto passa por normalização Unicode NFC, conversão para minúsculas e compactação de espaços; acentos e pontuação são mantidos. A similaridade é `max(0, 1 - distância / max(comprimento_da_referência, comprimento_da_resposta))`, limitada a `[0, 1]`. A nota associada é linear: `nota_mínima + similaridade × (nota_máxima - nota_mínima)`. Uma transcrição vazia recebe zero; sem referência, a nota não é calculada. Essa nota mede semelhança textual, não qualidade pedagógica.

O texto completo é comparado, incluindo cabeçalho e marcas `[ilegível]` (decisão de 21/11/2026). Também são reportadas a similaridade por palavra (`word_similarity`) e a média por resposta (média das repetições). Na comparação entre modelos, `similarity_mean_itt` conta cada OCR com falha como similaridade 0, para que um modelo não pareça melhor por falhar nas imagens difíceis.

