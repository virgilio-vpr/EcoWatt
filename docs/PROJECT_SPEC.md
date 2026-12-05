# EcoWatt — PROJECT_SPEC

Versão 1.11 · 26/11/2026 · Fonte da verdade do projeto (o docx v1.1 está obsoleto; em caso de divergência, vale este arquivo).

## 0. Como usar

- Trabalhe **uma fase por vez**, na ordem. Tarefa pendente: `- [ ]`; concluída: `- [x]`.
- Toda tarefa tem uma linha **Teste:** (o que verificar). Só marque `[x]` com esse teste passando.
- `Ref:` lista as seções de referência a ler (RN, RC, DB, API, FE, ORC). Não leia o resto.
- **Retomada em novo chat:** Fase 11 encerrada no escopo local até 11.5; Fase 12 encerrada no escopo até 12.2. Tarefa **13.1 concluída**, com critérios e orçamento aprovados; próxima tarefa **13.2**, gate de viabilidade e aprovação antes da implementação definitiva. Fase 14 trata desempenho/concorrência; Fase 15 implantação.
- **Reorganização em 21/11/2026:** implantação antes incluída em 11.5 → 13.1; antiga 11.6 → 13.2; antiga 11.7 → 13.3. Validações funcionais ainda abertas do leitor → 13.4. Naquela revisão, desempenho ficava na Fase 12 e implantação na Fase 13. Nenhuma tarefa das novas fases foi executada nesta reorganização documental.
- **Reorganização em 26/11/2026:** 12.3→14.3; 12.4→14.4; 12.5→13.8/14.5; 12.6→14.6; 12.7→14.7; 12.8→14.9; 12.9→14.10. Antiga Fase 13 (13.1–13.4) → 15.1–15.4; nova 15.5 backup/continuidade. Nenhum item transferido foi marcado concluído.
- Etapa 2 do orçamento foi autorizada e concluída na tarefa 10.3.
- Valores e artigos da REN 1000 conferidos na v1.5: ver §9 e o documento `docs/REN 1000.pdf`.
- A validação 3.13 depende das planilhas de referência; o leitor ENEL da tarefa 4.3 tem a fixture real conferida em §9 (`docs/Enel Hesap Agos.pdf`, fatura de agosto de 2025).

## 1. Visão e decisões fechadas

**Objetivo.** Sistema web guiado: o cliente (Grupo A) se cadastra, envia 1 a 12 faturas em PDF, PNG ou JPEG e recebe, de forma automática, relatório online e em PDF com o potencial de economia mensal e anual. O relatório leva ao contato com a consultoria de eficiência energética.

**Escopo.** Subgrupos A4 (2,3 a 25 kV) e AS (subterrâneo); modalidades Azul (demanda e consumo por posto) e Verde (demanda única); distribuidora ENEL, foco em SP; arquitetura pronta para outras distribuidoras.

**Stack.** Backend: PHP 8.5 sempre no patch de segurança mais recente (mínimo 8.5.12, que corrige falhas críticas de execução remota de código), Laravel 13, Sanctum, PostgreSQL, Pest/PHPUnit. Não usar versões anteriores do PHP e manter os patches de segurança atualizados, inclusive nas imagens do Codespaces e do Docker. Frontend: React, TypeScript, Vite, Tailwind, Recharts, Vitest + React Testing Library (Playwright opcional). Tudo open source.

**Ambiente.** Só o PostgreSQL roda em Docker no desenvolvimento. Laravel e React rodam sem container; a conteinerização completa e a implantação ficam na Fase 15. A preparação e validação de desempenho ficam na Fase 14.

**Repositório (monorepo).** `backend/` (API Laravel), `frontend/` (SPA), `docs/` (`PROJECT_SPEC.md` e `AGENT.md`), `docker-compose.yml`.

**Convenções.** Pastas, arquivos, tabelas, métodos, variáveis e comentários em **inglês**. Interface, mensagens e relatórios em **português (BR)**. `.env` nunca vai ao repositório (só `.env.example`). Código limpo: controllers finos, Form Requests, services, módulo de cálculo isolado (sem HTTP).

### Decisões fechadas

| # | Decisão |
|---|---|
| D1 | Admin vê os **dados extraídos**, nunca os documentos originais (PDF ou imagem), descartados após a extração. |
| D2 | Expurgo automático e definitivo das **simulações** (dados extraídos e resultados dos relatórios) após 180 dias, por rotina diária. O prazo atende à janela de conversão comercial; a conta do cliente permanece. Dados expirados não são reaproveitados em nova simulação. |
| D3 | Só o **e-mail** é verificado (código numérico). Telefone é só contato. |
| D4 | Processamento em fila (Laravel Queue, driver `database`) com polling de status no frontend; até três tentativas, backoff de 60/180 segundos e timeout de 300 segundos por job. O arquivo original (PDF ou imagem) permanece em disco temporário privado até o job terminar ou falhar de vez, inclusive durante as novas tentativas. |
| D5 | Projeções sempre no cenário de mercado cativo, comparando somente Azul e Verde, com **tarifas vigentes** ou referência unitária máxima da série quando indisponíveis (RC-2). O histórico pago aparece separado como referência. |
| D6 | Com 1 a 11 faturas: média dos N meses × 12, com aviso de avaliação inicial baseada em histórico incompleto. |
| D7 | Token Sanctum guardado **em memória** no React; recarregar a página exige novo login. Futuro: cookie httpOnly. |
| D8 | **Demanda ociosa:** a proporção `r` vem da própria fatura. Na ENEL SP, a Lei Estadual 16.886/18 isenta o ICMS sobre a parcela não utilizada da demanda: (1) pela tributação: `r` = 1 − alíquota de ICMS das linhas normais de demanda, quando a linha ociosa traz ICMS 0%; (2) pelo preço unitário, se a linha o trouxer (ociosa ÷ normal); (3) reserva de 18% (`r` = 0,82), com aviso. Meses com Dm < Dc sem linha ociosa indicam cobrança integral (`r` = 1). A associação das duas linhas de mesmo rótulo aos postos ponta e fora de ponta é feita por matching determinístico pelo valor esperado (RC-1a), neutralizando inversões da ordem física da fatura. A tolerância de 5% e o multiplicador 2× sobre o excedente da contratada são nacionais (REN 1000/2021, Art. 294 e 301). |
| D9 | Distribuidora sem leitor: aviso de indisponibilidade e registro do lead. |
| D10 | React + TypeScript + Vite. |
| D11 | A conta só é excluída a pedido do titular (LGPD). Contato comercial solicitado fica em `users.contact_requested_at` e não é apagado com a simulação. |
| D12 | O relatório sai automático. O admin pode editar textos explicativos e recomendações, sem alterar entradas nem resultados calculados; cada edição cria nova versão (`report_revisions`). Correção de cálculo exige **recálculo** a partir dos dados extraídos (`POST /admin/simulations/{id}/recalculate`); erro de extração exige novo envio das faturas em PDF/PNG/JPEG pelo cliente. Reenvio ao cliente é manual. |
| D13 | Token com 2 horas fixas a partir do login, sem renovação por inatividade. |
| D14 | % de economia = economia mensal média ÷ valor médio total pago nas faturas × 100, rotulado no relatório como “% do valor médio pago no período”, com a observação de que a economia usa tarifas de referência e o valor pago usa as tarifas históricas. O valor total pago (`invoices.total_paid`) inclui o total geral do documento fiscal (com COSIP e outros encargos), refletindo o desembolso real do cliente. |
| D15 | Nome da empresa obrigatório; CNPJ opcional. |
| D16 | Tabela de tarifas inclui demanda e consumo (TE e TUSD), com a indicação da base tributária (`includes_taxes`), atualizada a cada reajuste (importação do CSV da ANEEL ou lançamento pelo admin). O motor trabalha na base “com tributos” (preço unitário da fatura); tarifas sem tributos são convertidas pelo fator de calibração (D19). Sem tarifa vigente utilizável para demanda: maior tarifa unitária da série por posto, identificada no relatório (RC-2). |
| D17 | Unificada em D8 (sem flag por UF e sem tabela de ICMS por UF na versão 1). |
| D18 | DMCR é leitura técnica da memória do medidor, não item faturável. A fatura ENEL traz UFDR no quadro de faturamento como item de demanda reativa faturável; normalizar UFDR para “Demanda Reativa Excedente” e reconhecer também “DUR” e “Demanda Reativa Indutiva/Capacitiva”. UFER é consumo reativo excedente faturado pela tarifa TE correspondente. |
| D19 | **Tarifas da outra modalidade:** vêm da ANEEL (tarifas de aplicação, sem tributos), importadas por CSV no painel do admin (importação automática é opcional, tarefa 11.3). Não existe percentual fixo entre Azul e Verde. A TE é igual nas duas modalidades e vem da fatura; a TUSD de demanda e a TUSD de consumo (especialmente Consumo Ponta da Verde, substancialmente mais cara que na Azul) vêm obrigatoriamente da tabela da ANEEL, convertidas para “com tributos” pelo fator `k` lido da fatura do mês (preço com tributos ÷ tarifa sem tributos, RC-1c). É proibido reaproveitar a TUSD de Consumo Ponta da fatura Azul no cenário Verde. Sem tarifa da vigência para ambos os componentes (demanda e consumo ponta): migração indisponível, com aviso. |

| D20 | Plano B adaptativo é preferencial, condicionado à homologação de 13.2 e aprovação explícita; LLM propõe padrões e extrai sob demanda, nunca calcula resultados financeiros. Até aprovação, leitor existente permanece. |
| D21 | Biblioteca global de padrões declarativos versionados, sem dados pessoais, com homologação antes de reutilização global. D9 continua vigente até suporte confirmado por distribuidora. |
| D22 | A partir de 14.1, um protocolo ativo por usuário; exclusão explícita para novo protocolo, sem apagar legados automaticamente. Download/recálculo não exigem nova leitura. |
| D23 | Limites de custo desde a PoC, controles persistentes por período e orçamento global na 14.2, sem reinício ao excluir protocolo; valores aprovados após medições. |
| D24 | Processamento externo somente após avaliação de privacidade e autorização pertinente; dados mínimos, sem originais/logs sensíveis na biblioteca; fila e concorrência controladas, meta de cinco usuários a validar na 14.9. |

## 2. Fases

### Fase 0 — Preparação do ambiente
Ref: §1

- [x] 0.1 Criar a estrutura do monorepo e o `.gitignore` (`.env`, `vendor`, `node_modules`, arquivos temporários).
  - Teste: existem as pastas previstas em §1; `git check-ignore -v` confirma regras para `.env`, `backend/vendor`, `frontend/node_modules` e temporários; `git status --short` não mostra esses artefatos como arquivos rastreados ou não ignorados.
- [x] 0.2 `docker-compose.yml` só com PostgreSQL (credenciais via `.env`, volume nomeado).
  - Teste: `docker compose up -d` sobe o banco e o Laravel conecta (`php artisan db:show`).
- [x] 0.3 Projeto Laravel 13 em `backend/` (PHP 8.5, mínimo 8.5.12), `.env.example` sem segredos, fuso `America/Sao_Paulo`, Sanctum instalado.
  - Teste: `php -v` mostra 8.5.12 ou superior; `php artisan test` roda e passa; `php artisan migrate` conecta ao PostgreSQL.
- [x] 0.4 Projeto React + TypeScript + Vite + Tailwind em `frontend/`, com Vitest e React Testing Library.
  - Teste: `npm run build` e `npm run test` passam (teste de exemplo).
- [x] 0.5 Qualidade: Laravel Pint, ESLint, `composer audit`, `npm audit`.
  - Teste: cada comando roda sem erro no projeto vazio.
- [x] 0.6 `README.md` inicial: pré-requisitos, subir banco, API, frontend e testes.
  - Teste: seguir o README num clone limpo e chegar à API e ao frontend no ar.
- [x] 0.7 Preencher em `docs/AGENT.md` os comandos reais (seção Comandos).
  - Teste: cada comando listado executa.
- [x] 0.8 Limites de upload no PHP e no servidor web: `upload_max_filesize` ≥ 20 MB, `post_max_size` ≥ 128 MB, `max_file_uploads` ≥ 12, limite do servidor ou proxy compatível (por exemplo `client_max_body_size`) e timeouts adequados.
  - Teste: requisição com 12 PDFs somando cerca de 100 MB é aceita pelo servidor; acima do limite retorna 413.

### Fase 1 — Banco de dados, seeds e base da API
Ref: DB, RN-7, API (padrões)

- [x] 1.1 Migrations na ordem das chaves estrangeiras (pais antes das filhas), incluindo as tabelas padrão do Laravel.
  - Teste: `migrate:fresh` sem erro; `migrate:rollback` e `migrate` de novo sem erro.
- [x] 1.2 Models com relacionamentos, `$fillable` explícito e casts decimais nos valores monetários.
  - Teste: testes unitários dos relacionamentos e do cast decimal (sem ponto flutuante).
- [x] 1.3 Seeders: `distributors` (ENEL), `regulatory_parameters` (`overrun_tolerance`, `overrun_multiplier`, `reference_power_factor`, `idle_demand_discount_fallback`), `tariffs` de exemplo (valores fictícios de teste, com `includes_taxes` `true` e `false`), `quotation_base`, admin e dois clientes fictícios.
  - Teste: `migrate:fresh --seed` passa; seeder de usuários de teste **não roda** em `production`.
- [x] 1.4 Base da API em `/api/v1`: formato único de erro (`message`, `code`, `errors`), handler de exceções, CORS restrito ao frontend, cabeçalhos de segurança, rate limiters nomeados.
  - Teste: feature tests de 401, 404 e 422 no formato padrão; origem não permitida bloqueada pelo CORS.
- [x] 1.5 Documentação da API gerada a partir do código (Scribe ou Scramble, após confirmar compatibilidade com Laravel 13).
  - Teste: a geração roda sem erro e um endpoint de exemplo aparece documentado com sucesso e erros.

### Fase 2 — Autenticação e usuários
Ref: RN-1, RN-2, RN-3, API (Auth, Me)

- [x] 2.1 `POST /auth/register`: valida dados e senha (≥ 10, letras e números, confirmação, bloqueio de senhas comuns ou vazadas), grava consentimento (`consents`: versão, IP, data), cria o cliente com e-mail não verificado e envia código numérico.
  - Teste: sucesso; senha fraca; e-mail duplicado; sem aceite dos termos; e-mail com o código enviado (fake mail).
