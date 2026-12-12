# 13.2 — resultado do diagnóstico comparativo v29

Em12/12/2026, após “Autorizado, pode executar o diagnóstico.”, executado uma única vez o plano v29, SHA `ab9280cde71d79f2e913a888ac113935ec4bbc7db53e3ebbf4c84ee4e62bbb3f`, código congelado no commit `3c5aa77` e autorização no commit `db662e7`. A chave existente foi localizada no.env da cópia Windows e lida sem cópia/exposição; todo o código, ledger e resultados foram executados/mantidos na cópia Linux.

**Resultado parcial:9solicitações, todasHTTP200, sem retry.** Interrupção na configuraçãoHIGH da primeira Azul por JSON truncado após `MAX_TOKENS`. A autorização está consumida; as24solicitações não usadas não autorizam retomada ou repetição.13.2 permanece aberta, sem aprovação de arquitetura ou avanço13.3.

## O que foi efetivamente observado

Uma fatura Azul nativa sintética de geração, já observada antes. A/B são duas representações da mesma fatura, não documentos independentes. Verde, digitalizado e híbrido não foram inferidos; três células foram pontuadas e a quarta foi interrompida antes da pontuação. Nenhum padrão, documento de avaliação, reutilização ou cálculo financeiro foi medido.

| Configuração | Resultado recebido | Resultado sob o contrato congelado |
|---|---|---|
| A:PDF,leitura,MINIMAL | 101/101células faturáveis,13rótulos/ordem e total literais corretos | Recusa da correspondência integral:dmcr_literal trouxe valor/unidade, não a frase inteira |
| B:texto nativo local,leitura,MINIMAL | Mesmos101/101,rótulos e total corretos | Mesma divergênciaDMCR |
| C:transcrição comum,classificação,MINIMAL | 14/14tipos corretos;67/70campos observacionais;11/14alvos conjuntos exatos antes da admissão | Recusa source_role_conflict por trêsunknown;0admissão canônica |
| D:mesma tarefa/entrada deC,HIGH | MAX_TOKENS;JSONincompleto | Sem classificação válida ou pontuaçãoHIGH;interrompido |

No contrato congelado, zero células do experimento ficaram integralmente exatas. Isso não significa que as101células faturáveis deA/B estivessem erradas: os indicadores por campo estão preservados separadamente. Nenhuma resposta foi reparada para transformar a recusa em aceite.

## Leitura: diferença de contrato, não valor faturável perdido

A eB receberam o mesmo DMCR literal `1,250 KW`. A referência exigia a linha completa `DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA`. O valor/unidade recebido coincide com o trecho da origem; o motivo da recusa é a convenção de representação do campo. A instrução de leitura pediu dmcr_literal da memória, sem explicitar de forma inequívoca valor/unidade versus linha completa.

Registrar essa ambiguidade não reabilita a resposta: a regra congelada não foi alterada depois de medir. Não se completou a frase, trocou label ou executou cálculo a partir dela. A constatação orienta uma especificação posterior com campos explicitamente distintos de rótulo, valor/unidade e trecho completo da origem.

Nesta única amostra nativa não foi observada diferença de acerto das células faturáveis entre PDF e texto. A entrada reportada foi631tokens no PDF e1298no texto; resposta2127em ambos. A contagem prévia completa do PDF foi671, conservadoramente maior que os631reportados na geração; texto teve1298em ambos. Isso não comprova superioridade geral de custo, leitura visual ou precisão, nem se estende a digitalizados/híbridos.

## ClassificaçãoMINIMAL: tipos corretos, abstenções mantidas

Os14tipos corresponderam à referência, incluindo os trêsUFER como reactive_energy_excess, UFDR como reactive_demand_excess e DMCR como technical_not_billable. Não foi observada nesta resposta a troca de tipos do piloto v20. O candidato/prompt e o escopo são diferentes, e a amostra é gen/dev observada: não se alega melhora cega ou causalidade.

| Origem | Campo | Esperado no domínio | Recebido |
|---|---|---|---|
| UFDR FORA DE PONTA KW | nature | not_applicable | unknown |
| DIC01/2026 | slot | not_applicable | unknown |
| DMCR técnico | slot | not_applicable | unknown |

São três abstenções seguras, não categorias inventadas: os rótulos não escrevem literalmente a palavra not_applicable. A expectativa usa convenções do domínio que o contrato ainda delega à classificação. Por isso o guarda recusou a resposta inteira. A pontuação bruta antes da recusa preserva14/14tipos,13/14naturezas,12/14postos,14/14componentes observados e14/14vínculos de componente:67/70campos,11/14alvos conjuntos. O estado canônico permanece recusado; não se converteu unknown em not_applicable para admiti-lo.

A separação entre observação e atribuição interna de componente funcionou no escopo observado: os UFER não precisaram conter TE/TUSD no rótulo e não foram convertidos em consumo ativo. Isso não prova que toda a extração integral/cálculo esteja correta, pois contratada/memória completa/cabeçalhos não compõem a métrica principal deste diagnóstico.

## HIGH: envelope insuficiente nesta execução

