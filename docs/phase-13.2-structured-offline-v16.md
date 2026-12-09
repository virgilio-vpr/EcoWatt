# 13.2 — candidato estruturado v16, somente offline

Em 08/12/2026, implementado o próximo passo aprovado: separar cabeçalho, demandas contratadas, memória técnica e cobranças, admitindo primeiro a fatura completa. A 13.2 permanece aberta; arquitetura não homologada e 13.3 não iniciada.

## Contrato e sequência

`extraction_poc_structured_v16.py` exige `header`, `contracted_demand`, `metered_demand` e `billing`. Azul exige contratos ponta/fora de ponta; Verde exige contrato único. A memória técnica exige ponta e fora de ponta nas duas modalidades. As cobranças regulares e os ajustes DIC/COSIP usam grupos distintos. Ajustes exigem `other_charge/other/not_applicable`, natureza não aplicável e unidade null, impossibilitando o posto `unresolved` do DIC observado na v14.

Os campos usam aliases nomeados, declarados no pedido. Cada número, null, unidade, componente, natureza e rótulo técnico é obrigatório, inclusive os zeros e preços null das linhas não faturáveis. Apenas tipo e posto das entradas técnicas são codificados pelo caminho do objeto. O decodificador reorganiza as linhas por grupo e expande nomes; não inventa linhas, completa ausências, altera valores, arredonda ou consulta origem/referência. O codificador de fixtures aceita somente DTO válido e verifica preservação de todos os campos e rótulos. Não é uma ferramenta para reparar respostas antigas.

O executor novo `extraction_poc_execute_offline_v16.py` usa os mesmos limites, contrato canônico, PHP e guardas v5–v11, inclusive evidência estrutural do OCR. Extração integral e fallback recebem somente a fatura. Em geração, a proposta separada de padrão só ocorre após admissão da fatura pela origem e pelo PHP. O padrão ainda precisa reproduzir a própria fatura por leitura local guardada antes de entrar na biblioteca temporária. Fatura recusada não solicita padrão. Padrão inválido não entra na biblioteca; uma fatura já válida pode permanecer aceita sem padrão. Não há cliente externo v16 habilitado.

`extraction_poc_measure_v16.py` preserva a medição v12 e altera somente a validação da observação para fatura sem padrão, pois a proposta agora é uma etapa separada. Referência, alinhamento e oráculo financeiro continuam após o encerramento dos contadores. A regra preexistente de resolução de posto da ociosa permanece nas guardas canônicas; o codec novo não a executa nem corrige respostas.

## Envelope

A reserva local calculada com 560 tokens de documento é **10013** para fatura e **5881** para padrão, cada qual abaixo de 12000. Fatura e padrão juntos excedem a reserva e são bloqueados. Não foi removido campo obrigatório nem aumentado teto para fazê-los caber. Cada etapa mantém saída máxima de 4000. Esses números são a reserva do builder, não contagem real do Gemini, validação de sua gramática ou prova de que toda resposta completa cabe em 4000 tokens. Bytes serializados também não provam isso.

A separação acrescenta uma inferência por padrão de geração admitido. Exige protocolo, contabilidade, testes de liberação e orçamento próprios antes de qualquer execução externa; não se reutiliza autorização v14 consumida.

## Verificação

- Suíte completa docs: **358 testes aprovados**, 16 novos. Transportes externos apenas simulados.
- Ensaio `python3 -B docs/extraction_poc_rehearse_v16.py --output /tmp/resultado-v16-novo.json`: **36/36 caminhos exatos e financeiramente iguais** sobre 18 fixtures v9 de geração/desenvolvimento, com PDF/OCR e validação/cálculo PHP reais. Respostas de inferência são manuais, produzidas exclusivamente pelo cliente simulado: 24 faturas +6 propostas de padrão. Seis padrões admitidos somente em temporário, 12 reutilizações locais; bibliotecas e ativos descartados ao fim.
- Codec preserva os 14 campos e rótulos de todos os itens nas 18 fixtures. Reagrupamento pode alterar a ordem, sem mudar identidades ou valores; o oráculo financeiro compara as saídas por identidade até o centavo.
- As quatro respostas antigas gen/dev da v14 (552/553/554/556) continuam recusadas pelo codificador estrito, sem preenchimento das linhas ausentes. Resultados históricos e códigos medidos não foram editados.
- `--execute` recusou execução antes de credenciais, com zero chamadas. Ledger antes/depois idêntico em **556**, SHA `d757f4ce7ebeaebcc067d38d43a0893207ceb74c076c74c0ed4d3d89cc751bb2`; reserva equivalente acumulada US$4,6376, sem interrupção/pausa.
- Os 51 arquivos preexistentes não rastreados e todos os arquivos históricos foram preservados. Produção/RC/D1–D24 inalterados. Nenhuma nova suíte completa de API/frontend é alegada nesta etapa.

