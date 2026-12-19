# Tarefa 13.2 — resultado da comparação exploratória v2

**Os critérios não foram atingidos. Manter 13.2 aberta, o leitor existente e a arquitetura sem aprovação; não avançar à 13.3.** A rodada sintética foi autorizada pelo usuário e concluída em 05/12/2026. A referência foi revisada pelo agente autor: este resultado é **exploratório, sem revisão humana independente ou alegação de avaliação cega**. Não demonstra melhora cega do Gemini em relação ao v1.

## Resultado que importa

180 registros: os mesmos 60 documentos em três braços. Os índices abaixo usam somente 30 avaliações e 12 negativos por braço; os 6 documentos de geração e 12 de desenvolvimento não entram nesses denominadores.

| Braço | Avaliações com campos corretos e aceitas | Negativos rejeitados | Erros críticos aceitos | Reutilização correta nos 18 conhecidos |
| --- | ---: | ---: | ---: | ---: |
| Leitor atual | 16/30 | 11/12 | 1 | Não se aplica |
| LLM integral | 0/30 | 12/12 | 0 | Não se aplica |
| Adaptativo | 0/30 | 12/12 | 0 | 0/18 |

Metas preservadas: pelo menos 29/30 avaliações corretamente aceitas, pelo menos 80% por modalidade/formato, precisão pré-rejeição ≥99,5%, 12/12 negativos rejeitados, zero erro crítico silencioso e pelo menos 15/18 conhecidos reutilizados no adaptativo. Rejeitar todas as faturas não atende à cobertura. Integral e adaptativo fizeram **18 inferências cada nos 18 conhecidos**, sem redução de chamadas. Nenhum padrão foi admitido a partir das seis gerações.

O leitor atual aceitou o negativo de conflito explícito TE/TUSD, apesar do total matematicamente consistente. Isso é uma falha do critério sintético de rejeição, registrada como erro crítico; não prova execução de instrução maliciosa ou exposição de dados. O leitor de produção não foi alterado nesta PoC.

## Cálculos e metadados

Nos 16 legíveis aceitos pelo leitor atual, entradas por campo coincidiram com a referência. A comparação direta do snapshot completo coincidiu em 6/16; nos outros dez, somente `k_values.item_factors` diferia. São chaves baseadas na posição do item: a referência Azul intercala contratos e demandas; o leitor agrupa contratos antes das linhas faturadas.

Um [diagnóstico local separado](phase-13.2-financial-diagnostic-v2.json), sem nova extração, remapeou **apenas essas chaves** para identidades únicas dos itens de entrada. Todos os valores monetários, fatores e avisos coincidiram em **16/16**. Não houve alteração do motor, fatores, dinheiro, tolerâncias ou resultados congelados. As comparações diretas originais e seus seis acertos continuam preservados; o diagnóstico posterior é apresentado separadamente. Três testes verificam que alterações reais em dinheiro/fator/aviso continuam divergências e que identidades ambíguas são recusadas.

## Diagnóstico da LLM e limites

Na amostra de geração `v2-family-01-case-01` do integral, a resposta gerada foi recusada por `unexpected_reactive_nature`: uma leitura técnica ativa do medidor foi marcada como indutiva. O avaliador pré-validação registrou 172/175 campos iguais; os outros dois desacertos foram postos ociosos ainda `unresolved`, pois a normalização só é aplicada após contrato válido. É um exemplo de geração, não explicação exclusiva de todos os erros ou justificativa para corrigir classificações automaticamente.

A precisão pré-rejeição agregada foi 51,196630% no leitor atual, 76,948114% no integral e 67,834578% no adaptativo. Campos ausentes permanecem no denominador; estados nulos explícitos também entram. A LLM produziu respostas estruturadas sem garantir sua semântica; os validadores as bloquearam. Houve nove respostas incompletas/bloqueadas (três integrais e seis adaptativas) dentro do teto de saída. As respostas de geração adaptativa não resultaram em admissão funcional, e não houve reutilização correta. Não se ajustaram padrões ou prompts com a avaliação.

As páginas são renderizações sintéticas limpas, os layouts são relacionados, os preços/tributos são artificiais e a revisão não é independente. Não concluir suporte comercial ou generalização, nem usar o corpus observado para alegar melhora cega de uma próxima correção.

