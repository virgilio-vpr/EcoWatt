# EcoWatt — Aprendizados da fase 13 experimental

## Decisão de continuidade

Opção B simplificada aprovada: retomar da fase 12, preservando código e regras de cálculo. A branch `fase-13` permanece intacta como referência histórica. Nenhum script experimental é necessário no desenvolvimento ativo inicial; somente conceitos/testes selecionados poderão ser transportados nas tarefas autorizadas.

- [Base fase-12 (commit auditado)](https://github.com/virgilio-vpr/EcoWatt/tree/8ef0d2b36cb23f1845169a56044f69074acb601d)
- [Fase-13 histórica (commit auditado)](https://github.com/virgilio-vpr/EcoWatt/tree/2b05a8a6242ef15018f46bb002d3a1995a31e530)
- [Comparação dos commits](https://github.com/virgilio-vpr/EcoWatt/compare/8ef0d2b36cb23f1845169a56044f69074acb601d...2b05a8a6242ef15018f46bb002d3a1995a31e530)

Na auditoria, a fase 13 estava 57 commits à frente: 463 arquivos na base, 995 na fase experimental; 532 novos em `docs/` (cerca de 25,2 MB), 4 modificados (.gitattributes, README.md, docs/AGENT.md, docs/PROJECT_SPEC.md), nenhum removido. Código de produção, testes existentes, banco e infraestrutura permaneciam iguais. A nova branch parte da base, não realiza reset nem exclusão do histórico.

## Evidências e limites

- [Avaliação inicial e baseline da fase 12](https://github.com/virgilio-vpr/EcoWatt/blob/fase-13/docs/phase-13.1-assessment.md): registro de testes anteriores, não uma nova execução independente.
- [Comparação exploratória v2](https://github.com/virgilio-vpr/EcoWatt/blob/fase-13/docs/phase-13.2-exploratory-comparison-v2.md): 16/30 aceitos corretamente pelo caminho convencional com barreira adicional; zero aceitos pelos dois caminhos experimentais integrais/adaptativos sob os critérios empregados. Uma aceitação indevida de conflito TE/TUSD demonstrou que aritmética não basta.
- Experimentos de reutilização de padrão: cinco de doze exatos, sete rejeitados. Reuso de leitura local no mesmo processamento é ideia útil, não justifica biblioteca global.
- V62/V63: problemas de unidade, omissão de leituras técnicas e valores de tributos confundidos com quantidade.
- [Teste direto V64](https://github.com/virgilio-vpr/EcoWatt/blob/fase-13/docs/phase-13.2-direct-dto-test-v64.md): em uma fatura sintética nativa, 17 itens corretos, DTO PHP e resultado financeiro equivalente após controles locais; 15,6 s de processamento, duas requisições (contagem de tokens e inferência), sem reparos ou nova tentativa. Não comprova leitura generalizada; versões anteriores com fatura híbrida falharam. Os originais e respostas privadas fora do Git não foram reexaminados. O resultado não foi reproduzido nesta revisão.
- A PoC não foi declarada homologada. Autorizações e tetos do experimento antigo não se transferem automaticamente; qualquer chamada futura requer nova autorização.

## Reaproveitamento seletivo

Os caminhos a seguir pertencem à branch histórica, não à nova base. Não copiar scripts completos, dependências de versões, caminhos locais ou artefatos privados; conferir a licença/privacidade dos dados usados e traduzir testes úteis para as suítes do Laravel.

| Referência histórica (em docs/) | Uso futuro |
|---|---|
| phase-13.2-direct-dto-prompt-v64.txt; phase-13.2-direct-dto-schema-v64.json | 13.2: base de prompt/schema, revisar unidades, cardinalidade, ACL e itens opcionais |
| extraction_poc_direct_dto_v64.py | 13.3–13.4: noções de extração direta, sem importar runner/dependências específicas de um caso |
| extraction_poc_contract.py | 13.2–13.4: verificações compatíveis com DTO e RC; não impor TE/TUSD e taxas universalmente |
| extraction_poc_bridge.php | 13.2: referência de integração efetiva do DTO e comparação financeira; portar testes, não bridge de produção |
| gemini_synthetic_probe.py; extraction_poc_pattern_transport_v35.py | 13.3: tratamento HTTP, falhas e contabilidade de chamadas, implementar no Laravel |
| test_extraction_poc_direct_dto_v64.py | 13.3–13.4: testes úteis de falhas, autorização, mocks |
| extraction_poc_execute_guarded_v11.py | 13.4: conferir evidências locais independentes, sem amarrar ao corpus sintético |
| extraction_poc_source_snapshot_v55.py | 14.5: reutilizar resultado temporário dentro da mesma importação, não entre clientes/protocolos |
| extraction_poc_corpus_v2.py | 13.4–13.7: fixtures sintéticas e casos negativos, separando desenvolvimento de homologação |

**Não incorporar:** versões intermediárias de scripts, relatórios, prompts/schemas antigos, artefatos JSON/GZ/CSV, geração automática de padrões e seus testes, interpretador universal, biblioteca de padrões, regras experimentais acopladas ao corpus. A mudança de .gitattributes para o CSV da PoC também não é necessária na nova branch. Todos permanecem no histórico.

## Próximo passo

Executar 13.1 em ambiente local isolado e registrar resultados reais antes de avançar. A arquitetura e os critérios estão em [HYBRID_EXTRACTION.md](HYBRID_EXTRACTION.md); o planejamento oficial em [PROJECT_SPEC.md](PROJECT_SPEC.md). A documentação atualizada não é prova de execução ou homologação.
