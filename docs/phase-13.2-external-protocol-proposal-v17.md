# 13.2 — protocolo externo consolidado v17, proposta inativa

Proposta preparada em 10/12/2026 após “Então seguir com o próximo passo”. Essa instrução autoriza a preparação offline; não aprova implicitamente a ampliação dos tetos. A 13.2 permanece aberta e nenhuma arquitetura foi homologada.

## Decisão proposta

Um único envelope finito cobre **um diagnóstico gen/dev de até12 solicitações** e, somente se aprovado pelos critérios abaixo, **uma comparação completa de até187**. Máximo199 novas, ledger556→755. Nenhuma API foi chamada nesta preparação. O saldo não autoriza execução, repetição ou retomada.

| Limite acumulado | Vigente | Proposto |
|---|---:|---:|
| Gemini, único provedor permitido | 588 | 755 |
| Total global | 600 | 755 |
| Por braço, com rateio comum arredondado para cima | 296 | 389 |

No pior caso, as atribuições são389 integral e362 adaptativo. Os quatro registros históricos sem braço continuam no total global; não são reclassificados. A reserva por fase não pode ser emprestada: chamadas economizadas no diagnóstico não aumentam a comparação. Proposta detalhada e hashes em `phase-13.2-external-protocol-proposal-v17.json`.

## Orçamento e contabilidade

Mantêm-se **US$20 globais**, US$15 API, US$3 local e US$2 encargos, somente Gemini Free Tier e dados sintéticos. Não há compra de crédito, infraestrutura ou autorização paga. Reservas equivalentes não são preços atuais ou gasto efetivo auditado.

| Componente | Novas solicitações/inferências máximas |
|---|---:|
| Diagnóstico: metadado + quatro contagens | 5 |
| Diagnóstico: duas faturas + dois padrões + até dois fallbacks | 6 |
| Uma única repetição503 elegível no diagnóstico | 1 |
| Comparação: metadado +60 contagens | 61 |
| Comparação: integral | 60 |
| Comparação: fatura/fallback adaptativo | 60 |
| Comparação: propostas separadas de padrão | 6 |
| **Total de solicitações novas** | **199** |
| **Total de inferências novas, inclusive a repetição** | **133** |

`133 × US$0,0136 = US$1,8088` de reserva equivalente adicional; acumuladaUS$6,4464. Somando integralmente as reservas localUS$3 e encargosUS$2, o envelope chega aUS$11,4464, dentro deUS$20; isso não afirma que todo custo local histórico esteja reconciliado ou que o Free Tier tenha sido auditado.

Diagnóstico local: no máximoUS$0,10. O saldo local da comparação será `US$3 − histórico local auditado − diagnóstico local efetivo`, exigido não negativo antes de liberar a fase. A consolidação completa desse histórico ainda está pendente; lacunas não viram zero e bloqueiam a liberação econômica/final. API não consome automaticamente a reserva local ou de encargos. CPU é rateada aUS$0,10/h e RSS aUS$0,01/GiB-h, com escopo e limitações de amostragem preservados.

A comparação econômica mantém `equivalente_adaptativo ≤0,80 × equivalente_integral`. Inclui propostas de padrão, falhas e tentativas enviadas. Reservas sem envio continuam nos limites de solicitações/reserva, distinguindo-se do custo padronizado por inferência efetivamente tentada. Gasto real, tokens e incerteza Free Tier ficam separados; revisão humana é registrada em horas. Reportar amortização para1/12/60 documentos e ponto de equilíbrio; componentes ausentes mantêm o resultado inconclusivo.

## Fase A — diagnóstico observado, antes da avaliação

Somente quatro ativos gen/dev r2 já revisados, com IDs/hashes registrados no JSON: geração Azul/Verde e dois desenvolvimentos independentes digitalizado/híbrido. Não é avaliação cega. Sequência obrigatória:

1. Verificar autorização, ledger inicial, histórico, congelamento e ativos antes de credenciais. Um metadado e quatro contagens entram no livro e no custo local compartilhado.
2. Extrair as **duas faturas completas**, sem padrão. Guardas v5–v11 e PHP devem admitir ambas; pontuação/oráculo financeiro ficam fora da extração. Exigir todos os campos exatos, igualdade financeira e zero erro crítico. A primeira falha bloqueia propostas e comparação, preservando resposta/reserva.
3. Somente então solicitar os dois padrões, em chamadas separadas. Cada padrão precisa do replay guardado da própria geração e de todos os recibos; não reparar nem usar referência na admissão. Uma proposta inválida interrompe o diagnóstico.
4. Medir os dois desenvolvimentos por reutilização guardada, com fallback limitado se necessário para documentar a falha. O diagnóstico só passa com ambos exatos/financeiramente iguais e **sem LLM nesses desenvolvimentos**. Um fallback correto não é reclassificado como reutilização.

Sucesso exige duas faturas completas, dois padrões admitidos, dois desenvolvimentos locais exatos e nenhuma falha de prazo/telemetria/fornecedor não recuperada. Rejeição correta é segura, mas não satisfaz a meta de extração. Nenhum padrão diagnóstico é promovido ou levado para a comparação final.

No diagnóstico, o relógio da primeira geração não pausa enquanto a segunda fatura é conferida. Se o prazo restante impedir a proposta, o diagnóstico para sem gastar uma nova chamada. Recursos são medidos em intervalos de etapa sem sobreposição; a espera entre etapas permanece no prazo absoluto. O diagnóstico não será usado como benchmark final de latência.

Cada chamada tem timeout≤25s. Fatura e proposta da mesma geração compartilham **90s absolutos**, incluindo origem/OCR/PHP/espera; etapas não ganham90s cada. Preservar medições sem sobreposição, persistindo resultado por etapa para que falha na proposta não apague a fatura já observada. Validar `STOP`, uso informado e entrada≤12000/saída≤4000 incluindo raciocínio. Reserva conservadora antes de cada envio; incapacidade de contar ou caber interrompe, sem simplificar schema ou aumentar tokens.

Única repetição proposta: uma chamada `generateContent` adaptativa apósHTTP503 no diagnóstico, mesmo payload, espera≥15s, nova reserva/ID, ao menos25s restantes no prazo do documento. Uma vaga para todo o protocolo, persistida no ledger; segundo503,400/429, timeout ou outra falha encerram. SDK sem retries ocultos. Não há retry na comparação. Nada disso está ativado nesta preparação.

## Fase B — comparação completa condicional

Somente após diagnóstico aprovado e candidato congelado sem alteração. Preparar **novo pacote independente de60 documentos** com seis geração,12 desenvolvimento,30 avaliação e12 negativos, preservando modalidades/formatos/estratos aprovados. Criar referência sem consultar respostas do modelo e exigir revisão humana de todos os campos/IDs/hashes. O usuário já se dispôs a revisar; nenhum certificado novo é emitido aqui. Os corpora observados, inclusive r2, ficam bloqueados como nova evidência cega. Metadados de dimensionamento não equivalem a pacote pronto.

Os três braços recebem exatamente o pacote congelado: atual, integral e adaptativo. Biblioteca adaptativa começa vazia. Até60 inferências integrais,60 faturas/fallbacks adaptativos e seis propostas separadas; metadado/contagens compartilhados61. Referência entra somente na pontuação/oráculo depois dos intervalos. Nenhuma avaliação ou negativo pode ajustar solução/padrão; se houver falha, preservar a evidência e não rerodar neste envelope.

