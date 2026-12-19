#!/usr/bin/env python3
"""Offline development audit, actual local PDF/OCR and manual literal fixtures."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import time

from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge
from extraction_poc_compare import field_map
from extraction_poc_corpus import asset, canonical, sha
from extraction_poc_execute_guarded_v11 import sources, grounded_sources
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot
from extraction_poc_literal_candidate_v30 import VERSION, admit_literal
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_local_v4 import interpret_source
from extraction_poc_resources_v2 import ResourceInterval


def audit(root):
    root = Path(root)
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = sha(ledger.read_bytes())
    rows, patterns = [], {}
    # No evaluation or negative-case text is parsed or rendered in this audit.
    development = [case for case in cases() if case['split'] in ['generation', 'development']]
    with tempfile.TemporaryDirectory(prefix='ecowatt-literal-v30-') as folder:
        for case in development:
            contents, suffix = asset(case, root / 'backend/storage/ocr-local/bin/pdftoppm')
            path = Path(folder) / (case['id'] + '.' + suffix)
            path.write_bytes(contents)
            delegate = CountedBridge(root)
            delegate.deadline = time.monotonic() + 90
            bridge = BoundedStructuralBridge(delegate, root)
            interval, started = ResourceInterval(), time.monotonic()
            literal = {'status': 'read', 'pages': [{'page': 1, 'lines': case['lines']}]}
            try:
                evidence = sources(path, bridge)
                result = admit_literal(literal, evidence, bridge)
                wall = Decimal(str(time.monotonic() - started))
            finally:
                resources = interval.stop()
            exact = result.get('status') == 'extracted' and field_map(result['invoice']) == field_map(case['reference'])
            # References, oracle and reuse checks are outside the extraction interval.
            delegate.deadline = None
            financial = bridge.call('financial', invoice=result['invoice'], reference=case['reference']) if exact else {}
            financial_equal = financial.get('status') == 'calculated' and (
                normalized_snapshot(financial['observed'], result['invoice'])
                == normalized_snapshot(financial['reference'], case['reference']))
            replay_status = 'generation_not_admitted'
            if case['split'] == 'generation' and exact:
                patterns[case['family']] = result['pattern']
                replay_status = 'generation_source_replay'
            elif case['family'] in patterns:
                replay_status = 'pattern_rejected_requires_new_reading'
                for mode, source in evidence:
                    if source.get('status') != 'text' or not source.get('text', '').strip():
                        continue
                    try:
                        invoice = interpret_source(source['text'], patterns[case['family']], mode == 'ocr')
                        admitted = grounded_sources({'status': 'extracted', 'invoice': invoice}, evidence, bridge)
                        if admitted['status'] == 'extracted':
                            replay_status = 'reused_exact' if field_map(admitted['invoice']) == field_map(case['reference']) else 'reused_wrong'
                            break
                    except (ValueError, TypeError, KeyError, ArithmeticError):
                        continue
            row = {'document': case['id'], 'split': case['split'], 'format': case['format'],
                   'modality': case['modality'], 'asset_sha256': sha(contents),
                   'literal_origin': 'manual_fixture_not_model', 'status': result['status'],
                   'reason': result.get('reason'), 'diagnostic': result.get('diagnostic'),
                   'exact': exact, 'financial_equal_by_item_identity': financial_equal,
                   'source_modes': [mode for mode, source in evidence if source.get('status') == 'text' and source.get('text', '').strip()],
                   'source_replay': result.get('replay', []), 'reuse': replay_status,
                   'wall_seconds': str(wall), 'resources': resources,
                   'pattern_sha256': sha(canonical(result['pattern'])) if exact else None}
            rows.append(row)
            print(json.dumps({key: row[key] for key in ['document', 'format', 'status', 'exact', 'reuse', 'wall_seconds']}), flush=True)
    after = sha(ledger.read_bytes())
    if before != after:
        raise ValueError('real_ledger_changed')
    return {'version': VERSION, 'external_calls': 0, 'credentials_loaded': False,
            'ledger_sha256_before': before, 'ledger_sha256_after': after,
            'documents': len(rows), 'exact': sum(row['exact'] for row in rows),
            'financial_equal': sum(row['financial_equal_by_item_identity'] for row in rows),
            'development_reused_exact': sum(row['reuse'] == 'reused_exact' for row in rows),
            'development_pattern_rejected': sum(row['reuse'] == 'pattern_rejected_requires_new_reading' for row in rows),
            'rows': rows, 'task_13_2_complete': False, 'architecture_approved': False,
            'limitations': ['Manual literal fixtures: no evidence of future model reading accuracy.',
                           'Observed generation/development only: no independent evaluation or negative-set measurement.',
                           'Known synthetic vocabulary and source-declared columns only; no commercial coverage claim.',
                           'Rules reuse existing source analyzers: guard agreement is not an independent accuracy oracle.',
                           'Patterns are compiled by rules, not proposed by an LLM; architecture variation needs explicit final protocol.',
                           'Financial item factors use existing identity normalization, preserving every financial value.'],
            'code_sha256': {name: sha((root / 'docs' / name).read_bytes()) for name in [
                'extraction_poc_literal_candidate_v30.py', 'extraction_poc_literal_audit_v30.py',
                'test_extraction_poc_literal_candidate_v30.py']}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists; preserve prior evidence.')
    report = audit(Path(__file__).resolve().parent.parent)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return 0 if report['exact'] == report['financial_equal'] == report['documents'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
