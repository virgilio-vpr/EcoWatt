# 13.2 — executor offline da matriz e caminho para encerramento v27

Em 12/12/2026, após “Ok seguir com os passos necessários para implantação da 13.2”, avançada a preparação do diagnóstico comparativo. Conforme PROJECT_SPEC,13.2 é prova de conceito e decisão de arquitetura, não liberação de produção: integração depende de aprovação explícita antes de13.3 e implantação está na Fase15. Este trabalho não promove a PoC nem inicia essas tarefas.

## Entrega implementada

`extraction_poc_matrix_v27.py` integra a leitura por linhas/colunas da revisão v24 à classificação/componente interno v26. Executa a matriz candidata inteira somente com transporte marcado como mock. Não contém cliente HTTP, carregador de credenciais ou opção live/execute. Não abre o ledger para escrita e não consome autorizações anteriores. O guard de entrada rejeita transportes sem is_mock=true; isso é controle de ensaio, não adaptador transacional seguro de produção.

Matriz de quatro documentos, ordem alternada congelada:

| Célula | Tarefa e entrada | Raciocínio candidato |
|---|---|---|
| A | Leitura do PDF sintético integral, hash conferido | MINIMAL |
| B | Leitura do texto local bruto congelado v21; nativo quando disponível, OCR no digitalizado | MINIMAL |
| C | Classificação da transcrição comum e target_ids, sem gabarito | MINIMAL |
| D | Mesma tarefa/entrada de C | HIGH |

Ordem A/B/C/D no primeiro e terceiro documentos, B/A/D/C no segundo e quarto. Mesmo contrato/instruções entre A/B, mudando representação; mesmos dados/schema/instruções entre C/D, mudando nível de raciocínio. Não há geração de padrão, biblioteca, fallback ou etapa de avaliação cega neste executor.

O contrato candidato de leitura, em `phase-13.2-matrix-reading-contract-v27.json`, devolve rótulo em português, página/localização declarada e colunas/valores literais por cobrança; total pago e DMCR ficam separados. Recusa página diferente de1, localização vazia, duplicatas, valores vazios, colunas fora da declaração e quantidade de células incompatível. Não converte decimal, percentual ou sinal e não inventa quantidade/preço/tarifa nas linhas curtas. Unknown ou divergência não são reparados.

A pontuação compara as40linhas/302células faturáveis revisadas, ordem/rótulos e os quatro totais/DMCR por representação. Nas oito células A/B isso soma604posições de célula; nas oito C/D soma88alvos (44por nível). Mantém denominadores em omissões/abstenções. Localização declarada não equivale a caixa/linha visual comprovada: `source_location_visually_verified=false` permanece explícito, impedindo alegar proveniência visual homologada.

**Escopo da leitura desta matriz:** quadro faturável, total e DMCR. Não cobre como métrica principal as154linhas completas, cabeçalhos, contratadas e todas as leituras da memória. Essa convenção diagnóstica precisa constar da revisão do protocolo antes de qualquer rede; não substitui a cobertura e os critérios integrais de13.2 nem autoriza reduzir uma avaliação final. As fontes completas permanecem no payload para evitar seleção guiada pelo gabarito.

## Limites, registro e falhas

Uma consulta mock de metadados,16contagens frescas do payload completo e16gerações: máximo33. Contagem>12000 interrompe antes da geração. Uso reportado exige inteiros não negativos para entrada/saída/thinking; entrada≤12000 e saída+thinking≤4000. Não assumir thinking=0 quando metadado faltar. O formato interno de contagem neste mock não prova integração correta com o countTokens real: o futuro adaptador deve ser verificado separadamente contra REST.

Diário exclusivo com permissão0600, eventos iniciados/finalizados, hash do pedido/resposta encadeado, ordem de chamadas e tempo local do transporte mock. Diário existente é recusado, inclusive após sucesso/falha; não há resume ou retry. Payload alterado pelo transporte é recusado. Qualquer HTTP inesperado, timeout, exceção de transporte, truncamento, falta de uso, limite, quebra de integridade ou falha de schema encerra o ensaio e marca diário consumido. Divergência de conteúdo ou conflito semântico com schema válido é registrado como recusa, sem aceitar fatura, e a matriz prossegue para medir os contrastes previstos. Não há ajuste/retry da célula recusada; o resultado final diferencia completed de completed_with_rejections. A interrupção é registrada sem considerar o resultado correto ou admitido.

