"""Protected diagnostic matrix; actual execution requires a new finite user authorization."""
import argparse
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import signal
import time
from extraction_poc_matrix_v27 import reading_contract,validate_reading,reading_score,digest
from extraction_poc_internal_component_v26 import prepare,resolve
from extraction_poc_component_contract_v25 import validate,score
from extraction_poc_comparative_gate_v22 import schema_check,reserve
from extraction_poc_comparative_packet_v23 import classification_input,payload
from extraction_poc_live_v2 import history_digest
from extraction_poc_finite_ledger_v29 import FiniteLedger,execution_gate,plan_id
from extraction_poc_diagnostic_transport_v29 import ProtectedTransport,RestProvider
from extraction_poc_completion_budget_v28 import approved_caps
from extraction_poc_resources_v2 import ResourceInterval

FILES=['docs/extraction_poc_finite_ledger_v29.py','docs/extraction_poc_diagnostic_transport_v29.py',
       'docs/extraction_poc_diagnostic_v29.py','docs/test_extraction_poc_finite_diagnostic_v29.py',
       'docs/test_extraction_poc_protected_matrix_v29.py','docs/extraction_poc_matrix_v27.py',
       'docs/extraction_poc_component_contract_v25.py','docs/extraction_poc_internal_component_v26.py',
       'docs/extraction_poc_comparative_gate_v22.py','docs/extraction_poc_comparative_review_v24.py',
       'docs/extraction_poc_comparative_packet_v23.py','docs/extraction_poc_comparative_v21.py',
       'docs/phase-13.2-comparative-sources-v21.json','docs/phase-13.2-comparative-visual-transcription-v24.json',
       'docs/phase-13.2-comparative-reference-candidate-v23.json',
       'docs/phase-13.2-internal-component-reference-candidate-v26.json',
       'docs/phase-13.2-completion-cap-authorization-v28.json',
       'backend/app/Invoices/Readers/EnelInvoiceReader.php']

def build_plan(root):
    root=Path(root);_,packet,_=prepare(root);cells=[]
    for i,doc in enumerate(packet['documents']):
        cells.extend(doc['id']+':'+arm for arm in (['A','B','C','D'] if i%2==0 else ['B','A','D','C']))
    return {'version':'13.2-finite-diagnostic-plan-v29','max_new_requests':33,'matrix_cells':cells,
            'operations':['metadata']+[c+suffix for c in cells for suffix in [':count',':generate']],
            'approved_caps':approved_caps(root),'model':'gemini-3.5-flash-lite','free_tier_only':True,'synthetic_only':True,
            'retry_authorized':False,'comparison_authorized':False,'max_input':12000,'max_output_including_thinking':4000,
            'max_http_seconds':25,'max_cell_seconds':90,'new_api_equivalent_reservation_usd':'0.2176',
            'new_local_equivalent_reservation_usd':'0.10','files_sha256':{p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in sorted(set(FILES+['docs/gemini_synthetic_probe.py','docs/phase-13.2-comparative-contracts-v21.json','docs/phase-13.2-comparative-contracts-v23.json']+[str(p.relative_to(root)) for p in (root/'docs').glob('extraction_poc_*.py')]))}}

def raw_field_score(expected,observed):
    from collections import Counter
    fields=['item_type','nature','slot','observed_component','component_evidence_ids']
    counts=Counter(row['evidence_id'] for row in observed)
    actual={row['evidence_id']:row for row in observed if counts[row['evidence_id']]==1}
    return {'expected_targets':len(expected),'expected_fields':len(expected)*len(fields),
            'correct_by_field':{field:sum(row['evidence_id'] in actual and actual[row['evidence_id']][field]==row[field] for row in expected) for field in fields},
            'stage':'before_source_admission','invoice_admitted':False}


def validate_assets(root,assets):
    _,packet,_=prepare(root);assets=Path(assets)
    for doc in packet['documents']:
        path=assets/(doc['id']+'.pdf')
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=doc['asset_sha256']:
            raise ValueError('diagnostic_asset_missing_or_changed_before_credentials')
    return len(packet['documents'])


