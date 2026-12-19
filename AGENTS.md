# EcoWatt — instruções gerais

- Responda em português (BR). Antes de trabalhar, leia [docs/AGENT.md](docs/AGENT.md), a seção 0 de [docs/PROJECT_SPEC.md](docs/PROJECT_SPEC.md), a tarefa solicitada e suas referências. O spec é a fonte da verdade para regras de negócio e cálculo.
- Preserve a base funcional da `fase-12`; trabalhe na `fase-13-hibrida`. Não altere a branch histórica `fase-13` ou `main`. Confira o estado Git e preserve alterações locais.
- Realize apenas a tarefa explicitamente autorizada; apresente plano para alterações multi-arquivo e aguarde aprovação. Não avance automaticamente nem mude RC/decisões sem confirmação.
- Fase 13: consulte [docs/HYBRID_EXTRACTION.md](docs/HYBRID_EXTRACTION.md). Leitor convencional primeiro; Gemini auxiliar, flag desligada por padrão, testes com mocks; chamadas externas exigem autorização específica, avaliação de privacidade e limites. Nenhuma geração automática de padrões.
- Siga as orientações específicas de cada diretório (inclusive `backend/AGENTS.md`). Use testes isolados, não dados ou fila reais; não exponha segredos ou faturas.
- Marque tarefa concluída só com evidência dos testes exigidos; informe falhas e skips, revise o diff e aguarde instrução para a próxima etapa.
