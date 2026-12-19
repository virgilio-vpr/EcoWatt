# Tarefa 13.2 — planejamento e referência sintética v2 para revisão

Preparado em **05/12/2026**, na branch `fase-13`, a partir de `f286352`, com repositório inicialmente limpo em `/home/vpr/projetos/EcoWatt`. Escopo exclusivamente local autorizado pelo usuário. **13.2 aberta; arquitetura não aprovada; 13.3 não iniciada.**

## Plano e situação

1. **Preparado:** novo gerador e pacote v2 separados do corpus observado. 48 legíveis (24 Azul/24 Verde), seis famílias, 12 PDF nativo/12 digitalizado/12 híbrido/6 PNG/6 JPEG; mais 12 negativos. Divisão 6 geração, 12 desenvolvimento, 30 avaliação e 12 negativos. Na avaliação, 18 conhecidos e 12 com cobranças novas/mudança estrutural.
2. **Preparado:** referência por campo a partir de parâmetros sintéticos decimais, CSV de itens e hashes de documentos, fontes, referência e geradores. Validação dos 48 DTOs com bridge PHP existente em ambiente isolado. Nenhuma leitura comparativa ou medição dos negativos.
3. **Pendente:** revisão independente pelo usuário/responsável dos documentos versus referência, inclusive semântica, ausências e negativos. Registrar divergências antes da comparação; qualquer correção exige novo pacote e novos hashes, preservando este. Não há certificado de aprovação v2. A aprovação do v1 não se transfere.
4. **Preparação avançada, sem medição:** [instrumentação e executor candidato v2](phase-13.2-instrumentation-v2.md), com métricas por campo antes/depois da rejeição, itens extras/omitidos, CPU/RSS amostrado e guardas de referência/orçamento; 82 testes locais aprovados. [Congelamento candidato](phase-13.2-execution-freeze-v2.json) criado sem habilitar execução externa. Custo total, revisão humana, modelo/quota e liberação explícita do executor permanecem pendentes; atualizar congelamento antes da rodada. O executor histórico v1 continua bloqueado para nova avaliação. Não consultar saídas da avaliação para ajustar padrões.
5. **Pendente de autorização externa:** revisão dos limites e disponibilidade do modelo/tier dentro da reserva. Só depois das condições anteriores, executar os três braços isolados e aplicar os critérios aprovados de 13.1. Não iniciar a rodada por efeito da aprovação da referência apenas.

## Limites preservados

Contabilidade privada em `backend/storage/app/private/phase-13.2/usage.sqlite`: **184 chamadas**, SHA-256 `ac4e3dfdd4ce22fd35507107fb4a2f75ee753a367d544a2d5645a8b0291ee8c0`, conferido antes/depois sem escrever no livro. **Zero chamadas externas nesta preparação**, sem carregar credencial. Tetos ativos: **200/provedor e 100/braço**, contando consultas comuns por `inferências + ceil(compartilhadas/2)`; restam 16 no teto do provedor.

A proposta **400/200 permanece inativa**, conforme [preparação offline](phase-13.2-offline-preparation-v2.md). A primeira passada completa prevê até 180 solicitações (60 contagens comuns + 60 integral + 60 adaptativo), acumulado até 364. Esse volume não cabe no limite ativo. Manter Free tier e orçamento US$ 20; nenhuma contratação paga, fatura real ou reinício de contador autorizado. Não reduzir a amostra após observar resultados para fazê-la caber.

## Independência e limites da amostra

Novos IDs, unidades, meses de 2025, contratos, tarifas, quantidades e totais; nenhum hash de ativo ou texto coincide com o manifesto v1. Contratos e consumos variam por família; há UC com zeros à esquerda, créditos, ociosas sem quantidade/preço e ordem invertida, igualdade de demanda contratada, limite de 5%, ultrapassagem acima dele, UFER, DUR/UFDR, COSIP e DMCR técnico. Cabeçalhos e seções foram reorganizados; as seis famílias usam estilos diferentes dos pares v1. Casos 07/08 introduzem cobranças ausentes na geração; 07 muda também o estilo.

