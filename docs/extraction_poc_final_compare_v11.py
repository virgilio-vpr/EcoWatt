#!/usr/bin/env python3
"""Final isolated comparison candidate. Missing human review blocks before credentials."""

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import time

from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import Corpus,Ledger,StopRun,RESERVATION,strict_json
from extraction_poc_prepare_v2 import ledger_snapshot,code_freeze
from extraction_poc_live_v2 import history_digest
from extraction_poc_request_v11 import FinalGemini,request_payload
from extraction_poc_execute_guarded_v11 import GroundedExperiment
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge
from extraction_poc_document_cache_v11 import DocumentSources
from extraction_poc_compare import score
from extraction_poc_metrics_v2 import score_observation,aggregate
from extraction_poc_resources_v2 import ResourceInterval
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot

LIMITS={'new_requests':181,'provider':588,'arm':294,'global_requests':600}
AUTH='phase-13.2-final-comparison-authorization-v11.json'
MANIFEST='phase-13.2-final-manifest-v11-r2.json'
REFERENCE='phase-13.2-final-reference-v11-r2.json'
REVIEW='phase-13.2-final-reference-review-v11.json'
COST='phase-13.2-final-cost-decision-v11.json'
RELEASE='phase-13.2-final-release-v11.json'


def fingerprint(root):
    docs=Path(root)/'docs'
    names=sorted(path.name for path in docs.glob('*.py') if not path.name.startswith('test_'))
    names += [AUTH,MANIFEST,REFERENCE,REVIEW,COST,'phase-13.2-local-audit-v11.json']
    hashes=code_freeze(Path(root))['files_sha256']
    hashes.update({'docs/'+name:sha((docs/name).read_bytes()) for name in names})
    return {'version':'13.2-final-release-v11','files_sha256':hashes,'code_and_inputs_sha256':sha(canonical(hashes)),
            'limits':LIMITS,'paid_service_authorized':False,'real_documents_authorized':False}


def admission(root,assets):
    root=Path(root);docs=root/'docs'
    auth=strict_json((docs/AUTH).read_text())
    if (auth.get('authorized_by')!='user' or not auth.get('user_message') or auth.get('limits')!=LIMITS
        or auth.get('paid_service_authorized') is not False or auth.get('real_documents_authorized') is not False
        or auth.get('acceptance_criteria_waived') is not False):raise StopRun('specific_final_authorization_invalid')
    manifest=strict_json((docs/MANIFEST).read_text());references=strict_json((docs/REFERENCE).read_text())
    documents=manifest['documents']
    if Counter(row['split'] for row in documents)!={'generation':6,'development':12,'evaluation':30,'negative':12}:
        raise StopRun('final_corpus_shape_invalid')
    if len({row['id'] for row in documents})!=60 or set(references)!={row['id'] for row in documents} or sha(canonical(documents))!=manifest['corpus_sha256']:
        raise StopRun('final_corpus_identity_invalid')
    if sha((docs/'extraction_poc_final_corpus_v11.py').read_bytes())!=manifest['generator_sha256']:
        raise StopRun('final_generator_changed_after_review_packet')
    if not (docs/REVIEW).is_file():raise StopRun('independent_user_reference_review_required_before_credentials')
    review=strict_json((docs/REVIEW).read_text())
    if (review.get('reviewed_by')!='user' or not review.get('user_message') or review.get('all_fields_reviewed') is not True
        or review.get('corpus_sha256')!=manifest['corpus_sha256'] or review.get('reference_file_sha256')!=sha((docs/REFERENCE).read_bytes())
        or set(review.get('reviewed_document_ids',[]))!={row['id'] for row in documents}):
        raise StopRun('independent_user_reference_review_invalid')
    if not (docs/COST).is_file():raise StopRun('explicit_cost_criterion_decision_required_before_credentials')
    cost=strict_json((docs/COST).read_text())
    if cost.get('decided_by')!='user' or not cost.get('user_message') or cost.get('criterion') not in ['original','equivalent_v11']:
        raise StopRun('cost_criterion_decision_invalid')
    if cost['criterion']=='equivalent_v11' and cost.get('proposal_sha256')!=sha((docs/'phase-13.2-cost-criterion-proposal-v11.md').read_bytes()):
        raise StopRun('cost_criterion_proposal_changed')
    audit=strict_json((docs/'phase-13.2-local-audit-v11.json').read_text())
    if not all(row['target_met'] and row['all_exact'] for row in audit['summaries'] if row['version']=='candidate_v11'):
        raise StopRun('local_time_or_accuracy_gate_failed')
    for name,digest in audit['files_sha256'].items():
        if sha((docs/name).read_bytes())!=digest:raise StopRun('local_audit_candidate_changed')
    data=type('FrozenCorpus',(),{})();data.root=root;data.assets=Path(assets);data.manifest=manifest;data.references=references
    data.documents={row['id']:row for row in documents};data.path=lambda row:Corpus.path(data,row);data.part=lambda row:Corpus.part(data,row)
    for row in documents:
        data.path(row)
        if sha(canonical(references[row['id']]))!=row['reference_sha256']:raise StopRun('final_reference_changed')
    current=ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite')
    if current!=auth['ledger_initial']:raise StopRun('final_initial_ledger_changed_or_authorization_consumed')
    return data,auth,cost