- [x] 2.2 `POST /auth/verify-email` e `POST /auth/resend-code`: código com hash, expiração e limite de tentativas.
  - Teste: código correto, errado, expirado, limite de tentativas excedido; reenvio com throttle.
- [x] 2.3 `POST /auth/login` e `/auth/logout` com Sanctum: token de 2 h fixas, login bloqueado sem e-mail verificado, logout revoga o token.
  - Teste: login ok; credenciais inválidas (401, sem revelar se o usuário existe); e-mail não verificado (403); token expira após 2 h (simular o tempo); token revogado no logout.
- [x] 2.4 `POST /auth/forgot-password` e `/auth/reset-password`: link de uso único com validade limitada e resposta neutra.
  - Teste: fluxo completo; token reutilizado; token expirado; e-mail inexistente com a mesma resposta.
- [x] 2.5 Autorização por perfil (admin e cliente) com policies.
  - Teste: cliente em rota admin → 403; cliente acessando recurso de outro cliente → 403 ou 404.
- [x] 2.6 `GET/PUT /me` e `DELETE /me` (exclusão de dados a pedido do titular).
  - Teste: perfil atualizado; exclusão remove conta e dados relacionados; sem token → 401.
- [x] 2.7 `POST /me/contact-request`: registra `contact_requested_at` (necessário para D11).
  - Teste: grava a data; sobrevive ao expurgo de simulações (ver 5.5).

### Fase 3 — Motor de cálculo (módulo isolado, sem HTTP)
Ref: RC, RN-5, DB (tariffs, regulatory_parameters, invoices, invoice_items)

- [x] 3.1 Contrato de dados da extração: estrutura que o motor consome, alinhada a `invoices` e `invoice_items` (por item: quantidade, preço unitário com tributos, tarifa sem tributos, valor, PIS/COFINS, base e alíquota de ICMS e ICMS; a demanda ociosa pode ter quantidade e preço unitário nulos).
  - Teste: campos obrigatórios validados; itens ausentes = 0; demanda ociosa sem quantidade e sem preço unitário é aceita; casas decimais conforme RC-0.
- [x] 3.2 Serviços de parâmetros e de tarifas (parâmetros nacionais por vigência; tarifas por vigência, distribuidora, modalidade e posto, com a indicação da base tributária). Valores em decimal.
  - Teste: tarifa vigente por data; parâmetro nacional resolvido por vigência; tarifas com `includes_taxes` `true` e `false` retornadas com a indicação; ausência de tarifa vigente sinaliza o aviso do relatório.
- [x] 3.3 Proporção da demanda ociosa `r` (RC-1a).
  - Teste: fixture ENEL de referência → `r` = 0,82 pela tributação (alíquota 18% nas linhas normais e 0% nas ociosas), com a confirmação PIS/COFINS da linha ociosa ≈ 4,49% ÷ 0,82 ≈ 5,48%; alíquota de ICMS diferente (por exemplo 20%) → `r` = 0,80; linha ociosa com preço unitário usa a prioridade 2; meses com Dm < Dc sem linha ociosa (leitor que reconhece a linha) → `r` = 1; série sem mês revelador → reserva de 18% e aviso; leitor que não reconhece a linha → reserva e aviso; PIS/COFINS inconsistente na linha ociosa gera aviso; série com reajuste gera um `r` por período; associação das duas linhas ociosas a ponta e fora de ponta confirmada por matching determinístico com o valor esperado (neutralizando inversão da ordem física).
- [x] 3.4 Fator de calibração tributária `k` (RC-1c).
  - Teste: com a fixture ENEL de referência, `k` ≈ 1,2902 em todos os itens (por exemplo demanda ponta 37,80322 ÷ 29,30000; demanda fora de ponta 21,98516 ÷ 17,04000; TUSD 0,16134 ÷ 0,12505; TE 0,56657 ÷ 0,43913 e 0,35293 ÷ 0,27354), com diferença entre itens dentro do arredondamento de 5 casas, e igual a 1 ÷ (1 − 18% − PIS/COFINS%); `k` divergente entre itens acima da tolerância gera aviso; sem a coluna de tarifa sem tributos, `k` vem de 1 ÷ (1 − ICMS − PIS/COFINS%), e sem esses dados a migração fica indisponível; a tarifa sem tributos da fatura confere com a tarifa ANEEL da vigência (aviso se divergir); TE igual nas duas modalidades usa a TE da fatura; TE diferente na tabela recebe `k`; sem tarifa ANEEL da vigência do mês → migração indisponível com aviso.
- [x] 3.5 Faturamento de demanda por mês e posto (RC-1), usando `r`.
  - Teste: com Dc = 100 kW e `r` = 0,82: Dm 80 → 96,4·T; Dm 105 → 105·T; Dm 120 → 140·T; limite exato Dm = 1,05·Dc; com `r` = 1, Dm 80 → 100·T.
- [x] 3.6 Demanda ótima (RC-2).
  - Teste: série sintética com ótimo conhecido; Azul com ponta e fora de ponta separados; Verde com demanda única; empate escolhe a menor demanda; sem multa de ultrapassagem desnecessária.
- [x] 3.7 Reativos UFER e demanda reativa excedente (RC-3).
  - Teste: série com cobrança (economia = 100% do pago) e sem cobrança (resultado zero, “sem ocorrência no período”).
- [x] 3.8 Migração Azul ↔ Verde (RC-4).
  - Teste: um cenário em que a Verde vence, um em que a Azul vence e um sem ganho; tarifas da outra modalidade vindas da tabela ANEEL e convertidas por `k` (TUSD de demanda e TUSD de consumo ponta obrigatoriamente da tabela ANEEL; proibido reaproveitar a TUSD de consumo ponta da fatura Azul na Verde); `r` aplicada à tarifa de demanda da outra modalidade; sem tarifas necessárias da outra modalidade retorna “indisponível” com aviso.
- [x] 3.9 Valoração e projeção anual (RC-5).
  - Teste: 12 meses; 6 meses (média × 12 com aviso); tarifa vencida usa o histórico com aviso.
- [x] 3.10 Reconciliação com a fatura (RC-1b).
  - Teste: mês coerente com a fatura não gera aviso; mês divergente gera aviso e o custo atual daquele mês usa o valor faturado.
- [x] 3.11 Indicadores e séries dos gráficos (RC-6).
  - Teste: valores esperados de economia mensal, anual e %; rótulo do percentual; divisão por zero protegida; séries por mês corretas.
- [x] 3.12 Serviço de recálculo a partir dos dados extraídos: gera nova versão do relatório (`algorithm_version`, tarifas vigentes no momento) sem reler PDFs.
  - Teste: recalcular após atualização de tarifa muda o resultado; a versão anterior e o histórico de revisões permanecem.
- [x] 3.13 Benchmark com as planilhas `Analise_Faturas_Energia_Preenchida_*` (quando anexadas).
  - Teste: o resultado do motor iguala a planilha, com tolerância de centavos. Depende de §9.

### Fase 4 — Leitura das faturas (leitor ENEL)
Ref: RN-3, RN-4, RN-5, RN-6

- [x] 4.1 Interface `InvoiceReader` por distribuidora, escolhida por `parser_key`; cada leitor declara se reconhece a linha de demanda ociosa.
  - Teste: a ENEL resolve o leitor correto e declara que reconhece a linha; distribuidora sem leitor lança exceção específica.
- [x] 4.2 Extração de texto do PDF (biblioteca `smalot/pdfparser`) em arquivo temporário em disco privado (fora de `public`), apagado ao final inclusive em erro; rotina diária apaga temporários órfãos com mais de 1 hora (prazo maior que o tempo máximo de espera na fila).
  - Teste: PDF de exemplo gera texto; após sucesso, falha e limpeza de órfão, nenhum arquivo temporário permanece.
- [x] 4.3 Leitor ENEL: lê o quadro de faturamento e devolve os campos de RN-5 com a nomenclatura de RN-6 (por item: quantidade, preço unitário com tributos, tarifa unitária sem tributos, valor, PIS/COFINS, base e alíquota de ICMS e ICMS); a demanda ociosa aceita linhas sem quantidade e sem preço unitário, e as duas linhas de mesmo rótulo são associadas aos postos por matching biunívoco com o menor erro quadrático em relação a $(D_c - D_m) \times P_{trib} \times (1 - \text{ICMS})$, neutralizando inversões da ordem física da fatura; itens ausentes = 0.
  - Teste: fixtures anonimizadas, uma com o quadro de referência (Azul, com as duas linhas “DEMANDA LEI ESTADUAL 16.886/18” sem quantidade, onde a primeira linha física corresponde a Fora de Ponta R$ 1.845,32 e a segunda a Ponta R$ 3.603,28) e outra sem linha ociosa; valores do quadro conferidos à mão (por exemplo demanda ponta 221,760 kW × 37,80322 = 8.383,25; total 98.922,22; PIS/COFINS 4.452,11; ICMS 16.637,37; COSIP 1.043,66); distingue as leituras DMCR da memória do medidor da cobrança UFDR e das linhas de UFER. Anonimizar antes de adicionar a fixture ao repositório.
- [x] 4.4 Validações pós-extração: campos obrigatórios, total pago presente, mês duplicado, mesma unidade consumidora e coerência de quantidades, preços e valores extraídos (quantidade × preço unitário com tributos ≈ valor; base de ICMS × alíquota ≈ ICMS).
  - Teste: um teste por validação, incluindo quantidade × preço ≈ valor com diferença absoluta de até R$ 5,00 por item, inclusive, e base × alíquota ≈ ICMS com tolerância de R$ 0,01; não exigir que os itens analisados somem o total da fatura, pois impostos e cobranças fora do escopo não são extraídos; falha após enfileirar marca a simulação como `failed` e associa o erro ao arquivo para consulta em `/status`.
- [x] 4.5 Upload seguro: tipo real PDF/PNG/JPEG (ampliado na etapa 11.5); 1 a 12 arquivos; limite de 20 MB por arquivo, 120 MB por simulação e 600 páginas no total.
  - Teste: executável renomeado para `.pdf` rejeitado (415); 1 e 12 arquivos aceitos; 0 e 13 arquivos rejeitados; limites individual, total e de páginas excedidos rejeitados (413).

### Fase 5 — API de simulação e relatório (cliente)
Ref: RN-3, RN-4, RC, DB, API (Cliente)

- [x] 5.1 `POST /simulations` (multipart + dados da empresa): valida a requisição e cria a simulação em fila (`queued`); validações de entrada respondem 422 antes de enfileirar.
  - Teste: sucesso; validações; distribuidora sem leitor → 422 com código `DISTRIBUTOR_UNSUPPORTED` e lead registrado; sem token → 401.
- [x] 5.2 Job de processamento: extrai, valida, grava `invoices` e `invoice_items`, calcula (com a reconciliação de RC-1b), gera `reports` e atualiza o status (`processing`, `completed` ou `failed`); descarta temporários. Partes dependentes das regras ainda abertas no §9 ficam indisponíveis com aviso.
  - Teste: job com fixtures completa; falha de leitura após enfileirar vira `failed` com erro associado ao arquivo; cliente consulta o erro em `/status`; retry é idempotente e não duplica dados; temporários apagados em sucesso, falha e timeout.
- [x] 5.3 `GET /simulations`, `GET /simulations/{id}/status` e `GET /simulations/{id}/report`.
  - Teste: cada cliente vê só as próprias simulações; transições `queued` → `processing` → `completed` ou `failed`; status de falha inclui código e erros por arquivo; relatório com indicadores, séries e avisos.
- [x] 5.4 PDF do relatório (`GET /simulations/{id}/pdf`) e e-mail ao concluir (geração de PDF autocontida, sem nova dependência).
  - Teste: PDF gerado não vazio e com os indicadores; e-mail enviado ao concluir (fake mail).
- [x] 5.5 Expurgo: comando diário agendado remove simulação e todos os dados relacionados (faturas, itens, relatórios e revisões) após 180 dias.
  - Teste: simulação com 181 dias e seus dados relacionados removidos; com 179 dias mantida; conta e `contact_requested_at` preservados.
- [x] 5.6 `POST /leads` (interesse em distribuidora não atendida).
  - Teste: grava o lead; validação de e-mail; limite de requisições.

### Fase 6 — API do admin
Ref: RN-1, DB, API (Admin)

- [x] 6.1 Clientes e simulações: `GET /admin/customers`, `/customers/{id}`, `/simulations`, `/simulations/{id}` (dados extraídos, nunca PDFs), com paginação.
  - Teste: admin ok; cliente 403; paginação; nenhum campo de arquivo PDF exposto.
- [x] 6.2 Relatórios: `PUT /admin/reports/{id}` edita textos explicativos e recomendações e cria nova versão em `report_revisions` (autor e data); resultados calculados são somente leitura. `POST /admin/reports/{id}/resend` reenvia manualmente.
  - Teste: edição textual gera revisão com autor sem alterar resultados; tentativa de alterar resultado é rejeitada; reenvio dispara e-mail; cliente 403.
- [x] 6.3 Recálculo: `POST /admin/simulations/{id}/recalculate` gera nova versão do relatório a partir dos dados extraídos (serviço 3.12).
  - Teste: admin ok; cliente 403; cria nova versão sem alterar os dados extraídos; simulação expirada não pode ser recalculada.
- [x] 6.4 Tarifas: `GET/POST/PUT /admin/tariffs`, com `includes_taxes` obrigatório (`true` para preço com tributos; `false` para tarifa sem tributos, como as da ANEEL), sem sobreposição de vigência; tarifa vigente ou histórica não pode ser sobrescrita, alterações criam nova versão com nova vigência.
  - Teste: cria tarifa com `includes_taxes` `true` e `false`; `includes_taxes` ausente rejeitado (422); vigência sobreposta rejeitada (422); versão histórica permanece inalterada após reajuste; cliente 403.
- [x] 6.5 Importação de tarifas da ANEEL: `POST /admin/tariffs/import` recebe o CSV oficial (tarifas de aplicação, sem tributos) e grava em `tariffs` com `includes_taxes = false`, `source = aneel_import` e a referência da resolução; registra a importação em `tariff_imports`. Aceita só Grupo A, subgrupos A4 e AS, modalidades Azul e Verde e distribuidoras ativas; ignora o resto; reimportar o mesmo arquivo não duplica; a vigência anterior é encerrada, nunca sobrescrita. O formato do CSV deve ser confirmado no portal de dados abertos da ANEEL (§9).
  - Teste: importa um arquivo de exemplo (fixture); reimportação não duplica; linhas fora do escopo são ignoradas e contadas; CSV inválido → 422; vigência anterior encerrada sem alterar seus valores; cliente 403.
