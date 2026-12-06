# Pré-fechamento da 13.2 — 06/12/2026

**Ainda não é possível marcar a 13.2 como concluída segundo o protocolo aprovado.** O candidato v10 passou 281 testes e o ensaio offline, mas suas respostas de geração são simuladas. A arquitetura depende de medição real comparativa, referência independente, critérios satisfeitos e decisão registrada. O pedido de continuidade autoriza a preparação offline; não reativa a autorização consumida do piloto v4 nem amplia tetos.

## O que está demonstrado e o que falta

| Exigência de 13.1/13.2 | Evidência atual | Condição de fechamento |
|---|---|---|
| Fidelidade dos campos e bloqueio de erros conhecidos | Guardas v5–v10 e 281 testes; 18/18 documentos e 30/30 caminhos simulados exatos | Medir novas saídas do modelo e a reutilização em amostra independente |
| Referência e avaliação separadas | Corpus anterior observado; fixtures v9 de geração/desenvolvimento, sem revisão humana independente | Nova amostra congelada, com revisão independente responsável, sem ajustar com avaliação/negativos |
| Três braços comparáveis | Comparações antigas reprovaram; candidato v10 admite somente geração/desenvolvimento | Executor comparativo isolado e congelado para leitor atual, integral e adaptativo, com métricas completas |
| Precisão e cobertura | Novos ensaios não medem precisão Gemini | Nos 30 de avaliação: 100% dos campos críticos dos aceitos, ≥99,5% antes da rejeição e ≥29/30 corretos aceitos, ≥80% por modalidade/formato |
| Rejeições e finanças | Regressões adversariais e financeiras offline | 12/12 casos de rejeição seguros, zero erro crítico aceito e igualdade financeira em todos os aceitos |
| Reutilização | 12/12 desenvolvimentos reutilizados com padrões manuais | ≥15/18 conhecidos independentes corretos sem API; ≥50% de redução de chamadas no conhecido |
| Custo total | Sem auditoria operacional nova de CPU/RSS/TSV; histórico Free Tier | Medir custo completo e amortização; Plano B ≤80% do integral. Custo integral zero/consumo faltante mantém comparação inconclusiva, conforme protocolo |
| Tempo | Candidato chama OCR mesmo em caminhos nativos; passagem TSV adicional não homologada | Auditar localmente antes de API: p95 nativo conhecido ≤2 s, OCR ≤45 s, LLM ≤60 s e máximo absoluto 90 s/documento |
| Integridade e regressão | Histórico, ledger, produção e RC preservados; 281 testes docs/ | Regressão final de API/frontend/E2E e verificações aplicáveis no candidato de fechamento |
| Decisão de arquitetura | Ainda não homologada | Decisão explícita após resultados; não iniciar 13.3 antes dela |

Os critérios vêm de `phase-13.1-assessment.md` e da linha 13.2 do `PROJECT_SPEC.md`. Se o Free Tier impedir comprovar algum critério de custo, é necessária decisão explícita sobre o protocolo **antes** da nova medição; não se registra aprovação presumida. Se a medição reprovar, a 13.2 continua aberta e deve-se propor alternativa, inclusive LLM integral, sem promover padrões ou implantar a PoC.

## Caminho de encerramento

1. Consolidar cobertura e medir tempo/custo local, preservando resultados históricos. Identificar previamente se o candidato consegue cumprir as metas e o envelope de tokens.
2. Preparar novo corpus e referência para revisão independente responsável; congelar separação, versões e métricas. Os conjuntos observados continuam históricos/desenvolvimento.
3. Preparar e verificar o executor comparativo final, suas guardas, contabilidade e liberação inativa. Não habilitar avaliação no executor histórico nem fingir certificado humano.
4. Apresentar o pacote pronto com critérios, hashes, limites e orçamento para autorização específica de execução externa e revisão dos tetos. O saldo atual não autoriza sequer um preflight novo.
5. Executar uma rodada congelada, se autorizada, sem alterações durante a medição; consolidar métricas, regressão e decisão de arquitetura. Só então avaliar a marcação `[x]` de 13.2.

## Envelope candidato — INATIVO, não é autorização ou liberação

Uma primeira passada completa com 60 documentos por braço requer, no pior caso, **181 novas solicitações**: 1 consulta de metadados, 60 contagens comuns, 60 inferências integrais e até 60 adaptativas. O braço atual é local. Não inclui outro piloto separado, retries automáticos ou chamadas adicionais; geração/desenvolvimento funcionam como etapa inicial da mesma medição congelada, com parada em falha crítica.

| Limite acumulado | Autorizado atualmente | Candidato máximo |
|---|---:|---:|
| Provedor Gemini | 413 | 588 |
| Por braço, com rateio comum | 210 | 294 |
| Global | 600 | 600 |
| Orçamento global | US$ 20 | US$ 20 |

O ledger está em 407: integral 128, adaptativo 132, contexto comum 143 e histórico 4. Acrescentar 61 consultas comuns e 60 por braço resulta em atribuição máxima integral 290 e adaptativo 294, com contexto comum dividido por arredondamento superior. Restariam 12 solicitações no teto global, que **não** seriam autorização para retomar uma execução interrompida.

Com a reserva equivalente histórica de US$ 0,0136 por inferência, 120 inferências acrescentariam US$ 1,6320; acumulado equivalente US$ 5,2088, dentro dos US$ 15 reservados à API. Isso não é cotação atual nem cobrança observada. Serviço pago e dados reais continuam proibidos; somente Gemini Free Tier e sintéticos. Confirmar disponibilidade/quota, tier, adequação do modelo e tokens no preflight autorizado, dentro do mesmo teto. Custo local e encargos permanecem no orçamento global aprovado, com medição pendente.

Este envelope é cálculo de capacidade para revisão, **não está pronto para execução**: faltam os pré-requisitos acima. Nenhum limite de código, autorização ou release foi alterado. A evidência estruturada está em `phase-13.2-preclosure-assessment.json`. Validação desta preparação: aritmética decimal/contagens e identidade do ledger conferidas automaticamente; nenhuma credencial carregada, API chamada ou dado privado enviado.
