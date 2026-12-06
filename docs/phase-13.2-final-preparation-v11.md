# Preparação da comparação final v11 — 13.2 aberta

Em 06/12/2026, a autorização do usuário para executar as ações necessárias à conclusão de 13.2 foi registrada em `phase-13.2-final-comparison-authorization-v11.json`, limitada à PoC sintética já proposta. Não aprova a arquitetura, implantação, dados reais, serviço pago ou 13.3. A execução continua condicionada à revisão independente da referência e ao congelamento final. A autorização v4 consumida não foi reutilizada.

O usuário assumiu a revisão do pacote (“Eu farei a revisão do pacote”) e aprovou separadamente o critério econômico (“Aprovo o custo equivalente para esse critério”). A decisão em `phase-13.2-final-cost-decision-v11.json` torna efetiva a proposta previamente apresentada em `phase-13.2-cost-criterion-proposal-v11.md`: US$ 0,0136 por inferência efetivamente tentada, somado a US$ 0,10/CPU-hora e US$ 0,01/RSS-GiB-hora. Plano B deve atingir ≤80% do integral. A proposta original permanece preservada, inclusive seu título INATIVA; esta decisão registra sua aprovação sem reescrever a proposta vinculada por hash. Gasto real e incerteza de faturamento são reportados separadamente; o equivalente não representa economia monetária real no Free Tier. Demais critérios não foram dispensados.

## Candidato isolado

`extraction_poc_execute_guarded_v11.py` preserva as guardas v5–v10 e exige inventário conhecido da página antes do PHP (`extraction_poc_page_audit_v11.py`). O inventário recusa conteúdo desconhecido também fora do quadro faturado. Integral, geração/admissão temporária, reutilização e fallback passam pela mesma fronteira. Admissão de padrões usa apenas replay da própria geração e igualdade com a extração admitida, sem referência esperada. A referência participa exclusivamente da instrumentação posterior, sem alterar resposta/padrão/fonte.

`extraction_poc_native_policy_v11.py` evita OCR apenas quando a camada nativa contém todos os grupos conhecidos e o ativo é um PDF sintético simples, de uma página, sem imagens/XObjects, objetos comprimidos, anexos ou criptografia. PDFs híbridos/imagens/estruturas não suportadas mantêm OCR e conferência de conflito entre valores presentes. Esta verificação lexical é conservadora para o corpus sintético fechado; não é detector universal de estrutura PDF nem suporte comercial novo. Os demais formatos continuam sujeitos às limitações dos coletores históricos, inclusive provas geométricas restritas a PDF/PNG.

`extraction_poc_document_cache_v11.py` compartilha a coleta apenas entre tentativas de padrões do mesmo documento/braço. Resposta é copiada; alteração do hash do ativo invalida o cache. Validação PHP e cálculo não são cacheados. `extraction_poc_bounded_bridge_v11.py` limita o coletor geométrico ao saldo do prazo absoluto por documento e mata o grupo de subprocessos ao expirar. O oráculo e o alinhamento com referência ficam fora dos intervalos de extração; a normalização determinística pré-admissão da associação de posto ocioso segue a instrumentação v2, sem referência e sem modificar a resposta bruta. Os valores e a cardinalidade permanecem avaliados.

`extraction_poc_request_v11.py` remove apenas descrições do schema enviado; o contrato local estrito permanece idêntico. Mantém envelopes 12.000/4.000, contagem fresca antes de inferir e nenhuma repetição automática. Não presume disponibilidade/quota atual do modelo. O preflight pertence à rodada autorizada, depois da revisão.

## Referência independente pendente

O corpus novo contém 6 gerações, 12 desenvolvimentos, 30 avaliações (18 conhecidas/12 mudanças de layout ou cobrança) e 12 recusas esperadas. Há Azul/A4 e Verde/AS, três famílias de disposição, PDF nativo/digitalizado/híbrido, PNG e JPEG. Todas as instâncias são sintéticas; primitivas compartilhadas não demonstram generalização comercial. Nenhuma extração comparativa das novas avaliações/recusas foi executada.

O primeiro pacote v11 não incluía demanda ociosa positiva. Antes de qualquer medição/confirmação humana, foi substituído para revisão pelo **r2**, com 18 faturas contendo demanda ociosa e campos quantidade/preço/tarifa nulos. O gerador r1 foi arquivado como `extraction_poc_final_corpus_v11_r1.py`; manifesto, referência, metadados e ZIP r1 foram preservados. Não há resultados r1 para reescrever.

Pacote efetivo: `/tmp/ecowatt-13.2-final-review-v11-r2.zip`, com `LEIA-ME.html`, 60 ativos, referência JSON, manifesto e CSV. O HTML permite abrir documentos e conferir todos os campos, acompanhar marcações locais e baixar um registro. A ferramenta não emite certificado humano automaticamente. Manifesto e referências congelados: `phase-13.2-final-manifest-v11-r2.json` e `phase-13.2-final-reference-v11-r2.json`; metadados em `phase-13.2-final-review-packet-v11-r2.json`.

