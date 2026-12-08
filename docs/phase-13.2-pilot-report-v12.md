# Piloto v12 interrompido antes de qualquer extração recebida

Em 07/12/2026, o usuário autorizou a proposta de até dez chamadas: “Autorizado pode seguir com o que for necessário.” Registro em `phase-13.2-pilot-authorization-v12.json`; congelamento em `phase-13.2-pilot-release-v12.json`, commit medido `c79e8d0`. Escopo permaneceu o piloto sintético de geração/desenvolvimento, Free Tier, sem aumentar limites, ativar cobrança, usar dados reais, repetir ou retomar a execução.

**O piloto não validou a correção v12.** Preflight e quatro contagens retornaram HTTP 200, mas a primeira inferência integral Azul retornou HTTP 503. O executor parou sem retry. Não houve resposta de extração, admissão PHP, resultado financeiro, geração de padrão ou execução do adaptativo. Não se pode atribuir a falha ao conteúdo/contrato v12 ou afirmar que sua gramática foi aceita pelo provedor. Não houve avaliação ou negativo processado.

## Evidência medida

| Etapa | Solicitações | Resultado |
|---|---:|---|
| Metadados do modelo | 1 | HTTP 200; gemini-3.5-flash-lite, versão 3.5-flash-lite-07-2026 |
| Contagem de quatro documentos | 4 | HTTP 200; 560 tokens de documento em cada |
| Integral Azul, v11r2-family-01-case-01 | 1 | HTTP 503; nenhum conteúdo de extração recebido |
| Adaptativo | 0 | Não executado |

Seis solicitações novas, IDs 541–546; cinco HTTP 200 e um HTTP 503. Falha registrada em 1.593,545 ms de transporte; intervalo completo da tentativa 6.114,470 ms, incluindo espera. Um documento tem registro fatal/recusa; não é um resultado de extração inválida do modelo. Aceites 0; cálculos financeiros 0; precisão/reutilização/cobertura do candidato e comparação econômica **não medidas**. O `pilot_success=false` bruto significa que os critérios não foram demonstrados, não que uma resposta tabular foi avaliada e reprovada.

Ledger **540→546**. Primeiras 540 linhas preservadas, sem pendência ou pausa; SHA final `a22703e17de8f3bbd33c8d10630921e5f88a50ec2f99f0ce02f0662592dc7ed9`. Rateio acumulado: integral **294/294**, adaptativo **249/294**; provedor **546/588**, global **546/600**. Uma falha continua contando; não foi reclassificada nem removida para liberar saldo.

Reserva equivalente nova US$ **0,0136**, acumulada US$ **4,5696**; rateio local novo US$ **0,000020601379**, incluindo preparação comum. Reservas não são gasto observado ou cotação atual. Free Tier esperado sem cobrança, faturamento/quota da conta não auditados. Não há razão válida de custo ou prova de economia com o adaptativo não executado.

A pasta temporária do pacote r2 havia desaparecido entre sessões. Apenas os quatro ativos gen/dev do plano foram recriados em `/tmp/ecowatt-13.2-pilot-v12-assets`, com hashes exatamente iguais aos revisados, antes da autorização/release e da rede. Nenhuma avaliação/negativo foi renderizado para o piloto. A credencial privada foi lida na origem já documentada, sem cópia ou exposição.

## HTTP 503 e correção offline de evidência

O [guia oficial do Gemini](https://aistudio.google.com/docs/troubleshooting#retry-strategy), consultado em 07/12/2026 sem credencial da conta, inclui 503 entre falhas transitórias e orienta espera/backoff em aplicações que permitem tentativas. O protocolo aprovado deste piloto exige parar sem retry, por isso essa orientação não foi aplicada automaticamente. A consulta pública não foi uma chamada Gemini nem carregou documentos do projeto.

Não há evidência para diagnosticar quota, indisponibilidade global, problema específico da conta ou erro de schema nesta tentativa. Metadados/contagens disponíveis não garantem capacidade de geração. O registro v12 conserva o status HTTP, mas não o corpo detalhado desse erro; ele não pode ser reconstruído depois.

Inspeção do cliente histórico encontrou duas razões para a perda de detalhe: o helper consulta operação sem o prefixo do namespace, e a exceção de parada em 503 pode ser levantada acima desse helper. A correção foi feita em um módulo novo **offline**, `extraction_poc_provider_evidence_v13.py`, sem alterar o cliente v12 medido. A versão v13 é do candidato, não início da tarefa 13.3.

O cliente candidato intercepta a exceção de parada, acrescenta somente status/mensagem redigidos e limitados à reserva nova do próprio namespace/braço/método e relança a mesma parada. Não repete a chamada, modifica linhas históricas, altera orçamento/flags, repara respostas ou inventa causa quando o corpo não existe. Falha ao acrescentar metadados também não apaga a reserva nem substitui a parada original. A chave é redigida antes de truncar a mensagem; corpo bruto/cabeçalhos não são registrados. CLI externo v13 sempre bloqueado, sem auth/release próprios ou integração à execução consumida.

Cinco testes novos com transporte simulado comprovam HTTP 503/400 com evidência segura, ausência de retry, histórico intacto, mensagem sem chave, corpo ausente sem causa inventada, limite de tamanho e preservação da parada quando o acréscimo de metadados falha. Nenhuma requisição de diagnóstico real adicional foi feita. Isso não recupera o corpo perdido da tentativa 546 nem comprova disponibilidade futura do provedor.

## Regressão e arquivos

Suíte completa `docs/`: **328 testes aprovados**, incluindo os cinco novos. A primeira execução teve três erros exclusivamente por falta das fixtures antigas v2 em `/tmp`; seis ativos gen/dev necessários aos testes foram recriados com hashes congelados idênticos e a suíte passou. Nenhuma avaliação/negativo foi renderizado ou usado para ajustar solução. API/frontend/RC não foram alterados; não se alega nova regressão completa desses aplicativos nesta etapa. Os 51 arquivos preexistentes não rastreados e todas as fontes/entradas vinculadas ao release v12 foram preservados por hash.

Evidências versionadas: `phase-13.2-pilot-summary-v12.json` (cópia inalterada do runtime), `phase-13.2-pilot-results-v12.json.gz`, `phase-13.2-pilot-attempts-v12.json`, `phase-13.2-pilot-preflight-v12.json` e `phase-13.2-pilot-assessment-v12.json` (interpretação explícita de critérios sem medição). Restauros temporários e hashes de logs estão na avaliação consolidada.

## Continuação

A autorização v12 foi **consumida**. O gate recusou repetição antes de credenciais com `pilot_initial_ledger_changed_or_authorization_consumed`. Saldo provedor/global não é autorização de retomada; o braço integral atingiu seu teto e até novas consultas comuns podem aumentar sua atribuição. Não reclassificar contagens, reiniciar ledger, trocar modelo/provedor, habilitar pagamento, aplicar retries ou ampliar limites implicitamente.

Antes de qualquer nova execução externa, é necessário um plano revisado que considere a capacidade do provedor, o teto integral esgotado, a contabilidade de toda tentativa e a autorização específica correspondente. O diagnóstico seguro v13 está disponível para essa preparação, sem executor externo habilitado. Nenhuma nova proposta foi ativada automaticamente após o 503.

**13.2 continua aberta**, sem validação real da correção v12, homologação de arquitetura, implantação ou avanço à 13.3. Os testes offline aprovados não substituem a medição que o provedor interrompeu.
