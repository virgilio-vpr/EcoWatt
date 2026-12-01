# EcoWatt — Preparação local da prova de conceito (13.2)

Data: 26/11/2026. Base: `f980760`, branch `fase-13`, pasta Linux estabelecida em 12.2. Planejamento inicial autorizado pelo usuário: inventariar as quatro pastas fornecidas, conferir duplicidades/períodos/modalidades/formato e separar geração de padrões da avaliação. **13.2 iniciada, não concluída. Plano B permanece preferencial e não homologado.**

## Resultado da inspeção local

Foram inspecionados **46 PDFs distintos**, totalizando **92 páginas e 27.255.408 bytes**, sem cópias de conteúdo idêntico. A inspeção estrutural anterior confirmou duas páginas e ausência de senha em todos. O inventário reproduzível usa Smalot 2.13.1, com a mesma configuração de limite de decodificação do leitor atual, sem iniciar Laravel, banco, fila ou serviços externos.

As unidades foram agrupadas somente em memória; os códigos abaixo não contêm seus identificadores. Modalidade e período são **indícios extraídos do texto**, não referência manual homologada. As modalidades vieram dos rótulos de demanda faturada, porque o rótulo explícito do cabeçalho não apareceu no texto selecionável. Todos os documentos indicam subgrupo A4; não se comprova cobertura de AS.

| Origem anônima | PDFs | Grupo provisório | Modalidade indicada | Referências indicadas | Geração / desenvolvimento / avaliação |
| --- | ---: | --- | --- | --- | --- |
| source-01 | 12 | consumer-01 | Verde | jul/2025–jun/2026 | 1 / 2 / 9 |
| source-02 | 12 | consumer-03 | Verde | fev/2025–jan/2026 | 1 / 2 / 9 |
| source-03 | 12 | consumer-02 | Azul | jan/2025–dez/2025 | 1 / 2 / 9 |
| source-04 | 10 | consumer-02 | Azul | jan/2026–out/2026 | 0 / 0 / 10 |
| **Total** | **46** | **3 grupos** | **24 Verde / 22 Azul** | | **3 / 6 / 37** |

Os códigos source seguem a ordem das quatro pastas fornecidas pelo usuário, sem registrar caminhos ou nomes de clientes. As duas últimas pastas aparentam continuar a mesma unidade Azul, portanto não são tratadas como dois clientes independentes. Não há repetição de unidade/mês nos metadados inferidos. A comparação de hashes detecta duplicatas exatas; cópias regravadas ou representações diferentes do mesmo documento dependem também da conferência de unidade/mês e visual. Valores ainda não foram conferidos com referência manual.

Três unidades consumidoras não equivalem a três famílias de layout. Nenhuma assinatura estrutural foi homologada nesta preparação; a quantidade de layouts independentes ainda precisa ser conferida.

Todos os PDFs têm texto selecionável nas duas páginas e entre três e seis objetos de imagem. Imagens podem ser logotipos, cabeçalhos ou quadros; sua presença não comprova PDF híbrido. Texto disponível tampouco comprova que toda a medição/tabela seja legível. Por isso, **nenhum formato foi marcado como homologado** e não se presume cobertura de digitalizados, híbridos ou imagens diretas apenas com estas séries. Não foi executado OCR nesta preparação.

## Separação congelada para os documentos reais

Artefato: [phase-13.2-local-inventory.json](phase-13.2-local-inventory.json). Impressão digital agregada do corpus: `4f21c0c3f2d53d56f026baa5f5069dfda8f76d5924a8a163f4e12de9b420fa13`. Os hashes de documentos individuais não são publicados; são usados em memória para deduplicação e para produzir a impressão digital agregada. Os IDs de documento são ordenados pelo hash, sem carregar nome ou unidade do cliente.

Política fixa anterior a qualquer geração/ajuste de padrão: primeiro mês de cada unidade/modalidade para geração, dois seguintes para desenvolvimento, demais para avaliação. Versões da mesma unidade/mês ficam juntas; modalidade conflitante ou unidade/mês não identificados causam quarentena, sem completar dados por suposição.

