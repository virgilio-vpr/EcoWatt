"""Strict local v4 adapter for declared synthetic table columns; no numeric repairs."""

import copy
import re

from extraction_poc_patterns import interpret, normalized, validate_pattern, REGULAR, SHORT
from extraction_poc_correction_v3 import INSTRUCTION as PREVIOUS_INSTRUCTION, PATTERN_INSTRUCTION as PREVIOUS_PATTERN_INSTRUCTION, response_schema
from extraction_poc_corpus import canonical
from extraction_poc_runtime import MAX_INPUT, MAX_OUTPUT

VERSION = '13.2-offline-local-v4'
LABELS = {'QTD': 'quantity', 'PRECO': 'unit_price_taxed', 'VALOR': 'amount',
          'PIS/COFINS': 'pis_cofins_amount', 'BASE_ICMS': 'icms_base', 'ALIQ_ICMS': 'icms_rate',
          'ICMS': 'icms_amount', 'TARIFA': 'tariff_rate'}

INSTRUCTION = PREVIOUS_INSTRUCTION.replace(
    'Linha curta sem QTD/PRECO: VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS; nao desloque para quantidade/preco.',
    'Ociosa/DIC sem QTD/PRECO: 5 campos = amount,pis_cofins_amount,icms_base,icms_rate,icms_amount.\n'
    'Primeiro e VALOR, segundo e PIS/COFINS; quantity/preco/tarifa null. Nunca use colunas regulares nessas linhas.')
INSTRUCTION = INSTRUCTION.replace(
    'Nessas linhas do protocolo, o ultimo numero e a leitura kW; intermediarios nao sao preco/tarifa.',
    'Na memoria, ultimo numero = leitura kW; intermediarios nao sao preco/tarifa.')
INSTRUCTION = INSTRUCTION.replace(
    'Exemplo: DEMANDA F PONTA INDU 100 200 0,10000 9,875 -> quantity "9.875", off_peak, not_applicable.',
    'Memoria F PONTA INDU com leitura 9,875: quantity "9.875", off_peak, not_applicable.')
PATTERN_INSTRUCTION = INSTRUCTION + PREVIOUS_PATTERN_INSTRUCTION[len(PREVIOUS_INSTRUCTION):].replace(
    'Nao acrescente DMCR a rows ou metered. O padrao precisa reproduzir a propria geracao antes de ser admitido.',
    'Sem DMCR em rows/metered; replay da propria geracao obrigatorio.')


def canonical_declaration(line):
    """Accept only equivalent spellings of declared column names, preserving order."""
    value = normalized(line)
    prefix, separator, tail = value.partition(':')
    if not separator or prefix not in ['COLUNAS REGULARES', 'LINHAS SEM QTD/PRECO']:
        raise ValueError('invalid_column_declaration')
    tail = re.sub(r'\bBASE(?:\s+|_)ICMS\b', 'BASE_ICMS', tail)
    tail = re.sub(r'\bALIQ(?:\s+|_)ICMS\b', 'ALIQ_ICMS', tail)
    tokens = tail.split()
    if not tokens or any(token not in LABELS for token in tokens):
        raise ValueError('unknown_column_label')
    return prefix + ': ' + ' '.join(tokens), [LABELS[token] for token in tokens]


def prepare_source(text, pattern):
    """Normalize metadata only; ambiguous columns and changed orders are rejected."""
    validate_pattern(pattern)
    expected_signature, expected_columns = canonical_declaration(pattern['signature'])
    if not expected_signature.startswith('COLUNAS REGULARES:') or expected_columns != pattern['regular_columns']:
        raise ValueError('pattern_signature_column_conflict')
    lines, changes, counts = [], [], {'COLUNAS REGULARES': 0, 'LINHAS SEM QTD/PRECO': 0}
    for line in text.splitlines():
        value = normalized(line)
        matched = next((prefix for prefix in counts if value.startswith(prefix)), None)
        if matched is not None:
            canonical_line, fields = canonical_declaration(line)
            counts[matched] += 1
            expected = pattern['regular_columns'] if matched == 'COLUNAS REGULARES' else SHORT
            if fields != expected:
                raise ValueError('source_column_order_conflict')
            if canonical_line != line:
                changes.append({'line': len(lines), 'kind': 'column_label_spelling_only'})
            lines.append(canonical_line)
        else:
            lines.append(line)
    if counts != {'COLUNAS REGULARES': 1, 'LINHAS SEM QTD/PRECO': 1}:
        raise ValueError('missing_or_duplicate_column_declaration')
    prepared_pattern = copy.deepcopy(pattern)
    prepared_pattern['signature'] = expected_signature
    return '\n'.join(lines), prepared_pattern, changes


def interpret_source(text, pattern, ocr=False):
    prepared, candidate_pattern, _ = prepare_source(text, pattern)
    return interpret(prepared, candidate_pattern, ocr)


def request_payload(part, document_tokens, with_pattern=False):
    """Candidate v4 request, prepared locally; never consumes provider resources."""
    if type(document_tokens) is not int or document_tokens < 0:
        raise ValueError('invalid_document_token_count')
    instruction = PATTERN_INSTRUCTION if with_pattern else INSTRUCTION
    schema = response_schema(with_pattern)
    upper = document_tokens + len(instruction.encode()) + len(canonical(schema)) + 2048
    if upper > MAX_INPUT:
        raise ValueError('candidate_input_reservation_exceeded')
    return {'contents': [{'role': 'user', 'parts': [{'text': instruction}, copy.deepcopy(part)]}],
            'generationConfig': {'temperature': 0, 'candidateCount': 1, 'maxOutputTokens': MAX_OUTPUT,
                                 'responseMimeType': 'application/json', 'responseJsonSchema': schema}}, upper


def read_local(path, pattern, bridge):
    """Try native then OCR, preserving native/OCR conflicts and strict admission."""
    from extraction_poc_compare import candidate, field_map
    attempts, partial = [], []
    for mode in ['text', 'ocr']:
        source = bridge.call(mode, path=str(path))
        attempt = {'mode': mode, 'source_status': source.get('status')}
        attempts.append(attempt)
        if source.get('status') != 'text':
            continue
        try:
            prepared, _, changes = prepare_source(source['text'], pattern)
            invoice = interpret_source(prepared, pattern, ocr=mode == 'ocr')
            attempt['metadata_spelling_changes'] = len(changes)
            attempt['parse_status'] = 'parsed'
            if mode == 'text':
                partial.append(invoice)
            checked = candidate({'status': 'extracted', 'invoice': invoice}, bridge)
            attempt['validation_status'] = checked['status']
        except (ValueError, TypeError, KeyError, ArithmeticError) as error:
            attempt.update(parse_status='rejected', reason=str(error)[:240])
            continue
        if checked['status'] != 'extracted':
            continue
        if mode == 'ocr':
            for previous in partial:
                before, after = field_map(previous), field_map(checked['invoice'])
                if any(key in after and value != after[key] for key, value in before.items()):
                    return {'status': 'rejected', 'reason': 'native_ocr_conflict', 'llm_used': False, 'attempts': attempts}
        return {**checked, 'method': mode + '_pattern_v4', 'llm_used': False, 'attempts': attempts}
    return {'status': 'rejected', 'reason': 'no_valid_local_source', 'llm_used': False, 'attempts': attempts}
