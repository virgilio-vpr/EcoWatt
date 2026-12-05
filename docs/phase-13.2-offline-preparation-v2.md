# Tarefa 13.2 — correção offline da PoC, versão 2

Preparação executada em **05/12/2026**, após autorização para seguir o plano da [primeira comparação](phase-13.2-comparison.md). A tarefa 13.2 permanece aberta. Esta entrega corresponde aos itens 1 e 2 da próxima rodada: contrato experimental estrito e admissão funcional de padrões. Não implementa o contrato universal da 13.3 nem modifica a aplicação.

## Mudanças

- `extraction_poc_contract.py`: enums de modalidade/subgrupo/tipo/componente/posto/natureza; mês `YYYY-MM`; dinheiro, quantidade, preço e alíquota em texto nas escalas do DTO. Campos extras, números em float, formatos ambíguos, omissões e duplicidades críticas são recusados. Não converte respostas incorretas em acertos nem completa desconhecidos com zero.
- Validação semântica experimental: demanda ociosa não pode ser `other_charge`; rótulos TE/TUSD, posto, unidade, natureza reativa e DMCR precisam ser coerentes com a categoria. O matching da demanda ociosa preserva o posto explícito. Valores e tolerâncias financeiras existentes permanecem os mesmos.
- Os avisos calculados pelo backend são preservados e comparados na admissão; o modelo não pode injetar esse campo. A validação financeira continua no bridge PHP e no motor originais, com SQLite em memória e temporários próprios.
- Um padrão só entra na biblioteca experimental após extração validada e replay da **própria geração**, por texto nativo ou OCR local, com igualdade dos dados críticos e avisos. Conflito com a fonte, âncora incompleta ou uso de desenvolvimento como geração impede admissão. O recibo vincula candidato, ativo, código e amostra geradora; a retomada recusa bibliotecas sem comprovação funcional.
- Consultas compartilhadas de tokens passam a consumir explicitamente os tetos dos dois braços: `inferências do braço + ceil(contagens compartilhadas / 2)`. A reserva continua atômica e persistente. Os limites ativos **continuam 200 por provedor e 100 por braço**; o livro não foi reinicializado.
- O executor recusa usar o corpus v1 já observado para outra avaliação. O consolidador histórico também recusa regenerar resultados antigos com o intérprete alterado; para reproduzi-los, permanece o commit medido `132b8a1`.

