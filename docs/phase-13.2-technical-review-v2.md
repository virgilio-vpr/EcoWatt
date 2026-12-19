# Tarefa 13.2 — parecer técnico simples sobre a amostra v2

**Parecer: a amostra está adequada para uma comparação exploratória, com as limitações abaixo. Não encontrei correção obrigatória para esse uso. Você não precisa revisar JSON, CSV ou assinar a ficha técnica.** Ainda não houve nova comparação ou prova de melhora do Gemini.

Em 05/12/2026, o usuário autorizou mudar a abordagem para revisão técnica pelo agente e comparação exploratória: “sim pode seguir.” A pergunta aprovada separava expressamente essa mudança da ampliação de limites. [Registro da mudança](phase-13.2-exploratory-protocol-v2.json). A revisão é do mesmo agente que preparou a amostra; **não é revisão humana independente nem avaliação cega**. Essa exceção serve somente ao ensaio sintético exploratório e não dispensa evidência independente para homologar a arquitetura ou encerrar a 13.2.

## O que foi conferido

| Conferência | Resultado e alcance |
| --- | --- |
| Documentos | Inspeção visual dos 60 ativos: 48 legíveis e 12 negativos. PDFs renderizados localmente; PNG/JPEG inspecionados como imagens. |
| Cabeçalhos e totais | Conferidos nas imagens os 48 meses, unidades com zeros à esquerda, modalidades, subgrupos e totais; valores transcritos no parecer JSON coincidem com a referência. |
| Itens e impostos | Conferência visual de organização, rótulos críticos e ausências; aritmética decimal e equivalência das 594 linhas do CSV verificadas automaticamente. Isso não é transcrição manual independente de cada célula. |
| Demanda | Contratada, faturada e memória estão separadas. Casos de demanda exatamente igual ao contrato, exatamente 105% sem ultrapassagem e acima de 105% com ultrapassagem estão presentes. Verde mantém contrato/faturamento únicos e memória por posto. |
| Cobranças eventuais | UFER, DUR/UFDR, COSIP, créditos e ociosas sem quantidade/preço aparecem com evidência. Conferência de soma reativa por fonte nos 12 casos 07/08; DMCR excluído. |
| Negativos | As 12 razões esperadas estão visíveis: dados ausentes/ilegíveis, inconsistência numérica/tributária, conflito TE/TUSD, DMCR indevidamente somado, unidade MWh, instrução maliciosa com total ausente e truncamento. A rejeição pelos leitores/Gemini ainda não foi medida. |
| Integridade | Manifesto, referência, CSV, corpus e resultados anteriores preservados. O congelamento candidato anterior continua conferindo; nenhum certificado humano foi produzido. |

Evidência detalhada por documento: [revisão técnica](phase-13.2-technical-review-v2.json). [Verificação do novo escopo](phase-13.2-exploratory-readiness-v2.json) reproduzível por `PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_exploratory_gate.py`.

## O que esta amostra ainda não demonstra

As páginas são artificiais, limpas, com avisos explícitos e layouts de teste relacionados entre si. PDFs digitalizados são renderizações, sem ruído de uma digitalização física. Os preços e tributos são sintéticos; não representam tarifas ANEEL vigentes ou as relações comerciais entre Azul e Verde. A memória DMCR, as cobranças novas e os limites de demanda exercitam situações úteis, mas não cobrem toda a diversidade de faturas reais.

Há avisos repetidos de ausência e rodapés genéricos de ocorrências. São redundâncias de apresentação; não encontrei conflito que exija alterar os valores congelados. Para o ensaio, valem as linhas e avisos específicos. Nenhum padrão, prompt ou leitor foi ajustado usando saídas de avaliação; não houve extração comparativa nesta revisão. Os totais financeiros de uma futura comparação precisam ser medidos pelo motor existente, não inferidos deste parecer.

## Situação e próxima decisão

**90 testes locais aprovados**, incluindo quatro novos testes de isolamento do escopo exploratório. Após ampliar a conferência dos valores transcritos, os quatro testes específicos passaram novamente. API/frontend não foram reexecutados nesta entrega isolada. Não há aprovação de arquitetura, implementação definitiva ou avanço à 13.3.

**Zero chamadas externas; livro preservado em 184**, com o mesmo SHA-256 `ac4e3dfdd4ce22fd35507107fb4a2f75ee753a367d544a2d5645a8b0291ee8c0`. Limites ativos **200 por provedor e 100 por braço**. A revisão técnica não autorizou a rodada externa ou a proposta 400/200.

A próxima decisão do usuário é se autoriza a rodada exploratória exclusivamente sintética no Gemini Free Tier, com elevação dos tetos acumulados para **400/provedor e 200/braço**, mantendo orçamento global de **US$ 20** e teto global de 600 entre provedores. A passada prevista usa até 180 solicitações, levando o acumulado a até **364** e a atribuição por braço a até **180**. A reserva restante do teto proposto também inclui preflight, falhas e repetições, sem retries ocultos ou fallback pago.

Se houver autorização explícita, a próxima entrega técnica será ligar o executor ao escopo exploratório, preparar o congelamento final e conferir modelo/quota/tier dentro da reserva antes de medir. Os relatórios deverão carregar `exploratory_only`, `reviewer_independent: false` e `blind_evaluation_claim_allowed: false`; a guarda humana original não será burlada com certificado fictício. Custo total permanece inconclusivo até a medição e a coleta dos recursos. **13.2 continua aberta.**
