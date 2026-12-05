#!/usr/bin/env python3
"""Rehearse v3 manually and diagnose only the eight frozen pilot responses offline."""

import argparse
import copy
import json
from pathlib import Path
import sqlite3

from extraction_poc_correction_v3 import VERSION, diagnose_response, request_payload
from extraction_poc_contract import validate_extraction, validate_invoice
from extraction_poc_compare import Bridge, candidate, field_map
from extraction_poc_corpus import canonical, sha
import extraction_poc_corpus_v2 as generator
from extraction_poc_offline_v2 import manual_pattern_v2
from extraction_poc_patterns import interpret, validate_pattern
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot


def rehearse(root, assets):
    root, assets = Path(root), Path(assets)
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = ledger_snapshot(ledger)
    manifest = json.loads((root / 'docs/phase-13.2-synthetic-manifest-v2.json').read_text())
    selected = {row['id']: row for row in manifest['documents'] if row['split'] in ['generation', 'development']}
    cases = [case for case in generator.cases() if case['id'] in selected]
    if len(cases) != 18:
        raise ValueError('expected_18_generation_development_cases')
    references = json.loads((root / 'docs/phase-13.2-synthetic-reference-v2.json').read_text())
    for case in cases:
        row = selected[case['id']]
        reference = references[case['id']]
        if (sha(canonical(reference)) != row['reference_sha256']
                or case['reference'] != reference['invoice']
                or sha((assets / row['asset']).read_bytes()) != row['asset_sha256']):
            raise ValueError('generation_development_source_or_reference_changed')
    sources = {case['family']: case for case in cases if case['split'] == 'generation'}
    patterns = {family: manual_pattern_v2(case) for family, case in sources.items()}
    bridge = Bridge(root)
    manual = []
    for case in cases:
        invoice = validate_invoice(interpret('\n'.join(case['lines']), patterns[case['family']]))
        payload = {'status': 'extracted', 'invoice': invoice}
        validate_extraction(payload)
        exact = field_map(invoice) == field_map(case['reference'])
        validated = candidate(payload, bridge)
        financial = bridge.call('financial', invoice=invoice, reference=case['reference']) if validated['status'] == 'extracted' else {}
        equal = financial.get('status') == 'calculated' and normalized_snapshot(financial['reference'], case['reference']) == normalized_snapshot(financial['observed'], invoice)
        manual.append({'id': case['id'], 'split': case['split'], 'fixture_origin': 'manual_generation_pattern_reused',
                       'exact': exact, 'php_accepted': validated['status'] == 'extracted', 'financial_equal': equal})
    database = sqlite3.connect(ledger.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    replay, token_bounds, isolated_patterns = [], [], []
    try:
        for case in cases:
            source = selected[case['id']]
            count = database.execute("SELECT result FROM attempts WHERE method='countTokens' AND (operation=? OR operation LIKE ?) ORDER BY id DESC LIMIT 1",
                                     ('context:' + source['asset_sha256'], '%:context:' + source['asset_sha256'])).fetchone()
            if not count:
                raise ValueError('historical_token_count_missing')
            tokens = json.loads(count[0])['document_tokens']
            for with_pattern in ([False, True] if case['split'] == 'generation' else [False]):
                _, upper = request_payload({'text': 'historical_count_bound_only'}, tokens, with_pattern)
                token_bounds.append({'id': case['id'], 'with_pattern': with_pattern,
                                     'historical_document_tokens': tokens, 'estimated_upper_bound': upper})
        raw_rows = database.execute("SELECT id,operation,result FROM attempts WHERE id BETWEEN 376 AND 383 AND method='generateContent' ORDER BY id").fetchall()
        if len(raw_rows) != 8:
            raise ValueError('expected_original_eight_pilot_responses')
        for identifier, operation, result in raw_rows:
            raw = json.loads(result)['value']
            matching = [case for case in cases if '/' + case['id'] + ':' in operation]
            if len(matching) != 1:
                raise ValueError('pilot_response_not_generation_or_development')
            case = matching[0]
            joint = 'pattern' in raw
            original = sha(canonical(raw))
            errors = diagnose_response(raw, joint)
            outcome = candidate(raw, bridge, joint)
            replay.append({'attempt_id': identifier, 'document': case['id'], 'split': case['split'],
                           'status': outcome['status'], 'errors': errors, 'raw_sha256': original,
                           'response_unchanged': sha(canonical(raw)) == original})
            if joint and isinstance(raw.get('pattern'), dict):
                # Diagnostic only: invalid original extraction still prevents admission.
                source = bridge.call('text', path=str(assets / selected[case['id']]['asset']))
                diagnostic = {'attempt_id': identifier, 'admitted': False, 'source_split': case['split']}
                try:
                    validate_pattern(raw['pattern'])
                    parsed = interpret(source['text'], raw['pattern'])
                    validated = candidate({'status': 'extracted', 'invoice': parsed}, bridge)
                    diagnostic.update(local_replay_accepted=validated['status'] == 'extracted',
                                      local_fields_exact=field_map(parsed) == field_map(case['reference']))
                except (ValueError, KeyError, TypeError, ArithmeticError) as error:
                    diagnostic.update(local_replay_accepted=False, local_fields_exact=False, reason=str(error))
                isolated_patterns.append(diagnostic)
    finally:
        database.close()
    after = ledger_snapshot(ledger)
    if before != after:
        raise ValueError('ledger_changed')
    files = ['extraction_poc_correction_v3.py', 'extraction_poc_rehearse_v3.py', 'extraction_poc_contract.py',
             'extraction_poc_patterns.py', 'extraction_poc_runtime.py', 'extraction_poc_compare.py',
             'phase-13.2-correction-pilot-summary-v2.json', 'phase-13.2-correction-pilot-results-v2.json.gz']
    return {'version': VERSION, 'status': 'offline_candidate_only', 'external_calls': 0, 'credentials_loaded': False,
            'measurement_enabled': False, 'architecture_approved': False, 'task_13_2_complete': False,
            'evaluation_documents_processed': 0, 'negative_documents_processed': 0,
            'ledger_before': before, 'ledger_after': after, 'ledger_unchanged': before == after,
            'files_sha256': {name: sha((root / 'docs' / name).read_bytes()) for name in files},
            'manual_roundtrips': manual, 'manual_exact': sum(row['exact'] for row in manual),
            'manual_php_accepted': sum(row['php_accepted'] for row in manual),
            'manual_financial_equal': sum(row['financial_equal'] for row in manual),
            'original_pilot_replay': replay, 'original_pilot_still_rejected': sum(row['status'] == 'rejected' for row in replay),
            'original_llm_patterns_isolated_replay': isolated_patterns, 'llm_patterns_admitted': 0,
            'historical_token_bound_estimates': token_bounds,
            'new_provider_accuracy_measured': False,
            'limitations': ['Manual fixtures are not new model responses; 18 roundtrips use generated text, not PDF/OCR accuracy measurements.',
                            'Historical document token counts are estimates for planning, not a new preflight.',
                            'An isolated pattern replay does not authorize admission from a rejected generation.',
                            'The original prompt, strict validators, schemas, corpus, pilot records and measured release are preserved.',
                            'Future live use must explicitly select this version and requires a new bounded authorization; old pilot cannot run again.']}


def main():
    parser = argparse.ArgumentParser(description='Ensaiar correcao v3 sem API; somente geracao/desenvolvimento.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = rehearse(Path(__file__).resolve().parent.parent, args.corpus)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'external_calls', 'manual_exact', 'manual_php_accepted',
                                                'manual_financial_equal', 'original_pilot_still_rejected', 'ledger_unchanged']}))
    return 0 if report['manual_exact'] == report['manual_php_accepted'] == report['manual_financial_equal'] == 18 else 1


if __name__ == '__main__':
    raise SystemExit(main())