- Corpus: `f1afd43548b4205090bb562abc9776849b4084152e8cf88967dd680fb945920e`.
- Referência JSON: `6528843b29597a4c86832c6fa9e713ff8ec12a00c6b6323f5f4d184e978cdf6d`.
- ZIP: `c6cbcdad299e484b34e9f30d7c82d063eaccff01181dc3ca7a336b0d82c30839`.

O usuário deve comparar os documentos com os valores/motivos esperados e confirmar a referência r2 pelo hash, ou indicar divergências. A responsabilidade assumida por revisar não significa revisão concluída. Nenhum `phase-13.2-final-reference-review-v11.json` foi emitido. Auditoria automática dos 48 DTOs e 18 roundtrips manuais de preparação não substitui essa revisão. A inspeção Playwright do HTML (60 seções, PDF, marcação/progresso e zero erros JavaScript) tampouco constitui revisão de valores.

## Medição local e regressões

Evidência reproduzível em `phase-13.2-local-audit-v11.json`, obtida por `python3 docs/extraction_poc_local_audit_v11.py --output <arquivo-novo>`. Usa somente as 18 fixtures observadas de geração/desenvolvimento v9; processos PHP independentes, sem inferência, referências/oráculo fora dos contadores. Resultados:

| Versão e grupo | N | p95 | Exatidão | Meta |
|---|---:|---:|---:|---:|
| Baseline v10 nativo | 6 | 6,0244 s | 6/6 | 2 s, não atingida |
| Candidato v11 nativo | 6 | 0,4480 s | 6/6 | 2 s, atingida |
| Candidato v11 OCR | 12 | 12,6885 s | 12/12 | 45 s, atingida |

Equivalente local total do candidato: US$ 0,002089388313. RSS é amostrado e inclui páginas compartilhadas por processo; pode perder filhos breves. N pequeno, fixtures manuais e ausência de LLM não comprovam capacidade de produção, nova precisão Gemini ou melhora cega. A avaliação efetiva deve medir os mesmos critérios novamente.

Regressões desta preparação: suíte `docs/` com 298 testes aprovados (17 testes v11); backend 384 aprovados/1 opt-in ignorado/5.035 asserções; frontend 140 aprovados, lint, build e 2 E2E aprovados com Node 24.22.1. O primeiro teste backend sob diretório somente leitura falhou por permissões de storage; a repetição com escrita autorizada passou. Cinco artefatos Scribe gerados pelos testes foram restaurados ao HEAD. Nenhum arquivo de aplicação foi alterado. Os 51 arquivos preexistentes não rastreados foram conferidos por hash e preservados.

## Liberação e critérios restantes

`extraction_poc_final_compare_v11.py` bloqueia antes de ledger gravável/credenciais se faltar revisão humana válida dos 60 IDs/hashes. Verifica corpus, gerador, ativos, custo aprovado, auditoria local e as 407 entradas iniciais. A identidade de código inclui fontes PHP/coletores e módulos experimentais; release só deve ser criado após os pré-requisitos. Nenhum release foi emitido nesta preparação. O executor gen/dev padrão continua impedindo avaliações; apenas a subclasse final aceita os documentos exatos do manifesto congelado.

O envelope autorizado é até 181 solicitações novas: 1 metadado, 60 contagens, 60 inferências integrais e no máximo 60 adaptativas. Tetos acumulados 588/provedor, 294/braço (rateio comum incluído) e 600 globais; US$ 20 global/US$ 15 API, até US$ 3 de rateio local e US$ 2 de encargos preservados. A classe isolada aplica as reservas em transação, incluindo falhas. As classes/tetos históricos não foram alterados. Não há autorização de retomada após interrupção; ledger divergente impede outra execução. Nenhuma chamada desta preparação: ledger íntegro em **407**, SHA `e60cf5df28c7e3075c5fb5f6820009cec710f63dd39ee06970912375fd378862`.

Após revisão e congelamento, medir uma única rodada nos três braços com biblioteca experimental vazia. Falha de fornecedor ou erro crítico aceito nos candidatos encerra a autorização; erros do braço atual são registrados como controle. Não ajustar solução/padrão/referência com avaliações ou negativos. Campos por estrato ≥99,5%, aceites críticos sem erro, ≥29/30 avaliações e ≥80% por formato/modalidade, 12/12 recusas seguras, igualdade financeira, reutilização ≥15/18, redução de chamadas ≥50% com rateio comum, custo equivalente ≤80% e tempos aprovados continuam obrigatórios. Faltam resultados dessa comparação, regressão de fechamento e decisão explícita da arquitetura. Nem métricas aprovadas automaticamente encerram 13.2.

Produção, RC/D1–D24 e executores/resultados anteriores permanecem preservados. A tarefa **13.2 continua aberta**; 13.3 não foi iniciada.