- [x] 6.6 Parâmetros: `GET /admin/parameters` e `POST /admin/parameters`; cada alteração cria nova versão com vigência, preservando os valores usados por relatórios existentes.
  - Teste: admin cria nova versão de um parâmetro nacional (por exemplo a reserva da demanda ociosa); versão anterior permanece inalterada; cliente 403.
- [x] 6.7 `GET /admin/leads` (leads de distribuidora não atendida e pedidos de contato).
  - Teste: lista paginada; cliente 403.
- [x] 6.8 Fechar a documentação da API: todos os endpoints com exemplos e erros, e coleção Postman/OpenAPI.
  - Teste: a geração roda; conferir que cada endpoint de §6 está documentado.

### Fase 7 — Frontend: base
Ref: FE, RN-7

- [x] 7.1 Estrutura de pastas (`features`, `components`, `pages`, `services/api`, `hooks`, `routes`, `types`) e configuração do Tailwind.
  - Teste: `npm run build` e `npm run test` passam.
- [x] 7.2 Tema claro e escuro com botão, escuro confortável (nunca preto absoluto), preferência salva e contraste WCAG AA.
  - Teste: alternar o tema persiste a preferência; verificação de contraste das paletas.
- [x] 7.3 Cliente HTTP com token em memória; erro 401 leva ao login; erros HTTP mapeados para as páginas de erro.
  - Teste: mock de 401 redireciona; mock de 422 e 429 exibe a mensagem correta.
- [x] 7.4 Rotas protegidas por perfil (cliente e admin).
  - Teste: sem login vai ao login; cliente em rota admin vê 403.
- [x] 7.5 Páginas de erro (400, 401, 403, 404, 413, 415, 422, 429, 500) e de manutenção (503) com previsão de retorno.
  - Teste: cada código renderiza a mensagem amigável; a 503 mostra a previsão.
- [x] 7.6 Layout responsivo base (desktop, tablet e mobile).
  - Teste: renderização nos três breakpoints; checagem manual no celular.
  - Validação: testes focados em 375, 768 e 1280 px, suíte completa do frontend (21 testes) e build passaram; checagem manual no celular confirmada pelo usuário, incluindo ausência de cortes e rolagem horizontal e funcionamento da troca de tema.

### Fase 8 — Frontend: fluxo do cliente
Ref: FE, RN-2, RN-4, RC-6

- [x] 8.1 Landing page (proposta de valor, como funciona, benefícios, segurança dos dados, chamada para o cadastro).
  - Teste: seções renderizam; o botão leva ao cadastro; responsiva.
- [x] 8.2 Cadastro (nome, e-mail, telefone, senha e confirmação, indicador de força, informativo de segurança e aceite) e verificação por código com reenvio.
  - Teste: validações de formulário; envio sem aceite bloqueado; fluxo de código com erro e reenvio.
- [x] 8.3 Login e recuperação de senha (“Esqueci minha senha”, redefinição).
  - Teste: login ok e inválido; fluxo de redefinição.
- [x] 8.4 Envio das faturas: dados da empresa, subestação (mesmo endereço ou alternativo), instrução 12 ideal e 6 mínimo, upload múltiplo com erro por arquivo e limites de tamanho/páginas, distribuidora em lista, botão “Simular”.
  - Teste: bloqueia fora de 1 a 12 e arquivo fora de PDF, PNG ou JPEG; distribuidora sem leitor mostra aviso e registra o lead.
- [x] 8.5 Acompanhamento do processamento por polling e tratamento de falhas assíncronas por arquivo.
  - Teste: API mockada em `queued`, `processing`, `completed` e `failed`; erros de validação síncronos e de leitura assíncronos mostram mensagens por arquivo.
- [x] 8.6 Relatório online: indicadores, gráficos (demanda registrada × contratada × ótima, reativos, Azul × Verde), avisos (menos de 12 faturas, tarifa desatualizada, proporção de reserva da demanda ociosa, divergência com a fatura, “sem ganho”, migração indisponível por falta de tarifa da outra modalidade), percentual com o rótulo de D14, botão de PDF e botão de contato (WhatsApp ou e-mail) que chama `contact-request`.
  - Teste: renderiza com dados de exemplo; avisos aparecem nas condições certas; o botão de contato registra o pedido.
- [x] 8.7 Perfil e exclusão de dados (LGPD).
  - Teste: atualiza o perfil; exclusão pede confirmação e desloga.

### Fase 9 — Frontend: área do admin
Ref: FE, API (Admin)

- [x] 9.1 Acesso administrativo e painel.
  - Teste: só o perfil admin entra; demais veem 403.
- [x] 9.2 Clientes e contatos; simulações e dados extraídos (nunca PDFs).
  - Teste: listas paginadas; detalhe exibe os dados extraídos.
- [x] 9.3 Relatórios: visualizar, editar textos explicativos/recomendações, reenviar, recalcular; histórico de versões; resultados calculados somente leitura.
  - Teste: edição cria versão sem alterar resultados; reenvio e recálculo chamam a API.
- [x] 9.4 Tabela de tarifas (base tributária e origem), importação do CSV da ANEEL (com resumo de linhas aceitas e ignoradas) e parâmetros regulatórios.
  - Teste: criar e editar tarifa; importar arquivo de exemplo exibe o resumo; vigência sobreposta, base tributária ausente e CSV inválido exibem o erro da API.
- [x] 9.5 Leads e pedidos de contato.
  - Teste: listagem e filtros básicos.

### Fase 10 — Orçamento
Ref: ORC

- [x] 10.1 **Etapa 1 (agora):** endpoints admin `GET/POST/PUT /admin/quotation-items` para a tabela `quotation_base` (hora de consultoria, diária do analisador, hora de projeto de banco de capacitores).
  - Teste: CRUD restrito ao admin; cliente 403.
- [x] 10.2 **Etapa 1 (agora):** área do admin no frontend (estrutura preparatória, sem regra ativa).
  - Teste: visível só ao admin; edita os valores da tabela.
- [x] 10.3 **Etapa 2 (autorizada):** orçamento em PDF A4 com cabeçalho e rodapé e identificação fictícia da consultoria; itens com quantidades, custos unitários e totais; validade de 30 dias; registro do Engenheiro Eletricista, CREA-SP e ART; envio ao cliente por e-mail somente após revisão e liberação explícita do admin.
  - Teste: criação restrita ao admin gera rascunho com preços congelados e cálculo decimal; prévia gera PDF A4 sem enviar e-mail; liberação sem responsável técnico, CREA-SP ou ART é rejeitada; liberação válida registra a data e validade de 30 dias e envia o PDF ao cliente uma única vez; cliente recebe 403 nas rotas admin; interface permite criar, revisar a prévia e liberar o envio.

### Fase 11 — Segurança e OCR local — encerrada no escopo entregue
Ref: RN-3, RN-4, RN-5, RN-7, §9

**Encerramento em 21/11/2026:** preservar as entregas e os testes historicamente registrados em 11.1–11.5; não reabrir esta fase para implantação ou desempenho. A antiga 11.5 era parcialmente concluída porque reunia implementação local e implantação. Seu escopo abaixo passa a registrar somente a implementação local já entregue; o restante foi transferido para as Fases 12 e 13, sem ser considerado implementado ou homologado em produção.

- [x] 11.1 Checklist de segurança de RN-7 (SQL Injection, XSS e CSP, CORS, rate limiting, acesso a dados de terceiros, upload, logs, dependências).
  - Teste: feature tests cobrem entradas contra SQL Injection e acesso entre usuários; teste de saída confirma escape contra XSS; testes de configuração verificam CSP, CORS e rate limits; testes de upload cobrem tipo, tamanho e quantidade; teste de logs confirma ausência de dados pessoais; `composer audit` e `npm audit` sem vulnerabilidades críticas ou altas sem plano de correção.
- [x] 11.2 Reforço da conta admin (adotado): senha mais forte e segundo fator por TOTP.
  - Teste: com o segundo fator ativo, o login do admin o exige; sem ele, o acesso é negado.
  - Configuração e recuperação local: `php artisan admin:configure-security {email}`; senha com pelo menos 14 caracteres, maiúsculas, minúsculas, números e símbolos, não comprometida. Ativação exige código confirmado e revoga sessões anteriores; segredo criptografado; códigos com janela de 30 segundos e tolerância de um intervalo, sem reutilização. Redefinição de senha preserva TOTP.
- [x] 11.3 Importação automática das tarifas a partir do portal de dados abertos da ANEEL (adotada): rotina agendada que baixa o conjunto de dados, grava a importação como pendente de revisão e só ativa as tarifas após aprovação do admin.
  - Teste: com a fonte simulada, a rotina cria importação pendente; nada é ativado sem aprovação; falha de rede não altera as tarifas vigentes.
  - Operação: `php artisan tariffs:fetch-aneel`, diariamente às 04h no fuso da aplicação; download temporário privado com limite de 256 MiB, recorte de tarifas normais vigentes ou futuras para A4/AS e Azul/Verde, valores sem tributos e conversão de MWh para kWh em decimal. Guarda fonte, hash do recorte e valores para revisão no painel de tarifas. Repetição do mesmo recorte não duplica importações; aprovação explícita registra admin/data e aplica todas as tarifas em transação, sem alterações parciais em caso de conflito.
- [x] 11.4 Teste de ponta a ponta do fluxo completo (Playwright, adotado).
  - Teste: cadastro → verificação → envio → relatório → PDF por e-mail.
  - Executar `cd frontend && npm run test:e2e` após instalar Chromium com `npx playwright install --with-deps chromium` (Node 24+). O navegador usa o build de produção, API/worker reais, seis PDFs sintéticos e captura SMTP local; confere os indicadores, o download e a igualdade do PDF recebido por e-mail. SQLite, cache, arquivos e mensagens ficam isolados em temporários, sem carregar o `.env` do projeto. A navegação interna preserva o token em memória; recarregar manualmente continua exigindo login (D7).
- [x] 11.4A **Escopo de OCR definido; execução incorporada à etapa 11.5.** Esta referência substitui o planejamento anterior restrito a PDFs. A entrada inclui PNG e JPEG diretos, PDFs digitalizados e PDFs híbridos. Ref: RN-3, RN-4, RN-5, RN-7, D1, D4 e D12.
- [x] 11.5 **OCR local e validação do leitor no escopo implementado.**
  - Implementação local e validações já registradas nesta etapa; instalação, testes e roteiro manual no README. Este fechamento não afirma suporte a qualquer layout, leitura de todos os documentos privados nem aprovação de carga ou produção. Implantação → 15.1; documentação final → 15.2; pendências de §9 → 15.3; validações funcionais restantes do leitor → 13.12/15.4.
  - **Leitura:** `InvoiceDocumentReader` compartilhado entre `ImportInvoiceIntoSimulation` e `ProcessSimulation`. Imagens seguem para `InvoiceOcr`/`LocalInvoiceOcr`; PDFs mantêm `SmalotPdfTextParser` como primeira fonte. Acionar OCR se a leitura falhar, faltarem itens de faturamento ou demandas medidas de ponta/fora de ponta indutiva, ou houver aviso de fechamento incompleto. Texto selecionável não dispensa a análise de suficiência.
  - **Fontes e integridade:** Tesseract 5 local (`por+eng`, segmentação por linhas, sem serviços externos); Poppler renderiza uma página por vez a 300 DPI com lado máximo de 4096 pixels. Quadros ENEL com bordas azuis são separados por Python/Pillow e ampliados até 4×, respeitando 20 MP por quadro. O texto completo desses quadros é substituído pelos blocos sem sobreposição; não é concatenado duas vezes. Cada fonte passa pelo leitor da distribuidora e pelas validações atuais. Mesclar objetos normalizados por tipo/componente/posto/natureza/rótulo e ocorrência, nunca concatenar textos ou duplicar lançamentos. Campos e itens coincidentes devem concordar; conflito bloqueia a importação para revisão, sem escolher valores pelo fechamento. Na leitura OCR, aceitar ponto ou vírgula como separador decimal na escala conhecida de cada coluna, sem completar dígitos; a extração nativa permanece estrita. Associar o mês ao quadro Mês/Ano mesmo com textos de colunas adjacentes, sem usar vencimento/emissão como referência. Preservar MTE/UC e zeros à esquerda, demandas, precisão decimal, impostos e créditos negativos como DIC. Não inventar números nem compensar divergências.
  - **Fechamento e revisão:** conferir a soma dos itens após OCR; divergência gera `invoice_billing_total_mismatch` e impede o relatório, no envio sequencial e em lote. Se o OCR de apoio falhar mas houver leitura nativa estruturada, conservar os valores nativos e mostrar `ocr_support_unavailable`; demais validações permanecem obrigatórias. Ausência de demanda medida de ponta mantém indisponível a comparação que depende dela. Duplicidade de arquivo é verificada antes da leitura; mês/unidade e demais erros de negócio são verificados após a extração, sem repetir OCR por causa deles.
  - **Upload e limites:** tipo real por `finfo`, assinatura PDF ou cabeçalho PNG/JPEG e dimensões por `getimagesize`, independentemente do MIME declarado. De 1 a 12 arquivos, 20 MB cada, 120 MB por simulação, 600 páginas totais (imagem conta como uma). Imagens de 300 a 10.000 pixels por lado, até 20 MP. OCR de até 4 páginas por documento, 40 segundos totais por arquivo, um processo por vez por volume privado, uma thread; subprocessos limitados a 768 MiB de espaço de endereçamento, 40 segundos de CPU e 100 MiB de arquivo. Lote reserva 240 segundos para leitura dentro do timeout de 300 segundos; lotes muito lentos devem ser enviados pelo fluxo sequencial. Requisições/proxy precisam permitir ao menos 60 segundos.
  - **Temporários e rastreabilidade:** originais e páginas intermediárias em disco privado; `finally` limpa inclusive falha e timeout do subprocesso. O expurgo diário cobre interrupção abrupta do worker; originais do lote permanecem até sucesso ou falha definitiva, conforme D4. Lock estável privado fora da pasta de documentos limita concorrência no mesmo host/volume. Logs contêm apenas método (nativo/OCR/híbrido), versão do motor e número de páginas; em falha, etapa, motivo e código de saída, nunca texto, imagens ou stderr do processo. Em hosts diferentes, o volume e o lock precisam ser compartilhados.
  - **Validação nesta etapa:** fixtures sintéticas anonimizadas em `backend/tests/Fixtures/ocr/` nos formatos PNG, JPEG, PDF digitalizado, PDF nativo e híbrido com medição em imagem. Comparar todos os campos normalizados com `expected.txt`, incluindo DIC de -R$ 10,25, MTE com zeros, medição de 40/50 kW, tributos e total de R$ 1.189,75. Testar divergência entre fontes, ilegibilidade, falta do motor, limites, timeout, limpeza, importação sequencial/lote e idempotência. `ProvidedInvoiceDocumentsTest` confere também as duas faturas privadas locais em `docs/`, quando disponíveis; não versionar documentos pessoais. Instalação, execução e limitações em `README.md`.

