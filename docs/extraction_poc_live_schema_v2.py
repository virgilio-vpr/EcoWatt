#!/usr/bin/env python3
"""Gemini wire-schema compatibility release; unchanged strict local contract and references."""

import argparse
import copy
import json
from pathlib import Path
import sqlite3
import time
import urllib.error

import extraction_poc_corpus as corpus
from extraction_poc_runtime import Corpus, MODEL, StopRun, strict_json, provider_schema, MAX_INPUT, MAX_OUTPUT
from extraction_poc_live_v2 import (AUTH, LIMITS, AuthorizedLedger, LiveExperiment as PreviousExperiment,
                                   LiveGemini as PreviousGemini, admission as prior_admission,
                                   release_fingerprint as prior_fingerprint)
from extraction_poc_telemetry_v2 import MeasuredBridge

FREEZE='phase-13.2-live-freeze-v2-r3.json'
DONOR=Path('/tmp/ecowatt-13.2-exploratory-live-v2-r2')


def wire_schema(schema):
    """Array count bounds are advisory on the wire and mandatory in local validation."""
    def visit(value):
        if isinstance(value,list):return [visit(child) for child in value]
        if not isinstance(value,dict):return value
        result={key:visit(child) for key,child in value.items() if key not in ['minItems','maxItems']}
        if value.get('type')=='array' and ('minItems' in value or 'maxItems' in value):
            bounds='Quantidade de itens: minimo '+str(value.get('minItems',0))+', maximo '+str(value.get('maxItems',120))+'. Validacao local obrigatoria.'
            result['description']=(result.get('description','')+' '+bounds).strip()
        return result
    return visit(provider_schema(schema))


def release_fingerprint(root):
    frozen=prior_fingerprint(root)
    frozen['files_sha256']['docs/extraction_poc_live_schema_v2.py']=corpus.sha((Path(root)/'docs/extraction_poc_live_schema_v2.py').read_bytes())
    frozen['code_and_inputs_sha256']=corpus.sha(corpus.canonical(frozen['files_sha256']))
    frozen['version']='13.2-live-wire-schema-v2-r3'
    frozen['wire_schema_policy']='array_count_bounds_in_description_strictly_enforced_locally'
    return frozen


def admission(root,assets,ledger_path,require_capacity=True):
    data,auth,book=prior_admission(root,assets,ledger_path,require_capacity=False)
    connection=sqlite3.connect(Path(ledger_path).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        missing=0
        for case in data.documents.values():
            cached=connection.execute('SELECT result FROM attempts WHERE operation=?',('context:'+case['asset_sha256'],)).fetchone()
            if cached is None:missing+=1
            elif cached[0] is None or strict_json(cached[0]).get('status')!='counted':
                raise StopRun('shared_context_requires_audit')
    finally:connection.close()
    shared=book['by_arm'].get('shared_context',0)+missing+1
    projected={arm:book['by_arm'].get(arm,0)+60+(shared+1)//2 for arm in ['full','adaptive']}
    if require_capacity and (book['attempts']+missing+121>400 or any(value>200 for value in projected.values())):
        raise StopRun('insufficient_remaining_capacity_for_cached_context_first_pass')
    return data,auth,book


class LiveGemini(PreviousGemini):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        original=self.opener
        self.safe_error={}
        def capture(request,timeout):
            try:return original(request,timeout=timeout)
            except urllib.error.HTTPError as error:
                try:
                    value=strict_json(error.read(16384)).get('error',{})
                    self.safe_error={'provider_error_status':str(value.get('status',''))[:80],
                                     'provider_error_message':str(value.get('message','')).replace(self.key,'[redacted]')[:2000]}
                except (OSError,ValueError,AttributeError):pass
                raise
        self.opener=capture

    def call(self,operation,arm,method,payload):
        self.safe_error={}
        try:return super().call(operation,arm,method,payload)
        except StopRun:
            if self.safe_error:
                row=self.ledger.db.execute('SELECT id,result FROM attempts WHERE operation=? AND id>184',(operation,)).fetchone()
                if row and row[1]:
                    result=strict_json(row[1]);result.update(self.safe_error)
                    self.ledger.db.execute('UPDATE attempts SET result=? WHERE id=?',(json.dumps(result),row[0]))
                    self.ledger.db.commit()
            raise

    def generate(self,case,part,instruction,schema,arm,purpose):
        count=self.call('context:'+case['asset_sha256'],'shared_context','countTokens',{'contents':[{'parts':[part]}]})
        if count['status']!='counted':return {'status':'rejected_token_count_unavailable','context':count}
        wire=wire_schema(schema)
        upper=count['document_tokens']+len(instruction.encode())+len(corpus.canonical(wire))+2048
        if upper>MAX_INPUT:return {'status':'rejected_input_reservation','input_upper_bound':upper,'context':count}
        payload={'contents':[{'role':'user','parts':[{'text':instruction},part]}],
                 'generationConfig':{'temperature':0,'candidateCount':1,'maxOutputTokens':MAX_OUTPUT,
                                     'responseMimeType':'application/json','responseJsonSchema':wire}}
        identity=corpus.sha(corpus.canonical(payload))
        result=self.call(purpose+':'+identity,arm,'generateContent',payload)
        return {**result,'request_sha256':identity,'input_upper_bound':upper,
                'context':{key:count[key] for key in ['document_tokens','duration_ms']}}


class LiveExperiment(PreviousExperiment):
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


    def prepare_shared(self):
        target=self.runtime/'shared-preparation.json'
        donor_path=DONOR/'shared-preparation.json'
        if not target.exists() and donor_path.is_file():
            donor_identity=strict_json((DONOR/'identity.json').read_text())
            donor_rows=strict_json(donor_path.read_text())
            if donor_identity['corpus']!=self.data.manifest['corpus_sha256'] or {row['document_id'] for row in donor_rows}!=set(self.data.documents):
                raise StopRun('shared_preparation_donor_differs')
            for row in donor_rows:
                case=self.data.documents[row['document_id']]
                found=self.client.ledger.db.execute('SELECT result FROM attempts WHERE operation=?',('context:'+case['asset_sha256'],)).fetchone()
                persisted=strict_json(found[0]) if found and found[0] else {}
                if row['response'].get('status')!='counted' or persisted.get('status')!='counted' or persisted.get('document_tokens')!=row['response'].get('document_tokens'):
                    raise StopRun('shared_preparation_donor_not_proven_by_ledger')
            target.write_bytes(donor_path.read_bytes())
            (self.runtime/'shared-preparation-provenance.json').write_text(json.dumps({'source_runtime':str(DONOR),
                'source_file_sha256':corpus.sha(donor_path.read_bytes()),'network_counts_reused':60,
                'new_token_count_requests':0,'resource_measurements_reused':True},indent=2)+'\n')
        return super().prepare_shared()


def main():
    parser=argparse.ArgumentParser(description='Rodada exploratória autorizada 13.2; preparação sem credencial por padrão.')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--runtime',type=Path,default=Path('/tmp/ecowatt-13.2-exploratory-live-v2-r3'))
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
