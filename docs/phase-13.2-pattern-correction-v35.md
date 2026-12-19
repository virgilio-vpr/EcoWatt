# Correção offline e proposta específica v35 — 13.2

Em 12/12/2026, na branch `fase-13`, HEAD `22e3e1b94573de9cbf70b7c5ff536385ad327de3`. A autorização do usuário para aplicar correções foi usada somente para preparação e testes locais. Nenhuma autorização externa nova foi emitida ou inferida.

## Correções aplicadas

- Transporte isolado v35 preserva o corpo recebido antes de interpretar JSON ou decidir admissão: diretório privado 0700, arquivos exclusivos 0600, limite de 1 MiB + 1 byte para detectar excesso e SHA-256. Erros HTTP e JSON incompleto também são preservados. Eco da credencial é recusado antes da gravação; mensagens de exceção não são expostas. Nenhuma chave real foi lida nesta preparação.
- Quantidade de candidatos, `finishReason`, bloqueio, versão e uso ficam distinguíveis. Thinking ausente é desconhecido; o limite conservador inclui thinking usando os metadados disponíveis. Incompletude, bloqueio, JSON inválido, metadados insuficientes e excesso de tokens continuam recusados.
- Contagem fresca da **requisição completa**, incluindo prompt e schema. O mesmo hash vincula contagem e geração; não se reutiliza a contagem 578. Operações persistentes limitadas a uma contagem e uma geração, sem retry, retomada ou fallback externo.
- Pedido de JSON compacto, preservando todos os campos, itens e rótulos. É uma hipótese para reduzir formatação, motivada pelos 3.984 tokens do v33 diante do teto de 4.000; não prova a causa histórica nem garante saída suficiente. Tetos permanecem 12.000/4.000 tokens, 25 s/HTTP e 90 s/documento.
- Ligação ao `GroundedExperiment` v11 já existente, em vez do caminho antigo do piloto v33. A rotina existente de colunas aceita apenas grafias equivalentes (`BASE ICMS`/`BASE_ICMS`, `ALIQ ICMS`/`ALIQ_ICMS`), com mesma ordem e declarações únicas. Nenhuma linha numérica é corrigida. Guardas v5–v11, conflitos nativo/OCR, DTO/PHP e roundtrip permanecem exigidos. Nenhum arquivo antigo foi modificado para obter aceite.
- Resultado final é persistido também quando há recusa. O SHA do ledger é calculado após fechar SQLite, para incluir o checkpoint de WAL; o prefixo histórico é conferido separadamente. Ensaios com transporte injetado registram zero chamadas externas e nenhuma credencial real.

## Evidência local e limites

36 testes direcionados passaram, incluindo 16 novos. Resposta de geração construída por fixture explícita, com referências sintéticas de geração/desenvolvimento e padrão de regras v30 **somente no teste**: não é proposta nova do Gemini. O teste usa HTTP injetado, cópia temporária do ledger, PHP e PDFs/OCR reais dos dois documentos já selecionados. A geração passa por todas as guardas e reproduz a própria origem; o replay no desenvolvimento digitalizado também é exato, financeiramente igual e sem LLM. Recibos de fonte, técnica, identidade, faturamento, opcionais, geometria OCR e página são exigidos nos dois resultados.

O caminho antigo permanece recusando a assinatura com espaços na declaração OCR. A integração v35 passa pela rotina de equivalência já existente; isso é resultado novo de uma fixture local, não reabilitação da resposta histórica v33. O corpo v33 continua indisponível e sua causa exata não foi confirmada.

Falhas simuladas cobrem ausência/multiplicidade de candidatos, MAX_TOKENS, bloqueio, JSON quebrado, limite de corpo, HTTP 503 sem repetição, eco de credencial, contagem/geração divergentes, consumo persistente e bloqueio antes de chave/ledger real sem autorização própria. Preparação e CLI `--execute` foram verificadas; execução externa recusada por falta da autorização v35.

## Próxima execução proposta, ainda não autorizada

Plano congelado: `phase-13.2-pattern-pilot-plan-v35.json`. Código e dependências locais têm hashes; o plano inclui o hash exato da geração e os hashes dos dois ativos sintéticos.

| Item | Proposta |
|---|---|
| Modelo e tier | Gemini `gemini-3.5-flash-lite`, somente Free Tier |
| Documentos | geração `v11r2-family-01-case-01`; desenvolvimento local `v11r2-family-01-case-02` |
| Rede | até 2 chamadas: 1 contagem completa fresca + 1 geração conjunta de fatura/padrão |
| Reutilização | somente local, após fatura exata/financeiramente igual e padrão admitido por roundtrip |
| Interrupção | primeira falha operacional/contratual encerra; sem retry, fallback externo ou retomada |
| Ledger | início 580; máximo 582; prefixo histórico preservado |
| Atribuição máxima | integral 311; adaptativo 267; dentro dos tetos ativos 1.100/600 |
| Reserva equivalente adicional | até US$ 0,0136; acumulada até US$ 4,7600; não é gasto auditado |
| Orçamento | manter US$ 20 global, US$ 15 API, US$ 3 local e US$ 2 encargos; sem contratação paga |

Sucesso deste piloto exige geração exata, validação/roundtrip, igualdade financeira e reutilização exata no desenvolvimento sem LLM. Uma falha continua sendo falha; o plano não garante conclusão da 13.2. Nova autorização explícita vinculada a esse plano é necessária antes de carregar chave ou abrir o ledger real para escrita. Nenhum arquivo `authorization-v35` foi criado.

## Pendências de encerramento

Depois da medição autorizada, se houver candidato utilizável: congelar a variante que será avaliada, concluir revisão independente da referência/protocolo e preparar autorização própria da comparação completa. Não iniciar a comparação final com a autorização de piloto. Avaliação/negativos continuam fora dos ajustes. Somente critérios aprovados atendidos, métricas completas, auditoria de custo, regressão e decisão registrada permitem concluir a 13.2. Arquitetura permanece não homologada; 13.3 não foi iniciada.

Ledger real intacto: 580 solicitações, SHA `e563f66faad568b0791807ff6e574f72882a988f4d53183abb081c08c4d51487`. Todos os arquivos preexistentes, incluindo os 51 históricos e os artefatos v30/v31/v32/v33/v34, foram preservados. Produção, RC e D1–D24 não foram alterados.
