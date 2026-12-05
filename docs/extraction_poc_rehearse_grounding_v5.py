#!/usr/bin/env python3
"""Offline source-grounding regression; no provider, credentials or evaluation set."""

import argparse
import copy
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from extraction_poc_grounding_v5 import VERSION, grounded_candidate
from extraction_poc_rehearse_v4 import SourceCache
from extraction_poc_local_v4 import read_local
from extraction_poc_compare import field_map
from extraction_poc_corpus import canonical, sha
import extraction_poc_corpus_v2 as generator
from extraction_poc_offline_v2 import manual_pattern_v2
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_runtime import Corpus
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot


class AuditBridge:
    def __init__(self, root):
        self.delegate, self.validation_calls = SourceCache(root), 0
    def call(self, mode, **values):
        if mode == 'validate': self.validation_calls += 1
        return self.delegate.call(mode, **values)


def rehearse(root, assets):
    root, assets = Path(root), Path(assets)
    docs = root / 'docs'
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = ledger_snapshot(ledger)
    manifest = json.loads((docs / 'phase-13.2-synthetic-manifest-v2.json').read_text())
    references = json.loads((docs / 'phase-13.2-synthetic-reference-v2.json').read_text())
    cases = {row['id']: row for row in manifest['documents'] if row['split'] in ['generation', 'development']}
    if len(cases) != 18: raise ValueError('expected_generation_development_only')
    data = SimpleNamespace(assets=assets)
    for case in cases.values():
        Corpus.path(data, case)
        if sha(canonical(references[case['id']])) != case['reference_sha256']: raise ValueError('reference_changed')
    patterns = {case['family']: manual_pattern_v2(case) for case in generator.cases() if case['split'] == 'generation'}
    bridge = AuditBridge(root)
    manual = []
    for case in cases.values():
        path = Corpus.path(data, case)
        local = read_local(path, patterns[case['family']], bridge)
        result = local
        if local['status'] == 'extracted':
            mode = 'ocr' if local['method'].startswith('ocr') else 'text'
            source = bridge.call(mode, path=str(path))
            # Strip only backend-owned warnings when constructing a manual model-shaped fixture.
            fixture = {'status': 'extracted', 'invoice': {key:value for key,value in local['invoice'].items() if key != 'warnings'}}
            result = grounded_candidate(fixture, source['text'], bridge, ocr=mode == 'ocr')
        exact, financial_equal = False, False
        if result['status'] == 'extracted':
            reference = references[case['id']]['invoice']
            exact = field_map(result['invoice']) == field_map(reference)
            financial = bridge.call('financial', invoice=result['invoice'], reference=reference)
            financial_equal = financial.get('status') == 'calculated' and normalized_snapshot(financial['reference'], reference) == normalized_snapshot(financial['observed'], result['invoice'])
        manual.append({'id':case['id'], 'split':case['split'], 'method':local.get('method'), 'status':result['status'],
                       'exact':exact, 'financial_equal':financial_equal, 'diagnostic':result.get('diagnostic'),
                       'source_grounding':result.get('source_grounding'), 'fixture_origin':'manual_generation_pattern'})
        print(json.dumps({'stage':'manual','document':case['id'],'status':result['status'],'exact':exact}),flush=True)
    frozen_v4 = json.loads((docs / 'phase-13.2-correction-pilot-summary-v4.json').read_text())
    frozen_v3 = json.loads((docs / 'phase-13.2-correction-pilot-summary-v3.json').read_text())
    snapshots = {row['attempt_id']: row['raw_response_sha256'] for prior in [frozen_v3, frozen_v4] for row in prior['offline_contract_diagnostic']}
    database = sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    replay = []
    try:
        for identifier, case_id, expected in [(406,'v2-family-01-case-01','rejected'), (407,'v2-family-04-case-01','rejected'),
                                               (392,'v2-family-04-case-01','extracted'), (394,'v2-family-04-case-01','extracted')]:
            record = database.execute("SELECT result FROM attempts WHERE id=? AND method='generateContent'", (identifier,)).fetchone()
            if record is None: raise ValueError('frozen_response_missing')
            raw = json.loads(record[0])['value']
            digest = sha(canonical(raw))
            if digest != snapshots[identifier]: raise ValueError('frozen_response_changed')
            case = cases[case_id]
            source = bridge.call('text',path=str(Corpus.path(data,case)))
            previous_calls = bridge.validation_calls
            result = grounded_candidate(raw, source['text'], bridge, with_pattern='pattern' in raw)
            replay.append({'attempt_id':identifier,'document':case_id,'status':result['status'],'expected_status':expected,
                           'diagnostic':result.get('diagnostic'), 'php_validation_calls':bridge.validation_calls-previous_calls,
                           'response_unchanged':digest==sha(canonical(raw)), 'source_grounding':result.get('source_grounding')})
    finally: database.close()
    after = ledger_snapshot(ledger)
    if before != after: raise ValueError('ledger_changed')
    critical = next(row for row in replay if row['attempt_id']==407)
    files = ['extraction_poc_grounding_v5.py','extraction_poc_rehearse_grounding_v5.py','test_extraction_poc_grounding_v5.py',
             'extraction_poc_local_v4.py','extraction_poc_patterns.py','extraction_poc_contract.py','extraction_poc_bridge.php',
             'phase-13.2-synthetic-manifest-v2.json','phase-13.2-synthetic-reference-v2.json',
             'phase-13.2-correction-pilot-summary-v4.json','phase-13.2-correction-pilot-results-v4.json.gz']
    return {'version':VERSION,'status':'offline_source_guard_candidate','external_calls':0,'credentials_loaded':False,
            'external_execution_enabled':False,'architecture_approved':False,'task_13_2_complete':False,
            'evaluation_documents_processed':0,'negative_documents_processed':0,
            'ledger_before':before,'ledger_after':after,'ledger_unchanged':True,
            'manual_source_roundtrips':manual,'manual_exact':sum(row['exact'] for row in manual),
            'manual_financial_equal':sum(row['financial_equal'] for row in manual),
            'frozen_response_replay':replay,'critical_failure_blocked_before_php':critical['status']=='rejected' and critical['php_validation_calls']==0,
            'previous_valid_responses_preserved':all(row['status']=='extracted' for row in replay if row['attempt_id'] in [392,394]),
            'all_response_expectations_met':all(row['status']==row['expected_status'] and row['response_unchanged'] for row in replay),
            'files_sha256':{name:sha((docs/name).read_bytes()) for name in files},
            'limitations':['Guard covers known idle-demand and DIC/COSIP row evidence in this bounded synthetic protocol; it is not a universal field-grounding contract.',
                          'No reference is provided to the admission guard; references are used only after admission for benchmark scoring.',
                          'Native/OCR sources are cached only within the run; no new latency or cost comparison is claimed.',
                          'Manual fixture checks and historical response replay do not measure new Gemini accuracy.',
                          'Frozen pilots, old validators and financial rules remain unchanged; no model values are repaired.',
                          'No new pattern admission, global promotion, external authorization or production integration.']}


def main():
    parser=argparse.ArgumentParser(description='Validar correspondencia de linhas na PoC, offline e sem referencia no gate.')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=rehearse(Path(__file__).resolve().parent.parent,args.corpus)
    with args.output.open('x') as stream:stream.write(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ['status','manual_exact','manual_financial_equal','critical_failure_blocked_before_php','previous_valid_responses_preserved','all_response_expectations_met','ledger_unchanged']}))
    return 0 if report['manual_exact']==report['manual_financial_equal']==18 and report['critical_failure_blocked_before_php'] and report['all_response_expectations_met'] else 1


if __name__=='__main__': raise SystemExit(main())
