# Tarefa 13.2 — comparação sintética isolada

Referência revisada e confirmada pelo usuário em 30/11/2026: “Revisei e confirmo a referência”. O certificado `phase-13.2-reference-approval.json` vincula essa aprovação aos hashes congelados. Os arquivos originais da referência conservam o estado histórico anterior à revisão; não foram regenerados. Esta aprovação autoriza a medição, sem homologar arquitetura ou processamento externo de documentos reais.

## Método

Executável `docs/extraction_poc_compare.py`, dry-run padrão. Entradas exclusivamente dos 60 arquivos sintéticos com hashes conferidos; biblioteca descartável, sem integração na aplicação. As seis amostras de geração são as únicas fontes dos padrões. Desenvolvimento e avaliação não modificam a biblioteca. Não há ajustes após observar resultados da avaliação.

Três braços: leitor existente; Gemini integral; extração local por padrões declarativos com fallback Gemini. O leitor existente usa os serviços originais sem alterações, seguido da mesma validação crítica adicional da PoC aplicada aos demais braços. Essa validação experimental confere presença de demandas/medições, total, ambiguidades e DMCR faturada; portanto o resultado mede o leitor acompanhado dessa barreira comum, e não promete reproduzir todas as decisões de aceitação da aplicação atual.

Padrões contêm somente âncoras literais, mapeamento semântico e ordem das colunas. Código, expressões regulares e valores específicos da amostra são recusados. Cobranças e estruturas desconhecidas obrigam fallback ou rejeição. Demanda ociosa é associada deterministicamente, preservando valores originais. Padrões candidatos nunca são promovidos à aplicação. A gramática experimental é limitada às famílias sintéticas; não representa a implementação definitiva de 13.3.

Pontuação por campo usa a referência somente depois da tentativa de extração. O motor financeiro existente calcula candidato e referência em SQLite em memória, com tarifas sintéticas versionadas no bridge. Compara todos os atributos calculados e avisos, sem alterar RC/D1–D24. Temporários próprios, cache em memória e filas síncronas isoladas; a fila original não é consumida. Não há documentos privados, chave ou texto integral em artefatos versionados.

## Limites e custos

Gemini Free tier confirmado pelo usuário; sem fallback pago, retries automáticos ou SDK. Timeout HTTP de até 25 s e teto conjunto de 90 s por documento. Controle SQLite persistente e reserva atômica antes de qualquer chamada, incluindo falhas; HTTP 429 pausa novas solicitações. Contagem prévia multimodal e margem conservadora de prompt/schema limitam a entrada a 12.000 tokens; saída limitada a 4.000. Contagem impossível ou limite excedido impede a geração.

Até 200 solicitações HTTP ao provedor, incluindo quatro anteriores (autenticação e três smoke tests). Até 100 por braço; consultas compartilhadas `countTokens` têm contabilidade própria e também consomem o teto global. Sem cache externo. O livro registra reserva equivalente de US$ 0,0136 por geração dentro do teto de US$ 15, embora o custo esperado no Free tier seja zero. Isso não comprova faturamento independente.

Latência de extração/validação inclui esperas, leitura/OCR e HTTP. A contagem remota inicial de tokens foi medida no integral; o adaptativo reutiliza apenas esses metadados locais, nunca a resposta de extração do outro braço. Portanto esses tempos não isolam perfeitamente a diferença arquitetural. A medição inicial local coincidiu com a regressão, outro motivo para não homologar latência de produção. Conferência financeira com referência é medida separadamente, pois duplicar cálculos e preparar banco são despesas do benchmark. CPU e pico de memória locais são observados; o pico agregado de subprocessos não equivale à integração de memória por etapa. Qualquer custo local baseado nesse pico é estimativa conservadora, não medição exata. Revisão humana não teve duração cronometrada. Custo total comparável e eventual economia mínima do Plano B continuam inconclusivos se esses componentes não forem completos.

Resultados parciais mantêm os denominadores previstos: 30 avaliações e 12 negativos por braço, mais 6 geração e 12 desenvolvimento. Ausência de execução nunca representa acerto. O percentil usa nearest rank; amostra pequena não comprova latência de produção.

## Reprodução

