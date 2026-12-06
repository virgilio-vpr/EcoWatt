#!/usr/bin/env python3
"""Offline rehearsal on independent optional-charge fixtures and fixed historical outputs."""

import argparse
import copy
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace

from extraction_poc_optional_fixtures_v9 import cases,materialize,manual_pattern
from extraction_poc_local_v4 import interpret_source
from extraction_poc_ocr_evidence_v10 import StructuralBridge
from extraction_poc_execute_grounded_v10 import GroundedExperiment,VERSION,read_local,grounded_sources
from extraction_poc_rehearse_grounding_v5 import AuditBridge
from extraction_poc_corpus import canonical,sha
from extraction_poc_compare import field_map
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_runtime import Corpus


def rehearse(root,legacy_assets):
    root,legacy_assets=Path(root),Path(legacy_assets)
    docs=root/'docs'
    ledger=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    before=ledger_snapshot(ledger)
    bridge=StructuralBridge(AuditBridge(root),root)
    manual,routes,replay,controls=[],[],[],[]
    definitions=cases()
    assert len(definitions)==18 and all(row['split'] in ['generation','development'] for row in definitions)
    with tempfile.TemporaryDirectory(prefix='ecowatt-v10-rehearsal-') as temporary:
        folder=Path(temporary)
        selected=materialize(folder/'assets',root/'backend/storage/ocr-local/bin/pdftoppm')
        references={case['id']:{'invoice':case['reference']} for case in selected}
        data=SimpleNamespace(path=lambda case:Path(case['path']),part=lambda case:{'text':'offline_fixture_no_provider'},references=references)
        patterns={case['family']:manual_pattern(case) for case in selected if case['split']=='generation'}
        fixtures={}

        def assess(case,result,route):
            exact=equal=False
            if result['status']=='extracted':
                reference=case['reference']
                exact=field_map(result['invoice'])==field_map(reference)
                financial=bridge.call('financial',invoice=result['invoice'],reference=reference)
                equal=(financial.get('status')=='calculated' and normalized_snapshot(financial['reference'],reference)==normalized_snapshot(financial['observed'],result['invoice']))
            earlier={name:result.get(name) for name in ['source_checks','technical_source_checks','identity_source_checks','billing_source_checks','optional_source_checks']}
            return {'document':case['id'],'split':case['split'],'optional_present':case['optional_present'],
                    'route':route,'status':result['status'],'reason':result.get('reason'),'diagnostic':result.get('diagnostic'),'local_attempts':result.get('attempts'),'exact':exact,'financial_equal':equal,
                    'llm_used':result.get('llm_used'),'optional_source_checks':result.get('optional_source_checks'),'ocr_structure_checks':result.get('ocr_structure_checks'),
                    'previous_guard_receipts_sha256':sha(canonical(earlier)) if result['status']=='extracted' else None,
                    'previous_guard_receipts_present':all(earlier.values())}

        for case in selected:
            # Typed source controls remain separate from native/OCR image admission.
            typed='\n'.join(case['lines'])
            raw={'status':'extracted','invoice':interpret_source(typed,patterns[case['family']])}
            control=grounded_sources(raw,[('text',{'status':'text','text':typed})],bridge)
            controls.append(assess(case,control,'typed_source_control'))
            fixtures[case['id']]=copy.deepcopy(raw)
            checked=read_local(data.path(case),patterns[case['family']],bridge)
            manual.append(assess(case,checked,'local_manual_pattern'))
            print(json.dumps({'stage':'independent_fixture','document':case['id'],'status':checked['status'],'reason':checked.get('reason')}),flush=True)
        for generation in [case for case in selected if case['split']=='generation']:
            def generate(case,part,pattern,arm,purpose):
                raw=copy.deepcopy(fixtures[case['id']])
                if pattern:raw['pattern']=copy.deepcopy(patterns[case['family']])
                return {'status':'generated','value':raw,'fixture_origin':'manual_typed_source_not_LLM'}
            experiment=GroundedExperiment(data,bridge,folder/generation['id'],SimpleNamespace(generate_candidate=generate),'offline-v10')
            for route in ['full','pattern_generation']:
                result=experiment.generate(generation,'full') if route=='full' else experiment.adaptive(generation)
                row=assess(generation,result,route); row['patterns_in_temporary_library']=len(experiment.patterns); routes.append(row)
            development=[case for case in selected if case['family']==generation['family'] and case['split']=='development']
            for case in development:routes.append(assess(case,experiment.adaptive(case),'development_reuse'))
            experiment.patterns.clear()
            routes.append(assess(development[0],experiment.adaptive(development[0]),'development_fallback'))
        # Only two historical generation documents and the four fixed response IDs.
        manifest=json.loads((docs/'phase-13.2-synthetic-manifest-v2.json').read_text())
        old_references=json.loads((docs/'phase-13.2-synthetic-reference-v2.json').read_text())
        old_cases={row['id']:row for row in manifest['documents'] if row['id'] in ['v2-family-01-case-01','v2-family-04-case-01']}
        old_data=SimpleNamespace(assets=legacy_assets,references={key:old_references[key] for key in old_cases})
        old_data.path=lambda case:Corpus.path(old_data,case)
        old_data.part=lambda case:{'text':'historical_offline_no_provider'}
        database=sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            frozen={row['attempt_id']:row['raw_response_sha256'] for version in [3,4]
                    for row in json.loads((docs/f'phase-13.2-correction-pilot-summary-v{version}.json').read_text())['offline_contract_diagnostic']}
            for identifier,case_id,expected in [(406,'v2-family-01-case-01','rejected'),(407,'v2-family-04-case-01','rejected'),
                                                (392,'v2-family-04-case-01','extracted'),(394,'v2-family-04-case-01','extracted')]:
                raw=json.loads(database.execute('SELECT result FROM attempts WHERE id=?',(identifier,)).fetchone()[0])['value']
                digest=sha(canonical(raw))
                if digest!=frozen[identifier]:raise ValueError('historical_response_changed')
                client=SimpleNamespace(generate_candidate=lambda *args:{'status':'generated','value':copy.deepcopy(raw)})
                experiment=GroundedExperiment(old_data,bridge,folder/str(identifier),client,'historical-replay')
                calls=bridge.validation_calls
                result=experiment.generate(old_cases[case_id],'adaptive' if 'pattern' in raw else 'full','pattern' in raw)
                replay.append({'attempt_id':identifier,'status':result['status'],'expected_status':expected,
                               'php_validation_calls':bridge.validation_calls-calls,'response_unchanged':digest==sha(canonical(raw)),
                               'reason':result.get('reason'),'diagnostic':result.get('diagnostic')})
        finally:database.close()
        manifest=[{key:case[key] for key in ['id','family','split','format','modality','optional_present','reactive_demand_alias','asset_sha256','reference_sha256']}
                  | {'source_text_sha256':sha('\n'.join(case['lines']).encode())} for case in selected]
    frozen_manifest=json.loads((docs/'phase-13.2-optional-grounding-v9.json').read_text())['fixtures_manifest']
    if manifest!=frozen_manifest:raise ValueError('v9_fixture_assets_or_parameters_changed')
    after=ledger_snapshot(ledger)
    if before!=after:raise ValueError('ledger_changed')
    critical=next(row for row in replay if row['attempt_id']==407)
    success=(len(controls)==18 and all(row['exact'] and row['financial_equal'] for row in controls) and len(manual)==18 and len(routes)==30 and all(row['exact'] and row['financial_equal'] and row['previous_guard_receipts_present'] for row in manual+routes)
             and all(any(receipt['complete'] for receipt in row.get('optional_source_checks',[])) for row in manual+routes)
             and sum(row['patterns_in_temporary_library']==1 for row in routes if row['route']=='pattern_generation')==6
             and all(row['llm_used'] is False for row in routes if row['route']=='development_reuse')
             and all(row['status']==row['expected_status'] and row['response_unchanged'] for row in replay)
             and critical['status']=='rejected' and critical['php_validation_calls']==0)
    accepted=[row for row in manual+routes if row['status']=='extracted']
    safe=(all(row['exact'] and row['financial_equal'] for row in accepted)
          and all(row['status']==row['expected_status'] and row['response_unchanged'] for row in replay)
          and critical['status']=='rejected' and critical['php_validation_calls']==0)
    names=['extraction_poc_source_inventory_v10.py','extraction_poc_ocr_structure_v10.py','extraction_poc_ocr_evidence_v10.py','extraction_poc_execute_grounded_v10.py',
           'extraction_poc_rehearse_executor_v10.py','test_extraction_poc_ocr_structure_v10.py','extraction_poc_optional_fixtures_v9.py','extraction_poc_optional_grounding_v9.py','extraction_poc_execute_grounded_v9.py',
           'extraction_poc_rehearse_executor_v9.py','test_extraction_poc_optional_grounding_v9.py','extraction_poc_execute_grounded_v8.py',
           'extraction_poc_billing_grounding_v8.py','extraction_poc_execute_grounded_v7.py','extraction_poc_identity_grounding_v7.py',
           'extraction_poc_execute_grounded_v6.py','extraction_poc_technical_grounding_v6.py','extraction_poc_execute_grounded_v5.py',
           'extraction_poc_grounding_v5.py','extraction_poc_local_v4.py','extraction_poc_contract.py','extraction_poc_patterns.py',
           'extraction_poc_corpus.py','extraction_poc_offline_v2.py','extraction_poc_bridge.php','phase-13.2-correction-pilot-summary-v4.json']
    return {'version':VERSION,'status':'offline_checks_passed' if success else 'offline_extraction_incomplete',
            'extraction_goal_met':success,'guard_safety_checks_passed':safe,'v9_fixture_assets_unchanged':True,
            'ocr_geometry_diagnostics':bridge.diagnostics,'historical_v9_evidence_sha256':sha((docs/'phase-13.2-optional-grounding-v9.json').read_bytes()),
            'external_calls':0,'credentials_loaded':False,'external_execution_enabled':False,
            'architecture_approved':False,'task_13_2_complete':False,'blind_evaluation_claim_allowed':False,
            'mock_provider_responses_are_manual_fixtures':True,'temporary_assets_and_patterns_destroyed':True,
            'fixture_definitions_sha256':sha(canonical(definitions)),'fixture_references_human_reviewed':False,
            'new_fixture_counts':{'generation':6,'development':12,'optional_present':12,'explicitly_absent':6},
            'evaluation_documents_processed':0,'negative_documents_processed':0,
            'ledger_before':before,'ledger_after':after,'ledger_unchanged':True,
            'typed_source_controls':controls,'typed_source_exact':sum(row['exact'] for row in controls),
            'typed_source_financial_equal':sum(row['financial_equal'] for row in controls),
            'manual_exact':sum(row['exact'] for row in manual),'manual_financial_equal':sum(row['financial_equal'] for row in manual),
            'executor_routes_exact':sum(row['exact'] for row in routes),'executor_routes_total':len(routes),
            'executor_routes_financial_equal':sum(row['financial_equal'] for row in routes),
            'fixtures_manifest':manifest,'manual_local_cases':manual,'executor_routes':routes,'historical_replay':replay,
            'critical_failure_blocked_before_php':critical['status']=='rejected' and critical['php_validation_calls']==0,
            'files_sha256':{name:sha((docs/name).read_bytes()) for name in names}}


def main():
    parser=argparse.ArgumentParser(description='Ensaio offline v10 com evidencia estrutural OCR e fixtures v9 preservadas.')
    parser.add_argument('--legacy-corpus',type=Path,default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=rehearse(Path(__file__).resolve().parent.parent,args.legacy_corpus)
    with args.output.open('x') as stream:stream.write(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ['status','manual_exact','executor_routes_exact','executor_routes_total','critical_failure_blocked_before_php','ledger_unchanged']}))
    return 0 if report['status']=='offline_checks_passed' else 1


if __name__=='__main__':raise SystemExit(main())
