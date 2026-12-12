# 13.2 — ficha de revisão da referência candidata v23

Preparada em 12/12/2026, a partir do gerador sintético existente. **Não é referência independente nem aprovada para medição.** Nenhuma resposta Gemini foi usada para definir os alvos. A revisão deve conferir texto, colunas, sinais, casas decimais, rótulos e vínculos no PDF com o hash indicado. Não marcar aprovação humana por inspeção automática.

Escopo semântico candidato: apenas linhas faturáveis enumeradas em target_ids e um sentinela DMCR por documento. Contratada, memória técnica de demanda e demais cabeçalhos ficam como contexto; esta classificação isolada não substitui a extração completa da 13.2. São 154 linhas, 976 posições de token e 44 alvos de classificação; token não equivale a célula visual da tabela.

## v11r2-family-01-case-01

SHA-256 do PDF: `7af540aa57a4d25c3053507caec3ad93bf484c8d947d75251673da0d8fac0aca`. Revisão independente: pendente.

### Transcrição candidata integral

```text
FATURA SINTETICA V11 - SEM VALOR FISCAL - SEM DADOS DE CLIENTES
Mes/Ano: 01/2026
Unidade Consumidora: 0096000001
Subgrupo: A4
Modalidade tarifaria: Horaria Azul
Demanda ponta - KW 101,000
Demanda fora de ponta - KW 174,000
QUADRO DE FATURAMENTO COMPLETO
COLUNAS REGULARES: QTD PRECO VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA
LINHAS SEM QTD/PRECO: VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS
DEMANDA PONTA KW
115,140 26,91375 3.098,85 139,14 3.098,85 18% 557,79 20,86085
DEMANDA DE ULTRAPASSAGEM PONTA KW
14,140 53,82750 761,12 34,17 761,12 18% 137,00 41,72170
DEMANDA FORA DE PONTA KW
198,360 17,82549 3.535,86 158,76 3.535,86 18% 636,45 13,81654
DEMANDA DE ULTRAPASSAGEM FORA DE PONTA KW
24,360 35,65098 868,46 38,99 868,46 18% 156,32 27,63307
CONSUMO ATIVO PONTA TE KWH
719,413 0,37123 267,07 11,99 267,07 18% 48,07 0,28774
CONSUMO ATIVO PONTA TUSD KWH
719,413 0,84531 608,13 27,31 608,13 18% 109,46 0,65520
CONSUMO ATIVO FORA DE PONTA TE KWH
3.811,729 0,37123 1.415,03 63,53 1.415,03 18% 254,71 0,28774
CONSUMO ATIVO FORA DE PONTA TUSD KWH
3.811,729 0,17957 684,47 30,73 684,47 18% 123,20 0,13918
UFER PONTA INDU KWH
16,437 0,37123 6,10 0,27 6,10 18% 1,10 0,28774
UFER FORA DE PONTA INDU KWH
27,619 0,37123 10,25 0,46 10,25 18% 1,85 0,28774
UFER MADRUGADA CAP KWH
7,283 0,37123 2,70 0,12 2,70 18% 0,49 0,28774
UFDR FORA DE PONTA KW
11,483 17,82549 204,69 9,19 204,69 18% 36,84 13,81654
DIC 01/2026
-31,41 0,00 0,00 0% 0,00
TOTAL A PAGAR 11.431,32
MEMORIA DO MEDIDOR - LEITURA TECNICA, NAO FATURAVEL
0000000 DEMANDA PONTA 100 200 0,10000 115,140
0000000 DEMANDA F PONTA INDU 100 200 0,10000 198,360
DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA
SEM COBRANCA DE DEMANDA OCIOSA NESTE MES
SEM OCORRENCIA FATURADA DE COSIP NESTE MES
FIM DO QUADRO; AUSENCIA ATESTADA SOMENTE PELOS AVISOS EXPLICITOS ACIMA
```

### Alvos e classificação esperada

