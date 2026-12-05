# EcoWatt

Sistema web que lê faturas de energia do Grupo A (suporte atual ENEL) e simula a economia. API Laravel 13 + SPA React/TypeScript.

## Spec
- `PROJECT_SPEC.md` é a fonte da verdade (fases, tarefas, regras). Não duplique seu conteúdo aqui.
- Ao receber "faça a Fase N": leia só a seção 0, a Fase N e as seções citadas em `Ref:`. Não leia o arquivo inteiro.
- Se este arquivo e o spec divergirem, vale o spec.

## Retomada do projeto
- Leia a seção 0 do spec e o início da fase solicitada para conferir o estado atual. Fase 11 encerrada no escopo local até 11.5; Fase 12 encerrada no escopo entregue até 12.2. Implantação e pendências finais estão na Fase 15.
- As tarefas **12.1 e 12.2** foram concluídas; métricas, linha de base, metas e comparação de ambientes estão no README e nos JSONs de desempenho em `docs/`. Tarefa **13.1 concluída** em 26/11/2026 após aprovação dos critérios e orçamento; tarefa atual **13.2**, com primeira comparação sintética executada e critérios ainda não atendidos; preparação local documentada em `docs/phase-13.2-local-preparation.md` e inventário anônimo em `docs/phase-13.2-local-inventory.json`. Fase 13: extração adaptativa e multimodal; 13.2 é prova de conceito com decisão explícita antes de implementar definitivamente. Fase 14: desempenho, concorrência e controle operacional. Fase 15: implantação.
- Ambiente ativo desde 22/11/2026: `/home/vpr/projetos/EcoWatt`, no sistema de arquivos Linux do WSL. Execute as próximas tarefas nessa pasta. Em 26/11/2026, a cópia Linux foi alinhada à branch `fase-13` a partir do commit `a90b269`, preservando `fase-12` e os arquivos de ambiente. A tarefa 13.1 tem diagnóstico/protocolo em `docs/phase-13.1-assessment.md` e baseline validada em `docs/phase-13.1-baseline.json`; foi concluída após aprovação explícita dos critérios e orçamento de US$ 20 pelo usuário em 26/11/2026. A origem em `/mnt/c/users/virgi/documents/projetos/ecowatt` foi preservada, com seus servidores parados. PostgreSQL continua no mesmo container/volume; os 19 jobs pendentes foram mantidos, sem consumir a fila original durante a validação. O roteiro e a ferramenta opt-in de cópia estão no README e em `docs/wsl_workspace.py`.
- Piloto Gemini gratuito confirmado pelo usuário em 30/11/2026: conectividade e uma fatura sintética em texto/PDF/PNG passaram, com resultados em `docs/phase-13.2-gemini-synthetic-results.json`. Apenas dados sintéticos externos; ferramenta isolada `docs/gemini_synthetic_probe.py`, dry-run padrão. A comparação completa posterior está em `docs/phase-13.2-comparison.md`; o smoke test isolado não representa homologação.
- Corpus sintético completo de 13.2 preparado em 30/11/2026: 48 legíveis + 12 negativos, manifesto e referências congelados; revisão em `docs/phase-13.2-synthetic-review.md`. 29 testes locais passaram, incluindo DTOs/tolerâncias e RC-3 nas 48 referências. Referência revisada e confirmada pelo usuário em 30/11/2026; certificado em `docs/phase-13.2-reference-approval.json`. Comparação isolada concluída em `docs/phase-13.2-comparison.md`: 60 documentos por braço, avaliações corretas 10/30 atual, 0/30 integral e 0/30 adaptativo; negativos rejeitados 11/12, 12/12 e 12/12. 42 testes locais da instrumentação passaram; regressão API/frontend e 2 E2E aprovados. Critérios não atingidos: 13.2 continua aberta, com proposta de correção e nova avaliação independente. Contabilidade privada em `backend/storage/app/private/phase-13.2/usage.sqlite`: 184/200 solicitações incluindo histórico; não reiniciar o livro. Nova rodada externa completa requer revisão explícita do limite de chamadas. Não há homologação de arquitetura. Não usar a avaliação para ajustar padrões.
- Em 05/12/2026, correção offline da PoC autorizada e executada: `docs/phase-13.2-offline-preparation-v2.md`, evidências em `docs/phase-13.2-offline-development-v2.json`. Contrato experimental estrito e admissão com roundtrip da própria geração; 18/18 fixtures manuais e snapshots financeiros iguais, 6/6 roundtrips; 36 respostas antigas e cinco candidatos recusados. Isso não mede melhora do Gemini ou nova avaliação cega. 61 testes locais, API 384 aprovados/1 opt-in ignorado e frontend 140 aprovados. Nenhuma nova inferência; contabilidade privada permanece 184. Limites ativos ainda 200/provedor e 100/braço, agora incluindo rateio das consultas comuns. Proposta de ampliação para 400/200, mantendo Free tier e US$ 20, está documentada e pendente de aprovação explícita; nova referência independente também exige revisão antes da medição. O corpus observado está bloqueado para nova avaliação e o consolidador histórico exige o commit medido. Continuar exclusivamente 13.2.
- O estado descrito no spec distingue código existente de comportamento planejado: ainda há leitura/cálculo síncronos no fluxo individual e trava exclusiva no OCR. Não afirmar suporte a cinco usuários simultâneos sem o teste de carga previsto.
- Em um novo chat: “Leia docs/AGENT.md e a seção 0 de docs/PROJECT_SPEC.md. A tarefa 13.1 foi concluída e o planejamento inicial de 13.2 foi aprovado. Retome exclusivamente 13.2 a partir de docs/phase-13.2-local-preparation.md, respeitando o inventário congelado e os critérios/orçamento aprovados; preserve o trabalho local existente e as regras de cálculo.”

