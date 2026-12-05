#!/usr/bin/env python3
"""Rehearse guarded executor offline on generation/development and frozen outputs."""

import argparse
import copy
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace

from extraction_poc_execute_grounded_v8 import GroundedExperiment, VERSION, read_local
from extraction_poc_rehearse_grounding_v5 import AuditBridge
from extraction_poc_corpus import canonical, sha
import extraction_poc_corpus_v2 as generator
from extraction_poc_offline_v2 import manual_pattern_v2
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_runtime import Corpus
from extraction_poc_compare import field_map
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot


def rehearse(root, assets):
    root, assets = Path(root), Path(assets)
    docs = root / 'docs'
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = ledger_snapshot(ledger)
    manifest = json.loads((docs / 'phase-13.2-synthetic-manifest-v2.json').read_text())
    references = json.loads((docs / 'phase-13.2-synthetic-reference-v2.json').read_text())
    cases = {row['id']: row for row in manifest['documents'] if row['split'] in ['generation', 'development']}
    if len(cases) != 18:
        raise ValueError('generation_development_only')
    data = SimpleNamespace(assets=assets, references={key:references[key] for key in cases})
    data.path = lambda case: Corpus.path(data, case)
    data.part = lambda case: {'text': 'offline_mock_no_provider'}
    for case in cases.values():
        data.path(case)
        if sha(canonical(references[case['id']])) != case['reference_sha256']:
            raise ValueError('reference_changed')
    bridge = AuditBridge(root)
    manual, routes, replay = [], [], []
    patterns = {case['family']:manual_pattern_v2(case) for case in generator.cases() if case['split']=='generation'}

    def assess(case, result, route):
        exact = equal = False
        if result['status'] == 'extracted':
            reference = references[case['id']]['invoice']
            exact = field_map(result['invoice']) == field_map(reference)
            financial = bridge.call('financial', invoice=result['invoice'], reference=reference)
            equal = financial.get('status') == 'calculated' and normalized_snapshot(financial['reference'], reference) == normalized_snapshot(financial['observed'], result['invoice'])
        return {'document':case['id'], 'split':case['split'], 'route':route, 'status':result['status'],
                'reason':result.get('reason'), 'exact':exact, 'financial_equal':equal,
                'llm_used':result.get('llm_used'), 'source_checks':result.get('source_checks'), 'technical_source_checks':result.get('technical_source_checks'), 'identity_source_checks':result.get('identity_source_checks'), 'billing_source_checks':result.get('billing_source_checks')}

    # Manual model-shaped fixtures come from the local parser, never the reference.
    fixtures = {}
    for case in cases.values():
        checked = read_local(data.path(case), patterns[case['family']], bridge)
        manual.append(assess(case, checked, 'local_guarded'))
        if checked['status'] == 'extracted':
            fixtures[case['id']] = {'status':'extracted', 'invoice':{key:value for key,value in checked['invoice'].items() if key!='warnings'}}
        print(json.dumps({'stage':'local','document':case['id'],'status':checked['status'],'reason':checked.get('reason')}),flush=True)
    with tempfile.TemporaryDirectory(prefix='ecowatt-guarded-executor-v8-') as temporary:
        for generation in [case for case in cases.values() if case['split']=='generation']:
            def generate(case, part, pattern, arm, purpose):
                raw = copy.deepcopy(fixtures[case['id']])
                if pattern: raw['pattern'] = copy.deepcopy(patterns[case['family']])
                return {'status':'generated', 'value':raw, 'fixture_origin':'manual_local_parser_not_LLM'}
            runtime = Path(temporary) / generation['id']
            runtime.mkdir()
            experiment = GroundedExperiment(data, bridge, runtime, SimpleNamespace(generate_candidate=generate), 'offline-v8')
            for route in ['full','pattern_generation']:
                result = experiment.generate(generation, 'full') if route=='full' else experiment.adaptive(generation)
                row = assess(generation, result, route)
                row['patterns_in_temporary_library'] = len(experiment.patterns)
                routes.append(row)
            for case in cases.values():
                if case['split']=='development' and case['family']==generation['family']:
                    result = experiment.adaptive(case)
                    routes.append(assess(case,result,'development_reuse'))
            # Empty library exercises exactly one guarded development fallback.
            experiment.patterns.clear()
            case = next(case for case in cases.values() if case['family']==generation['family'] and case['split']=='development')
            routes.append(assess(case,experiment.adaptive(case),'development_fallback'))
        database = sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            frozen = {row['attempt_id']:row['raw_response_sha256'] for version in [3,4]
                      for row in json.loads((docs/f'phase-13.2-correction-pilot-summary-v{version}.json').read_text())['offline_contract_diagnostic']}
            for identifier, case_id, expected in [(406,'v2-family-01-case-01','rejected'),(407,'v2-family-04-case-01','rejected'),
                                                  (392,'v2-family-04-case-01','extracted'),(394,'v2-family-04-case-01','extracted')]:
                raw = json.loads(database.execute('SELECT result FROM attempts WHERE id=?',(identifier,)).fetchone()[0])['value']
                digest = sha(canonical(raw))
                if digest != frozen[identifier]: raise ValueError('historical_response_changed')
                client = SimpleNamespace(generate_candidate=lambda *args: {'status':'generated','value':copy.deepcopy(raw)})
                experiment = GroundedExperiment(data,bridge,Path(temporary)/str(identifier),client,'historical-replay')
                prior_calls = bridge.validation_calls
                result = experiment.generate(cases[case_id],'adaptive' if 'pattern' in raw else 'full','pattern' in raw)
                replay.append({'attempt_id':identifier,'status':result['status'],'expected_status':expected,
                               'php_validation_calls':bridge.validation_calls-prior_calls,
                               'response_unchanged':digest==sha(canonical(raw)), 'reason':result.get('reason'), 'diagnostic':result.get('diagnostic')})
        finally:
            database.close()
    after = ledger_snapshot(ledger)
    if before != after: raise ValueError('ledger_changed')
    critical = next(row for row in replay if row['attempt_id']==407)
    files = ['extraction_poc_execute_grounded_v8.py','test_extraction_poc_billing_grounding_v8.py',
             'extraction_poc_rehearse_executor_v8.py','extraction_poc_billing_grounding_v8.py','extraction_poc_execute_grounded_v7.py','extraction_poc_identity_grounding_v7.py','extraction_poc_execute_grounded_v6.py','extraction_poc_technical_grounding_v6.py','extraction_poc_grounding_v5.py','extraction_poc_execute_grounded_v5.py','extraction_poc_local_v4.py',
             'extraction_poc_contract.py','extraction_poc_patterns.py','extraction_poc_bridge.php',
             'phase-13.2-correction-pilot-summary-v4.json','phase-13.2-correction-pilot-results-v4.json.gz']
    success = (len(fixtures)==18 and all(row['exact'] and row['financial_equal'] for row in manual+routes)
               and sum(row['patterns_in_temporary_library']==1 for row in routes if row['route']=='pattern_generation')==6
               and all(row['llm_used'] is False for row in routes if row['route']=='development_reuse')
               and all(row['status']==row['expected_status'] and row['response_unchanged'] for row in replay)
               and critical['status']=='rejected' and critical['php_validation_calls']==0
               and all(any(receipt['complete'] and len(receipt['bindings'])==2 for receipt in row.get('technical_source_checks',[])) for row in manual+routes)
               and all(any(receipt['complete'] and len(receipt['header_bindings'])==5 for receipt in row.get('identity_source_checks',[])) for row in manual+routes)
               and all(any(receipt['complete'] and len(receipt['bindings']) in [5,6] for receipt in row.get('billing_source_checks',[])) for row in manual+routes))
    return {'version':VERSION, 'status':'offline_checks_passed' if success else 'offline_checks_failed',
            'external_calls':0,'credentials_loaded':False,'external_execution_enabled':False,
            'mock_provider_responses_are_manual_fixtures':True,'temporary_patterns_destroyed':True,
            'evaluation_documents_processed':0,'negative_documents_processed':0,
            'architecture_approved':False,'task_13_2_complete':False,'blind_evaluation_claim_allowed':False,
            'ledger_before':before,'ledger_after':after,'ledger_unchanged':True,
            'manual_exact':sum(row['exact'] for row in manual),'manual_financial_equal':sum(row['financial_equal'] for row in manual),
            'executor_routes_exact':sum(row['exact'] for row in routes),'executor_routes_total':len(routes),
            'executor_routes_financial_equal':sum(row['financial_equal'] for row in routes),
            'manual_local_cases':manual,'executor_routes':routes,'historical_replay':replay,
            'critical_failure_blocked_before_php':critical['status']=='rejected' and critical['php_validation_calls']==0,
            'files_sha256':{name:sha((docs/name).read_bytes()) for name in files}}


def main():
    parser=argparse.ArgumentParser(description='Ensaio offline do executor com admissao obrigatoria v8.')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=rehearse(Path(__file__).resolve().parent.parent,args.corpus)
    with args.output.open('x') as stream: stream.write(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ['status','manual_exact','executor_routes_exact','executor_routes_total','critical_failure_blocked_before_php','ledger_unchanged']}))
    return 0 if report['status']=='offline_checks_passed' else 1


if __name__=='__main__': raise SystemExit(main())
