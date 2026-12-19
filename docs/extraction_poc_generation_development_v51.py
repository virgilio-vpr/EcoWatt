"""Finite generation/development diagnostic; never reads evaluation or negative assets."""
import argparse,ast,base64,copy,json,sqlite3,time
from decimal import Decimal
from pathlib import Path
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import strict_json,StopRun
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_live_v2 import history_digest
from extraction_poc_pattern_correction_v50 import CandidateClient,request_payload,VERSION as CANDIDATE_VERSION
from extraction_poc_pattern_transport_v35 import CapturingGemini
from extraction_poc_pattern_pilot_v48 import LocalOnlyExperiment,financial_equal
from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_compare import field_map,Bridge
from extraction_poc_native_policy_v11 import native_complete,plain_single_page_pdf
from extraction_poc_resources_v2 import ResourceInterval

VERSION='13.2-generation-development-v51'
PLAN_FILE='phase-13.2-generation-development-plan-v51.json'
AUTH_FILE='phase-13.2-generation-development-authorization-v51.json'
INITIAL_ATTEMPTS=606
INITIAL_SHA='65abe3180addf69296a657d763ddc50cfa8b5764dad7609032bac0565e7bdd49'
APPROVED_CAPS={'global_provider':1100,'arm':600}
ASSETS=Path('/tmp/ecowatt-gen-dev-v43/assets')
MANIFEST=Path('/tmp/ecowatt-gen-dev-v43/manifest.json')
DONOR_ID='v11r2-family-01-case-01'
DONOR_DIR='backend/storage/app/private/phase-13.2/generation-development-v49'

def plan_id(plan):return sha(canonical(plan))

def frozen_files(root):
 pending=['extraction_poc_generation_development_v51','test_extraction_poc_generation_development_v51'];files={}
 while pending:
  module=pending.pop();path=Path(root)/'docs'/(module+'.py');name='docs/'+path.name
  if name in files or not path.is_file():continue
  body=path.read_bytes();files[name]=sha(body)
  for node in ast.walk(ast.parse(body)):
   if isinstance(node,ast.ImportFrom) and node.module:pending.append(node.module)
   elif isinstance(node,ast.Import):pending.extend(alias.name for alias in node.names)
 files['docs/extraction_poc_bridge.php']=sha((Path(root)/'docs/extraction_poc_bridge.php').read_bytes());return files

class Data:
 def __init__(self,root,plan):
  self.root=Path(root);self.assets=ASSETS;manifest=strict_json(MANIFEST.read_bytes())
  if sha(MANIFEST.read_bytes())!=plan['asset_manifest_sha256']:raise ValueError('manifest_changed')
  selected={row['id']:row for row in cases() if row['split'] in ['generation','development']}
  if len(selected)!=18 or set(selected)!=set(plan['asset_sha256']):raise ValueError('generation_development_only')
  self.documents={};self.references={}
  for row in manifest['documents']:
   if row['id'] not in selected or row['split'] not in ['generation','development']:raise ValueError('unexpected_asset_scope')
   case=copy.deepcopy(selected[row['id']]);case['asset_sha256']=plan['asset_sha256'][row['id']];self.documents[case['id']]=case;self.references[case['id']]={'invoice':case['reference']};self.path(case)
  if set(self.documents)!=set(selected):raise ValueError('missing_development_asset')
  self.manifest={'corpus_sha256':sha(canonical(plan['asset_sha256']))}
 def path(self,case):
  path=self.assets/(case['id']+'.pdf')
  if path.is_symlink() or not path.resolve().is_relative_to(self.assets.resolve()) or sha(path.read_bytes())!=case['asset_sha256']:raise ValueError('asset_changed_or_unsafe')
  return path
 def unused_pdf_part(self,case):return {'inlineData':{'mimeType':'application/pdf','data':base64.b64encode(self.path(case).read_bytes()).decode()}}

 def part(self,case):
  if not hasattr(self,'native_parts'):self.native_parts={}
  if case['id'] not in self.native_parts:
   source=getattr(self,'input_bridge',Bridge(self.root)).call('text',path=str(self.path(case)))
   if source.get('status')!='text' or not plain_single_page_pdf(self.path(case)) or not native_complete(source.get('text','')):raise ValueError('v51_complete_native_text_required')
   self.native_parts[case['id']]={'text':source['text']}
  return copy.deepcopy(self.native_parts[case['id']])