## Fluxo
- Uma tarefa por vez, na ordem. Em tarefas com vários arquivos, use plan mode e espere aprovação.
- Marque `[x]` no `PROJECT_SPEC.md` só depois de implementar **e** o teste da tarefa passar.
- Faça commit ao concluir cada tarefa.
- No fim de cada fase, resuma o que foi feito e sugira `/clear` antes da próxima.

## Testes
O "como testar" de cada tarefa está na linha `Teste:` do spec. Regras gerais:
- Toda tarefa tem teste automatizado. Endpoint: sucesso e erros (validação 422, sem token 401, sem permissão 403, entrada inválida).
- Motor de cálculo: testes unitários em decimal, com os casos do spec e dados sintéticos.
- Antes de marcar `[x]`: rode o teste da tarefa e a suíte completa; ambos devem passar.
- Se o teste falhar ou não puder rodar, não marque `[x]` e diga o motivo.

## Comandos (confirmar na tarefa 0.7)
- No Codespace atual, o PHP 8.5 está em `$HOME/.config/herd-lite/bin`; se `php -v` mostrar PHP 8.4, execute `export PATH="$HOME/.config/herd-lite/bin:$PATH"` e confira `php -v` antes dos comandos PHP/Composer.
- Banco (na raiz): `docker compose up -d`; verificar: `docker compose ps` e `docker compose exec -T postgres pg_isready -U ecowatt -d ecowatt`
- API (em `backend/`): `php artisan scribe:generate` gera a documentação em `/docs`; `php artisan serve --host=0.0.0.0` inicia a API.
- Testes da API (em `backend/`): `php artisan test` (um teste: `--filter=Nome`); formatar: `./vendor/bin/pint`
- Reset destrutivo do banco (em `backend/`; apaga todas as tabelas e dados): `php artisan migrate:fresh --seed`. Só executar com autorização explícita e após confirmar que não há dados a preservar.
- Front: `cd frontend && npm run dev -- --host 0.0.0.0`
- Testes do front (em `frontend/`): `npm run test` (um arquivo: `npx vitest run caminho`); lint: `npm run lint`; build: `npm run build`
- Teste de ponta a ponta (em `frontend/`, Node 24+): instalar Chromium e bibliotecas do sistema uma vez com `npx playwright install --with-deps chromium`; executar `npm run test:e2e`. Usa build de produção, API/worker reais, SQLite e arquivos em `/tmp/ecowatt-e2e-*` e SMTP local, sem usar o `.env` ou o banco restaurado. Portas locais reservadas: 18761–18764; os processos e temporários são removidos ao terminar.
- Auditoria: `cd backend && composer audit`; `cd frontend && npm audit`

## Regras fixas
- Código, pastas, tabelas, métodos e comentários em inglês. Interface, mensagens e relatórios em português (BR). Responda ao usuário em português.
- Dinheiro sempre em decimal, nunca float. Parâmetros regulatórios vêm da tabela `regulatory_parameters`, nunca do código.
- Originais de faturas ficam apenas em temporário privado durante processamento e novas tentativas; apagar após sucesso, falha definitiva ou cancelamento. Não armazenar originais, texto integral ou dados pessoais na biblioteca de padrões.
- SQL só com bindings; validação em Form Requests; autorização por policies; nunca commitar `.env`.
- Laravel e React rodam sem container no desenvolvimento; só o PostgreSQL usa Docker.
- Orçamento etapa 2 (tarefa 10.3): já autorizado e concluído no spec; mudanças de escopo continuam exigindo instrução do usuário.
- Não altere as regras de cálculo (RC) nem as decisões D1 a D24 sem confirmar com o usuário. Plano B é preferencial, não homologado; não avance além de 13.2 sem aprovação explícita. Não envie faturas reais a terceiros nem faça chamadas pagas sem avaliação de privacidade e orçamento/autorização pertinentes.
- Tarifas da ANEEL são sem tributos: converter para a base da fatura só pelo fator `k` (RC-1c). Nunca usar percentual fixo entre Azul e Verde.
