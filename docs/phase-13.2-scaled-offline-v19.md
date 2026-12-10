# 13.2 — correção numérica candidata v19, somente offline

Preparada após “Vamo lá mais uma vez tentar essa correção”, em10/12/2026. A correção altera a representação numérica do wire experimental. A resposta rejeitada na tentativa562 permanece intacta e recusada; o contrato canônico/PHP, guardas, executores medidos, produção e RC/D1–D24 permanecem como estavam.13.2 aberta, arquitetura não homologada e13.3 não iniciada.

## Codificação nova, sem reparo de resposta antiga

`extraction_poc_scaled_v19.py` exige `encoding: ecowatt.scaled-integer.v19` e chaves com escala explícita. Os campos numéricos devem ser **inteiros JSON**, sem aspas, vírgulas, percentuais ou ponto decimal/milhar. Mês, UC e demais campos textuais continuam strings; zeros iniciais da UC são preservados.

| Campo do wire | Valor independente de exemplo | Decimal canônico exato |
|---|---:|---|
| `q3` — quantidade em milésimos | 12345 | `12.345` |
| `p5` / `t5` — preço tributado / tarifa em unidades de1/100000 | 45678 | `0.45678` |
| `a2` / `f2` / `b2` / `x2` — valor, PIS/COFINS, base/valorICMS em centavos | 1234 | `12.34` |
| Crédito em `a2` | -1234 | `-12.34` |
| `r4` — fração da alíquota em unidades de1/10000 | 1125 | `0.1125`, equivalente a11,25% |
| `header.total_paid2` — total pago em centavos | 1234 | `12.34` |

`null` continua literal onde permitido. Desconhecido, ausente, null e zero não são intercambiáveis. Nas entradas técnicas, preços null e todos os zeros são obrigatórios e explícitos; zero usa enum inteiro0. Contratos/memória continuam obrigatórios, com postos por modalidade; DIC/COSIP mantêm os campos tipados do grupo de ajustes. Nenhum campo monetário, técnico ou tributário foi eliminado.

A expansão usa divisão inteira e preenchimento da parte fracionária à escala declarada. Não usa float, arredondamento, referência esperada ou números calculados da origem; não calcula economia, quantidade a partir de dinheiro ou tributos ausentes. Um inteiro de escala errada vira exatamente o decimal que ele codifica e continua sujeito à recusa pelas guardas de origem. O modelo ainda terá que codificar corretamente o valor observado; o decoder não corrige seus erros.

Inteiros têm os mesmos limites de dígitos do DTO: até14 dígitos escalados, menores que2^53; quantidade/preços/total são não negativos e alíquota fica entre0 e10000. Valores monetários de itens preservam sinal. Strings localizadas, strings só de dígitos, booleanos, floats e limites excedidos são recusados. As restrições `type: integer`, enum e limites são preservadas no schema de transporte candidato; isso foi conferido offline, sem afirmar suporte ou comportamento real do provedor.

O codificador `pack` é exclusivo de fixtures canônicas válidas. Ele compara cabeçalhos e todos os14 campos/rótulos antes/depois e recusa perda de informação. Não recebe ou converte a resposta histórica rejeitada. Há uma limitação explícita: o wire inteiro não distingue zero negativo; o codificador recusa `-0.00` em vez de normalizá-lo silenciosamente. Esse caso não foi homologado.

## Integração e limites

Executor novo `extraction_poc_execute_offline_v19.py`, limitado a geração/desenvolvimento. Após expansão e contrato canônico, todas as guardas v5–v11, PHP, admissão de padrão por replay próprio, reutilização e fallback permanecem em vigor. Padrão segue em chamada separada com o contrato declarativo existente; a geração só solicita padrão após admitir a fatura. A medição canônica v16 é reutilizada sem alteração, com referência/oráculo fora dos intervalos.