| ID de linha | Rótulo literal | Tipo | Natureza | Posto | Componente |
|---|---|---|---|---|---|
| reference:p1:l10 | DEMANDA PONTA KW | measured_demand | not_applicable | peak | demand |
| reference:p1:l12 | DEMANDA DE ULTRAPASSAGEM PONTA KW | demand_overrun | not_applicable | peak | demand |
| reference:p1:l14 | DEMANDA FORA DE PONTA KW | measured_demand | not_applicable | off_peak | demand |
| reference:p1:l16 | DEMANDA DE ULTRAPASSAGEM FORA DE PONTA KW | demand_overrun | not_applicable | off_peak | demand |
| reference:p1:l18 | CONSUMO ATIVO PONTA TE KWH | active_consumption | not_applicable | peak | energy_te |
| reference:p1:l20 | CONSUMO ATIVO PONTA TUSD KWH | active_consumption | not_applicable | peak | energy_tusd |
| reference:p1:l22 | CONSUMO ATIVO FORA DE PONTA TE KWH | active_consumption | not_applicable | off_peak | energy_te |
| reference:p1:l24 | CONSUMO ATIVO FORA DE PONTA TUSD KWH | active_consumption | not_applicable | off_peak | energy_tusd |
| reference:p1:l26 | UFER PONTA INDU KWH | reactive_energy_excess | inductive | peak | energy_te |
| reference:p1:l28 | UFER FORA DE PONTA INDU KWH | reactive_energy_excess | inductive | off_peak | energy_te |
| reference:p1:l30 | UFER MADRUGADA CAP KWH | reactive_energy_excess | capacitive | late_night_weekend | energy_te |
| reference:p1:l32 | UFDR FORA DE PONTA KW | reactive_demand_excess | not_applicable | off_peak | demand |
| reference:p1:l34 | DIC 01/2026 | other_charge | not_applicable | not_applicable | other |
| reference:p1:l40 | DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA | technical_not_billable | not_applicable | not_applicable | not_applicable |

Conferências pendentes: integralidade visual; linhas/células e ordem; sinais/null/zeros; valores literais; rótulo e vínculo; DMCR fora da cobrança; ambiguidade e itens desconhecidos. Registrar correções em nova versão, sem editar os artefatos históricos.

## v11r2-family-02-case-01

SHA-256 do PDF: `772cfac17bfd278634b36037264001ad9be7c83697d344087bbf841006ca74d7`. Revisão independente: pendente.

### Transcrição candidata integral

```text
FATURA SINTETICA V11 - SEM VALOR FISCAL - SEM DADOS DE CLIENTES
Mes/Ano: 01/2026
Unidade Consumidora: 0096000002
Subgrupo: AS
Modalidade tarifaria: Horaria Verde
Demanda - KW 236,000
QUADRO DE FATURAMENTO COMPLETO
COLUNAS REGULARES: QTD PRECO VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA
LINHAS SEM QTD/PRECO: VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS
DEMANDA KW
184,080 22,47513 4.137,22 185,76 4.137,22 18% 744,70 17,42047
DEMANDA LEI ESTADUAL 16.886/18
956,87 52,39 956,87 0% 0,00
CONSUMO ATIVO PONTA TE KWH
742,413 0,37123 275,61 12,37 275,61 18% 49,61 0,28774
CONSUMO ATIVO PONTA TUSD KWH
742,413 0,84531 627,57 28,18 627,57 18% 112,96 0,65520
CONSUMO ATIVO FORA DE PONTA TE KWH
3.852,729 0,37123 1.430,25 64,22 1.430,25 18% 257,45 0,28774
CONSUMO ATIVO FORA DE PONTA TUSD KWH
3.852,729 0,17957 691,83 31,06 691,83 18% 124,53 0,13918
DIC 01/2026
-32,41 0,00 0,00 0% 0,00
TOTAL A PAGAR 8.086,94
MEMORIA DO MEDIDOR - LEITURA TECNICA, NAO FATURAVEL
0000000 DEMANDA PONTA 100 200 0,10000 134,378
0000000 DEMANDA F PONTA INDU 100 200 0,10000 184,080
DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA
SEM OCORRENCIA FATURADA DE UFER NESTE MES
SEM OCORRENCIA FATURADA DE UFDR NESTE MES
SEM OCORRENCIA FATURADA DE ULTRAPASSAGEM NESTE MES
SEM OCORRENCIA FATURADA DE COSIP NESTE MES
FIM DO QUADRO; AUSENCIA ATESTADA SOMENTE PELOS AVISOS EXPLICITOS ACIMA
```

### Alvos e classificação esperada

| ID de linha | Rótulo literal | Tipo | Natureza | Posto | Componente |
|---|---|---|---|---|---|
| reference:p1:l9 | DEMANDA KW | measured_demand | not_applicable | unique | demand |
| reference:p1:l11 | DEMANDA LEI ESTADUAL 16.886/18 | idle_demand | not_applicable | unique | demand |
| reference:p1:l13 | CONSUMO ATIVO PONTA TE KWH | active_consumption | not_applicable | peak | energy_te |
| reference:p1:l15 | CONSUMO ATIVO PONTA TUSD KWH | active_consumption | not_applicable | peak | energy_tusd |
| reference:p1:l17 | CONSUMO ATIVO FORA DE PONTA TE KWH | active_consumption | not_applicable | off_peak | energy_te |
| reference:p1:l19 | CONSUMO ATIVO FORA DE PONTA TUSD KWH | active_consumption | not_applicable | off_peak | energy_tusd |
| reference:p1:l21 | DIC 01/2026 | other_charge | not_applicable | not_applicable | other |
| reference:p1:l27 | DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA | technical_not_billable | not_applicable | not_applicable | not_applicable |

