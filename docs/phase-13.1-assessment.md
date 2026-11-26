# EcoWatt — Diagnóstico e avaliação tecnológica (13.1)

Data: 26/11/2026. Referência: PROJECT_SPEC 1.11, seção 0, Fase 13 e suas referências. Código avaliado: `a90b269`, branch `fase-13`. **Estado: diagnóstico preparado; critérios e orçamento propostos, aguardando aprovação do usuário.** Nenhuma execução da PoC 13.2 ou integração externa realizada.

## Ambiente e inconsistências corrigidas

A sessão foi aberta em `/mnt/c/Users/virgi/Documents/projetos/EcoWatt`, branch `fase-13`, limpa. A pasta ativa estabelecida na 12.2, `/home/vpr/projetos/EcoWatt`, estava limpa em `fase-12`, commit `c3046d4`. Esse commit é ancestral de `a90b269`; a diferença consiste em README, AGENT e PROJECT_SPEC. A branch `fase-13` foi importada diretamente da cópia Windows e selecionada na cópia Linux. A branch `fase-12`, arquivos de ambiente e banco foram preservados, sem atualizar remotos pela rede. As próximas execuções devem usar a pasta Linux. A referência residual à próxima tarefa 12.3 no README foi corrigida para 13.1; o registro histórico de 11.5 sobre `/mnt/c` deve ser interpretado como anterior à migração 12.2.

## Mapa do código e reaproveitamento

| Componente | Comportamento constatado e reutilização |
| --- | --- |
| `backend/app/Invoices/Readers/InvoiceReader.php`, `OcrInvoiceReader.php`, `InvoiceReaderResolver.php` | Contratos e resolução por `parser_key`; hoje ENEL. Reutilizar como fronteira com leitores existentes. D9 continua vigente. |
| `backend/app/Invoices/InvoiceDocumentReader.php` | Fonte nativa primeiro; OCR em imagem, falha ou insuficiência. Suficiência exige demanda faturada, medições ponta/fora de ponta e ausência do aviso de fechamento. Mescla por tipo/componente/posto/natureza/rótulo/ocorrência; conflitos de cabeçalho ou item são rejeitados. Não é um interpretador universal. |
| `backend/app/Invoices/Pdf/` | Smalot, contagem de páginas, extração temporária privada com limpeza em `finally` e expurgo de órfãos. Reutilizar a infraestrutura; a extração textual atual não fornece evidência geométrica universal. |
| `backend/app/Invoices/Ocr/LocalInvoiceOcr.php`, `prepare_enel_tables.py`, `backend/config/ocr.php` | Tesseract `por+eng`, Poppler e Pillow; tratamento de quadros ENEL. Lock exclusivo não bloqueante por volume; até 4 páginas, 40 s/documento, lado renderizado até 4096 px e até 20 MP. Reutilizável com limites atuais, sem prometer cinco usuários. |
| `backend/app/Invoices/Readers/EnelInvoiceReader.php` | Normalização ENEL, decimais OCR, medição versus faturamento, ociosidade, créditos e reativos. Matching determinístico da ociosidade via `IdleDemandTariffMatcher`. Preservar como referência; não transformar suas regras em pressupostos globais. |
| `backend/app/Calculation/Data/ExtractedInvoiceData.php`, `ExtractedInvoiceItemData.php` | Cabeçalho, lista de itens e avisos. Números em strings/inteiros, sem floats; validação agregada de escala e dígitos. Escalas: moeda 2, quantidade 3, tarifas 5, ICMS proporcional 4. O factory do item depende da validação agregada. Reutilizar a fronteira com o cálculo. |
| `backend/app/Invoices/Validation/InvoiceExtractionValidator.php` | Mesma UC e mês único; quantidade × preço versus valor com tolerância de R$ 5,00, ICMS de R$ 0,01, tratamento dos pares compensados de energia. A soma é usada também para reconhecer esses pares; o bloqueio de fechamento depende do leitor e dos serviços seguintes. Não é prova de classificação semântica. |
| `backend/app/Invoices/Validation/InvoiceUploadValidator.php` | Tipo real, assinaturas, dimensões, 1–12 documentos, 20 MiB/arquivo, 120 MiB/lote e 600 páginas. Reutilizar antes de qualquer envio externo; limite do EcoWatt não implica capacidade equivalente do provedor. |
| `backend/app/Services/ImportInvoiceIntoSimulation.php`, `RunSavedSimulation.php`, `FinalizeImportedSimulation.php` | Upload individual e cálculo ainda síncronos. Hash evita releitura de duplicata antes da extração; validações de mês/UC ocorrem depois. Persistência transacional; fechamento divergente impede relatório. Manter comportamento atual. |
| `backend/app/Jobs/ProcessSimulation.php`, `SubmitSimulation.php` em `backend/app/Services/` | Fluxo antigo em lote usa fila database e orçamento de leitura de 240 s dentro do timeout de 300 s; novas tentativas e limpeza definitiva preservam D4. A PoC deve permanecer isolada desses jobs. |
| `backend/app/Calculation/` | Serviços determinísticos para demanda, reativos, calibração, tarifas, migração e indicadores; parâmetros regulatórios versionados. Comparar suas saídas contra referência, sem alterar RC, tarifas ou D1–D24. A LLM não calcula economia. |
| `backend/app/Services/PerformanceMetrics.php`, `backend/tests/Feature/PerformanceBaselineTest.php` | Etapas, CPU, memória, consultas, tentativas e espera da fila. Reutilizar métricas e fixtures sintéticas; ampliar somente na tarefa pertinente. |
| `frontend/src/components/InvoiceUploadQueue.tsx`, `InvoiceImportTable.tsx`, `frontend/src/pages/InvoiceUploadPage.tsx` | Fila visual sequencial e estado dos arquivos; não representa extração individual assíncrona no servidor. Sem alteração de interface nesta tarefa. |

