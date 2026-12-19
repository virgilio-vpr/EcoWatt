# Tarefa 13.2 — instrumentação e executor candidato v2

Preparação exclusivamente local em **05/12/2026**, continuando o [plano da amostra v2](phase-13.2-synthetic-review-v2.md). **82 testes locais aprovados, sem skips**, incluindo 16 testes novos de instrumentação/guardas. Suíte completa Python passou; após incluir hashes das ferramentas/dependências, os 16 testes específicos passaram novamente. A suíte completa também emitiu `ResourceWarning` por conexões SQLite de fixtures não fechadas; nenhuma falha. As conexões das novas fixtures foram fechadas explicitamente. API/frontend não foram reexecutados, e seus resultados anteriores não são apresentados como execução nova. Sem código de produção alterado.

## Entrega concreta

- `extraction_poc_metrics_v2.py`: comparação por campo antes e depois da rejeição; omissões permanecem no denominador, com presença distinguida de `null`. Alinhamento biunívoco de itens pela maior concordância de campos, sem alterar extração ou referência. Inversão da ordem não gera erro artificial; categoria/unidade/posto incorretos continuam erros. Itens extras e campos inesperados impedem igualdade. Precisão/recall de itens exigem item inteiro correto. Geração/desenvolvimento ficam fora dos índices de avaliação. Agregação por campo, formato, modalidade e condição; mediana, N, máximo e p95 nearest rank incluem falhas. Ausência de cobrança em referência rejeitada não gera um denominador fictício de zeros.
- `extraction_poc_telemetry_v2.py`: coleta por processo PHP com GNU time, separada do pico cumulativo do executor. Registra etapas, CPU, RSS máximo, duração e observações sintéticas da validação em memória; sem texto da fatura na telemetria de recursos. Mata o grupo de processos se estourar timeout.
- `extraction_poc_resources_v2.py`: integração amostrada de RSS da árvore Python/filhos durante intervalos sem sobreposição, por padrão a cada 20 ms. Registra intervalo efetivo, amostras, CPU e custo local estimado em decimal pela convenção do protocolo (US$ 0,10/CPU-hora + US$ 0,01/GiB-hora). RSS soma páginas compartilhadas por processo e amostragem pode perder filhos curtos: é estimativa, não memória exata nem preço contratado. Custo da preparação comum fica separado; oráculo financeiro de benchmark é excluído do custo da extração e registrado à parte.
- `extraction_poc_prepare_v2.py`: conferência de 60 ativos e referência, geradores, separação dos conjuntos, ausência de sobreposição com o v1 observado e revisão vinculada aos hashes exatos de manifesto/referência/CSV. Certificado v1 não aprova v2. Leitura imutável do livro privado, com recusa se houver WAL ativo, mudança durante leitura ou arquivo ausente; não cria nem reinicia livro.
- `extraction_poc_execute_v2.py`: executor candidato, com preparação padrão sem credenciais. Isola os resultados em novo runtime, vincula código/entradas e verifica identidade na retomada. Reaproveita extração, contrato, padrões e cálculo existentes; mantém admissão de padrão por roundtrip da própria geração e não admite padrões da avaliação. Contagens compartilhadas são preparadas e registradas antes dos braços; falha impede retomada silenciosa. Solicitações usam a contabilidade existente, sem parâmetro para substituir o livro ou ampliar tetos. O fluxo dos três braços e a retomada foram exercitados **com mocks**, somente sobre fixture de geração.

## Evidência e congelamento candidato

[Diagnóstico reproduzível](phase-13.2-instrumentation-v2.json) e [congelamento candidato de código/entradas](phase-13.2-execution-freeze-v2.json). O congelamento inclui os módulos experimentais, manifesto/referência/CSV v2, fontes de aplicação/cálculo usadas pelo bridge, dependências e ferramentas OCR disponíveis. Mudança exige um novo arquivo de congelamento; a ferramenta recusa sobrescrever. Não é aprovação de referência, autorização externa ou homologação do ambiente. Registrar versões e quotas efetivas do fornecedor na futura medição continua necessário.

O pacote v2, seus hashes e os documentos v1/resultados históricos foram preservados. Não foi gerado certificado de aprovação v2. O livro privado permanece em **184 solicitações**, SHA-256 `ac4e3dfdd4ce22fd35507107fb4a2f75ee753a367d544a2d5645a8b0291ee8c0`. **Zero chamadas externas**, nenhuma credencial carregada e nenhuma extração sobre avaliação v2. As saídas de mocks não são novas respostas do Gemini, taxa de precisão, latência comparativa ou evidência de melhora.

## Guardas e pendências para a rodada

A tentativa local de `--execute`, sem aprovação, foi recusada **antes da inicialização do cliente**, sem criar runtime de comparação. Limites ativos permanecem **200/provedor e 100/braço**. Já existem 60 inferências integrais, 60 adaptativas, 60 contagens comuns e quatro consultas históricas: atribuição atual de 90 por braço. A próxima passada de até 180 solicitações projeta acumulado **364** e **180 por braço**, contando metade das 120 contagens comuns acumuladas. **400/200 continua apenas proposta**, sem aprovação implícita de “seguir”. A reserva atual de 16 pedidos foi preservada.

Antes de liberar medição:

1. Revisão humana independente da referência v2, vinculada aos três hashes, com responsável/data e horas de revisão registradas separadamente. Correções exigem nova versão antes de medir; não alterar este pacote silenciosamente.
2. Aprovação explícita de limites suficientes para a rodada. A alteração dos tetos e seu registro não foram feitos nesta entrega.
3. Conferir modelo/quota/tier dentro da autorização e da reserva. O candidato mantém essa etapa como bloqueio; não consulta disponibilidade automaticamente.
4. Registrar horas humanas e fechar o relatório de custo a partir de medições reais. Há coleta local e preparação para métricas, mas custo total, amortização e ponto de equilíbrio continuam inconclusivos sem a rodada. O comparador não inventa economia percentual quando o integral custa zero ou faltam dados de faturamento.
5. Depois de resolver os bloqueios, atualizar a liberação do executor de forma explícita, produzir novo congelamento e medir sem ajustar saídas com a avaliação. O congelamento atual declara `external_execution_enabled: false`; a preparação nunca muda isso automaticamente. Regressão completa e decisão de arquitetura continuam condições de fechamento de 13.2.

No leitor atual, respostas rejeitadas internamente podem não devolver observação parcial. Essa indisponibilidade é registrada, e os campos continuam no denominador como erros. A medição não apresentará essa observação como pré-validação completa do leitor. No adaptativo e na resposta LLM, a instrumentação retém a observação anterior à admissão do harness, inclusive quando a semântica ou o contrato são recusados. A normalização usa só schema/fonte e matching determinístico de ociosas; nunca a referência para corrigir a saída.

## Reprodução offline

```bash
cd /home/vpr/projetos/EcoWatt
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_prepare_v2.py --verify-freeze docs/phase-13.2-execution-freeze-v2.json
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_execute_v2.py --freeze docs/phase-13.2-execution-freeze-v2.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py'
```

Os dois primeiros comandos são somente leitura/preparação. O corpus visual deve continuar materializado na pasta registrada; se desaparecer do `/tmp`, regenerar em pasta nova e conferir os hashes congelados. Não usar o executor histórico v1 para outra avaliação. **13.2 permanece aberta; arquitetura não aprovada; 13.3 não iniciada; RC/D1–D24 preservados.**