**Estado local de referência para a retomada:** o seletor permite múltiplos arquivos, enviados/lidos/salvos individualmente em sequência, com acompanhamento por arquivo. O texto nativo é a primeira fonte, com OCR de apoio; o OCR tem uma trava exclusiva por host/volume e pode responder “ocupado”. A importação individual e o cálculo das faturas salvas ainda executam dentro da requisição HTTP. A fila `database` atende o fluxo antigo em lote e o envio do e-mail do fluxo atual. O cache local usa arquivos e, nesse registro anterior à 12.2, o projeto estava em `/mnt/c` (ambiente ativo atual: `/home/vpr/projetos/EcoWatt`, branch `fase-13`); não houve teste de carga que comprove cinco usuários simultâneos. Os relatórios online/PDF já exibem empresa e identificação na concessionária (MTE, UC ou equivalente), e o PDF inclui o quadro com quatro componentes de economia e indicação de modalidade quando a comparação está disponível. Esses registros descrevem o código atual, sem concluir tarefas das fases seguintes.

### Fase 12 — Instrumentação, desempenho e preparação do ambiente (encerrada no escopo entregue)
Ref: §1 (D1, D2, D4, D7, D12), RN-3, RN-4, RN-5, RN-7, API (Simulations), FE, 11.5

**Escopo encerrado:** 12.1 e 12.2 entregues; as tarefas pendentes 12.3–12.9 foram transferidas para as Fases 13/14, sem declarar execução. Meta de cinco usuários ainda não comprovada.

- [x] 12.1 **Instrumentação e linha de base antes de otimizar.** Medir recebimento/validação, contagem de páginas, extração nativa, renderização, OCR, persistência, cálculo, geração de PDF e espera na fila. Distinguir início frio de execução aquecida e leitura nativa/OCR/híbrida; registrar duração, tentativas, erros e consumo de CPU/memória no ambiente de medição. Logs sem texto de fatura, números de cliente, dados pessoais ou conteúdo de processos. Mapear consultas e chamadas repetidas antes de alterá-las.
  - Teste: métricas das etapas identificam os principais custos sem expor dados pessoais; executar amostra sintética reproduzível e registrar ambiente, tempos e resultados de referência. Definir metas de latência e vazão antes de avaliar os ganhos; não inventar tempos observados.
  - Entrega em 21/11/2026: instrumentação opcional `PERFORMANCE_METRICS_ENABLED`, etapas correlacionadas sem dados pessoais, CPU/memória, consultas por formato e métricas de tentativa/espera da fila `database`. Amostra sintética e metas no README; medições por etapa em `docs/performance-baseline-12.1.json`. O cenário sequencial não comprova capacidade concorrente.
  - Validação: testes específicos passaram; suíte completa da API com 372 testes aprovados e a amostra opt-in ignorada na execução padrão; 137 testes do frontend aprovados. A amostra executada explicitamente passou, incluindo OCR real, igualdade dos campos, fluxo em fila e limpeza.
- [x] 12.2 **Ambiente local com menor custo de arquivos.** Preparar roteiro de cópia do projeto de `/mnt/c` para o sistema de arquivos Linux do WSL, preservando trabalho não commitado, banco, segredos e caminhos personalizados do OCR. Manter a instalação original disponível até verificar a cópia; não migrar nem sobrescrever o ambiente por efeito automático desta tarefa. Comparar os mesmos cenários de 12.1 antes/depois. Manter somente PostgreSQL em Docker no desenvolvimento.
  - Teste: no destino escolhido, API, frontend, OCR e worker iniciam com dados preservados; testes/build funcionam e resultados comparativos registram eventual ganho ou ausência dele. Se a cópia ainda não puder ser executada, registrar a dependência e manter a tarefa pendente.
  - Preparação em 21/11/2026: roteiro no README e ferramenta `docs/wsl_workspace.py`, com plano somente leitura por padrão, cópia explícita para destino novo, preservação do trabalho local/segredos/OCR e conferência de integridade. Os 10 testes automatizados da ferramenta passaram (59 asserções), usando projetos sintéticos em `/tmp`.
  - Fechamento em 22/11/2026, após autorização explícita: cópia verificada em `/home/vpr/projetos/EcoWatt` (ext4), origem em `/mnt/c` preservada, backup lógico validado, mesmos segredos e PostgreSQL existentes, OCR local redirecionado e 19 jobs pendentes mantidos. API/frontend iniciados no destino e worker validado em fila vazia de teste; o E2E exercitou trabalhos reais com SQLite/SMTP isolados.
  - Validação final: 384 testes da API aprovados (a amostra opt-in foi executada separadamente nas duas pastas, 264 asserções por execução), 137 do frontend, dois E2E (1/12 faturas), build e ESLint aprovados. A fixture E2E ganhou documento sintético reconciliado e medições explícitas; a espera do teste do lote de 12 arquivos foi estabilizada. Leitor, validações e regras de cálculo permanecem iguais.
  - Comparação reproduzível: `docs/performance-comparison-12.2.json` e README. Bootstrap da aplicação: 6.303,867 → 162,128 ms; mediana aquecida do upload nativo: 151,472 → 26,264 ms. Amostra sequencial com duas repetições aquecidas por formato, sem avaliação de p95 ou capacidade concorrente.

### Fase 13 — Extração inteligente, adaptativa e multimodal de faturas de energia elétrica
Ref: §1 (D1, D4, D9, D12, D20–D24), RN-3, RN-4, RN-5, RN-6, RN-7, RC, DB, API, FE, 11.5, Fase 12

**Objetivo:** Plano B como arquitetura preferencial condicionada à prova de conceito 13.2 e aprovação explícita. LLM sob demanda para extrair e propor padrões; PDF/OCR com padrões homologados para reutilização; cálculo exclusivamente determinístico. Nenhuma ampliação comercial automática de distribuidoras. Projetar desde o início para filas, isolamento, limites e idempotência; otimização e carga na Fase 14. Tarefa 13.1 concluída em 26/11/2026; tarefas 13.2–13.12 permanecem pendentes.

- [x] 13.1 **Diagnóstico e avaliação tecnológica.** Mapear leitor, DTOs, validações e componentes reutilizáveis. Comparar provedores multimodais quanto a PDF/imagem, saída estruturada, limites, custo total, latência e retenção de dados. Definir antes do experimento critérios quantitativos de precisão por campo crítico, cobertura, custo e tempo; usar fixtures sintéticas/anonimizadas e não enviar dados reais a terceiros sem autorização e avaliação de privacidade. Registrar baseline e protocolo experimental.
  - Teste: Plano reproduzível com critérios e orçamento aprovados pelo usuário; nenhum segredo ou documento privado versionado; testes de regressão existentes passam.
  - Diagnóstico preparado em 26/11/2026: [avaliação e protocolo](phase-13.1-assessment.md), com mapa do leitor/DTOs/validações, comparação de três provedores em fontes oficiais, corpus e critérios quantitativos propostos; Plano B permanece preferencial e condicionado a 13.2. [Baseline sintética](phase-13.1-baseline.json): 264 asserções aprovadas; regressão API 384 testes aprovados e 1 skip esperado da baseline opt-in, frontend 140 testes, ESLint, build e 2 E2E aprovados. Sem alterações de produção/RC, chamadas de extração externas ou documentos privados novos versionados.
  - Concluída em 26/11/2026 após aprovação explícita do usuário dos critérios/corpus e teto de US$ 20 para a futura PoC (até US$ 15 em API, US$ 3 de rateio local e US$ 2 de encargos; limites e rateio detalhados no protocolo). Teste específico e regressão aprovados conforme registro acima; somente documentação alterada desde a validação. O usuário informou disponibilidade de uma série de 12 faturas ENEL Azul e duas séries de 12 Verde de clientes distintos, ainda não recebidas nem avaliadas. Seu eventual uso será planejado em 13.2, preservando avaliação independente e privacidade; não há autorização implícita de envio externo de dados reais. 13.2 não iniciada; aprovação da arquitetura após a PoC continua obrigatória antes de 13.3.
- [ ] 13.2 **Prova de conceito e decisão de arquitetura.** Comparar leitura atual, LLM integral e Plano B adaptativo em amostra representativa de Grupo A Azul/Verde, PDF nativo, digitalizado e híbrido/imagens. Gerar padrão com uma fatura e validar em documentos independentes, inclusive mudanças de layout e cobranças eventuais ausentes na amostra inicial. Medir precisão contra referência manual, impacto no cálculo, taxa de reutilização, chamadas, custo total (incluindo OCR e tentativas), latência e rejeições. Não usar documentos de teste para ajustar o padrão antes de medir. Manter leitor existente operacional; não implantar a PoC. Aprovação explícita do usuário é condição para avançar a 13.3; se insuficiente, manter tarefa aberta e propor alternativa, inclusive LLM integral.
  - Teste: Resultados por campo e documento, sem aceitação silenciosa de erro crítico, critérios de 13.1 satisfeitos e decisão registrada; suíte de regressão passa.
  - Iniciada em 26/11/2026 após aprovação do planejamento local: [preparação e limites](phase-13.2-local-preparation.md), [inventário anônimo congelado](phase-13.2-local-inventory.json) e ferramenta reproduzível `docs/invoice_corpus_inventory.py`. Quatro pastas fornecidas contêm 46 PDFs distintos/92 páginas, sem duplicatas exatas; metadados indicam 24 Verde e 22 Azul em três unidades, sujeitos à conferência manual. Separação prévia: 3 geração, 6 desenvolvimento e 37 avaliação, sem dividir unidade/mês entre conjuntos. Todos têm texto selecionável; completude e variedade de layouts/formatos não estão homologadas.
  - Validação da preparação: 13 testes sintéticos da ferramenta aprovados, incluindo Smalot real. Sem mudança no leitor/RC, cópia de originais, dados privados novos versionados ou envio externo; custo de APIs US$ 0,00. Referência manual, corpus sintético aprovado, comparação dos três braços/provedores, métricas e regressão de fechamento ainda pendentes; não há credenciais convencionais de API configuradas no ambiente verificado. Manter 13.2 aberta, sem decisão de arquitetura e sem avançar a 13.3.
  - Atualização em 30/11/2026: usuário escolheu iniciar pelo Gemini gratuito antes de qualquer LLM paga. Chave configurada em arquivo privado ignorado pelo Git; consulta oficial `models.list` autenticou com HTTP 200 e disponibilizou `gemini-3.5-flash-lite` (versão `3.5-flash-lite-07-2026`). [Preflight observado](phase-13.2-gemini-preflight.json). A consulta não confirma o tier de faturamento; primeira geração depende da confirmação Free tier. Nenhuma geração, fatura enviada ou chamada paga. Piloto externo somente com dados sintéticos, preservando os limites da 13.1 e os três braços da PoC; demais provedores não avaliados por execução.
  - Documentos privados adicionais em `docs/` foram inspecionados só localmente: seis PDFs de fatura/12 páginas, cinco com texto selecionável e um sem camada de texto (com imagens), sem OCR ou homologação. Não foram incorporados automaticamente ao corpus congelado nem enviados ao Google. 13.2 permanece pendente.
  - Em 30/11/2026, após confirmação explícita do Free tier pelo usuário, o teste sintético inicial passou nos formatos texto, PDF nativo e PNG: 9/9 campos por representação, três chamadas sem retries, 2.494 tokens totais reportados. [Resultados observados](phase-13.2-gemini-synthetic-results.json): 1.414,034 / 1.418,818 / 2.301,806 ms na troca HTTP e validação, sem medir renderização. Custo previsto no tier confirmado: US$ 0,00 (sem conferência independente de faturamento). Ferramenta isolada `docs/gemini_synthetic_probe.py`, dry-run padrão e live opt-in, 25 s/tentativa e 1.024 tokens de saída; 20 testes locais aprovados (7 novos, 13 do inventário). Um documento sintético em três representações não equivale a três amostras independentes: corpus completo, comparação dos três braços, referência manual, impacto financeiro e regressão de fechamento continuam pendentes. Nenhum dado real enviado; manter 13.2 aberta.
  - Em 30/11/2026, próximos passos autorizados: materializado e congelado o corpus sintético de 48 legíveis (6 famílias, 24 Azul/24 Verde; 12 PDF nativo, 12 digitalizado, 12 híbrido, 6 PNG e 6 JPEG) e 12 negativos. Separação 6 geração/12 desenvolvimento/30 avaliação/12 negativos, com 18 avaliações conhecidas e 12 de mudança/cobrança nova. [Pacote de revisão](phase-13.2-synthetic-review.md), [manifesto](phase-13.2-synthetic-manifest.json), [referência completa](phase-13.2-synthetic-reference.json) e [validação](phase-13.2-corpus-validation.json). 29 testes locais aprovados; 48 referências passam DTOs, tolerâncias e conferência de RC-3 existentes, sem banco e sem usar o parser como oráculo. Referência independente ainda não revisada pelo usuário/responsável, conforme item 4 do protocolo aprovado de 13.1; não iniciar medição comparativa antes dessa revisão. Nenhuma nova chamada externa ou alteração nos conjuntos reais/produção; 13.2 continua aberta.
  - Em 30/11/2026, o usuário revisou o pacote e confirmou a referência: “Revisei e confirmo a referência”. [Certificado vinculado aos hashes congelados](phase-13.2-reference-approval.json). Medição dos três braços autorizada, somente com sintéticos e Gemini Free tier; [método e execução](phase-13.2-comparison.md). Instrumentação isolada com 39 testes locais aprovados; leitor e cálculo de produção preservados. Aprovação da referência não equivale à aprovação de arquitetura.

  - Comparação sintética encerrada em 30/11/2026, sem alterar a aplicação: [relatório e plano da próxima rodada](phase-13.2-comparison.md), [resumo](phase-13.2-comparison-summary.json), [180 resultados](phase-13.2-comparison-results.json), [tentativas](phase-13.2-comparison-attempts.json). Atual/integral/adaptativo: 10/30, 0/30 e 0/30 avaliações corretas e aceitas; 11/12, 12/12 e 12/12 negativos rejeitados. Plano B: 0/18 conhecidos reutilizados corretamente; cinco padrões estruturais não passaram replay funcional da própria geração. 10/10 snapshots financeiros aceitos do atual iguais à referência. Critérios de cobertura/reutilização não atendidos, custo total inconclusivo; não há homologação. 184 solicitações incluindo histórico (60 contagens comuns + 120 inferências + quatro anteriores), sem retries; dois HTTP 503 e nenhuma quota 429. Free tier esperado US$ 0,00, sem auditoria de faturamento. Restam 16 dentro do teto atual do provedor; preservar contabilidade privada e exigir revisão de limite antes de outra rodada completa. 42 testes locais e regressão API (384 aprovados/1 opt-in ignorado), frontend (140), lint/build e 2 E2E aprovados; nenhuma mudança de RC/D1–D24. Manter 13.2 aberta: desenvolver contrato semântico e roundtrip de padrões com geração/desenvolvimento, depois nova avaliação independente/revisada. Não reutilizar avaliação observada para alegar melhora cega, não ampliar chamadas ou avançar a 13.3 automaticamente.

  - Em 05/12/2026, após autorização para a próxima etapa do plano de correção: [preparação offline v2 e proposta da próxima rodada](phase-13.2-offline-preparation-v2.md), [evidências](phase-13.2-offline-development-v2.json). Contrato experimental mais restrito, validação semântica, admissão de padrão condicionada a roundtrip da própria geração e preservação de avisos do backend; nenhum contrato de produção/RC alterado. 18/18 fixtures manuais de geração/desenvolvimento e snapshots financeiros iguais; 6/6 roundtrips com validação PHP real. Não são saídas novas da LLM nem avaliação cega: 36 respostas antigas e cinco candidatos continuam recusados; avaliação v1 observada bloqueada para novo ensaio. 61 testes locais e regressões API (384 aprovados/1 opt-in ignorado) e frontend (140) aprovados. Zero novas chamadas e livro privado inalterado em 184; limites ativos continuam 200/provedor e 100/braço, com atribuição das contagens comuns. Proposta ainda não aprovada: 400 solicitações Gemini acumuladas e 200 por braço, mantendo teto global 600, Free tier e orçamento US$ 20; primeira passada nova de até 180 chamadas, com nova referência independente congelada e revisada antes de medir. Não ampliar os limites, chamar APIs para a nova rodada ou avançar a 13.3 por efeito automático desta preparação.