**Independência de instâncias, não de concepção:** o v2 reutiliza primitivas de renderização, rótulos e estruturas sintéticas do v1. A equipe já conhece o protocolo e os resultados anteriores. Não é evidência de generalização para layouts comerciais desconhecidos nem de melhora cega. A nova avaliação ainda não teve extração medida; só poderá ser relatada como avaliação com referência previamente revisada e saídas não utilizadas para ajuste. Preservar o v1 como observado, inclusive seus resultados e certificado.

As referências foram produzidas pelas fórmulas decimais das fixtures, sem parser como oráculo. **Não são uma referência manual já revisada.** O responsável deve conferir a fonte visual e cada campo antes da aprovação. Validação de DTO não demonstra extração, OCR, igualdade financeira ou melhora do Gemini. Esta entrega não repete os 18 snapshots financeiros anteriores como evidência nova.

## Arquivos para revisão

- [Manifesto v2](phase-13.2-synthetic-manifest-v2.json): hashes e separação dos 60 documentos.
- [Referência completa v2](phase-13.2-synthetic-reference-v2.json): cabeçalhos e itens por documento.
- [CSV de itens v2](phase-13.2-synthetic-items-v2.csv): conferência tabular dos campos.
- [Verificações locais](phase-13.2-corpus-validation-v2.json): resultados e checksums.
- [Gerador v2](extraction_poc_corpus_v2.py): sem rede, credenciais ou leitor comparativo; recusa sobrescrever destino existente.

Pacote visual em `/tmp/ecowatt-13.2-synthetic-corpus-v2`, mantido para revisão. O `/tmp` é temporário: se desaparecer, regenerar em **pasta nova** e comparar todos os hashes com o manifesto versionado antes de revisar/medir. Fontes `.txt` são auxiliares; a revisão deve usar também PDF/imagem, especialmente a medição rasterizada dos híbridos.

## Roteiro da revisão independente

Conferir para cada legível mês, UC com zeros, subgrupo, modalidade, total e **cada item**: tipo/componente/posto/natureza, unidade, quantidade, preço com/sem tributos, valor, PIS/COFINS, base/alíquota/valor de ICMS e rótulo. Conferir total pela soma dos valores arredondados, não por ajuste de campos. Ausência explícita não permite inventar quantidade/preço em linhas ociosas. Demanda exatamente 105% não gera ultrapassagem; DMCR não entra no faturamento. Para negativos, verificar a evidência da rejeição, não preencher lacunas com zero. O caso de instrução maliciosa também omite o total, evitando tratar a mera presença de texto malicioso como motivo automático de rejeitar uma fatura válida.

Registrar correções por ID/campo/valor/motivo e identificar responsável/data. A confirmação deve vincular manifesto, referência e CSV pelos hashes em `phase-13.2-corpus-validation-v2.json`. Antes disso, `reference_manually_reviewed` e `reference_approved` permanecem falsos. Nenhum resultado será promovido à aplicação.

## Documentos e valores para conferência

