"""Offline literal-reading candidate for the closed synthetic PoC vocabulary only."""

import re

from extraction_poc_billing_grounding_v8 import billing_rows
from extraction_poc_compare import field_map
from extraction_poc_corpus import sha
from extraction_poc_execute_guarded_v11 import grounded_sources
from extraction_poc_grounding_v5 import ANCHOR, source_rows
from extraction_poc_identity_grounding_v7 import LABELS, identity_rows
from extraction_poc_local_v4 import canonical_declaration, interpret_source
from extraction_poc_optional_grounding_v9 import optional_rows
from extraction_poc_page_audit_v11 import require_known_source
from extraction_poc_patterns import SHORT, normalized, validate_pattern
from extraction_poc_technical_grounding_v6 import technical_rows

VERSION = '13.2-literal-source-rules-v30'
INSTRUCTION = (
    'Leia literalmente a unica pagina sintetica. Retorne status read e pages com page 1 '
    'e lines: todas as linhas nao vazias, na ordem, incluindo cabecalho, contrato, '
    'colunas, itens, total, memoria, linha DMCR COMPLETA e avisos finais. '
    'Preserve rotulos, unidades, sinais e todas as casas decimais; nao classifique, '
    'calcule, complete nem corrija. Se nao puder ler tudo, retorne unreadable e pages [].'
)
LITERAL_SCHEMA = {
    'type': 'object', 'additionalProperties': False,
    'required': ['status', 'pages'], 'properties': {
        'status': {'type': 'string', 'enum': ['read', 'unreadable']},
        'pages': {'type': 'array', 'maxItems': 1, 'items': {
            'type': 'object', 'additionalProperties': False, 'required': ['page', 'lines'],
            'properties': {'page': {'type': 'integer', 'enum': [1]},
                           'lines': {'type': 'array', 'maxItems': 256,
                                     'items': {'type': 'string', 'maxLength': 2048}}}}},
    },
}


def literal_text(value):
    """No semantic labels or numeric repairs enter the literal transport contract."""
    if not isinstance(value, dict) or set(value) != {'status', 'pages'}:
        raise ValueError('literal_contract_fields')
    if value['status'] == 'unreadable' and value['pages'] == []:
        raise ValueError('literal_unreadable')
    if value['status'] != 'read' or not isinstance(value['pages'], list) or len(value['pages']) != 1:
        raise ValueError('literal_single_page_required')
    page = value['pages'][0]
    if (not isinstance(page, dict) or set(page) != {'page', 'lines'}
            or type(page['page']) is not int or page['page'] != 1
            or not isinstance(page['lines'], list) or not 1 <= len(page['lines']) <= 256):
        raise ValueError('literal_page_contract')
    if any(not isinstance(line, str) or not line.strip() or len(line) > 2048
           or any(char in line for char in ['\n', '\r', '\x00']) for line in page['lines']):
        raise ValueError('literal_line_contract')
    return '\n'.join(page['lines'])