| Grupo provisório | Geração | Desenvolvimento | Avaliação reservada |
| --- | --- | --- | --- |
| consumer-01, Verde | document-041, jul/2025 | document-026, ago/2025; document-013, set/2025 | 9 documentos de out/2025 a jun/2026 |
| consumer-03, Verde | document-039, fev/2025 | document-031, mar/2025; document-029, abr/2025 | 9 documentos de mai/2025 a jan/2026 |
| consumer-02, Azul | document-028, jan/2025 | document-006, fev/2025; document-027, mar/2025 | 19 documentos de abr/2025 a out/2026 |

A leitura realizada até agora examinou metadados nativos para inventariar; não executou geração de padrões, não pontuou precisão de extração, não ajustou o leitor e não conferiu os campos de avaliação contra uma referência financeira. Os documentos de avaliação não podem orientar ajustes antes da primeira medição. Depois de congelados os resultados, eventual ajuste exige versão nova e outra amostra independente. Mudanças nos arquivos, metadados confirmados ou política de separação precisam ser registradas e revisadas, sem substituição silenciosa.

O corpus real é **complementar**: não substitui as 48 faturas sintéticas legíveis e os 12 negativos aprovados na 13.1, nem altera seus denominadores e critérios. As métricas reais devem ser relatadas separadamente das sintéticas. Não foram criadas referências de valores a partir da saída do leitor para usá-las como se fossem referência manual.

## Ferramenta e reprodução

[invoice_corpus_inventory.py](invoice_corpus_inventory.py) usa apenas a biblioteca padrão do Python e o PHP/Smalot já instalado. Lê os PDFs no local original, inspeciona somente arquivos PDF no primeiro nível de cada pasta, rejeita symlinks, verifica novamente os hashes após a leitura e não copia originais. Saída padrão: JSON com IDs opacos, agrupamentos provisórios, referências, modalidade/subgrupo indicados, contagens de texto/imagens e separação. Não grava texto, dados financeiros, unidades, nomes de arquivos ou caminhos dos documentos. Erros de subprocesso são descartados, sem expor stderr ou conteúdo privado. Há limite de 20 MiB por documento, 20 s por subprocesso, 384 MiB de memória PHP, 100 MiB de decodificação e 8 MiB de saída nativa recebida; falha fica indisponível/quarentenada.

Crie fora do Git um JSON privado, com permissões 0600, contendo a lista das quatro pastas locais na ordem informada pelo usuário. Não colocar esse arquivo ou originais no repositório. Exemplo de execução na pasta Linux, usando o arquivo privado preparado durante esta sessão:

```bash
cd /home/vpr/projetos/EcoWatt
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_invoice_corpus_inventory.py' -v
python3 docs/invoice_corpus_inventory.py \
  --sources-json /tmp/ecowatt-13.2-sources.json \
  --expected-fingerprint 4f21c0c3f2d53d56f026baa5f5069dfda8f76d5924a8a163f4e12de9b420fa13
```

O JSON privado de origens é temporário, não um artefato de entrega; recriá-lo se não existir em outra sessão. A execução não precisa de `.env` ou credenciais. O parâmetro `--expected-fingerprint` impede publicar resultado quando o conteúdo do corpus mudou. O inventário registra também a versão do protocolo e o hash da ferramenta usada; o hash agregado não detecta mudança do algoritmo, portanto versões de ferramenta/Smalot e a separação congelada devem ser comparadas antes da reprodução.

Validação desta preparação: **13 testes automatizados aprovados**, incluindo Smalot real com PDF sintético existente, agrupamento de cópias idênticas, versões da mesma unidade/mês, modalidades conflitantes, metadados ausentes/ambíguos, ausência de vazamento na saída, falha/timeout, assinatura inválida, symlink, alteração durante inspeção e recusa de corpus divergente. Nenhum teste usa fatura privada como fixture versionada. O código de produção e as regras RC permanecem iguais ao commit validado na 13.1; testes de regressão de API/frontend/E2E dessa etapa continuam registrados em [phase-13.1-baseline.json](phase-13.1-baseline.json). Não se afirma nova execução dessas suítes na preparação documental/local de 13.2; sua execução continua obrigatória para o fechamento da tarefa.

## Privacidade, orçamento e dependências para continuar

