# 13.2 — plano de encerramento e reserva do caminho completo v28

**Atualização:** o usuário aprovou os tetos1100/600 na resposta “Autorizar tetos 1.100/600”. A autorização está em `phase-13.2-completion-cap-authorization-v28.json`; não reabre pilotos ou aprova arquitetura. A descrição abaixo preserva o roteiro que fundamentou a decisão.

Em12/12/2026, o usuário esclareceu: “Preciso concluir o item13.2 para seguir com a próxima fase.” O objetivo é encerrar a PoC com evidências e decisão de arquitetura, não publicar o aplicativo nem iniciar13.3 com critérios pendentes. Não há autorização implícita para exceder tetos, dados reais, serviço pago ou implantação.

## O que falta para realmente concluir

Os551testes docs e a matriz mock v27 verificam instrumentos e segurança do ensaio; não são resultados Gemini nem comprovação dos critérios de13.1. A candidata atual ainda não tem avaliação externa completa, referência final independente/revisada ou prova de reutilização/custo/latência. As comparações anteriores falharam; o piloto v20 recusou uma Azul por trêsUFER ativos e umUFDR como demanda medida. A regra interna UFER/energy_te foi esclarecida offline emv26, sem reabilitar essa resposta.

Critérios de encerramento permanecem: ≥99,5% de precisão antes da rejeição,100% dos campos críticos corretos nos aceitos, ≥29/30 legíveis aceitos corretamente e≥80% por modalidade/formato,12/12negativos recusados, zero erro crítico aceito, igualdade financeira em centavos nos aceitos, ≥15/18reutilizações conhecidas, economia de chamadas/custo e metas de latência do protocolo13.1. Precisão parcial/recusar tudo não atende. Custos inconclusivos não se tornam economia comprovada usando apenas uma cotação equivalente. A regressão API/frontend/E2E e a decisão explícita de arquitetura vêm no fechamento.

## Caminho finito proposto

1. Completar candidato sem rede: leitura integral/células e identidade/contratada/memória, classificação separada e atribuição interna rastreável, validação PHP/financeira e replay dos padrões. Integrar adaptador isolado com ledger real transacional e testes de falha, sem credenciais/rede por padrão. Não confundir a leitura diagnóstica limitada v27 com extração integral para a avaliação final.
2. Congelar diagnóstico exploratório dos quatro gen/dev já revisados pelo agente: até33solicitações(1metadado+16contagens+16inferências), sem retry/padrão/implantação, medindo PDF/texto e MINIMAL/HIGH. Revisão pelo agente permanece declarada como não humana/independente. Se não houver candidato adequado, registrar a falha e encerrar essa autorização; não repetir pilotos indefinidamente.
3. Somente se o diagnóstico justificar prosseguir, estabilizar e congelar o candidato e um pacote sintético novo com60documentos(6geração/12desenvolvimento/30avaliação/12negativos), com referência revisada por usuário/responsável independente antes da avaliação. Não reciclar avaliação observada ou contar conversões como independentes. A aprovação técnica dessa referência não será fabricada. Avaliação final não usa as saídas para ajustar o candidato.
4. Comparar leitor atual inalterado, integral e adaptativo no mesmo corpus, com geração/replay de padrões, fallbacks contados, uso/custo/latência/negativos/financeiro e reutilização por estrato. Sem rede no leitor atual. Sem retry oculto, alteração do prompt/schema/modelo no meio da avaliação ou promoção global de padrões.
5. Executar regressão de fechamento, confrontar todos os critérios e submeter a decisão. Só marcar13.2concluída se critérios satisfeitos e decisão registrada; só avançar13.3após aprovação explícita. Falha mantém13.2aberta conforme spec, com parecer conclusivo e alternativa fundamentada, sem alegar homologação.

## Por que os tetos atuais não reservam esse caminho

Ledger preservado:568solicitações; atribuição histórica integral301/adaptativo263; tetos aprovados755globais/provedor e389por braço. A antiga comparação187 já projetava integral392 e não cabe; com o diagnóstico33 antes dela, nem o teto global comportaria o caminho. Além disso,187era estimativa da arquitetura anterior: não serve como orçamento suficiente automático para o fluxo separado de leitura/classificação.

