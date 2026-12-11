"""Fresh, separately authorized finite measurement of the frozen integer v19 wire."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import Corpus,StopRun,strict_json
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_execute_offline_v19 import OfflineExperiment
from extraction_poc_scaled_v19 import request_payload,pattern_payload
from extraction_poc_scaled_transport_v20 import ProtocolLedger,BoundTransport,DiagnosticClient,StagedClient
from extraction_poc_diagnostic_v18 import save,run_diagnostic,exact
from extraction_poc_resources_v2 import ResourceInterval
from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_live_v2 import history_digest

PLAN='phase-13.2-scaled-pilot-proposal-v20.json'
AUTH='phase-13.2-scaled-pilot-authorization-v20.json'
RELEASE='phase-13.2-scaled-pilot-release-v20.json'
RUNTIME_FILES=['extraction_poc_scaled_transport_v20.py','extraction_poc_scaled_pilot_v20.py',
               'extraction_poc_scaled_rehearse_v20.py','test_extraction_poc_scaled_pilot_v20.py']


class DiagnosticExperiment(OfflineExperiment):
    def adaptive(self,case):
        if case['split']=='generation':return self.generate(case,'adaptive',False)
        return super().adaptive(case)


def prepare(root,assets):
    root=Path(root);docs=root/'docs'
    if not (docs/AUTH).is_file():raise StopRun('fresh_scaled_pilot_authorization_required_before_credentials')
    plan=strict_json((docs/PLAN).read_text());auth=strict_json((docs/AUTH).read_text())
    if (auth.get('authorized_by')!='user' or not auth.get('user_message')
            or auth.get('plan_sha256')!=sha(canonical(plan)) or auth.get('approved_caps')!={'provider':755,'arm':389,'global':755}
            or auth.get('free_tier_confirmed') is not True or auth.get('paid_service_authorized') is not False
            or auth.get('real_documents_authorized') is not False or auth.get('retry_authorized') is not False
            or auth.get('comparison_authorized') is not False):raise StopRun('fresh_scaled_pilot_authorization_invalid')
    if (plan['max_new_requests']!=11 or plan['proposed_caps']!=auth['approved_caps']
            or plan['retry_enabled'] is not False or plan['resume_authorized'] is not False
            or plan['budget_usd']!={'global':'20.00','api':'15.00','local':'3.00','fees':'2.00'}):
        raise StopRun('scaled_trial_limits_changed')
    if any(sha((root/name).read_bytes())!=value for name,value in plan['candidate_files_sha256'].items()):
        raise StopRun('scaled_candidate_or_frozen_history_changed')
    runtime={'docs/'+name:sha((docs/name).read_bytes()) for name in RUNTIME_FILES+[PLAN,AUTH]}
    if any(runtime.get(name)!=value for name,value in plan['runtime_files_sha256'].items()):
        raise StopRun('reviewed_runtime_changed')
    release={'version':'13.2-scaled-pilot-release-v20','plan_sha256':sha(canonical(plan)),
             'files_sha256':plan['candidate_files_sha256'],'runtime_files_sha256':runtime,'approved_caps':plan['proposed_caps'],
             'diagnostic_documents':plan['diagnostic']['documents']}
    release['code_and_inputs_sha256']=sha(canonical(release))
    if ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite')!=plan['ledger_initial']:
        raise StopRun('scaled_trial_initial_ledger_changed_or_authorization_consumed')
    registered={r['id']:r for r in strict_json((docs/'phase-13.2-final-manifest-v11-r2.json').read_text())['documents']}
    selected={r['id']:r for r in plan['diagnostic']['documents']}
    if len(selected)!=4 or any(registered.get(k)!=v for k,v in selected.items()):raise StopRun('scaled_trial_scope_changed')
    refs_all=strict_json((docs/'phase-13.2-final-reference-v11-r2.json').read_text());refs={k:refs_all[k] for k in selected}
    review=strict_json((docs/'phase-13.2-final-reference-review-v11.json').read_text())
    if (review.get('reviewed_by')!='user' or review.get('all_fields_reviewed') is not True
            or review.get('reference_file_sha256')!=sha((docs/'phase-13.2-final-reference-v11-r2.json').read_bytes())):
        raise StopRun('existing_human_gen_dev_review_required')
    data=SimpleNamespace(documents=selected,assets=Path(assets))
    data.path=lambda row:Corpus.path(data,row);data.part=lambda row:Corpus.part(data,row)
    for key,row in selected.items():
        if row['split'] not in ['generation','development'] or sha(canonical(refs[key]))!=row['reference_sha256']:
            raise StopRun('scaled_trial_reference_or_split_changed')
        data.path(row)
    return plan,release,data,refs


def main():
    parser=argparse.ArgumentParser(description='Diagnostico unico do protocolo v17 aprovado; comparacao final condicionada.')
    parser.add_argument('--execute',action='store_true');parser.add_argument('--write-release',action='store_true')
    parser.add_argument('--phase',choices=['diagnostic','comparison'],default='diagnostic')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-diagnostic-v20-assets'))
    parser.add_argument('--runtime',type=Path,default=Path('/tmp/ecowatt-13.2-diagnostic-v20'))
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
            summary={'version':'13.2-scaled-pilot-v20','status':'interrupted' if stop else 'diagnostic_completed','stop_reason':stop,
                     'diagnostic_passed':bool(not stop and len(rows)==4 and accounting and accounting['status']=='verified'),
                     'authorization_consumed':True,'historical_rows_preserved':preserved,'shared_resources':shared,
                     'stage_accounting':accounting,'attempts':attempts,'rows':rows,
                     'ledger_after':ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite'),
                     'architecture_approved':False,'task_13_2_complete':False,'comparison_started':False}
            save(args.runtime/'summary.json',summary)
    return 1 if stop else 0


if __name__=='__main__':raise SystemExit(main())