def run(root,assets,journal,transport):
    if not isinstance(transport,ProtectedTransport):raise ValueError('protected_transport_required')
    root=Path(root);assets=Path(assets);journal=Path(journal)
    book=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    before=history_digest(transport.ledger.db,568)
    if before!=transport.ledger.historical:raise ValueError('historical_ledger_changed')
    contract,reference,_=prepare(root);contract['reading']=reading_contract()
    visual={d['id']:d for d in json.loads((root/'docs/phase-13.2-comparative-visual-transcription-v24.json').read_text())['documents']}
    sources={d['document']['id']:d for d in json.loads((root/'docs/phase-13.2-comparative-sources-v21.json').read_text())['documents']}
    matrix=[]
    for i,doc in enumerate(reference['documents']):
        for arm in (['A','B','C','D'] if i%2==0 else ['B','A','D','C']):
            task='reading' if arm in ['A','B'] else 'classification'
            matrix.append({'id':doc['id']+':'+arm,'document':doc['id'],'arm':arm,'task':task,'thinking':'HIGH' if arm=='D' else 'MINIMAL'})
    docs={d['id']:d for d in reference['documents']};records=[];outcomes=[];stop=None;chain='0'*64;calls=0;finished=False
    # Exclusive create: failure/completion consumes this local simulation journal; no resume.
    with open(journal,'x',opener=lambda path,flags: os.open(path,flags,0o600)) as stream:
        def event(kind,**fields):
            nonlocal chain
            record={'event':kind,'previous_sha256':chain,**fields};chain=digest(record)
            stream.write(json.dumps({**record,'sha256':chain},ensure_ascii=False)+'\n');stream.flush()
        def call(operation,cell,request):
            nonlocal calls
            if calls>=33:raise ValueError('finite_call_limit')
            calls+=1;identity=digest(request);event('call_started',number=calls,operation=operation,cell=cell.get('id'),request_sha256=identity)
            started=time.monotonic_ns();reply=transport(operation,cell,request)
            if digest(request)!=identity:raise ValueError('request_mutated_during_transport')
            record={'number':calls,'operation':operation,'cell':cell.get('id'),'wall_ms':(time.monotonic_ns()-started)//1000000,'reply':copy.deepcopy(reply)}
            records.append(record);event('call_finished',**record)
            if reply.get('http_status')!=200:raise ValueError('provider_http_failure_no_retry')
            if reply.get('normalization_error'):raise ValueError('provider_response_normalization_failed')
            return reply
        event('run_started',mock_only=transport.ledger.fixture,ledger_sha256=before)
        try:
            if call('metadata',{},{}).get('available') is not True:raise ValueError('model_unavailable')
            for cell in matrix:
                doc=docs[cell['document']]
                if cell['arm']=='A':
                    path=assets/(doc['id']+'.pdf');data=path.read_bytes()
                    if hashlib.sha256(data).hexdigest()!=doc['asset_sha256']:raise ValueError('pdf_changed')
                    part={'inlineData':{'mimeType':'application/pdf','data':base64.b64encode(data).decode()}}
                elif cell['arm']=='B':
                    raw=sources[doc['id']]['sources'];source=raw[0] if raw[0]['text'].strip() else raw[1]
                    from extraction_poc_comparative_v21 import verify_source
                    verify_source(source);part={'text':source['text']}
                else:part=classification_input(doc)
                request=payload(part,cell['task'],cell['thinking'],contract)
                count=call('count',cell,request)
                n=count.get('input_tokens')
                if type(n) is not int or not 0<n<=12000:raise ValueError('input_tokens_outside_bound')
                reply=call('generate',cell,request)
                if reply.get('finish_reason')!='STOP':raise ValueError('completion_truncated_or_failed')
                usage=reply.get('usage',{})
                for key in ['input_tokens','output_tokens']:
                    if type(usage.get(key)) is not int or usage[key]<0:raise ValueError('usage_missing_or_invalid')
                thought=usage.get('thinking_tokens');bound=usage.get('output_including_thinking_bound')
                if type(thought) is int and thought>=0:
                    output_bound=max(usage['output_tokens']+thought,bound if type(bound) is int else 0)
                elif thought is None and type(bound) is int and bound>=usage['output_tokens']:
                    output_bound=bound
                else:raise ValueError('usage_missing_or_invalid')
                if usage['input_tokens']>12000 or output_bound>4000:raise ValueError('usage_token_limit')
                value=reply['value']
                if cell['task']=='reading':
                    validate_reading(value,contract['reading']);scored=reading_score(doc['id'],visual[doc['id']],value)
                else:
                    schema_check(value,contract['classification']['schema'])
                    raw_fields=raw_field_score(doc['expected_classification'],value['rows'])
                    try:
                        validate(value,doc['source'],contract)
                        scored=score(doc['expected_classification'],value['rows'])
                        scored['domain_resolved']=sum(resolve(row,doc['source'],root)['status']=='resolved' for row in value['rows'])
                    except ValueError as error:
                        if str(error) not in ['source_role_conflict','component_observation_conflict','unknown_evidence_id','duplicate_classification_id']:
                            raise
                        scored=score(doc['expected_classification'],value['rows'],valid=False)
                        scored.update(domain_resolved=0,rejection_reason=str(error))
                    scored['raw_fields_before_admission']=raw_fields
                outcomes.append({'cell':cell, 'score':scored,'usage':usage,'invoice_admitted':False})
                event('cell_scored',cell=cell['id'],score=scored)
                exact=scored['all_exact'] if cell['task']=='reading' else scored['all_observations_exact']
                if not exact:event('content_rejected',cell=cell['id'],invoice_admitted=False)
            finished=True
        except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
            stop=str(error);event('run_stopped',reason=stop)
        finally:
            after=history_digest(transport.ledger.db,568)
            if after!=before:raise ValueError('real_ledger_changed')
            event('run_consumed',completed=finished and stop is None,requests=calls)
    return {'version':'13.2-protected-diagnostic-v29','status':'stopped' if stop else ('completed' if all(o['score'].get('all_exact',o['score'].get('all_observations_exact',False)) for o in outcomes) else 'completed_with_rejections'),'stop_reason':stop,
            'requests':calls,'mock_requests':calls if transport.ledger.fixture else 0,'approved_caps':approved_caps(root),'scored_cells':len(outcomes),'completed_cells':sum(bool(o['score'].get('all_exact',o['score'].get('all_observations_exact',False))) for o in outcomes),'outcomes':outcomes,'attempts':records,
            'historical_rows_sha256_before':before,'historical_rows_sha256_after':after,'journal_final_sha256':chain,
            'budget':reserve(),'external_calls':0 if transport.ledger.fixture else calls,'credentials_loaded':not transport.ledger.fixture,'ready':False,
            'location_provenance_verified':False,'provider_accuracy_measured':False,'exploratory_provider_requests_sent':0 if transport.ledger.fixture else calls,
            'limitations':['This diagnostic is exploratory, not independent evaluation or full-invoice admission.',
                           'Reading scope is billing cells/labels, total and DMCR, not the entire invoice.',
                           'Locations are declared but not geometrically verified; no financial admission or architecture approval.']}


def main():
    parser=argparse.ArgumentParser(description='Diagnóstico finito; dry-run não carrega chave nem altera ledger.')
    parser.add_argument('--execute',action='store_true');parser.add_argument('--assets',type=Path,default=Path('/tmp/ecowatt-v22/assets'))
    parser.add_argument('--env-file',type=Path);parser.add_argument('--output',type=Path,default=Path('/tmp/ecowatt-diagnostic-v29'))
    args=parser.parse_args();root=Path(__file__).resolve().parent.parent;ledger=None;resource_usage=None
    try:
        plan=build_plan(root)
        if not args.execute:
            print(json.dumps({'status':'finite_candidate_prepared_execution_authorization_pending','plan_sha256':plan_id(plan),'external_calls':0,'credentials_loaded':False}));return 0
        execution_gate(root,plan)
        frozen=json.loads((root/'docs/phase-13.2-diagnostic-plan-v29.json').read_text())
        if frozen!=plan:raise ValueError('frozen_diagnostic_code_or_inputs_changed')
        validate_assets(root,args.assets)
        args.output.mkdir(mode=0o700,exist_ok=False)
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368));resource.setrlimit(resource.RLIMIT_CPU,(1500,1500))
        def deadline(*a):raise TimeoutError('diagnostic_absolute_wall_deadline')
        signal.signal(signal.SIGALRM,deadline);signal.alarm(1800)
        resources=ResourceInterval()
        try:
            ledger=FiniteLedger(root,root/'backend/storage/app/private/phase-13.2/usage.sqlite',plan)
            provider=RestProvider(root,plan,args.env_file or root/'.env')
            report=run(root,args.assets,args.output/'journal.jsonl',ProtectedTransport(ledger,provider))
        finally:
            resource_usage=resources.stop();signal.alarm(0)
        report['local_resource_usage']=resource_usage
        with (args.output/'result.json').open('x') as stream:json.dump(report,stream,ensure_ascii=False,indent=2)
        print(json.dumps({'status':report['status'],'requests':report['requests'],'external_calls':report['external_calls']}));return 0
    except (ValueError,OSError,KeyError,TypeError) as error:
        print(json.dumps({'status':'blocked_or_stopped','reason':str(error),'credentials_exposed':False}));return 1
    finally:
        if ledger:
            ledger.consume();ledger.close()

if __name__=='__main__':raise SystemExit(main())