Processamento realizado inteiramente local, sem envio externo, sem gravar texto integral e sem copiar/excluir os arquivos originais fornecidos pelo usuário. A regra de limpeza de temporários da aplicação não significa apagar os arquivos pessoais na pasta Downloads. A biblioteca de padrões da aplicação não foi criada nem alterada. Nenhum administrador recebeu acesso aos originais pelo produto.

**Gasto em APIs: US$ 0,00; chamadas de extração externas: 0.** O teto de US$ 20 aprovado na 13.1 continua vigente, com os mesmos limites por provedor/braço/tentativa. Não foi feita compra, contratação ou chamada paga. A verificação de disponibilidade de credenciais examinou somente presença/ausência das variáveis convencionais de OpenAI, Anthropic e Gemini no processo e no `.env` do backend, sem exibir valores; nenhuma estava configurada. Isso não permite concluir que o usuário não possua contas externas; foi solicitada apenas a informação de quais provedores estão disponíveis, sem pedir chaves no chat.

Pendências necessárias para o teste de 13.2:

1. Conferir visualmente unidade, mês, modalidade e integridade dos quadros, começando pelos documentos de geração/desenvolvimento; ajustar apenas metadados comprovados, com registro da revisão do inventário. Preservar os 37 documentos de avaliação de qualquer ajuste de padrão.
2. Preparar referência manual revisada de todos os campos críticos, itens eventuais, estados de ausência/ilegibilidade e resultados financeiros com o motor determinístico. Congelar referência e versões antes da medição dos documentos de avaliação.
3. Construir/conferir as fixtures sintéticas aprovadas: 48 legíveis nas seis famílias e quatro grupos de formato, além de 12 negativos, incluindo mudança de layout e cobranças não presentes na geração. Não transformar versões do mesmo documento em amostras independentes.
4. Preparar PoC isolada, sem implantar ou alterar o fluxo atual, para leitor existente, LLM integral e Plano B. Confirmar provedores disponíveis, credenciais por mecanismo privado e quotas. Avaliar termos/retenção/minimização antes de uso externo; enviar somente entradas sintéticas ou efetivamente anonimizadas conforme protocolo. Os originais reais não têm autorização automática de envio a terceiros.
5. Medir todos os critérios aprovados por campo/documento, reutilização, chamadas, custo completo e latência, inclusive rejeições e falhas. Registrar limitações e executar a regressão completa. Sem comparação externa, referência manual ou corpus exigido, os critérios permanecem **não avaliados**, nunca aprovados por ausência de erro observado.
6. Submeter resultados e decisão de arquitetura ao usuário. **13.2 continua `[ ]`; não iniciar 13.3, não homologar Plano B nem remover o leitor atual.**


## Atualização de conectividade — 30/11/2026

O usuário escolheu começar pelo Google AI Studio/Gemini gratuito e configurou a chave num `.env` privado da raiz da pasta desta sessão, ignorado pelo Git. A credencial foi lida somente em memória, usada no cabeçalho de autenticação do endpoint oficial e não foi copiada, exibida ou registrada. Nenhum segredo foi incluído nesta entrega. A configuração do backend Linux não foi alterada.

Foi realizada uma consulta `GET /v1beta/models` ao endpoint oficial `generativelanguage.googleapis.com`: HTTP 200, 65 modelos listados, incluindo `gemini-3.5-flash-lite`, versão retornada `3.5-flash-lite-07-2026`. A duração observada dessa consulta foi 350,583 ms, sem qualquer inferência de latência de geração. O resultado reduzido e sem credenciais está em [phase-13.2-gemini-preflight.json](phase-13.2-gemini-preflight.json).

A lista de modelos não informa o tier do projeto: foi solicitada ao usuário a confirmação de que ele aparece como **Free tier** no Google AI Studio antes da primeira geração. Não será ativado faturamento ou usado modelo pago automaticamente. Até aqui: **zero chamadas de geração, zero documentos enviados e US$ 0,00 em inferência**. A consulta de conectividade não substitui os testes de extração, orçamento/quotas ou a comparação dos três métodos.

