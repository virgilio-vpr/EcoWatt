# 13.2 — preparação comparativa offline v21

Em 10/12/2026, após “Eu autorizao seguir com as recomendações.”, preparada a separação experimental entre leitura e classificação. Essa instrução dá continuidade ao trabalho; não é registrada como autorização para chamar APIs num protocolo ainda sem referência de leitura revisada, cotação e liberação congeladas. Nenhum executor anterior foi reaberto. 13.2 permanece aberta, arquitetura não homologada e 13.3 não iniciada.

## Entrega e reprodução

- `extraction_poc_comparative_v21.py`: ferramenta sem cliente externo, credenciais ou opção execute. Verifica hashes dos quatro PDFs sintéticos gen/dev já selecionados pelo v20, extrai localmente com Smalot e OCR existentes e produz recibos de texto/linha/página. Não lê referência financeira nem respostas antigas.
- `phase-13.2-comparative-sources-v21.json`: oito transcrições brutas (quatro documentos × texto/OCR), IDs por linha, hashes e auditoria determinística separada. Página 1 validada pelo manifesto congelado; IDs são ordem do extrator, não caixas visuais. Evidência sintética apenas.
- `phase-13.2-comparative-contracts-v21.json`: instruções e schemas candidatos distintos para transcrição literal e classificação por ID de evidência. Não é payload liberado para provedor; não foi demonstrado cabimento em tokens nem compatibilidade do schema.
- `test_extraction_poc_comparative_v21.py`: testes de alteração de evidência/hash, rótulo sem quadro, nota, desconhecido, DMCR, duplicação, posto/origem, divergência entre fontes e denominadores com omissões/extras/sinais/null/zero.

Reprodução, na raiz Linux, com os quatro ativos sintéticos v20 presentes:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=docs python3 docs/extraction_poc_comparative_v21.py --root /home/vpr/projetos/EcoWatt --assets /tmp/ecowatt-13.2-diagnostic-v20-assets --output /tmp/ecowatt-v21-new-sources.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py'
```

A saída usa criação exclusiva, sem substituir pacote existente. Os ativos temporários precisam manter os hashes do manifesto; a ferramenta não recria nem obtém documentos externos automaticamente.

## Achado local e divisão de responsabilidades

| Documento sintético | Fonte nativa/OCR | Linhas reativas identificadas pelas regras existentes | Reconciliação |
|---|---|---|---|
| v11r2-family-01-case-01, Azul nativo | 44/78 linhas | 4/4 | Abstenção por textos distintos |
| v11r2-family-02-case-01, Verde nativo | 33/60 linhas | 0/0 | Abstenção por textos distintos |
| v11r2-family-01-case-02, Azul digitalizado | 0/78 linhas | indisponível/4 | Fonte OCR única; valores não verificados |
| v11r2-family-02-case-03, Verde híbrido | 33/60 linhas | 0/0 | Abstenção por textos distintos |

Nos Azul, a auditoria da regra v9 existente reconhece três UFER como reactive_energy_excess e um UFDR como reactive_demand_excess, com vínculos de linha de rótulo e valores. Isso é uma análise de fontes sintéticas locais; não é reclassificação da resposta 568, regra nova de produção, fatura admitida ou prova financeira. Zero linhas reativas nos Verde não certifica ausência em documentos arbitrários.

A reconciliação é deliberadamente conservadora: qualquer diferença literal entre duas fontes não vazias bloqueia a composição. Diferença de linhas/espaçamento não prova divergência numérica ou semântica. A etapa seguinte precisará conferir células e geometria antes de decidir se diferenças são apenas de apresentação. Fonte nativa vazia no digitalizado é indisponibilidade, nunca ausência comprovada de cobranças. DMCR não vira item faturável por aparecer no texto; a ferramenta não propõe cobrança técnica.

Responsabilidades candidatas: parser transcreve e preserva origem; regras conhecidas auditam papéis somente quando o quadro/colunas sustentam o vínculo; modelo trata classificação isolada com abstenção para desconhecidos; guardas existentes mantêm a decisão final de admissão. Não há ligação deste pacote à extração ou cálculo de produção.

## Alternativa especializada

A documentação oficial do [Document AI Custom Extractor](https://docs.cloud.google.com/document-ai/docs/custom-extractor-overview), consultada em 10/12/2026, descreve extração customizada com modelos que usam layout e opções de templates. É alternativa de investigação se a matriz Gemini não alcançar os critérios, não garantia de acerto em faturas EcoWatt. Sua comparação exigiria mesmo conjunto independente e métricas de leitura, classificação, rejeição e custo total, incluindo configuração/treinamento e revisão. Confiança do fornecedor não substituiria as guardas.

O escopo vigente permite somente Gemini Free Tier. Portanto não foi criado projeto/processor, habilitado faturamento, enviado documento nem contratado serviço. Qualquer avaliação Document AI dependerá de mudança explícita de escopo e plano/orçamento próprios. Avaliar modelo Gemini mais capaz também continua uma etapa posterior, com elegibilidade Free Tier a verificar.

## Limites, validação e próximo gate

Zero chamadas externas, zero credenciais carregadas e zero cálculos financeiros. Ledger real permanece com 568 solicitações e SHA-256 `ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58`. Tetos 755 globais/provedor, 389 por braço e US$20 preservados. Autorizações dos pilotos anteriores permanecem consumidas. O envelope de 33 chamadas do plano v21 continua candidato, sem liberação: não há uso implícito do saldo.

Próximo gate: revisão independente da transcrição de leitura com vínculo visual/células, referência semântica e denominadores congelados, validação dos IDs únicos e de origem no contrato de classificação, métricas completas por célula, simulação do orçamento e sintaxe thinking no endpoint exato. Depois congelar a proposta de medição e obter autorização específica. Não emitir certificado humano para transcrições geradas automaticamente. Não há resultado PDF versus texto no Gemini nem minimal versus high; há somente fontes locais preparadas para essa comparação.

Nenhuma alteração em produção, RC/D1–D24, código/respostas históricos ou 51 arquivos preexistentes não rastreados. 441 testes docs aprovados (425 anteriores + 16 novos); os 755 arquivos da baseline anterior a este planejamento passaram na conferência de hashes e os 51 não rastreados preexistentes permanecem intactos; não se alega nova regressão API/frontend nem homologação.