- [ ] 13.3 **Contrato de dados universal.** Preservar DTOs e RN-5/RN-6/RC; definir JSON Schema versionado para extração e evidências de localização (página, seção, campo, sem guardar originais). Distinguir ausência comprovada, zero explícito, ilegível, não identificado e não aplicável. Não converter desconhecido em zero. Normalização decimal e semântica determinística; sem cálculos regulatórios pela LLM.
  - Teste: Rejeitar esquema inválido, campos ambíguos e valores inventados; fixtures produzem os mesmos dados e cálculos existentes.
- [ ] 13.4 **Integração LLM multimodal.** Interface independente de fornecedor, primeiro adaptador conforme 13.2; entrada PDF nativo/digitalizado/híbrido, PNG/JPEG conforme capacidade validada; saída estruturada, timeout, erros, limite de tentativas e orçamento estrito desde a primeira chamada; credenciais fora do Git, testes com mocks por padrão. Preparar interfaces para filas e idempotência sem migrar todo o fluxo nesta fase.
  - Teste: Mocks cobrem sucesso, indisponibilidade, respostas inválidas, limites e ausência de credencial; integração real somente opt-in dentro do orçamento autorizado.
- [ ] 13.5 **Geração de padrões declarativos.** LLM extrai dados da fatura desconhecida e propõe padrão JSON restrito: assinatura estrutural sem valores pessoais, âncoras, seções, rótulos/sinônimos, colunas, coordenadas relativas quando úteis, escalas, unidades e itens opcionais. Não executar código produzido pela LLM; limitar expressões regulares, tamanho e operações. Não inferir ausência de cobrança a partir de uma única amostra.
  - Teste: Padrão interpreta valores diferentes, reconhece cobrança eventual ou sinaliza desconhecido; rejeita instruções/código não autorizados.
- [ ] 13.6 **Biblioteca central de padrões.** PostgreSQL: padrões globais sem dados de clientes, classificados por distribuidora, modalidade, subgrupo quando pertinente, assinatura e versão. Estados candidato/homologado/desativado; revisão administrativa, trilha de auditoria e rollback; deduplicação e proteção contra gravações concorrentes. Candidatos isolados do uso global até homologação. Não guardar originais, texto integral, identificadores ou valores da fatura na biblioteca.
  - Teste: Usuários distintos reutilizam somente padrões homologados; candidato inválido não é publicado; versão anterior recuperável e isolamento comprovado.
- [ ] 13.7 **Interpretador universal.** Reaproveitar Smalot, Tesseract, Poppler e ferramentas atuais quando suficientes. Aplicar regras declarativas a texto e geometria disponível; identificar assinatura e rejeitar seleção ambígua; preservar leitores existentes como referência durante transição. Não exigir parser novo em código para cada padrão suportado.
  - Teste: Mesmo interpretador lê layouts distintos com padrões diferentes; nativo suficiente dispensa OCR; imagem/digitalizado preservam precisão ou falham com segurança.
- [ ] 13.8 **Orquestração adaptativa.** Identificar padrão homologado, extrair convencionalmente e validar; acionar LLM se padrão desconhecido, ambíguo ou leitura insuficiente. Validar também dados da LLM e gerar candidato quando pertinente; falha definitiva clara sem loops. Reutilizar padrão candidato no mesmo lote somente em avaliação controlada com verificação independente; nunca aceitar globalmente por uma única fatura. Distinguir erro de leitura, indisponibilidade externa e regra de negócio. Evitar OCR/chamadas redundantes e manter fluxo atual até homologação.
  - Teste: Lote com dois layouts e cobrança nova é interpretado ou rejeitado com segurança; chamadas e motivos registrados; falhas não contaminam dados válidos.
- [ ] 13.9 **Validação determinística.** Preservar tolerâncias e motor RC; conferir campos, unidades, postos, demanda medida/contratada/faturada/ultrapassagem, UFER/UFDR versus DMCR, tributos e fechamento. Reconciliação matemática não basta para comprovar classificação. Bloquear relatório com campo crítico incerto; sem ajuste para forçar fechamento.
  - Teste: Erros semânticos mesmo com total correto, divergências e omissões deliberadas são detectados; regressão decimal passa.
- [ ] 13.10 **Homologação e evolução de padrões.** Exigir amostras independentes com valores e cobranças variados, critérios de 13.1, revisão explícita e métricas de sucesso por versão. Detectar degradação, suspender padrão defeituoso, identificar leituras afetadas e orientar reenvio conforme D12. Sem publicação automática baseada apenas em confiança declarada pela LLM.
  - Teste: Padrão que só funciona na amostra inicial não é homologado; promoção, suspensão e rollback auditáveis.
- [ ] 13.11 **Segurança, privacidade e LGPD.** Antes de qualquer uso real, avaliar base legal, termos, transferência internacional quando aplicável, retenção e uso para treinamento do fornecedor; minimizar dados enviados, limitar acesso, excluir temporários conforme D1/D4 e não guardar prompts/respostas integrais em logs. Tratar documento como entrada não confiável, impedir prompt injection, execução de instruções e exposição de segredos. Sem admin acessar originais. Revisar política com assessoria antes de produção.
  - Teste: Testes de isolamento, limpeza, instruções maliciosas e falhas externas; avaliação e autorização documentadas antes de dados pessoais externos.
- [ ] 13.12 **Homologação funcional.** Comparar resultados com referência manual e leitor atual, incluindo Azul/Verde, layouts alterados, PDFs digitalizados/híbridos e imagens; reavaliar PDF de julho/2026 se disponível privadamente. Validar por distribuidora antes de habilitar comercialmente; D9 permanece para não suportadas. Registrar cobertura, limitações, custo e desempenho observados. Preservar RC e regressão; decidir transição sem remover leitor funcional antes de aprovação.
  - Teste: Critérios de 13.1 atendidos, zero erro crítico silencioso no conjunto de homologação, rejeição segura de ilegíveis, regressão completa e aprovação registrada; casos faltantes mantêm limitações explícitas.

### Fase 14 — Desempenho, concorrência e controle operacional
Ref: §1 (D1, D2, D4, D7, D12, D20–D24), RN-3, RN-4, RN-5, RN-7, DB, API, FE, Fases 12 e 13

**Objetivo:** validar cinco usuários simultâneos (até 60 documentos recebidos, não 60 chamadas LLM simultâneas). Preservar precisão, privacidade e regras de cálculo. Fila `database` inicialmente; Redis ou infraestrutura adicional só mediante necessidade medida. Limites e idempotência básicos já são requisitos de projeto da Fase 13.

- [ ] 14.1 **Um protocolo ativo por usuário.** Substituir limite atual de três por um protocolo ativo (incluindo estados em processamento); excluir o anterior antes de iniciar nova simulação, mediante confirmação. Não apagar protocolos legados automaticamente; bloquear novos até regularização. Preservar consulta/download/revisões/recálculo sem nova extração; manter autorização, expurgo e integridade de jobs.
  - Teste: Requisições concorrentes não criam segundo protocolo; exclusão/cancelamento seguros; legados preservados e frontend/API coerentes.
- [ ] 14.2 **Controle de custos e utilização LLM.** Limites configuráveis por usuário/período, tentativas por documento e orçamento global diário/mensal; registrar chamadas, tokens, custo estimado e confirmado quando disponível, inclusive falhas cobradas. Reservas atômicas antes do envio; contadores não zeram ao excluir protocolo; exceções administrativas auditadas e limitadas. Definir valores após benchmark, com aprovação; sem custo ilimitado durante PoC. Minimizar dados e respeitar exclusão de conta e retenção legal.
  - Teste: Exclusão de protocolo e concorrência não contornam limites; orçamento esgotado bloqueia novas chamadas com mensagem clara; recálculo/download não cobram nova leitura.

- [ ] 14.3 **Leitura individual assíncrona com estado por arquivo.** Tirar extração adaptativa (PDF/OCR/LLM) da requisição de importação: validar a entrada, guardar o original em temporário privado e enfileirar a leitura, retornando identificador e estado rapidamente. Definir persistência e contrato dos estados por arquivo (aguardando, lendo, concluído e falha), adaptar API/documentação/frontend e manter os dados de progresso ao retomar o envio. Impedir simulação enquanto houver leitura pendente; preservar limites agregados, duplicidade por hash/mês, unidade consumidora e isolamento entre clientes. Tratar novas tentativas, cancelamento/remoção, exclusão da simulação e jobs repetidos com idempotência. Reter originais só durante processamento/novas tentativas, limpando após sucesso, falha definitiva ou cancelamento, conforme D1/D4.
  - Teste: um OCR artificialmente lento não mantém a requisição aberta até terminar; outro cliente consegue consultar o sistema durante a leitura. Jobs duplicados não duplicam lançamentos; concorrência não ultrapassa os limites do envio; falhas aparecem por arquivo; retomada, remoção, autorização, limpeza e fluxo sequencial/lote continuam corretos. Cobrir a nova jornada em teste de ponta a ponta.
- [ ] 14.4 **Concorrência controlada e espera automática no OCR e LLM.** Controlar slots independentes para OCR e LLM, rate limits do provedor, orçamento e backoff com jitter; reservar orçamento atomicamente antes da chamada, evitar duplicidade por idempotência quando suportada e tratar cobrança incerta sem reenvio automático indiscriminado. Coordenar aprendizagem concorrente do mesmo layout sem compartilhar dados de clientes. Separar o atendimento HTTP dos processos de leitura, cálculo e e-mail. Começar com um processo dedicado ao OCR e aumentar apenas após medir CPU/memória; preservar limites atuais por documento. Substituir o erro transitório de leitor ocupado por espera/reagendamento com limite e estado visível, sem considerar ocupação uma fatura inválida. Não remover a trava global nem iniciar vários workers OCR sem definir como os slots e os arquivos temporários serão isolados/compartilhados. Prever distribuição justa entre clientes e evitar que um lote monopolize a fila. Compatibilizar timeout, prazo de nova tentativa e expiração dos locks.
  - Teste: dois clientes enviam imagens simultaneamente, ambos concluem sem erro de ocupação e a quantidade de OCRs ativos respeita o limite. Verificar nova tentativa, timeout real, reinício do worker, liberação de slot/lock, limpeza de órfãos e ausência de processamento duplicado. Navegação e e-mails não ficam presos atrás de um lote OCR.
- [ ] 14.5 **Otimização da leitura adaptativa.** Medir taxa de reutilização de padrões, custo real por fatura/protocolo, latência por mecanismo e evitar chamadas LLM redundantes; manter validação por documento. Reaproveitar contagem de páginas e informações já extraídas na mesma importação, evitando analisar integralmente o PDF repetidas vezes. Revisar suficiência nativa por modalidade/layout suportado, sem exigir postos inexistentes nem dispensar medições necessárias. Conferir motor/idiomas na inicialização ou em verificação de saúde, evitando executar `tesseract --version` a cada arquivo. Avaliar custo da renderização e dos recortes sem reduzir qualidade ou enfraquecer a validação para ganhar velocidade.
  - Teste: fixtures nativas suficientes não acionam OCR; PDFs digitalizados e híbridos continuam recebendo o apoio necessário. Todos os campos, tributos, créditos, zeros à esquerda e avisos permanecem equivalentes; divergências continuam bloqueadas. Comparar chamadas, duração e consumo com 12.1, incluindo Azul e Verde, timeout e motor indisponível.
