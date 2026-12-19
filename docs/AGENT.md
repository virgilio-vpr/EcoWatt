# EcoWatt

Sistema web que lê faturas de energia do Grupo A (suporte atual ENEL) e simula a economia. API Laravel 13 + SPA React/TypeScript.

## Spec
- `PROJECT_SPEC.md` é a fonte da verdade (fases, tarefas, regras). Não duplique seu conteúdo aqui.
- Ao receber uma tarefa, leia a seção 0, a tarefa solicitada e as seções citadas em `Ref:`. Leia [HYBRID_EXTRACTION.md](HYBRID_EXTRACTION.md) quando atuar na Fase 13. Consulte os aprendizados históricos somente quando pertinentes; não percorra toda a antiga PoC.
- Se este arquivo e o spec divergirem, vale o spec.

## Retomada do projeto
- Leia a seção 0 do spec e o início da fase solicitada para conferir o estado atual. Fase 11 encerrada no escopo local até 11.5; Fase 12 encerrada no escopo entregue até 12.2. Implantação e pendências finais estão na Fase 15.
- As tarefas **12.1 e 12.2** foram concluídas; métricas no README e JSONs em `docs/`. Branch ativa prevista `fase-13-hibrida`; `fase-12` é a referência e `fase-13` o arquivo histórico. Próxima tarefa **13.1**, com regressão ainda pendente. Fase 13: leitura convencional primeiro, LLM auxiliar somente em falha elegível, não geração automática de padrões. As Fases 14 e 15 preservam desempenho e implantação; Fase 16 opcional.
- Ambiente ativo desde 22/11/2026: `/home/vpr/projetos/EcoWatt`, no sistema de arquivos Linux do WSL. Execute as próximas tarefas nessa pasta. A origem em `/mnt/c/users/virgi/documents/projetos/ecowatt` foi preservada, com seus servidores parados. PostgreSQL continua no mesmo container/volume; os 19 jobs pendentes foram mantidos, sem consumir a fila original durante a validação. O roteiro e a ferramenta opt-in de cópia estão no README e em `docs/wsl_workspace.py`.
- O estado descrito no spec distingue código existente de comportamento planejado: ainda há leitura/cálculo síncronos no fluxo individual e trava exclusiva no OCR. Não afirmar suporte a cinco usuários simultâneos sem o teste de carga previsto.
- Em novo chat: “Leia AGENTS.md, docs/AGENT.md e a seção 0 do spec. Execute exclusivamente 13.1, preserve a fase 12 e o trabalho local, teste em ambiente isolado, sem chamadas externas nem código de produção; pare e apresente evidências.”

## Fluxo
- Uma tarefa por vez, na ordem e somente mediante solicitação. Em tarefas com vários arquivos, apresente plano e espere aprovação. Ao terminar, pare e aguarde autorização para a próxima tarefa; não suponha que autorização documental autoriza implementação.
- Antes de editar, confira branch, `git status` e alterações locais; não faça reset, force push, exclusão de branches, merge ou migração destrutiva sem aprovação.
- Priorize funções existentes e testes pequenos com hipótese explícita. Não multiplique scripts e versões de tentativas; se houver bloqueio, registre a causa e proponha alternativa antes de continuar.
- Fase 13: mocks primeiro; chamadas externas (inclusive gratuitas) exigem autorização específica, limites, privacidade e critérios definidos antes. A flag fica desligada por padrão.
- Marque `[x]` no `PROJECT_SPEC.md` só depois de implementar **e** o teste da tarefa passar.
- Faça commit ao concluir cada tarefa autorizada, após conferir diff e testes; não altere `main`, `fase-12` ou a branch histórica `fase-13`.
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
- Originais de faturas ficam apenas em temporário privado durante processamento e novas tentativas; apagar após sucesso, falha definitiva ou cancelamento. Não implementar biblioteca global de padrões na Fase 13. Não armazenar originais, texto integral, prompts/respostas integrais ou dados pessoais em logs/cache compartilhado.
- SQL só com bindings; validação em Form Requests; autorização por policies; nunca commitar `.env`.
- Laravel e React rodam sem container no desenvolvimento; só o PostgreSQL usa Docker.
- Orçamento etapa 2 (tarefa 10.3): já autorizado e concluído no spec; mudanças de escopo continuam exigindo instrução do usuário.
- Não altere as regras de cálculo (RC) nem as decisões D1 a D24 sem confirmar com o usuário. Opção B simplificada é a direção aprovada, não homologada. Não avance entre tarefas sem autorização explícita. Não faça chamadas externas gratuitas ou pagas, nem envie faturas reais a terceiros sem autorização específica e avaliação de privacidade pertinente.
- Tarifas da ANEEL são sem tributos: converter para a base da fatura só pelo fator `k` (RC-1c). Nunca usar percentual fixo entre Azul e Verde.