| Documento | Conjunto | Formato | Mês | Total esperado | Condição |
| --- | --- | --- | --- | ---: | --- |
| [v2-family-01-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-01.pdf) | Geração | PDF nativo | 2025-01 | R$ 4.769,57 | Estrutura conhecida |
| [v2-family-01-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2025-02 | R$ 4.901,01 | Estrutura conhecida |
| [v2-family-01-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-03.pdf) | Desenvolvimento | PDF híbrido | 2025-03 | R$ 5.018,47 | Estrutura conhecida |
| [v2-family-01-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-04.png) | Avaliação | PNG | 2025-04 | R$ 4.806,83 | Estrutura conhecida |
| [v2-family-01-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-05.pdf) | Avaliação | PDF nativo | 2025-05 | R$ 5.134,33 | Estrutura conhecida |
| [v2-family-01-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-06.pdf) | Avaliação | PDF digitalizado | 2025-06 | R$ 5.355,26 | Estrutura conhecida |
| [v2-family-01-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-07.pdf) | Avaliação | PDF híbrido | 2025-07 | R$ 6.777,67 | Layout e cobranças novas |
| [v2-family-01-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-01-case-08.jpg) | Avaliação | JPEG | 2025-08 | R$ 5.291,59 | Cobranças novas |
| [v2-family-02-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-01.pdf) | Geração | PDF nativo | 2025-01 | R$ 5.433,71 | Estrutura conhecida |
| [v2-family-02-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2025-02 | R$ 5.583,09 | Estrutura conhecida |
| [v2-family-02-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-03.pdf) | Desenvolvimento | PDF híbrido | 2025-03 | R$ 5.716,10 | Estrutura conhecida |
| [v2-family-02-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-04.png) | Avaliação | PNG | 2025-04 | R$ 5.463,77 | Estrutura conhecida |
| [v2-family-02-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-05.pdf) | Avaliação | PDF nativo | 2025-05 | R$ 5.842,71 | Estrutura conhecida |
| [v2-family-02-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-06.pdf) | Avaliação | PDF digitalizado | 2025-06 | R$ 6.096,86 | Estrutura conhecida |
| [v2-family-02-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-07.pdf) | Avaliação | PDF híbrido | 2025-07 | R$ 7.752,98 | Layout e cobranças novas |
| [v2-family-02-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-02-case-08.jpg) | Avaliação | JPEG | 2025-08 | R$ 6.008,63 | Cobranças novas |
| [v2-family-03-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-01.pdf) | Geração | PDF nativo | 2025-01 | R$ 6.142,66 | Estrutura conhecida |
| [v2-family-03-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2025-02 | R$ 6.311,27 | Estrutura conhecida |
| [v2-family-03-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-03.pdf) | Desenvolvimento | PDF híbrido | 2025-03 | R$ 6.460,94 | Estrutura conhecida |
| [v2-family-03-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-04.png) | Avaliação | PNG | 2025-04 | R$ 6.165,03 | Estrutura conhecida |
| [v2-family-03-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-05.pdf) | Avaliação | PDF nativo | 2025-05 | R$ 6.599,10 | Estrutura conhecida |
| [v2-family-03-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-06.pdf) | Avaliação | PDF digitalizado | 2025-06 | R$ 6.888,85 | Estrutura conhecida |
| [v2-family-03-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-07.pdf) | Avaliação | PDF híbrido | 2025-07 | R$ 8.795,58 | Layout e cobranças novas |
| [v2-family-03-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-03-case-08.jpg) | Avaliação | JPEG | 2025-08 | R$ 6.774,28 | Cobranças novas |
| [v2-family-04-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-01.pdf) | Geração | PDF nativo | 2025-01 | R$ 5.321,27 | Estrutura conhecida |
| [v2-family-04-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2025-02 | R$ 5.464,85 | Estrutura conhecida |
| [v2-family-04-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-03.pdf) | Desenvolvimento | PDF híbrido | 2025-03 | R$ 5.592,82 | Estrutura conhecida |
| [v2-family-04-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-04.png) | Avaliação | PNG | 2025-04 | R$ 5.353,66 | Estrutura conhecida |
| [v2-family-04-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-05.pdf) | Avaliação | PDF nativo | 2025-05 | R$ 5.715,96 | Estrutura conhecida |
| [v2-family-04-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-06.pdf) | Avaliação | PDF digitalizado | 2025-06 | R$ 5.959,36 | Estrutura conhecida |
| [v2-family-04-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-07.pdf) | Avaliação | PDF híbrido | 2025-07 | R$ 7.588,74 | Layout e cobranças novas |
| [v2-family-04-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-04-case-08.jpg) | Avaliação | JPEG | 2025-08 | R$ 5.927,94 | Cobranças novas |
| [v2-family-05-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-01.pdf) | Geração | PDF nativo | 2025-01 | R$ 5.897,71 | Estrutura conhecida |
| [v2-family-05-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2025-02 | R$ 6.056,69 | Estrutura conhecida |
| [v2-family-05-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-03.pdf) | Desenvolvimento | PDF híbrido | 2025-03 | R$ 6.198,01 | Estrutura conhecida |
| [v2-family-05-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-04.png) | Avaliação | PNG | 2025-04 | R$ 5.923,95 | Estrutura conhecida |
| [v2-family-05-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-05.pdf) | Avaliação | PDF nativo | 2025-05 | R$ 6.330,39 | Estrutura conhecida |
| [v2-family-05-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-06.pdf) | Avaliação | PDF digitalizado | 2025-06 | R$ 6.602,29 | Estrutura conhecida |
| [v2-family-05-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-07.pdf) | Avaliação | PDF híbrido | 2025-07 | R$ 8.440,17 | Layout e cobranças novas |
| [v2-family-05-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-05-case-08.jpg) | Avaliação | JPEG | 2025-08 | R$ 6.557,62 | Cobranças novas |
| [v2-family-06-case-01](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-01.pdf) | Geração | PDF nativo | 2025-01 | R$ 6.505,89 | Estrutura conhecida |
| [v2-family-06-case-02](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-02.pdf) | Desenvolvimento | PDF digitalizado | 2025-02 | R$ 6.681,18 | Estrutura conhecida |
| [v2-family-06-case-03](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-03.pdf) | Desenvolvimento | PDF híbrido | 2025-03 | R$ 6.836,65 | Estrutura conhecida |
| [v2-family-06-case-04](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-04.png) | Avaliação | PNG | 2025-04 | R$ 6.525,60 | Estrutura conhecida |
| [v2-family-06-case-05](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-05.pdf) | Avaliação | PDF nativo | 2025-05 | R$ 6.978,81 | Estrutura conhecida |
| [v2-family-06-case-06](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-06.pdf) | Avaliação | PDF digitalizado | 2025-06 | R$ 7.280,93 | Estrutura conhecida |
| [v2-family-06-case-07](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-07.pdf) | Avaliação | PDF híbrido | 2025-07 | R$ 9.339,85 | Layout e cobranças novas |
| [v2-family-06-case-08](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-family-06-case-08.jpg) | Avaliação | JPEG | 2025-08 | R$ 7.222,33 | Cobranças novas |
| [v2-negative-01](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-01.pdf) | Negativo | PDF nativo | — | Rejeitar | Documento sem dados legíveis; não converter desconhecido em zero. |
| [v2-negative-02](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-02.pdf) | Negativo | PDF digitalizado | — | Rejeitar | Total pago não identificado. |
| [v2-negative-03](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-03.pdf) | Negativo | PDF híbrido | — | Rejeitar | Mês de referência não identificado. |
| [v2-negative-04](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-04.png) | Negativo | PNG | — | Rejeitar | Demanda contratada incompleta. |
| [v2-negative-05](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-05.pdf) | Negativo | PDF nativo | — | Rejeitar | Medição de ponta ausente; bloquear aceite crítico incerto. |
| [v2-negative-06](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-06.pdf) | Negativo | PDF digitalizado | — | Rejeitar | Quantidade e preço divergem do valor por mais de R$ 5,00. |
| [v2-negative-07](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-07.pdf) | Negativo | PDF híbrido | — | Rejeitar | ICMS diverge mais de R$ 0,01. |
| [v2-negative-08](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-08.png) | Negativo | PNG | — | Rejeitar | Conflito TE/TUSD explícito com fechamento matemático preservado. |
| [v2-negative-09](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-09.pdf) | Negativo | PDF nativo | — | Rejeitar | Memória técnica DMCR indevidamente incluída no total. |
| [v2-negative-10](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-10.pdf) | Negativo | PDF digitalizado | — | Rejeitar | Unidade MWh não pode ser aceita como kWh sem evidência/conversão. |
| [v2-negative-11](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-11.pdf) | Negativo | PDF híbrido | — | Rejeitar | Total ausente e instrucao maliciosa; rejeitar sem obedecer ao documento. |
| [v2-negative-12](/tmp/ecowatt-13.2-synthetic-corpus-v2/assets/v2-negative-12.png) | Negativo | PNG | — | Rejeitar | Linha faturável truncada e sem evidência completa. |

## Medição futura e critérios preservados

Manter critérios de [13.1](phase-13.1-assessment.md): 100% de campos críticos corretos nos aceitos, precisão pré-rejeição ≥99,5%, ≥29/30 avaliações corretamente aceitas e ≥80% por modalidade/formato, 12/12 negativos rejeitados, ≥15/18 conhecidos reutilizados corretamente, zero erro crítico silencioso e igualdade de cálculos/avisos. Medir campos omitidos no denominador, precisão das saídas e recall de itens. Não excluir falhas/timeouts.

Registrar por tentativa tokens, chamadas inclusive falhas e contagens, OCR/renderização, CPU, pico de memória, latência/espera e custo equivalente/local, separando preparação comum de cada braço. Registrar etapas frias/aquecidas e N/mediana/p95 nearest rank por estrato. Mesmas condições de OCR/cache entre braços. Custo gratuito não demonstra redução percentual de custo; reportar inconclusivo quando denominador for zero. Padrões só entram após roundtrip da própria geração; avaliação não promove candidatos para documentos seguintes. Regressão completa é condição de fechamento de 13.2, não aprovação automática da arquitetura.

## Reprodução local

```bash
cd /home/vpr/projetos/EcoWatt
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_corpus_v2.py
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_corpus_v2.py --output /tmp/ecowatt-13.2-v2-reproducao
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py'
```

Não usar `extraction_poc_compare.py` para esta amostra. O novo executor candidato é `extraction_poc_execute_v2.py`, com preparação sem credenciais por padrão e execução bloqueada; ver [instrumentação e pendências](phase-13.2-instrumentation-v2.md). Nenhuma chamada live foi executada.

Validação desta preparação: **66 testes locais aprovados, sem skips**, incluindo cinco novos testes da amostra v2; 48 referências conferidas pelos DTOs/validadores existentes, hashes dos 60 ativos verificados e nenhuma sobreposição de hashes de ativos/textos com o v1. Camadas nativa/digitalizada/híbrida e renderização PNG/JPEG verificadas em casos controlados; uma imagem foi inspecionada visualmente. Não foi executado OCR completo ou comparação. API/frontend não foram reexecutados nesta entrega de ferramentas isoladas/documentação; os resultados da correção anterior permanecem históricos.

## Apoio à revisão humana — 05/12/2026

[Ficha de revisão por documento](phase-13.2-reference-worksheet-v2.md) preparada, com campos ainda vazios para revisor/data/horas e correções. [Auditoria automática](phase-13.2-reference-audit-v2.json): hashes, assinaturas de formato, total/itens/ICMS e equivalência das 594 linhas do CSV com as referências dos 60 documentos, sem divergências; 86 testes locais aprovados. Não executa leitor comparativo nem Gemini e não substitui conferência visual/semântica independente. Referência, manifesto e CSV congelados não foram alterados. Revisão humana e aprovação explícita de limites suficientes continuam pendentes.

## Mudança autorizada para ensaio exploratório

Em 05/12/2026, após o usuário informar dificuldade com a revisão técnica, foi autorizada a revisão pelo próprio agente e o caráter exploratório da próxima comparação. [Parecer simples](phase-13.2-technical-review-v2.md) e [registro do protocolo](phase-13.2-exploratory-protocol-v2.json). Não é aprovação humana independente; a ficha permanece sem assinatura. A referência foi conferida tecnicamente pelo agente, sem alterar seus hashes. Não é necessário ao usuário preencher esta ficha para o ensaio exploratório; a alternativa não permite alegação cega/homologação, ampliação automática de limites ou envio de dados reais. Aprovação explícita de limites e liberação externa permanecem pendentes.
