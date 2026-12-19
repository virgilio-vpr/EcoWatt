#!/usr/bin/env python3
"""Authorized exploratory-only runner with unchanged historical corpus and usage ledger."""

import argparse
import copy
from decimal import Decimal
import json
from pathlib import Path
import re
import sqlite3
import time
import urllib.error
import urllib.request

import extraction_poc_corpus as corpus
from extraction_poc_execute_v2 import ExperimentV2
from extraction_poc_exploratory_gate import readiness, PROTOCOL, REVIEW
from extraction_poc_prepare_v2 import PreparedCorpus, code_freeze, ledger_snapshot
from extraction_poc_runtime import Corpus, Gemini, Ledger, MODEL, StopRun, strict_json
from extraction_poc_telemetry_v2 import MeasuredBridge

AUTH = 'phase-13.2-live-authorization-v2.json'
FREEZE = 'phase-13.2-live-freeze-v2.json'
LIMITS = {'provider':400,'arm':200,'global_requests':600,'input_tokens':12000,'output_tokens':4000}
LIVE_FILES = ['extraction_poc_live_v2.py','extraction_poc_exploratory_gate.py',AUTH,PROTOCOL,REVIEW]


def history_digest(connection, count):
    rows=connection.execute('SELECT id,operation,arm,method,created,reserved_cost,result FROM attempts ORDER BY id LIMIT ?', (count,)).fetchall()
    if len(rows)!=count:
        raise StopRun('historical_ledger_rows_missing')
    return corpus.sha(corpus.canonical(rows))


def authorization(root, assets):
    root=Path(root)
    data=PreparedCorpus(root,assets)
    auth=strict_json((root/'docs'/AUTH).read_text())
    if (auth.get('version')!='13.2-live-authorization-v2' or auth.get('authorized_by')!='user'
            or auth.get('scope')!='exploratory_synthetic_comparison_only'
            or auth.get('external_round_authorized') is not True or auth.get('free_tier_confirmed') is not True
            or auth.get('limits')!=LIMITS or auth.get('budget_usd')!={'global':'20.00','api_reserved':'15.00','local_estimate':'3.00','charges_reserve':'2.00'}
            or any(auth.get(key) is not False for key in ['paid_service_authorized','real_invoices_authorized','architecture_approved',
                                                         'advance_to_13_3_authorized','blind_evaluation_claim_allowed','independent_reference_approval'])
            or auth.get('reference_files_sha256')!=data.review_hashes
            or auth.get('technical_review_sha256')!=corpus.sha((root/'docs'/REVIEW).read_bytes())
            or auth.get('protocol_amendment_sha256')!=corpus.sha((root/'docs'/PROTOCOL).read_bytes())):
        raise StopRun('explicit_400_200_exploratory_authorization_required')
    return data,auth


def release_fingerprint(root):
    root=Path(root)
    baseline=code_freeze(root)
    hashes=baseline['files_sha256']
    hashes.update({'docs/'+name:corpus.sha((root/'docs'/name).read_bytes()) for name in LIVE_FILES})
    return {'version':'13.2-live-freeze-v2','status':'authorized_exploratory_only','files_sha256':hashes,
            'code_and_inputs_sha256':corpus.sha(corpus.canonical(hashes)), 'limits':LIMITS,
            'model':MODEL,'request_interval_seconds':6,'max_document_seconds':90,'max_attempt_seconds':25,
            'architecture_approved':False,'blind_evaluation_claim_allowed':False,'human_reviewed':False}