- [ ] 14.6 **Cálculo e acesso ao banco sob concorrência.** Medir o cálculo das faturas já salvas e avaliar sua transferência para fila para manter a resposta HTTP curta, com progresso e idempotência. Reduzir consultas repetidas e o tempo em transações/locks sem perder consistência entre entradas, relatório e versão de tarifas/parâmetros. Otimizar persistência e consultas somente onde as medições apontarem custo. Separar envio de e-mail e geração do anexo do caminho crítico da conclusão.
  - Teste: cálculos simultâneos de clientes diferentes preservam resultados decimais e isolamento; cliques/reentregas repetidos não duplicam relatórios, versões ou e-mails. Medir consultas e tempo dos locks; testes do motor e das APIs continuam passando; o relatório fica consistente quando houver falha ou alteração concorrente.
- [ ] 14.7 **Cache e tráfego da interface.** Avaliar cache de consultas recorrentes (distribuidoras, tarifas/parâmetros por vigência/versão) e reutilização de PDFs por revisão do relatório e dados do cabeçalho. Invalidar em recálculo, edição de textos, alteração de empresa/identificador ou mudança do gerador; prévias administrativas não podem sobrescrever o PDF definitivo. Cache privado por cliente/recurso, expurgado com a simulação e na exclusão da conta, sem reter faturas originais. Ajustar polling para evitar requisições sobrepostas e trabalho desnecessário quando a aba estiver oculta ou o processamento encerrado; preservar carregamento sob demanda já existente.
  - Teste: acessos repetidos reaproveitam trabalho e alterações invalidam o resultado; nenhum cliente recebe PDF/dados de outro. Expurgo/exclusão removem caches; reabrir a página atualiza o progresso corretamente e a contagem de requisições respeita os limites da API.
- [ ] 14.8 **Monitoramento operacional e econômico.** Registrar métricas por mecanismo, versão de padrão, resultado, tempo, tentativas, tokens quando fornecidos e custo estimado/real em decimal; painel admin agregado sem dados pessoais, alertas de orçamento, falha e degradação. Não guardar documentos nem prompts completos.
  - Teste: Indicadores conferem com eventos; falhas e limites geram alertas; acesso exclusivo de admin e logs sem conteúdo sensível.

- [ ] 14.9 **Teste de carga reproduzível com 1, 3 e 5 usuários simultâneos.** Usar ambiente e contas sintéticas isoladas, sem atingir o banco restaurado ou enviar e-mails reais. Misturar navegação, upload de PDF nativo, imagem/OCR e híbrido, padrões conhecidos/desconhecidos, chamadas LLM simuladas e amostra real opt-in com orçamento, cálculo e download. Incluir o cenário de cinco clientes com até doze documentos cada (60 documentos no total), respeitando rate limits e limites do envio. Medir latências mediana/p95, espera e vazão da fila, tempo total por simulação, CPU, memória, banco, custos, chamadas LLM, erros e timeouts; distinguir fila esperada de falha.
  - Teste: cenário reproduzível verifica autorização, integridade, conclusão dos trabalhos aceitos, limpeza e recuperação de falhas. Comparar com 12.1 e com metas definidas antes da execução. Publicar ambiente, recursos, número de workers, gargalos, resultados e capacidade efetivamente observada; se cinco usuários não cumprirem as metas, registrar ajustes e manter a tarefa aberta.
- [ ] 14.10 **Preparação de desempenho para produção — consolidar aqui, sem duplicar na Fase 15.** Definir atendimento HTTP concorrente (por exemplo Nginx/PHP-FPM), frontend compilado, OPcache/caches de produção, limites de processos e memória, supervisão e reinício dos workers, filas separadas e verificação de saúde. Compatibilizar limites/timeouts do proxy, PHP, OCR, LLM e jobs; avaliar Redis somente se os testes justificarem. Registrar configuração de referência e dimensionamento a partir de 14.9. A aplicação pública e a conteinerização completa são responsabilidade de 15.1; esta tarefa prepara e valida a configuração em ambiente isolado.
  - Teste: configuração de referência atende às metas em ambiente de homologação isolado, inicia os processos necessários e recupera um worker interrompido sem perder trabalhos nem duplicar resultados. Não usar `artisan serve`/Vite de desenvolvimento como evidência de capacidade de produção. Configurações e medições ficam documentadas para a execução de 15.1.

### Fase 15 — Implantação e pendências finais
Ref: Fases 13 e 14 (especialmente 13.12 e 14.10), RN-3, RN-7, §9

**Origem e escopo:** receber o que não foi entregue na Fase 11. Desempenho, filas, caches, concorrência, supervisão e testes de carga pertencem à Fase 14; aqui apenas utilizar suas entregas na implantação. Não recriar essas tarefas nem considerá-las concluídas por haver configuração local. Preservar a ordem abaixo; 15.4 confirma as validações funcionais em produção controlada. Não liberar acesso público até resolver bloqueios regulatórios, jurídicos, de privacidade e segurança de 15.3/15.4.

- [ ] 15.1 **Implantação completa** (transferida do subitem de implantação da antiga 11.5). Conteinerização de API e frontend, HTTPS, motor OCR/idiomas e Python/Pillow instalados, configuração segura do provedor LLM, limites de orçamento e biblioteca de padrões homologados, temporário privado com acesso pelos processos que o utilizam, agendador de expurgo/limpeza e conta admin por comando próprio. Aplicar a configuração de desempenho aprovada em 14.10, preservando novas tentativas e privacidade. Não transportar os binários locais de `backend/storage/ocr-local/` para produção.
  - Teste: `docker compose` de produção sobe a aplicação em ambiente limpo; HTTPS, leitura adaptativa dos formatos homologados, fallback LLM autorizado, cálculo, relatório/PDF, e-mail, novas tentativas, expurgo e limpeza funcionam; o seeder de testes não roda em produção. A validação local do OCR não conclui a implantação.
- [ ] 15.2 **README de implantação e documentação final** (antiga 11.6). Documentar instalação, variáveis sem segredos, comandos, atualização, recuperação e operação; reconciliar API e frontend com os contratos entregues na Fase 14. Referenciar o roteiro e a configuração de desempenho de 14.10, sem duplicar tarefas.
  - Teste: seguir o README num ambiente limpo, iniciar todos os serviços e executar o fluxo documentado sem etapas implícitas; links e comandos válidos e nenhum segredo versionado.
- [ ] 15.3 **Fechar pendências de §9** (antiga 11.7). Conferir o que ainda depende de REN 1000, planilhas, fonte ANEEL, textos jurídicos e dados comerciais/técnicos. Preservar itens já conferidos; não presumir uma pendência resolvida só porque parte do recurso existe no código. Alterações em RC/D1–D24 exigem confirmação conforme as regras do projeto.
  - Teste: cada item de §9 resolvido com evidência e testes aplicáveis, ou registrado como decisão explícita com limitação/dependência. Pendências que impeçam liberação continuam identificadas.
- [ ] 15.4 **Validação funcional final do leitor e limitações remanescentes de 11.5.** Confirmar em ambiente de produção controlado as entregas de 13.12 e reavaliar documentos/layouts ainda não homologados, incluindo o PDF digitalizado de julho/2026 mencionado no README, sem prometer leitura de imagens ilegíveis. Classificar suporte confirmado, rejeição segura e necessidade de nova cópia; registrar o que continuar fora do escopo. Manter documentos privados fora do Git e gerar fixtures anonimizadas quando necessário. Os testes de carga e os ajustes de velocidade continuam na Fase 14.
  - Teste: campos e itens dos documentos legíveis suportados conferidos com a origem; documentos não suportados/ilegíveis retornam erro claro sem inventar números, gerar relatório indevido ou deixar temporários. Executar a regressão aplicável e registrar casos pulados por falta de documentos/motor; atualizar as limitações reais do README.
- [ ] 15.5 **Backup e continuidade operacional.** Incluir biblioteca e versões dos padrões, parâmetros, tarifas e dados autorizados na estratégia de backup criptografado, acesso restrito, retenção e recuperação; não incluir originais ou segredos em Git. Testar restauração isolada, indisponibilidade LLM, rollback e expurgo compatível com LGPD.
  - Teste: Restauração verificável de padrões e dados autorizados; recuperação sem duplicar trabalhos nem reintroduzir dados excluídos indevidamente; procedimento documentado.

## 3. Regras de negócio (RN)

**RN-1 Perfis.** Cliente: só o próprio cadastro, envio de faturas, simulações e relatórios. Admin: acesso total (usuários, dados extraídos, tarifas, parâmetros, edição de relatórios, estrutura de orçamento). O admin nunca vê PDFs.

**RN-2 Autenticação.** E-mail confirmado por código numérico antes do primeiro login. Senha: mínimo 10 caracteres, letras e números, confirmação, bloqueio de senhas comuns ou vazadas; hash Bcrypt. Sanctum Bearer, 2 h fixas; logout revoga. Recuperação por link de uso único. Reenvio de código com expiração e limite de tentativas. Rate limiting em login, códigos e upload.

**RN-3 Privacidade (LGPD).** Evolução planejada: D22/D23 e 14.1–14.2 definem protocolo único e limites; D24/13.11 exigem avaliação antes de envio externo, descarte dos originais e minimização de dados.  Aceite explícito dos termos, gravando data, hora, IP e versão em `consents`. Política de Privacidade e Termos de Uso publicados (texto validado por assessoria jurídica). Exclusão de dados a pedido. PDFs ficam só em temporário, em disco privado compartilhado entre API e worker, e são apagados logo após a extração, também em falha. Simulações expiram em 180 dias; a conta permanece.

**RN-4 Entrada de faturas.** Evolução planejada (14.3): fila individual, estados por arquivo, retomada, cancelamento e idempotência; limites atuais permanecem.  PDF, PNG ou JPEG, de 1 a 12 por simulação (ideal 12 faturas mensais para cobrir um ciclo anual; 1 fatura permite uma avaliação inicial), até 20 MB por arquivo, 120 MB por simulação e 600 páginas no total. Campos: nome da empresa (obrigatório), CNPJ (opcional), distribuidora, potência do transformador em kVA (opcional), endereço da empresa e checkbox “endereço da subestação é o mesmo da fatura” (se desmarcado, informar o alternativo).

**RN-5 Extração.** Evolução planejada na Fase 13 (condicionada a 13.2): padrões declarativos homologados, PDF/OCR convencional e LLM sob demanda; validação determinística, sem converter campo não identificado/ilegível em zero. Ausência de item só equivale a zero quando comprovada. Estado atual: um leitor por distribuidora (`parser_key`); hoje só ENEL; ler qualquer layout é meta futura. Técnica: texto nativo do PDF com SmalotPdfTextParser; OCR local direto em PNG/JPEG e como apoio nos PDFs digitalizados/híbridos, conforme 11.5; foco no quadro de faturamento. Campos por fatura: mês de referência; unidade consumidora; subgrupo e modalidade; demanda contratada e medida (ponta e fora de ponta na Azul; única na Verde); consumo ativo em kWh (ponta e fora de ponta); para cada item de demanda e de consumo (TE e TUSD): quantidade, preço unitário com tributos, tarifa unitária sem tributos (coluna “Tarifa unit”), valor, PIS/COFINS, base de cálculo e alíquota do ICMS e valor do ICMS; quantidades e valores faturados de ultrapassagem; valor, PIS/COFINS, base e alíquota de ICMS da demanda ociosa, quando a linha existe (quantidade e preço unitário só se a linha os trouxer; na ENEL, as linhas “DEMANDA LEI ESTADUAL 16.886/18” vêm sem eles e a ordem física pode listar fora de ponta antes de ponta, sendo resolvidas por matching determinístico com o valor esperado conforme RC-1a); consumo reativo (UFER), discriminado em ponta indutivo, fora de ponta indutivo e madrugada/fim de semana capacitivo; item faturável de demanda reativa excedente, se houver, reconhecendo os rótulos “UFDR”, “Demanda Reativa Excedente”, “DUR” ou “Demanda Reativa Indutiva/Capacitiva”; valor total pago (incluindo COSIP e encargos municipais para refletir o boleto real). DMCR é leitura técnica da memória do medidor, não é item faturável e não deve ser extraída para a simulação nem tratada como cobrança. A proporção da demanda ociosa `r` é obtida pela tributação da linha ociosa, ou pelo preço unitário quando existir (RC-1a). A tarifa sem tributos e a tributação de cada item são a base do fator `k` (RC-1c). A tarifa de ultrapassagem é derivada (2× a tarifa de demanda); se a fatura a trouxer, serve de conferência. A demanda reativa excedente usa a tarifa de demanda correspondente ao posto (ponta/fora de ponta ou única na Verde); o consumo reativo usa as tarifas de consumo ativo correspondentes aos postos ponta/fora de ponta. Consumo e tarifas TE/TUSD são usados na comparação de modalidade Azul × Verde, mas não representam economia por redução de consumo. Fora do escopo: bandeira tarifária, perdas, impostos e taxa municipal. Item comprovadamente ausente na fatura = 0 (“sem ocorrência no período”); campo ilegível ou não identificado não é ausência comprovada. Validações: presença do valor total pago e coerência de quantidades, tarifas e valores extraídos (tolerância absoluta de até R$ 5,00 por item na comparação quantidade × preço unitário com o valor faturado, sem alterar os valores originais; ICMS mantém R$ 0,01); campos obrigatórios; mês duplicado; mesma unidade consumidora; 1 a 12 arquivos. Erros de validação da requisição respondem 422 antes de enfileirar; falhas de extração após enfileirar atualizam a simulação para `failed` e disponibilizam erro por arquivo em `/status`. Logs sem dados pessoais; cliente pode reenviar.

**RN-6 Nomenclatura interna padrão.** Os leitores normalizam os rótulos específicos de cada distribuidora para os conceitos abaixo. Os nomes apresentados são rótulos ENEL ou variações identificadas; não se presume que outras distribuidoras usem os mesmos termos.

