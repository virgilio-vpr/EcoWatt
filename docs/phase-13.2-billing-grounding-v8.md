# Conferência offline de demanda faturada e TE/TUSD — 13.2, v8

Em 05/12/2026, a guarda independente `extraction_poc_billing_grounding_v8.py` foi ligada ao novo executor candidato `extraction_poc_execute_grounded_v8.py`. Confere demanda faturada (`measured_demand`) e consumo ativo TE/TUSD antes das guardas preservadas v7, v6, v5 e do PHP. A tarefa 13.2 permanece aberta e a arquitetura não está homologada. Produção, contrato compartilhado, interpretador e regras financeiras não foram alterados.

A guarda reconhece o quadro de faturamento sintético, uma declaração regular única de oito colunas e seu limite `TOTAL A PAGAR`. Usa âncoras fixas de demanda e consumo, sem receber padrão proposto ou referência esperada. Aceita linhas em uma só linha ou com os números na linha seguinte, e colunas reordenadas conforme a declaração da própria origem. As equivalências OCR dos nomes BASE_ICMS/ALIQ_ICMS continuam limitadas aos nomes declarados; valores não são deslocados, arredondados ou reparados. Alíquotas percentuais fracionárias são recusadas quando a conversão para o DTO perderia precisão; não se usa arredondamento para fazê-las caber.

Para cada linha coberta, confere quantidade, preço com tributos, tarifa sem tributos, valor, PIS/COFINS, base de ICMS, alíquota e ICMS. Tipo, componente, posto, natureza não aplicável e unidade são determinados pelas âncoras. A correspondência é biunívoca por papel da linha: demanda por posto, consumo ponta/fora de ponta separado em TE e TUSD. Não depende da ordem dos itens ou de semelhança financeira. Recusa omissão/duplicação na resposta, duplicação na origem, componente/posto/unidade desconhecidos, colunas extras/ilegíveis e linhas cobertas fora do quadro declarado. A identidade textual literal de `source_label` continua fora dessa comparação, pois o DTO permite rótulos lógicos.

Pelo menos uma camada precisa ter as quatro linhas de consumo e a demanda única ou as duas demandas por posto. Uma camada com uma linha inteira ausente pode ser suprida por outra completa; toda linha presente nas demais camadas deve concordar nos oito campos e no papel. Duas camadas incompletas não são combinadas silenciosamente. Linha reconhecível com números ilegíveis ou estrutura malformada não pode ser descartada em favor de outra fonte. Ausência não é convertida em zero. Divergência entre valores presentes em texto nativo/OCR retorna `native_ocr_conflict`; na reutilização local impede fallback.

Os recibos incluem hashes, nomes/ordem das colunas e vínculos entre linhas de origem, linhas de valores e índices dos itens, sem valores numéricos observados. Extração integral, geração/admissão temporária, reutilização e fallback exigem os recibos v8, além dos anteriores. Recibos v7 não liberam reutilização v8. O CLI `--execute` permanece bloqueado antes de credenciais ou abertura do ledger para escrita.

## Verificação

- `python3 -m unittest discover -s docs -p 'test_*.py'`: 234 testes aprovados, incluindo 23 novos. Adulterações cobrem todos os oito campos em demanda/TE/TUSD, omissão/duplicação, troca de componente/posto, colunas deslocadas, declaração duplicada/incompleta, fonte parcial, unidades desconhecidas e conflitos nativo/OCR. Testes dos caminhos integral, geração de padrões, reutilização e fallback confirmam a guarda; spies verificam recusas antes do PHP. Há tentativa de contornar a guarda pelo interpretador local e recusa de padrão que omite TE.
- `python3 docs/extraction_poc_rehearse_executor_v8.py --output /tmp/resultado-v8-novo.json`: ensaio com PHP/OCR reais nos 18 sintéticos de geração/desenvolvimento, evidenciado em `phase-13.2-billing-grounding-v8.json`. Avaliação e negativos não são processados pelo ensaio.
- 18/18 extrações locais exatas e financeiramente iguais; 30/30 caminhos simulados exatos e financeiramente iguais: seis integrais, seis gerações/admissões temporárias, 12 reutilizações e seis fallbacks. Cada resultado aceito tem uma fonte completa com cinco linhas cobertas na Verde ou seis na Azul, além dos recibos das guardas anteriores.
- Replay integrado preserva 392 e 394 como aceitas; 406 e 407 continuam recusadas, a crítica 407 antes do PHP. Resultados e respostas históricos permanecem intactos.
- Respostas simuladas derivam do leitor local, sem novas inferências Gemini; referências são usadas somente na pontuação e comparação financeira após a admissão. Bibliotecas são temporárias e descartadas; não há publicação global, medição cega ou comprovação de generalização comercial.
- Zero API/credencial. Ledger preservado em 407, com snapshots/hash antes e depois iguais. Tetos 413/provedor, 210/braço, 600 globais, orçamento US$ 20 e restrição a Gemini Free Tier/sintéticos mantidos. A autorização v4 consumida não é reutilizada.

## Cobertura restante

| Grupo | Estado após esta etapa |
|---|---|
| Demanda faturada e consumo ativo TE/TUSD | Conferência independente dos oito campos numéricos e dos papéis/cardinalidade no protocolo sintético declarado |
| Cabeçalhos e demanda contratada | Guarda v7 preservada |
| Memória técnica | Guarda v6 preservada, incluindo exclusão da nota DMCR conhecida |
| Ociosa e DIC/COSIP conhecidos | Guarda limitada v5 preservada |
| Ultrapassagem e UFER/UFDR/DUR | Ainda sem conferência independente completa dos campos e cardinalidade |
| Avisos de ausência e outras cobranças/rótulos | Ainda sem conferência universal de presença/ausência na origem |
| Rótulos literais, outros layouts, cabeçalhos de página repetidos e imagens comerciais | Fora da comprovação desta gramática sintética delimitada |

Um teste acrescenta itens de ultrapassagem e demanda reativa à proposta e chama apenas a guarda v8: demonstra que esses grupos são ignorados por ela, sem alegar aceitação pelo contrato/PHP reais ou pelo motor. Igualdade financeira não certifica fidelidade universal.

O próximo passo recomendado permanece offline: criar fixtures independentes de geração/desenvolvimento para ultrapassagem, reativos e avisos de ausência e ampliar a conferência nesses grupos. Não usar avaliação/negativos observados para ajustar a solução. Não iniciar 13.3 nem outro piloto; antes de execução externa, apresentar proposta concreta de critérios/orçamento para autorização específica.