Conferências pendentes: integralidade visual; linhas/células e ordem; sinais/null/zeros; valores literais; rótulo e vínculo; DMCR fora da cobrança; ambiguidade e itens desconhecidos. Registrar correções em nova versão, sem editar os artefatos históricos.

## v11r2-family-01-case-02

SHA-256 do PDF: `7a6b24f528b58e64524e41debb46f88a7cab4f5a8d97b7e0dab1a141fdef1023`. Revisão independente: pendente.

### Transcrição candidata integral

```text
FATURA SINTETICA V11 - SEM VALOR FISCAL - SEM DADOS DE CLIENTES
Mes/Ano: 02/2026
Unidade Consumidora: 0096000001
Subgrupo: A4
Modalidade tarifaria: Horaria Azul
Demanda ponta - KW 101,000
Demanda fora de ponta - KW 174,000
QUADRO DE FATURAMENTO COMPLETO
COLUNAS REGULARES: QTD PRECO VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA
LINHAS SEM QTD/PRECO: VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS
DEMANDA PONTA KW
115,443 26,91375 3.107,00 139,50 3.107,00 18% 559,26 20,86085
DEMANDA DE ULTRAPASSAGEM PONTA KW
14,443 53,82750 777,43 34,91 777,43 18% 139,94 41,72170
DEMANDA FORA DE PONTA KW
198,882 17,82549 3.545,17 159,18 3.545,17 18% 638,13 13,81654
DEMANDA DE ULTRAPASSAGEM FORA DE PONTA KW
24,882 35,65098 887,07 39,83 887,07 18% 159,67 27,63307
CONSUMO ATIVO PONTA TE KWH
732,430 0,37123 271,90 12,21 271,90 18% 48,94 0,28774
CONSUMO ATIVO PONTA TUSD KWH
732,430 0,84531 619,13 27,80 619,13 18% 111,44 0,65520
CONSUMO ATIVO FORA DE PONTA TE KWH
3.840,760 0,37123 1.425,81 64,02 1.425,81 18% 256,65 0,28774
CONSUMO ATIVO FORA DE PONTA TUSD KWH
3.840,760 0,17957 689,69 30,97 689,69 18% 124,14 0,13918
UFER PONTA INDU KWH
17,150 0,37123 6,37 0,29 6,37 18% 1,15 0,28774
UFER FORA DE PONTA INDU KWH
28,332 0,37123 10,52 0,47 10,52 18% 1,89 0,28774
UFER MADRUGADA CAP KWH
7,996 0,37123 2,97 0,13 2,97 18% 0,53 0,28774
UFDR FORA DE PONTA KW
11,800 17,82549 210,34 9,44 210,34 18% 37,86 13,81654
DIC 02/2026
-32,00 0,00 0,00 0% 0,00
TOTAL A PAGAR 11.521,40
MEMORIA DO MEDIDOR - LEITURA TECNICA, NAO FATURAVEL
0000000 DEMANDA PONTA 100 200 0,10000 115,443
0000000 DEMANDA F PONTA INDU 100 200 0,10000 198,882
DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA
SEM COBRANCA DE DEMANDA OCIOSA NESTE MES
SEM OCORRENCIA FATURADA DE COSIP NESTE MES
FIM DO QUADRO; AUSENCIA ATESTADA SOMENTE PELOS AVISOS EXPLICITOS ACIMA
```

### Alvos e classificação esperada

| ID de linha | Rótulo literal | Tipo | Natureza | Posto | Componente |
|---|---|---|---|---|---|
| reference:p1:l10 | DEMANDA PONTA KW | measured_demand | not_applicable | peak | demand |
| reference:p1:l12 | DEMANDA DE ULTRAPASSAGEM PONTA KW | demand_overrun | not_applicable | peak | demand |
| reference:p1:l14 | DEMANDA FORA DE PONTA KW | measured_demand | not_applicable | off_peak | demand |
| reference:p1:l16 | DEMANDA DE ULTRAPASSAGEM FORA DE PONTA KW | demand_overrun | not_applicable | off_peak | demand |
| reference:p1:l18 | CONSUMO ATIVO PONTA TE KWH | active_consumption | not_applicable | peak | energy_te |
| reference:p1:l20 | CONSUMO ATIVO PONTA TUSD KWH | active_consumption | not_applicable | peak | energy_tusd |
| reference:p1:l22 | CONSUMO ATIVO FORA DE PONTA TE KWH | active_consumption | not_applicable | off_peak | energy_te |
| reference:p1:l24 | CONSUMO ATIVO FORA DE PONTA TUSD KWH | active_consumption | not_applicable | off_peak | energy_tusd |
| reference:p1:l26 | UFER PONTA INDU KWH | reactive_energy_excess | inductive | peak | energy_te |
| reference:p1:l28 | UFER FORA DE PONTA INDU KWH | reactive_energy_excess | inductive | off_peak | energy_te |
| reference:p1:l30 | UFER MADRUGADA CAP KWH | reactive_energy_excess | capacitive | late_night_weekend | energy_te |
| reference:p1:l32 | UFDR FORA DE PONTA KW | reactive_demand_excess | not_applicable | off_peak | demand |
| reference:p1:l34 | DIC 02/2026 | other_charge | not_applicable | not_applicable | other |
| reference:p1:l40 | DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA | technical_not_billable | not_applicable | not_applicable | not_applicable |