Resumo e hashes: `phase-13.2-structured-offline-v16.json`. Evidência integral com as 36 linhas: `phase-13.2-structured-offline-v16.json.gz` (gzip determinístico do JSON bruto produzido pelo ensaio, `mtime=0`). Os hashes dos quatro módulos no ensaio correspondem às fontes finais.

Os 16 testes novos incluem campos obrigatórios, zeros/null explícitos, postos, precisão decimal, quantidade inventada, omissão/duplicação, colunas deslocadas, leituras técnicas trocadas, conflito nativo/OCR e bloqueio de avaliação. A matriz de seis adulterações passa por integral, geração e fallback, verificando recusa antes da validação de fatura PHP simulada e nenhuma solicitação de padrão. Testes separados confirmam a sequência de admissão e o replay do padrão, sem acesso à referência dentro do executor.

## Cobertura e limites

| Grupo | Conferência preservada / limite |
|---|---|
| Cabeçalho e contratos | Guarda v7, somente gramática sintética conhecida |
| Memória técnica | Guarda v6 exige dois postos e leitura final em kW; v10/v11 preservam prova estrutural e política nativo/OCR |
| Contadores anterior/atual e multiplicador | Reconhecem posição/papel das colunas; não são novos campos extraídos, nem há comprovação universal do histórico do medidor |
| DMCR | Nota conhecida excluída; outros quadros/semânticas não homologados |
| Faturamento, ociosa, DIC/COSIP, ultrapassagem e reativos | Guardas v5/v8/v9 preservadas, com cardinalidade e ausência nas formas declaradas |
| Texto literal de `source_label` | Preservado pelo codec; as guardas admitem rótulos lógicos, sem certificar todo caractere |
| Campos/layouts fora do contrato | Sem cobertura universal: leitura ativa/reativa detalhada, número do medidor, fator de potência, outras taxas/créditos e layouts comerciais exigem contrato e evidência próprios |

O schema torna omissões estruturais recusáveis; não obriga o modelo a acertar valores e não substitui o vínculo com a origem. Respostas manuais exercitam a integração, sem constituir melhora Gemini, avaliação cega ou homologação. Nenhum resultado congelado foi reinterpretado como sucesso; nenhum dado de avaliação/negativos foi extraído para ajustar o candidato.

## Capacidade antes da próxima execução

`phase-13.2-validation-capacity-v16.json` registra uma estimativa inativa para evitar aumentos sucessivos sem visão do fechamento. Restam 32 solicitações no provedor e 44 globais; o braço integral está em 296/296, inclusive rateio compartilhado.

Mantendo apenas para dimensionamento um lote de 60 documentos/seis padrões, a comparação completa passa de até181 para até187 solicitações: 1 metadado +60 contagens +60 integrais +60 faturas/fallbacks adaptativos +6 propostas de padrão. Seriam 743 acumuladas mesmo sem diagnóstico anterior. Não cabe nos tetos588/600.

Um diagnóstico condicional de até12 solicitações mais essa comparação requereria até199 novas/755 acumuladas; a atribuição conservadora resultaria em389 integral/362 adaptativo, comUS$1,8088 adicionais de reserva equivalente de inferências (US$6,4464 acumulados), sem estimar ainda todos os rateios locais/encargos nem afirmar gasto real Free Tier. A vaga503 é apenas hipótese de dimensionamento, sem retry novo ativo. Estes valores não são tetos aprovados nem autorização ou protocolo executável.

Antes de pedir execução, é preciso consolidar um único protocolo com esses custos e limites, cliente de dois estágios e gates testados. Primeiro, o diagnóstico deve comprovar faturas completas; só então propor padrões. Uma avaliação final exige candidato congelado e pacote independente revisado; r2 já observado não pode se tornar evidência cega. Os critérios aprovados continuam, inclusive Plano B≤80% do integral em custo equivalente, com gasto real separado. Nenhum teto, serviço pago, conjunto de critérios ou política de retry foi alterado nesta etapa.