Critérios de13.1 e decisão econômica aprovada permanecem: precisão por campo/estrato≥99,5%; zero erro crítico aceito;≥29/30 avaliações exatas e≥80% por modalidade/formato;12/12 negativos recusados; igualdade financeira nos aceitos;≥15/18 conhecidos exatos sem LLM; redução de chamadas≥50% com rateio comum; custo equivalente≤80%; p95 conhecido nativo≤2s/OCR≤45s/comLLM≤60s e absoluto≤90s. Casos ausentes/incompletos não passam. Mesmo aprovação métrica exige regressão e decisão explícita de arquitetura; não inicia13.3 ou implantação automaticamente.

## Implementação offline entregue e limites da prontidão

- `extraction_poc_protocol_v17.py`: projeção decimal; adaptador de duas etapas com transporte injetado, contagens vinculadas ao conteúdo, bloqueio de geração conjunta e avaliação, evidência de término/uso/IDs e prazo; conferência dos vínculos entre reservas, documentos e etapas. Não possui chave ou cliente HTTP próprio.
- `extraction_poc_metrics_v17.py`: conserva os critérios v12 e corrige somente a contabilidade econômica dos dois estágios. Exige reservas/recibos únicos, preparação compartilhada completa e telemetria limpa; inclui propostas e falhas enviadas. Recibos órfãos, operações estrangeiras, duplicações, reservas pendentes e custos inválidos impedem aprovação econômica. Resultados/fontes v12–v16 permanecem intactos.
- `extraction_poc_release_gate_v17.py`: valida pré-requisitos por dados, sem efeitos externos. Falta de autorização bloqueia primeiro; snapshot consumido/arquivos divergentes bloqueiam diagnóstico; fase final exige diagnóstico congelado, revisão humana nova, histórico preservado e auditoria local. Não substitui verificação dos arquivos/ativos reais pelo futuro executor.
- `extraction_poc_prepare_protocol_v17.py`: reproduz a proposta usando apenas hashes/metadados e leitura do ledger em modo somente leitura. `--execute` sempre bloqueia antes de credenciais.

A integração final do executor externo/ledger transacional de duas fases **ainda não foi entregue**. Os adaptadores e gates acima são candidatos offline; não tornam o protocolo executável, mesmo se alguém editar um flag de JSON. A autorização do envelope não pode dispensar esse vínculo técnico, auditoria local ou revisão humana. A primeira fase deve persistir resultados e ledger consumido; a segunda recebe liberação própria condicionada, sem permitir retomada de nenhuma fase. Até isso estar pronto, nenhuma chamada deve ocorrer.

## Verificação desta preparação

Suíte docs: **378 testes aprovados, 20 novos**. Cobrem projeção de tetos/rateio, cobrança das seis propostas, reprovação econômica mesmo com documentos corretos, reservas/recibos órfãos e duplicados, preparação compartilhada ausente, falhas de padrão, retry503 elegível e recusa429, custos locais inválidos, prazo, token/finish_reason/uso incompletos, falta de autorização, ledger consumido e revisão final antiga. Integração simulada com o executor v16 prova que o padrão só é chamado após admissão e que uma memória técnica omitida impede a segunda chamada.

A primeira execução completa teve três erros por fixtures antigas ausentes em/tmp. Foram restaurados somente seis ativos de geração/desenvolvimento, com hashes congelados exatos, e a suíte foi repetida com sucesso. Nenhuma avaliação/negativo renderizado para isso. Os testes são sintéticos/mocks; nenhum novo ensaio Gemini, ganho cego, homologação ou regressão completa API/frontend é alegado.

`python3 -B docs/extraction_poc_prepare_protocol_v17.py --output /tmp/proposta-v17-nova.json` reproduz a proposta sem rede/credencial. `--execute` retorna bloqueio específico antes de credenciais. Ledger antes/depois556 com SHA `d757f4ce7ebeaebcc067d38d43a0893207ceb74c076c74c0ed4d3d89cc751bb2`;51 não rastreados preexistentes e fontes/resultados históricos preservados. Evidências/hashes em `phase-13.2-protocol-readiness-v17.json`. Nenhum auth/releasev17 real foi emitido, limite aprovado alterado ou padrão promovido.
