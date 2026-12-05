#!/usr/bin/env python3
"""Offline v4 replay of generation/development PDFs, OCR and frozen pilot outputs."""

import argparse
import copy
import json
from pathlib import Path
import sqlite3

from extraction_poc_local_v4 import VERSION, read_local, request_payload
from extraction_poc_compare import Bridge, candidate, field_map
from extraction_poc_corpus import canonical, sha
import extraction_poc_corpus_v2 as generator
from extraction_poc_offline_v2 import manual_pattern_v2
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_runtime import Corpus
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot
from types import SimpleNamespace


class SourceCache:
    def __init__(self, root):
        self.bridge, self.sources = Bridge(root), {}

    def call(self, mode, **values):
        if mode in ['text', 'ocr']:
            key = (mode, values['path'])
            if key not in self.sources:
                self.sources[key] = self.bridge.call(mode, **values)
            return copy.deepcopy(self.sources[key])
        return self.bridge.call(mode, **values)


def score_local(case, pattern, bridge, data, references):
    result = read_local(Corpus.path(data, case), pattern, bridge)
    exact = result['status'] == 'extracted' and field_map(result['invoice']) == field_map(references[case['id']]['invoice'])
    equal = False
    if result['status'] == 'extracted':
        financial = bridge.call('financial', invoice=result['invoice'], reference=references[case['id']]['invoice'])
        equal = financial.get('status') == 'calculated' and normalized_snapshot(financial['reference'], references[case['id']]['invoice']) == normalized_snapshot(financial['observed'], result['invoice'])
    return {'id': case['id'], 'split': case['split'], 'format': case['format'], 'status': result['status'],
            'reason': result.get('reason'), 'method': result.get('method'), 'exact': exact,
            'financial_equal': equal, 'llm_used': False, 'attempts': result['attempts']}


def rehearse(root, assets):
    root, assets = Path(root), Path(assets)
    before = ledger_snapshot(root / 'backend/storage/app/private/phase-13.2/usage.sqlite')
    docs = root / 'docs'
    manifest = json.loads((docs / 'phase-13.2-synthetic-manifest-v2.json').read_text())
    references = json.loads((docs / 'phase-13.2-synthetic-reference-v2.json').read_text())
    cases = {row['id']: row for row in manifest['documents'] if row['split'] in ['generation', 'development']}
    if len(cases) != 18:
        raise ValueError('expected_18_generation_development_documents')
    data = SimpleNamespace(assets=assets)
    for row in cases.values():
        Corpus.path(data, row)
        if sha(canonical(references[row['id']])) != row['reference_sha256']:
            raise ValueError('reference_changed')
    generated = [row for row in generator.cases() if row['split'] == 'generation']
    patterns = {row['family']: manual_pattern_v2(row) for row in generated}
    bridge = SourceCache(root)
    manual = [score_local(case, patterns[case['family']], bridge, data, references) for case in cases.values()]
    prior = json.loads((docs / 'phase-13.2-correction-pilot-summary-v3.json').read_text())
    entry = next(iter(prior['experimental_patterns_not_promoted'].values()))
    original_pattern = sha(canonical(entry))
    llm = [score_local(case, entry['pattern'], bridge, data, references) for case in cases.values()
           if case['family'] == cases[entry['generation_id']]['family']]
    if sha(canonical(entry)) != original_pattern:
        raise ValueError('measured_pattern_changed')
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    database = sqlite3.connect(ledger.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    replay = []
    try:
        rows = database.execute("SELECT id,result FROM attempts WHERE id BETWEEN 391 AND 398 AND method='generateContent' ORDER BY id").fetchall()
        if len(rows) != 8:
            raise ValueError('expected_8_frozen_pilot_outputs')
        frozen = {row['attempt_id']: row['raw_response_sha256'] for row in prior['offline_contract_diagnostic']}
        for (identifier, result), previous in zip(rows, prior['documents']):
            raw = json.loads(result)['value']
            if sha(canonical(raw)) != frozen[identifier] or previous['document_id'] not in cases:
                raise ValueError('measured_response_or_scope_changed')
            measured = candidate(raw, bridge, with_pattern='pattern' in raw)
            replay.append({'attempt_id': identifier, 'status': measured['status'],
                           'frozen_status': previous['status'], 'unchanged': measured['status'] == previous['status']})
            if sha(canonical(raw)) != frozen[identifier]:
                raise ValueError('raw_response_mutated')
    finally:
        database.close()
    after = ledger_snapshot(ledger)
    if before != after:
        raise ValueError('ledger_changed')
    files = ['extraction_poc_local_v4.py', 'extraction_poc_rehearse_v4.py', 'extraction_poc_patterns.py',
             'extraction_poc_contract.py', 'extraction_poc_bridge.php', 'extraction_poc_correction_v3.py',
             'phase-13.2-synthetic-manifest-v2.json', 'phase-13.2-synthetic-reference-v2.json',
             'phase-13.2-correction-pilot-summary-v3.json', 'phase-13.2-correction-pilot-results-v3.json.gz']
    return {'version': VERSION, 'status': 'offline_local_candidate_only', 'external_calls': 0, 'credentials_loaded': False,
            'measurement_enabled': False, 'architecture_approved': False, 'task_13_2_complete': False,
            'evaluation_documents_processed': 0, 'negative_documents_processed': 0,
            'ledger_before': before, 'ledger_after': after, 'ledger_unchanged': True,
            'files_sha256': {name: sha((docs / name).read_bytes()) for name in files},
            'manual_generation_patterns': 6, 'manual_source_roundtrips': manual,
            'manual_exact': sum(row['exact'] for row in manual),
            'manual_financial_equal': sum(row['financial_equal'] for row in manual),
            'measured_verde_pattern_source_unchanged': True, 'measured_verde_pattern_replay': llm,
            'measured_verde_development_exact': sum(row['split'] == 'development' and row['exact'] for row in llm),
            'historical_response_replay': replay, 'historical_verdicts_unchanged': all(row['unchanged'] for row in replay),
            'candidate_input_upper_bound_estimates_with_historical_560_tokens':
                {'full': request_payload({'text': 'bound_only'}, 560, False)[1],
                 'pattern': request_payload({'text': 'bound_only'}, 560, True)[1]},
            'limitations': ['Manual Azul patterns are fixtures from generation, not admitted LLM outputs.',
                'Verde replay is post-measurement development evidence for a new adapter, not a change to the frozen pilot.',
                'Native and OCR text are cached within this run only; no latency or cost comparison is claimed.',
                'Only metadata spelling is normalized; no numeric digit is guessed, filled or repaired.',
                'No model inference with the v4 short-row instructions was performed.',
                'No production reader, shared financial rules, global pattern library or external authorization changed.']}


def main():
    parser = argparse.ArgumentParser(description='Replay local v4, PDFs/OCR de geracao/desenvolvimento, sem API.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = rehearse(Path(__file__).resolve().parent.parent, args.corpus)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'external_calls', 'manual_exact', 'manual_financial_equal',
                                                 'measured_verde_development_exact', 'historical_verdicts_unchanged', 'ledger_unchanged']}))
    return 0 if report['manual_exact'] == report['manual_financial_equal'] == 18 and report['historical_verdicts_unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
