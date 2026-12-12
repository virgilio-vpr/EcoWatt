# 13.2 — revisão local e controles da comparação v22

Em 12/12/2026, continuada a preparação offline autorizada por “Avançar com as recomendações.”. Ambiente Linux `/home/vpr/projetos/EcoWatt`, branch fase-13, origem 361e12f. Nenhuma chamada externa, credencial, novo padrão ou cálculo financeiro. 13.2 permanece aberta e arquitetura não homologada.

## Revisão técnica das fontes

Os quatro PDFs temporários foram recriados com o gerador sintético existente e conferidos pelos hashes congelados do v20. As quatro páginas foram renderizadas e inspecionadas visualmente pelo agente: cabeçalhos/modalidades, quadro, rótulos UFER/UFDR, valores totais e separação da memória técnica. Não foi feita transcrição manual independente de todas as células, nem emitido certificado humano. Totais observados na imagem: Azul janeiro 11.431,32; Verde janeiro 8.086,94; Azul fevereiro 11.521,40; Verde março 8.158,95. Esses totais são observações documentais, não cálculos ou aceite financeiro.

A comparação de tokens das fontes brutas preservadas v21 mostrou:

| Documento | Tokens nativo/OCR | Diferenças observadas |
|---|---|---|
| Azul nativo janeiro | 283/287 | BASE_ICMS e ALIQ_ICMS aparecem como BASE ICMS e ALIQ ICMS no OCR, nas duas declarações de colunas |
| Verde nativo janeiro | 205/209 | Mesmas separações nas declarações |
| Azul digitalizado fevereiro | 0/287 | Sem texto nativo; exige OCR/imagem |
| Verde híbrido março | 189/209 | Separações das declarações e duas linhas da memória técnica ausentes no texto nativo |

No híbrido, a imagem confirma as linhas técnicas de demanda ponta 136,101 e fora de ponta 186,440, que aparecem no OCR. Não são novas cobranças nem motivo para preencher a fatura a partir da memória. Nos dois documentos nativos, a sequência de tokens fora das separações de cabeçalhos coincide; isso não substitui revisão independente de células ou uma medida de precisão do modelo. Nenhuma fonte foi normalizada para obter aceite, e o reconciliador conservador v21 continua recusando textos diferentes.

## Controles novos e seu alcance

`extraction_poc_comparative_gate_v22.py` valida o subconjunto fechado de schema usado nos contratos v21, sem dependência externa ou relaxamento do contrato. Recusa chaves/tipos/enum inválidos, boolean como página, IDs duplicados/inexistentes e respostas de abstenção que ainda apresentam resultados. Classificação não pode devolver valores monetários; os IDs precisam existir no recibo exato da fonte, cuja integridade também é conferida. Isso comprova existência do vínculo, não que a classificação ou a localização visual esteja correta. A validação de leitura limita página à amostra atual de uma página; localização declarada ainda precisa ser confrontada com revisão visual.

A pontuação semântica mantém todas as linhas esperadas no denominador, conta omissões/duplicações/extras e produz matriz de confusão por tipo. Abstenções/unknown e saída invalidada não viram acerto. A função exige referência previamente validada; não gera gabarito. Os testes usam respostas sintéticas manuais, não Gemini. Métricas completas de leitura por célula e telemetria do provedor continuam pendentes.

O recibo `phase-13.2-comparative-readiness-v22.json` congela hashes dos contratos/fontes/código de validação/testes, diferenças de tokens e ledger inspecionado em modo somente leitura. Não é release de rede: `ready=false`. Se o ledger divergir do SHA e das 568 solicitações esperadas, a preparação é recusada.

## Simulação de orçamento

A matriz candidata continua com 16 inferências, 16 contagens e 1 metadado: até 33 solicitações, sem retries. Reserva conservadora atribuindo todas as 33 ao integral: global/provedor 568→601/755, integral301→334/389, adaptativo263/389. Os testes verificam estouro por braço, global e reserva API. Não há troca de rateio para contornar limites nem execução da comparação final de 187 chamadas.

Subtetos incrementais candidatos: US$0,50 de reserva equivalente API e US$0,10 local, dentro dos US$20 históricos. A reserva API histórica observada é US$4,6648; a simulação não confirma cotação, tier, custo efetivo ou saldo local acumulado. Esses gates continuam bloqueantes e explicitamente falsos no recibo. A recomendação de raciocínio minimal/high ainda precisa de payload REST verificado e cabimento nos limites vigentes; nenhuma configuração antiga foi alterada.

## Validação e continuidade

23 novos testes cobrem proveniência inventada/alterada, IDs duplicados, enums, chaves extras, abstenção, páginas, denominadores, desconhecidos, matriz de confusão e estouro de orçamento. A primeira execução da suíte completa encontrou três erros por ausência do corpus sintético temporário v2 após a retomada. O corpus foi recriado pelo gerador histórico exclusivamente em /tmp para restaurar as pré-condições dos testes, sem extração de avaliação para ajuste ou mudança de referência. A suíte completa foi então repetida; o resultado final é registrado abaixo. Nenhuma nova regressão API/frontend alegada.

Próximo trabalho: construir e revisar a referência de leitura/células e a classificação associada, completar métricas e telemetria por célula, verificar documentação oficial do endpoint/modelo/tier/cotação, simular o executor sem rede e produzir liberação finita para autorização específica. A inspeção deste agente não equivale a revisão humana independente nem autoriza inferência. Document AI e troca de modelo continuam alternativas posteriores sujeitas ao escopo Gemini Free Tier vigente. Não houve alteração de resultados recusados, produção, RC/D1–D24 ou avanço à 13.3.

Resultado final: **464 testes docs aprovados (441 anteriores + 23 novos)**. Os 761 arquivos da baseline desta retomada passaram na conferência de hashes antes da atualização documental; os 51 não rastreados preexistentes e o ledger foram preservados. Hashes do gate v22 conferidos após a suíte.
