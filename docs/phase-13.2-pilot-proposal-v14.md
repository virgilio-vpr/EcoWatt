# Proposta v14: testar o adaptativo com recuperação503 limitada

Preparada em 08/12/2026, ainda **sem autorização específica e sem chamadas externas**. A tarefa 13.2 continua aberta. O objetivo é obter respostas reais para o candidato tabular v12 após a falha de transporte do piloto anterior. Não é avaliação cega, comparação econômica completa, homologação, implantação ou início de13.3.

## O que muda e precisa de aprovação

1. Teto interno acumulado por braço **294→296**. Provedor **588**, global **600** e orçamento global **US$20** permanecem iguais. **Zero novas inferências integrais**: a mudança cobre somente a atribuição das cinco consultas comuns novas.
2. Permitir **uma única tentativa extra no piloto inteiro**, exclusivamente após HTTP503 em `generateContent` adaptativo, aguardando **15 segundos** e somente com pelo menos25 segundos de saldo após a espera no prazo absoluto de90 segundos por documento. Será a mesma requisição com reserva e ID próprios. Uma segunda ocorrência503 sem saldo de retry, qualquer503 nessa tentativa extra, outro erroHTTP/timeout, erro crítico aceito ou estouro de envelope/orçamento encerra a execução. Não há retomada em outro processo/sessão.

A autorização anterior foi consumida e não cobre essas duas mudanças. Nenhum limite antigo, padrão de retry ou registro histórico foi alterado. Os novos valores só são usados pelo executor revisado depois de validar aprovação específica, hashes e release. Não foi solicitado ou habilitado serviço pago, outra conta/modelo ou dado real.

## Amostra e critérios

Os mesmos quatro sintéticos de geração/desenvolvimento r2 já revisados pelo usuário, com hashes congelados: gerações Azul `v11r2-family-01-case-01` e Verde com demanda ociosa `v11r2-family-02-case-01`; desenvolvimentos digitalizado Azul `v11r2-family-01-case-02` e híbrido Verde `v11r2-family-02-case-03`. A referência humana existente permanece vinculada. Nenhuma avaliação/negativo é elegível; não se ajustou a solução usando esse subconjunto proibido.

Sucesso exige duas gerações conjuntas exatas, aceitas pelas guardas de origem e financeiramente iguais, com dois padrões admitidos por replay da própria geração; os dois desenvolvimentos devem ser exatos/financeiros por reutilização local sem LLM. Fallback aceito ainda reprova a meta de reutilização. Respostas bem-sucedidas precisam de STOP e uso de tokens registrado dentro de12.000/4.000. Zero erro crítico aceito. Os intervalos excluem referência/alinhamento/oráculo, e incluem espera/novas tentativas. Biblioteca é temporária, nunca promovida globalmente.

Uma falha de transporte não prova problema de contrato/gramática ou precisão. A espera proposta não garante disponibilidade do provedor. Se o503 persistir, o piloto para com a evidência detalhada disponível, sem disparar outra sequência automaticamente.

## Envelope auditável

| Operação | Máximo de solicitações novas |
|---|---:|
| Metadados do modelo | 1 |
| Contagens frescas | 4 |
| Inferências integrais | 0 |
| Gerações conjuntas adaptativas | 2 |
| Fallbacks de desenvolvimento | 2 |
| Tentativa extra503, compartilhada no piloto | 1 |
| **Total** | **10** |

Estado inicial imutável: **546** solicitações; integrais189, adaptativas144, comuns209 e históricas4. No pior caso: **556** solicitações, comuns214, integrais189 e adaptativas149. Com rateio conservador `ceil(comuns/2)`: integral `189+107=296`, adaptativo `149+107=256`. Todas as tentativas, inclusive falhas, ficam contadas; nenhuma linha passada é removida ou reclassificada. SHA inicial do ledger `a22703e17de8f3bbd33c8d10630921e5f88a50ec2f99f0ce02f0662592dc7ed9`.

Até cinco inferências, incluindo a tentativa extra: reserva equivalente adicional **US$0,0680**. Limite local candidato **US$0,10**. Mantêm-se US$15 para API e US$20 globais. Equivalente é convenção aprovada, não cobrança observada ou cotação atual. Somente Gemini Free Tier, sem auditoria independente da cobrança/quota da conta.

## Implementação pronta e verificação

Proposta JSON `phase-13.2-pilot-proposal-v14.json`; executor `extraction_poc_pilot_v14.py`. Reutiliza o transporte tabular, contrato, guardas e medição anteriores sem alterá-los. Usa o diagnóstico seguro v13 para preservar corpo de erro redigido quando fornecido. `v14` identifica a versão do piloto, não uma fase nova do projeto.

Reservas em SQLite são transacionais: quatro gerações-base no máximo e uma vaga exclusiva de retry503. A vaga extra só é reservada depois de uma resposta503 resolvida da operação original, com payload idêntico, e sua existência no ledger impede outra repetição mesmo com um novo objeto de cliente. Uma tentativa pendente/interrompida nunca se torna elegível. Metadata/count503, HTTP400/429 e timeout não são repetidos. Não há inferência integral autorizável neste executor. Retomada é bloqueada pelo snapshot inicial do ledger; autorização e release são de uso único.

**339 testes docs aprovados**, sendo11 novos: recuperação503 com duas reservas, payload igual e espera15s; segundo503 para; novo cliente não obtém outro retry; sem retry em400/429/timeout ou contagem; prazo insuficiente impede espera/chamada extra; tentativa pendente/400 não habilita retry; quinta geração-base recusada; máximo10 preserva história546 e produz atribuições296/256; falta de autorização bloqueia antes de credencial/ledger; autorização ampla antiga não aprova o novo teto/retry; metadados do release usam os limites propostos corretos. Todos os transportes desses testes são simulados, sem rede.

O CLI real `--execute` foi testado e bloqueou em `specific_pilot_authorization_required_before_credentials`, sem carregar credencial. Ledger real permaneceu em546, com hash idêntico. Os51 arquivos preexistentes não rastreados e todas as fontes/resultados anteriores foram preservados. Foram recriados em/tmp, quando ausentes, somente seis fixtures gen/dev antigas de teste e os quatro ativos do piloto, todos com hashes originais exatos. Não houve renderização/extração de avaliação ou negativos.

Evidências de testes e preservação estão em `phase-13.2-pilot-readiness-v14.json`. Não há auth/release v14 emitido. A execução depende de aprovação explícita desta proposta, incluindo **teto296 por braço** e **uma tentativa extra503**, mantendo os demais limites e critérios. O término deste piloto, mesmo com sucesso, não encerra13.2 automaticamente; uma comparação final independente continua pendente e exigirá revisão de capacidade/orçamento própria.
