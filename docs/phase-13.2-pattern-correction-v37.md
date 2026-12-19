# Correção offline v37 — quantidade de demanda e DMCR

A variante experimental foi preparada em 12/12/2026, exclusivamente na 13.2, após autorização para continuar a correção offline. HEAD `22e3e1b94573de9cbf70b7c5ff536385ad327de3`, branch `fase-13`. Nenhuma chamada externa foi feita e nenhuma autorização consumida foi reutilizada.

## O que mudou

O piloto v36 retornou JSON completo, mas deixou `quantity` nula nas duas leituras por posto, criou um item para a nota DMCR e incluiu DMCR nas linhas do padrão. O candidato v37 liga ao fluxo o prompt explícito já existente da correção v3: leitura técnica é `metered_demand`, quantidade medida obrigatória, posto `peak`/`off_peak` inclusive em Verde, natureza `not_applicable`; a nota DMCR não se torna item, cobrança ou terceira leitura. Rótulos não carregam os números da leitura. O pedido de JSON compacto e o teto de saída de 4.000 tokens permanecem.

O schema experimental divide os itens em dois grupos. Quantidade é string decimal obrigatória para demanda contratada, memória técnica, demanda faturada, consumo, ultrapassagem e reativos. Somente demanda ociosa e outra cobrança podem ter quantidade nula, conforme a fonte. A união tem dois ramos, sem criar nove esquemas completos por tipo. O schema do padrão também exclui `contracted_demand` e `metered_demand` de `rows`; eles têm coleções próprias. DMCR é recusado localmente em rótulos e âncoras de todas as coleções.

A validação continua usando os validadores originais de fatura e padrão. As restrições adicionais ficam apenas no módulo novo, sem editar o contrato congelado. A transformação wire mantém os tipos, enums e a separação de nulabilidade; limites de arrays e regex continuam obrigatórios localmente. Como no transporte anterior, regex vira orientação no wire: isso não garante que o provedor excluirá DMCR. A admissão e a conferência com a fonte continuam necessárias.

O adaptador `CandidateClient` monta esse payload, conta a requisição completa e exige que a geração use o mesmo conteúdo. Ele recebe um transporte finito por injeção; não lê credenciais nem cria conexão. Não faz retries. A resposta passa pela validação v37 e depois pelas guardas existentes do `GroundedExperiment` v11, incluindo origem, memória, identidade, cobranças, opcionais, geometria e inventário da página.

## Verificação

Passaram **149 testes direcionados**, incluindo **16 novos**. As 18 faturas manuais de geração/desenvolvimento e os seis padrões de geração continuam válidos. Esse é um ensaio de contrato, com referências e padrões de fixture explícitos, e não uma medição nova da LLM.

Um ensaio com geração simulada passou pelo PHP, pelos PDFs/OCR reais do par sintético já selecionado e por todas as guardas v5–v11. Geração e reutilização no digitalizado foram exatas e financeiramente iguais; o desenvolvimento não usou LLM. Um teste separado confirmou que inventar `0.000` para preencher uma leitura, mesmo com schema válido, é recusado pela conferência com a fonte.

A resposta v36 original foi lida somente para verificar a recusa, sem reparar campos ou reclassificar itens. Ela continua inválida, com os mesmos erros por campo e o mesmo SHA. Não houve tentativa de admitir ou fazer replay do padrão recusado. Os testes também cobrem DMCR, memória colocada em `rows`, arrays vazios/excessivos, campos extras, contagem inválida, interrupção por resposta incompleta e bloqueio de escopo fora de geração/desenvolvimento.

## Artefatos e estado

- `extraction_poc_pattern_correction_v37.py`: construtores locais, instrução v3, validação adicional e adaptador injetável.
- `test_extraction_poc_pattern_correction_v37.py`: testes de contrato e do fluxo com geração simulada.
- `phase-13.2-pattern-local-schema-v37.json` e `phase-13.2-pattern-wire-schema-v37.json`: schemas completos para revisão.
- `phase-13.2-pattern-offline-correction-v37.json`: evidência, hashes de código/contrato e limites da conclusão.

O ledger real permanece em **584 solicitações**, SHA `f6b31ab8a99ba34afa823cbeb9bedab5311584376a878d39cfffd99102e2e41b`. Arquivos preexistentes, respostas recusadas e liberações anteriores foram preservados; produção, RC e D1–D24 não foram alterados. Nenhuma avaliação ou negativo foi usado para ajustar o candidato.

## Próximo gate

A compatibilidade e a complexidade do schema novo no Gemini não foram verificadas. O tamanho serializado da requisição é uma contagem de bytes, não de tokens. A próxima medição precisa de plano finito próprio, autorização explícita e contagem fresca da requisição completa dentro dos 12.000 tokens. O módulo não instala executor externo nem emite autorização; `--execute` bloqueia antes de chave ou ledger de escrita.

O ensaio offline não permite concluir a 13.2. Permanecem necessários candidato estável medido, referência independente revisada, comparação completa autorizada, custo total, regressão de encerramento e decisão registrada. A arquitetura não está homologada e a 13.3 não foi iniciada.