Proposta conservadora nova, calculada por `extraction_poc_completion_budget_v28.py`:

| Etapa | Gerações | Contagens frescas | Metadados | Solicitações máximas |
|---|---:|---:|---:|---:|
| Diagnóstico4documentos/16células | 16 | 16 | 1 | 33 |
| Comparação integral60documentos, até2gerações/documento | 120 | 120 | — | 240 |
| Adaptativo60documentos, até2gerações/fallback +6padrões separados | 126 | 126 | — | 252 |
| Metadado da comparação | — | — | 1 | 1 |
| Total novo | 262 | 262 | 2 | 526 |

Pior caso acumulado: **1094globais/provedor;575integral;516adaptativo**. A reserva debita conservadoramente as33do diagnóstico ao integral e arredonda o único metadado comum da comparação para cima nos dois braços, conforme a contabilidade conservadora de teto; não altera a atribuição histórica nem esconde uma chamada comum. Reutilização/recusa precoce podem economizar chamadas, mas economias e folgas não autorizam outras etapas.

**Proposta de revisão de tetos:1100globais/provedor e600por braço**, exclusivamente para esse caminho, mantendoUS$20global(15API/3local/2encargos), Gemini FreeTier e dados sintéticos. Os6de folga global não autorizam retry ou piloto novo. Não aplicar esses tetos sem aprovação explícita; o arquivo de orçamento os rotula como propostos/não aprovados. Não é autorização de execução do pacote final ainda não preparado.

A comparação493é limite de roteiro, não executor final homologado: admite até duas gerações por documento/braço e uma geração extra por padrão de geração, cada qual com contagem fresca. Se o candidato precisar de mais operações/tokens, não ampliar, reduzir amostra ou emprestar saldo; parar e repropor antes de medir. As etapas de revisão/cabimento e liberação continuam necessárias, mesmo que o teto seja aprovado.

## Reserva equivalente e gasto real

Documentação oficial [Gemini3.5Flash-Lite Standard](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite), consultada em12/12/2026: entradaUS$0,30/milhão e saída incluindo thinkingUS$2,50/milhão como referência paga; FreeTier para entrada/saída. Sob12000/4000 por geração,262gerações reservam **US$3,5632equivalentes novos**, ou **US$8,2280acumulados** com osUS$4,6648históricos, sem reprecificar histórico. A conta usaDecimal, nãofloat.

Essa reserva se refere às gerações, não prova custo total: chamadas de contagem/metadados continuam no ledger/tetos, e tarifa aplicável/tier/quota da conta, custos locais acumulados, CPU/RSS/OCR e encargos precisam da auditoria de fechamento. Sem contratação paga ou aumento dosUS$20. Dados reais continuam proibidos; limites12000/4000,25s/tentativa e90s/documento preservados, sem elevar tempo para acomodar dois estágios. Se não couber, registrar inviabilidade em vez de alongar limites implicitamente.

## Estado e decisão necessária

`phase-13.2-completion-assessment-v28.json` consolida critérios não medidos, ledger e projeção. O módulo não acessa rede, não altera caps/ledger e não emite autorização. A liberação geral para concluir13.2 é respeitada; **aumentar os tetos numéricos requer decisão específica**, pois os atuais foram fixados pelo usuário e não cobrem o roteiro.

A decisão pendente agora é aprovar ou manter os tetos de solicitações, não reconfirmar o objetivo nem aprovar arquitetura sem evidências. Mantidos755/389, este caminho completo não está reservado; não consumir saldo em mais um diagnóstico apresentando-o como encerramento garantido. Mesmo com1100/600, cumprir os critérios depende dos resultados, não da quantidade de chamadas.

ZeroAPI/credencial,nova inferência ou reset do ledger nesta consolidação;51não rastreados,históricos,produção/RC/D1–D24 preservados.13.2 continua aberta. A implementação anterior v27 e seus551testes permanecem evidência de instrumentação, não de aprovação da arquitetura.

Consolidação validada com599testes docs aprovados na entrega conjunta v28/v29. Tetos ativos para o novo roteiro1100/600; orçamentoUS$20 e restrições mantidos.
