# Conferência offline de cabeçalhos e demanda contratada — 13.2, v7

Em 05/12/2026, a guarda independente `extraction_poc_identity_grounding_v7.py` foi ligada ao novo executor candidato `extraction_poc_execute_grounded_v7.py`. Cabeçalhos e demanda contratada passam por essa guarda antes das admissões preservadas v6 (memória técnica), v5 (ociosa/DIC/COSIP) e PHP. A tarefa 13.2 permanece aberta; a aplicação, as regras financeiras e os arquivos históricos não foram alterados.

A leitura da origem usa somente rótulos fixos do protocolo sintético: `Mes/Ano:`, `Unidade Consumidora:`, `Subgrupo:`, `Modalidade tarifaria:` e `TOTAL A PAGAR`. Confere mês/ano, UC numérica com seus zeros iniciais, subgrupo A4/AS, modalidade Azul/Verde e valor total exato. Ordem física e caixa/acentos são normalizados; dígitos e valores não são reparados. A única transformação do mês é MM/AAAA para AAAA-MM. Não aceita rótulos duplicados, valores ilegíveis, formatos desconhecidos ou casas decimais ausentes.

Demanda contratada exige as âncoras declaradas `Demanda ponta - KW`, `Demanda fora de ponta - KW` ou `Demanda - KW`. A modalidade da própria origem define os postos: dois na Azul e um único na Verde. Quantidade, posto e cardinalidade devem coincidir com os itens propostos. A unidade kW, componente de demanda, natureza não aplicável, preços/tarifas nulos e campos monetários/tributários zerados são conferidos conforme o papel técnico do item. Contratos duplicados, posto incompatível, unidade desconhecida e colunas extras são recusados.

Pelo menos uma camada deve conter os cinco campos e todos os contratos esperados. Uma camada parcial pode ser suprida por outra completa, desde que todos os campos e contratos presentes concordem. Duas camadas incompletas não são unidas silenciosamente. Ausência ou ilegibilidade não vira zero. Divergência entre valores presentes no texto nativo e OCR retorna `native_ocr_conflict`; na reutilização local, isso impede fallback. Uma linha reconhecível malformada não pode ser descartada em favor do OCR.

A guarda não recebe referência nem padrão proposto. Os recibos contêm hashes e vínculos de campos/linhas/itens, sem valores do cabeçalho ou da demanda contratada; UC e datas não entram nos novos metadados da biblioteca. Rótulos lógicos do DTO não precisam copiar literalmente o texto da origem. Extração integral, geração/admissão temporária de padrões, reutilização e fallback exigem os recibos v7, além dos anteriores. Recibos v6 não liberam reutilização v7. `--execute` continua bloqueado antes de credenciais ou abertura do ledger para escrita.

## Verificação

- `python3 -m unittest discover -s docs -p 'test_*.py'`: 211 testes aprovados, incluindo 22 novos. Cobrem adulterações em cada campo do cabeçalho, zeros iniciais da UC, quantidade/posto/papel do contrato, omissão/duplicação, cobrança indevida em item técnico, fonte parcial/malformada, conflitos nativo/OCR, recusa de recibos incompletos e bloqueio externo. Spies confirmam recusas antes do PHP em extração integral, geração de padrões e fallback; há testes de reutilização e tentativa de contornar a guarda pelo interpretador local.
- `python3 docs/extraction_poc_rehearse_executor_v7.py --output /tmp/resultado-v7-novo.json`: ensaio com PHP/OCR reais nos 18 sintéticos de geração/desenvolvimento. Evidência em `phase-13.2-identity-grounding-v7.json`, sem processamento de avaliação ou negativos.
- 18/18 extrações locais exatas e financeiramente iguais; 30/30 caminhos simulados do executor exatos e financeiramente iguais: seis integrais, seis gerações/admissões temporárias, 12 reutilizações e seis fallbacks. Todos os resultados aceitos possuem recibos completos de identidade e de memória técnica, além dos recibos limitados de cobranças v5.
- Replay integrado preserva 392 e 394 como aceitas; 406 e 407 continuam recusadas, a resposta crítica 407 antes do PHP. Resultados históricos do piloto v4 não foram alterados.
- Respostas simuladas derivam do leitor local, não da referência e não de novas inferências Gemini. Referências e comparação financeira entram somente após a admissão. Bibliotecas são temporárias e descartadas; nenhum padrão é publicado globalmente.
- Zero API/credencial. Ledger preservado em 407, com snapshots/hash antes e depois iguais. Tetos 413/provedor, 210/braço e 600 globais, orçamento US$ 20 e restrição a Gemini Free Tier/sintéticos permanecem inalterados. A autorização v4 consumida não é reutilizada.

## Cobertura restante

| Grupo | Estado após esta etapa |
|---|---|
| Cabeçalho e demanda contratada | Conferência independente exata no protocolo sintético declarado |
| Memória técnica | Conferência v6 preservada: dois postos e leitura final em kW; nota DMCR conhecida excluída |
| Demanda ociosa e DIC/COSIP conhecidos | Conferência limitada v5 preservada |
| Demanda faturada e consumo ativo TE/TUSD | Ainda sem conferência independente completa de todos os campos e cardinalidade |
| Ultrapassagem, UFER/UFDR/DUR e avisos de ausência | Ainda sem conferência independente completa |
| Identidade literal dos rótulos de saída | Rótulos lógicos continuam permitidos; os recibos certificam os campos cobertos, não cada caractere do rótulo |
| Layouts comerciais, identificadores alfanuméricos e outros cabeçalhos | Não homologados; não se presume suporte fora da gramática sintética delimitada |

Um teste altera o valor de uma cobrança TE/TUSD e usa PHP simulado permissivo: documenta a lacuna de cobertura restante, sem alegar aceitação pelo PHP real. Igualdade financeira nas fixtures não demonstra fidelidade universal ou melhora cega.

O próximo passo recomendado continua offline: conferir as linhas de demanda faturada e consumo ativo TE/TUSD, com alinhamento biunívoco e adulterações em geração/desenvolvimento. Não iniciar 13.3 nem outro piloto. Antes de execução externa, apresentar proposta concreta de critérios e orçamento e obter autorização específica. Arquitetura não homologada.
