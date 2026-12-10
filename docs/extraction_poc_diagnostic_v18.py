"""One-use v17-authorized diagnostic with separately persisted invoice/pattern stages."""

import argparse
import copy
from decimal import Decimal
import json
import sqlite3
from pathlib import Path
import time
from types import SimpleNamespace

from extraction_poc_corpus import canonical, sha
from extraction_poc_runtime import Corpus, StopRun, strict_json
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_release_gate_v17 import prerequisites
from extraction_poc_protocol_v17 import StagedClient, account_stages
from extraction_poc_transaction_v18 import ProtocolLedger, BoundTransport, DiagnosticClient
from extraction_poc_execute_offline_v16 import OfflineExperiment
from extraction_poc_measure_v16 import measured
from extraction_poc_structured_v16 import expand_pattern, request_payload, pattern_payload
from extraction_poc_resources_v2 import ResourceInterval
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge
from extraction_poc_document_cache_v11 import DocumentSources
from extraction_poc_live_v2 import history_digest

PLAN='phase-13.2-external-protocol-proposal-v17.json'
AUTH='phase-13.2-protocol-authorization-v17.json'
RELEASE='phase-13.2-diagnostic-release-v18.json'
RUNTIME_FILES=['extraction_poc_transaction_v18.py','extraction_poc_diagnostic_v18.py','extraction_poc_rehearse_v18.py','test_extraction_poc_transaction_v18.py']


class DiagnosticExperiment(OfflineExperiment):
    def adaptive(self,case):
        if case['split']=='generation':
            return self.generate(case,'adaptive',False)
        return super().adaptive(case)


def save(path,value):
    path=Path(path);temporary=path.with_name(path.name+'.writing')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n');temporary.replace(path)


def prepare(root,assets):
    root=Path(root);docs=root/'docs';plan=strict_json((docs/PLAN).read_text())
    if not (docs/AUTH).is_file():raise StopRun('specific_v17_authorization_required_before_credentials')
    auth=strict_json((docs/AUTH).read_text())
    if any(sha((root/name).read_bytes())!=value for name,value in plan['candidate_files_sha256'].items()):
        raise StopRun('frozen_v17_candidate_or_historical_dependency_changed')
    runtime={'docs/'+name:sha((docs/name).read_bytes()) for name in RUNTIME_FILES+[AUTH]}
    release={'version':'13.2-diagnostic-release-v18','plan_sha256':sha(canonical(plan)),
             'files_sha256':plan['candidate_files_sha256'],'runtime_files_sha256':runtime,
             'approved_caps':plan['proposed_caps'],'diagnostic_documents':plan['diagnostic']['documents']}
    release['code_and_inputs_sha256']=sha(canonical(release))
    snapshot=ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite')
    prerequisites(plan,auth,release,snapshot,'diagnostic')
    manifest=strict_json((docs/'phase-13.2-final-manifest-v11-r2.json').read_text())
    registered={row['id']:row for row in manifest['documents']}
    selected={row['id']:row for row in plan['diagnostic']['documents']}
    if len(selected)!=4 or any(registered.get(k)!=v for k,v in selected.items()):
        raise StopRun('diagnostic_scope_changed')
    references=strict_json((docs/'phase-13.2-final-reference-v11-r2.json').read_text())
    refs={key:references[key] for key in selected}
    review=strict_json((docs/'phase-13.2-final-reference-review-v11.json').read_text())
    if (review.get('reviewed_by')!='user' or review.get('all_fields_reviewed') is not True
            or review.get('reference_file_sha256')!=sha((docs/'phase-13.2-final-reference-v11-r2.json').read_bytes())):
        raise StopRun('existing_gen_dev_human_review_invalid')
    data=SimpleNamespace(documents=selected,assets=Path(assets))
    data.path=lambda row:Corpus.path(data,row);data.part=lambda row:Corpus.part(data,row)
    for key,row in selected.items():
        if row['split'] not in ['generation','development'] or sha(canonical(refs[key]))!=row['reference_sha256']:
            raise StopRun('diagnostic_reference_or_split_changed')
        data.path(row)
    return plan,release,data,refs


def exact(row,local=False):
    return (not row.get('fatal_stop') and row.get('accepted') is True
            and row['scoring'].get('exact_match') is True and not row['scoring'].get('critical_silent_error')
            and (row.get('financial') or {}).get('all_outputs_equal_by_identity') is True
            and (not local or row['result'].get('llm_used') is False))