def admission(root, assets, ledger_path, require_capacity=True):
    data,auth=authorization(root,assets)
    previous=readiness(root,assets,ledger_path)
    book=previous['ledger']
    if book['paused'] or book['interrupted']:
        raise StopRun('ledger_paused_or_interrupted_requires_audit')
    connection=sqlite3.connect(Path(ledger_path).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        if history_digest(connection,auth['ledger_attempts_at_authorization'])!=auth['ledger_initial_rows_sha256']:
            raise StopRun('historical_usage_ledger_changed')
    finally:
        connection.close()
    # Reserve a complete first pass plus a shared metadata preflight; ledger enforces every request too.
    shared=book['by_arm'].get('shared_context',0)
    projected={arm:book['by_arm'].get(arm,0)+60+(shared+62)//2 for arm in ['full','adaptive']}
    if require_capacity and (book['attempts']+181>LIMITS['provider'] or any(value>LIMITS['arm'] for value in projected.values())):
        raise StopRun('insufficient_remaining_capacity_for_complete_first_pass')
    return data,auth,book


class AuthorizedLedger(Ledger):
    def __init__(self,path,root,auth):
        if not Path(path).is_file():
            raise StopRun('existing_usage_ledger_required')
        super().__init__(path,root,max_requests=LIMITS['provider'],max_arm=LIMITS['arm'])
        try:
            if history_digest(self.db,auth['ledger_attempts_at_authorization'])!=auth['ledger_initial_rows_sha256']:
                raise StopRun('historical_usage_ledger_changed')
        except Exception:
            self.db.close()
            raise


class LiveGemini(Gemini):
    def preflight(self,release):
        operation='live-v2:models.get:'+MODEL+':'+release
        identifier,cached=self.ledger.reserve(operation,'shared_context','models.get')
        if cached is not None:
            self.previous=time.monotonic()
            return cached
        started=time.perf_counter()
        result={'status':'preflight_transport_error','method':'models.get','free_tier_source':'explicit_user_confirmation',
                'billing_independently_verified':False,'account_quota_independently_verified':False}
        request=urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}',
                                       headers={'x-goog-api-key':self.key},method='GET')
        try:
            with self.opener(request,timeout=25) as response:
                raw=response.read(1024*1024+1)
                if len(raw)>1024*1024:raise ValueError('response_bound')
                value=strict_json(raw)
                result['http_status']=response.status
            methods=value.get('supportedGenerationMethods',[])
            valid=(value.get('name')=='models/'+MODEL and 'generateContent' in methods and 'countTokens' in methods
                   and type(value.get('inputTokenLimit')) is int and value['inputTokenLimit']>=12000
                   and type(value.get('outputTokenLimit')) is int and value['outputTokenLimit']>=4000)
            result.update(status='available' if valid else 'model_capability_not_confirmed',model_requested=MODEL,
                          input_token_limit=value.get('inputTokenLimit'),output_token_limit=value.get('outputTokenLimit'))
            version=value.get('version')
            if isinstance(version,str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,100}',version):result['model_version']=version
        except urllib.error.HTTPError as error:
            result.update(status='http_error',http_status=error.code)
            error.close()
        except (OSError,ValueError,TypeError,AttributeError):
            pass
        result['duration_ms']=round((time.perf_counter()-started)*1000,3)
        self.previous=time.monotonic()
        self.ledger.finish(identifier,result)
        return result

    def call(self,operation,arm,method,payload):
        result=super().call(operation,arm,method,payload)
        if result.get('http_status') in [400,401,403,404,429] or result.get('status')=='input_bound_exceeded':
            raise StopRun('provider_stop_'+str(result.get('http_status') or 'token_bound'))
        return result


