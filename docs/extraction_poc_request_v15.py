"""Offline guidance candidate; unchanged wire schema, decoder, guards and limits."""

from extraction_poc_wire_v12 import request_payload as prior_payload, PATTERN_INSTRUCTION
from extraction_poc_wire_v12 import expand, pack, parse_provider_response
from extraction_poc_corpus import canonical
from extraction_poc_runtime import MAX_INPUT

VERSION = '13.2-request-guidance-v15'
INVOICE_SCOPE = '''\nESCOPO DA FATURA COMPLETA: invoice.items contem TAMBEM contratadas e memoria tecnica, inclusive ao gerar pattern.
No protocolo Azul: duas contracted_demand (peak/off_peak), duas measured_demand (peak/off_peak), duas metered_demand (peak/off_peak).
No Verde: uma contracted_demand e uma measured_demand (unique), MAIS duas metered_demand (peak/off_peak).
Nas duas modalidades: quatro active_consumption (TE/TUSD para peak/off_peak), alem de todas as cobrancas eventuais visiveis.
Nunca use not_applicable para posto contratado/faturado; na ociosa sem posto explicito use unresolved.
DIC/COSIP sem QTD/PRECO: other_charge/other/not_applicable/not_applicable, unidade null literal; jamais kW/kWh.
Numero de itens ou exclusoes definidos em pattern.rows nao limitam invoice.items. Nao omita dados para encurtar a resposta.
FORMATACAO POR CAMPO, ainda na resposta do modelo: quantity 3 casas (2,5 -> "2.500"), moeda 2 (7,10 -> "7.10"),
preco/tarifa 5 (0,4 -> "0.40000"), icms_rate proporcional4 (18% -> "0.1800"). Fonte 1.234,56 -> "1234.56" em moeda.
Nao acrescente unidade, milhar, virgula ou texto nas celulas numericas; null e literal, nunca string "null".
Preserve o sinal do credito. Se houver precisao significativa excedente ou campo incerto, rejeite; nao arredonde, adivinhe ou calcule.
'''
PATTERN_SCOPE = '\nREGRAS EXCLUSIVAS DO OBJETO pattern, NAO DE invoice.items:\n'


def request_payload(part, document_tokens, with_pattern=False):
    payload, _ = prior_payload(part, document_tokens, with_pattern)
    instruction = payload['contents'][0]['parts'][0]['text']
    if with_pattern:
        if not instruction.endswith(PATTERN_INSTRUCTION):
            raise ValueError('prior_pattern_instruction_changed')
        instruction = instruction[:-len(PATTERN_INSTRUCTION)] + INVOICE_SCOPE + PATTERN_SCOPE + PATTERN_INSTRUCTION
        instruction += '\nFIM DAS REGRAS DE pattern. invoice.items continua contendo a fatura completa com contratos e memoria.\n'
    else:
        instruction += INVOICE_SCOPE
    payload['contents'][0]['parts'][0]['text'] = instruction
    schema = payload['generationConfig']['responseJsonSchema']
    upper = document_tokens + len(instruction.encode()) + len(canonical(schema)) + 2048
    if upper > MAX_INPUT:
        raise ValueError('candidate_input_reservation_exceeded')
    return payload, upper
