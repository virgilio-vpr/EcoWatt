# 13.2 — diagnóstico protegido v29 pronto para autorização específica

Em12/12/2026, objetivo esclarecido: concluir a prova de conceito13.2 para decidir a arquitetura e só então avançar13.3. O usuário aprovou explicitamente **1100solicitações acumuladas globais/provedor e600por braço**, mantendoUS$20,GeminiFreeTier,sintéticos e semretries. Registro em `phase-13.2-completion-cap-authorization-v28.json`, vinculado ao roteiro v28. Essa revisão de tetos não reabre pilotos consumidos nem homologa arquitetura.

## Operação concreta preparada

Novo diagnóstico finito: **até33solicitações**(1metadado,16contagens frescas do pedido completo,16inferências). Somente os quatro sintéticos gen/dev já revisados, dois nativos, um digitalizado e um híbrido. A/B comparam PDF/texto local bruto comMINIMAL; C/D comparam a mesma transcrição/tarefa semântica comMINIMAL/HIGH. Ordem alternada congelada; não há ajuste de prompt/schema/modelo durante a medição, retry, retomada, geração de padrão, comparação cega ou implantação.

`phase-13.2-diagnostic-plan-v29.json` congela os33identificadores de operação, modelo gemini-3.5-flash-lite, limites12000entrada/4000saída incluindo thinking,25s/HTTP e90s/célula, regras/fontes/contratos e hashes dos módulos experimentais. Mudança de fonte/código exige novo congelamento. Ativos são conferidos por hash antes de credenciais/reserva. O escopo de leitura desta etapa é quadro faturável/total/DMCR, não identidade/contratada/memória integral para homologação da13.2.

Estado atual: preparado para solicitar autorização específica; **não executado**, sem arquivo `phase-13.2-diagnostic-execution-authorization-v29.json`. CLI--execute recusa antes de chave e escrita no ledger. Esse arquivo será emitido somente após autorização expressa vinculada ao plano finito, e não pode autorizar a comparação final493ainda sem pacote próprio. Não há confirmação de tier de faturamento pela consulta models.get; operação é condicionada à confirmação FreeTier do usuário já exigida pelo protocolo.

## Segurança operacional implementada

- `extraction_poc_finite_ledger_v29.py`: não inicializa/migra/reset o ledger. Confere arquivo inicial568 e hash, reserva comBEGINIMMEDIATE, operações em ordem e únicas, cap33, limites1100/600 e reservaAPI≤US$15. Todas as33do diagnóstico são debitadas conservadoramente ao integral, conforme a proposta aprovada. Preços equivalentes sãoDecimal e registros anteriores não são reprecificados.
- Claim de execução novo e de uso único em flag própria; não substitui flags históricas. Reservas e resultados só nos IDs>568 da própria operação. Repetição/etapa consumida/pêndencia é recusada; crédito de uma etapa não autoriza outra. Histórico lógico das568linhas é conferido antes/depois. Crash/pêndencia exige auditoria, nunca retry automático.
- `extraction_poc_diagnostic_transport_v29.py`: URL fixa Gemini, key somente em cabeçalho, sem redirect, SDK/retry/cache/ferramentas. Contagem envia generateContentRequest completo, com modelo/instrução/schema/documento. Capacidade do metadado é verificada, versão da geração é registrada e mudança no meio do ensaio é recusada. JSON/schema incorreto não é reparado. Respostas recebidas ficam no ledger privado antes da pontuação; erro de JSON externo preserva corpo limitado e hash, errosHTTP preservam evidência segura limitada/redigida, credencial nunca é armazenada em resposta ecoada.
- `extraction_poc_diagnostic_v29.py`: integra matriz e transporte protegido, exigindo ProtectedTransport; a CLI instancia o cliente REST de URL fixa. Journal0600, JSON de resultado em pasta0700 e sem sobrescrita. Quebra operacional/schema/uso/integridade para; rejeição semântica com schema válido fica registrada e mede o contraste seguinte, sem admitir fatura. Contabiliza precisão por campo antes da admissão separada da recusa e conserva os denominadores.

