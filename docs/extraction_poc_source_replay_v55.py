from pathlib import Path
import sys,json,time,copy,sqlite3,os
root=Path('/home/vpr/projetos/EcoWatt');sys.path.insert(0,str(root/'docs'))
from extraction_poc_generation_development_v54 import Data,build_plan,sha,strict_json,field_map,ResourceInterval,CountedBridge,BoundedStructuralBridge,LocalOnlyExperiment,financial_equal,canonical
from extraction_poc_source_snapshot_v55 import DocumentSourceBridge

def main():
 p=build_plan(root);data=Data(root,p);donor=root/'backend/storage/app/private/phase-13.2/generation-development-v54';prior=strict_json((donor/'result.json').read_bytes());assert prior['status']=='completed_diagnostic';patterns=strict_json((donor/'patterns.json').read_bytes());assert len(patterns)==5
 for v in patterns.values():assert v['admission']=='grounded_generation_roundtrip' and v['asset_sha256']==p['asset_sha256'][v['generation_id']]
 ledger=root/'backend/storage/app/private/phase-13.2/usage.sqlite';before=sha(ledger.read_bytes());runtime=Path('/tmp/ecowatt-source-replay-v55');runtime.mkdir(mode=0o700);backend=CountedBridge(root);snapshot=DocumentSourceBridge(backend);bridge=BoundedStructuralBridge(snapshot,root);ex=LocalOnlyExperiment(data,bridge,runtime,None,code='source-snapshot-v55');ex.patterns=copy.deepcopy(patterns);rows=[]
 for case in sorted(data.documents.values(),key=lambda v:v['id']):
  if case['split']!='development':continue
  backend.deadline=time.monotonic()+90;start=time.monotonic();interval=ResourceInterval();index=len(backend.calls)
  try:snapshot.begin_document(data.path(case));result=ex.adaptive(case)
  finally:resources=interval.stop()
  elapsed=time.monotonic()-start;backend.deadline=None;calls=backend.calls[index:];exact=result.get('status')=='extracted' and field_map(result['invoice'])==field_map(data.references[case['id']]['invoice']);finance=financial_equal(bridge,result['invoice'],data.references[case['id']]['invoice']) if exact else False
  row={'document':case['id'],'split':case['split'],'format':case['format'],'status':result['status'],'reason':result.get('reason'),'exact':exact,'financial_equal':finance,'wall_seconds':str(elapsed),'resources':resources,'source_snapshot_hits':snapshot.hits,'source_calls':{mode:sum(c['mode']==mode for c in calls) for mode in ['text','ocr']},'local_attempts':result.get('local_attempts')};rows.append(row);print(json.dumps({k:row[k] for k in ['document','status','exact','wall_seconds','source_calls']}),flush=True)
  if result['status']=='extracted' and (not exact or not finance):raise ValueError('critical_error_accepted')
 assert before==sha(ledger.read_bytes())
 report={'version':'13.2-source-replay-v55','status':'completed_offline_diagnostic','rows':rows,'external_calls':0,'credentials_loaded':False,'evaluation_or_negative_assets_processed':False,'ledger_sha256_before':before,'ledger_sha256_after':before,'donor_patterns_sha256':sha((donor/'patterns.json').read_bytes()),'files_sha256':{name:sha((root/'docs'/name).read_bytes()) for name in ['extraction_poc_source_snapshot_v55.py','test_extraction_poc_source_snapshot_v55.py','extraction_poc_source_replay_v55.py']},'architecture_approved':False,'task_13_2_complete':False,'advance_13_3':False}
 dest=runtime/'result.json';dest.touch(mode=0o600);dest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'documents':len(rows),'exact':sum(r['exact'] for r in rows),'financial_equal':sum(r['financial_equal'] for r in rows),'external_calls':0}),flush=True)
if __name__=='__main__':main()