def build_plan(root):
 root=Path(root);p=strict_json((root/'docs'/PLAN_FILE).read_bytes())
 if p['version']!=VERSION or p['max_new_requests']!=4 or len(p['operations'])!=4 or p['files_sha256']!=frozen_files(root):raise ValueError('v51_code_or_plan_changed')
 if p['candidate_version']!=CANDIDATE_VERSION or p['approved_caps']!=APPROVED_CAPS or p['ledger_initial_attempts']!=INITIAL_ATTEMPTS or p['ledger_initial_sha256']!=INITIAL_SHA:raise ValueError('v51_limits_changed')
 if p['retry_authorized'] or not p['free_tier_only'] or not p['synthetic_only'] or p['paid_service_authorized'] or p['comparison_authorized'] or p['advance_13_3']:raise ValueError('v51_scope_changed')
 data=Data(root,p);generations=['v11r2-family-03-case-01','v11r2-family-04-case-01']
 if p['generation_documents']!=generations:raise ValueError('v51_generation_selection_changed')
 expected=[]
 for identifier in generations:
  identity=sha(canonical(request_payload(data.part(data.documents[identifier]),True)));expected.extend(['count:'+identity,'generate:'+identity])
 if expected!=p['operations']:raise ValueError('v51_payload_changed')
 for name,digest in p['donor_sha256'].items():
  if sha((root/DONOR_DIR/name).read_bytes())!=digest:raise ValueError('donor_changed')
 donor=strict_json((root/DONOR_DIR/'result.json').read_bytes())
 accepted={row['document'] for row in donor['rows'] if row['split']=='generation' and row['status']=='extracted' and row['exact'] and row['financial_equal'] and row['pattern_admitted']}
 if accepted!=set(p['donor_generation_documents']):raise ValueError('donor_not_accepted')
 return p

def execution_gate(root,p):
 path=Path(root)/'docs'/AUTH_FILE
 if not path.is_file():raise ValueError('v51_specific_or_continuation_authorization_required')
 auth=strict_json(path.read_bytes());standing=strict_json((Path(root)/'docs/phase-13.2-continuation-authorization-2026-12-12.json').read_bytes())
 if auth.get('plan_sha256')!=plan_id(p) or auth.get('authorized_by')!='user' or auth.get('max_new_requests')!=4 or auth.get('continuation_authorization')!='phase-13.2-continuation-authorization-2026-12-12.json' or standing.get('per_plan_confirmation_required') is not False or standing['approved_caps']!=APPROVED_CAPS:raise ValueError('v51_authorization_mismatch')
 return auth
