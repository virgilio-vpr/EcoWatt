# 13.2 — contrato de observação e atribuição de componente v25

Em 12/12/2026, após “Seguir com o planejado.”, implementado candidato exclusivamente offline para resolver a mistura entre observação e convenção do domínio identificada na revisão v24. Código em `extraction_poc_component_contract_v25.py`; contrato, referência candidata, evidência de ensaio e ficha em `phase-13.2-component-*-v25`. Nenhum arquivo v19–v24, referência financeira histórica ou resposta recusada foi alterado para aceitar resultado. Não há ligação ao executor externo nem a produção.

## Duas saídas com responsabilidades distintas

A classificação experimental agora devolve tipo/natureza/posto, `observed_component` e `component_evidence_ids`. `observed_component` admite TE/TUSD literais com ID da linha que os mostra; `not_explicit` quando o rótulo foi comprovadamente lido e não contém TE/TUSD; `unknown` quando não há determinação. A validação não permite que not_explicit esconda um TE/TUSD explícito, nem que unknown tenha evidência positiva inventada. `component`, valores financeiros e `rule_id` não são campos permitidos na resposta do modelo.

A atribuição por regra é uma saída local separada: estado resolved/unresolved, componente ou null, identificador versionado da regra, fundamento e IDs de origem/contexto. Não reescreve a observação. Regras candidatas limitadas aos rótulos sintéticos conhecidos:

- `v25.active_label`: TE/TUSD explícitos no consumo ativo → energy_te/energy_tusd, com evidência do rótulo.
- `v25.demand_label`: demanda/ultrapassagem/UFDR/ociosa comprovadas no quadro → demand, conforme RN-5. Posto único sem literal na Verde exige evidência adicional do cabeçalho de modalidade.
- `v25.dic_label`: DIC comprovado no quadro → other. Não calcula valor nem infere crédito por esta atribuição; o sinal literal permanece nas células da leitura.
- `v25.dmcr_memory`: DMCR comprovado na memória → not_applicable, técnico e não faturável, conforme RN-5/D18.

**Não existe regra UFER → energy_te nesta versão.** Os seis UFER resultam em observação not_explicit com lista vazia de evidência TE/TUSD e atribuição unresolved/null, por falta de regra comprovada. Tarifa igual à TE, posição física, natureza ou posto não preenchem componente. unknown também não aciona defaults.

O guarda de fonte verifica recibo e contexto, rótulos fechados e coerência tipo/natureza/posto. UFER como consumo ativo, UFDR como demanda medida e DMCR como demanda faturável são recusados, sem corrigir a resposta. Estas guardas experimentais não substituem os validadores históricos/PHP. Não há migração de DTO nem modificação de RC/D1–D24.

## Gabarito e critérios atualizados antes de medir

`phase-13.2-component-reference-candidate-v25.json` preserva os mesmos quatro documentos, fontes, IDs e **44 alvos**; substitui apenas o campo misto component por observação explícita e evidências, deixando a atribuição separada na auditoria de mudanças. A candidata segue derivada dos sintéticos existentes, `human_reviewed=false`, `independent=false` e `approved_for_measurement=false`. Não se usou a resposta568 ou avaliação/negativos para ajustar este desenho.

A função de pontuação v25 mantém os 44 alvos como denominador e compara conjuntamente tipo/natureza/posto/observed_component/IDs de evidência. not_explicit só é acerto de observação quando sustentado pelo rótulo; unknown, omissão, duplicação, extra ou saída invalidada não se tornam acerto. A resposta deve passar na validação de contrato/fonte antes de ser pontuada; em falha, usar valid=false e manter o denominador. A abstenção também não remove alvos.

**Acerto de observação não é completude de atribuição, fatura aceita ou precisão financeira.** A proposta de encerramento deve cobrar separadamente (a) observações corretas, (b) componentes resolvidos por regras comprovadas e (c) admissão integral pelas guardas anteriores. Enquanto seis componentes permanecerem unresolved, não afirmar que a composição está pronta nem promover o resultado. Não reduzir amostra, remover UFER ou usar 38 como novo denominador de sucesso.

A métrica foi alterada antes de qualquer medição v25; não é comparável diretamente ao ensaio-oráculo v23 ou ao piloto v20. O contrato v23 continua preservado como evidência da expectativa misturada. Os critérios completos de 13.2 não foram relaxados ou considerados atendidos por essa nova pontuação.

## Evidência offline e verificações

Ensaio com respostas-oráculo derivadas da nova candidata, sem transporte/provedor:

| Documento | Observações exatas no mock | Atribuições resolvidas | Pendentes |
|---|---:|---:|---:|
| Azul janeiro | 14/14 | 11/14 | 3 |
| Verde janeiro | 8/8 | 8/8 | 0 |
| Azul fevereiro | 14/14 | 11/14 | 3 |
| Verde março | 8/8 | 8/8 | 0 |
| Total | 44/44 | 38/44 | 6 |

São 16 observações TE/TUSD explícitas e 28 not_explicit nos 44 alvos; seis destas 28 correspondem aos UFER com atribuição não resolvida. Os 38 resolvidos têm regra e vínculo; isso não é homologação dessas regras nem fatura admitida, inclusive nos Verde. Todos os registros mantêm composition_ready=false e invoice_admitted=false. Sem comparação real PDF/texto/minimal/high, cabimento/tokenização/latência medidos ou alegação de melhora do Gemini.

25 novos testes verificam os 44 alvos, observação TE/TUSD/ausência/unknown, evidência falsa/trocada, atribuição pendente, contexto Verde, não mutação da observação, recusa de domínio/regra enviados pelo modelo, conflitos UFER/UFDR/DMCR, IDs extras/duplicados/inexistentes, denominadores e isolamento do gabarito da entrada. A ficha legível `phase-13.2-component-worksheet-v25.md` mostra cada rótulo, observação e atribuição/regra pendente.

Reprodução offline na raiz Linux, sem credenciais ou APIs:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=docs python3 -c 'from pathlib import Path; from extraction_poc_component_contract_v25 import prepare; c,p,r=prepare(Path.cwd()); print([(d["document"], d["observation_score"]["correct_joint_observation"], d["unresolved_domain_components"]) for d in r["documents"]])'
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py'
```

## Continuidade e limites

A ambiguidade do contrato de observação foi tratada, mantendo explicitamente a pendência de atribuição dos UFER. O próximo passo é integrar esse contrato ao ensaio completo da matriz, com a leitura por células v24, interrupções e telemetria, definir o tratamento de composição diante de componentes não resolvidos e revisar/congelar critérios e referência antes de qualquer rede. A composição não está autorizada a ignorar a pendência; não criar uma regra de negócio nova para preencher TE sem fundamento.

Tetos 755 globais/provedor, 389 por braço e US$20 preservados; ledger 568 e histórico não reiniciados. A reserva candidata de 33 chamadas não foi consumida ou liberada; cotação, saldo local acumulado, conta FreeTier, cabimento e protocolo transacional continuam gates próprios. Zero API/credenciais/cálculos financeiros.51 não rastreados preexistentes, produção e RC/D1–D24 preservados. 13.2 permanece aberta, arquitetura não homologada, sem 13.3.

Validação final: **516 testes docs aprovados (491 anteriores +25 novos)**. Os778arquivos preexistentes da baseline desta etapa foram conferidos por hash antes da atualização documental, incluindo ledger e históricos. A comparação PDF/texto/níveis de raciocínio não foi executada e não há nova regressão completa API/frontend alegada.
