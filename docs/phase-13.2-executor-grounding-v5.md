# Integração offline da guarda v5 — tarefa 13.2

Em 05/12/2026, a guarda limitada de origem foi integrada ao executor candidato `extraction_poc_execute_grounded_v5.py`. A tarefa 13.2 permanece aberta e a arquitetura não está homologada. Este trabalho não autoriza chamadas externas ou avanço à 13.3.

O executor usa a admissão v5 na extração integral, extração conjunta com proposta de padrão, reutilização local e fallback de desenvolvimento. A referência entra somente na pontuação posterior à admissão; a instrumentação antiga `observe_response`, que chamava a admissão histórica, não participa deste executor. Prompt, contrato, interpretador, executores antigos e regras financeiras permanecem nos arquivos históricos.

Texto nativo e OCR são obtidos antes da admissão. As evidências utilizáveis das linhas ociosas e DIC/COSIP devem concordar em campos, cardinalidade e posto explícito. Uma tabela declarada com evidência quebrada não pode ser ignorada em favor da outra fonte. Uma camada sem declarações pode ser suprida por OCR. Na reutilização por padrão, todos os campos presentes nas duas interpretações também são comparados antes do PHP; leituras ausentes no texto nativo podem ser completadas por uma interpretação OCR consistente. Conflito reconhecido na reutilização encerra o processamento sem fallback.

Cada resposta aceita recebe recibos com hash das fontes e os vínculos das linhas cobertas. Propostas de padrão exigem resposta previamente admitida pela guarda e replay guardado da própria geração, com igualdade de dados e avisos. Recibos históricos não são suficientes para a nova reutilização. Bibliotecas do ensaio ficam em temporários descartados; nenhuma promoção global é feita. Um diretório que já contenha `patterns.json` é recusado, preservando seu conteúdo.

O CLI candidato informa estado offline por padrão. `--execute` retorna bloqueio, sem instanciar cliente, carregar credenciais ou abrir o ledger para escrita. Uma futura ligação a transporte externo depende de proposta e autorização específicas; a autorização consumida do piloto v4 não é reutilizada. Nenhum teto foi alterado.

## Evidências e verificação

- `python3 -m unittest discover -s docs -p 'test_*.py'`: 167 testes aprovados, incluindo 15 testes novos de integração. As adulterações são fixtures de geração/desenvolvimento: quantidade inventada, omissão/duplicação na resposta e na origem, colunas deslocadas, proposta com colunas divergentes e conflitos nativo/OCR. Spies confirmam ausência de chamada PHP nos casos recusados antes dessa fronteira.
- `python3 docs/extraction_poc_rehearse_executor_v5.py --output /tmp/resultado-novo.json`: evidência reproduzível em `phase-13.2-executor-grounding-v5.json`. Lê exclusivamente os 18 documentos de geração/desenvolvimento e quatro respostas históricas congeladas; não executa avaliação ou negativos.
- 18/18 extrações locais manuais exatas e financeiramente iguais. 30/30 caminhos do executor exatos e financeiramente iguais: seis integrais, seis gerações de padrão, 12 reutilizações e seis fallbacks com biblioteca vazia. Seis padrões de fixture passam admissão temporária. São respostas simuladas derivadas do leitor local, sem LLM ou medição de generalização.
- Replay integrado: 406 e 407 recusadas; 392 e 394 preservadas como aceitas. A resposta crítica 407 é bloqueada antes do PHP. O resultado histórico do piloto permanece intacto.
- Zero solicitações externas e nenhuma credencial carregada. O ledger continua em 407 solicitações, com snapshot e hash antes/depois iguais. Tetos acumulados mantidos: 413/provedor, 210/braço, 600 globais; orçamento US$ 20, somente Gemini Free Tier e sintéticos em eventual rodada explicitamente autorizada.

O ensaio compara referências e snapshots financeiros somente após a admissão. As referências não alimentam as guardas nem os padrões. As fixtures manuais não representam novas respostas Gemini ou melhora cega. A execução real da aplicação não foi modificada; a suíte `docs/` verifica o código experimental e o ensaio usa PHP/OCR reais localmente.

## Cobertura ainda ausente

| Campo ou grupo | Conferência direta na guarda de origem | Limitação restante |
|---|---|---|
| Demanda ociosa e DIC/COSIP conhecidos | Oito campos numéricos, cardinalidade e posto quando explícito; cinco colunas exigem quantidade/preço/tarifa nulos | Protocolo sintético delimitado; rótulos desconhecidos são recusados. Posto sem rótulo continua resolvido pelo mecanismo histórico |
| Cabeçalho: mês, UC, subgrupo, modalidade e total pago | Não | Contrato e PHP verificam formato/coerência; falta vínculo direto independente com a origem para saída do modelo |
| Demanda contratada | Não | Quantidade/posto podem satisfazer validações sem transcrição fiel da origem |
| Demanda faturada, consumo ativo TE/TUSD e ultrapassagem | Não | Sem conferência biunívoca independente de todos os valores, tributos, componentes, postos ou omissões/duplicações |
| UFER e UFDR/DUR | Não | Validação semântica não comprova leitura fiel ou ausência na origem |
| Leituras técnicas `metered_demand` | Não | Falta conferir âncora, último número, posto, cardinalidade e separação de valores intermediários. Conflitos entre interpretações locais são recusados; a extração direta do modelo ainda pode inventar uma leitura coerente |
| DMCR e avisos explícitos de ausência | Não universal | Exclusão semântica e leitura local não equivalem à conferência independente de toda a memória técnica |
| Metadados de cada item, unidade e natureza reativa | Parcial via contrato semântico | Os recibos v5 não certificam todos esses campos contra a origem |
| Conflitos entre texto nativo e OCR | Linhas cobertas em geração/fallback; campos comuns interpretados na reutilização | Não é comparação universal de todas as linhas brutas das duas fontes |

O teste de limitação altera uma leitura técnica e usa um PHP simulado permissivo: comprova que a guarda v5 não cobre esse campo, sem alegar aceitação pelo PHP real ou pelo motor. Igualdade financeira também não comprova fidelidade de todos os campos, conforme a falha 407 já demonstrou.

O próximo trabalho recomendado continua offline: ampliar a conferência independente das leituras técnicas e dos demais grupos, com adulterações em geração/desenvolvimento. Não há proposta de novo piloto ou autorização externa neste registro.
