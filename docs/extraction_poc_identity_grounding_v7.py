"""Bounded independent source checks for synthetic invoice headers and contracts."""

from collections import Counter
import re

from extraction_poc_corpus import sha
from extraction_poc_patterns import normalized, number, technical

VERSION = '13.2-identity-source-grounding-v7'
LABELS = {'MES/ANO': 'reference_month', 'UNIDADE CONSUMIDORA': 'consumer_unit',
          'SUBGRUPO': 'subgroup', 'MODALIDADE TARIFARIA': 'tariff_modality', 'TOTAL A PAGAR': 'total_paid'}
CONTRACT = re.compile(r'DEMANDA (?:(PONTA|FORA DE PONTA) )?- KW (\S+)')
POSTS = {'PONTA': 'peak', 'FORA DE PONTA': 'off_peak', None: 'unique'}


def identity_rows(text, ocr=False):
    """Read known fixed labels and exact values without proposed patterns or references."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2 * 1024 * 1024:
        raise ValueError('identity_source_unavailable_or_oversized')
    headers, contracts, bindings = {}, [], []
    for index, original in enumerate(text.splitlines()):
        line = normalized(original)
        if not line:
            continue
        label = next((label for label in LABELS if line.startswith(label)), None)
        if label:
            field = LABELS[label]
            if field in headers:
                raise ValueError('duplicate_source_header')
            separator = ' ' if field == 'total_paid' else ': '
            if not line.startswith(label + separator):
                raise ValueError('invalid_source_header_separator')
            value = line[len(label + separator):].strip()
            if field == 'reference_month':
                if not re.fullmatch(r'(0[1-9]|1[0-2])/20[0-9]{2}', value):
                    raise ValueError('invalid_source_month')
                value = value[3:] + '-' + value[:2]
            elif field == 'consumer_unit':
                if not re.fullmatch(r'[0-9]{1,100}', value):
                    raise ValueError('invalid_source_consumer_unit')
            elif field == 'subgroup':
                if value not in ['A4', 'AS']:
                    raise ValueError('unsupported_source_subgroup')
            elif field == 'tariff_modality':
                value = {'HORARIA AZUL': 'blue', 'AZUL': 'blue', 'HORARIA VERDE': 'green', 'VERDE': 'green'}.get(value)
                if value is None:
                    raise ValueError('unsupported_source_modality')
            else:
                value = number(value, 'amount', ocr)
                if value.startswith('-'):
                    raise ValueError('negative_source_total')
            headers[field] = value
            bindings.append({'field': field, 'source_line': index})
        elif line.startswith('DEMANDA') and ' - ' in line:
            matched = CONTRACT.fullmatch(line)
            if not matched:
                raise ValueError('unsupported_source_contract_row')
            post, token = matched.groups()
            quantity = number(token, 'quantity', ocr)
            if quantity.startswith('-'):
                raise ValueError('negative_source_contract')
            contracts.append({'slot': POSTS[post], 'quantity': quantity, 'source_line': index})
    if any(count > 1 for count in Counter(row['slot'] for row in contracts).values()):
        raise ValueError('duplicate_source_contract_post')
    expected_posts = {'blue': {'peak', 'off_peak'}, 'green': {'unique'}}.get(headers.get('tariff_modality'))
    if expected_posts is not None and any(row['slot'] not in expected_posts for row in contracts):
        raise ValueError('source_contract_modality_conflict')
    return {'headers': headers, 'contracts': contracts, 'header_bindings': bindings,
            'complete': set(headers) == set(LABELS.values()) and {row['slot'] for row in contracts} == expected_posts,
            'source_text_sha256': sha(text.encode())}


def verify_identity_sources(invoice, evidence):
    """Require one complete source and agreement on all observed headers and contracts."""
    parsed, headers, contracts = [], {}, {}
    for mode, source in evidence:
        if source.get('status') != 'text' or not source.get('text', '').strip():
            continue
        read = identity_rows(source['text'], mode == 'ocr')
        for target, values in [(headers, read['headers']), (contracts, {row['slot']:row['quantity'] for row in read['contracts']})]:
            for key, value in values.items():
                if key in target and target[key] != value:
                    raise ValueError('native_ocr_conflict')
                target[key] = value
        parsed.append((mode, read))
    if not any(read['complete'] for _, read in parsed):
        raise ValueError('complete_identity_source_required')
    if any(invoice.get(key) != value for key, value in headers.items()):
        raise ValueError('source_header_fields_mismatch')
    proposed = [(index, row) for index, row in enumerate(invoice['items']) if row['item_type'] == 'contracted_demand']
    if Counter(row['time_slot'] for _, row in proposed) != Counter({slot:1 for slot in contracts}):
        raise ValueError('source_contract_post_or_count_mismatch')
    by_post = {row['time_slot']:(index,row) for index,row in proposed}
    for slot, quantity in contracts.items():
        expected = technical('contracted_demand', slot, quantity)
        if any(by_post[slot][1].get(key) != value for key,value in expected.items() if key != 'source_label'):
            raise ValueError('source_contract_fields_mismatch')
    # Receipts intentionally omit header values, including consumer identifiers.
    return [{'version': VERSION, 'mode': mode, 'source_text_sha256': read['source_text_sha256'],
             'complete': read['complete'], 'coverage': 'synthetic_headers_and_contracted_demand_only',
             'header_bindings': read['header_bindings'],
             'contract_bindings': [{'invoice_item':by_post[row['slot']][0], 'source_line':row['source_line'], 'slot':row['slot']}
                                   for row in read['contracts']]}
            for mode,read in parsed]