O schema enviado mantém tipos, enums e limites de itens. Formatos decimais/mês e comprimentos recebem orientação textual e validação local obrigatória. A documentação do Google informa que o modo estruturado suporta um subconjunto de JSON Schema, não impõe certos comprimentos e exige validação dos valores na aplicação. A aceitação efetiva desta versão pelo alias Gemini não foi testada externamente nesta preparação. [Documentação oficial consultada em 05/12/2026](https://aistudio.google.com/docs/structured-output#json-schema-support).

## Evidências e limites

[Resultado reproduzível da preparação](phase-13.2-offline-development-v2.json).

| Verificação | Resultado |
| --- | ---: |
| Geração usada | 6 documentos |
| Desenvolvimento usado | 12 documentos |
| Nova avaliação/negativos de avaliação medidos | 0 |
| Fixtures manuais com dados exatos | 18/18 |
| Snapshots financeiros iguais à referência | 18/18 |
| Roundtrips manuais com validação PHP real | 6/6 |
| Respostas antigas da LLM revalidadas localmente | 36 recusadas, 0 admitidas |
| Antigos candidatos de padrão | 5 recusados por semântica/âncora |
| Novas chamadas externas de extração | 0 |
| Contabilidade antes/depois | 184/184, arquivo inalterado |

As fixtures de padrão são **manuais**, construídas somente com rótulos das amostras de geração; não são saídas novas da LLM e não foram promovidas à biblioteca da aplicação. A ferramenta usa texto sintético e validação/cálculo reais: **não mede PDF/OCR**, latência, custo total ou nova precisão do Gemini. A suíte existente mantém suas regressões; nenhum resultado desta preparação é apresentado como nova avaliação cega.

O contrato é um subconjunto experimental mais restrito que o DTO, inclusive quanto a rótulos obrigatórios, unidades e combinações de categorias. Não comprova suporte a todos os encargos, layouts ou documentos comerciais. A evidência atual é de coerência local, não de viabilidade da arquitetura. A coleta completa de recursos, precisão anterior à rejeição e custo da próxima comparação ainda precisa ser fechada antes do novo congelamento.

Os limites conservadores de entrada, excluindo os tokens do documento e incluindo margem de 2.048, são 6.955 para integral e 10.472 para geração de padrão. As contagens previamente observadas das 18 entradas cabem no teto de 12.000. Isso não substitui contar as novas entradas. Saída permanece limitada a 4.000 tokens; a viabilidade da resposta conjunta fatura/padrão no fornecedor continua pendente.

Validação desta entrega: **61 testes locais aprovados**; regressão API **384 aprovados, 1 opt-in ignorado, 5.035 asserções**; frontend **140 testes aprovados**. Não houve alteração em código de produção, RC/D1–D24, arquivos de ambiente ou fila original. Os efeitos Scribe da regressão foram removidos. Lint/build/E2E da primeira comparação permanecem registrados naquele relatório; não foram reapresentados como novas execuções.

## Reprodução sem API

Na cópia Linux ativa:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s docs -p 'test_*.py'
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_development.py
PYTHONDONTWRITEBYTECODE=1 python3 docs/extraction_poc_development.py --execute --output /tmp/ecowatt-13.2-offline-v2-nova-execucao
```

A ferramenta recusa sobrescrever a saída; lê a contabilidade privada em modo somente leitura, sem carregar chave ou inicializar cliente Gemini. Faz replay somente das respostas de geração/desenvolvimento. Os novos resultados têm hashes dos cinco arquivos executados e checksum do livro privado. Respostas integrais e chaves não são exportadas.

## Proposta concreta para outra rodada externa — aprovação pendente

O [PROJECT_SPEC](PROJECT_SPEC.md) exige revisão explícita de limite antes de outra rodada completa. Existem apenas **16 solicitações disponíveis** no teto atual. A autorização para continuar a preparação não foi interpretada como aumento desse teto.

| Item | Aprovado e ativo | Proposta, ainda inativa |
| --- | ---: | ---: |
| Solicitações acumuladas Gemini | até 200 | até 400 |
| Solicitações atribuídas a cada braço | até 100 | até 200 |
| Teto global entre provedores | 600 | 600, mantido |
| Orçamento monetário global | US$ 20 | US$ 20, mantido |
| Contratação/modelo pago | sem autorização adicional | manter Gemini Free tier |

Nova amostra independente: 48 legíveis + 12 negativos, com seis famílias e os formatos do protocolo; 6 geração, 12 desenvolvimento, 30 avaliação e 12 negativos. Manifesto, referência e código devem ser congelados **antes** da medição, com nova revisão independente da referência. O conjunto v1 observado não será reaproveitado para alegar melhora cega.

Primeira passada prevista: 60 contagens multimodais compartilhadas + até 60 inferências integrais + até 60 adaptativas = **até 180 solicitações**. Acumulado máximo previsto: **364**; até **36** pedidos adicionais dentro do teto proposto de 400, incluindo verificação de disponibilidade, falhas e repetições necessárias. Os tetos por braço também prevalecem; consultas comuns são atribuídas conservadoramente e não ficam fora deles. Não haverá retries ocultos, fallback pago ou reinício de contadores. A reserva atual será preservada.

Com a convenção tarifária aprovada de US$ 0,0136 por geração, a reserva equivalente adicional da primeira passada seria no máximo **US$ 1,6320**; acumulada **US$ 3,3048**. Mesmo tratando todos os 36 pedidos de reserva como gerações, o acumulado equivalente máximo seria **US$ 3,7944**, dentro dos US$ 15 reservados a API. São reservas do protocolo, não preços atuais nem gasto observado. O custo de API esperado no Free tier continua US$ 0,00, sem auditoria independente de faturamento. Não se altera o rateio local de até US$ 3 nem a reserva de US$ 2 para encargos.

Antes de usar a API: obter aprovação dos tetos propostos; preparar/revisar a nova referência; fechar a coleta por campo/recursos e o rateio das contagens; conferir modelo/tier dentro da reserva. As 60 contagens serão preparação compartilhada, com custo e tempo registrados separadamente para não favorecer um braço pelo cache do outro. Inferências e OCR terão condições comparáveis. Qualquer quota ou limite interrompe a execução.

Plano B permanece preferencial e **não homologado**. A futura decisão depende de cumprir os critérios e de aprovação explícita da arquitetura; esta proposta não inicia 13.3.