Conferências pendentes: integralidade visual; linhas/células e ordem; sinais/null/zeros; valores literais; rótulo e vínculo; DMCR fora da cobrança; ambiguidade e itens desconhecidos. Registrar correções em nova versão, sem editar os artefatos históricos.

## v11r2-family-02-case-03

SHA-256 do PDF: `dd005a55b8d832c2200af2c7c955b3099ef973821fff0615b7d526246908e75f`. Revisão independente: pendente.

### Transcrição candidata integral

```text
FATURA SINTETICA V11 - SEM VALOR FISCAL - SEM DADOS DE CLIENTES
Mes/Ano: 03/2026
Unidade Consumidora: 0096000002
Subgrupo: AS
Modalidade tarifaria: Horaria Verde
Demanda - KW 236,000
QUADRO DE FATURAMENTO COMPLETO
COLUNAS REGULARES: QTD PRECO VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA
LINHAS SEM QTD/PRECO: VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS
DEMANDA KW
186,440 22,47513 4.190,26 188,14 4.190,26 18% 754,25 17,42047
DEMANDA LEI ESTADUAL 16.886/18
913,37 50,01 913,37 0% 0,00
CONSUMO ATIVO PONTA TE KWH
768,447 0,37123 285,27 12,81 285,27 18% 51,35 0,28774
CONSUMO ATIVO PONTA TUSD KWH
768,447 0,84531 649,58 29,17 649,58 18% 116,92 0,65520
CONSUMO ATIVO FORA DE PONTA TE KWH
3.910,791 0,37123 1.451,80 65,19 1.451,80 18% 261,32 0,28774
CONSUMO ATIVO FORA DE PONTA TUSD KWH
3.910,791 0,17957 702,26 31,53 702,26 18% 126,41 0,13918
DIC 03/2026
-33,59 0,00 0,00 0% 0,00
TOTAL A PAGAR 8.158,95
MEMORIA DO MEDIDOR - LEITURA TECNICA, NAO FATURAVEL
0000000 DEMANDA PONTA 100 200 0,10000 136,101
0000000 DEMANDA F PONTA INDU 100 200 0,10000 186,440
DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA
SEM OCORRENCIA FATURADA DE UFER NESTE MES
SEM OCORRENCIA FATURADA DE UFDR NESTE MES
SEM OCORRENCIA FATURADA DE ULTRAPASSAGEM NESTE MES
SEM OCORRENCIA FATURADA DE COSIP NESTE MES
FIM DO QUADRO; AUSENCIA ATESTADA SOMENTE PELOS AVISOS EXPLICITOS ACIMA
```

### Alvos e classificação esperada

| ID de linha | Rótulo literal | Tipo | Natureza | Posto | Componente |
|---|---|---|---|---|---|
| reference:p1:l9 | DEMANDA KW | measured_demand | not_applicable | unique | demand |
| reference:p1:l11 | DEMANDA LEI ESTADUAL 16.886/18 | idle_demand | not_applicable | unique | demand |
| reference:p1:l13 | CONSUMO ATIVO PONTA TE KWH | active_consumption | not_applicable | peak | energy_te |
| reference:p1:l15 | CONSUMO ATIVO PONTA TUSD KWH | active_consumption | not_applicable | peak | energy_tusd |
| reference:p1:l17 | CONSUMO ATIVO FORA DE PONTA TE KWH | active_consumption | not_applicable | off_peak | energy_te |
| reference:p1:l19 | CONSUMO ATIVO FORA DE PONTA TUSD KWH | active_consumption | not_applicable | off_peak | energy_tusd |
| reference:p1:l21 | DIC 03/2026 | other_charge | not_applicable | not_applicable | other |
| reference:p1:l27 | DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA | technical_not_billable | not_applicable | not_applicable | not_applicable |

Conferências pendentes: integralidade visual; linhas/células e ordem; sinais/null/zeros; valores literais; rótulo e vínculo; DMCR fora da cobrança; ambiguidade e itens desconhecidos. Registrar correções em nova versão, sem editar os artefatos históricos.

