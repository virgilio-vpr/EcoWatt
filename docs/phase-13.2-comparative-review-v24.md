# 13.2 — revisão visual da referência candidata v24

Em 12/12/2026, após “Seguir com a revisão.”, o agente revisou os quatro PDFs sintéticos gen/dev contra a ficha v23. **Parecer: leitura literal conferida; referência semântica ainda requer correção de proveniência antes da medição.** Não houve API, credencial, padrão admitido ou cálculo financeiro. 13.2 permanece aberta, sem homologação e sem13.3.

## Método e alcance real

Inspeção visual das quatro imagens de página existentes em `/tmp/ecowatt-v22/assets`, vinculadas aos PDFs pelos hashes congelados; transcrição pelo agente de cada rótulo/valor faturável e das demais linhas das páginas. Transcrição registrada separadamente em `phase-13.2-comparative-visual-transcription-v24.json`, incluindo hashes de PDF/render, cabeçalhos, totais, memória e avisos. Os PDFs e renders continuam temporários; apenas evidência sintética textual foi adicionada a docs.

O agente já havia visto a candidata v23. Esta revisão não é cega, não é revisor independente, não é revisão humana e não cria certificado de aprovação. A transcrição foi feita a partir das imagens, e depois comparada automaticamente com a candidata; não foi preenchida automaticamente com o gerador nem com resposta Gemini. Não há prova de generalização ou medição do provedor.

`extraction_poc_comparative_review_v24.py` verifica recibos de fonte, ordem/identidade das páginas, correspondência literal das linhas e cabeçalhos, declaração das colunas, limites entre quadro/total/memória, ordem e unicidade dos rótulos e cobertura dos 44 alvos. Vincula cada célula faturável a documento, linha visual de cobrança, nome da coluna e IDs das linhas de rótulo/valores. Não converte números, não arredonda, não usa cálculo para justificar diferença e não reescreve o candidato.

## Resultado da conferência

| Documento | Linhas da página | Linhas faturáveis | Células faturáveis | Alvos semânticos |
|---|---:|---:|---:|---:|
| Azul janeiro | 44 | 13 | 101 | 14 |
| Verde janeiro | 33 | 7 | 50 | 8 |
| Azul fevereiro digitalizado | 44 | 13 | 101 | 14 |
| Verde março híbrido | 33 | 7 | 50 | 8 |
| Total | 154 | 40 | 302 | 44 |

**154/154 linhas e 302/302 células faturáveis concordam literalmente com a candidata v23** na transcrição desta revisão. As 302 são posições sob as colunas declaradas: QTD/PRECO/VALOR/PIS-COFINS/BASE_ICMS/ALIQ_ICMS/ICMS/TARIFA nas linhas regulares; cinco colunas monetárias/tributárias nas curtas. Os quatro DIC preservam os sinais negativos (-31,41; -32,41; -32,00; -33,59). As duas linhas ociosas e os quatro DIC não ganharam quantidade/preço/tarifa inventados: essas posições não estão presentes na origem e ficam fora do denominador de células observadas.

Os totais observados (11.431,32;8.086,94;11.521,40;8.158,95), contratadas e números da memória também estão nas 154 linhas conferidas, mas fora das 302 células do quadro faturável. Não se somou nem simulou financeiramente a fatura. Os quatro DMCR continuam técnicos, fora do quadro de cobrança. O vínculo de célula aqui é lógico (linha/coluna), sem caixa de pixels ou comprovação geométrica automática.

A nova função `cell_score` mantém o denominador esperado e compara IDs e valores literais: omissão, duplicação, campo extra, sinal, percentual, null e zero não são corrigidos silenciosamente. Ela é instrumento offline para o pacote revisado, não substituição das guardas financeiras/canônicas e não integração com o provedor. Um futuro leitor ainda terá de demonstrar que seus IDs correspondem à origem; saber o ID esperado não prova leitura correta.

## Achado semântico bloqueante: seis componentes UFER

Nos três UFER de cada Azul, o gabarito v23 espera `component=energy_te`. As imagens mostram:

- UFER PONTA INDU KWH;
- UFER FORA DE PONTA INDU KWH;
- UFER MADRUGADA CAP KWH.

Esses rótulos sustentam tipo reativo, natureza e posto, mas **não trazem TE/TUSD**. A atribuição energy_te veio da convenção do gerador/contrato, não de texto explícito dessas linhas. Igualdade de tarifa com uma linha TE não é comprovação do componente do rótulo. Não é erro numérico da transcrição nem motivo para alterar a referência financeira histórica: é uma expectativa semântica sem proveniência observável suficiente para a nova tarefa de leitura/classificação.

A lista por documento/ID está em `phase-13.2-comparative-review-v24.json`. Nenhum componente foi trocado na v23 para obter aceite. A referência antiga e o ensaio-oráculo que a reproduzia permanecem intactos. Logo, o ensaio v23 não demonstra que uma classificação source-only correta possa cumprir o gabarito inteiro.

Outros mapeamentos também devem carregar sua base: `unique` na Verde usa a modalidade do cabeçalho, não uma palavra na linha ociosa; `not_applicable` é convenção do domínio; DMCR técnico está comprovado pelo rótulo e seção; DIC é crédito com valor literal negativo, não energia. As categorias são compatíveis com RN-5/D18 existentes, mas sua origem contextual/determinística não deve ser confundida com leitura literal.

## Correção recomendada antes de medir

Em novo candidato experimental, separar **componente observado na origem** de **componente atribuído por uma regra de domínio**. Para os seis UFER, registrar explicitamente que TE/TUSD não consta do rótulo; não pedir à LLM que adivinhe a convenção energy_te do gerador. Se houver uma regra determinística aplicável, identificá-la/versioná-la com seu fundamento e manter sua saída fora da transcrição literal. Sem regra comprovada, abster da atribuição e recusar composição que dependa dela.

O contrato e a pontuação precisam representar essa diferença, mantendo os 44 alvos e todos os critérios críticos; não remover UFER da amostra nem contar desconhecido genericamente como acerto. Qualquer revisão de critério deve ser congelada antes da primeira medição; não reaproveitar aprovação do ensaio-oráculo como resultado do novo contrato. Isso altera apenas o desenho diagnóstico; RC/D1–D24, DTOs e produção permanecem intocados.

A convenção de leitura agora dispõe de uma base concreta de 40 rótulos/302 células, em vez de depender apenas de token por posição. Ainda faltam o contrato de saída de leitura ligado a esses vínculos e sua validação contra fonte visual/nativa/OCR sem acesso ao gabarito. Metadados/contagens do provedor e custos locais acumulados continuam sem nova medição; tetos755/389/US$20 e ledger568 não mudaram.

## Evidências e validação

Artefatos novos: transcrição visual JSON, revisão/vínculos JSON e módulo/testes v24. O resultado declara `human_reviewed=false`, `independent_reviewer=false` e `approved_for_measurement=false`. Não há certificado humano fictício, relaxamento de guardas, reabilitação da resposta568 ou autorização externa. A revisão solicitada está concluída no alcance descrito; a referência semântica não foi aprovada. O próximo passo é resolver essa separação entre observação e regra no candidato, antes de completar executor/liberação da comparação.

Validação final: **491 testes docs aprovados (477 anteriores +14 novos)**. Os773arquivos preexistentes da baseline desta revisão permaneceram idênticos por hash antes da atualização documental, incluindo ledger e históricos; quatroPDFs/quatro renders conferidos contra os hashes da transcrição.51não rastreados preexistentes preservados. Nenhuma nova regressão API/frontend alegada.
