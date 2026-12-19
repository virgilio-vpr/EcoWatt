"""Finite multi-document transport on a temporary ledger, no network or real credential."""
import copy,io,json,shutil,tempfile,unittest
from pathlib import Path
from extraction_poc_generation_development_v56 import (build_plan,Data,BatchLedger,execution_gate,INITIAL_ATTEMPTS,INITIAL_SHA)
from extraction_poc_pattern_transport_v35 import CapturingGemini
from extraction_poc_pattern_correction_v52 import CandidateClient
from extraction_poc_corpus import sha
from extraction_poc_live_v2 import history_digest
from test_extraction_poc_pattern_correction_v52 import fixture52 as wire_fixture
ROOT=Path(__file__).resolve().parent.parent
class Reply(io.BytesIO):status=200
class GenerationDevelopmentV53Tests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='ecowatt-v56-fixture-');self.addCleanup(self.temp.cleanup);self.folder=Path(self.temp.name);self.plan=build_plan(ROOT);self.path=self.folder/'usage.sqlite';shutil.copyfile(ROOT/'backend/storage/app/private/phase-13.2/usage.sqlite',self.path)
 def ledger(self):
  ledger=BatchLedger(ROOT,self.path,self.plan,{},fixture=True);self.addCleanup(ledger.close);return ledger
 def test_all_18_assets_are_gen_dev_and_donor_is_same_file(self):
  data=Data(ROOT,self.plan);self.assertEqual(len(data.documents),18);self.assertEqual({r['split'] for r in data.documents.values()},{'generation','development'});self.assertEqual(len(self.plan['fallback_documents']),7)
 def test_auth_missing_before_ledger_or_credential(self):
  before=sha((ROOT/'backend/storage/app/private/phase-13.2/usage.sqlite').read_bytes())
  with self.assertRaises(ValueError):execution_gate(ROOT,self.plan)
  self.assertEqual(sha((ROOT/'backend/storage/app/private/phase-13.2/usage.sqlite').read_bytes()),before)
 def test_exact_fourteen_mock_operations_preserve_initial_prefix(self):
  data=Data(ROOT,self.plan);ledger=self.ledger();runtime=self.folder/'runtime';runtime.mkdir(mode=0o700);calls=[]
  def opener(request,timeout):
   calls.append(request);self.assertLessEqual(timeout,25)
   if request.full_url.endswith(':countTokens'):body={'totalTokens':2500}
   else:
    case=data.documents[self.plan['fallback_documents'][(len(calls)-1)//2]];value=wire_fixture(case,False)
    body={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(value,separators=(',',':'))}]}}],'usageMetadata':{'promptTokenCount':2500,'candidatesTokenCount':3000,'totalTokenCount':5500},'modelVersion':self.plan['model_version']}
   return Reply(json.dumps(body).encode())
  transport=CapturingGemini(ledger,'/no/credential',self.plan,runtime,opener=opener,fixture_key='synthetic-v56-key');client=CandidateClient(transport)
  for identifier in self.plan['fallback_documents']:
   case=data.documents[identifier];reply=client.generate_candidate(case,data.part(case),False,'adaptive','fixture');self.assertEqual(reply['status'],'generated',reply.get('local_errors'))
  self.assertEqual(len(calls),14);self.assertTrue(ledger._state()['consumed']);self.assertIsNone(ledger._state()['pending']);self.assertEqual(history_digest(ledger.db,INITIAL_ATTEMPTS),ledger.historical);self.assertEqual(ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],INITIAL_ATTEMPTS+14)
  with self.assertRaises(ValueError):ledger.reserve(ledger.prefix+self.plan['operations'][0],'shared_context','countTokens')
  self.assertEqual(len(calls),14)
 def test_wrong_operation_consumes_only_phase_without_appending(self):
  ledger=self.ledger()
  with self.assertRaises(ValueError):ledger.reserve(ledger.prefix+'count:'+'0'*64,'shared_context','countTokens')
  self.assertTrue(ledger._state()['consumed']);self.assertEqual(ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],INITIAL_ATTEMPTS)
 def test_failed_count_stops_and_cannot_borrow_next_document(self):
  ledger=self.ledger();identifier,_=ledger.reserve(ledger.prefix+self.plan['operations'][0],'shared_context','countTokens');ledger.finish(identifier,{'status':'http_error','http_status':503});self.assertTrue(ledger._state()['consumed'])
  with self.assertRaises(ValueError):ledger.reserve(ledger.prefix+self.plan['operations'][1],'adaptive','generateContent')
 def test_operations_are_seven_count_generation_pairs(self):
  for index in range(0,14,2):self.assertEqual(self.plan['operations'][index].split(':')[1],self.plan['operations'][index+1].split(':')[1])
  self.assertEqual(len(set(self.plan['operations'])),14)
if __name__=='__main__':unittest.main()
