# Comparação final v11 interrompida — 13.2 aberta

A rodada r2 foi executada em 06/12/2026 após a confirmação do usuário: “Pacote revisado, pode seguir.” A referência independente e os 60 IDs/hashes foram registrados em `phase-13.2-final-reference-review-v11.json`; código e entradas foram congelados em `phase-13.2-final-release-v11.json`, commit medido `d784b88`. Exclusivamente dados sintéticos e Gemini Free Tier conforme confirmação prévia, sem implantação, dados reais ou serviço pago.

**Não foi possível concluir 13.2.** O integral reprovou a cobertura e a precisão; a execução parou por HTTP 503 durante o desenvolvimento adaptativo. Não houve retry ou retomada. A autorização desta rodada foi consumida. O saldo não autoriza novas chamadas.

## Resultado medido

| Braço | Documentos processados | Avaliação correta | Negativos seguros | Aceites exatos/financeiros |
|---|---:|---:|---:|---:|
| Integral | 60/60 | 4/30 | 12/12 | 8/8 |
| Adaptativo | 13/60, só geração/desenvolvimento | Não medida | Não medidos | 3/3 |
| Leitor atual | 0/60 | Não medida | Não medidos | Não medidos |

Zero erros críticos aceitos nos dois candidatos. Os 11 aceites medidos foram exatos e financeiramente iguais por identidade de item. Esses resultados não compensam a cobertura insuficiente: integral exige ≥29/30 e ≥80% por modalidade/formato. A precisão anterior à rejeição também reprovou: quantidade 370/435, posto 407/435 e total 29/30, por exemplo; todos os denominadores/estratos estão no resumo bruto. Falhas permanecem no denominador.

Integral: três gerações, um desenvolvimento e quatro avaliações exatos aceitos. Adaptativo: uma geração exata, um padrão admitido pelo replay da própria geração, dois desenvolvimentos exatos, sendo **um reutilizado sem LLM**. Esse caso é desenvolvimento, não comprova a meta de reutilização ≥15/18 na avaliação. Biblioteca é temporária e experimental; nenhum padrão foi promovido globalmente.

A falha foi na tentativa **540**, `generateContent` adaptativa, desenvolvimento `v11r2-family-04-case-02`: HTTP 503, 1.622,747 ms, sem repetição. Resultado fatal e recusa ficaram registrados como o 13º documento adaptativo. Nome interno herdado da exceção: `pilot_provider_failure_no_retry`. O integral já havia reprovado a cobertura antes dessa falha; uma mera retomada não aprovaria o candidato.

## Contabilidade e tempo

133 novas solicitações: 1 metadado, 60 contagens, 60 inferências integrais e 12 adaptativas, incluindo a falha. Respostas: 132 HTTP 200 e 1 HTTP 503. Ledger **407→540**, primeiras 407 linhas preservadas, nenhum lançamento pendente/flag de pausa. SHA final `b75beb50b6ca4a32d6bdf8e9ca28629851a66adad8f27c66e95ac03b67711702`. Atribuição acumulada com rateio comum: integral 290/294 e adaptativo 246/294; provedor 540/588, global 540/600. Nenhum teto foi ampliado nesta execução.

Reservas equivalentes adicionais: US$ 0,9792 para 72 tentativas de inferência; reserva acumulada US$ 4,5560. Custo local estimado novo, incluindo preparação comum: US$ 0,008791602596. Equivalente parcial do integral: US$ 0,8233431832905; adaptativo: US$ 0,1646484193055. **Não há comparação econômica válida:** foram medidos 60 documentos integrais e apenas 13 adaptativos. A razão parcial ~0,20 não representa economia de 80% nem aprovação do critério ≤0,80. Gasto real da API esperado zero no Free Tier, sem auditoria independente de faturamento/quota. Reserva não é gasto observado nem cotação atual.

No integral, avaliação N=30: mediana 11,8899 s, p95 nearest-rank 17,0961 s, máximo 19,6438 s, incluindo recusas; meta LLM ≤60 s atingida nesse braço. Adaptativo não chegou à avaliação; não há p95/reutilização por estrato conhecido para aprová-lo. Meta absoluta de 90 s não foi excedida nos documentos medidos. Amostras pequenas não demonstram capacidade comercial.

