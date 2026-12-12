# 13.2 — referência candidata e ensaio offline v23

Em 12/12/2026, continuado o planejamento após “Seguir o planejamento recomendado.”. Nenhuma API de modelo, metadado ou contagem chamada, nenhuma credencial carregada. A consulta de páginas públicas oficiais não usou o Gemini nem alterou o ledger. Versões anteriores, fontes e respostas rejeitadas permanecem preservadas.

## Entrega concreta

Referência candidata em `phase-13.2-comparative-reference-candidate-v23.json` e ficha legível em `phase-13.2-comparative-reference-worksheet-v23.md`, com os quatro hashes de ativos gen/dev, transcrição integral, IDs, alvos e categorias esperadas. Origem: o gerador sintético anterior, vinculado aos hashes textuais do manifesto v20. **Não independente, não revisada por humano e não aprovada para medição.** Não se consultou avaliação/negativos para ajustar comportamento, nem a resposta 568 para definir gabarito.

Denominadores candidatos:

| Documento | Linhas | Posições de token | Alvos semânticos |
|---|---:|---:|---:|
| Azul janeiro | 44 | 283 | 14 |
| Verde janeiro | 33 | 205 | 8 |
| Azul fevereiro digitalizado | 44 | 283 | 14 |
| Verde março híbrido | 33 | 205 | 8 |
| Total | 154 | 976 | 44 |

A tarefa de classificação candidata cobre as cobranças enumeradas e um sentinela DMCR técnico por documento. Cabeçalhos, contratada e demais leituras da memória permanecem contexto, sem categoria gerada nesta subtarefa. O denominador de 44 não representa todos os campos da fatura nem a precisão da extração integral. IDs referem-se à transcrição candidata com prefixo reference, que será entrada comum C/D; não são posições automaticamente comprovadas no PDF.

`phase-13.2-comparative-contracts-v23.json` adiciona `other` ao enum de componente para encargos/créditos DIC já existentes no domínio e define que apenas target_ids sejam classificados. O v21 não contemplava esse componente; preservado intacto, não seria suficiente para o candidato completo. Não houve mudança de RC, DTO, produção ou reabilitação de resposta anterior.

O construtor de entrada semântica transmite somente texto e target_ids, separando as categorias esperadas dos dados enviados. Os gabaritos permanecem no lado da pontuação. A referência para C/D contém números literais como contexto, mas a classificação não pode devolver números ou modificá-los.

## Métricas, ensaio e limite metodológico

`extraction_poc_comparative_packet_v23.py` implementa pontuação literal por linha/posição de token, construtor de payload candidato e ensaio de 16 células com respostas-oráculo locais. O ensaio alterna A/B/C/D e B/A/D/C por documento, valida os contratos e conserva denominadores. Todas as respostas mock exatas passam; tokens de provedor e latência ficam null, nunca estimativas fictícias. O ensaio não executa transporte HTTP, não comprova cabimento ou precisão e não compara efetivamente modelos/representações. Resultados em `phase-13.2-comparative-rehearsal-v23.json`.

**Token por posição não é célula visual.** A quebra de linhas dos leitores locais difere da transcrição do gerador, sobretudo no OCR; uma transcrição correta na ordem de seu extrator pode divergir da referência literal. Portanto esta métrica é diagnóstico auxiliar, não critério suficiente de leitura para a matriz externa. Antes de medir, é obrigatório revisar e vincular células/linhas visuais ou congelar uma convenção comum de transcrição, sem corrigir números a partir do gabarito. O pacote continua bloqueado para não confundir formatação com erro semântico. Não se alterou o reconciliador v21 para aceitar a fonte.

## Verificação oficial e envelope de custo

Páginas oficiais consultadas em 12/12/2026:

- [REST generateContent](https://ai.google.dev/api/generate-content): generationConfig.thinkingConfig.thinkingLevel com MINIMAL/HIGH. O payload novo explicita o nível, preserva maxOutputTokens=4000 e omite temperature/candidateCount. Contratos e cabimento no provedor ainda não testados.
- [Thinking](https://ai.google.dev/gemini-api/docs/thinking): 3.5 Flash-Lite documenta minimal padrão e níveis minimal/low/medium/high. Não se atribui ao histórico um nível efetivamente medido.
- [Ficha do modelo](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite): suporta texto e PDF; capacidade anunciada não é homologação em faturas.
- [Preços, seção Gemini 3.5 Flash-Lite Standard](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite): Free Tier para entrada/saída e referência paga de US$0,30/milhão de entrada e US$2,50/milhão de saída, incluindo thinking. Não é confirmação de tier/quota da conta nem autorização de gasto pago.

Pior caso de reserva equivalente **somente das 16 gerações** sob 12000/4000 tokens cada: 16 × (12000 × 0,30 + 4000 × 2,50) / 1000000 = **US$0,2176**, por aritmética decimal. Dentro do subteto candidato US$0,50; metadados/contagens, saldo local acumulado e demais custos continuam sujeitos à auditoria completa. Não alterar a reserva histórica US$4,6648 retroativamente usando uma cotação nova. Raciocínio high pode consumir o limite de saída; a documentação não garante que esta matriz caiba. Truncamento exige interrupção, sem ampliar tokens ou retry implícito.

O envelope continua 33 solicitações e máximos conservadores 601 globais/provedor, 334 integral e 263 adaptativo, sob 755/389/US$20. Ledger568 e autorizações anteriores consumidas. Nenhuma liberação externa foi emitida.

## Próximo gate

A ficha agora torna concreta a revisão pendente: conferir a transcrição e as categorias por origem visual; formalizar independência/limitações e convenção de leitura; depois completar executor com transporte simulado, interrupções e telemetria, auditoria integral do orçamento, congelamento e autorização específica de rede. O ensaio de pontuação v23 não equivale a esse executor transacional. Troca de modelo e Document AI não estão liberados; 13.2 permanece aberta, sem homologação ou13.3.

Validação final: **477 testes docs aprovados (464 anteriores + 13 novos)**. 765 arquivos da baseline desta retomada conferidos por hash antes da atualização documental; 51 não rastreados preexistentes preservados. Ledger SHA-256 ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58 intacto. Produção, guardas e RC/D1–D24 preservados.
