# Correção offline v12 e piloto diagnóstico pendente

Em 06/12/2026, continuada a tarefa 13.2 conforme solicitação do usuário. Nenhuma chamada externa ou credencial real foi usada. Ledger preservado em 540, SHA `b75beb50b6ca4a32d6bdf8e9ca28629851a66adad8f27c66e95ac03b67711702`; autorização v11 consumida. Produção, RC/D1–D24 e todas as fontes/resultados anteriores preservados. 13.2 continua aberta, sem homologação ou início de 13.3.

## Correção candidata

`extraction_poc_wire_v12.py` propõe transmitir os 14 campos de cada item em uma linha JSON de colunas fixas, reduzindo repetição de nomes. Cabeçalhos e padrão continuam objetos declarativos. A expansão verifica tamanho/formato estrutural, mapeia posição para nome e copia literalmente strings/nulls; não converte tipos, arredonda, completa, troca posto, infere quantidade ou calcula resultados. O contrato v2 e as guardas de origem v5–v11 continuam obrigatórios antes do PHP. Resposta inválida segue recusada. As colunas tabulares não são a ordem física da fatura: o modelo deve mapear a ordem declarada do documento para a ordem fixa do transporte; deslocamentos são recusados pelo contrato/guardas.

A instrução candidata explicita postos e escalas por papel, inclusive memória técnica peak/off_peak na Verde, contratada/faturada unique nessa modalidade, consumo peak/off_peak em ambas, ociosa unresolved sem posto e três nulls sem quantidade/preço/tarifa, além de crédito negativo. Essa orientação deriva apenas de geração/desenvolvimento e do contrato existente. Não há medição nova de obediência do Gemini. A gramática por célula no provedor é menos específica que objetos tipados; a validação local permanece estrita. A aceitação da nova gramática pela API ainda precisa ser medida.

`extraction_poc_execute_offline_v12.py` liga a expansão à admissão e ao replay da própria geração, preservando reutilização/fallback e recibos v11. Não consulta referência esperada. O CLI externo permanece bloqueado. `extraction_poc_measure_v12.py` encerra todos os contadores antes de acessar a referência, alinhar campos ou chamar o oráculo financeiro. Metadados do documento no ensaio não contêm a referência; respostas manuais ficam exclusivamente no cliente mock. O prazo absoluto e as guardas nativo/OCR são mantidos. Referência nunca altera a admissão.

O parser puro conserva `finish_reason` e uso de tokens; resposta incompleta não fornece valor admissível. Não inventa o motivo ausente nas respostas históricas. `extraction_poc_pilot_v12.py` preserva os bytes recebidos, anexa esse metadado somente às novas reservas e exige telemetria/envelopes, sem retry.

`extraction_poc_metrics_v12.py` não aprova estratos vazios ou braços incompletos. Custo equivalente só é comparado com ambos os candidatos completos, contabilidade reconciliada e intervalos comprovadamente sem alinhamento/oráculo; caso contrário, razão null e resultado inconclusivo. Falta de amostra é explícita, sem `all([])` virando aprovação. Linhas duplicadas ou metadados alterados são recusados. A meta de 99,5% permanece por campo e estrato, sem diluir um grupo ruim na média. Nenhum resultado aprova automaticamente arquitetura ou encerra tarefa.

## Evidências locais

Reprodução: `PYTHONDONTWRITEBYTECODE=1 python3 -B docs/extraction_poc_rehearse_v12.py --output <arquivo-novo>`. Evidência em `phase-13.2-offline-v12.json`.

