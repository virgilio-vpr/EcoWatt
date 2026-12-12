"""The matrix must append 33 fixture attempts and preserve all 568 historical rows."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import extraction_poc_comparative_v21
from extraction_poc_matrix_v27 import Oracle
from extraction_poc_diagnostic_v29 import run,build_plan,validate_assets,raw_field_score
from extraction_poc_finite_ledger_v29 import FiniteLedger,INITIAL_SHA
from extraction_poc_diagnostic_transport_v29 import ProtectedTransport,RestProvider
from extraction_poc_live_v2 import history_digest
from test_extraction_poc_finite_diagnostic_v29 import fixture_book
ROOT=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent
BOOK=ROOT/'backend/storage/app/private/phase-13.2/usage.sqlite'

class ProtectedMatrixTests(unittest.TestCase):
    def setUp(self):self.real_before=hashlib.sha256(BOOK.read_bytes()).hexdigest()
    def tearDown(self):self.assertEqual(hashlib.sha256(BOOK.read_bytes()).hexdigest(),self.real_before)
    def fixture(self,folder,fault=None):
        path=Path(folder)/'usage.sqlite';path.write_bytes(fixture_book().read_bytes())
        ledger=FiniteLedger(ROOT,path,build_plan(ROOT),fixture=True)
        return ledger,ProtectedTransport(ledger,Oracle(ROOT,fault))
    def http_fixture(self,folder,invalid=False):
        path=Path(folder)/'usage.sqlite';path.write_bytes(fixture_book().read_bytes());p=build_plan(ROOT)
        ledger=FiniteLedger(ROOT,path,p,fixture=True);oracle=Oracle(ROOT);context={};http=[]
        class Response:
            status=200
            def __init__(self,data):self.data=data
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,*a):return json.dumps(self.data).encode()
        def opener(request,timeout):
            http.append(request.method)
            if request.method=='GET':return Response({'name':'models/gemini-3.5-flash-lite','supportedGenerationMethods':['generateContent','countTokens'],'inputTokenLimit':12000,'outputTokenLimit':4000})
            if request.full_url.endswith(':countTokens'):
                self.assertIn('generateContentRequest',json.loads(request.data));return Response({'totalTokens':100})
            reply=oracle('generate',context['cell'],context['payload'])
            return Response({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'not json' if invalid else json.dumps(reply['value'])}]}}],
                             'usageMetadata':{'promptTokenCount':100,'candidatesTokenCount':100,'thoughtsTokenCount':0},'modelVersion':'fixture-only'})
        class FixtureRest(RestProvider):
            def __call__(self,operation,cell,payload):
                context.update(cell=cell,payload=payload);return super().__call__(operation,cell,payload)
        provider=FixtureRest(ROOT,p,None,opener=opener,fixture_key='fixture-key',interval=0)
        return ledger,ProtectedTransport(ledger,provider),http
    def test_complete_http_to_ledger_to_matrix(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger,transport,http=self.http_fixture(folder)
            try:
                report=run(ROOT,'/tmp/ecowatt-v22/assets',Path(folder)/'journal',transport)
                self.assertEqual(report['completed_cells'],16);self.assertEqual(len(http),33)
                self.assertEqual(ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],601)
            finally:ledger.consume();ledger.close()
    def test_invalid_json_response_preserved_before_stop(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger,transport,http=self.http_fixture(folder,invalid=True)
            try:
                report=run(ROOT,'/tmp/ecowatt-v22/assets',Path(folder)/'journal',transport)
                self.assertEqual(report['stop_reason'],'provider_response_normalization_failed');self.assertEqual(len(http),3)
                row=json.loads(ledger.db.execute('SELECT result FROM attempts WHERE id=571').fetchone()[0])
                self.assertEqual(row['reply']['provider_response']['candidates'][0]['content']['parts'][0]['text'],'not json')
            finally:ledger.consume();ledger.close()
    def test_full_fixture_transaction(self):
        with tempfile.TemporaryDirectory() as folder:
            l,t=self.fixture(folder);prefix=l.historical
            try:
                report=run(ROOT,'/tmp/ecowatt-v22/assets',Path(folder)/'journal',t)
                self.assertEqual((report['requests'],report['completed_cells'],report['external_calls']),(33,16,0))
                self.assertEqual(l.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],601)
                self.assertEqual(history_digest(l.db,568),prefix)
                self.assertTrue(l._state()['consumed']);self.assertEqual(report['approved_caps'],{'global_provider':1100,'arm':600})
            finally:l.consume();l.close()
        self.assertEqual(hashlib.sha256(BOOK.read_bytes()).hexdigest(),self.real_before)
    def test_http_failure_consumes_without_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            def fault(op,c,p,r):return {**r,'http_status':503} if op=='generate' else r
            l,t=self.fixture(folder,fault)
            try:
                report=run(ROOT,'/tmp/ecowatt-v22/assets',Path(folder)/'journal',t)
                self.assertEqual(report['requests'],3);self.assertEqual(report['status'],'stopped')
                self.assertEqual(l.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],571)
                self.assertTrue(l._state()['consumed'])
            finally:l.consume();l.close()
    def test_semantic_rejection_does_not_repair_or_borrow_calls(self):
        with tempfile.TemporaryDirectory() as folder:
            def fault(op,c,p,r):
                if op=='generate' and c['task']=='classification':
                    item=next((i for i in r['value']['rows'] if i['item_type']=='reactive_energy_excess'),None)
                    if item:item['item_type']='active_consumption'
                return r
            l,t=self.fixture(folder,fault)
            try:
                report=run(ROOT,'/tmp/ecowatt-v22/assets',Path(folder)/'journal',t)
                self.assertEqual(report['requests'],33);self.assertEqual(report['status'],'completed_with_rejections')
                self.assertFalse(any(o['invoice_admitted'] for o in report['outcomes']))
            finally:l.consume();l.close()
    def test_execute_cli_blocks_before_key_or_real_ledger(self):
        if (ROOT/'docs/phase-13.2-diagnostic-execution-authorization-v29.json').is_file():self.skipTest('Real authorization present; tests never invoke an authorized live CLI.')
        p=subprocess.run([sys.executable,str(ROOT/'docs/extraction_poc_diagnostic_v29.py'),'--execute','--env-file','/tmp/key-must-not-be-read'],capture_output=True,text=True)
        self.assertNotEqual(p.returncode,0);self.assertIn('specific_diagnostic_execution_authorization_required_before_credentials',p.stdout)
        self.assertEqual(hashlib.sha256(BOOK.read_bytes()).hexdigest(),self.real_before)
    def test_missing_assets_block_before_credentials(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):validate_assets(ROOT,folder)
    def test_known_synthetic_asset_hashes_verified(self):self.assertEqual(validate_assets(ROOT,'/tmp/ecowatt-v22/assets'),4)
    def test_raw_precision_preserves_fields_before_admission(self):
        rows=Oracle(ROOT).reference['documents'][0]['expected_classification'];observed=json.loads(json.dumps(rows))
        observed[0]['item_type']='active_consumption';r=raw_field_score(rows,observed)
        self.assertEqual(r['expected_fields'],70);self.assertEqual(r['correct_by_field']['item_type'],13)
        self.assertEqual(r['correct_by_field']['slot'],14);self.assertFalse(r['invoice_admitted'])
    def test_raw_missing_fields_keep_denominator(self):
        rows=Oracle(ROOT).reference['documents'][0]['expected_classification'];r=raw_field_score(rows,[])
        self.assertEqual(r['expected_fields'],70);self.assertTrue(all(n==0 for n in r['correct_by_field'].values()))
    def test_current_code_is_bound_to_plan(self):
        p=build_plan(ROOT)
        self.assertIn('docs/extraction_poc_finite_ledger_v29.py',p['files_sha256'])
        self.assertEqual(len(p['operations']),33);self.assertFalse(p['comparison_authorized'])
if __name__=='__main__':unittest.main()
