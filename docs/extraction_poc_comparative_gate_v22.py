"""Strict offline contract validation, provenance, paired scoring and budget gate."""
from collections import Counter
from decimal import Decimal
import difflib
import hashlib
import json
from pathlib import Path

ROLES = ('item_type', 'nature', 'slot', 'component')


def schema_check(value, schema):
    """Validate only the closed JSON schema subset used by the frozen v21 tasks."""
    supported = {'type', 'properties', 'required', 'additionalProperties', 'items', 'enum', 'minimum'}
    if set(schema)-supported:
        raise ValueError('unsupported_schema_keyword')
    kind = schema['type']
    correct = {'object': type(value) is dict, 'array': type(value) is list,
               'string': type(value) is str, 'integer': type(value) is int}
    if kind not in correct or not correct[kind]:
        raise ValueError('schema_type')
    if 'enum' in schema and value not in schema['enum']:
        raise ValueError('schema_enum')
    if 'minimum' in schema and value < schema['minimum']:
        raise ValueError('schema_minimum')
    if kind == 'object':
        if not set(schema['required']) <= set(value) or (schema.get('additionalProperties') is False and set(value)-set(schema['properties'])):
            raise ValueError('schema_keys')
        for key, item in value.items():
            schema_check(item, schema['properties'][key])
    if kind == 'array':
        for item in value:
            schema_check(item, schema['items'])


def registry(source):
    """Bind IDs to the exact source receipt, not to arbitrary model claims."""
    from extraction_poc_comparative_v21 import verify_source
    verify_source(source)
    rows = {line['id']: line for line in source['lines']}
    if len(rows) != len(source['lines']):
        raise ValueError('duplicate_source_id')
    return rows


def validate_reading(value, schema):
    schema_check(value, schema)
    ids = [line['id'] for line in value['lines']]
    if len(ids) != len(set(ids)) or any(not line['id'].strip() or not line['source_location'].strip() or line['page'] != 1 for line in value['lines']):
        raise ValueError('invalid_reading_evidence')
    if value['status'] == 'abstained' and value['lines']:
        raise ValueError('abstention_with_output')
    if value['status'] == 'read' and not value['lines']:
        raise ValueError('empty_reading')
    return value


def validate_classification(value, source, schema):
    schema_check(value, schema)
    index = registry(source)
    ids = [row['evidence_id'] for row in value['rows']]
    if len(ids) != len(set(ids)) or any(key not in index or not index[key]['literal'].strip() for key in ids):
        raise ValueError('classification_evidence_missing_or_duplicated')
    if value['status'] == 'abstained' and value['rows']:
        raise ValueError('abstention_with_output')
    if value['status'] == 'classified' and not value['rows']:
        raise ValueError('empty_classification')
    return value


def semantic_score(expected, observed, valid=True):
    """Fixed expected denominator; unknown/omitted/invalid replies never disappear."""
    ids = [row['evidence_id'] for row in expected]
    if len(ids) != len(set(ids)):
        raise ValueError('duplicate_reference_id')
    counts = Counter(row['evidence_id'] for row in observed)
    actual = {row['evidence_id']: row for row in observed if counts[row['evidence_id']] == 1} if valid else {}
    confusion = Counter()
    correct = 0
    for row in expected:
        found = actual.get(row['evidence_id'])
        confusion[(row['item_type'], found['item_type'] if found else 'missing_or_invalid')] += 1
        correct += bool(found and all(row[k] == found[k] and found[k] != 'unknown' for k in ROLES))
    return {'expected': len(expected), 'observed': len(observed), 'correct_joint': correct,
            'missing_or_invalid': sum(key not in actual for key in ids),
            'extra': sum(count for key, count in counts.items() if key not in ids),
            'duplicates': sum(count-1 for count in counts.values()),
            'all_exact': valid and len(expected) == len(observed) == correct and all(c == 1 for c in counts.values()),
            'confusion': [{'expected': a, 'observed': b, 'count': n} for (a,b),n in sorted(confusion.items())]}


def reserve(ledger_total=568, integral=301, adaptive=263, prior='4.6648', api_increment='0.50', local_increment='0.10'):
    for value in [ledger_total, integral, adaptive]:
        if type(value) is not int or value < 0:
            raise ValueError('invalid_accounting')
    money = [Decimal(v) for v in [prior, api_increment, local_increment]]
    if any(not v.is_finite() or v < 0 for v in money):
        raise ValueError('invalid_budget')
    calls = {'metadata': 1, 'count': 16, 'inference': 16}
    total = sum(calls.values())
    # Conservative reservation of shared and task calls to the integral arm.
    totals = {'provider_global': ledger_total+total, 'integral': integral+total, 'adaptive': adaptive}
    within = totals['provider_global'] <= 755 and max(totals['integral'], totals['adaptive']) <= 389 and money[0]+money[1] <= Decimal('15')
    return {'calls': calls, 'max_new': total, 'after': totals, 'within_request_caps_and_api_reserve': within,
            'api_equivalent_increment_limit_usd': str(money[1]), 'local_increment_limit_usd': str(money[2]),
            'quotation_verified': False, 'cumulative_local_cost_verified': False,
            'external_authorized': False, 'ready': False}


def freeze(root):
    root = Path(root)
    from extraction_poc_prepare_v2 import ledger_snapshot
    ledger = ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite')
    if ledger['sha256'] != 'ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58' or ledger['attempts'] != 568 or ledger['interrupted'] or ledger['paused']:
        raise ValueError('diagnostic_ledger_baseline_changed')
    paths = ['docs/phase-13.2-comparative-sources-v21.json', 'docs/phase-13.2-comparative-contracts-v21.json',
             'docs/extraction_poc_comparative_v21.py', 'docs/extraction_poc_comparative_gate_v22.py',
             'docs/test_extraction_poc_comparative_gate_v22.py']
    hashes = {p: hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths}
    packet = json.loads((root/paths[0]).read_text())
    comparisons = []
    for doc in packet['documents']:
        native, ocr = doc['sources']
        registry(native); registry(ocr)
        # This diagnostic comparison is never used to rewrite a saved source.
        a, b = native['text'].split(), ocr['text'].split()
        differences = [{'kind': kind, 'native': a[i:j], 'ocr': b[k:l]} for kind,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes() if kind != 'equal']
        comparisons.append({'token_differences': differences, 'document': doc['document']['id'], 'asset_sha256': doc['document']['asset_sha256'],
                            'native_lines': len(native['lines']), 'ocr_lines': len(ocr['lines']),
                            'native_tokens': len(a), 'ocr_tokens': len(b), 'tokens_identical': a == b,
                            'reading_reference_reviewed': False})
    return {'version': '13.2-comparative-gate-v22', 'files_sha256': hashes,
            'source_inspection': comparisons, 'ledger': ledger, 'budget': reserve(ledger_total=ledger['attempts'], prior=ledger['reserved_cost_equivalent_usd']), 'external_calls': 0,
            'credentials_loaded': False, 'ready': False,
            'blockers': ['Independent visual/cell reading reference not yet reviewed.',
                         'Source and reference denominators not yet frozen for all matrix cells.',
                         'Provider model/thinking syntax, tier, schema capacity and quotation not verified.',
                         'Cumulative local costs and complete per-cell telemetry not audited.',
                         'No finite external release/authorization for this candidate.'],
            'architecture_approved': False}