| Rótulo ENEL / variação reconhecida | Conceito interno | Uso |
|---|---|---|
| Demanda Contratada (Ponta e Fora de Ponta) | Demanda contratada (Dc) | kW. Azul: ponta e fora de ponta; Verde: única. |
| Demanda Registrada (Medida) | Demanda medida (Dm) | Maior potência ativa do ciclo (kW). |
| Demanda de Ultrapassagem | Ultrapassagem de demanda | Quantidade e valor faturado; tarifa derivada pelo cálculo (2×); se extraída, usada na conferência. |
| Demanda ociosa (na fatura ENEL pode aparecer como DEMANDA LEI ESTADUAL 16.886/18) | Parcela não utilizada da demanda | Demanda contratada não consumida. Valor, PIS/COFINS e tributação (ICMS 0%) são extraídos; quantidade e preço unitário, só se a linha os trouxer. A tributação dá a proporção `r` (RC-1a). |
| UFER (Ponta Indutivo / Fora de Ponta Indutivo / Madrugada ou Fim de Semana Capacitivo) | Consumo reativo excedente | Valor/quantidade faturados; valoração usa as tarifas de consumo ativo correspondentes. |
| UFDR (normalizado como Demanda Reativa Excedente; também pode aparecer como DUR ou Demanda Reativa Indutiva/Capacitiva) | Demanda reativa excedente faturável | Se houver cobrança, valor faturado; valoração usa a tarifa de demanda correspondente. DMCR é leitura da memória do medidor, não um item faturável. |
| Consumo Ponta / Fora de Ponta (TE e TUSD) | Consumo ativo (Ca) | kWh valorados pelas tarifas TE e TUSD; usados na comparação Azul × Verde. |

**RN-7 Segurança (API e frontend).**

Evolução planejada: requisitos de 13.11/D24, incluindo segurança do adaptador LLM, proteção contra instruções de documentos, limites de execução, minimização e logs sem conteúdo sensível.

- SQL Injection: Eloquent ou Query Builder com bindings; nunca concatenar SQL; toda entrada validada por Form Requests.
- XSS: saídas escapadas, cabeçalhos de segurança e CSP; o frontend nunca renderiza HTML não confiável.
- CORS restrito ao domínio do frontend; HTTPS obrigatório em produção.
- Autorização por policies: cliente só acessa os próprios recursos (evitar acesso por troca de ID); rotas admin só para admin.
- Mass assignment: modelos com campos permitidos explícitos.
- Upload: validar tipo real (PDF, PNG ou JPEG; dimensões e limites de OCR conforme 11.5), até 20 MB por arquivo, 120 MB por simulação e 600 páginas no total; temporário em disco privado, fora de diretório público; nunca executar.
- Logs sem dados pessoais; segredos só no `.env`; `composer audit` e `npm audit`.
- Observar o OWASP Top 10 (CSRF com cookie, enumeração de usuários no login e na recuperação de senha).

## 4. Regras de cálculo (RC)

Na importação, a tolerância autorizada é de até R$ 5,00, inclusive, tanto por lançamento (quantidade × preço versus valor faturado) quanto entre a soma dos itens e o total da fatura, sem modificar quantidade, preço ou valor faturado. Preços informativos dos lançamentos `ENERGIA ACL` não bloqueiam a importação quando há dedução correspondente, pareada uma a uma, com mesma quantidade, preço, tarifa, tributos, posto e valor absoluto, ICMS zerado e saldo líquido zero; pares incompletos ou divergentes continuam sob validação normal. A tolerância de ICMS permanece R$ 0,01. Essas condições tratam a leitura e não alteram as fórmulas de simulação.

**RC-0 Princípios.** Cálculo no backend, determinístico, em decimal (nunca ponto flutuante). Tarifas mantêm 5 casas decimais; grandezas de demanda (kW), consumo (kWh) e energia reativa (kVArh) mantêm 3 casas decimais, conforme a fatura ENEL; a proporção `r` mantém 6 casas; valores monetários resultantes de multiplicações e somas são expressos com 2 casas decimais. Arredondar cada valor monetário calculado para centavos pelo método half-up antes de somar os itens; totais são a soma dos valores já arredondados. O motor trabalha na base “com tributos” (preço unitário da fatura). `tariffs.includes_taxes` indica a base de cada tarifa: `true` para preço com tributos e `false` para tarifas importadas da ANEEL, que são convertidas pelo fator `k` (RC-1c). Parâmetros nacionais em `regulatory_parameters`, editáveis pelo admin, nunca fixos no código: tolerância 5%, multiplicador de ultrapassagem 2, fator de potência de referência 0,92 e reserva da demanda ociosa 18%. A proporção da demanda ociosa vem da fatura (RC-1a); não há flag nem tabela de ICMS por UF na versão 1. Reativos e ultrapassagem devem existir e ser testados com dados sintéticos, mesmo que as faturas reais não tenham essas cobranças.

**RC-1 Faturamento da demanda** (por mês e por posto; Azul: ponta e fora de ponta; Verde: única). T = tarifa de demanda do posto; `r` = proporção da demanda ociosa (RC-1a).

| Condição | Custo |
|---|---|
| Dm ≤ Dc | `Dm·T + (Dc − Dm)·T·r` |
| Dc < Dm ≤ 1,05·Dc | `Dm·T` (tarifa normal, sem multa) |
| Dm > 1,05·Dc | `Dm·T + (Dm − Dc)·2·T` |

Exemplos (Dc = 100 kW, `r` = 0,82): Dm 80 → 96,4·T; Dm 105 → 105·T; Dm 120 → 160·T. Com `r` = 1: Dm 80 → 100·T. Acima da tolerância, a cobrança normal pela demanda medida é acrescida da ultrapassagem sobre todo o excedente da contratada (REN 1000/2021, arts. 294 e 301).

**RC-1a Proporção da demanda ociosa (`r`).** As linhas de demanda ociosa (“DEMANDA LEI ESTADUAL 16.886/18” na ENEL SP) podem vir sem quantidade e sem preço unitário, só com valor, PIS/COFINS e ICMS 0%. `r` é obtido, por mês e posto, na seguinte ordem:
1. **Pela tributação (fonte principal):** `r` = 1 − alíquota de ICMS das linhas normais de demanda do mesmo mês, quando a linha ociosa traz base de ICMS e alíquota 0%. Confirmação: o PIS/COFINS% da linha ociosa deve ser ≈ PIS/COFINS% das linhas normais ÷ (1 − ICMS) (fixture ENEL: 4,49% ÷ 0,82 ≈ 5,48%), com tolerância de 0,02 ponto percentual; sem confirmação dentro da tolerância, avisar.
2. **Pelo preço unitário, se a linha o trouxer:** `r` = preço unitário com tributos da demanda ociosa ÷ preço unitário com tributos da demanda normal do mesmo posto.
3. **Reserva:** `idle_demand_discount_fallback` (padrão 18%, `r` = 0,82), com aviso, quando nenhuma das duas formas revelar `r`.
- Meses sem a linha ociosa usam o `r` do mesmo período tarifário (uma mudança de tarifa, como o reajuste anual, inicia novo período); sem mês revelador no período, usa-se o `r` do período mais próximo no tempo.
- Se há meses com Dm < Dc e nenhuma linha ociosa na série, e o leitor reconhece essa linha para a distribuidora, a cobrança é integral: `r` = 1.
- Associação aos postos: as duas linhas ociosas da ENEL têm o mesmo rótulo e não indicam o posto, e sua ordem física no documento pode vir invertida (por exemplo, listando Fora de Ponta antes de Ponta). O leitor calcula o valor esperado de cada posto: `V_esperado = (Dc − Dm) × Preço_unit_normal_com_tributos × r`. O leitor realiza o matching determinístico biunívoco com os valores faturados das linhas ociosas, atribuindo cada linha ao posto que apresentar a menor discrepância (|V_faturado − V_esperado| ≤ 0,02); se não conseguir associar com segurança, o relatório avisa e a reconciliação (RC-1b) assume o valor faturado.
- O mesmo `r` é aplicado à tarifa de demanda da outra modalidade (RC-4).
- Os valores de `r` por período e a fonte usada (tributação, preço unitário ou reserva) ficam registrados no relatório.

**RC-1b Reconciliação com a fatura.** Para cada mês, recalcular a cobrança de demanda (RC-1) com as quantidades e tarifas lidas e comparar com os valores faturados nas linhas de demanda (normal, ociosa e ultrapassagem). Divergência acima da tolerância de **R$ 0,02** gera aviso no relatório, e a referência histórica daquele mês passa a ser o valor faturado. Na projeção de economia da RC-2, os dois cenários são recalculados com a mesma tarifa de referência, mantendo esse histórico separado. Diferenças iguais ou inferiores à tolerância são consideradas coerentes.

**RC-1c Calibração tributária (`k`).** A fatura ENEL traz, por item, o preço unitário com tributos e a tarifa unitária sem tributos (coluna “Tarifa unit”). Para cada mês e item: `k` = preço unitário com tributos ÷ tarifa unitária sem tributos; equivale a 1 ÷ (1 − alíquota de ICMS − PIS/COFINS%), com PIS/COFINS% = PIS/COFINS ÷ valor do item (fixture ENEL: 1 ÷ (1 − 18% − 4,49%) ≈ 1,2902). O `k` do mês é o mesmo em todos os itens com ICMS normal (demanda, TUSD e TE); essa igualdade, dentro do arredondamento de 5 casas, é uma verificação automática, e divergência acima da tolerância (parâmetro, padrão a definir com faturas reais) gera aviso.
- Para a versão 1, o `k` mensal é a média aritmética dos fatores calculáveis por item, arredondada half-up a 6 casas. A tolerância absoluta de divergência entre os fatores é `0,00003`; acima dela, o relatório inclui aviso. Esse limite cobre o intervalo máximo observado nos cinco fatores da fatura de referência (aprox. `0,000028`).
- A tarifa “com tributos” da outra modalidade = tarifa ANEEL dela (sem tributos) × `k` do mesmo mês.
- A TE é igual nas duas modalidades: usa-se a TE da fatura. Se a tabela de tarifas mostrar TE diferente entre as modalidades, aplica-se `k` também à TE da outra modalidade.
- A “Tarifa unit” da fatura deve coincidir com a tarifa de aplicação da ANEEL da mesma vigência: serve de validação da importação (tarefa 6.5) e de aviso quando a tabela estiver desatualizada.
- Se a fatura não trouxer a tarifa sem tributos (outro layout), `k` = 1 ÷ (1 − alíquota de ICMS − PIS/COFINS%); sem esses dados, a migração fica indisponível com aviso. Sem tarifa ANEEL da vigência do mês na tabela, idem.
- `k` com 6 casas decimais, por mês; registrado no relatório.

**RC-2 Demanda ótima.** Testar candidatos de demanda com passo de 1 kW numa faixa ajustável (padrão e limites regulatórios a definir; ver §9). Para cada candidato, recalcular o custo de toda a série com RC-1. A ótima é a de menor custo total (empate: a menor demanda). Azul: ponta e fora de ponta otimizadas separadamente; Verde: demanda única. Economia = custo atual − custo com a ótima.

Na projeção de demanda, recalcular tanto o contrato atual quanto o ótimo com a mesma tarifa de referência por posto. Priorizar a tarifa cadastrada vigente na data do cálculo, da mesma distribuidora, subgrupo, modalidade e posto, com início e fim de vigência explicitamente cadastrados; um registro antigo com vigência aberta não comprova atualização da base. Converter a tarifa ANEEL sem tributos pelo fator tributário do item de demanda do mesmo posto na última fatura (RC-1c); tarifas já com tributos não recebem nova conversão. Sem tarifa vigente ou sem dados seguros para convertê-la, usar a maior tarifa unitária com tributos de demanda normal entre as até 12 faturas, separadamente por posto (empate: mês mais recente). Não usar valor total da conta, demanda ociosa, ultrapassagem ou bandeira tarifária para selecionar esse máximo. Registrar origem, mês, tarifa, fator tributário e versão cadastrada quando usados. Preservar a demanda contratada de cada mês. O custo faturado histórico continua disponível para conferência, mas não deve ser subtraído de um cenário com outra tarifa: variações tarifárias ao longo da série, inclusive na migração ao mercado livre, não são economia causada pela redução da demanda. Registrar mês e tarifa de referência, custos comparáveis e custo histórico em cada ponto da série para permitir auditoria.

**RC-3 Reativos.** Somar os valores faturados de UFER e de demanda reativa excedente, quando houver (rótulos aceitos: “UFDR”, “DUR” e “Demanda Reativa Indutiva/Capacitiva”). DMCR é leitura técnica, não cobrança, e não entra na soma. Economia considerada = 100% das cobranças reativas faturadas (correção do fator de potência com banco de capacitores). Sem cobrança: zero.

**RC-4 Migração Azul ↔ Verde.** Comparar o custo anual otimizado nas duas modalidades com os mesmos dados medidos de demanda e consumo. Na projeção do relatório, usar tarifas homologadas vigentes na data do cálculo para ambas as modalidades e o fator tributário da última fatura, mantendo a base comparável. As projeções sempre consideram mercado cativo, incluindo demanda, TUSD e TE homologadas, mesmo quando a fatura de origem não trouxer TE. Não comparar ambientes de contratação nem mencionar mercado livre, ACL ou migração entre ambientes nas telas do cliente e no PDF; preservar os dados extraídos e os diagnósticos internamente. Sem os preços necessários para ambas as modalidades, não criar tarifa substituta da modalidade alternativa. Cada modalidade usa suas tarifas de demanda e de consumo; os kWh de ponta e fora de ponta permanecem iguais entre os cenários. Na comparação histórica, a modalidade vigente usa os preços da fatura. Na projeção do relatório, ambas as modalidades usam a tabela de tarifas (ANEEL, sem tributos) convertida pelo fator `k` (RC-1c): TUSD de demanda e TUSD de consumo ponta e fora de ponta. **Atenção:** na Horária Verde, a TUSD de Consumo Ponta é estruturalmente muito mais elevada do que na Azul; é terminantemente proibido reaproveitar a TUSD de consumo ponta da fatura Azul no cenário Verde. Na projeção, a TE também vem das tarifas homologadas das duas modalidades; o uso da TE da fatura fica restrito à comparação histórica. Não existe percentual fixo entre modalidades. A tarifa da demanda ociosa da outra modalidade é a tarifa de demanda dela (já convertida) multiplicada por `r`. Saída: modalidade mais econômica com a diferença de custo, ou “Sem ganho financeiro na migração”. Sem tarifa homologada necessária da outra modalidade (demanda ou TUSD consumo ponta): resultado indisponível com aviso explicativo.

**RC-5 Valoração e projeção.**