class LiveExperiment(ExperimentV2):
    def __init__(self,data,bridge,runtime,client=None):
        self.data,self.bridge,self.client=data,bridge,client
        self.runtime=Path(runtime)
        frozen=release_fingerprint(data.root)
        self.identity={'version':'13.2-exploratory-live-v2','corpus':data.manifest['corpus_sha256'],
                       'code':frozen['code_and_inputs_sha256'],'active_limits':{'provider':400,'arm':200},
                       'scope':'exploratory_only','reviewer_independent':False,'blind_evaluation_claim_allowed':False}
        self.observation=None
        self.shared_preparation=[]
        self.runtime.mkdir(parents=True,exist_ok=True,mode=0o700)
        identity_path=self.runtime/'identity.json'
        if identity_path.exists() and strict_json(identity_path.read_text())!=self.identity:
            raise StopRun('experiment_code_or_input_changed_previous_results_preserved')
        if not identity_path.exists() and any(self.runtime.iterdir()):
            raise StopRun('nonempty_runtime_without_identity')
        identity_path.write_text(json.dumps(self.identity,indent=2)+'\n')
        self.patterns={}
        self.pattern_path=self.runtime/'patterns.json'
        if self.pattern_path.exists():
            from extraction_poc_patterns import validate_pattern
            self.patterns=strict_json(self.pattern_path.read_text())
            for entry in self.patterns.values():
                validate_pattern(entry['pattern'])
                source=data.documents.get(entry.get('generation_id'))
                if (entry.get('admission')!='generation_roundtrip' or entry.get('experiment_code')!=self.identity['code']
                        or source is None or source['split']!='generation' or source['asset_sha256']!=entry.get('asset_sha256')):
                    raise StopRun('pattern_library_missing_functional_admission')

    def run(self,arms,limit=180):
        summary=super().run(arms,limit)
        summary.update(scope='exploratory_only',reviewer_independent=False,blind_evaluation_claim_allowed=False,
                       architecture_approved=False,task_13_2_complete=False)
        (self.runtime/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
        return summary


def main():
    parser=argparse.ArgumentParser(description='Rodada exploratória autorizada 13.2; preparação sem credencial por padrão.')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--runtime',type=Path,default=Path('/tmp/ecowatt-13.2-exploratory-live-v2'))
    parser.add_argument('--write-freeze',type=Path)
    parser.add_argument('--env-file',type=Path)
    parser.add_argument('--freeze',type=Path,default=Path(__file__).resolve().parent/FREEZE)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--preflight-only',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent.parent
    ledger_path=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    ledger=None
    started=False
    try:
        data,auth,book=admission(root,args.corpus,ledger_path,require_capacity=not (args.runtime/'identity.json').exists())
        frozen=release_fingerprint(root)
        if args.write_freeze:
            with args.write_freeze.open('x') as stream:stream.write(json.dumps(frozen,ensure_ascii=False,indent=2)+'\n')
        if not args.execute:
            print(json.dumps({'status':'authorized_exploratory_preparation','ledger_attempts':book['attempts'],
                              'external_calls':0,'credentials_loaded':False,'limits':LIMITS,'freeze_sha256':frozen['code_and_inputs_sha256']}))
            return 0
        if strict_json(args.freeze.read_text())!=frozen:
            raise StopRun('final_release_freeze_changed')
        data.part=lambda case:Corpus.part(data,case)
        # Validate runtime identity before opening the ledger for writes or reading the credential.
        experiment=LiveExperiment(data,MeasuredBridge(root),args.runtime)
        ledger=AuthorizedLedger(ledger_path,root,auth)
        client=LiveGemini(ledger,args.env_file or root/'.env',True)
        experiment.client=client
        started=True
        preflight=client.preflight(frozen['code_and_inputs_sha256'])
        (args.runtime/'preflight.json').write_text(json.dumps(preflight,indent=2)+'\n')
        print(json.dumps({'stage':'preflight','status':preflight['status'],'http_status':preflight.get('http_status')}),flush=True)
        if preflight.get('status')!='available':raise StopRun('preflight_not_available')
        if args.preflight_only:return 0
        experiment.prepare_shared()
        print(json.dumps({'stage':'shared_preparation','documents':len(experiment.shared_preparation)}),flush=True)
        summary=experiment.run(['current','full','adaptive'],180)
        summary['ledger_counts_including_history']=ledger.counts()
        (args.runtime/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'stage':'comparison','status':summary['status'],'stop_reason':summary['stop_reason']}),flush=True)
        return 0 if not summary['stop_reason'] else 1
    except (StopRun,OSError,ValueError,KeyError,sqlite3.Error) as error:
        reason=str(error) if isinstance(error,StopRun) else 'invalid_local_input_or_runtime'
        print(json.dumps({'status':'stopped','external_execution_started':started,'reason':reason}),flush=True)
        return 1
    finally:
        if ledger is not None:ledger.db.close()


if __name__=='__main__':
    raise SystemExit(main())
