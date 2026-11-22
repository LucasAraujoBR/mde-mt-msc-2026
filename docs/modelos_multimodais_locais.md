# Modelos multimodais locais para ampliar o benchmark

**Levantamento em 25/10/2026.** Este documento propõe candidatos para uma próxima rodada do experimento. Os modelos ainda não foram integrados nem avaliados no dataset; tamanho de download e desempenho geral publicados pelos autores não garantem boa leitura de manuscrito em português.

## Ambiente de referência

O setup local descrito em [execucao_local.md](execucao_local.md) é um Mac mini com chip M4 e 16 GB de memória unificada. A pipeline atual usa Ollama dentro do Docker Compose, portanto a memória disponível para o serviço depende também do limite configurado no Docker Desktop. Os tamanhos abaixo são os artefatos listados no catálogo do Ollama, não o consumo total durante inferência: contexto, imagem, cache e runtime aumentam o uso de memória.

Para comparação justa, manter o mesmo arquivo de imagem, instrução de transcrição, parâmetros de geração e amostra. Validar as transcrições contra `data/words.csv` com CER e WER. Registrar também latência, falhas, versão do Ollama, tag/digest do modelo e configuração de memória. A nota e o juiz devem continuar sendo etapas separadas da transcrição, para que a avaliação de OCR não misture tarefas.

## Lista inicial

| Prioridade | Modelo/tag Ollama | Tamanho publicado | Uso no experimento | Observação |
|---|---|---:|---|---|
| Já usado | `qwen3-vl:2b-instruct` | 1,9 GB | Multimodal geral e OCR de referência | Mantém a linha de base já configurada. A página do modelo indica entrada de imagem e OCR em vários idiomas. |
| Alta | `qwen3-vl:4b-instruct` | 3,3 GB | Substituto multimodal direto | Escala imediatamente acima da linha de base. Requer Ollama 0.12.7 ou posterior. |
| Alta | `glm-ocr` | 2,7 GB | OCR dedicado de imagem | Candidato especializado, leve e diretamente comparável com Tesseract e OCR do Qwen. Validar primeiro a capacidade com caligrafia cursiva e português. |
| Alta | `qwen2.5vl:3b` | 3,2 GB | Comparação de família/geração multimodal | Modelo anterior com suporte a imagem e foco declarado em compreensão de documentos. Útil para medir se a geração mais recente melhora neste conjunto. |
| Média | `gemma3:4b` | 3,4 GB | Multimodal geral | Já é usado como juiz; pode também ser avaliado como transcritor, mantendo seus resultados de juiz e OCR identificados como tarefas distintas. |
| Média | `minicpm-v4.6` | 1,6 GB | Multimodal leve / OCR exploratório | Projetado para uso em dispositivos de borda, compatível com Ollama e com foco em eficiência visual. É uma opção interessante para o Mac, mas precisa ser validada no dataset manuscrito. |
| Exploratória | `qwen3-vl:8b-instruct` | 6,2 GB | Maior capacidade multimodal | Pode caber em 16 GB em execução isolada, mas é mais sensível ao limite de memória do Docker e ao tamanho do contexto. Fazer piloto reduzido antes do lote completo. |
| Exploratória | `deepseek-ocr:3b` | 6,7 GB | OCR especializado | Promissor para extração de documentos, mas pesado para o ambiente e requer Ollama 0.13.0 ou posterior. Começar por amostra pequena e medir memória. |

Os tamanhos e recursos foram consultados nas páginas oficiais do [Qwen3-VL](https://ollama.com/library/qwen3-vl), [GLM-OCR](https://ollama.com/library/glm-ocr), [Qwen2.5-VL](https://ollama.com/library/qwen2.5vl), [Gemma 3](https://ollama.com/library/gemma3), [MiniCPM-V 4.6](https://ollama.com/library/minicpm-v4.6) e [DeepSeek-OCR](https://ollama.com/library/deepseek-ocr). Essas informações mudam com novas tags e quantizações; fixar a tag e guardar o digest na execução.

## Candidatos menos adequados ao Mac deste projeto

- `llama3.2-vision:11b` ocupa cerca de 7,8 GB e a página do Ollama informa que a entrada imagem+texto é suportada em inglês. Como o benchmark avalia respostas em português, não é prioridade.
- `mistral-small3.1` ocupa cerca de 15 GB; não é uma opção prática com 16 GB de memória compartilhada, especialmente junto do macOS e Docker Desktop.
- Variantes a partir de 12B devem ficar fora da primeira rodada. O peso pode ocupar grande parte da memória antes de considerar cache, imagens e outros serviços.

## Plano recomendado para a próxima rodada

1. **Piloto de compatibilidade:** uma amostra fixa e estratificada de respostas fáceis, médias e difíceis; testar `qwen3-vl:4b-instruct`, `glm-ocr`, `qwen2.5vl:3b`, `gemma3:4b` e `minicpm-v4.6` junto da linha de base `qwen3-vl:2b-instruct`.
2. **Porta de memória:** registrar memória máxima e estabilidade do serviço Ollama dentro do Compose. Só levar `qwen3-vl:8b-instruct` e `deepseek-ocr:3b` para o lote completo se o piloto terminar sem pressão de memória ou reinicialização do container.
3. **Benchmark completo:** executar todos os modelos aprovados sobre a mesma amostra e repetições, com nomes de execução distintos. Não misturar resultados de tags/digests diferentes.
4. **Análise:** ordenar por CER/WER contra `words.csv`, latência mediana e taxa de falhas. Examinar amostras de erro para diferenciar substituição de palavra, omissão, pontuação e falha de leitura.

### Atualização necessária do runtime

O documento de execução local registra Ollama 0.40.3 no piloto histórico. Esse runtime não satisfaz os requisitos publicados para Qwen3-VL, GLM-OCR ou DeepSeek-OCR. A pipeline Compose usa a imagem `ollama/ollama:latest`; antes do próximo benchmark, definir uma versão compatível de forma reproduzível, atualizar também o Ollama instalado no Mac se for usá-lo fora do Compose e guardar a versão efetivamente usada. Não atualizar o runtime no meio de uma comparação.

## Referências de modelos

- [Qwen3-VL no Ollama](https://ollama.com/library/qwen3-vl) — tags, tamanhos, capacidades visuais e runtime mínimo publicado.
- [GLM-OCR no Ollama](https://ollama.com/library/glm-ocr) — OCR multimodal e tags disponíveis.
- [Qwen2.5-VL no Ollama](https://ollama.com/library/qwen2.5vl) — variantes 3B/7B e compreensão de documentos.
- [Gemma 3 no Ollama](https://ollama.com/library/gemma3) — variantes multimodais e janela de contexto.
- [MiniCPM-V 4.6 no Ollama](https://ollama.com/library/minicpm-v4.6) — foco em execução de borda e suporte ao Ollama.
- [DeepSeek-OCR no Ollama](https://ollama.com/library/deepseek-ocr) — OCR especializado e requisito de versão.
- [Llama 3.2 Vision no Ollama](https://ollama.com/library/llama3.2-vision) — tamanhos e idioma documentado para entrada multimodal.
- [Mistral Small 3.1 no Ollama](https://ollama.com/library/mistral-small3.1) — tamanho e modalidade.