Recursos do processo de execução: memória virtual≤768MiB,CPU≤1500s,alarme de parede1800s. Somente HTTP/JSON/leitura de ativos já prontos, sem OCR novo/subprocessos de cálculo no diagnóstico. Pela convenção0,10/CPU-h e0,01/GiB-h, o envelope isolado desses limites é menor queUS$0,10equivalente local. A nova reserva máxima de16gerações éUS$0,2176equivalente sob12000/4000, dentro dosUS$15API; FreeTier esperado zero, gasto efetivo não auditado. Não afirmar economia econômica completa ou auditoria local histórica por essa reserva. O custo local medido é registrado por intervalo único sem somar etapas sobrepostas.

## Telemetria sem fabricar thinking=0

A resposta histórica v20 reportava prompt1447,candidatos1870,total3317, semthoughtsTokenCount. Não consultar isso antes da execução faria o mock exigir um campo que pode ser omitido. O adaptador novo mantém thinking_tokens=null quando não reportado.

A [referência oficial UsageMetadata](https://ai.google.dev/api/generate-content), consultada em12/12/2026, define o total como prompt+tool-use+thoughts+candidatos. Quando total/prompt são inteiros consistentes, `total-prompt` é usado como limite conservador da saída incluindo thinking, sem afirmar contagem de thinking separada. Sem total íntegro nem thinking explícito, para. Tokens de ferramentas não planejadas, totais inconsistentes ou limite>4000 são recusados. Entrada≤12000 permanece obrigatória. Não há conversão de valor/categoria da fatura ou reabilitação da resposta568 nessa auditoria de metadados.

[CountTokens oficial](https://aistudio.google.com/api-reference/tokens/count-tokens) confirma generateContentRequest para contar também instruções e outros controles. Os exemplosHTTPinjetados testam esse formato; a aceitação real do provedor ainda não foi medida.

## Evidência de preparação e limitações

Testes usam chave fictícia com opener injetado e cópias privadas em/tmp. Exercitam33reservas/16células, histórico568preservado, erroHTTPsemretry,JSONmalformado preservado, método/ordem/pêndencia/claim/resultado antigo recusados, proteção da CLI antes de chave, uso/token/capacidade/versão e comparação de precisão antes da recusa. A baseline568é preservada como fixture temporária para que uma regressão futura não tenha de resetar o ledger real. Com autorização live presente, o teste que invocaria a CLI real é pulado por segurança.

A candidata continua não humana/independente. Os modelos não recebem gabarito; a referência e as regras conhecidas são usadas localmente na pontuação/guardas. UFER permanece reativo, com o código interno energy_te atribuído separadamente pela regra ENEL já existente. Nenhuma fatura é admitida ou calculada neste diagnóstico; localização declarada não é comprovação geométrica de produção. Passar no diagnóstico não encerra13.2: faltam candidato integral estável, pacote novo independente/revisado, comparação atual/integral/adaptativo, critérios de custo/latência/reutilização/financeiro e decisão final.

## Próxima decisão específica

Aprovar tetos não equivale a ordenar uma execução de API. A instrução inicial do usuário exige plano novo e autorização específica para cada medição após pilotos consumidos. O pedido agora é somente executar **este diagnóstico v29,até33chamadas,FreeTier,sintéticos,semretry**, dentro dos novos tetos aprovados. No pior caso ledger568→601; integral301→334/adaptativo263, muito abaixo1100/600. Ele não autoriza493chamadas da comparação final nem13.3.

Comando somente depois da autorização vinculada:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=docs python3 docs/extraction_poc_diagnostic_v29.py --execute --assets /tmp/ecowatt-v22/assets --output /tmp/ecowatt-diagnostic-v29
```

Até lá, o mesmo módulo sem--execute apenas informa o hash do plano e não carrega credenciais. Nenhum serviço de produção,RC/D1–D24,resultado histórico ou51arquivo preexistente não rastreado foi alterado. Ledger permanece568;13.2 aberta, sem publicação ou homologação.

Validação final: **599 testes docs aprovados** (551 anteriores +11 do orçamento/autorização +37 do protocolo protegido). Ensaio integrado com HTTP injetado passou33requisições/16células,568→601somente em cópia temporária; ledger real568 intacto. Nenhuma regressão API/frontend completa nova ou execução Gemini foi alegada.
