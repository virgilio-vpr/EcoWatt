# 13.2 — correção da interpretação do identificador interno v26

Em 12/12/2026, após esclarecimentos do usuário sobre UFER/TE e “Pode corrigir isso?”, corrigida a interpretação e a atribuição de componente no candidato experimental. **energy_te é identificador interno; não é texto que a fatura precise apresentar. UFER permanece energia reativa.** Rótulos e relatórios são em português; código e categorias internas seguem a convenção em inglês do projeto.

## Fundamento encontrado no código existente

O leitor `backend/app/Invoices/Readers/EnelInvoiceReader.php`, linhas160–162, já define as três formas UFER com item_type=reactive_energy_excess e tariff_component=energy_te. Seus padrões aceitam TE como texto opcional. Logo, o código já distingue a categoria reativa da codificação interna do componente, sem exigir que energy_te ou TE conste do rótulo.

SHA-256 do leitor conferido: `034dcc7fd0d1fff5e21259ef7173e87110b2566554af6dfc34656f89df839566`. A regra candidata `v26.existing_enel_ufer_encoding` cita caminho, hash e definições existentes. O uso desta compatibilidade é restrito às quatro fontes sintéticas gen/dev congeladas; mudança do leitor ou fonte fora do escopo bloqueia a atribuição até nova revisão. Isso documenta comportamento da implementação, não uma alegação regulatória ou universal sobre tarifas.

O serviço de cálculo reativo existente seleciona reactive_energy_excess pelo item_type; não reclassifica UFER como consumo ativo pelo nome energy_te. Nenhum serviço, regra de cálculo, DTO ou código de produção foi modificado. O ensaio v26 não executa cálculo financeiro; os testes históricos continuam isolados com suas fixtures.

## Correção do parecer anterior e do candidato

O achado literal v24 continua válido: os seis rótulos UFER não explicitam TE/TUSD. **A conclusão de que faltava uma regra comprovada para o componente interno estava incompleta**, porque a análise não havia conferido as definições do leitor ENEL existente. Não é necessário inventar TE na fatura ou remover energy_te do código para resolver essa distinção.

A versão nova mantém a separação v25:

| Camada | Exemplo UFER | Origem |
|---|---|---|
| Rótulo literal | UFER PONTA INDU KWH | Documento em português |
| Tipo | reactive_energy_excess | Classificação reativa validada pelo rótulo |
| Componente observado | not_explicit | TE/TUSD não consta desse rótulo |
| Componente interno | energy_te | Compatibilidade explícita com o leitor ENEL existente |

`extraction_poc_internal_component_v26.py` aplica essa regra local separada e registra attribution_kind=existing_internal_encoding e source_literal_te_observed=false. Não altera a resposta da classificação nem números, natureza, posto ou rótulos; não envia componente de domínio como campo permitido ao modelo. unknown continua pendente, fonte inconsistente é recusada, UFER como ativo/UFDR como demanda medida/DMCR faturável continuam conflitos. A resposta568 não foi reprocessada, corrigida ou admitida.

As versões v23–v25 e seus pareceres ficam preservados como histórico; este parecer corrige a pendência específica do identificador interno para a continuação. Não houve mudança retroativa de referência financeira, resultados ou ledger.

## Evidência offline

Novos contrato/referência candidata/resultado em `phase-13.2-internal-component-*-v26.json`. Os mesmos 44 alvos, rótulos portugueses, valores literais, observações TE/TUSD/not_explicit e IDs da v25 foram preservados. Somente a atribuição local e sua proveniência foram completadas para os seis UFER.

Ensaio com respostas-oráculo locais:44/44 observações exatas e44/44 componentes internos atribuídos, incluindo os seis UFER pela regra existente. Antes, o candidato v25 atribuía 38/44. Essa diferença mede apenas o comportamento dos candidatos offline, não precisão ou melhora do Gemini. Não houve nenhuma nova extração externa, cálculo financeiro, padrão ou fatura admitida; composition_ready=false e invoice_admitted=false permanecem explícitos. Os gates restantes da comparação não são dispensados.

12 novos testes cobrem: mesmas 44 observações/fontes/valores da v25; seis atribuições internas com prova e sem alegar TE literal; permanência do tipo reativo; preservação de unknown; recusa de componente inventado na leitura; leitor alterado; fonte fora do escopo; tentativa de domínio na resposta do modelo e rótulos portugueses inalterados.

## Próximo passo e limites

A pendência criada pela confusão entre rótulo e identificador interno está resolvida no candidato. Continuar a comparação offline por células e o executor com interrupções/telemetria; revisar/congelar o pacote e o orçamento antes de solicitar autorização específica de rede. Referência não é certificada como humana/independente e arquitetura não está homologada.

Zero APIs/credenciais; ledger 568 e autorizações anteriores consumidas; tetos 755 globais/provedor, 389 por braço e US$20 mantidos. 51 não rastreados, resultados históricos, produção/guardas/RC/D1–D24 preservados. 13.2 aberta, sem 13.3. Nenhuma nova regressão completa API/frontend é alegada.

Validação final: **528 testes docs aprovados (516 anteriores +12 novos)**. Os786arquivos preexistentes da baseline permaneceram idênticos por hash antes da atualização documental, incluindo o leitor ENEL de produção, ledger e históricos. Os51não rastreados preexistentes foram preservados.