A nona solicitação retornouHTTP200 com `finishReason=MAX_TOKENS`,3841tokens de thinking,145de candidatos e1556de entrada; total5542. A saída/raciocínio reportada foi3986tokens sob o limite4000; o textoJSONtem422caracteres e termina incompleto. O adaptador registrou provider_response_normalization_failed; o corpo preservado permite identificar a causaMAX_TOKENS, sem tentar fechar ou corrigir a string.

O HIGH não demonstrou acerto ou erro semântico: não existe resposta completa para comparar comMINIMAL. Esta configuração não é viável no envelope observado sem nova proposta. Não aumentar tokens, prazo, trocar modelo ou repetir automaticamente. Não atribuir esse resultado ao FreeTier: não houve comparação controlada de tier,429ou erroHTTP.

TemposHTTP observados, sem incluir pacing/contagem/validação:5,465s(A),4,561s(B),2,735s(C),9,425s(D). São observações individuais, não p95ou benchmark de capacidade.

## Contabilidade e integridade

Chamadas569–577:1metadado,4contagens e4inferências. TodasHTTP200, nenhuma503/429/repetição. O campo success nas tentativas descreve transporteHTTP; não é admissão da fatura. Modelo reportado nas quatro gerações:gemini-3.5-flash-lite. serviceTier=standard não comprova tier de faturamentoFree/Paid.

Ledger568→**577**, primeiras568linhas idênticas pelo digest lógico, sem pendência/pausa. SHAfinal do arquivo: `2f2dbec57ab63bd0bf62d6014ad9d0251fe109b3c17d68a7346dbdb455799ffc`. Atribuição integral310/600 eadaptativo263/600, globais/provedor577/1100. Fase v29 next=9,pending=null,consumed=true; a alteração do ledger e o claim consumido bloqueiam repetição antes de credenciais.

Reserva equivalente novaUS$0,0544/acumuladaUS$4,7192, sem reprecificar histórico. Tokens reportados das gerações:5041entrada,5545candidatos,14427total. A soma não-prompt é9386; pela cotação de referência usada no protocolo, esses novos tokens representamUS$0,0249773equivalentes, sem substituir a reserva e sem representar cobrança auditada. Custo local estimado desta execuçãoUS$0,000043826527,CPU1,3862824s,picoRSSamostrado39152KiB. Gasto realFreeTier continua não auditado; nenhuma economia financeira da aplicação foi calculada.

A projeção conservadora de uma futura comparação493passaria a1070globais,551integral e516adaptativo, dentro1100/600; ela continua não autorizada e depende de candidato completo, pacote independente/revisado e liberação própria. O saldo técnico e a autorização consumida não permitem outra medição implícita.

## Regressão após o avanço legítimo do ledger

599testes docs aprovados antes da execução. A primeira regressão pós-rede encontrou19erros nos testes históricos v27 por pressuporem o ledger real ainda em568, mais1skip preventivo da CLI autorizada. Os guardas estavam funcionando: não eram falhas de resposta/modelo ou regressão de cálculo.

Corrigido somente o isolamento dos testes v27/v28 com `poc_test_support.py`: a matriz histórica usa uma raiz temporária e uma cópia privada exata da baseline568. O ledger operacional577 não é substituído/truncado/resetado; seu hash é conferido antes/depois. Snapshot privado permanece ignorado em backend/storage/app/private/phase-13.2/fixtures; fixtures só são copiadas para/tmp. A fonte original do teste v27 foi preservada no Git e no gzip deSHA9ad478d33c24efc4c322d50002eb4be5feef96f59660f025384fc6b4a9cb9d8c.

Resultado final da regressão: **599casos,598aprovados e1ignorado**. O skip impede testes de invocar a CLI real com autorização presente. Executores, guardas, contratos e testes congelados da liberação v29 continuam com os hashes do plano; não foram relaxados para obter passe. Os51não rastreados preexistentes, produção e RC/D1–D24 permanecem intactos. Não se alega nova regressão completa API/frontend.

## Decisão técnica e próximo trabalho

O diagnóstico cumpriu o encerramento finito por falha operacional, mas não a matriz inteira nem os critérios de13.2. Os dados disponíveis apontam para duas frentes de contrato: definir precisamente o trechoDMCR esperado e separar observação literal de metadados de domínio, incluindo natureza/posto não aplicáveis. unknown deve continuar sendo abstenção; a atribuição de não aplicabilidade precisa vir de regra/versionamento e evidência, sem editar a resposta rejeitada.

Recomendação para o próximo candidato offline: manterMINIMAL como configuração viável observada, consolidar essa divisão para todos os campos conhecidos, verificar identidade/contratada/memória e roundtrip financeiro completo, e só então preparar a referência independente e a comparação final. Não fazer outro piloto para ajustar um campo isolado, nem usar esta Azul como avaliação cega. Capacidade de outro modelo só entra em proposta posterior se o fluxo coerente ainda não atender, sempre no escopoFreeTier autorizado.

**Nenhuma fatura, padrão, reutilização ou cálculo financeiro foi aceito.13.2 continua aberta, arquitetura não homologada e13.3 não iniciada.** Evidências: resumo,auditoria,tentativas e resultados compactados v29, com respostas rejeitadas preservadas.