- 18 fixtures v9 de geração/desenvolvimento, sem extrair avaliações/negativos: **36/36 caminhos integrais/adaptativos exatos e financeiramente iguais** no PHP/OCR real.
- Seis padrões manuais admitidos apenas em temporário; **12/12 reutilizações locais**, 24 respostas mock, zero Gemini. Ativos e biblioteca temporários descartados.
- Serialização das 24 respostas manuais: 130.132→69.022 bytes (**46,96% menos**). Bytes não são tokens; não prova que toda geração conjunta caberá em 4.000 tokens. O envelope continua 12.000/4.000. Reserva conservadora de entrada com 560 tokens sintéticos de documento: 6.203 integral/9.100 conjunta, sem nova contagem no provedor.
- Replay de **26 respostas históricas geradas**, selecionadas somente em geração/desenvolvimento v11 antes de examinar conteúdo: no controle com texto declarado, cinco aceites e 21 recusas preservados. Nenhuma resposta recusada pelo controle foi readmitida; nenhuma válida foi perdida. Não é repetição da medição PDF/OCR histórica nem reescrita de seus resultados.
- Consolidação corrigida aplicada somente aos resultados congelados v11: custo adaptativo inconclusivo/razão null, tempo inconclusivo onde o alinhamento estava no intervalo e braço atual sem medição. Não extraiu novamente a avaliação nem a usou para ajustar o candidato; resumo bruto v11 preservado.
- **323 testes docs aprovados**, 25 novos (17 candidato/métricas e oito controle de piloto). Testes cobrem quantidade ociosa inventada, omissão/duplicação, deslocamento, escala inválida, conflito nativo/OCR antes do PHP, referência/oráculo fora do intervalo, estratos pequenos, contabilidade incompleta, falta de autorização, código alterado, limites persistentes, histórico alterado, interrupção e HTTP 503 sem retry.

Não houve alteração em PHP/frontend; o ensaio executa validação/cálculo existentes. As regressões completas API/frontend/E2E aprovadas no commit anterior continuam registradas como anteriores, sem alegar nova execução dessas suítes nesta etapa. Os 51 arquivos preexistentes não rastreados e todos os arquivos vinculados ao release histórico foram conferidos por hash.

Fixtures manuais e replay não comprovam melhora cega, precisão Gemini, latência/custo operacional real ou cobertura comercial. O corpus r2 permanece observado; sua avaliação/negativos não podem ajustar outro candidato para depois alegar independência.

## Próximo piloto concreto — sem autorização ativa

Proposta vinculada aos hashes em `phase-13.2-pilot-proposal-v12.json`; executor limitado `extraction_poc_pilot_v12.py`. Nenhum `phase-13.2-pilot-authorization-v12.json` ou release v12 foi emitido. Teste do CLI real `--execute` bloqueou em `specific_pilot_authorization_required_before_credentials`, sem carregar chave ou abrir ledger gravável. A autorização ampla de continuar offline não reativa a rodada interrompida.

Selecionados somente quatro documentos de geração/desenvolvimento r2 já revisados pelo usuário: gerações Azul `v11r2-family-01-case-01` e Verde com ociosa `v11r2-family-02-case-01`; desenvolvimentos digitalizado Azul `v11r2-family-01-case-02` e híbrido Verde `v11r2-family-02-case-03`. IDs, hashes e referência humana existente estão vinculados; nenhum documento de avaliação/negativo é elegível.

Até **10 solicitações novas**: 1 metadado, 4 contagens frescas, 1 integral da geração Azul, 2 gerações conjuntas adaptativas e até 2 fallbacks de desenvolvimento. A amostra integral é somente Azul por limitação de saldo do braço; não é comparação completa de modalidades/custos. A reutilização evita os fallbacks; fallback aceito ainda reprova o critério de reutilização do piloto.

Máximos acumulados: **550/provedor e global**, atribuição **294 integral/253 adaptativo**, dentro dos tetos existentes 588/294/600. O livro não reinicia. Cinco inferências máximas reservam **US$ 0,0680 equivalentes** adicionais (não gasto ou cotação); limite local candidato **US$ 0,10**, sem ampliar US$ 20 global/US$ 15 API ou autorizar pagamento. Somente Gemini Free Tier e sintéticos; faturamento/quota não são presumidos como auditados.

Sucesso exige 1/1 integral Azul exato/financeiro, 2/2 gerações conjuntas exatas com STOP e telemetria, dois padrões admitidos pelo replay da própria geração, 2/2 desenvolvimentos exatos/financeiros via reutilização sem LLM e zero erro crítico aceito. Falha do provedor, timeout, envelope/orçamento ou erro crítico aceito interrompem sem retry; autorização se consome, sem retomada pelo saldo. Não usar o piloto para alegar avaliação cega, economia comparativa, homologação ou conclusão de 13.2.

Executor e testes estão preparados; a próxima ação externa depende de **autorização explícita desta proposta**. Após ela, registrar mensagem/hashes, criar o release e executar uma única vez. Nenhuma ampliação de teto é proposta. Outra comparação completa futura exigirá referência nova e revisão de capacidade/orçamento; o saldo atual não comporta o envelope máximo de 181 solicitações.
