# 13.2 — resultado do diagnóstico autorizado v18

Em 10/12/2026, executado o diagnóstico após aprovação “Vamos seguir.”, protocolo v17 e implementação congelada no commit **9776f3b**. Interrompido na primeira fatura Azul por **recusa do contrato**, sem retomada. A 13.2 permanece aberta; a arquitetura não foi homologada.

## Resultado

Seis solicitações novas: um metadado, quatro contagens dos quatro ativos gen/dev sintéticos autorizados e uma inferência de fatura Azul. IDs557–562; todosHTTP200, nenhum503/retry. O Gemini retornou `STOP`, com1138 tokens de entrada e1897 de saída reportados, dentro de12000/4000. Não houve truncamento informado, falhaHTTP ou prova de erro de quota.

A resposta foi recusada antes da admissão/validação PHP de fatura com `grouped_shape_or_source_rejected`/`invalid_union`. Zero extrações aceitas, padrões solicitados/admitidos, desenvolvimentos extraídos, reutilizações ou cálculos financeiros. A fatura Verde não chegou a ser inferida. A fase de comparação não foi iniciada.

## Causa observada, sem reparar a resposta

A auditoria posterior usa somente a resposta gen/dev recebida e o schema local congelado, sem origem ou referência esperada. Há **105 violações `invalid_string_format`**. O modelo copiou números com vírgula decimal, ponto de milhar e percentuais: `101,000`, `3.098,85`, `18%` e `0%`, em campos que exigem strings decimais com ponto, escala fixa e alíquota proporcional. O header total_paid já veio em formato canônico; não se presume consistência entre campos.

No JSON estão presentes dois contratos, duas memórias,12 cobranças regulares e um ajuste, totalizando17 entradas. Isso não certifica fidelidade dos valores, semântica ou cálculo e não demonstra melhora cega. O contrato canônico não foi alcançado. O registro medido preservado mostra `observed_items=0` porque a expansão do wire falhou antes de produzir uma observação canônica; isso **não significa que o modelo omitiu todas as linhas**.

A transformação de schema preexistente (`provider_schema`/`wire_schema`) fornece os formatos string como descrição, preservando a exigência regex na validação local. HTTP200 demonstra que houve resposta, não que os formatos locais foram cumpridos. Nenhuma descrição, schema, guarda, decimal ou resposta foi ajustado durante a execução. Não converter vírgulas/percentuais para reabilitar este resultado, não completar dados e não calcular sobre a resposta rejeitada. Comparação financeira e econômica ficaram não medidas.

## Contabilidade e integridade

Ledger556→**562**, primeiras556 linhas íntegras. SHAfinal **d534d5dbb2b08d2113ba603d5dd2ec565bdc6e9f95eb7726fc4af374221a508f**, sem solicitação pendente/pausa. A tabela adicional marca a fase consumida; o histórico de solicitações não foi editado. Atribuição com consultas comuns: integral299/389 e adaptativo260/389. Tetos aprovados755/provedor/global e389/braço mantidos; o saldo técnico193 não autoriza retomada ou outra rodada.

Reserva equivalente de inferência adicionalUS$0,0136, acumuladaUS$4,6512; rateio local novoUS$0,000023534024. Gasto real Free Tier não auditado, US$20/15API/3local/2encargos preservados. Não se declara economia do Plano B. A autorização do protocolo foi consumida pela interrupção; a comparação condicional ficou bloqueada. Gate de repetição recusou antes de credenciais por `initial_ledger_changed_or_authorization_consumed`, sem nova API. Gate final também recusa por novo pacote/revisão humana/auditoria local pendentes.

393 testes docs passaram antes da execução (15novos), com controle de quatro gen/dev em HTTP simulado/ledger temporário e PHP/OCR reais. Os301 arquivos de baseline e cinco arquivos de runtime congelados continuam idênticos após a execução.51 não rastreados preexistentes, resultados históricos, produção/RC/D1–D24 preservados. Nenhuma regressão completa API/frontend nova, extração de avaliação/negativos, promoção global, implantação ou início de13.3.

## Evidências e próximo trabalho

Resumo: `phase-13.2-diagnostic-summary-v18.json`; tentativas, incluindo a resposta JSON sem alteração de valores: `phase-13.2-diagnostic-attempts-v18.json`; resultado completo compactado: `phase-13.2-diagnostic-results-v18.json.gz`;105 caminhos/schema/valores inválidos: `phase-13.2-diagnostic-shape-audit-v18.json`. Os hashes estão no resumo. O relatório mantém a recusa original, sem reinterpretá-la como aceite.

Recomendação: continuar **offline** na representação numérica do wire, distinguindo codificação explícita de valores de reparo de resposta; manter escala, null, sinal, guardas de origem e PHP estritos. Uma representação numérica alternativa precisa preservar todos os campos em fixtures gen/dev e passar por nova proposta/liberação antes de medir o modelo. Não inferir que basta ampliar tokens, relaxar validação ou que o saldo autoriza repetir. Nenhuma nova execução está proposta ou autorizada por este relatório. Antes da avaliação final continuam necessários candidato estável, pacote novo independente/revisado, auditoria de custo local, métricas completas e decisão explícita de arquitetura.
