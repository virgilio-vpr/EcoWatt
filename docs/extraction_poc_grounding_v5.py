"""Source-backed admission for bounded synthetic short/regular idle and credit rows."""

from collections import Counter
import re

from extraction_poc_corpus import canonical, sha
from extraction_poc_contract import validate_extraction, validate_invoice
from extraction_poc_patterns import normalized, number, REGULAR, SHORT, resolve_idle
from extraction_poc_local_v4 import canonical_declaration

VERSION = '13.2-source-grounding-v5'
FIELDS = ['quantity', 'unit_price_taxed', 'tariff_rate', *SHORT]
ANCHOR = re.compile(r'^(DEMANDA LEI ESTADUAL 16\.886/18|DIC(?: \d{2}/20\d{2})?|COSIP - SAO PAULO - MUNICIPAL)(?: (FORA DE PONTA|PONTA|UNICA))?(?:\s+(.*))?$')


def group(label, kind):
    label = normalized(label)
    if kind == 'idle_demand' and label.startswith('DEMANDA LEI ESTADUAL 16.886/18'):
        return 'idle_demand'
    if kind == 'other_charge' and re.match(r'^DIC(?:\b|$)', label):
        return 'DIC'
    if kind == 'other_charge' and label.startswith('COSIP - SAO PAULO - MUNICIPAL'):
        return 'COSIP'
    raise ValueError('unsupported_source_charge_label')


def source_rows(text, ocr=False):
    """Read only known charge rows, using declared column order and exact decimals."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2 * 1024 * 1024:
        raise ValueError('source_text_unavailable_or_oversized')
    lines = [(index, normalized(line)) for index, line in enumerate(text.splitlines()) if line.strip()]
    columns = {}
    for _, line in lines:
        if line.startswith(('COLUNAS REGULARES', 'LINHAS SEM QTD/PRECO')):
            canonical_line, fields = canonical_declaration(line)
            name = canonical_line.split(':', 1)[0]
            if name in columns:
                raise ValueError('duplicate_source_column_declaration')
            columns[name] = fields
    regular = columns.get('COLUNAS REGULARES')
    if regular is None or sorted(regular) != sorted(REGULAR) or columns.get('LINHAS SEM QTD/PRECO') != SHORT:
        raise ValueError('source_column_evidence_missing_or_invalid')
    rows = []
    for position, (index, line) in enumerate(lines):
        if not line.startswith(('DEMANDA LEI ESTADUAL', 'DIC', 'COSIP')):
            continue
        matched = ANCHOR.fullmatch(line)
        if not matched:
            raise ValueError('unrecognized_source_charge_row')
        label, post, tail = matched.groups()
        if not tail:
            if position + 1 >= len(lines):
                raise ValueError('source_charge_values_missing')
            tail = lines[position + 1][1]
        tokens = tail.split()
        if len(tokens) == len(SHORT):
            layout = SHORT
        elif len(tokens) == len(REGULAR):
            layout = regular
        else:
            raise ValueError('source_charge_column_count')
        values = {'quantity': None, 'unit_price_taxed': None, 'tariff_rate': None}
        values.update({key: number(token, key, ocr) for key, token in zip(layout, tokens)})
        kind = 'idle_demand' if label.startswith('DEMANDA LEI') else 'other_charge'
        slot = {'PONTA': 'peak', 'FORA DE PONTA': 'off_peak', 'UNICA': 'unique'}.get(post)
        rows.append({'group': group(label, kind), 'line': index, 'slot': slot, 'fields': values,
                     'layout': 'short' if layout == SHORT else 'regular'})
    return rows


def verify_charge_rows(invoice, text, ocr=False):
    """Reject absent, duplicate or contradictory source evidence without repairing output."""
    evidence = source_rows(text, ocr)
    proposed = [(index, row) for index, row in enumerate(invoice['items']) if row['item_type'] in ['idle_demand', 'other_charge']]
    signature = lambda name, values: (name, *(values[field] for field in FIELDS))
    expected = Counter(signature(row['group'], row['fields']) for row in evidence)
    observed = Counter(signature(group(row['source_label'], row['item_type']), row) for _, row in proposed)
    if expected != observed:
        raise ValueError('source_charge_fields_or_count_mismatch')
    remaining, bindings = list(evidence), []
    for index, row in proposed:
        identity = signature(group(row['source_label'], row['item_type']), row)
        found = next((position for position, source in enumerate(remaining)
                      if signature(source['group'], source['fields']) == identity
                      and (source['slot'] is None or source['slot'] == row['time_slot'])), None)
        if found is None:
            raise ValueError('source_charge_post_mismatch')
        source = remaining.pop(found)
        bindings.append({'invoice_item': index, 'source_line': source['line'], 'layout': source['layout'], 'group': source['group']})
    return {'version': VERSION, 'source_text_sha256': sha(text.encode()), 'verified_rows': len(bindings),
            'coverage': 'idle_demand_and_known_DIC_COSIP_rows_only', 'bindings': bindings}


def grounded_candidate(value, text, bridge, with_pattern=False, ocr=False):
    """Apply the source guard before the PHP admission boundary, without any reference."""
    try:
        invoice = validate_extraction(value, with_pattern)
        if invoice is None:
            return {'status': 'rejected', 'reason': 'model_rejected_or_incomplete'}
        receipt = verify_charge_rows(invoice, text, ocr)
        invoice = resolve_idle(invoice)
        validate_invoice(invoice, allow_unresolved=False)
        checked = bridge.call('validate', invoice=invoice)
        if checked.get('status') == 'extracted':
            checked = {**checked, 'source_grounding': receipt}
        return checked
    except (ValueError, TypeError, KeyError, ArithmeticError) as error:
        return {'status': 'rejected', 'reason': 'source_or_contract_validation_failed', 'diagnostic': str(error)[:160]}
