# Conferência offline de leituras técnicas — 13.2, v6

Em 05/12/2026, a guarda candidata `extraction_poc_technical_grounding_v6.py` acrescenta conferência independente da memória técnica ao executor `extraction_poc_execute_grounded_v6.py`. A guarda limitada v5 de demanda ociosa e DIC/COSIP continua obrigatória. Os arquivos anteriores e seus resultados permanecem preservados; a aplicação de produção não foi alterada.

A nova guarda não recebe padrão proposto ou referência esperada. Ela reconhece uma seção técnica declarada no protocolo sintético, ancora `DEMANDA PONTA` e `DEMANDA F PONTA INDU` e exige os quatro campos após a âncora: dois contadores inteiros, um multiplicador decimal e a leitura final em kW, com três casas. Contadores e multiplicador não podem ser usados no lugar da leitura. A conferência usa decimais exatos, sem arredondar, substituir dígitos ou reparar a resposta.

Para cada posto, a quantidade do item `metered_demand` deve coincidir com a origem. Cardinalidade, posto, componente de demanda, unidade kW, natureza não aplicável, preços/tarifas nulos e campos monetários/tributários zerados também são conferidos. A nota conhecida `DMCR: … KW - MEDICAO TECNICA SEM COBRANCA` é excluída; formas desconhecidas de DMCR, linhas técnicas fora da seção, postos desconhecidos, colunas inválidas e duplicações são recusados. O recibo registra o hash da fonte, linha, âncora, papel do último token e vínculo com o item. Nenhum valor é corrigido silenciosamente.

Uma camada pode ter leituras ausentes, como ocorre no PDF híbrido. Isso não comprova ausência nem autoriza zero. Pelo menos uma fonte precisa conter os dois postos da memória técnica deste protocolo; duas camadas incompletas não são combinadas silenciosamente. Toda leitura presente nas outras camadas precisa concordar com a fonte completa. Uma linha reconhecível, mas ilegível ou malformada, é recusada, mesmo quando o OCR oferece outra leitura válida. Conflitos numéricos nativo/OCR retornam `native_ocr_conflict`; na reutilização local esse resultado impede fallback.

A conferência técnica precede a admissão v5 e o PHP em extração integral, geração conjunta de fatura/padrão, reutilização e fallback. A admissão temporária de padrões exige os recibos técnicos e de cobranças, além do replay guardado da própria geração. Recibos v5 não habilitam reutilização v6. O CLI `--execute` permanece bloqueado antes de credenciais ou abertura do ledger para escrita.

## Validação

- `python3 -m unittest discover -s docs -p 'test_*.py'`: 189 testes aprovados, incluindo 22 novos. Adulterações cobrem quantidades inventadas, valor intermediário/DMCR como leitura, omissão, duplicação, reclassificação, troca de postos, campos monetários indevidos, colunas inválidas, seção ausente/duplicada, conflito entre fontes e proposta de padrão que omite uma leitura. Spies verificam recusas antes do PHP. As fixtures são de geração/desenvolvimento.
- `python3 docs/extraction_poc_rehearse_executor_v6.py --output /tmp/resultado-v6-novo.json`: ensaio com PHP/OCR reais localmente, exclusivamente nos 18 sintéticos de geração/desenvolvimento. A evidência está em `phase-13.2-technical-grounding-v6.json`.
- 18/18 extrações locais manuais exatas e financeiramente iguais. 30/30 caminhos simulados do executor exatos e financeiramente iguais: seis integrais, seis gerações/admissões temporárias de padrão, 12 reutilizações e seis fallbacks. Todos os resultados aceitos têm recibos técnicos com dois vínculos em pelo menos uma fonte completa.
- Replay separado das respostas históricas: 392 e 394 continuam aceitas; 406 e 407 recusadas. A falha crítica 407 continua bloqueada antes do PHP. Não se altera o resultado histórico do piloto v4.
- Referências entram apenas na pontuação e na comparação financeira após a admissão. As respostas simuladas são derivadas do leitor local, não são novas respostas Gemini. As bibliotecas do ensaio são temporárias e descartadas, sem publicação global.
- Zero API ou credencial. Ledger preservado em 407, com snapshots/hash antes e depois iguais. Tetos 413/provedor, 210/braço e 600 globais, orçamento US$ 20 e restrição a Free Tier/sintéticos permanecem como estavam. O saldo não autoriza execução.

## Cobertura restante

| Grupo | Estado após esta etapa |
|---|---|
| Ociosa e DIC/COSIP conhecidos | Conferência limitada v5 preservada |
| Memória técnica `metered_demand` | Dois postos, leitura final e campos sem efeito financeiro conferidos no protocolo sintético; conflito das leituras entre fontes também conferido na extração direta |
| DMCR | Nota conhecida excluída e variantes desconhecidas recusadas; não é suporte universal a quadros DMCR |
| Cabeçalho, demanda contratada e total pago | Sem vínculo independente universal com a origem |
| Demanda faturada, TE/TUSD, ultrapassagem, UFER/UFDR e avisos de ausência | Ainda sem conferência independente biunívoca completa de campos e cardinalidade |
| Rótulo textual de saída de `metered_demand` | Não exige reprodução literal da origem, pois o DTO usa rótulos lógicos; não permite DMCR |
| Outros layouts, imagens comerciais e memória com colunas diferentes | Não homologados; a gramática candidata é deliberadamente restrita aos sintéticos conhecidos |

O teste de lacuna altera a UC e usa PHP simulado permissivo: mostra que a conferência técnica não certifica o cabeçalho, sem alegar aceitação pelo PHP real. Nem exatidão nas fixtures nem igualdade financeira medem melhora cega ou generalização do modelo.

Próximo passo recomendado: continuar offline na conferência de cabeçalhos e demanda contratada, com adulterações em geração/desenvolvimento, preservando estas evidências. A 13.2 segue aberta, arquitetura não homologada e 13.3 não iniciada. Não há novo piloto proposto ou autorizado; antes de outro ensaio externo, é necessária proposta concreta de critérios e orçamento para autorização específica.