def combine(first,second):
    result=copy.deepcopy(first)
    for key in ['cpu_seconds','sampled_rss_gib_hours','estimated_local_equivalent_usd']:
        result[key]=str(Decimal(first[key])+Decimal(second[key]))
    result['sampled_tree_peak_rss_kib']=max(first['sampled_tree_peak_rss_kib'],second['sampled_tree_peak_rss_kib'])
    result['samples']=first['samples']+second['samples']
    result['maximum_sample_gap_seconds']=str(max(Decimal(first['maximum_sample_gap_seconds']),Decimal(second['maximum_sample_gap_seconds'])))
    result['stage_intervals_non_overlapping']=True
    return result


def run_diagnostic(experiment,data,refs,ledger,runtime,rows,shared):
    generations=[row for row in data.documents.values() if row['split']=='generation']
    developments=[row for row in data.documents.values() if row['split']=='development']
    deadlines={}
    def budget():
        amount=Decimal(shared['estimated_local_equivalent_usd'])+sum((Decimal(r['resources']['estimated_local_equivalent_usd']) for r in rows),Decimal(0))
        if amount>Decimal('0.10'):raise StopRun('diagnostic_local_budget_exhausted')
    for case in generations:
        deadlines[case['id']]=time.monotonic()+90
        row=measured(experiment,case,'adaptive',refs[case['id']]);rows.append(row)
        save(runtime/'results.json',rows);save(runtime/('invoice-'+case['id']+'.json'),row)
        print(json.dumps({'stage':'invoice','document':case['id'],'status':row['result']['status'],'exact':row['scoring'].get('exact_match')}),flush=True)
        budget()
        if not exact(row):raise StopRun('diagnostic_invoice_not_exact_or_financially_equal')
        ledger.admitted_invoice(case,row['result'])
    for case in generations:
        row=next(r for r in rows if r['document_id']==case['id'])
        bridge=experiment.bridge;delegate=bridge.delegate;delegate.calls.clear();delegate.observations.clear();bridge.cache.clear()
        experiment.bridge=DocumentSources(bridge);delegate.deadline=deadlines[case['id']];experiment.client.deadline=delegate.deadline
        started=time.perf_counter();resources=ResourceInterval();response=None;error=None
        try:
            if time.monotonic()>=delegate.deadline:raise StopRun('generation_absolute_deadline_before_pattern')
            response=copy.deepcopy(experiment.client.generate_pattern(case,data.part(case),'adaptive',ledger.run+'/adaptive/'+case['id']+'/pattern'))
            save(runtime/('pattern-'+case['id']+'.json'),response)
            proposal=expand_pattern(response.pop('value',None))
            if proposal is None:raise StopRun('diagnostic_pattern_proposal_rejected')
            key=experiment.admit_pattern(case,proposal,row['result'])
            if time.monotonic()>delegate.deadline:raise StopRun('generation_absolute_deadline_after_pattern')
            ledger.admitted_pattern(case,experiment.patterns[key])
            row['result']['generation'].update(pattern_generation=response,pattern_status='experimental_guarded_roundtrip_verified')
        except (StopRun,ValueError,TypeError,KeyError,ArithmeticError) as caught:
            error=str(caught);row['result']['generation']['pattern_status']='rejected_untrusted_pattern'
            if response is not None:row['result']['generation']['pattern_generation']=response
        finally:
            usage=resources.stop();pattern_ms=round((time.perf_counter()-started)*1000,3)
            row['stage_resources']={'invoice':copy.deepcopy(row['resources']),'pattern':usage}
            row['resources']=combine(row['resources'],usage)
            row['pattern_wall_ms']=pattern_ms;row['wall_ms']+=pattern_ms
            row['diagnostic_absolute_wall_ms']=round((time.monotonic()-(deadlines[case['id']]-90))*1000,3)
            experiment.bridge=bridge;delegate.deadline=None;experiment.client.deadline=None
            save(runtime/'results.json',rows)
        print(json.dumps({'stage':'pattern','document':case['id'],'status':row['result']['generation']['pattern_status']}),flush=True)
        budget()
        if error:raise StopRun('diagnostic_pattern_failed:'+error)
    for case in developments:
        row=measured(experiment,case,'adaptive',refs[case['id']]);rows.append(row)
        save(runtime/'results.json',rows)
        print(json.dumps({'stage':'development','document':case['id'],'status':row['result']['status'],'local':row['result'].get('llm_used') is False}),flush=True)
        budget()
        if not exact(row,local=True):raise StopRun('diagnostic_development_not_exact_local_reuse')
    accounting=account_stages(rows,ledger.attempts(),ledger.run,'diagnostic')
    return accounting


