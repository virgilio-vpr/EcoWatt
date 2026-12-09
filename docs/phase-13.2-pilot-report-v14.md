# Piloto v14 concluído, critérios de extração não atingidos

Em 08/12/2026, após o usuário responder “Aprovado.” à proposta concreta, foram registrados `phase-13.2-pilot-authorization-v14.json` e `phase-13.2-pilot-release-v14.json`, commit medido `ae2a8a7`. Autorizados teto interno por braço296 e uma única tentativa extra após HTTP503 de geração adaptativa, com espera15s e prazo absoluto90s. Provedor588, global600 e orçamentoUS$20 preservados. Somente os quatro sintéticos gen/dev r2 já revisados e Gemini Free Tier; sem inferência integral, avaliação/negativos, dados reais ou serviço pago.

**O piloto terminou com 0/4 extrações aceitas, nenhum padrão admitido e nenhuma reutilização local.** A recuperação503 funcionou, mas as quatro respostas recebidas violaram o contrato local e foram recusadas antes da admissão PHP. Não houve cálculo financeiro ou erro crítico aceito. Zero aceites não demonstra precisão nem viabilidade; a13.2 continua aberta.

## Execução e recuperação do provedor

Dez solicitações novas:1metadado,4contagens,4gerações-base adaptativas (duas conjuntas e dois fallbacks) e1tentativa extra503. Nove respostasHTTP200 e umaHTTP503. Todas as quatro respostas de geração finais terminaram com `STOP`; tokens de saída3195,1909,2270 e1372, dentro de4000. Os documentos contaram560 tokens cada; entradas reais1558 nas conjuntas e1351 nos fallbacks, dentro de12000. Esses resultados não provam que respostas **completas e corretas** sempre caberão no envelope, pois houve omissão de itens nas duas gerações.

A tentativa555, desenvolvimento Verde híbrido, retornouHTTP503 com `provider_error_status=UNAVAILABLE` e mensagem do provedor indicando alta demanda temporária do modelo. A tentativa556, com a mesma operação acrescida de `:retry503`, retornouHTTP200 após a espera configurada de15s; intervalo entre reservas18,042s. O código congelado repassou o mesmo payload e o teste de transporte confirma igualdade de bytes entre tentativas. Ambas as reservas permaneceram no histórico; a repetição foi usada uma única vez. Não se infere indisponibilidade global, quota ou faturamento da conta a partir dessa mensagem.

| Documento | Papel | Resultado local |
|---|---|---|
| v11r2-family-01-case-01 | Geração Azul conjunta | `other_charge_semantics_conflict`; crédito DIC recebeu posto unresolved; contratos e memória omitidos |
| v11r2-family-02-case-01 | Geração Verde conjunta | `missing_or_duplicate_critical_item`; contrato e memória omitidos |
| v11r2-family-01-case-02 | Desenvolvimento Azul digitalizado, fallback | `invalid_union`; campos fora do contrato |
| v11r2-family-02-case-03 | Desenvolvimento Verde híbrido, fallback após retry | `invalid_union`; campos fora do contrato |

Geração Azul:17 itens esperados/13 retornados; faltaram duas contratadas e duas leituras técnicas. Verde:10/7; faltaram uma contratada e duas leituras técnicas. Os desenvolvimentos recorreram ao LLM porque nenhum padrão foi admitido. Mesmo que um fallback fosse aceito, não atenderia ao critério de reutilização. O diagnóstico detalhado por campo está em `phase-13.2-pilot-development-diagnostic-v14.json`; foi restrito aos quatro gen/dev selecionados, sem uso de avaliações/negativos para ajustar solução.

Tempos por documento12,918s/5,559s/17,686s/26,270s, incluindo recusas e a espera de retry no último. Nenhum excedeu90s. N=4 observado de geração/desenvolvimento não aprova p95 de avaliação ou capacidade comercial. Referência/alinhamento/oráculo permanecem fora dos intervalos medidos; nenhuma execução financeira foi necessária porque todos os candidatos foram recusados pelo contrato.

