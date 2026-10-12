# Comparação de caminhos para correção automática de respostas manuscritas

## Proposta

O projeto compara dois caminhos de correção automática de respostas manuscritas:

1. **Correção multimodal direta:** a imagem da resposta é enviada ao modelo multimodal, que interpreta o conteúdo e devolve a nota.
2. **Correção baseada em transcrição:** a imagem é primeiro transcrita para texto; em seguida, a nota é atribuída usando apenas a transcrição.

Os dois resultados serão comparados à nota atribuída por um avaliador humano, considerada a referência da avaliação.

## Dimensões de comparação

### Concordância e erro

- Correlação de Pearson ou Spearman;
- Coeficiente de correlação intraclasse (ICC);
- Erro absoluto médio (MAE);
- Raiz do erro quadrático médio (RMSE);
- Viés médio;
- Análise de Bland–Altman, quando aplicável.

### Custo e desempenho operacional

- Número de chamadas à API;
- Consumo de tokens;
- Custo financeiro estimado;
- Tempo total de processamento;
- Tempo de cada etapa do pipeline.

### Estabilidade

- Variação das notas em execuções repetidas;
- Frequência de alterações na nota ou no resultado final;
- Sensibilidade a pequenas variações de execução.

## Desenho experimental

A comparação deve usar as mesmas respostas em ambos os pipelines, em um desenho pareado. Para garantir a comparabilidade, devem ser controlados:

- modelo utilizado;
- prompt;
- temperatura e demais parâmetros de geração;
- formato da resposta;
- versão da API ou do modelo;
- número de execuções por resposta.

Também é importante registrar separadamente os erros de transcrição, pois eles podem explicar eventuais perdas de desempenho no segundo caminho.

## Implementação local

O [guia de execução local](execucao_local.md) documenta o backend Ollama usado no notebook 02, os comandos de instalação, os dados de demonstração e o resultado do piloto. O [notebook 03](../notebooks/03_resultados_juiz.ipynb) visualiza os resultados e usa um segundo modelo local para comparar, sem identificar o caminho, as duas avaliações de cada resposta. As notas sintéticas do piloto servem apenas para testar o fluxo; a comparação científica depende de notas humanas e rubrica reais.