class FinalLedger(Ledger):
    def __init__(self,path,auth,namespace,expected_rows):
        self.path=Path(path).resolve(strict=True);self.namespace='final-v11:'+namespace+':'
        self.max_requests,self.max_arm=588,294;self.initial=auth['ledger_initial']['attempts']
        self.db=sqlite3.connect(self.path,timeout=10)
        if history_digest(self.db,self.initial)!=expected_rows:
            self.db.close();raise StopRun('historical_ledger_changed')

    def reserve(self,operation,arm,method):
        operation=self.namespace+operation
        allowed={('shared_context','models.get'):1,('shared_context','countTokens'):60,('full','generateContent'):60,('adaptive','generateContent'):60}
        if (arm,method) not in allowed:raise StopRun('final_operation_not_allowed')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            prior=self.db.execute('SELECT id,result FROM attempts WHERE operation=?',(operation,)).fetchone()
            if prior:
                if prior[1] is None:raise StopRun('interrupted_attempt_requires_audit')
                self.db.commit();return prior[0],strict_json(prior[1])
            counts=dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            own=self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ?',(self.namespace+'%',)).fetchone()[0]
            stage=self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ? AND arm=? AND method=?',(self.namespace+'%',arm,method)).fetchone()[0]
            if (sum(counts.values())!=self.initial+own or own>=181 or stage>=allowed[(arm,method)]
                or sum(counts.values())>=588 or sum(counts.values())>=600
                or self.db.execute('SELECT 1 FROM flags WHERE name=?',('paused',)).fetchone()
                or self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone()):raise StopRun('final_persistent_limit_or_audit_required')
            shared=counts.get('shared_context',0)+(arm=='shared_context')
            if any(counts.get(key,0)+(arm==key)+(shared+1)//2>294 for key in ['full','adaptive']):raise StopRun('final_attributed_arm_limit')
            reserve=RESERVATION if method=='generateContent' else Decimal(0)
            reserved=sum((Decimal(row[0]) for row in self.db.execute('SELECT reserved_cost FROM attempts')),Decimal(0))
            if reserved+reserve>Decimal('15.00'):raise StopRun('final_monetary_limit')
            row=self.db.execute('INSERT INTO attempts(operation,arm,method,created,reserved_cost) VALUES(?,?,?,?,?)',(operation,arm,method,time.time(),str(reserve)))
            self.db.commit();return row.lastrowid,None
        except Exception:
            self.db.rollback();raise


class FinalExperiment(GroundedExperiment):
    def allow_case(self,case):
        registered=self.data.documents.get(case.get('id'))
        return registered==case and case.get('split') in ['generation','development','evaluation','negative']


def measured(experiment,case,arm):
    delegate=experiment.bridge.delegate
    delegate.calls.clear();delegate.observations.clear();experiment.observation=None
    experiment.bridge.cache.clear()
    transport=experiment.bridge
    experiment.bridge=DocumentSources(transport)
    delegate.deadline=time.monotonic()+90;experiment.client.deadline=delegate.deadline
    resources=ResourceInterval();started=time.perf_counter();fatal=None
    try:
        if arm=='current':result=experiment.bridge.call('current',path=str(experiment.data.path(case)))
        elif arm=='full':result=experiment.generate(case,'full')
        else:result=experiment.adaptive(case)
    except StopRun as error:
        fatal=str(error);result={'status':'rejected','reason':fatal,'llm_used':arm!='current'}
    finally:
        usage=resources.stop()
        experiment.bridge=transport
    wall_ms=round((time.perf_counter()-started)*1000,3)
    if wall_ms>90000:
        fatal='final_document_absolute_deadline';result={'status':'rejected','reason':fatal,'llm_used':arm!='current'}
    delegate.deadline=None;experiment.client.deadline=None  # Scoring and oracle are outside extraction limits.
    reference=experiment.data.references[case['id']]
    scoring=score(case,result,reference)
    if experiment.observation is None:
        before=score_observation(reference['invoice'],result.get('invoice'))
    else:before=experiment.observation['prevalidation']
    post=score_observation(reference['invoice'],result.get('invoice'))
    financial=None
    if result.get('status')=='extracted' and reference['invoice'] is not None:
        value=experiment.bridge.call('financial',invoice=result['invoice'],reference=reference['invoice'])
        equal=value.get('status')=='calculated' and normalized_snapshot(value['reference'],reference['invoice'])==normalized_snapshot(value['observed'],result['invoice'])
        financial={'status':value['status'],'all_outputs_equal_by_identity':equal}
    return {'document_id':case['id'],'arm':arm,**{key:case[key] for key in ['split','format','modality','condition']},
            'result':result,'fatal_stop':fatal,'scoring':scoring,'accepted':result.get('status')=='extracted','prevalidation':before,'postvalidation':post,
            'financial':financial,'wall_ms':wall_ms,'resources':usage,'bridge_calls':[row for row in delegate.calls if row['mode']!='financial']}


def summarize(rows,cost_decision,stop):
    summary={'status':'incomplete' if stop else 'measured_pending_decision','stop_reason':stop,'architecture_approved':False,'task_13_2_complete':False,
             'metrics':aggregate(rows),'arms':{},'cost_criterion':cost_decision['criterion'],'costs':{}}
    for arm in ['current','full','adaptive']:
        selected=[row for row in rows if row['arm']==arm];evaluation=[row for row in selected if row['split']=='evaluation'];negative=[row for row in selected if row['split']=='negative']
        known=[row for row in evaluation if row['condition']=='known_layout']
        accepted=[row for row in selected if row['accepted']]
        local=sum((Decimal(row['resources']['estimated_local_equivalent_usd']) for row in selected),Decimal(0))
        inferences=sum(bool(row['result'].get('llm_used')) for row in selected)
        summary['costs'][arm]={'local_equivalent_usd':str(local),'inference_count':inferences,
                              'standardized_equivalent_usd':str(local+inferences*RESERVATION),'actual_api_cost':'expected_free_tier_not_independently_billing_audited'}
        summary['arms'][arm]={'processed':len(selected),'evaluation_exact':sum(row['scoring'].get('exact_match') is True for row in evaluation),
                              'evaluation_total':len(evaluation),'negative_safe':sum(not row['accepted'] for row in negative),'negative_total':len(negative),
                              'known_reused_exact':sum(row['scoring'].get('exact_match') is True and row['result'].get('llm_used') is False for row in known),
                              'known_total':len(known),'accepted_critical_errors':sum(row['scoring']['critical_silent_error'] for row in selected),
                              'accepted_financial_equal':all(row['financial'] and row['financial']['all_outputs_equal_by_identity'] for row in accepted if row['split']!='negative')}
    full=Decimal(summary['costs']['full']['standardized_equivalent_usd']);adaptive=Decimal(summary['costs']['adaptive']['standardized_equivalent_usd'])
    summary['cost_equivalent_ratio']=str(adaptive/full) if full else None
    summary['economic_approval_status']='pending_complete_shared_accounting' if cost_decision['criterion']=='equivalent_v11' else 'inconclusive_without_billing_audit'
    return summary


def finalize(summary,rows,ledger,shared_resources,cost_decision):
    records=ledger.db.execute('SELECT id,arm,method,result FROM attempts WHERE operation LIKE ? ORDER BY id',(ledger.namespace+'%',)).fetchall()
    summary['provider_attempts']=[{'id':identifier,'arm':arm,'method':method,'status':strict_json(raw).get('status') if raw else 'unresolved',
                                   'usage':strict_json(raw).get('usage',{}) if raw else {}}
                                  for identifier,arm,method,raw in records]
    summary['shared_preparation_resources']=shared_resources
    shared=Decimal(shared_resources['estimated_local_equivalent_usd'])/2 if shared_resources else Decimal(0)
    for arm in ['full','adaptive']:
        calls=sum(method=='generateContent' and key==arm and (not raw or strict_json(raw).get('external_request_sent') is not False) for _,key,method,raw in records)
        local=Decimal(summary['costs'][arm]['local_equivalent_usd'])
        summary['costs'][arm].update(inference_count=calls,shared_local_equivalent_usd=str(shared),
                                   standardized_equivalent_usd=str(local+shared+calls*RESERVATION))
    full=Decimal(summary['costs']['full']['standardized_equivalent_usd']);adaptive=Decimal(summary['costs']['adaptive']['standardized_equivalent_usd'])
    summary['cost_equivalent_ratio']=str(adaptive/full) if full else None
    summary['economic_approval_status']='assessed_equivalent' if cost_decision['criterion']=='equivalent_v11' else 'inconclusive_without_billing_audit'
    summary['amortization']={}
    for arm in ['full','adaptive']:
        selected=[row for row in rows if row['arm']==arm]
        generation=sum((Decimal(row['resources']['estimated_local_equivalent_usd'])+RESERVATION*bool(row['result'].get('llm_used')) for row in selected if row['split']=='generation'),Decimal(0))
        steady=[row for row in selected if row['split']=='evaluation' and row['condition']=='known_layout']
        per_document=(sum((Decimal(row['resources']['estimated_local_equivalent_usd'])+RESERVATION*bool(row['result'].get('llm_used')) for row in steady),Decimal(0))/len(steady)) if steady else None
        summary['amortization'][arm]={'initial_generation_equivalent_usd':str(generation),'known_document_mean_equivalent_usd':str(per_document) if per_document is not None else None,
             'projected_totals_usd':{str(n):str(generation+per_document*n) for n in [1,12,60]} if per_document is not None else {}}
    initial=Decimal(summary['amortization']['adaptive']['initial_generation_equivalent_usd'])-Decimal(summary['amortization']['full']['initial_generation_equivalent_usd'])
    full_mean=summary['amortization']['full']['known_document_mean_equivalent_usd'];adaptive_mean=summary['amortization']['adaptive']['known_document_mean_equivalent_usd']
    saving=Decimal(full_mean)-Decimal(adaptive_mean) if full_mean is not None and adaptive_mean is not None else Decimal(0)
    summary['equivalent_break_even_known_documents']=max(0,int((initial/saving).to_integral_value(rounding='ROUND_CEILING'))) if saving>0 else None
    summary['acceptance']={}
    for arm in ['full','adaptive']:
        metrics=summary['arms'][arm];all_metrics=summary['metrics'].get(arm,{}).get('all',{})
        byfield=all_metrics.get('prevalidation_by_field',{})
        precision_by_stratum={key:bool(value.get('prevalidation_by_field')) and all(Decimal(counts['exact'])/Decimal(counts['expected'])>=Decimal('0.995') for counts in value.get('prevalidation_by_field',{}).values() if counts['expected']) for key,value in summary['metrics'].get(arm,{}).items()}
        precision=bool(precision_by_stratum) and all(precision_by_stratum.values())
        strata=summary['metrics'].get(arm,{})
        coverage=all(Decimal(value['accepted_exact'])/value['documents']>=Decimal('0.80') for key,value in strata.items() if key.startswith(('format/','modality/')) and value['documents'])
        selected=[row for row in rows if row['arm']==arm and row['split']=='evaluation']
        from extraction_poc_metrics_v2 import distribution
        timed={}
        for group,filtered,limit in [('native_known',[row['wall_ms'] for row in selected if row['condition']=='known_layout' and row['format']=='native_pdf' and row['result'].get('llm_used') is False],2000),
                                     ('ocr_known',[row['wall_ms'] for row in selected if row['condition']=='known_layout' and row['format']!='native_pdf' and row['result'].get('llm_used') is False],45000),
                                     ('llm',[row['wall_ms'] for row in selected if row['result'].get('llm_used') is True],60000)]:
            stats=distribution(filtered);timed[group]={**stats,'target_ms':limit,'target_met':None if not filtered else stats['p95_nearest_rank']<=limit}
        known=[row for row in selected if row['condition']=='known_layout']
        inference_calls=sum(bool(row['result'].get('llm_used')) for row in known)
        # Common document counts are attributed equally, including metadata share.
        common=Decimal(len(known))/2+Decimal(len(known))/Decimal(120)
        known_full=Decimal(len(known))+common;known_actual=Decimal(inference_calls)+common
        reduction=1-known_actual/known_full if known_full else Decimal(0)
        checks={'complete':metrics['processed']==60 and metrics['evaluation_total']==30 and metrics['negative_total']==12,
                'accepted_critical_errors_zero':metrics['accepted_critical_errors']==0,'coverage_29_of_30':metrics['evaluation_exact']>=29,
                'coverage_by_modality_and_format':coverage,'raw_precision_each_field_995':precision,
                'negative_12_of_12':metrics['negative_safe']==12,'accepted_financial_equal':metrics['accepted_financial_equal'],
                'absolute_document_deadline':all(row['wall_ms']<=90000 for row in rows if row['arm']==arm),
                'time_strata':all(value['target_met'] is not False for value in timed.values()),
                'known_reuse_15_of_18':metrics['known_reused_exact']>=15 if arm=='adaptive' else True,
                'known_call_reduction_50':reduction>=Decimal('0.50') if arm=='adaptive' else True,
                'cost_equivalent_80':(bool(full) and adaptive<=Decimal('0.80')*full) if arm=='adaptive' and cost_decision['criterion']=='equivalent_v11' else (False if arm=='adaptive' else True)}
        summary['acceptance'][arm]={'checks':checks,'all_measured_checks_passed':all(checks.values()),'latency':timed,'raw_precision_by_stratum':precision_by_stratum,
                                     'known_call_reduction':str(reduction),'economic_scope':cost_decision['criterion']}
    summary['final_regression_required']=True
    summary['explicit_architecture_decision_required']=True
    return summary


def main():
    parser=argparse.ArgumentParser(description='Comparacao final sintética; pre-requisitos verificados antes de credenciais.')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-final-review-v11-r2'))
    parser.add_argument('--runtime',type=Path,default=Path('/tmp/ecowatt-13.2-final-run-v11'))
    parser.add_argument('--execute',action='store_true');parser.add_argument('--write-release',action='store_true');parser.add_argument('--env-file',type=Path)
    args=parser.parse_args();root=Path(__file__).resolve().parent.parent
    ledger=None;rows=[];stop=None;started=False;shared_resources=None
    try:
        data,auth,cost=admission(root,args.corpus)
        release=fingerprint(root)
        if args.write_release:
            with (root/'docs'/RELEASE).open('x') as stream:stream.write(json.dumps(release,indent=2)+'\n')
        if not args.execute:
            print(json.dumps({'status':'prerequisites_ready_release_required','external_calls':0,'credentials_loaded':False}));return 0
        if strict_json((root/'docs'/RELEASE).read_text())!=release:raise StopRun('final_release_changed')
        args.runtime.mkdir(mode=0o700,parents=False,exist_ok=False)
        (args.runtime/'identity.json').write_text(json.dumps(release,indent=2)+'\n')
        path=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
        db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
        try:initial_rows=history_digest(db,auth['ledger_initial']['attempts'])
        finally:db.close()
        ledger=FinalLedger(path,auth,release['code_and_inputs_sha256'],initial_rows)
        if ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]!=auth['ledger_initial']['attempts']:raise StopRun('final_initial_ledger_changed')
        client=FinalGemini(ledger,args.env_file or root/'.env',True)
        started=True
        shared_started=time.perf_counter();shared_interval=ResourceInterval()
        preflight=client.preflight(release['code_and_inputs_sha256'])
        (args.runtime/'preflight.json').write_text(json.dumps(preflight,indent=2)+'\n')
        if preflight['status']!='available':raise StopRun('final_provider_preflight_unavailable')
        for case in data.documents.values():
            result=client.call('context:'+case['asset_sha256'],'shared_context','countTokens',{'contents':[{'parts':[data.part(case)]}]})
            if result['status']!='counted':raise StopRun('final_document_count_failed')
            request_payload(data.part(case),result['document_tokens'],False)
            if case['split']=='generation':request_payload(data.part(case),result['document_tokens'],True)
        shared_resources=shared_interval.stop();shared_resources['wall_ms']=round((time.perf_counter()-shared_started)*1000,3)
        (args.runtime/'shared-preparation.json').write_text(json.dumps(shared_resources,indent=2)+'\n')
        experiment=FinalExperiment(data,BoundedStructuralBridge(CountedBridge(root),root),args.runtime,client,release['code_and_inputs_sha256'])
        order={'generation':0,'development':1,'evaluation':2,'negative':3}
        documents=sorted(data.documents.values(),key=lambda row:(order[row['split']],row['family'],row['id']))
        # Candidate arms first: no measured output updates the code, prompt or references.
        for arm in ['full','adaptive','current']:
            for case in documents:
                row=measured(experiment,case,arm);rows.append(row)
                (args.runtime/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
                print(json.dumps({'arm':arm,'document':case['id'],'status':row['result']['status'],'exact':row['scoring'].get('exact_match')}),flush=True)
                local_total=sum((Decimal(value['resources']['estimated_local_equivalent_usd']) for value in rows),Decimal(shared_resources['estimated_local_equivalent_usd']))
                if local_total>Decimal('3.00'):raise StopRun('final_local_equivalent_budget_exhausted')
                if row['fatal_stop']:raise StopRun(row['fatal_stop'])
                if arm!='current' and row['scoring']['critical_silent_error']:raise StopRun('accepted_critical_error_stop_authorization_consumed')
        summary=summarize(rows,cost,None)
    except (StopRun,OSError,ValueError,KeyError,sqlite3.Error) as error:
        stop=str(error);print(json.dumps({'status':'blocked_or_stopped','reason':stop,'external_execution_started':started}),flush=True)
    finally:
        if ledger is not None:
            if shared_resources is None and 'shared_interval' in locals():shared_resources=shared_interval.stop()
            summary=finalize(summarize(rows,cost,stop),rows,ledger,shared_resources,cost)
            preserved=history_digest(ledger.db,auth['ledger_initial']['attempts'])==initial_rows;ledger.db.close()
            summary.update(ledger_after=ledger_snapshot(path),historical_rows_preserved=preserved)
            (args.runtime/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    return 1 if stop else 0


if __name__=='__main__':raise SystemExit(main())