Os [termos dos serviços gratuitos do Google](https://ai.google.dev/gemini-api/terms#data-use-unpaid), consultados em 30/11/2026, permitem uso de entradas/respostas para melhoria de produtos e revisão humana, e orientam não enviar conteúdo pessoal, sensível ou confidencial. Por isso o piloto gratuito começará exclusivamente com **dados sintéticos**. As faturas reais continuam restritas à avaliação local. Autorização anterior de orçamento não se sobrepõe à escolha atual do usuário de começar gratuitamente. A avaliação e autorização de dados reais externos continuam pendentes.

A pasta `docs/` do ambiente Linux contém seis PDFs de faturas, além do PDF regulatório excluído desta contagem: todos têm duas páginas; cinco têm texto selecionável e um tem zero caracteres extraídos nas duas páginas, com objetos de imagem. Essa última observação identifica um candidato local a caso digitalizado, sem comprovar legibilidade/OCR. Não foi executado OCR, copiado original nem registrada informação identificadora dos documentos. Esses PDFs não foram adicionados ao inventário congelado nem usados para ajustar padrões ou como referência manual. Seu eventual uso exige preservar a separação independente e registrar a revisão do protocolo.

O próximo teste externo será uma entrada inteiramente sintética, com resposta e limites definidos antes da chamada, depois de confirmado o Free tier. A PoC permanece isolada; o leitor existente, a aplicação, a fila e as regras RC não foram alterados. **13.2 continua aberta e 13.3 não iniciada.**


## Primeiro teste sintético — 30/11/2026

O usuário confirmou que o projeto aparece como **Free tier** no Google AI Studio. Com essa confirmação, foram realizadas três chamadas sequenciais ao `gemini-3.5-flash-lite`, sem mudar modelo, prompt ou referência entre as medições por formato. A referência foi escrita antes das chamadas: mês, identificador fictício, subgrupo, modalidade, total pago, demandas contratadas ponta/fora de ponta, crédito negativo e estado `not_identified` da demanda ociosa não informada. Os valores são strings decimais; nenhuma economia ou fórmula regulatória foi solicitada à LLM.

| Entrada sintética | Campos iguais à referência | Tempo HTTP + validação | Tokens de entrada / saída / total |
| --- | ---: | ---: | ---: |
| Texto | 9/9 | 1.414,034 ms | 241 / 141 / 382 |
| PDF nativo gerado localmente | 9/9 | 1.418,818 ms | 624 / 141 / 765 |
| PNG renderizado desse PDF | 9/9 | 2.301,806 ms | 1.206 / 141 / 1.347 |

[Resultados reproduzíveis e hashes](phase-13.2-gemini-synthetic-results.json). Uma fatura pequena e inteiramente sintética, em três representações, **não são três documentos independentes** nem a execução do corpus aprovado. Os tempos não incluem preparação/renderização, não estimam p95 e não comprovam capacidade concorrente ou precisão em faturas reais. Não foram medidos leitura convencional, geração/reutilização de padrão ou impacto nos cálculos. A confirmação de Free tier veio do usuário, sem verificação independente de faturamento. Custo de inferência esperado nesse tier: **US$ 0,00**. Foram reportados 2.494 tokens totais em três requisições; não houve chamada paga autorizada ou fallback para outro modelo.

A ferramenta [gemini_synthetic_probe.py](gemini_synthetic_probe.py) envia somente seu próprio conteúdo sintético embutido. Não aceita documento externo, não lê faturas reais, não cria biblioteca nem altera Laravel/React. O padrão é dry-run, que não lê credenciais ou acessa rede. Live exige `--live --free-tier-confirmed --env-file /caminho/privado/.env`. A chave é enviada em cabeçalho ao endpoint oficial, sem aparecer em argumentos, URL, saída, logs ou resultados. O PDF é determinístico; o PNG vem do Poppler local, com temporários excluídos inclusive em falha. Não é a integração definitiva prevista na 13.4 nem o contrato universal de 13.3.

Limites do teste: candidato único, 1.024 tokens máximos de saída, 25 s de timeout HTTP, uma tentativa, sem ferramentas, Batch, cache explícito ou retries automáticos. PNG usa até 15 s na renderização e lado maior de 1.800 pixels; saída recebida da API limitada a 1 MiB. Campos extras/ausentes, dinheiro numérico em float, sinal incorreto, resposta truncada/bloqueada ou desconhecido convertido em zero não são aceitos. O uso reportado de entrada é conferido contra o teto de 12 mil tokens. Para a PoC completa, continuarão necessários reserva conservadora antes da chamada, controle persistente de consumo e de tentativas, além de métricas de OCR/renderização e financeiro; uma tentativa por invocação não impõe teto cumulativo entre execuções manuais.

Testes locais: **20 aprovados**, sendo 7 da nova ferramenta e 13 do inventário; todos sem rede e sem documentos privados. A renderização real do PDF sintético em PNG e a limpeza de temporários passaram. Casos simulados conferem ausência de chamadas sem opt-in/confirmacão/chave, sucesso, quota 429 sem retry, timeout sem retry, JSON inválido, campos extras, valores incorretos, dinheiro float, sinal de crédito e rejeição de truncamento. Nenhum código de produção foi alterado; regressão completa da aplicação permanece obrigatória para encerrar 13.2.

Reprodução sem rede:

```bash
cd /home/vpr/projetos/EcoWatt
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py' -v
python3 docs/gemini_synthetic_probe.py
```

Para repetir live, selecionar explicitamente `--input-format text`, `pdf` ou `png`, fornecer o arquivo privado de ambiente e contabilizar a chamada no orçamento da PoC. Não repetir automaticamente esta medição ou trocar o conteúdo depois de ver resultados para inflar sucesso. O estado atual é **conectividade/extração sintética inicial aprovada; arquitetura ainda não homologada**. A 13.2 continua aberta, preservando o corpus real congelado e o leitor atual; não avançar a 13.3.


## Corpus sintético completo preparado — 30/11/2026

Após autorização para seguir os próximos passos, foram materializados os 60 casos do protocolo: 48 legíveis nas seis famílias e 12 negativos. Os IDs, formatos, referência e hashes foram congelados antes de qualquer execução do leitor, LLM ou gerador de padrões sobre este corpus. A referência foi construída com valores fictícios em Decimal, sem dados privados e sem derivação da saída do parser. Os 46 documentos reais e sua separação continuam intactos. O pacote e a condição para avançar estão em [phase-13.2-synthetic-review.md](phase-13.2-synthetic-review.md).

Foram aprovados 29 testes locais (9 do corpus, 7 do teste inicial Gemini e 13 do inventário), sem skips. As 48 referências passaram os DTOs e as tolerâncias atuais; o serviço de reativos confirmou suas somas, sem Laravel/banco/fila. Isso valida o pacote, não a extração nem o motor financeiro completo. O conjunto inclui Verde com demanda única, Azul por posto, subgrupo A4/AS, tributos, ociosidade sem quantidade/preço e ordem invertida, crédito negativo, ultrapassagem, UFER/UFDR/DUR, COSIP, DMCR técnico, ausência explícita e falhas semânticas/de leitura. As famílias lineares, com quebra de linha e com colunas reordenadas são controles sintéticos; não representam homologação comercial de seis layouts reais.

Os assets foram criados em pasta temporária preservada para revisão; o gerador não sobrescreve uma saída existente e limpa intermediários. Manifesto, JSON de referência e CSV dos itens foram versionados, todos inteiramente sintéticos. Camadas nativa, digitalizada e híbrida foram verificadas com Smalot/Poppler; bytes de casos selecionados foram reproduzidos, sem afirmar reconstrução integral de todos os hashes em outra versão/ambiente. Ainda falta conferir visualmente a referência completa de maneira independente. O item 4 do protocolo aprovado em 13.1 exige essa revisão pelo usuário ou responsável independente antes da medição comparativa; por isso a rodada não foi iniciada. Não houve chamada externa nesta etapa e o gasto adicional de API é zero.

Após revisão, os próximos passos continuam sendo a instrumentação e execução dos três braços, sem publicação de padrões, sem implantação e sem modificar o leitor/RC. Permanecem pendentes controle persistente de chamadas/tokens, preparação da referência financeira completa, avaliação dos campos/negativos, custo total, latência e regressão de fechamento. O custo monetário de inferência no tier gratuito não permite, sozinho, demonstrar economia de API entre dois custos iguais a zero; registrar a limitação e separar valores tarifados equivalentes e custo local. **13.2 não foi marcada concluída.**
