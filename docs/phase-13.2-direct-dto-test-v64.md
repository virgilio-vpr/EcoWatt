# 13.2 — teste de retorno direto no DTO, v62–v64

Em 15/12/2026, foi executada a ideia solicitada pelo usuário: instrução única coerente, JSON Schema do contrato existente e retorno direto em `invoice.items`, sem grupos intermediários ou geração de padrão. O ensaio foi inteiramente sintético e isolado do banco/fila de produção.

O controle offline com a referência correta passou pelas guardas originais no PDF híbrido selecionado. O primeiro teste Gemini (v62, duas chamadas) retornou HTTP200 e JSON no schema, mas usou unidade null nas duas demandas ociosas; o contrato exige kW mesmo sem quantidade e recusou a resposta. O diagnóstico não reabilitou a resposta. No segundo teste (v63, duas chamadas), o schema explicitou unidades por grupo semântico: demanda/kW, energia/kWh e outras/null, mantendo os mesmos campos do DTO. A resposta foi recusada por omitir duas leituras técnicas e deslocar valores em linhas curtas.

O controle seguinte (v64, duas chamadas) usou exatamente o prompt/schema v63 e um PDF nativo sintético de geração já congelado. **Passou**: 17 itens, campos exatos contra a referência, todas as guardas originais aprovadas, DTO PHP existente aceito e snapshots do motor financeiro iguais em SQLite em memória. Nenhum número foi corrigido ou completado a partir do gabarito. O JSON normalizado foi exportado somente após essas verificações.

Arquivos do caso aprovado:

- [Fatura no DTO utilizável pelo processo existente](../backend/storage/app/private/phase-13.2/direct-dto-pilot-v64/invoice.dto.json).
- [Retorno JSON original do Gemini](../backend/storage/app/private/phase-13.2/direct-dto-pilot-v64/gemini-response.json).
- [Prompt limpo](phase-13.2-direct-dto-prompt-v64.txt) e [schema](phase-13.2-direct-dto-schema-v64.json).
- [Relatório do caso](phase-13.2-direct-dto-report-v64.json) e [resumo dos três ensaios](phase-13.2-direct-dto-test-summary-v64.json).

Esse resultado demonstra integração utilizável para um PDF nativo. Não comprova cobertura geral: o híbrido continua recusado, e os dois documentos têm famílias e condições de cobrança distintas. Não é comparação final/cega nem prova de que o formato da entrada sozinho explique a diferença. O próximo diagnóstico deve usar pares controlados e apenas geração/desenvolvimento, mantendo prompt/schema estáveis, sem repetir chamadas até obter sucesso.

Foram seis solicitações externas em três planos específicos, cada qual com contagem fresca e uma geração, sem retries. Todas as respostas e recusas anteriores foram preservadas. Ledger638→644, sem pendências, prefixo638/flags preservados; SHA `b93b0083d4405f428e20a9aedea2f9f47741276032ccf8c2c8dfbe5ea550dbdd`. Reserva equivalente acumulada US$5.1816; FreeTier esperado zero, sem auditoria de faturamento. Os tetos e orçamento existentes foram mantidos.

Testes locais de schema/transporte: seis no v62 e sete em cada v63/v64 aprovados, incluindo preservação do histórico, proibição de repetir fase, falha de contagem sem geração e recusa de unidade inválida. O arquivo utilizável foi validado no DTO e no motor reais em ambiente isolado. Código de produção, RC e D1–D24 não foram alterados; os969 arquivos da linha de base foram conferidos antes do registro no spec.

A 13.2 permanece aberta; este teste não implementa13.3 nem dispensa revisão independente, comparação completa, custo/latência ou decisão de arquitetura. Nenhuma fatura real foi enviada.