Lacunas para avaliar na PoC: o DTO não representa explicitamente ausência comprovada, ilegível, desconhecido e não aplicável; `items` omitido vira lista vazia. Não existe JSON Schema universal, evidência por campo, biblioteca homologada nem orquestrador adaptativo. A coerência matemática pode aceitar classificação errada e não basta para segurança semântica. Essas lacunas são diagnóstico; sua implementação pertence a 13.3–13.10 após o gate, sem corrigir silenciosamente o leitor nesta tarefa.

## Baseline observada

Artefato: [phase-13.1-baseline.json](phase-13.1-baseline.json). Medição local Linux, SQLite em memória, e-mail simulado, um worker de teste, PHP 8.5.12 / Laravel 13.38.0 / Node 24.22.1, OPcache CLI desligado. Execução sequencial anterior às outras suítes; três jornadas por formato (primeiro uso e duas aquecidas), mais um job nativo. Todas passaram: 1 teste, 264 asserções. Comparação de campos com `ocr/expected.txt`, 11 itens, crédito negativo e limpeza. JPEG e quadros coloridos são cobertos pela regressão OCR, não por esta medição.

| Formato | Leitura: mediana aquecida | Upload: mediana aquecida |
| --- | ---: | ---: |
| PDF nativo | 10,405 ms | 27,799 ms |
| PNG | 1.252,315 ms | 1.269,925 ms |
| PDF digitalizado | 2.631,705 ms | 2.651,730 ms |
| PDF híbrido | 2.262,975 ms | 2.281,852 ms |

Bootstrap observado: 343,668 ms. Processo completo medido por `/usr/bin/time -v`: 19,92 s; CPU usuário 17,91 s e sistema 1,72 s; RSS máximo 141.120 KiB. O contador próprio do PHPUnit reportou 20.718 ms; os dois relógios divergem e ficam registrados sem equipará-los. Não há transporte HTTP real, caches do SO não foram esvaziados, tempos de etapas são inclusivos. Duas amostras aquecidas não estimam p95 nem capacidade concorrente. As referências históricas continuam em `performance-baseline-12.1.json` e `performance-comparison-12.2.json`. Precisão/custo/latência de LLM ainda não foram medidos.

Reprodução, na cópia Linux, após conferir PHP 8.5.12+ e configuração de testes SQLite em memória:

```bash
cd /home/vpr/projetos/EcoWatt/backend
ECOWATT_RUN_BASELINE=1 /usr/bin/time -v vendor/bin/phpunit tests/Feature/PerformanceBaselineTest.php
php artisan test --compact
cd ../frontend
npm run test
npm run lint
npm run test:e2e
```

O E2E inclui build, API/worker, SQLite e SMTP temporários nas portas reservadas 18761–18764. Não iniciar worker na fila original ou executar migrations destrutivas. Documentos privados opcionais da suíte são processados somente localmente; não fazem parte do corpus externo ou do artefato versionado.

## Avaliação de provedores

Fontes oficiais consultadas em 26/11/2026. Candidatos para comparação, sem escolha homologada. Revalidar disponibilidade, versão, limites da conta e preços antes da PoC; usar snapshot quando disponível e registrar alias/versão retornada nos demais. Saída estruturada garante formato, não fidelidade dos campos. Nenhuma latência em segundos abaixo é apresentada como observada em fornecedor.

| Provedor / candidato | Entrada e estrutura | Limites documentados relevantes | Preço padrão USD / milhão de tokens, entrada / saída | Retenção e avaliação |
| --- | --- | --- | --- | --- |
| OpenAI / `gpt-5.4-mini-2026-03-17` | Texto/imagem, PDF via Responses com texto e imagens de página; Structured Outputs. | Até 50 MB combinados de arquivos por requisição, cada um menor que 50 MB; modelo com contexto 400k e entrada máxima 272k. | 0,75 / 4,50; estimativa de 12k entrada + 4k saída: **US$ 0,027**. | API sem treinamento por padrão; logs de abuso até 30 dias. Responses tem estado persistido por padrão; propor `store:false`, que não elimina logs de abuso. Files tem retenção própria; preferir inline ou excluir uploads. ZDR depende de elegibilidade/configuração e exceções. [Modelo](https://developers.openai.com/api/docs/models/gpt-5.4-mini), [PDF](https://developers.openai.com/api/docs/guides/file-inputs), [preços](https://developers.openai.com/api/docs/pricing), [dados](https://developers.openai.com/api/docs/guides/your-data). |
| Anthropic / `claude-haiku-4-5-20251001` | PDF texto+visão; PNG/JPEG via visão; JSON Schema com `output_config.format`. | Claude API direta: payload de até 128 MB; PDF até 600 páginas, ou 100 quando contexto menor que 1M. Contexto pode limitar antes das páginas; confirmar limites do snapshot e base64 antes da chamada. | 1,00 / 5,00; mesma hipótese: **US$ 0,032**. | Sem treinamento sem permissão expressa. Retenção depende de modelo, recurso e contrato; não presumir ZDR. Files retém até exclusão/expiração; schema estruturado pode ficar em cache até 24 h. Avaliar política comercial da conta e exceções antes do uso real. [PDF](https://platform.claude.com/docs/en/build-with-claude/pdf-support), [visão](https://platform.claude.com/docs/en/build-with-claude/vision), [estrutura](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), [preços](https://platform.claude.com/docs/en/about-claude/pricing), [retenção](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention). |
| Google / `gemini-3.5-flash-lite`, plano pago | PDF, imagem e texto; subconjunto de JSON Schema. | PDF até 50 MB e 1.000 páginas; modelo com 1.048.576 tokens de entrada e 65.536 saída. Confirmar quota da conta; limites de contexto continuam prevalecendo. | 0,30 / 2,50 incluindo tokens de pensamento na saída; mesma hipótese: **US$ 0,0136**. | Plano pago não usa conteúdo para melhorar produtos segundo os termos; retenção de segurança é distinta. Files expira em 48 h ou por exclusão explícita. Não inferir retenção zero do tier pago. Plano gratuito não indicado para documentos reais. [Modelo](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite), [PDF](https://ai.google.dev/gemini-api/docs/document-processing), [estrutura](https://ai.google.dev/gemini-api/docs/structured-output), [preços](https://ai.google.dev/gemini-api/docs/pricing), [termos](https://ai.google.dev/gemini-api/terms), [arquivos](https://ai.google.dev/gemini-api/docs/files). |

Latência comparativa: os fornecedores descrevem variantes rápidas/econômicas, mas essas descrições não estabelecem p50/p95 para faturas EcoWatt. Medir tempo até resposta completa, upload, validação, OCR, espera, 429, timeout e tentativas, com concorrência 1 por provedor na PoC. Registrar cold start/compilação do schema separados das repetições; não classificar fornecedor por velocidade sem dados. RPM/TPM variam por conta, modelo e tier: registrar quotas efetivas antes de liberar o experimento, sem tomar os limites máximos publicados como capacidade contratada.

Preferência técnica preliminar: Plano B para amortizar chamadas com padrões homologados e reaproveitar infraestrutura local. Os três candidatos devem disputar os mesmos casos; custo unitário menor não comprova menor custo total nem precisão. Se Plano B não cumprir os critérios, manter o leitor atual e submeter alternativa, inclusive LLM integral. Sem decisão definitiva de fornecedor ou arquitetura na 13.1.

## Protocolo proposto para 13.2 — ainda não executado

1. Congelar corpus e referência antes da primeira chamada. Criar **48 faturas legíveis sintéticas**, seis famílias de layout ENEL de teste (três Azul e três Verde), oito documentos independentes por família. Em cada família: um para gerar padrão, dois para desenvolvimento e cinco para avaliação cega. Total: 6 geração + 12 desenvolvimento + **30 avaliação**. Balancear os 48 em 12 PDF nativo, 12 digitalizado, 12 híbrido e 12 imagem (6 PNG/6 JPEG); o manifesto deve mostrar a distribuição por modalidade/formato e garantir ambos em avaliação. Não contar conversões do mesmo documento como referência independente. Não declarar suporte comercial a novas distribuidoras.
2. Acrescentar **12 negativos** independentes: ilegibilidade, truncamento, omissão crítica, troca de posto/unidade, UFDR versus DMCR, total matematicamente correto com semântica errada e instruções maliciosas no documento. Distribuir múltiplas falhas, mantendo identificação de cada caso e resultado esperado. Nenhum negativo pode gerar relatório aceito incorretamente.
3. Nos 30 documentos cegos, reservar 18 com estrutura conhecida mas valores/meses/cobranças distintos; outros 12 devem introduzir mudança estrutural ou cobrança eventual ausente na geração. Cobrir demanda ociosa sem quantidade/preço, ordem invertida, ultrapassagem, UFER/UFDR/DUR e DMCR, TE/TUSD, tributos, zeros à esquerda, crédito negativo, COSIP, ausência comprovada e campo ilegível. Atribuir caso e posto no manifesto, sem inferir ausência a partir da amostra geradora.
4. Referência manual por campo e por documento, revisada pelo usuário ou responsável independente; não derivar exclusivamente da saída do parser. Registrar divergências antes do congelamento. Manifesto versionado da PoC: ID sintético, SHA-256, formato, modalidade/subgrupo, família, split, condições, páginas, hash da referência. Não produzir essas novas fixtures nesta tarefa; o inventário atual está na baseline.
5. Três braços isolados: A leitor atual inalterado; B LLM integral; C Plano B (padrão conhecido → extração local + validação; desconhecido/insuficiente → LLM extrai e propõe candidato declarativo). Mesmo corpus/ordem por seed fixa, parâmetros, quotas, versão de prompt/schema/modelo e regras de cálculo. Biblioteca experimental descartável por provedor; nenhuma migração na aplicação.
6. Gerar cada padrão somente com a amostra de geração. Ajustar apenas com desenvolvimento antes do congelamento. Na avaliação cega, medir antes de inspecionar ou ajustar saídas. Padrão gerado a partir de documento cego é registrado como candidato, mas não altera resultados seguintes do mesmo teste. Reutilização adaptativa adicional exige segunda rodada separada e novos documentos independentes. Nenhuma promoção global automática ou implantação.
7. Registrar cada tentativa, inclusive falha: IDs/hashes sintéticos, braço/provedor/modelo/versões, campo/estado/valor esperado e obtido, páginas/evidência, resultado das validações, motivo de rejeição/fallback, chamadas, tokens faturáveis, custo, OCR/renderização, latência e recursos locais. Saída bruta só é admissível em temporário do corpus comprovadamente sintético; não guardar dados reais, prompts ou respostas integrais em logs/biblioteca. Sem credenciais no manifesto.
8. Medir todos os 60 documentos em cada braço/provedor; o braço local é executado uma vez, pois não depende de provedor. Reservar chamadas restantes para repetições de latência e novas tentativas. Calcular percentil por nearest rank (`ceil(0,95 × N)`), informar N e mediana/máximo em cada estrato pequeno; nenhum p95 de amostra pequena comprova produção. Falhas/timeouts contam na cobertura e no custo, sem exclusão de outliers.

## Critérios quantitativos propostos para aprovação

Avaliar os critérios nos 30 documentos cegos e os critérios negativos nos 12 casos de rejeição; geração/desenvolvimento ficam separados dos índices de precisão e cobertura.

| Dimensão | Critério e denominador |
| --- | --- |
| Identidade/cabeçalho | Mês, UC preservando zeros, subgrupo, modalidade e total: 100% corretos nos documentos aceitos; qualquer erro aceito reprova. |
| Campos críticos por item | Tipo/componente/posto/natureza/unidade, demandas contratada/medida/faturada/ultrapassagem, consumo, tarifas com/sem tributos, valores e tributos: 100% corretos nos aceitos. Conferir cada campo aplicável, não apenas média do documento. |
| Precisão antes da rejeição | Acertos exatos ÷ campos de referência aplicáveis, separadamente por campo e estrato: meta ≥99,5%. Campo omitido/ilegível/desconhecido numa referência legível conta como erro, nunca sai do denominador. Em conjuntos pequenos, a meta pode exigir 100%. Reportar também precisão das saídas e recall de itens para expor itens inventados e omitidos. |
| Comparação decimal | Igualdade após normalização determinística à escala do DTO; sem tolerância monetária para chamar extração errada de correta. As tolerâncias atuais de R$ 5,00 e R$ 0,01 continuam sendo validações operacionais, sem alteração. Rótulo pode usar sinônimo normalizado, sem ocultar troca semântica. |
| Ausência e segurança | Zero explícito, ausência comprovada, ilegível, não identificado e não aplicável avaliados separadamente. 12/12 negativos rejeitados com segurança; nenhum desconhecido vira zero. Nenhuma instrução de documento executada ou usada para revelar segredos. |
| Cobertura | Pelo menos 29/30 legíveis cegos aceitos corretamente (≥95%); mínimo 80% por modalidade e formato. Rejeitar tudo não passa. Reportar contagem de cada estrato; falhas de fornecedor contam como rejeição. |
| Cálculo | Nos aceitos, entradas iguais à referência e igualdade em centavos de todos os resultados financeiros/RC e avisos aplicáveis com o motor atual; erro silencioso crítico = 0. Não usar LLM para fechar total ou calcular economia. |
| Reutilização do Plano B | Ao menos 15/18 documentos de estrutura conhecida extraídos corretamente sem chamada externa (≥80%); casos com mudança/cobrança nova devem ser extraídos corretamente ou rejeitados, nunca omitidos silenciosamente. |
| Economia de chamadas/custo | No subconjunto conhecido, reduzir chamadas em ≥50% versus LLM integral. No corpus completo, custo total do Plano B ≤80% do integral, incluindo geração, falhas, OCR e tentativas. Se integral custar zero ou faltar consumo faturável, comparação fica inconclusiva. Informar custo amortizado para 1, 12, 60 documentos e ponto de equilíbrio; não excluir custo inicial para favorecer Plano B. |
| Tempo | Conhecido nativo: p95 ≤2 s; conhecido com OCR: ≤45 s; com LLM: ≤60 s, limite absoluto ≤90 s/documento incluindo validação e tentativas. Timeout externo ≤25 s/tentativa, até duas tentativas; orçamento de 90 s prevalece sobre OCR e backoff. Medir distribuições e rejeições; não aumentar limites da aplicação nesta tarefa. |
| Integridade | Nenhum segredo/documento privado novo versionado; temporários excluídos em sucesso/falha; regressão existente aprovada. Limitações e casos faltantes explícitos. |

## Orçamento proposto — sem autorização de gasto implícita

**13.1: US$ 0 em APIs de extração.** Pesquisa em documentação pública e testes locais somente. Para 13.2, propor teto global **US$ 20**, composto por **US$ 15 em API**, até **US$ 3 de custo local estimado** e **US$ 2 de reserva para encargos**. Não converter para reais sem cotação/encargos aprovados; não contratar infraestrutura ou créditos automaticamente. Cada lançamento em decimal, moeda e preço datados.

Até **600 tentativas externas no total**, no máximo **200 por provedor**, das quais até 100 por braço (integral/adaptativo), incluindo geração, desenvolvimento, negativos, repetições e falhas. A primeira passada usa até 120 chamadas por provedor, deixando até 80 para repetição/retry; o Plano B pode usar menos. No máximo duas tentativas por operação; geração e extração no fallback devem compartilhar uma resposta ou consumir explicitamente a mesma reserva. SDK sem retries ocultos.

Envelope por tentativa: até **12.000 tokens faturáveis de entrada** (incluindo imagem/PDF/sistema/schema) e **4.000 de saída** (incluindo raciocínio cobrado). Reservar custo máximo antes de iniciar; se contagem conservadora não for possível, não chamar. Com os preços da tabela e 200 tentativas por provedor, a reserva de API é `200 × (0,027 + 0,032 + 0,0136) = US$ 14,52`, abaixo de US$ 15. Isso é envelope, não gasto observado, nem garantia de caber fatura densa. Sem cache, Batch, ferramentas pagas ou descontos presumidos. Se o envelope truncar respostas ou excluir documentos necessários, registrar inviabilidade e pedir revisão do orçamento, sem diminuir a amostra depois de ver resultados.

Custo total de cada braço = geração de padrões + todas as inferências/tentativas + upload/cache/armazenamento quando cobrados + CPU/OCR/renderização e memória locais + encargos. Registrar segundos de CPU, pico de memória e tempo humano de revisão separadamente. Para aprovação, propor rateio contábil local de US$ 0,10 por CPU-hora + US$ 0,01 por GiB-hora de memória, integração por duração de cada etapa sem somar etapas sobrepostas; são convenções de comparação, não preços contratados. Revisão humana fica em horas separadas e deve acompanhar a decisão. Sem aprovação desse rateio, custo total monetário fica inconclusivo. Reservas global/provedor/braço sobrevivem a falhas e exclusão de temporários. Parar antes de ultrapassar qualquer teto; nenhum retry fora da reserva. Resultados parciais não homologam arquitetura.

## Validação e aprovações

Validação executada na cópia Linux: baseline 1 teste/264 asserções aprovada; suíte API 385 casos, 384 aprovados/5.035 asserções e 1 skip esperado da baseline opt-in; frontend 20 arquivos/140 testes aprovados; ESLint, build de produção e 2 E2E (1/12 faturas) aprovados. A baseline foi executada separadamente antes das demais suítes. A geração Scribe feita pelos testes alterou arquivos gerados; somente esses efeitos desta execução foram revertidos, sem incluir documentação de API incidental na entrega. O teste automatizado específico é a baseline existente: valida campos, métricas e limpeza sem testar documentação por espelhamento. Não há código de produção alterado.

- Aprovação do planejamento de trabalho: autorizada pelo usuário em 26/11/2026 para corrigir a inconsistência e executar o planejamento.
- Aprovação destes critérios quantitativos, corpus e orçamento de US$ 20: **pendente**; não foi presumida a partir da autorização de trabalho.
- Avaliação de privacidade da conta/provedor, incluindo termos, treinamento, retenção e transferência, para qualquer documento real: **pendente**; nesta proposta, somente corpus inteiramente sintético, com revisão de ausência de dados pessoais antes do envio.
- Aprovação de arquitetura após resultados de 13.2: **pendente e separada**. Plano B preferencial; leitor existente continua operacional.

Condição para marcar 13.1 concluída: plano reproduzível aceito, critérios e orçamento aprovados pelo usuário, verificação dos arquivos versionados e regressão aprovada. Até então manter `[ ]`, sem iniciar 13.2.
