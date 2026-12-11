# 13.2 — resultado do piloto numérico v20

Em10/12/2026, executado um piloto novo após “Autorizado”, limitado a11 solicitações sem retry, nos mesmos quatro gen/dev sintéticos revisados. Código congelado no commit **f0629ce**. A primeira fatura Azul foi recusada por **semântica dos itens**. Autorização consumida, sem retomada ou comparação final.13.2 permanece aberta e arquitetura não homologada.

## O que foi medido

Seis chamadas563–568:1metadado,4contagens e1inferência. TodasHTTP200, nenhuma503 ou repetição. O Gemini retornou `STOP`, com1447tokens de entrada e1870de saída reportados, dentro de12000/4000. Não houve truncamento informado ou falhaHTTP. Verde não inferida; zero padrões/desenvolvimentos/reutilizações e zero cálculos financeiros.

Nesta resposta, **o wire v19 passou no schema local**, incluindo126inteiros e11null numéricos válidos. Isso verifica tipo, escala declarada, limites e estrutura da codificação recebida, não confirma que todos os valores ou suas escalas correspondam à origem. Não houve validação financeira nem prova de precisão nova.

O contrato canônico recusou `unexpected_reactive_nature`. A análise posterior chama o mesmo validador de papéis em cada linha, sem origem ou referência esperada, e encontra quatro conflitos na própria resposta:

| Rótulo recebido | Tipo retornado | Recusa |
|---|---|---|
| UFER ponta indutiva | active_consumption | natureza reativa incompatível |
| UFER fora de ponta indutiva | active_consumption | natureza reativa incompatível |
| UFER madrugada capacitiva | active_consumption | natureza reativa incompatível |
| UFDR fora de ponta | measured_demand | tipo incompatível com o rótulo |

Os17itens estruturais estão presentes, mas a classificação é inválida. Os três UFER não podem ser tratados como consumo ativo e o UFDR não pode virar demanda medida normal. Nenhum `k`/`n`, valor ou resposta foi alterado para passar. As guardas bloquearam antes da admissão PHP; zero extração e erro crítico aceitos. O registro canônico preservado mostra zero itens observados porque a validação semântica impediu sua disponibilização, não porque faltassem todas as linhas no JSON.

A conformidade numérica observada em uma resposta não demonstra melhora cega, generalização ou homologação. Tampouco explica causalmente a classificação incorreta. Não reclassificar automaticamente a resposta salva a partir do rótulo para reabilitar o resultado; não relaxar o contrato ou calcular sobre a fatura recusada.

## Contabilidade e integridade

Ledger562→**568**, primeiras562solicitações preservadas. SHAfinal **ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58**, sem pendência/pausa. Integral301/389 e adaptativo263/389 com consultas comuns. Reserva equivalente novaUS$0,0136/acumuladaUS$4,6648; local desta execução US$0.000023489808. Gasto Free Tier não auditado e comparação econômica não medida. Tetos755/provedor/global e389/braço e orçamentoUS$20/15API/3local/2encargos não mudaram.

A autorização atual foi consumida pela interrupção. Repetição recusou antes de credenciais por `scaled_trial_initial_ledger_changed_or_authorization_consumed`; nenhuma chamada adicional. Saldo técnico187 não autoriza seu uso. Uma comparação187 caberia no teto bruto global568+187=755, mas o integral chegaria392 com rateio compartilhado, acima389. A comparação não está autorizada e continua dependente de candidato estável, pacote novo independente/revisado, auditoria local e protocolo próprio; não reclassificar consultas ou diminuir a amostra para caber.

425testes docs aprovados antes da execução,16novos; controleHTTPsimulado/ledger temporário ePHP/OCR reais passou4/4exatas/financeiramente iguais. Os310arquivos prévios e seis arquivos de liberação adicionais permanecem iguais após o piloto.51não rastreados, resultados/código históricos, produção/RC/D1–D24 preservados; nenhuma extração de avaliação/negativos para ajuste, regressão completa API/frontend nova, promoção global, implantação ou13.3.

## Evidências e próximo passo

Resumo em `phase-13.2-scaled-pilot-summary-v20.json`; tentativas com a resposta intacta em `phase-13.2-scaled-pilot-attempts-v20.json`; evidência integral em `phase-13.2-scaled-pilot-results-v20.json.gz`; auditoria schema/papéis em `phase-13.2-scaled-pilot-role-audit-v20.json`. Hashes e recusas dos gates no resumo. A resposta recebida permanece recusada, sem reinterpretar a auditoria como aceite.

Próximo trabalho recomendado **offline**: tratar as combinações de tipo/natureza/posto e o vínculo com os rótulosUFER/UFDR na representação ou nas regras de geração, preservando a rejeição de conflitos. Manter o contrato inteiro v19 sob teste, sem alegar exatidão dos números desta fatura. Qualquer nova medição exige proposta finita, fonte congelada e autorização específica; nenhum saldo ou autorização anterior permite repetir automaticamente.