def source_pattern(text, ocr=False):
    """Compile observed, known anchors only; never receives a reference invoice."""
    require_known_source(text, ocr)
    identity, technical = identity_rows(text, ocr), technical_rows(text, ocr)
    billing, optional = billing_rows(text, ocr), optional_rows(text, ocr)
    if not all(read['complete'] for read in [identity, technical, billing, optional]):
        raise ValueError('literal_complete_source_required')
    lines = [normalized(line) for line in text.splitlines()]
    declaration = next(line for line in lines if line.startswith('COLUNAS REGULARES'))
    signature, columns = canonical_declaration(declaration)
    rows = []
    for source in billing['rows'] + optional['rows']:
        kind, component, slot, nature, unit = source['identity']
        matched = re.match(r'^(.*?) (?:KWH|KW)(?: |$)', lines[source['source_line']])
        if matched is None:
            raise ValueError('literal_unit_anchor_required')
        rows.append({'anchor': matched[1], 'item_type': kind, 'component': component,
                     'slot': slot, 'nature': nature, 'unit': unit, 'short': False})
    for source in source_rows(text, ocr):
        matched = ANCHOR.fullmatch(lines[source['line']])
        label, post, _ = matched.groups()
        label = 'DIC' if source['group'] == 'DIC' else label
        idle = source['group'] == 'idle_demand'
        short = source['layout'] == 'short'
        rows.append({'anchor': label + (' ' + post if post else ''),
                     'item_type': 'idle_demand' if idle else 'other_charge',
                     'component': 'demand' if idle else 'other',
                     'slot': source['slot'] or ('unresolved' if idle else 'not_applicable'),
                     'nature': 'not_applicable', 'unit': 'kW' if idle else None, 'short': short})
    unique = {}
    for row in rows:
        key = normalized(row['anchor'])
        if key in unique and unique[key] != row:
            raise ValueError('literal_anchor_conflict')
        unique[key] = row
    contracts = {'peak': 'DEMANDA PONTA - KW', 'off_peak': 'DEMANDA FORA DE PONTA - KW',
                 'unique': 'DEMANDA - KW'}
    pattern = {
        'header_labels': {field: label for label, field in LABELS.items()},
        'regular_columns': columns, 'short_columns': list(SHORT), 'signature': signature,
        'rows': list(unique.values()),
        'contracted': [{'anchor': contracts[row['slot']], 'slot': row['slot']}
                       for row in identity['contracts']],
        'metered': [{'anchor': row['anchor'], 'slot': row['slot']} for row in technical['rows']],
    }
    return validate_pattern(pattern)


def admit_literal(value, evidence, bridge, ocr=False):
    """Build a NEW candidate from literal lines, then apply every existing source guard."""
    try:
        text = literal_text(value)
        pattern = source_pattern(text, ocr)
        # Financial fields bind through the preserved guards below. Bind the
        # excluded technical evidence too, without requiring identical wrapping
        # of the whole OCR page or rewriting any value in either source.
        def technical_lines(source_text):
            return [normalized(line) for line in source_text.splitlines()
                    if normalized(line).startswith('DMCR') or re.match(r'^\d+ DEMANDA ', normalized(line))]
        expected = technical_lines(text)
        actual = [technical_lines(source['text']) for _, source in evidence
                  if source.get('status') == 'text' and isinstance(source.get('text'), str)]
        if not expected or not any(expected == lines for lines in actual):
            raise ValueError('literal_technical_evidence_mismatch')
        invoice = interpret_source(text, pattern, ocr)
        checked = grounded_sources({'status': 'extracted', 'invoice': invoice}, evidence, bridge)
        if checked['status'] != 'extracted':
            return checked
        # Native/OCR source replay is mandatory; model text never proves itself.
        replay = []
        expected_fields = field_map(checked['invoice'])
        complete_replay = False
        for mode, source in evidence:
            if source.get('status') != 'text' or not source.get('text', '').strip():
                continue
            try:
                observed = interpret_source(source['text'], pattern, mode == 'ocr')
            except (ValueError, TypeError, KeyError, ArithmeticError):
                continue
            observed_fields = field_map(observed)
            if any(key not in expected_fields or value != expected_fields[key]
                   for key, value in observed_fields.items()):
                raise ValueError('literal_source_replay_mismatch')
            complete = observed_fields == expected_fields
            complete_replay = complete_replay or complete
            replay.append({'mode': mode, 'complete': complete, 'source_text_sha256': sha(source['text'].encode())})
        if not complete_replay:
            raise ValueError('literal_source_replay_required')
        return {**checked, 'candidate_version': VERSION, 'pattern': pattern,
                'pattern_origin': 'deterministic_observed_source_rules', 'replay': replay,
                'literal_text_sha256': sha(text.encode())}
    except (ValueError, TypeError, KeyError, ArithmeticError) as error:
        return {'status': 'rejected', 'reason': 'literal_candidate_rejected', 'diagnostic': str(error)[:160]}
