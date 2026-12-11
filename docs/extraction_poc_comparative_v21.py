"""Offline source packet and source-bound rule audit; no provider or invoice admission."""
import argparse
import hashlib
import json
from pathlib import Path

from extraction_poc_compare import Bridge
from extraction_poc_optional_grounding_v9 import optional_rows
from extraction_poc_source_inventory_v10 import require_known_table

VERSION = '13.2-comparative-offline-v21'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_record(text, asset_hash, mode):
    if not isinstance(text, str) or len(text.encode()) > 2 * 1024 * 1024:
        raise ValueError('invalid_source_text')
    return {'asset_sha256': asset_hash, 'mode': mode, 'text': text,
            'text_sha256': digest(text.encode()), 'page': 1,
            'location_kind': 'single_page_extractor_line_not_visual_box',
            'lines': [{'id': f'{mode}:p1:l{i}', 'line_index': i, 'literal': line}
                      for i, line in enumerate(text.splitlines())]}


def verify_source(source):
    expected = source_record(source['text'], source['asset_sha256'], source['mode'])
    if source != expected:
        raise ValueError('source_receipt_changed')


def rule_audit(source):
    verify_source(source)
    try:
        require_known_table(source['text'], source['mode'] == 'ocr')
        parsed = optional_rows(source['text'], source['mode'] == 'ocr')
    except (ValueError, StopIteration, IndexError, KeyError, ArithmeticError) as error:
        return {'status': 'abstained', 'reason': str(error), 'rows': [], 'invoice_admitted': False}
    rows = []
    for row in parsed['rows']:
        if row['identity'][0] not in ['reactive_energy_excess', 'reactive_demand_excess']:
            continue
        rows.append({'identity': list(row['identity']),
                     'label_evidence': source['lines'][row['source_line']]['id'],
                     'values_evidence': source['lines'][row['value_line']]['id'],
                     'scope': 'existing_v9_rule_on_observed_source_only'})
    return {'status': 'source_bound_rules_only', 'rows': rows, 'invoice_admitted': False,
            'source_text_sha256': source['text_sha256']}


def reconcile(sources):
    """Never merge competing source classifications or fill missing OCR evidence."""
    audits = [rule_audit(source) for source in sources if source['text'].strip()]
    signatures = [[row['identity'] for row in audit['rows']] for audit in audits]
    if not audits or any(a['status'] == 'abstained' for a in audits) or any(s != signatures[0] for s in signatures[1:]) or len({s['text'] for s in sources if s['text'].strip()}) > 1:
        return {'status': 'abstained', 'invoice_admitted': False}
    return {'status': 'single_or_identical_source_roles_only_values_unverified', 'invoice_admitted': False}


def exact_lines(expected, observed):
    """Order and duplicates are significant; missing lines remain in denominator."""
    n = len(expected)
    return {'expected': n, 'observed': len(observed),
            'correct': sum(a == b for a, b in zip(expected, observed)),
            'missing': max(0, n-len(observed)), 'extra': max(0, len(observed)-n),
            'all_exact': expected == observed}


def prepare(root, assets):
    root, assets = Path(root), Path(assets)
    book = root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = digest(book.read_bytes())
    proposal = json.loads((root/'docs/phase-13.2-scaled-pilot-proposal-v20.json').read_text())
    selected = proposal['diagnostic']['documents']
    bridge = Bridge(root)
    documents = []
    for case in selected:
        if case['split'] not in ['generation', 'development'] or case['pages'] != 1:
            raise ValueError('offline_scope_changed')
        path = (assets/case['asset']).resolve(strict=True)
        if not path.is_relative_to(assets.resolve()) or digest(path.read_bytes()) != case['asset_sha256']:
            raise ValueError('asset_changed')
        sources = []
        for mode in ['text', 'ocr']:
            raw = bridge.call(mode, path=str(path))
            if raw.get('status') != 'text':
                raise ValueError('local_extractor_failed:'+case['id']+':'+mode)
            sources.append(source_record(raw['text'], case['asset_sha256'], mode))
        documents.append({'document': case, 'sources': sources,
                          'rules': [rule_audit(s) for s in sources], 'reconciliation': reconcile(sources)})
    if digest(book.read_bytes()) != before:
        raise ValueError('ledger_changed')
    return {'version': VERSION, 'external_calls': 0, 'credentials_loaded': False,
            'ledger_sha256_before': before, 'ledger_sha256_after': before,
            'documents': documents, 'local_extractor_calls': len(bridge.calls) if hasattr(bridge, 'calls') else 8,
            'reference_reviewed': False, 'provider_measurement_ready': False,
            'architecture_approved': False, 'invoice_admitted': False,
            'limitations': ['Raw local transcriptions are not a reviewed reading reference.',
                           'Line locations are extractor order, not visual coordinates.',
                           'Existing v9 rules audit roles only; no new invoice is accepted.',
                           'No model comparison, financial computation or blind improvement measured.']}


def main():
    parser = argparse.ArgumentParser(description='Preparação exclusivamente offline, sem modo execute.')
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.root, args.assets)
    with args.output.open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps({'documents': len(result['documents']), 'external_calls': 0,
                      'provider_measurement_ready': False}))


if __name__ == '__main__':
    main()
