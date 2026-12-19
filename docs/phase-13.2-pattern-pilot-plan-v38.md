# Piloto proposto v38 — medir a correção v37

Preparado em 12/12/2026 na branch `fase-13`, HEAD `22e3e1b94573de9cbf70b7c5ff536385ad327de3`. A preparação não autoriza rede. Nenhuma autorização v35/v36 consumida é reutilizada.

O objetivo é medir se o Gemini produz uma fatura válida e um padrão reutilizável com o prompt e o schema corrigidos na v37. O piloto v36 terminou com JSON completo, mas foi recusado por quantidades técnicas nulas e DMCR indevido; essa resposta permanece intacta e inválida. As fixtures locais da v37 verificam o contrato e o fluxo, sem representar saídas novas da LLM.

## Execução finita proposta

| Item | Limite ou condição |
|---|---|
| Provedor/modelo | Gemini `gemini-3.5-flash-lite`, somente Free Tier |
| Material externo | somente o PDF sintético `v11r2-family-01-case-01`, hash já congelado |
| Desenvolvimento | `v11r2-family-01-case-02`, somente replay local após admissão da geração |
| Chamadas novas | até 2: uma contagem completa fresca e uma geração conjunta de fatura/padrão |
| Payload | prompt explícito v3 + JSON compacto, schema v37 com quantidade obrigatória e exclusão local de DMCR |
| Tokens | até 12.000 de entrada e 4.000 de saída incluindo thinking; sem ampliação |
| Prazo | 25 s por HTTP e 90 s por documento, mantendo as guardas locais |
| Falha | encerra sem retry, retomada ou fallback externo; não muda prompt/schema durante a execução |
| Ledger | início 584; máximo 586; preservar todas as 584 linhas e flags anteriores |
| Tetos ativos | 1.100 globais/provedor e 600 por braço; projeção integral 312/adaptativo 270 |
| Reserva equivalente | até US$ 0,0136 adicional, acumulada até US$ 4,7872; não é gasto auditado |
| Orçamento | manter US$ 20 global, com US$ 15 API, US$ 3 local e US$ 2 encargos; sem contratação paga |

A requisição completa de geração é congelada por hash. A primeira reserva precisa corresponder a esse hash e a segunda operação usa a mesma identidade. A contagem antiga de contexto não será reutilizada. A contagem fresca precisa caber no envelope antes de gerar. A compatibilidade/complexidade do novo schema no provedor continua não verificada: um HTTP 400/503 encerra a tentativa e será preservado.

O transporte v35 preserva o corpo recebido em armazenamento privado limitado antes de interpretar/admitir a resposta. O adaptador v37 aplica suas restrições e o executor existente v11 confere fontes, quantidades técnicas, identidade, cobranças, opcionais, geometria OCR, inventário da página e DTO/PHP. A resposta histórica v36 não é reparada para obter aceite. Alterações nos validadores de produção, RC e D1–D24 ficam fora do plano.

## Sucesso e evidências

O piloto só passa se a geração for exata e financeiramente igual à referência, o padrão for admitido pelo roundtrip da própria geração e o desenvolvimento digitalizado for reutilizado exatamente, com igualdade financeira e sem LLM. Um schema válido não substitui a conferência com a fonte. Sem padrão admitido, não há replay do desenvolvimento. Qualquer recusa permanece recusa.

O ensaio com transporte HTTP injetado usa cópia temporária do ledger, PHP e PDF/OCR reais. Ele verifica as guardas e o resultado local, sem medir precisão do Gemini. O executor diferencia operações simuladas de chamadas externas e grava o resultado também nas falhas. Código e dependências, contrato local/wire, instrução, ativos e orçamento ficam vinculados ao plano JSON.

## Autorização e escopo

O arquivo `phase-13.2-pattern-pilot-authorization-v38.json` ainda não foi emitido. A liberação específica precisa corresponder ao hash do plano, à identidade do contrato v37, às duas chamadas, aos dados sintéticos/Free Tier e aos limites acima. Sem ela, `--execute` recusa antes de abrir o ledger real para escrita ou carregar credencial.

Este plano não autoriza comparação final, documentos de avaliação/negativos para ajustes, publicação de padrões, arquitetura definitiva ou 13.3. Mesmo um piloto aprovado não encerra a 13.2: permanecem revisão independente, medição completa autorizada, critérios, custo total, regressão e decisão registrada.

Artefatos: `extraction_poc_pattern_pilot_v38.py`, `test_extraction_poc_pattern_pilot_v38.py`, `phase-13.2-pattern-pilot-plan-v38.json` e `phase-13.2-pattern-pilot-readiness-v38.json`.
