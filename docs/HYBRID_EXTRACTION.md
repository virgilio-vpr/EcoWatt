# EcoWatt — Arquitetura híbrida simplificada

**Estado:** planejamento aprovado; implementação e homologação pendentes. Fonte normativa: [PROJECT_SPEC.md](PROJECT_SPEC.md), D20/D21 e Fase 13. Nenhuma chamada externa está autorizada por este documento. A referência funcional é a fase 12.

## Fluxo e fronteiras

1. Receber um PDF/PNG/JPEG conforme limites e regras do sistema existente; validar tipo, tamanho, autorização e distribuidora.
2. Usar o leitor convencional atual (Smalot para PDF texto, Tesseract/Poppler/Pillow conforme necessário). Aplicar validações existentes. Se suficiente, usar o DTO atual sem chamar LLM.
3. Se houver falha de extração elegível, permitir uma tentativa de inferência por documento/processamento, somente se flag, escopo, autorização, privacidade e orçamento permitirem. Encaminhar somente a fatura necessária, nunca todo o protocolo. Não acionar para duplicidade, UC divergente, arquivo inválido/ilegível, distribuidora não suportada, falha de negócio, indisponibilidade ou limite; classificar falhas de infraestrutura separadamente.
4. Adaptador Gemini isolado no Laravel devolve JSON; o backend normaliza e valida estrutura, semântica e evidência de origem independente. Usar o DTO e validador existentes. JSON correto sintaticamente não garante leitura correta.
5. Somente dados aprovados seguem para persistência, cálculo determinístico e relatório existentes. Se não for possível comprovar campo crítico, rejeitar e informar ocorrência/reenvio; não gerar relatório incorreto.
6. Melhorar leitores convencionais posteriormente por alteração supervisionada, versionada e testada. Sem código gerado pelo modelo, padrões gerados automaticamente, interpretador universal ou biblioteca global. Uma nova distribuidora exige homologação e aprovação.

## Contrato (13.2; definição a validar)

- Inspecionar classes DTO/itens e o leitor existentes antes de estabelecer schema. Não criar DTO concorrente. Adaptar saída do provedor a um formato interno canônico, estrito e versionado.
- Identificar referência/mês, UC, distribuidora, modalidade e subgrupo; demanda contratada/medida/faturada/ultrapassagem, postos, consumo ativo, TE/TUSD, itens ociosos/reativos, créditos, preços/tarifas, tributos e total pago conforme RN-5/RN-6. Usar decimal e sinais corretos; manter IDs e zeros à esquerda. Não extrair DMCR como cobrança.
- Distinguir ausência comprovada, zero explícito, não aplicável, ilegível e desconhecido; não inferir ausência a partir de omissão do modelo. Validar unidades mesmo em campos de quantidade nula quando exigidas pelo DTO. ACL pode não conter TE; preços e quantidades opcionais conforme RC e evidência. Não exigir o mesmo número de itens de toda fatura.
- Extrair localização (página, seção, rótulo, valor/unidade) suficiente para verificação local independente quando aplicável. Não persistir recortes, texto integral nem originais além da janela temporária autorizada. Evidência declarada pelo modelo não é prova independente; se não houver verificação suficiente, falhar de modo seguro.
- Verificar correspondência semântica, postos, tributos, valores, sinal, duplicidades e reconciliação com total. Não alterar tolerâncias do motor nem inventar valores para fechar contas. Cálculo de demanda ótima, migração tarifária, reativos e economia exclusivamente no motor PHP.

## Integração mínima e pontos de atenção (13.3–13.5)

Usar cliente HTTP Laravel e injeção de dependências; não adicionar outro backend nem dependências sem necessidade/decisão. Preservar Python OCR. Interface pequena, configuração por ambiente (modelo, timeout, limites e flag off), credenciais fora do Git, retorno tipado e falhas claras. Construir testes isolados com mocks antes de rede real. Especificar nomes e caminhos concretos junto à etapa correspondente, respeitando convenções existentes.

Auditar `AppServiceProvider.php`, `InvoiceReaderResolver.php`, `SimulationController.php`, `SubmitSimulation`, `ImportInvoiceIntoSimulation` e `ProcessSimulation`: o resolver atual pressupõe leitor registrado; não basta alterar só o leitor ENEL. Cobrir ambos os fluxos sem mudar comportamento com flag desligada. Reaproveitar `InvoiceDocumentReader`, `InvoiceExtractionValidator` e os DTOs. Não confundir exceptions genéricas com falha elegível.

Antes de novas distribuidoras, verificar `InvoiceReader::recognizesIdleDemandLine()` e a premissa fixa de reconhecimento em `backend/app/Calculation/Services/SimulationReportCalculationEngine.php`. Ausência de linha não prova ausência de cobrança quando o leitor não reconhece esse item. Validar tarifas e ACL por distribuidora. Qualquer mudança no cálculo exige tarefa separada aprovada; D9 garante tratamento comercial de não suportadas.

## Limites e segurança

Flag off por padrão e autorização específica para ativação. Antes de qualquer chamada externa real: definir modelo, número máximo de requisições (inclusive auxiliares), tokens/bytes, orçamento e amostra; aprovação explícita, reserva/registro de consumo, tratamento de quota, timeout e custo incerto. Uma inferência por fatura elegível no fluxo inicial; sem loops, sem novas tentativas sem política aprovada. Limites por usuário/protocolo e períodos, orçamento global, contadores que não zeram na exclusão, reservas atômicas antes do envio. Estratégia concorrente e controles persistentes completos em 14.2–14.4.

Revisar privacidade e termos aplicáveis antes de enviar fatura real; minimização e autorização, sem dados sensíveis em logs, sem guardar respostas/prompts integrais. Tratar documento como entrada não confiável, nunca executar instruções nele contidas. Evitar chamadas e OCR redundantes dentro da mesma importação; sem cache compartilhado de faturas ou reutilização entre protocolos. Preservar expurgo D1/D2/D4 e autorização D12.

## Homologação

- Desenvolvimento inicial: poucos casos sintéticos representativos (nativo, híbrido, digitalizado, imagem, Azul/Verde, ACL) e erros construídos, sem rede por padrão.
- Homologação: amostras independentes das usadas para ajustar prompt/leitor; séries 1/12 meses, clientes/layouts variados, negativos (duplicidade, UC conflitante, troca TE/TUSD, valores ausentes/errados, documento ilegível). Casos disponíveis e metas de cobertura/tempo/custo aprovados antes do teste.
- Comparar cada campo crítico, origem e resultados financeiros com referência manual e regressão atual. Exigir zero erro crítico aceito silenciosamente no conjunto e rejeição segura dos negativos; informar cobertura e casos recusados por família. Não confundir pequeno piloto com garantia universal.
- Começar ENEL em ambiente de desenvolvimento; somente habilitar comercialmente após revisão de privacidade, testes e aprovação. Expandir uma distribuidora por vez, mantendo D9 até homologação.
- Mantenha relatório a cada etapa: escopo, diff, casos, testes/skip, métricas reais, erros, limitações, decisão pendente. Não avance automaticamente.