Os tempos medidos são do callback local, e os tokens100/100/0 são fixtures explícitas do simulador: **não são tokens/latência observados no Gemini**. Este diário não substitui o ledger privado, sua contabilidade por braço ou uma liberação de rede. Os23testes novos exercitam sucesso completo,HTTP503/metadado/contagem/geração,timeout,exceção,MAX_TOKENS,thinking ausente/estourado,schema/sinais/abstenção,mutação/colunas/página,recusa de live/resume,gabarito fora da entrada, cadeia de hashes e comparação PDF/texto mesmo após uma resposta de conteúdo recusada.

## Resultado do ensaio

`phase-13.2-matrix-rehearsal-v27.json` contém33chamadas simuladas e16células válidas, com604/604células literais e88/88alvos exatos contra respostas-oráculo. Os componentes internos dos UFER seguem a regra ENEL existente v26; os rótulos continuam portugueses e UFER continua reativo. Zero API/credenciais, zero precisão de provedor medida, zero faturas/padrões/cálculos financeiros aceitos. O resultado `ready=false` não é uma decisão de arquitetura.

As respostas-oráculo têm acesso à referência somente dentro do simulador. Os pedidos enviados ao callback têm PDF/texto e instrução/schema; não têm expected_classification, literal_values, domain_attribution ou registro de regras/gabarito. Isso testa a montagem, não demonstra que o modelo produziria as mesmas respostas.

Reprodução offline, com os quatro PDFs temporários gen/dev do manifesto disponível em /tmp/ecowatt-v22/assets:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=docs python3 -c 'from pathlib import Path; import tempfile; from extraction_poc_matrix_v27 import run,Oracle; r=Path.cwd(); d=tempfile.TemporaryDirectory(); result=run(r,"/tmp/ecowatt-v22/assets",Path(d.name)/"journal.jsonl",Oracle(r)); print(result["status"],result["mock_requests"],result["completed_cells"]); d.cleanup()'
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py'
```

## Gates para encerrar13.2 e só depois integrar

1. **Preparação offline:** contratos e fontes revisadas pelo agente, regra interna UFER conferida, pontuação por células e ensaio completo de falhas agora implementados. A revisão não é humana independente nem cega; geometria/localização visual, esquema de leitura completo e telemetria de recursos/custo local ainda precisam de validação própria.
2. **Protocolo diagnóstico congelado:** revisar explicitamente os critérios/leitura por células acima, manter caráter exploratório dos quatro gen/dev observados, auditar orçamento completo e implementar/verificar adaptador com ledger real, reserva atômica, limite por braço, fonte/payload/modelo/capacidade e credenciais separadas. Não substituir o transporte mock por rede implicitamente.
3. **Autorização específica e diagnóstico externo:** só após os gates técnicos, apresentar liberação finita com até33solicitações, sem retry; tetos atuais 755globais/provedor e389por braço, mantendoUS$20 e apenasGemini FreeTier/sintéticos. Reserva conservadora:568→601, integral301→334, adaptativo263. O saldo e este pedido de continuidade não reabrem pilotos consumidos. Não há execução externa autorizada por este artefato.
4. **Avaliação e decisão de arquitetura:** estabilizar candidato com resultados do diagnóstico; preparar pacote novo independente/revisado e comparação integral/atual/adaptativo pelos critérios originais de precisão, impacto financeiro, reutilização, negativos, custo e latência. Não reutilizar o gen/dev observado como prova cega, reduzir amostra para caber ou reclassificar o rateio. Os limites remanescentes precisam ser reavaliados antes dessa proposta; diagnóstico33não reserva a comparação187.
5. **Fechamento e implantação:** somente com evidências satisfatórias e aprovação explícita, encerrar13.2 e decidir arquitetura. Depois seguir13.3+ e demais fases previstas. Nenhuma promoção automática de padrão/PoC, alteração de motor/RC/D1–D24 ou implantação ocorreu nesta etapa.

## Integridade

Ledger real permanece568/SHAab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58; cada ensaio verifica o hash antes/depois.51arquivos preexistentes não rastreados preservados; código e evidências anteriores/produção permanecem intactos. A suíte docs completa é conferida antes do commit; nenhuma nova regressão completa API/frontend ou validação de implantação é alegada.

Validação final: **551 testes docs aprovados (528 anteriores +23 novos)**. Os793arquivos preexistentes da baseline desta etapa permaneceram idênticos por hash antes da atualização documental, incluindo ledger, produção, fontes e resultados antigos.51não rastreados preexistentes preservados. A suíte emitiu ResourceWarning de conexões SQLite em testes existentes, sem falhas; esses arquivos históricos não foram alterados nesta etapa.