class BatchLedger:
    def __init__(self, root, path, plan, auth, fixture=False):
        self.root, self.path = Path(root), Path(path).resolve(strict=True)
        real = (self.root / 'backend/storage/app/private/phase-13.2/usage.sqlite').resolve(strict=True)
        self.fixture = self.path != real
        if self.fixture:
            if not fixture or not self.path.is_relative_to(Path('/tmp')):
                raise ValueError('temporary_fixture_required')
        elif execution_gate(self.root, plan) != auth:
            raise ValueError('v51_authorization_required_before_ledger')
        self.plan, self.auth = plan, auth
        self.prefix = 'generation-development-v51:' + plan_id(plan) + ':'
        self.flag = self.prefix + 'state'
        self.db = sqlite3.connect(self.path, timeout=10)
        self.path.chmod(0o600)
        try:
            self.db.execute('BEGIN IMMEDIATE')
            if sha(self.path.read_bytes()) != INITIAL_SHA:
                raise ValueError('initial_pattern_pilot_v51_ledger_changed')
            if self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0] != INITIAL_ATTEMPTS:
                raise ValueError('initial_pattern_pilot_v51_attempt_count_changed')
            if self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone():
                raise ValueError('pattern_pilot_v51_ledger_has_pending_attempt')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?', ('paused',)).fetchone():
                raise ValueError('pattern_pilot_v51_ledger_paused')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?', (self.flag,)).fetchone():
                raise ValueError('pattern_pilot_v51_authorization_consumed')
            self.historical = history_digest(self.db, INITIAL_ATTEMPTS)
            self.db.execute('INSERT INTO flags(name,value) VALUES(?,?)',
                            (self.flag, json.dumps({'next': 0, 'pending': None, 'consumed': False})))
            self.db.commit()
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            self.db.close()
            raise

    def _state(self):
        row = self.db.execute('SELECT value FROM flags WHERE name=?', (self.flag,)).fetchone()
        return json.loads(row[0])

    def _save(self, state):
        self.db.execute('UPDATE flags SET value=? WHERE name=?', (json.dumps(state), self.flag))

    def reserve(self, operation, arm, method):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state = self._state()
            if state['consumed'] or state['pending'] is not None:
                raise ValueError('pattern_pilot_v51_consumed_or_pending')
            if state['next'] >= len(self.plan['operations']):
                raise ValueError('pattern_pilot_v51_call_limit')
            expected_method = ['countTokens', 'generateContent'][state['next'] % 2]
            expected_arm = ['shared_context', 'adaptive'][state['next'] % 2]
            if method != expected_method or arm != expected_arm:
                raise ValueError('pattern_pilot_v51_operation_method_conflict')
            if history_digest(self.db, INITIAL_ATTEMPTS) != self.historical:
                raise ValueError('pattern_pilot_v51_historical_rows_changed')
            expected_operation = self.prefix + self.plan['operations'][state['next']]
            if operation != expected_operation:
                raise ValueError('v51_operation_outside_frozen_order')
            total = self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
            by_arm = dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            shared = by_arm.get('shared_context', 0) + (1 if arm == 'shared_context' else 0)
            attribution = (shared + 1) // 2
            if total >= APPROVED_CAPS['global_provider']:
                raise ValueError('pattern_pilot_v51_global_cap')
            for measured in ['full', 'adaptive']:
                count = by_arm.get(measured, 0) + (1 if arm == measured else 0) + attribution
                if count > APPROVED_CAPS['arm']:
                    raise ValueError('pattern_pilot_v51_arm_cap')
            reserved = sum((Decimal(row[0]) for row in self.db.execute(
                'SELECT reserved_cost FROM attempts')), Decimal(0))
            cost = Decimal('0.0136') if method == 'generateContent' else Decimal(0)
            if reserved + cost > Decimal('15'):
                raise ValueError('pattern_pilot_v51_api_reserve')
            cursor = self.db.execute(
                'INSERT INTO attempts(operation,arm,method,created,reserved_cost) VALUES(?,?,?,?,?)',
                (operation, arm, method, time.time(), str(cost)))
            state['pending'] = cursor.lastrowid
            self._save(state)
            self.db.commit()
            return cursor.lastrowid, None
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            self.consume()
            raise

    def finish(self, identifier, result):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state = self._state()
            if state['pending'] != identifier or identifier <= INITIAL_ATTEMPTS:
                raise ValueError('pattern_pilot_v51_attempt_not_owned')
            success = result.get('http_status') == 200 and result.get('status') in [
                'counted', 'generated']
            cursor = self.db.execute(
                'UPDATE attempts SET result=? WHERE id=? AND id>? AND result IS NULL',
                (json.dumps(result), identifier, INITIAL_ATTEMPTS))
            if cursor.rowcount != 1:
                raise ValueError('pattern_pilot_v51_attempt_result_not_writable')
            state['next'] += 1
            state['pending'] = None
            if not success or state['next'] == len(self.plan['operations']):
                state['consumed'] = True
            self._save(state)
            self.db.commit()
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            raise

    def consume(self):
        self.db.execute('BEGIN IMMEDIATE')
        state = self._state()
        state['consumed'] = True
        self._save(state)
        self.db.commit()

    def close(self):
        self.db.close()


def prepare(root):
    root = Path(root)
    plan = build_plan(root)
    return {
        'status': 'pattern_pilot_v51_prepared',
        'external_calls': 0,
        'credentials_loaded': False,
        'plan_sha256': plan_id(plan),
        'generation_document': GENERATION_ID,
        'development_document': DEVELOPMENT_ID,
        'max_new_requests': 2,
        'retry_authorized': False,
        'execution_authorized': False,
        'compact_json_requested': True,
        'candidate_contract': plan['candidate_contract'],
        'count_complete_request': True,
        'wire_schema_policy': 'remove_array_bounds_keep_local_validation',
    }

