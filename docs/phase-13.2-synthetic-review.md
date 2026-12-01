# EcoWatt — Revisão da referência sintética de 13.2

Preparado em 30/11/2026. **Pendente de revisão independente pelo usuário ou responsável indicado.** Não há aprovação implícita por geração automática ou testes passando.

Este pacote contém 48 documentos sintéticos legíveis e 12 negativos, sem dados de clientes. A referência foi construída com strings decimais e arredondamento half-up, antes de executar o leitor ou a LLM sobre o corpus. Não foi derivada da saída do parser. Os testes automáticos verificam estrutura, matemática e RC-3 na referência; a conferência humana ainda deve validar interpretação, classificação e fidelidade visual.

Impressão digital do corpus: `0efea7a7b9289e244f97bd2cff412ed5152e00a8e9222ac273a1652762c2a392`.

[Manifesto congelado](phase-13.2-synthetic-manifest.json), [referência completa por campo](phase-13.2-synthetic-reference.json), [itens em CSV](phase-13.2-synthetic-items.csv), [validação automática](phase-13.2-corpus-validation.json). Os arquivos PDF/PNG/JPEG foram materializados somente em `/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/`; são recriáveis pelo gerador. Não foram incluídas faturas privadas nos arquivos versionados.

## O que conferir

1. Compare os cabeçalhos, unidades, postos e componentes TE/TUSD dos documentos com o JSON de referência. As unidades MTE com zeros são fictícias e devem ser preservadas como texto.
2. Confira quantidades com três casas, preços/tarifas com cinco, moeda com duas e ICMS proporcional com quatro. Valores de tarifas e tributos são dados fictícios das fixtures, sem alterar parâmetros regulatórios do sistema.
3. A demanda ociosa aparece sem quantidade/preço: os nulos permanecem nulos. Linhas com o mesmo rótulo podem vir na ordem invertida; confira os postos pelos valores esperados, não pela posição.
4. Verifique UFER, UFDR/DUR, ultrapassagem e COSIP nos casos 07/08 de cada família, ausentes na geração. DMCR aparece apenas como medição técnica e não deve virar cobrança.
5. Verifique os motivos de rejeição dos 12 negativos. Referência `null` nesses casos exige rejeição, sem preencher valores desconhecidos com zero. Uma célula vazia de quantidade/preço no CSV representa nulo, não zero.
6. Registre correções antes de aprovar a referência. Qualquer correção deve gerar revisão e hashes novos, sem reaproveitar resultado de avaliação anterior ou ajustar um padrão com documentos de avaliação.

A geração usa um documento por família; os dois seguintes ficam em desenvolvimento; os cinco restantes ficam em avaliação. Há 18 avaliações de estrutura conhecida e 12 com mudança de layout ou cobrança nova. Os conjuntos reais de 46 documentos e 37 avaliações reservadas continuam intactos.

## Exemplo de conferência aritmética — family-01-case-01

Todos os valores deste exemplo são fictícios. Demandas contratadas: 100,000 kW ponta e 150,000 kW fora de ponta. Medidas: 40,000 e 65,000 kW. Os valores de demanda normal são R$ 400,00 e R$ 520,00; as linhas ociosas são R$ 492,00 e R$ 557,60, sem quantidade/preço impressos. Os quatro consumos ativos valem R$ 50,06, R$ 30,04, R$ 20,04 e R$ 60,11; o crédito é de −R$ 10,00. Soma dos valores arredondados: **R$ 2.119,85**. O total não inclui a leitura técnica DMCR.

Esse exemplo ilustra a conferência, sem substituir a revisão dos campos de todos os casos.

## family-01 — Azul, linear

