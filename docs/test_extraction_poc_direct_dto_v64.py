import io,json,copy,sqlite3,shutil,tempfile,unittest
from pathlib import Path
from extraction_poc_contract import validate_schema
from extraction_poc_direct_dto_v64 import (request_payload,INSTRUCTION,EXTRACTION_SCHEMA,validate_extraction,local_schema,build_plan,BatchLedger,INITIAL_ATTEMPTS,history_digest,sha,canonical,MODEL,CapturingGemini,execution_gate,CASE_ID,cases)
ROOT=Path(__file__).resolve().parent.parent
class Reply(io.BytesIO):status=200
class DirectDtoTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='ecowatt-dto62-fixture-');self.addCleanup(self.temp.cleanup);self.folder=Path(self.temp.name)
    def test_clean_prompt_and_schema_use_direct_existing_dto(self):
        payload=request_payload(b'synthetic-fixture');props=payload['generationConfig']['responseJsonSchema']['properties'];invoice=props['invoice']['anyOf'][0]['properties'];self.assertEqual(set(props),{'status','invoice'});self.assertEqual(set(invoice),set(EXTRACTION_SCHEMA['properties']['invoice']['anyOf'][0]['properties']));self.assertIn('items',invoice)
        for obsolete in ['pattern.rows','pattern.signature','pattern_anchor','billed_items','REDE V','REPRESENTACAO DE REDE']:self.assertNotIn(obsolete,INSTRUCTION)
        self.assertNotIn('systemInstruction',payload);self.assertEqual(payload['generationConfig']['maxOutputTokens'],4000)
    def test_existing_contract_accepts_all_gen_dev_references_without_value_changes(self):
        for case in cases():
            if case['split'] not in ['generation','development']:continue
            raw={'status':'extracted','invoice':copy.deepcopy(case['reference'])};before=copy.deepcopy(raw);validate_schema(raw,local_schema());validate_extraction(raw);self.assertEqual(raw,before)
    def test_wrong_technical_price_and_missing_quantity_are_refused(self):
        case=next(c for c in cases() if c['id']==CASE_ID)
        for key,value in [('unit_price_taxed','1.00000'),('quantity',None)]:
            raw={'status':'extracted','invoice':copy.deepcopy(case['reference'])};row=next(i for i in raw['invoice']['items'] if i['item_type']=='metered_demand');row[key]=value
            with self.assertRaises(ValueError):validate_extraction(raw)
    def test_demand_unit_is_kw_even_when_quantity_is_null(self):
        case=next(c for c in cases() if c['split']=='development' and c['id']=='v11r2-family-03-case-03');raw={'status':'extracted','invoice':copy.deepcopy(case['reference'])};row=next(i for i in raw['invoice']['items'] if i['item_type']=='idle_demand');self.assertIsNone(row['quantity']);self.assertEqual(row['unit'],'kW');validate_schema(raw,local_schema());row['unit']=None
        with self.assertRaises(ValueError):validate_schema(raw,local_schema())
    def ledger(self):
        plan=build_plan(ROOT);path=self.folder/'usage.sqlite';shutil.copyfile(ROOT/'backend/storage/app/private/phase-13.2/usage.sqlite',path);ledger=BatchLedger(ROOT,path,plan,{},fixture=True);self.addCleanup(ledger.close);return plan,ledger
    def test_two_mock_calls_append_only_and_phase_cannot_repeat(self):
        plan,ledger=self.ledger();runtime=self.folder/'runtime';runtime.mkdir(mode=0o700);case=next(c for c in cases() if c['id']==CASE_ID);calls=[]
        def opener(request,timeout):
            calls.append(request);self.assertLessEqual(timeout,25)
            body={'totalTokens':3500} if request.full_url.endswith(':countTokens') else {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'status':'extracted','invoice':case['reference']})}]}}],'usageMetadata':{'promptTokenCount':3500,'candidatesTokenCount':2500,'totalTokenCount':6000},'modelVersion':MODEL}
            return Reply(json.dumps(body).encode())
        client=CapturingGemini(ledger,'/no/real/credential',plan,runtime,opener=opener,fixture_key='synthetic-dto62-fixture-key');client.call(ledger.prefix+plan['operations'][0],'shared_context','countTokens',{'fixture':True});reply=client.call(ledger.prefix+plan['operations'][1],'full','generateContent',{'fixture':True});self.assertEqual(reply['value']['invoice'],case['reference']);self.assertEqual(len(calls),2);self.assertEqual(history_digest(ledger.db,INITIAL_ATTEMPTS),ledger.historical);self.assertEqual(ledger.db.execute('select count(*) from attempts').fetchone()[0],INITIAL_ATTEMPTS+2)
        with self.assertRaises(ValueError):ledger.reserve(ledger.prefix+plan['operations'][0],'shared_context','countTokens')
        self.assertEqual(len(calls),2)
    def test_count_failure_consumes_phase_without_generation(self):
        plan,ledger=self.ledger();n,_=ledger.reserve(ledger.prefix+plan['operations'][0],'shared_context','countTokens');ledger.finish(n,{'status':'http_error','http_status':503})
        with self.assertRaises(ValueError):ledger.reserve(ledger.prefix+plan['operations'][1],'full','generateContent')
        self.assertEqual(ledger.db.execute('select count(*) from attempts').fetchone()[0],INITIAL_ATTEMPTS+1)
    def test_missing_authorization_cannot_touch_ledger_or_credential(self):
        plan=build_plan(ROOT);book=ROOT/'backend/storage/app/private/phase-13.2/usage.sqlite';before=sha(book.read_bytes())
        with self.assertRaises(OSError):execution_gate(self.folder,plan)
        self.assertEqual(sha(book.read_bytes()),before)
if __name__=='__main__':unittest.main()