Limitação adicional dos recursos de inferência: `GroundedExperiment.generate` calcula o alinhamento pré-validação com a referência antes do encerramento do intervalo externo. Assim, o rótulo bruto `extraction_only` não exclui integralmente esse alinhamento. Oráculo financeiro e pontuação final ficam fora. Os valores acima são os intervalos efetivamente medidos; não se alega tempo/custo corrigido exclusivo de extração. O benchmark local v11 anterior usa `read_local` e não tem esse alinhamento interno. A duração da revisão humana não foi informada; não foi estimada ou incluída no custo.

A inicialização anterior em `/tmp/ecowatt-13.2-final-run-v11` parou por ausência de credencial no `.env` Linux, antes de qualquer API, e foi preservada. A inicialização efetiva usou explicitamente a origem privada já documentada na cópia original, lendo a credencial em memória; não copiou/exibiu a chave. Esse bloqueio pré-API não foi retomada de rodada externa interrompida.

## Evidências e interpretação

- `phase-13.2-final-summary-v11.json`: cópia inalterada do resumo do runtime.
- `phase-13.2-final-results-v11.json.gz`: 73 registros completos, somente sintéticos.
- `phase-13.2-final-attempts-v11.json`: 133 tentativas novas, incluindo respostas brutas sintéticas e falha.
- `phase-13.2-final-preflight-v11.json` e `phase-13.2-final-shared-preparation-v11.json`: metadados e recursos comuns.
- `phase-13.2-final-experimental-patterns-v11.json`: um padrão temporário, preservado como evidência, não biblioteca global.
- `phase-13.2-final-development-diagnostic-v11.json`: diagnóstico posterior de 26 respostas de geração/desenvolvimento, sem usar avaliação/negativos para ajustar a solução.
- `phase-13.2-final-assessment-v11.json`: interpretação dos resultados incompletos e regressões posteriores.

Limitação do consolidador bruto: ele calcula a razão econômica mesmo com braços incompletos e usa condições vazias em estratos sem amostras. Seus booleanos isolados `cost_equivalent_80`, `time_strata` e cobertura sem denominador não constituem aprovação. O resumo bruto foi preservado; a avaliação consolidada marca esses critérios como **não medidos/inconclusivos**, sem reescrever o código congelado ou resultados. Nenhum braço tem aprovação global no próprio resumo bruto.

Diagnóstico limitado à geração/desenvolvimento: conflitos semânticos de posto/rótulo, decimais fora da escala do contrato, preços indevidos em leituras técnicas e saídas conjuntas incompletas. As três gerações conjuntas Azul retornaram `rejected_incomplete_or_blocked` com 3.984 tokens de saída; o transporte não preservou o `finishReason` nesse caso, portanto o limite é indício de truncamento, não causa certificada. Nenhuma resposta foi reparada ou readmitida; não se ajustou prompt, schema, fonte, padrão ou referência durante/após a rodada. Próxima correção deve partir somente de geração/desenvolvimento.

O corpus r2 agora foi observado. Suas avaliações/negativos não podem ser usados para ajustar outro candidato e depois alegar nova avaliação independente. Outro ensaio externo depende de proposta concreta, revisão de referência nova quando pertinente e nova autorização. Os saldos atuais tampouco comportam o envelope máximo de outra comparação completa de 181 solicitações; qualquer revisão de limites exige decisão explícita, sem reiniciar o histórico. Antes disso, o próximo trabalho útil é offline: tratar os erros de contrato e a geração conjunta incompleta, e corrigir a interpretação de métricas parciais em um novo candidato preservando este.

## Regressão e preservação

Após a interrupção: 298 testes `docs/` aprovados; backend 384 aprovados/1 opt-in ignorado/5.035 asserções; frontend 140 aprovados, lint/build e 2 E2E aprovados com Node 24.22.1. Seis artefatos Scribe alterados pelos testes foram restaurados ao HEAD. Os 51 arquivos preexistentes não rastreados foram conferidos por hash e preservados. Código medido e inputs continuam iguais ao release. Produção e RC/D1–D24 inalterados.

**13.2 permanece aberta**, arquitetura não homologada, sem início de 13.3. Os testes de regressão aprovados não substituem os critérios de viabilidade que reprovaram ou ficaram sem medição.