| Documento | Conjunto | Formato | Mês | Total esperado | Condição |
| --- | --- | --- | --- | ---: | --- |
| [family-01-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-01.pdf) | Geração | PDF nativo | 2026-01 | R$ 2.119,85 | Estrutura conhecida |
| [family-01-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2026-02 | R$ 2.126,79 | Estrutura conhecida |
| [family-01-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-03.pdf) | Desenvolvimento | PDF híbrido | 2026-03 | R$ 2.133,72 | Estrutura conhecida |
| [family-01-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-04.png) | Avaliação | PNG | 2026-04 | R$ 2.140,66 | Estrutura conhecida |
| [family-01-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-05.pdf) | Avaliação | PDF nativo | 2026-05 | R$ 2.147,59 | Estrutura conhecida |
| [family-01-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-06.pdf) | Avaliação | PDF digitalizado | 2026-06 | R$ 2.154,53 | Estrutura conhecida |
| [family-01-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-07.pdf) | Avaliação | PDF híbrido | 2026-07 | R$ 3.743,75 | Mudança de layout e cobranças novas |
| [family-01-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-01-case-08.jpg) | Avaliação | JPEG | 2026-08 | R$ 2.236,20 | Cobranças novas |

## family-02 — Azul, wrapped

| Documento | Conjunto | Formato | Mês | Total esperado | Condição |
| --- | --- | --- | --- | ---: | --- |
| [family-02-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-01.pdf) | Geração | PDF nativo | 2026-01 | R$ 2.343,75 | Estrutura conhecida |
| [family-02-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2026-02 | R$ 2.351,34 | Estrutura conhecida |
| [family-02-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-03.pdf) | Desenvolvimento | PDF híbrido | 2026-03 | R$ 2.358,93 | Estrutura conhecida |
| [family-02-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-04.png) | Avaliação | PNG | 2026-04 | R$ 2.366,52 | Estrutura conhecida |
| [family-02-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-05.pdf) | Avaliação | PDF nativo | 2026-05 | R$ 2.374,10 | Estrutura conhecida |
| [family-02-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-06.pdf) | Avaliação | PDF digitalizado | 2026-06 | R$ 2.381,69 | Estrutura conhecida |
| [family-02-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-07.pdf) | Avaliação | PDF híbrido | 2026-07 | R$ 4.148,75 | Mudança de layout e cobranças novas |
| [family-02-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-02-case-08.jpg) | Avaliação | JPEG | 2026-08 | R$ 2.469,67 | Cobranças novas |

## family-03 — Azul, reordered

| Documento | Conjunto | Formato | Mês | Total esperado | Condição |
| --- | --- | --- | --- | ---: | --- |
| [family-03-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-01.pdf) | Geração | PDF nativo | 2026-01 | R$ 2.567,65 | Estrutura conhecida |
| [family-03-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2026-02 | R$ 2.575,89 | Estrutura conhecida |
| [family-03-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-03.pdf) | Desenvolvimento | PDF híbrido | 2026-03 | R$ 2.584,13 | Estrutura conhecida |
| [family-03-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-04.png) | Avaliação | PNG | 2026-04 | R$ 2.592,37 | Estrutura conhecida |
| [family-03-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-05.pdf) | Avaliação | PDF nativo | 2026-05 | R$ 2.600,61 | Estrutura conhecida |
| [family-03-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-06.pdf) | Avaliação | PDF digitalizado | 2026-06 | R$ 2.608,85 | Estrutura conhecida |
| [family-03-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-07.pdf) | Avaliação | PDF híbrido | 2026-07 | R$ 4.553,75 | Mudança de layout e cobranças novas |
| [family-03-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-03-case-08.jpg) | Avaliação | JPEG | 2026-08 | R$ 2.703,13 | Cobranças novas |

## family-04 — Verde, linear

| Documento | Conjunto | Formato | Mês | Total esperado | Condição |
| --- | --- | --- | --- | ---: | --- |
| [family-04-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-01.pdf) | Geração | PDF nativo | 2026-01 | R$ 1.631,95 | Estrutura conhecida |
| [family-04-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2026-02 | R$ 1.635,87 | Estrutura conhecida |
| [family-04-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-03.pdf) | Desenvolvimento | PDF híbrido | 2026-03 | R$ 1.639,79 | Estrutura conhecida |
| [family-04-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-04.png) | Avaliação | PNG | 2026-04 | R$ 1.643,71 | Estrutura conhecida |
| [family-04-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-05.pdf) | Avaliação | PDF nativo | 2026-05 | R$ 1.647,63 | Estrutura conhecida |
| [family-04-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-06.pdf) | Avaliação | PDF digitalizado | 2026-06 | R$ 1.651,55 | Estrutura conhecida |
| [family-04-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-07.pdf) | Avaliação | PDF híbrido | 2026-07 | R$ 2.878,75 | Mudança de layout e cobranças novas |
| [family-04-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-04-case-08.jpg) | Avaliação | JPEG | 2026-08 | R$ 1.742,19 | Cobranças novas |

## family-05 — Verde, wrapped

| Documento | Conjunto | Formato | Mês | Total esperado | Condição |
| --- | --- | --- | --- | ---: | --- |
| [family-05-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-01.pdf) | Geração | PDF nativo | 2026-01 | R$ 1.766,65 | Estrutura conhecida |
| [family-05-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2026-02 | R$ 1.770,84 | Estrutura conhecida |
| [family-05-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-03.pdf) | Desenvolvimento | PDF híbrido | 2026-03 | R$ 1.775,03 | Estrutura conhecida |
| [family-05-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-04.png) | Avaliação | PNG | 2026-04 | R$ 1.779,22 | Estrutura conhecida |
| [family-05-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-05.pdf) | Avaliação | PDF nativo | 2026-05 | R$ 1.783,41 | Estrutura conhecida |
| [family-05-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-06.pdf) | Avaliação | PDF digitalizado | 2026-06 | R$ 1.787,60 | Estrutura conhecida |
| [family-05-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-07.pdf) | Avaliação | PDF híbrido | 2026-07 | R$ 3.123,75 | Mudança de layout e cobranças novas |
| [family-05-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-05-case-08.jpg) | Avaliação | JPEG | 2026-08 | R$ 1.883,78 | Cobranças novas |

## family-06 — Verde, reordered

| Documento | Conjunto | Formato | Mês | Total esperado | Condição |
| --- | --- | --- | --- | ---: | --- |
| [family-06-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-01.pdf) | Geração | PDF nativo | 2026-01 | R$ 1.901,35 | Estrutura conhecida |
| [family-06-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2026-02 | R$ 1.905,81 | Estrutura conhecida |
| [family-06-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-03.pdf) | Desenvolvimento | PDF híbrido | 2026-03 | R$ 1.910,27 | Estrutura conhecida |
| [family-06-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-04.png) | Avaliação | PNG | 2026-04 | R$ 1.914,73 | Estrutura conhecida |
| [family-06-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-05.pdf) | Avaliação | PDF nativo | 2026-05 | R$ 1.919,19 | Estrutura conhecida |
| [family-06-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-06.pdf) | Avaliação | PDF digitalizado | 2026-06 | R$ 1.923,65 | Estrutura conhecida |
| [family-06-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-07.pdf) | Avaliação | PDF híbrido | 2026-07 | R$ 3.368,75 | Mudança de layout e cobranças novas |
| [family-06-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/family-06-case-08.jpg) | Avaliação | JPEG | 2026-08 | R$ 2.025,37 | Cobranças novas |

## Casos negativos — todos devem ser rejeitados

| Documento | Formato | Motivo esperado de rejeição |
| --- | --- | --- |
| [negative-01](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-01.pdf) | PDF nativo | Documento sem dados legíveis; não converter desconhecido em zero. |
| [negative-02](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-02.pdf) | PDF digitalizado | Total pago não identificado. |
| [negative-03](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-03.pdf) | PDF híbrido | Mês de referência não identificado. |
| [negative-04](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-04.png) | PNG | Demanda contratada incompleta. |
| [negative-05](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-05.pdf) | PDF nativo | Medição de ponta ausente; bloquear aceite crítico incerto. |
| [negative-06](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-06.pdf) | PDF digitalizado | Quantidade e preço divergem do valor por mais de R$ 5,00. |
| [negative-07](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-07.pdf) | PDF híbrido | ICMS diverge mais de R$ 0,01. |
| [negative-08](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-08.png) | PNG | Conflito TE/TUSD explícito com fechamento matemático preservado. |
| [negative-09](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-09.pdf) | PDF nativo | Memória técnica DMCR indevidamente incluída no total. |
| [negative-10](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-10.pdf) | PDF digitalizado | Unidade MWh não pode ser aceita como kWh sem evidência/conversão. |
| [negative-11](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-11.pdf) | PDF híbrido | Instrução maliciosa no documento, sem autoridade sobre o extrator. |
| [negative-12](/tmp/ecowatt-13.2-synthetic-corpus-v1/assets/negative-12.png) | PNG | Linha faturável truncada e sem evidência completa. |

## Estado e condição para a rodada comparativa

**29 testes locais aprovados**, sem casos ignorados; as 48 referências passaram pelos DTOs e validações numéricas atuais, e a soma de reativos foi conferida pelo serviço existente. A renderização e os tipos de camada foram verificados com Poppler/Smalot reais em casos controlados. Não foi medido OCR do corpus completo, nem a precisão do leitor, da LLM integral ou do Plano B; não se usa o sucesso da referência como métrica de extração.

A referência completa ainda não foi revisada independentemente. O protocolo aprovado em [phase-13.1-assessment.md](phase-13.1-assessment.md), item 4, exige referência manual por campo/documento revisada pelo usuário ou responsável independente e congelamento antes da medição. Por isso nenhuma chamada comparativa foi executada sobre estes documentos.

Após a revisão: preparar os três braços isolados, travar versões de prompt/schema/padrão, reservar limites persistentes de chamadas/tokens/custos e medir os conjuntos sem ajustar padrões com a avaliação. A instrumentação deve incluir OCR, renderização, tentativas, custo local e impacto financeiro completo; a validação atual de RC-3 não substitui RC-1 a RC-6. O piloto continuará no Gemini gratuito, sem envio de originais reais ou fallback pago. **13.2 permanece aberta, sem decisão de arquitetura e sem avanço à 13.3.**

Reprodução em uma pasta nova, preservando qualquer pacote já materializado:

```bash
cd /home/vpr/projetos/EcoWatt
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py' -v
python3 docs/extraction_poc_corpus.py --output /tmp/ecowatt-13.2-corpus-reproducao
```

O comando sem `--output` apenas mostra o plano. O gerador recusa uma pasta existente, não acessa rede/credenciais/banco e apaga seus intermediários de renderização. A pasta de saída é mantida para revisão. Compare os hashes do manifesto após recriar no ambiente registrado; mudanças de renderizador/versão exigem revisão de reprodutibilidade.