O candidato não foi conectado ao runner externo v18 ou ao ledger gravável. `--execute` sempre recusa antes de credenciais, sem rede. Não foi criado auth/release novo, ampliado limite, promovido padrão ou retomada a autorização v17 consumida. Esse executor offline não substitui o protocolo transacional de liberação que uma futura execução exigirá.

Com560 tokens de documento, a reserva calculada é **11830** para fatura e5881 para padrão; saída máxima4000 em cada etapa. O builder de fatura admite até730 tokens de documento nessa estimativa, depois recusa. Portanto a margem é menor e não se presume cabimento de documentos maiores. A reserva é o método conservador local já usado na PoC, não uma contagem real Gemini; bytes de JSON não comprovam tokens de saída. Geração conjunta é bloqueada. Envelopes12000/4000 não foram aumentados.

## Verificação

- **409 testes docs aprovados**,16 novos; transportes externos somente simulados. Nenhuma suíte completa nova API/frontend é alegada, pois não houve mudança de produção.
- Ensaio `python3 -B docs/extraction_poc_rehearse_v19.py --output /tmp/resultado-v19-novo.json`: **44/44 caminhos exatos e financeiramente iguais** em22 fixtures gen/dev (18v9 e quatro r2 observados), com PDF/OCR/guardas/PHP e oráculo financeiro reais. São respostas manuais, não novas inferências:30 faturas mock +oito propostas, oito padrões temporários e14 reutilizações locais. Dados e bibliotecas permanecem em temporários descartados ao final; nenhum padrão promovido.
- O codec preserva cabeçalhos e todos os14 campos/rótulos dos itens. Reagrupamento pode mudar a ordem, sem mudar identidades ou valores; igualdade financeira é conferida por identidade, em centavos, com o motor existente.
- A resposta histórica da tentativa562 continua recusada no novo decoder, sem conversão ou alteração de seus valores/arquivo. A auditoria original de105 violações e todos os resultados/301 fontes de baseline+5runtime medidos permanecem intactos.
- **Zero API/credencial real nesta correção**. CLI de execução v19 bloqueado. Ledger antes/depois idêntico em562, SHA `d534d5dbb2b08d2113ba603d5dd2ec565bdc6e9f95eb7726fc4af374221a508f`, sem pendência/pausa, reserva equivalente acumuladaUS$4,6512;51 arquivos não rastreados preexistentes preservados.

Resumo/hashes em `phase-13.2-scaled-offline-v19.json`; evidência integral com44 registros em `phase-13.2-scaled-offline-v19.json.gz` (gzip determinístico do JSON bruto do ensaio, mtime0). Os quatro módulos listados no ensaio correspondem às fontes finais, incluindo a medição v16 reutilizada intacta.

Os16 testes novos cobrem escalas, sinal, null, zeros técnicos obrigatórios, limites, rejeição de vírgulas/percentuais/strings/floats/booleanos, falta de blocos, encoding errado, itens omitidos/duplicados, colunas/postos trocados, erro de escala, demanda ociosa inventada ou desconhecido virando zero, crédito invertido, conflitos nativo/OCR e recusa antes do PHP. Exercitam integral, geração, fallback, padrão e reutilização. A tentativa562 continua rejeitada sem modificar o arquivo ou reinterpretá-la como nova extração.

## Condição para continuar

O candidato resolve localmente a **ambiguidade de representação aceita pelo decoder**. Não se afirma que o Gemini passou a produzir números certos, que sua gramática aceitará o schema inteiro, que toda saída caberá em4000 tokens ou que houve melhora cega. Erros de escala, omissão, classificação, valor ou origem continuam possíveis e devem ser recusados.

Próxima medição externa precisa de proposta consolidada, liberação vinculada ao novo contrato e autorização explícita. O saldo técnico de193 chamadas e os tetos755/389/755 não reativam a autorização consumida; também não garantem espaço para outro diagnóstico mais187 chamadas de comparação. Não iniciar outro piloto automaticamente. A avaliação final segue dependente de candidato estável, pacote independente/revisado, auditoria local, métricas completas e decisão de arquitetura.