## Tempo, chamadas e custo

| Braço | N avaliações | Mediana de extração + validação | p95 nearest rank | Máximo |
| --- | ---: | ---: | ---: | ---: |
| Leitor atual | 30 | 2.513,554 ms | 5.107,273 ms | 5.227,899 ms |
| LLM integral | 30 | 7.671,091 ms | 9.513,299 ms | 10.590,697 ms |
| Adaptativo | 30 | 10.940,353 ms | 13.937,351 ms | 13.992,057 ms |

Distribuições mistas, com falhas, polling de recursos e espera do limitador; não são p95 de produção nem prova de concorrência. O oráculo financeiro de benchmark é excluído desses tempos e do custo de extração. Há CPU e RSS amostrado por documento, preparação compartilhada separada e custo local estimado em decimal. RSS não é integral exata/PSS.

Livro persistente: **184 → 368 solicitações acumuladas**. As 184 linhas anteriores permanecem idênticas. Nesta etapa: 60 contagens comuns, dois preflights comuns e 122 tentativas de inferência (62 integrais, incluindo as duas rejeições iniciais de schema; 60 adaptativas). Foram dois HTTP 400 e quatro HTTP 503, sem HTTP 429 ou retries ocultos. As falhas estão incluídas. A passagem r2 e a correção de compatibilidade são preservadas no [método](phase-13.2-live-method-v2.md), sem reinício de contador.

Atribuição conservadora acumulada, `inferências + ceil(consultas comuns/2)`: **183/200 integral e 181/200 adaptativo**. Provedor **368/400**, restando 32 solicitações no teto do provedor; os tetos por braço também prevalecem. Teto global 600 e orçamento global US$ 20 mantidos. Máximos reportados de tokens conferidos contra 12.000 de entrada e 4.000 de saída; metadados de uso disponíveis em 116 das 122 tentativas novas de geração.

Custo esperado no Gemini Free Tier confirmado pelo usuário: **US$ 0,00**, sem auditoria independente de faturamento. Reserva equivalente acumulada pelo protocolo: **US$ 3,3320**, dos quais US$ 1,6592 adicionais; isso não é cobrança observada nem preço atualizado. Custos locais são estimativas, e as despesas de preparação/diagnóstico não permitem afirmar custo total ou ponto de equilíbrio conclusivo. Não declarar economia percentual de custo usando denominador gratuito ou dados incompletos.

## Evidência e validação

- [Resumo e critérios por braço/campo/estrato](phase-13.2-exploratory-summary-v2.json).
- [Registros por documento](phase-13.2-exploratory-documents-v2.json).
- [Todos os campos esperados/obtidos e recursos, JSON compactado](phase-13.2-exploratory-results-v2.json.gz).
- [Tentativas e metadados de API](phase-13.2-exploratory-attempts-v2.json), sem chaves ou payloads de requisição.
- [Autorização 400/200](phase-13.2-live-authorization-v2.json), [revisão técnica da referência](phase-13.2-technical-review-v2.json), [congelamento final r3](phase-13.2-live-freeze-v2-r3.json) e [método/falhas anteriores](phase-13.2-live-method-v2.md).

**106 testes locais aprovados**, sem skips, incluindo testes de contabilidade/compatibilidade/consolidação e diagnóstico financeiro. API **384 aprovados, um opt-in ignorado, 5.035 asserções**; frontend **140 aprovados em 20 arquivos**. Lint/build/E2E não foram reexecutados nesta rodada e os resultados anteriores não são apresentados como novos. Efeitos Scribe da regressão removidos. Sem mudança em produção, RC/D1–D24, originais reais, configuração de ambiente ou fila original; nenhuma contratação paga.

## Próximo passo recomendado

Continuar somente 13.2. Investigar as classificações rejeitadas usando **apenas geração/desenvolvimento**, preservando o contrato e o motor, e preparar uma eventual correção de instrução/saída com testes locais antes de outra inferência. O corpus v2 agora é observado; uma próxima avaliação não poderá ser descrita como cega ou independente desta correção. Não consumir automaticamente o saldo restante como se ele cobrisse outra comparação completa. Qualquer próxima rodada deve respeitar 400/200 e exigir revisão explícita antes de ampliar novamente. Não implantar a PoC nem promover candidatos globais.
