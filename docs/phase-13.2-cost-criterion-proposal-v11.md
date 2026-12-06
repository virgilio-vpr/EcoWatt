# Proposta prévia de critério econômico no Free Tier — INATIVA

O critério original exige custo total do Plano B ≤80% do integral e declara comparação inconclusiva quando o custo integral é zero ou faltam dados faturáveis. A autorização para trabalhar não foi interpretada como dispensa desse critério. Nenhuma avaliação externa v11 foi iniciada.

Propõe-se alterar somente a comparação econômica, antes da medição: usar custo equivalente padronizado, mantendo gasto real e suas incertezas em coluna separada. Não se afirmará economia monetária real de 20% quando a API gratuita não tiver cobrança auditada.

`equivalente = inferências × US$ 0,0136 + CPU-horas × US$ 0,10 + RSS-GiB-horas × US$ 0,01`.

A parcela por inferência é a reserva máxima histórica já usada no ledger, não uma cotação atual. Incluem-se geração de padrões, fallback, falhas e tentativas efetivamente feitas; metadados/contagens comuns não têm preço de API atribuído e seus recursos locais são rateados igualmente. Intervalos de extração são não sobrepostos; materialização do corpus, revisão humana e oráculo financeiro ficam separados. Reportar consumo de tokens, custo real esperado, equivalente, amortização para 1/12/60 documentos e ponto de equilíbrio. Falta de telemetria mantém o resultado inconclusivo.

Mantém-se a exigência `equivalente_adaptativo ≤ 0,80 × equivalente_integral`, junto com os demais critérios originais de precisão, cobertura, rejeição, reutilização, chamadas e tempo. Exemplo antes do custo local: 60 inferências integrais equivalem a US$ 0,8160; 45 adaptativas a US$ 0,6120. O custo local pode alterar ou reprovar essa relação.

Aprovação desta proposta deve ser explícita e registrada antes da nova medição. Alternativa: preservar a regra original e manter a conclusão econômica inconclusiva enquanto não houver dados suficientes. Não há autorização para cobrança paga, dados reais, revisão de orçamento ou de regras de cálculo.
