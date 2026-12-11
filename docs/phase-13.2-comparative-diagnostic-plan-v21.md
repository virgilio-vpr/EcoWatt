# 13.2 — diagnóstico comparativo e protocolo candidato v21

Data: 10/12/2026. Planejamento offline solicitado pelo usuário após o piloto v20. **Não autoriza execução externa.** 13.2 aberta; arquitetura não homologada; 13.3 não iniciada. Ambiente conferido: `/home/vpr/projetos/EcoWatt`, branch `fase-13`, HEAD `287fbbd`.

## Diagnóstico disponível e limites da evidência

Fontes locais: `phase-13.2-scaled-pilot-report-v20.md`, `phase-13.2-scaled-pilot-role-audit-v20.json` e builder `extraction_poc_scaled_v19.py`. Respostas e evidências antigas continuam recusadas e imutáveis.

| Camada | Evidência v20 | O que ainda falta distinguir |
|---|---|---|
| Transporte | HTTP 200, STOP; sem retry ou truncamento informado | Não demonstra leitura correta |
| Representação | Schema inteiro passou; 126 inteiros e 11 null | Valores/escalas ainda não confrontados com origem |
| Leitura | Rótulos UFER/UFDR constam da resposta | Rótulo gerado não prova transcrição fiel da origem ou vínculo correto com colunas |
| Semântica | Três UFER como active_consumption; UFDR como measured_demand | Efeito de modalidade de entrada, tarefa conjunta e raciocínio não isolado |
| Admissão e cálculo | Recusa unexpected_reactive_nature; quatro conflitos na auditoria | Nenhuma fatura/padrão/cálculo aceito; sem medida financeira |

Não há comparação controlada de tier que sustente atribuir o erro ao Free Tier. Schema válido não verifica a verdade de uma classificação. Nova correção de campo seguida de piloto isolado não resolveria essa lacuna causal.

## Configuração: verificação documental, sem alteração

Fontes oficiais consultadas em 10/12/2026:

- [Ficha Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite): modelo orientado a baixa latência e custo, com entrada PDF e texto.
- [Thinking](https://ai.google.dev/gemini-api/docs/thinking): tabela indica minimal padrão e níveis minimal/low/medium/high para 3.5 Flash-Lite.
- [Mudanças de parâmetros](https://aistudio.google.com/docs/whats-new-gemini-3.6#api-changes-and-parameter-updates): temperature/top_p/top_k são ignorados e depreciados nesses modelos; gerações futuras podem recusá-los.
- [Structured outputs](https://ai.google.dev/gemini-api/docs/structured-output): contrato JSON estruturado; a fidelidade ao documento continuará sendo verificada separadamente.

O builder v19 envia temperature=0 e não explicita thinking. Portanto temperature=0 não é controle comprovado de determinismo; o padrão documentado não é telemetria do raciocínio efetivamente usado na tentativa 568. Não modificar o builder congelado. Um futuro candidato deve explicitar minimal/high, remover parâmetros depreciados e conferir a sintaxe REST de generateContent, sem migrar automaticamente para Interactions/Vertex. Documentação e disponibilidade Free Tier do endpoint/modelo devem ser reconfirmadas antes de qualquer autorização. Não usar faturamento habilitado como fallback.

## Separar as tarefas antes de medir

1. **Leitura sem classes:** produzir linhas/células observadas, rótulo literal, unidade, valores literais, página e posição/identificador de origem. Não pedir item_type, natureza, posto ou cálculo nesta etapa. Guardar saída bruta e abstenção; não completar vazios.
2. **Classificação isolada:** receber apenas a transcrição congelada, sem imagem/PDF, gabarito ou valores esperados. Retornar tipo, natureza, posto, componente e IDs de evidência. Não alterar rótulos/números. Assim é possível medir semântica sobre leitura de referência e sobre leitura automática separadamente.
3. **Admissão:** composição experimental só após vínculo verificável entre saída e fonte; contrato v19 e guardas existentes continuam necessários. Nenhuma saída do diagnóstico entra em produção ou biblioteca de padrões.

A transcrição local bruta deve ser congelada antes da comparação: extrator nativo existente para PDF com texto, OCR local existente para digitalizado e ambos separados para híbrido. Registrar versões, hashes, páginas e ordem de células; conflitos nativo/OCR devem resultar em abstenção. Não fornecer ao modelo texto corrigido a partir do gabarito. Uma transcrição independente conferida serve somente ao braço de classificação isolada e à pontuação, identificada como tal.

## Matriz candidata e hipóteses

Selecionar previamente quatro documentos sintéticos de geração/desenvolvimento: Azul nativo, Verde nativo, digitalizado e híbrido, com UFER, UFDR e memória DMCR no conjunto. IDs e hashes ainda devem ser congelados; não abrir avaliação/negativos observados para ajustar. Casos já observados são diagnóstico de desenvolvimento, sem alegação cega.

| Célula | Entrada/tarefa | Modelo e raciocínio | Contraste |
|---|---|---|---|
| A | PDF, somente leitura | Flash-Lite minimal | Leitura multimodal |
| B | Texto local bruto, somente leitura | Flash-Lite minimal | A/B: representação, mesmo documento |
| C | Transcrição conferida, somente classificação | Flash-Lite minimal | Semântica sem erro de leitura |
| D | Mesma transcrição de C, mesma classificação | Flash-Lite high | C/D: efeito do raciocínio |

Uma observação por documento/célula; ordem alternada previamente congelada. A/B mantêm instruções/schema, mudando apenas a representação. C/D mantêm entrada/schema/instruções. Não comparar A com C como se só o formato tivesse mudado. Classificador determinístico é uma análise local adicional, não uma inferência. Aplicar localmente as regras às transcrições A/B para observar propagação do erro, sem novas chamadas.

Capacidade do modelo fica para etapa posterior: se C/D falharem, encerrar este diagnóstico e preparar proposta própria com outro Gemini disponível no Free Tier, mesmos dados e tarefa, modelo exato e orçamento novo. Não nomear candidato como disponível sem verificação, nem trocar modelo durante o ensaio. Quatro documentos não estimam generalização nem substituem os critérios completos da 13.2.

## Regras determinísticas candidatas

Considerar regras apenas quando o rótulo estiver comprovado no quadro da origem, com página/linha e associação inequívoca às colunas: UFER como consumo reativo; UFDR como demanda reativa excedente; DMCR da memória técnica excluída de cobrança, conforme RN-5/D18 existentes. Natureza/posto/componente só quando explícitos e inequívocos. Não deduzir pela posição da linha, unidade ou valor isoladamente; não preencher natureza/quantidades/tributos ausentes.

Conflito de rótulos, origem ilegível, ausência de posto obrigatório ou divergência OCR/nativo: abster e recusar. source_label produzido pelo modelo sozinho não comprova origem. Testes futuros devem cobrir rótulo citado em nota fora do quadro, prefixos parecidos, UFDR versus DMCR, crédito, repetição, ordem invertida e ambiguidade. Não reclassificar a resposta 568 para aceitá-la; regras só seriam candidato experimental novo, comparado separadamente e sujeito às mesmas guardas.

## Métricas e encerramento definidos antes da medição

- Leitura: células/linhas exatas sobre todas as esperadas, omissões, extras, duplicações, vínculo linha-coluna, rótulos e sinais/null/zeros; números comparados sem arredondamento reparador. Publicar numerador/denominador por documento e formato.
- Semântica: matriz de confusão por tipo e acerto conjunto tipo/natureza/posto/componente sobre todas as linhas esperadas; abstenções e falhas contam como não acerto, sem removê-las do denominador.
- Segurança: erros críticos aceitos devem ser zero; contabilizar rejeições corretas e recusas de documentos corretos separadamente. Admissão estrutural não implica exatidão.
- Operação: chamadas incluindo metadados/contagens/falhas, tokens de entrada/saída/thinking quando reportados, latência e recursos OCR/local, reserva equivalente e gasto efetivo separadamente; custo desconhecido permanece desconhecido.

Conclusão favorável para preparar próximo candidato exige 4/4 leituras exatas na representação escolhida e 100% das classificações esperadas na configuração escolhida, nenhum erro crítico aceito e nenhuma alteração de valores/origem. Empate favorece menor custo/latência, com amostra insuficiente explicitada. Resultado parcial identifica camada a investigar; não habilita piloto de padrão nem arquitetura.

Congelar matriz completa: erro semântico recusado é resultado a registrar, sem corrigir prompt e repetir. Interromper antes do fim por quebra de guarda/integridade, dado não sintético, falha de tier/orçamento, HTTP/falha de schema/truncamento que invalide a célula; reportar células restantes como não medidas. Zero retries, substituições e retomada implícita. Matriz concluída ou interrompida encerra autorização específica; não expandir amostra automaticamente.

## Envelope proposto, ainda não autorizado

Planejamento atual: **zero solicitações externas**, sem credenciais. Ledger preservado: 568; SHA-256 ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58. Tetos aprovados 755 globais/provedor, 389 por braço e US$20 (15 API/3 local/2 encargos). Integral301/adaptativo263; reserva equivalente histórica US$4,6648. Autorizações anteriores consumidas.

Proposta futura máxima da matriz: 16 inferências + 16 contagens frescas + 1 metadado = **33 solicitações**, sem retry. Pior caso global 601/755. Para reserva conservadora, debitar todas as 33 ao integral: 334/389, adaptativo263/389; não criar braço para escapar do teto. Rateio contábil definitivo precisa ser congelado e validado antes da liberação. Limites por chamada permanecem 12000 entrada/4000 saída, sem aumento para high; cabimento do raciocínio deve ser comprovado ou a célula fica bloqueada.

Subteto proposto de reserva equivalente incremental US$0,50 e local US$0,10, ambos dentro dos tetos históricos, não gasto pago autorizado. Cotação oficial aplicável, contagem completa incluindo thinking e saldo local acumulado ainda não auditados: esses valores são limites candidatos, não prova de suficiência. Se não couber, bloquear e repropor; não aumentar tokens/tetos ou reduzir amostra silenciosamente. Esta matriz consome saldo e não reserva nem autoriza a comparação final de 187 chamadas; ela exigirá orçamento e rateio próprios.

## Próxima entrega offline

Preparar transcrições e proveniência dos quatro sintéticos, referência de leitura/classificação revisada, schemas separados, hashes, testes de ambiguidade e simulador de orçamento sem rede. Só depois elaborar liberação finita e solicitar autorização específica para medir, com disponibilidade Free Tier/custo verificados. Nenhum executor, configuração, ledger, resposta rejeitada, produção, RC ou D1–D24 foi alterado por este documento. Os 425 testes docs são evidência histórica anterior ao piloto, não resultado novo deste planejamento.