def run(root,runtime,env_file):
 root=Path(root);runtime=Path(runtime);p=build_plan(root);auth=execution_gate(root,p);data=Data(root,p)
 if runtime.exists():raise ValueError('v51_fresh_runtime_required')
 runtime.mkdir(mode=0o700);ledger=None;transport=None;rows=[];status='stopped'
 try:
  ledger=BatchLedger(root,root/'backend/storage/app/private/phase-13.2/usage.sqlite',p,auth)
  transport=CapturingGemini(ledger,env_file,p,runtime);client=CandidateClient(transport);delegate=CountedBridge(root);bridge=BoundedStructuralBridge(delegate,root);experiment=LocalOnlyExperiment(data,bridge,runtime,client,code=plan_id(p));data.input_bridge=bridge
  donor=strict_json((root/DONOR_DIR/'result.json').read_bytes());patterns=strict_json((root/DONOR_DIR/'patterns.json').read_bytes())
  if any(entry['generation_id'] not in p['donor_generation_documents'] or entry['asset_sha256']!=p['asset_sha256'][entry['generation_id']] or entry['admission']!='grounded_generation_roundtrip' for entry in patterns.values()):raise ValueError('donor_origin_mismatch')
  experiment.patterns=copy.deepcopy(patterns)
  rows.extend({'document':identifier,'split':'generation','baseline_reused':True,'status':'extracted','exact':True,'financial_equal':True,'pattern_admitted':True,'new_external_calls':0} for identifier in p['donor_generation_documents'])
  for identifier in p['generation_documents']:
   delegate.deadline=transport.deadline=time.monotonic()+90;interval=ResourceInterval();started=time.monotonic()
   try:result=experiment.generate(data.documents[identifier],'adaptive',True)
   finally:resources=interval.stop()
   elapsed=time.monotonic()-started;delegate.deadline=None
   exact=result.get('status')=='extracted' and field_map(result['invoice'])==field_map(data.references[identifier]['invoice']);financial=financial_equal(bridge,result['invoice'],data.references[identifier]['invoice']) if exact else False
   row={'document':identifier,'split':'generation','status':result.get('status'),'reason':result.get('reason'),'diagnostic':result.get('diagnostic'),'exact':exact,'financial_equal':financial,'pattern_admitted':result.get('generation',{}).get('pattern_status')=='experimental_grounded_roundtrip_verified','generation':result.get('generation'),'wall_seconds':str(elapsed),'resources':resources};rows.append(row)
   print(json.dumps({k:row[k] for k in ['document','split','status','exact','pattern_admitted']}),flush=True)
   wire=result.get('generation',{})
   if wire.get('model_version')!=p['model_version'] or (ledger._state()['consumed'] and ledger._state()['next']<len(p['operations'])):raise ValueError('operational_stop_or_model_change')
   if result.get('status')=='extracted' and not exact:raise ValueError('accepted_generation_error_detected')
  experiment.client=None
  for case in sorted(data.documents.values(),key=lambda row:row['id']):
   if case['split']!='development':continue
   delegate.deadline=time.monotonic()+90;interval=ResourceInterval();started=time.monotonic()
   try:result=experiment.adaptive(case)
   finally:resources=interval.stop()
   elapsed=time.monotonic()-started;delegate.deadline=None;exact=result.get('status')=='extracted' and field_map(result['invoice'])==field_map(data.references[case['id']]['invoice']);financial=financial_equal(bridge,result['invoice'],data.references[case['id']]['invoice']) if exact else False
   row={'document':case['id'],'split':'development','format':case['format'],'status':result.get('status'),'reason':result.get('reason'),'exact':exact,'financial_equal':financial,'llm_used':result.get('llm_used'),'wall_seconds':str(elapsed),'resources':resources,'local_attempts':result.get('local_attempts')};rows.append(row)
   print(json.dumps({k:row[k] for k in ['document','split','status','exact']}),flush=True)
   if result.get('status')=='extracted' and not exact:raise ValueError('accepted_reuse_error_detected')
  status='completed_diagnostic'
 except (OSError,ValueError,KeyError,TypeError,ArithmeticError,StopRun,sqlite3.Error) as error:
  status='stopped_'+type(error).__name__
 finally:
  result={'version':VERSION,'status':status,'plan_sha256':plan_id(p),'rows':rows,'external_calls':transport.sent if transport else 0,'retry_performed':False,'architecture_approved':False,'task_13_2_complete':False,'advance_13_3':False}
  if ledger:
   ledger.consume();result['history_preserved']=history_digest(ledger.db,INITIAL_ATTEMPTS)==ledger.historical;result['ledger_attempts_after']=ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0];ledger.close();result['ledger_sha256_after']=sha(ledger.path.read_bytes())
  path=runtime/'result.json';path.touch(mode=0o600);path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'status':status,'external_calls':result['external_calls'],'documents':len(rows)}),flush=True)
 return 0 if status=='completed_diagnostic' else 1

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--execute',action='store_true');args=parser.parse_args();root=Path(__file__).resolve().parent.parent
 if args.execute:raise SystemExit(run(root,Path('/tmp/ecowatt-generation-development-v51'),Path('/mnt/c/Users/virgi/Documents/projetos/EcoWatt/.env')))
 p=build_plan(root);print(json.dumps({'status':'prepared','plan_sha256':plan_id(p),'external_calls':0,'credentials_loaded':False,'max_new_requests':4}))
