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

O notebook registrou 24.978 tokens de entrada na correção direta, 24.798 na transcrição e 2.222 na correção textual. A similaridade exploratória entre uma transcrição do modelo e `words.csv` foi 0,31. `words.csv` não é uma transcrição humana verificada, portanto essa diferença indica um caso para inspeção, não uma taxa de erro de OCR.

O custo de chamadas de API é zero porque as inferências usam o servidor local. O notebook não estima energia, compra de hardware ou manutenção. O modelo pequeno também pode perder conteúdo em manuscritos longos ou difíceis. Revise transcrições e justificativas antes de interpretar notas; para medir concordância com avaliadores, substitua as notas sintéticas por avaliações humanas reais.

## Visualização e juiz LLM no notebook 03

Baixe o segundo modelo visual com `ollama pull gemma3:4b` e execute o [notebook 03](../notebooks/03_resultados_juiz.ipynb). Ele já contém tabelas e gráficos do piloto salvo. Ao reexecutar, lê `data/experiments/02_correcao/demo_local_02/`, compara notas, tempos e tokens dos dois caminhos e consulta o Gemma 3 para julgar os pares. O juiz recebe a imagem, a rubrica e as duas avaliações como A/B, sem o nome do caminho ou a nota de referência. A ordem A/B é invertida entre as duas repetições de cada imagem. Os juízos ficam em `data/experiments/03_juiz/demo_local_02_gemma3_4b/` e são reaproveitados quando a configuração não muda.

No piloto, houve seis juízos válidos sobre três respostas. O Gemma 3 escolheu A nas seis consultas. Como a ordem foi invertida, isso produziu três votos para cada caminho e escolhas divergentes nas duas repetições de todas as respostas. Portanto, o juiz deste piloto mostrou preferência pela posição e não sustenta a escolha de um caminho vencedor. O tempo médio do juiz foi 7,2 s por par, sem cobrança de API; energia e hardware não foram contabilizados. As notas de referência continuam sendo sintéticas. Para comparar com um avaliador humano, execute primeiro o notebook 02 com notas humanas reais e depois configure no notebook 03 o novo `RUN_ORIGEM` e `TIPO_REFERENCIA = "humana"`.