- A) Projeção anual de demanda: tarifas vigentes cadastradas convertidas à base com tributos, ou maior tarifa unitária da série por posto na ausência de referência utilizável (RC-2), aplicadas igualmente aos contratos atual e ótimo em todo o histórico; economia média mensal × 12. O recálculo do admin reaplica A com as tarifas vigentes no momento.
- B) Histórico de referência: valor efetivamente pago, com as tarifas de cada fatura.
- 1 a 11 faturas: média dos N meses × 12, com aviso de avaliação inicial baseada em histórico incompleto.
- Sem tarifa vigente cadastrada utilizável para demanda: aplicar o maior preço unitário da série por posto e identificar a origem no relatório (RC-2). O histórico faturado permanece separado.

**RC-6 Indicadores.** O relatório apresenta a economia mensal média (R$) e a projeção anual (R$) do total e de cada componente: demanda, ultrapassagem, reativos e migração. A projeção anual de cada valor é sua média mensal multiplicada por 12; o total corresponde à soma dos componentes. O percentual total é calculado como economia mensal média total ÷ valor total médio pago nas faturas × 100 e rotulado “% do valor médio pago no período”; como a economia usa tarifas atuais e o valor pago usa tarifas históricas, o relatório exibe essa observação (D14). Consumo não gera economia por redução na versão 1, mas seu custo com tarifas TE/TUSD é considerado no componente de migração Azul × Verde. Séries dos gráficos por mês: demanda registrada × contratada atual × ótima; reativos; Azul × Verde.

## 5. Banco de dados (DB)

Tabelas em inglês. Tarifas com 5 casas decimais; grandezas de demanda, consumo e energia reativa com 3 casas decimais; valores monetários com 2 casas decimais. Usar tipos decimais, nunca ponto flutuante.

- `users` (id, name, email, phone, password_hash, role, email_verified_at, contact_requested_at, totp_secret criptografado e oculto, totp_last_used_step oculto)
- `consents` (id, user_id, terms_version, accepted_at, ip_address)
- `customer_profiles` (user_id, company_name, cnpj, distributor_id, transformer_power_kva, address_details, substation_same_address, substation_address)
- `distributors` (id, name, state, parser_key, active)
- `tariffs` (id, distributor_id, subgroup, tariff_modality, time_slot, component, rate, includes_taxes, source, source_reference, valid_from, valid_to); `component`: `demand`, `energy_te`, `energy_tusd`; `includes_taxes`: `true` para preço com tributos (como na fatura) e `false` para tarifas importadas da ANEEL (somente “tarifas de aplicação”, não a base econômica); `source`: `aneel_import` ou `manual`; `source_reference`: resolução homologatória de origem.
- `tariff_imports` (id, source_reference, file_name, imported_by, imported_at, rows_accepted, rows_ignored, status, source_url, source_hash único e opcional, pending_tariffs JSON, reviewed_by, reviewed_at); coletas automáticas ficam `pending` sem alterar `tariffs`; a aprovação explícita torna o registro `completed` e preserva o recorte revisado para auditoria.
- `regulatory_parameters` (id, key, value, state nullable, valid_from, valid_to); na versão 1 só há parâmetros nacionais (`state = null`): `overrun_tolerance = 0.05`, `overrun_multiplier = 2`, `reference_power_factor = 0.92` e `idle_demand_discount_fallback = 0.18`. A coluna `state` fica reservada para evolução futura. Sem sobreposição de vigências para a mesma chave e escopo.
- `simulations` (id, user_id, status, `processing_errors` JSON por arquivo, months_count, total_monthly_savings, total_yearly_savings, expires_at)
- `invoices` (id, simulation_id, reference_month, consumer_unit, subgroup, tariff_modality, total_paid `DECIMAL(14,2)`); unicidade de `(simulation_id, reference_month)`; a unidade consumidora deve ser a mesma em todas as faturas da simulação.
- `invoice_items` (id, invoice_id, item_type, tariff_component, time_slot, reactive_nature, quantity, unit, unit_price_taxed, tariff_rate, amount, pis_cofins_amount, icms_base, icms_rate, icms_amount, source_label); `quantity DECIMAL(14,3)`; `unit_price_taxed DECIMAL(14,5)` (preço unitário com tributos) e `tariff_rate DECIMAL(14,5)` (“Tarifa unit”, sem tributos); `amount`, `pis_cofins_amount`, `icms_base` e `icms_amount` `DECIMAL(14,2)`; `icms_rate DECIMAL(6,4)`; `time_slot`: ponta, fora de ponta, única ou madrugada/fim de semana; campos de componente, posto e natureza reativa usam valor `not_applicable` quando não se aplicam, permitindo unicidade de `(invoice_id, item_type, tariff_component, time_slot, reactive_nature)`. Tipos representam demanda contratada/medida, consumo ativo, ultrapassagem, demanda ociosa, UFER e demanda reativa excedente. A demanda ociosa pode ter `quantity`, `unit_price_taxed` e `tariff_rate` nulos; a tarifa de ultrapassagem é derivada no cálculo.
- `reports` (resultados calculados persistidos: totais mensal/anual, valores por componente, percentual de economia, séries dos gráficos, avisos, textos explicativos e recomendações geradas, valores de `r` por período (com a fonte usada) e de `k` por mês; `algorithm_version`, `tariff_version_ids` e `regulatory_parameter_version_ids` guardam a rastreabilidade sem duplicar valores das tabelas versionadas); `report_revisions` (histórico de textos explicativos/recomendações editados, autor e data; resultados calculados são somente leitura)
- `leads` (id, email, distributor_name, reason, created_at)
- `verification_codes` (id, user_id, code_hash, expires_at, attempts)
- `quotation_base` (tabela de custos preparatória)
- Padrão do Laravel: `password_reset_tokens`, `personal_access_tokens`, `jobs`, `failed_jobs`

**Evolução planejada (Fases 13/14):** biblioteca de padrões e versões, homologação/auditoria, estados de importação por arquivo, eventos de uso e orçamento; definir schema/migrations nas tarefas, com isolamento, unicidade e integridade transacional. Não representa tabelas já criadas.

Ordem das migrations: pais antes das filhas, para `migrate:fresh --seed` rodar sem erro.

## 6. API (`/api/v1`)

Padrões: JSON; erro em formato único (`message`, `code`, `errors`); códigos HTTP corretos; paginação nas listagens; cada endpoint documentado com exemplos e erros.

| Grupo | Endpoints |
|---|---|
| Auth (público) | `POST /auth/register`, `/auth/verify-email`, `/auth/resend-code`, `/auth/login`, `/auth/logout`, `/auth/forgot-password`, `/auth/reset-password` |
| Cliente | `GET/PUT /me`, `DELETE /me`, `POST /me/contact-request`, `GET /simulations`, `POST /simulations`, `GET /simulations/{id}/status`, `/report`, `/pdf`, `POST /leads` |
| Admin | `GET /admin/customers`, `/customers/{id}`, `/simulations`, `/simulations/{id}`, `POST /admin/simulations/{id}/recalculate`, `PUT /admin/reports/{id}`, `POST /admin/reports/{id}/resend`, `GET/POST/PUT /admin/tariffs`, `POST /admin/tariffs/import`, `GET /admin/tariff-imports`, `/admin/tariff-imports/{id}`, `POST /admin/tariff-imports/{id}/approve`, `GET/POST /admin/parameters`, `GET /admin/leads`, `GET/POST/PUT /admin/quotation-items` |

**Evolução planejada:** contratos de importação assíncrona/status por arquivo, cancelamento/remoção, protocolo único, administração de padrões e métricas; atualizar documentação gerada quando os endpoints forem implementados (13.6, 14.1–14.4, 14.8).

## 7. Frontend (FE)

**Páginas.** Públicas: landing, cadastro, verificação de e-mail, login, esqueci e redefinir senha, erros e manutenção. Cliente: dados e envio das faturas, acompanhamento, relatório online com PDF, perfil. Admin: acesso administrativo, painel, clientes e contatos, simulações e dados extraídos, relatórios, tarifas (com importação do CSV da ANEEL) e parâmetros, leads, orçamento (estrutura).

**UX.** Responsivo (desktop, tablet, mobile). Tema claro e escuro com botão, escuro confortável (nunca preto absoluto), paletas consagradas, contraste WCAG AA, preferência salva. Erros HTTP amigáveis e sem detalhes técnicos: 400, 401 (login inválido ou sessão expirada), 403, 404, 413 e 415 (arquivo grande ou tipo não aceito), 422 para validação antes de enfileirar, 429, 500; manutenção (503) com previsão de retorno. Falhas de extração após o enfileiramento aparecem no estado `failed` com mensagem associada a cada arquivo, consultada por polling em `/status`.

**Envio das faturas.** Instrução: de 1 a 12 faturas. Recomendar 12 faturas mensais para cobrir um ciclo anual; permitir 1 fatura para uma avaliação inicial baseada no período enviado. Upload múltiplo com seleções sucessivas acumuladas, erro por arquivo e remoção individual antes do envio, recalculando quantidade, tamanho e páginas após cada remoção (limites: 20 MB por arquivo, 120 MB por simulação, 600 páginas no total). Distribuidora em lista das atendidas (hoje ENEL); outra gera aviso e lead. “Simular” inicia a fila e mostra `queued`, `processing`, `completed` ou `failed` por polling. Falha posterior à resposta inicial é exibida no status, com detalhe por arquivo.

**Relatório.** Elegante e simples, fiel às faturas. Destaque para economia mensal e anual e % (com o rótulo de D14). Gráficos em Recharts. Avisos: menos de 12 faturas, tarifa desatualizada, proporção de reserva da demanda ociosa, divergência com a fatura, “sem ganho na migração”, migração indisponível (sem tarifa da outra modalidade). Botões: PDF e contato comercial (WhatsApp ou e-mail, registra `contact-request`).

**Segurança.** React escapa por padrão; proibido HTML bruto com conteúdo não confiável. Validação no front é só experiência; a segurança fica na API. Token só em memória (D7).

**Evolução planejada:** protocolo único, confirmação de exclusão, progresso individual, falhas/limites claros, administração de padrões e indicadores (13.6, 14.1–14.4, 14.8). Não mostrar suporte não homologado.

## 8. Orçamento (ORC)

**Etapa 1 (agora).** Tabela `quotation_base` com valor da hora técnica de consultoria, diária do analisador de qualidade de energia (24h/7d) e hora de projeto de banco de capacitores, atualizada manualmente pelo admin (futuro: por planilha). Área do admin preparada, sem regra ativa. Reservar campo para orçamento com materiais (banco de capacitores e outros), a detalhar na etapa 2.

**Etapa 2 (autorizada na tarefa 10.3).** Orçamento em PDF A4 com cabeçalho e rodapé, dados fictícios da consultoria (CNPJ, endereço, e-mail, telefone). Itens com custo unitário e total, mais o total geral. Validade de 30 dias. Responsabilidade técnica de Engenheiro Eletricista registrado no CREA-SP, com emissão de ART. Enviado ao cliente por e-mail só após revisão e liberação do admin.

## 9. A conferir (REN 1000 e planilhas)

Itens regulatórios conferidos em `docs/REN 1000.pdf` e dados da fatura ENEL conferidos em `docs/Enel Hesap Agos.pdf` (agosto de 2025):

- [x] Artigos da REN 1000/2021 conferidos: Art. 294 e 301 (faturamento normal e ultrapassagem de demanda: tolerância de 5% sobre a contratada como gatilho, cobrança sobre todo o excedente da contratada `(Dm − Dc) × 2 × T`); Art. 302 a 304 (reativos excedentes: fator de potência de referência 0,92 indutivo/capacitivo; UFER cobrado pela tarifa de consumo ativo TE e UFDR pela tarifa de demanda).
- [x] Fundamentação fiscal da demanda ociosa ENEL SP: Lei Estadual nº 16.886/2018 isenta o ICMS sobre `(Dc − Dm)`, resultando em `r = 1 − alíquota ICMS = 0,82` na fatura de referência (comprovada pelos valores R$ 1.845,32 Fora de Ponta e R$ 3.603,28 Ponta). O PIS/COFINS por kW permanece idêntico ao da demanda medida. O matching determinístico por menor erro quadrático em relação a `V_esperado` resolve a inversão da ordem física das linhas na fatura ENEL. Para outras distribuidoras, aplicar a regra específica declarada pelo leitor (fora de SP, cobrança costuma ser integral com `r = 1`).
- [x] Fator de calibração tributária `k` comprovado: `k = Preço com tributos ÷ Tarifa unit ≈ 1,29021` em todos os itens tributados da fatura de referência, equivalendo a `1 ÷ (1 − 18% − 4,4935%)`.
- [ ] Confirmar o formato do conjunto de dados abertos da ANEEL (nome, colunas, vigência) e o mapeamento de subgrupo, modalidade e posto para os do sistema; confirmar que a “Tarifa unit” da fatura ENEL (sem tributos) coincide com a tarifa de aplicação da ANEEL; confirmar que a TE é igual nas duas modalidades nas tabelas da ENEL SP; outros layouts de fatura podem não trazer a tarifa sem tributos nem o ICMS por item.
- [x] Tolerância de divergência entre os fatores `k` (RC-1c): `0,00003`; média mensal dos fatores válidos por item, half-up em 6 casas.
- [x] Tolerância da reconciliação (RC-1b): R$ 0,02, definida para a versão 1.
- [ ] Faixa padrão da demanda ótima, limites e prazos para alterar a demanda contratada, demanda mínima contratável.
- [ ] Restrições regulatórias para troca de modalidade (RC-4) e validação da obrigatoriedade da TUSD Consumo Ponta da Verde.
- [x] Benchmark: as planilhas Azul e Verde foram comparadas com os custos anuais de demanda e reativos; divergência máxima observada dentro de R$ 0,02 por causa do arredondamento monetário do RC-0.
- [ ] Bibliotecas a escolher: leitura de PDF (`smalot/pdfparser` ou `pdftotext`), geração de PDF, documentação da API (compatibilidade com PHP 8.5 e Laravel 13).
- [ ] Textos jurídicos (Política de Privacidade e Termos) e canal de contato comercial (WhatsApp ou e-mail).
- [x] Segundo fator (TOTP) para o admin: adotado na tarefa 11.2; configuração por comando local, segredo criptografado, confirmação antes de ativar e bloqueio de reutilização dos códigos.
- [ ] Dados da empresa fictícia do orçamento (etapa 2).
- [ ] Avaliação e aprovação de privacidade/termos do processamento LLM (13.11/15.3), limites econômicos e cobertura comercial (13.12/14.2).