## Contabilidade e preservação

Ledger **546→556**, primeiras546 linhas preservadas, sem pendência ou pausa; SHA final `d757f4ce7ebeaebcc067d38d43a0893207ceb74c076c74c0ed4d3d89cc751bb2`. Acumulado: integral189, adaptativo149, comuns214 e histórico4. Rateio conservador: integral **296/296**, adaptativo **256/296**; provedor **556/588**, global **556/600**. Falhas continuam contadas, sem reclassificação ou reinício.

Reserva equivalente adicionalUS$**0,0680**, acumuladaUS$**4,6376**. Rateio local desta execuçãoUS$**0,000440192600**. Reserva não é cobrança observada/cotação. Free Tier esperado sem gasto, sem auditoria independente do faturamento/quota. Não há comparação econômica completa: somente adaptativo, sem aceites e sem avaliação independente.

Autorização v14 **consumida**, mesmo com término normal do diagnóstico. O saldo restante não permite outra execução ou retomada automática. O braço integral está novamente no teto atribuído; novas consultas comuns também precisam ser consideradas por qualquer proposta futura. O gate foi conferido após a execução e recusou repetição antes de credenciais.

Código, entradas, transporte, contrato, guardas e referências medidos permaneceram iguais ao release; resultados brutos não foram editados. Os51 arquivos preexistentes não rastreados foram preservados por hash. Não houve promoção de padrões ou mudança em API/frontend/produção/RC/D1–D24.

## Ajuste offline v15, ainda não medido no Gemini

Foi preparado `extraction_poc_request_v15.py`, sem cliente externo. A hipótese de correção é separar mais claramente o escopo das instruções: restrições de `pattern.rows` não se aplicam a `invoice.items`, que deve incluir contratos e memória técnica também na geração conjunta. A omissão observada é comprovada; sua causa por ambiguidade de instrução é uma hipótese, não diagnóstico causal estabelecido.

A orientação reforça cardinalidades técnicas do protocolo, diferenças de posto por papel/modalidade, DIC/COSIP em not_applicable, ociosa sem posto em unresolved e exemplos genéricos de representação decimal. Não usa valores esperados dos documentos nem avaliações/negativos; não arredonda ou inventa valores. Schema, decodificador, guardas e envelopes continuam idênticos ao v12. A expansão literal conserva inclusive a quantidade ociosa inventada do teste; a guarda existente continua responsável por recusá-la.

As quatro respostas v14 foram decodificadas de forma idêntica sob o módulo candidato e continuam inválidas no contrato original. Nenhuma resposta foi reparada/readmitida e os resultados medidos permanecem preservados. Com560 tokens de documento, reservas conservadoras candidatas7494 integral/10554 conjunta; não houve nova contagem/inferência no provedor com v15. A existência de uma instrução mais explícita não comprova obediência ou melhora do modelo.

Suíte completa `docs/`: **342 testes aprovados**, três novos para escopo, schema/decoder/envelopes inalterados e ausência de reparo. As11 verificações de cap/retry anteriores continuam aprovadas. Não se alega nova regressão completa API/frontend/E2E nesta etapa; fontes desses aplicativos não foram alteradas. Os quatro ativos temporários aprovados já estavam presentes e seus hashes foram conferidos.

Evidências: `phase-13.2-pilot-summary-v14.json` (runtime inalterado), `phase-13.2-pilot-results-v14.json.gz`, `phase-13.2-pilot-attempts-v14.json`, `phase-13.2-pilot-preflight-v14.json`, diagnóstico gen/dev e `phase-13.2-pilot-assessment-v14.json`. O candidato v15 não está integrado ao executor externo congelado e não possui autorização/release de inferência.

**13.2 permanece aberta**, sem melhora cega, aprovação de arquitetura, implantação ou início de13.3. Próximo trabalho é validar as correções das omissões e formatos em um plano gen/dev específico, considerando o limite atribuído esgotado; nenhuma nova API está liberada pelo resultado deste piloto. Outra comparação final requer corpus independente e revisão de capacidade/orçamento próprios.