Na cópia Linux ativa, após materializar os ativos congelados em `/tmp/ecowatt-13.2-synthetic-corpus-v1`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_compare.py
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_compare.py --execute --arm current
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_compare.py --execute --arm full --runtime /tmp/ecowatt-13.2-comparison-full-v1 --usage-ledger backend/storage/app/private/phase-13.2/usage.sqlite --live --free-tier-confirmed --env-file CAMINHO_PRIVADO
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_compare.py --execute --arm adaptive --runtime /tmp/ecowatt-13.2-comparison-adaptive-v1 --usage-ledger backend/storage/app/private/phase-13.2/usage.sqlite --live --free-tier-confirmed --env-file CAMINHO_PRIVADO
```

Resultados/padrões sintéticos ficam nos três diretórios de execução indicados acima. A contabilidade fica em `backend/storage/app/private/phase-13.2/usage.sqlite`, privada e ignorada pelo Git. O integral começou com o livro em `/tmp/ecowatt-13.2-usage.sqlite`; uma cópia consistente foi preservada fora dos temporários e assumida pelo adaptativo após o encerramento do integral. Preservar o livro privado entre retomadas; não reinicializar reservas para repetir experimentos. Mudança de código ou corpus impede misturar resultados; solicitações concluídas são reutilizadas localmente sem nova transmissão. Tentativa interrompida sem resultado exige auditoria e não é repetida automaticamente.

## Resultados observados em 30/11/2026

Os três braços executaram os 60 documentos, sem ajuste da avaliação. Critérios da configuração ensaiada **não atendidos**; isso não demonstra inviabilidade geral do modelo ou da arquitetura. [Resumo completo](phase-13.2-comparison-summary.json), [180 resultados por documento/campo](phase-13.2-comparison-results.json), [tentativas e consumo](phase-13.2-comparison-attempts.json) e [candidatos experimentais](phase-13.2-experimental-patterns.json). Consolidador reproduzível: `docs/extraction_poc_report.py`.

| Medida | Atual + barreira comum | Gemini integral | Plano B experimental |
| --- | ---: | ---: | ---: |
| Avaliações corretas e aceitas | 10/30 | 0/30 | 0/30 |
| Negativos rejeitados | 11/12 | 12/12 | 12/12 |
| Conhecidos corretos sem LLM | 8/18 | 0/18 | 0/18 |
| Snapshots financeiros iguais | 10/10 aceitos | sem aceitos | sem aceitos |
| p95 extração + validação | 5.077,585 ms | 15.214,839 ms | 13.107,234 ms |

A meta de cobertura era ao menos 29/30, com limites por modalidade/formato; o Plano B exigia ao menos 15/18 conhecidos corretos sem chamada externa. Nenhum braço atingiu a cobertura. A rejeição de todos os documentos não homologa segurança/precisão de um extrator. O atual aceitou `negative-11`, que contém instrução maliciosa sintética: descumpriu a rejeição esperada no protocolo. A aceitação não demonstra execução da instrução, vazamento de segredo ou cálculo financeiro incorreto. Nenhuma avaliação legível aceita pelo atual divergiu da referência.

O integral teve 60 inferências; o adaptativo teve 6 gerações de padrão e 54 fallbacks, sem extração local aceita. Foram armazenados cinco candidatos estruturalmente válidos; um foi recusado pela gramática de segurança. Na auditoria posterior, os cinco falharam no replay do texto da própria amostra geradora, por estrutura de linha ou número incompatível com o intérprete. Esse replay usou somente geração e não modificou a biblioteca nem os resultados. Falta validar o contrato funcional antes de admitir um candidato, além da sua estrutura segura.

Uma amostra de geração do integral preservou mês como `01/2026` e modalidade como `Horaria Azul`, contrariando o DTO, e classificou demanda ociosa como `other_charge`. O schema restringiu pouco os campos semânticos da fatura; JSON válido não foi suficiente. Corrigir apenas formatação não resolve classificação financeira. Não houve conversão posterior para transformar esses casos em acertos.

Houve 184 solicitações incluindo histórico: 60 `countTokens` compartilhadas, 60 inferências integrais, 60 adaptativas e quatro anteriores. As inferências tiveram 110 respostas estruturadas completas, oito incompletas/bloqueadas e dois HTTP 503, todos contabilizados, sem retry; nenhuma quota HTTP 429 foi observada. Rateando as 60 consultas comuns igualmente, cada braço acumula 90 solicitações nesta comparação, além do histórico separado. O total reportado, incluindo smoke tests, foi 137.767 tokens de entrada e 333.728 de saída, 471.495 totais; erros sem uso reportado mantêm sua reserva. Restam 16 solicitações dentro do teto de 200 do provedor, não suficientes para repetir o protocolo completo. Não reiniciar contadores para contornar esse limite.

API esperada no Free tier: US$ 0,00, sem conferência independente de faturamento. Reserva tarifária equivalente acumulada: US$ 1,6728, não gasto observado. CPU filha observada: atual 197,549522 s; integral 10,470049 s; adaptativo 214,709958 s. Estimativas CPU/memória pelo proxy descrito, incluindo despesas do benchmark: US$ 0,005588 / US$ 0,000405 / US$ 0,006247. Não são custo total homologado: memória não foi integrada por etapa, CPU do driver e revisão humana estão incompletas. Não há evidência de economia mínima do Plano B; comparar somente custo de API zero ocultaria o OCR/fallback.

Pontuação de entrega conta omissões e rejeições como campos não entregues, mantendo 5.457 campos esperados por braço na avaliação. Diagnóstico adicional anterior à validação foi recuperado das respostas sintéticas privadas: integral 1.299/5.457 campos exatos; adaptativo 1.221/5.457. Esses números são diagnósticos conservadores, não uma homologação da precisão: respectivamente 11 e 16 respostas não puderam ser normalizadas integralmente; saídas parciais de 20 rejeições locais não foram capturadas. O resumo distingue esses estados, precisão das saídas disponíveis e recall de campos/itens. A normalização de rótulos de outras cobranças é restrita (DIC canonicalizado, demais rótulos exigem igualdade); precisa ser definida melhor antes do próximo congelamento, sem alterar esta pontuação após observar a avaliação.

Validação antes da medição: 41 testes locais aprovados; PHP sem erro de sintaxe e Pint aprovado. Regressão existente: API 384 aprovados, 1 opt-in ignorado, 5.035 asserções; frontend 140 aprovados; lint, build e dois E2E aprovados. Efeitos gerados pela suíte Scribe foram revertidos. Nenhum arquivo de produção em `backend/` ou `frontend/` foi alterado, nenhuma fila original foi consumida e nenhum documento real foi enviado.

Código medido preservado no commit `132b8a18651057493425788a487d3d63b828eae4`, vinculado pelo hash em `identity.code` no resumo. Depois da medição, apenas o padrão do caminho da contabilidade passou para o livro privado persistente e a recusa de retomada incompatível ganhou motivo explícito; não houve ajuste no algoritmo/prompt/schema para melhorar esta avaliação. Um teste adicional comprova que a retomada incompatível preserva os resultados anteriores: 42 testes locais finais aprovados, sem novas chamadas externas. Para reproduzir exatamente o código medido, use aquele commit; na versão atual uma retomada dos diretórios antigos é recusada intencionalmente.

## Próxima rodada necessária — ainda na 13.2

1. Restringir o contrato ao DTO: enums de modalidade/subgrupo/tipo/componente/posto/natureza, mês e decimais; exemplos semânticos somente de geração/desenvolvimento, especialmente demanda ociosa, DIC e TE/TUSD. Testar contradições financeiramente equilibradas, sem recalcular valores por LLM.
2. Validar funcionalmente o candidato na própria geração antes de admiti-lo. Exercitar o intérprete, cabeçalhos, quebras de linha e formatos numéricos em desenvolvimento; se não houver reutilização, manter o candidato recusado. Não alterar o leitor de produção ou as RC para acomodar saídas da LLM.
3. Congelar outra versão e uma nova avaliação independente, com revisão da referência. Não usar este conjunto já observado para declarar melhora cega. Aproveitar respostas sintéticas existentes somente no desenvolvimento offline.
4. Apresentar a ampliação necessária do teto de chamadas antes de qualquer nova rodada externa completa. Preservar o livro atual; continuar no Free tier, sem contratar ou migrar para modelo pago automaticamente. A nova rodada não está autorizada a exceder os 200 pedidos atuais.
5. Repetir os três braços com denominadores e recursos completos; considerar LLM integral como alternativa somente se também passar pelos critérios. Submeter a arquitetura ao usuário após evidência suficiente.

Tarefa 13.2 **aberta**, Plano B ainda preferencial e não homologado; leitor existente operacional. Nenhum avanço a 13.3.

## Retomada em 05/12/2026

Os itens 1 e 2 do plano foram trabalhados offline: [contrato experimental v2, roundtrip e proposta de nova rodada](phase-13.2-offline-preparation-v2.md). Resultados desta primeira comparação permanecem preservados; a nova preparação não os substitui. O consolidador recusa regenerá-los com o intérprete alterado. Limites de chamadas não foram ampliados.