def main():
    parser=argparse.ArgumentParser(description='Diagnostico unico do protocolo v17 aprovado; comparacao final condicionada.')
    parser.add_argument('--execute',action='store_true');parser.add_argument('--write-release',action='store_true')
    parser.add_argument('--phase',choices=['diagnostic','comparison'],default='diagnostic')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-diagnostic-v18-assets'))
    parser.add_argument('--runtime',type=Path,default=Path('/tmp/ecowatt-13.2-diagnostic-v18'))
    parser.add_argument('--env-file',type=Path)
    args=parser.parse_args();root=Path(__file__).resolve().parent.parent
    ledger=None;rows=[];shared=None;accounting=None;stop=None;started=False;interval=None
    try:
        if args.phase=='comparison':raise StopRun('fresh_comparison_packet_human_review_and_cumulative_local_audit_required')
        plan,release,data,refs=prepare(root,args.corpus)
        if args.write_release:
            with (root/'docs'/RELEASE).open('x') as stream:stream.write(json.dumps(release,ensure_ascii=False,indent=2)+'\n')
        if not args.execute:
            print(json.dumps({'status':'diagnostic_prerequisites_ready','external_calls':0,'credentials_loaded':False}));return 0
        if strict_json((root/'docs'/RELEASE).read_text())!=release:raise StopRun('runtime_release_changed')
        env=args.env_file or root/'.env'
        if not env.is_file():raise StopRun('explicit_private_credential_file_missing')
        args.runtime.mkdir(mode=0o700,exist_ok=False);save(args.runtime/'identity.json',release)
        # Recheck all real inputs immediately before claiming the one-use phase.
        if prepare(root,args.corpus)[1]!=release:raise StopRun('inputs_changed_before_phase_claim')
        ledger=ProtocolLedger(root/'backend/storage/app/private/phase-13.2/usage.sqlite',plan,release['code_and_inputs_sha256'],list(data.documents.values()))
        started=True
        raw=DiagnosticClient(ledger,env,True);transport=BoundTransport(raw)
        interval=ResourceInterval();preflight=raw.preflight(ledger.run);save(args.runtime/'preflight.json',preflight)
        print(json.dumps({'stage':'metadata','status':preflight.get('status')}),flush=True)
        if preflight.get('status')!='available':raise StopRun('diagnostic_model_preflight_failed')
        counts={}
        for case in data.documents.values():
            part=data.part(case);payload={'contents':[{'parts':[part]}]}
            counted=transport.call('shared_context:'+case['id']+':count:'+sha(canonical(payload)),'shared_context','countTokens',payload)
            if counted.get('status')!='counted':raise StopRun('diagnostic_count_failed')
            request_payload(part,counted['document_tokens'])
            if case['split']=='generation':pattern_payload(part,counted['document_tokens'])
            counts[case['asset_sha256']]={**counted,'part_sha256':sha(canonical(part))}
            print(json.dumps({'stage':'count','document':case['id'],'tokens':counted['document_tokens']}),flush=True)
        shared=interval.stop();save(args.runtime/'shared.json',shared)
        if Decimal(shared['estimated_local_equivalent_usd'])>Decimal('0.10'):raise StopRun('diagnostic_local_budget_exhausted')
        client=StagedClient(transport.call,counts)
        experiment=DiagnosticExperiment(data,BoundedStructuralBridge(CountedBridge(root),root),args.runtime,client,ledger.run)
        accounting=run_diagnostic(experiment,data,refs,ledger,args.runtime,rows,shared)
    except (StopRun,OSError,ValueError,KeyError,TypeError,ArithmeticError,sqlite3.Error,KeyboardInterrupt) as caught:
        stop=str(caught) or type(caught).__name__
        print(json.dumps({'status':'blocked_or_stopped','reason':stop,'phase_claimed':started}),flush=True)
    finally:
        if ledger is not None:
            if shared is None and interval is not None:shared=interval.stop()
            attempts=ledger.attempts();preserved=history_digest(ledger.db,plan['ledger_initial']['attempts'])==plan['initial_rows_sha256']
            ledger.db.close()
            summary={'version':'13.2-diagnostic-v18','status':'interrupted' if stop else 'diagnostic_completed','stop_reason':stop,
                     'diagnostic_passed':bool(not stop and len(rows)==4 and accounting and accounting['status']=='verified'),
                     'authorization_consumed':True,'historical_rows_preserved':preserved,'shared_resources':shared,
                     'stage_accounting':accounting,'attempts':attempts,'rows':rows,
                     'ledger_after':ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite'),
                     'architecture_approved':False,'task_13_2_complete':False,'comparison_started':False}
            save(args.runtime/'summary.json',summary)
    return 1 if stop else 0


if __name__=='__main__':raise SystemExit(main())
