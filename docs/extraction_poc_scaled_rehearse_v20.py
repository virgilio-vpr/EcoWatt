"""Run the four observed gen/dev fixtures through fake HTTP and real local guards/PHP."""

import argparse
import copy
import json
from pathlib import Path
import tempfile

from extraction_poc_corpus import canonical, sha, asset
from extraction_poc_runtime import MODEL, Corpus, strict_json
from extraction_poc_final_corpus_v11 import cases, manual_pattern
from extraction_poc_scaled_v19 import pack
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_scaled_transport_v20 import ProtocolLedger, BoundTransport, DiagnosticClient
from extraction_poc_scaled_transport_v20 import StagedClient
from extraction_poc_scaled_pilot_v20 import run_diagnostic, DiagnosticExperiment
from extraction_poc_execute_offline_v16 import OfflineExperiment
from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge
from extraction_poc_local_audit_v11 import CountedBridge
from types import SimpleNamespace


def run(root):
    root=Path(root);book=root/'backend/storage/app/private/phase-13.2/usage.sqlite';before=ledger_snapshot(book)
    plan=strict_json((root/'docs/phase-13.2-scaled-pilot-proposal-v20.json').read_text())
    if before!=plan['ledger_initial']:raise ValueError('offline_initial_ledger_changed')
    selected={row['id']:row for row in plan['diagnostic']['documents']}
    fixtures={c['id']:c for c in cases() if c['id'] in selected and c['split'] in ['generation','development']}
    if set(fixtures)!=set(selected):raise ValueError('offline_fixture_scope_changed')
    with tempfile.TemporaryDirectory(prefix='ecowatt-rehearse-v20-') as directory:
        folder=Path(directory);assets=folder/'assets-root';(assets/'assets').mkdir(parents=True)
        for key,row in selected.items():
            contents,_=asset(fixtures[key],root/'backend/storage/ocr-local/bin/pdftoppm')
            if sha(contents)!=row['asset_sha256']:raise ValueError('offline_fixture_asset_changed')
            (assets/row['asset']).write_bytes(contents)
        path=folder/'usage.sqlite';path.write_bytes(book.read_bytes())
        env=folder/'.env';env.write_text('GEMINI_API_KEY=fixture-only-never-real\n')
        run_sha='f'*64;ledger=ProtocolLedger(path,plan,run_sha,list(selected.values()))
        data=SimpleNamespace(documents=selected,assets=assets)
        data.path=lambda row:Corpus.path(data,row);data.part=lambda row:Corpus.part(data,row)
        mapped={sha(canonical(data.part(row))):key for key,row in selected.items()}
        calls=[]
        class Response:
            status=200
            def __init__(self,value):self.value=value
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):return json.dumps(self.value).encode()
        def opener(request,timeout):
            calls.append(request.method)
            if request.method=='GET':
                return Response({'name':'models/'+MODEL,'supportedGenerationMethods':['generateContent','countTokens'],'inputTokenLimit':12000,'outputTokenLimit':4000})
            payload=strict_json(request.data)
            if request.full_url.endswith(':countTokens'):return Response({'totalTokens':560})
            parts=payload['contents'][0]['parts'];key=mapped[sha(canonical(parts[-1]))]
            schema=payload['generationConfig']['responseJsonSchema'];pattern='invoice' not in schema['properties']
            value={'status':'proposed','pattern':manual_pattern(fixtures[key])} if pattern else pack({'status':'extracted','invoice':copy.deepcopy(fixtures[key]['reference'])})
            return Response({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(value)}]}}],
                             'usageMetadata':{'promptTokenCount':100,'candidatesTokenCount':100}})
        raw=DiagnosticClient(ledger,env,True,opener=opener,interval=0);bound=BoundTransport(raw)
        raw.preflight(run_sha);counts={}
        for row in selected.values():
            part=data.part(row);payload={'contents':[{'parts':[part]}]}
            counted=bound.call('shared_context:'+row['id']+':count:'+sha(canonical(payload)),'shared_context','countTokens',payload)
            counts[row['asset_sha256']]={**counted,'part_sha256':sha(canonical(part))}
        client=StagedClient(bound.call,counts);runtime=folder/'runtime'
        experiment=DiagnosticExperiment(data,BoundedStructuralBridge(CountedBridge(root),root),runtime,client,run_sha)
        refs={key:{'invoice':fixture['reference']} for key,fixture in fixtures.items()}
        rows=[]
        try:
            try:
                accounting=run_diagnostic(experiment,data,refs,ledger,runtime,rows,{'estimated_local_equivalent_usd':'0'})
            except Exception:
                print(json.dumps({'offline_failure':[{k:v for k,v in r['result'].items() if k!='invoice'} for r in rows],'fatal':[r.get('fatal_stop') for r in rows]}),flush=True)
                raise
            attempts=ledger.attempts()
        finally:ledger.db.close()
        report={'version':'13.2-offline-transaction-v20','external_calls':0,'mock_http_requests':len(calls),
                'credential_source':'temporary_fake_fixture_key','real_ledger_before':before,'real_ledger_after':ledger_snapshot(book),
                'fixture_ledger_after':ledger_snapshot(path),'rows':rows,'stage_accounting':accounting,
                'generation_patterns':len(experiment.patterns),'exact_financial':sum(r['scoring']['exact_match'] and r['financial']['all_outputs_equal_by_identity'] for r in rows),
                'local_development':sum(r['split']=='development' and r['result'].get('llm_used') is False for r in rows),
                'attempts':attempts,'architecture_approved':False,'task_13_2_complete':False,
                'limitations':['Fake HTTP completion/token counts exercise wiring, not provider accuracy or capacity.','Only the four previously observed gen/dev assets; no evaluation/negative extraction.','Private fixture ledger is a temporary copy; actual history remains unchanged.']}
    if report['real_ledger_before']!=report['real_ledger_after']:raise ValueError('real_ledger_changed')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=run(Path(__file__).resolve().parent.parent)
    with args.output.open('x') as stream:stream.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['mock_http_requests','exact_financial','local_development','external_calls']}))
