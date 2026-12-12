"""Temporary ledger append-only tests and injected HTTP; never use real credentials/network."""
import copy
import io
import os
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import urllib.error
import extraction_poc_comparative_v21
from extraction_poc_finite_ledger_v29 import FiniteLedger,execution_gate,INITIAL,INITIAL_SHA
from extraction_poc_diagnostic_transport_v29 import wire_request,normalized_reply,RestProvider,ProtectedTransport,usage_bound
from extraction_poc_live_v2 import history_digest
ROOT=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent
BOOK=ROOT/'backend/storage/app/private/phase-13.2/usage.sqlite'

def fixture_book():
    cache=Path('/tmp/ecowatt-v29-initial-568-fixture.sqlite')
    if not cache.is_file() and hashlib.sha256(BOOK.read_bytes()).hexdigest()==INITIAL_SHA:
        with open(cache,'xb',opener=lambda path,flags:os.open(path,flags,0o600)) as stream:stream.write(BOOK.read_bytes())
    if cache.is_file() and hashlib.sha256(cache.read_bytes()).hexdigest()==INITIAL_SHA:return cache
    raise unittest.SkipTest('Original 568-row private fixture unavailable; never reset the live ledger for tests.')


def plan():
    cells=['cell-'+str(i) for i in range(16)]
    return {'max_new_requests':33,'matrix_cells':cells,'operations':['metadata']+[c+s for c in cells for s in [':count',':generate']]}

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.real_before=hashlib.sha256(BOOK.read_bytes()).hexdigest();baseline=fixture_book()
        self.folder=tempfile.TemporaryDirectory();self.path=Path(self.folder.name)/'usage.sqlite';self.path.write_bytes(baseline.read_bytes());self.ledger=None
    def tearDown(self):
        if self.ledger:self.ledger.close()
        self.folder.cleanup();self.assertEqual(hashlib.sha256(BOOK.read_bytes()).hexdigest(),self.real_before)
    def open(self,p=None):
        self.ledger=FiniteLedger(ROOT,self.path,p or plan(),fixture=True);return self.ledger
    def test_append_only_33_and_no_replay(self):
        ledger=self.open();before=history_digest(ledger.db,568)
        for op in plan()['operations']:
            method='models.get' if op=='metadata' else 'countTokens' if op.endswith(':count') else 'generateContent'
            identifier=ledger.reserve(op,method);ledger.finish(identifier,{'success':True})
        self.assertEqual(ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],601)
        self.assertEqual(history_digest(ledger.db,568),before)
        with self.assertRaises(ValueError):ledger.reserve('metadata','models.get')
    def test_real_ledger_blocked_before_execution_authorization(self):
        with self.assertRaises(ValueError):FiniteLedger(ROOT,BOOK,plan())
    def test_cap_approval_is_not_execution_approval(self):
        with self.assertRaises(ValueError):execution_gate(ROOT,plan())
    def test_out_of_order_consumes_without_attempt(self):
        l=self.open()
        with self.assertRaises(ValueError):l.reserve('cell-0:generate','generateContent')
        self.assertEqual(l.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],568)
        with self.assertRaises(ValueError):l.reserve('metadata','models.get')
    def test_method_conflict_consumes(self):
        l=self.open()
        with self.assertRaises(ValueError):l.reserve('metadata','generateContent')
    def test_failure_consumes_and_cannot_retry(self):
        l=self.open();identifier=l.reserve('metadata','models.get');l.finish(identifier,{'success':False})
        with self.assertRaises(ValueError):l.reserve('cell-0:count','countTokens')
        self.assertEqual(l.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],569)
    def test_historical_result_cannot_be_finished(self):
        l=self.open()
        with self.assertRaises(ValueError):l.finish(1,{'success':True})
    def test_same_plan_cannot_be_claimed_twice(self):
        self.open();self.ledger.close();self.ledger=None
        with self.assertRaises(ValueError):FiniteLedger(ROOT,self.path,plan(),fixture=True)
    def test_changed_initial_file_blocks(self):
        c=sqlite3.connect(self.path);c.execute("INSERT INTO flags(name,value) VALUES('fixture-extra','x')");c.commit();c.close()
        with self.assertRaises(ValueError):self.open()
    def test_stage_cannot_be_changed_to_33_generations(self):
        p=plan();p['operations']=['g'+str(i) for i in range(33)]
        with self.assertRaises(ValueError):self.open(p)
    def test_pending_attempt_requires_audit(self):
        l=self.open();l.reserve('metadata','models.get')
        with self.assertRaises(ValueError):l.reserve('metadata','models.get')
    def test_bridge_finishes_error_without_leaking_message(self):
        l=self.open()
        def broken(*args):raise TimeoutError('mock sensitive detail')
        transport=ProtectedTransport(l,broken)
        with self.assertRaises(TimeoutError):transport('metadata',{}, {})
        result=l.db.execute('SELECT result FROM attempts WHERE id=569').fetchone()[0]
        self.assertNotIn('sensitive',result);self.assertIn('TimeoutError',result)

class WireTests(unittest.TestCase):
    def test_outer_invalid_json_is_preserved(self):
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,*a):return b'not JSON'
        provider=RestProvider(ROOT,plan(),None,opener=lambda *a,**k:Response(),fixture_key='fixture-key',interval=0)
        r=provider('metadata',{},{});self.assertEqual(r['normalization_error'],'provider_outer_json_invalid')
        self.assertEqual(r['provider_body_utf8'],'not JSON');self.assertEqual(len(r['provider_body_sha256']),64)
    def test_model_version_change_is_not_silent(self):
        versions=iter(['fixture-version-one','fixture-version-two'])
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,*a):return json.dumps({'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{}'}]}}],
                                               'usageMetadata':{'promptTokenCount':1,'candidatesTokenCount':1,'thoughtsTokenCount':0},'modelVersion':next(versions)}).encode()
        provider=RestProvider(ROOT,plan(),None,opener=lambda *a,**k:Response(),fixture_key='fixture-key',interval=0)
        self.assertNotIn('normalization_error',provider('generate',{},{}))
        self.assertEqual(provider('generate',{}, {})['normalization_error'],'provider_model_version_changed')
    def test_http_error_redacts_fixture_key_without_retry(self):
        calls=[]
        def opener(request,timeout):
            calls.append(request)
            raise urllib.error.HTTPError(request.full_url,503,'error',None,io.BytesIO(b'fixture-key error'))
        provider=RestProvider(ROOT,plan(),None,opener=opener,fixture_key='fixture-key',interval=0)
        reply=provider('metadata',{},{});self.assertEqual(len(calls),1);self.assertEqual(reply['http_status'],503)
        self.assertNotIn('fixture-key',reply['error_message'])
    def test_metadata_insufficient_capacity_is_unavailable(self):
        value={'name':'models/gemini-3.5-flash-lite','supportedGenerationMethods':['generateContent','countTokens'],'inputTokenLimit':12000,'outputTokenLimit':3999}
        self.assertFalse(normalized_reply('metadata',value)['available'])
    def test_count_includes_entire_generate_request(self):
        payload={'contents':[{'parts':[{'text':'source'}]}],'generationConfig':{'maxOutputTokens':4000}}
        method,url,body=wire_request('count',payload)
        self.assertEqual(body['generateContentRequest']['generationConfig'],payload['generationConfig'])
        self.assertEqual(body['generateContentRequest']['model'],'models/gemini-3.5-flash-lite')
        self.assertEqual(method,'POST');self.assertTrue(url.endswith(':countTokens'))
    def test_omitted_thoughts_kept_unknown_with_reported_total_bound(self):
        usage=usage_bound({'promptTokenCount':1447,'candidatesTokenCount':1870,'totalTokenCount':3317})
        self.assertIsNone(usage['thinking_tokens']);self.assertEqual(usage['output_including_thinking_bound'],1870)
        self.assertEqual(usage['accounting_basis'],'reported_total_minus_prompt_upper_bound')
    def test_inconsistent_total_rejected(self):
        with self.assertRaises(ValueError):usage_bound({'promptTokenCount':100,'candidatesTokenCount':100,'totalTokenCount':199})
    def test_unplanned_tool_tokens_rejected(self):
        with self.assertRaises(ValueError):usage_bound({'promptTokenCount':1,'candidatesTokenCount':1,'thoughtsTokenCount':0,'toolUsePromptTokenCount':1,'totalTokenCount':3})
    def test_missing_thought_usage_is_not_fabricated_zero(self):
        r=normalized_reply('generate',{'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"status":"abstained","rows":[]}'}]}}],
                                        'usageMetadata':{'promptTokenCount':2,'candidatesTokenCount':3}})
        self.assertIsNone(r['usage']['thinking_tokens'])
    def test_multiple_candidates_rejected(self):
        with self.assertRaises(ValueError):normalized_reply('generate',{'candidates':[{},{}]})
    def test_thought_text_not_treated_as_answer(self):
        with self.assertRaises(ValueError):normalized_reply('generate',{'candidates':[{'content':{'parts':[{'text':'private reasoning','thought':True}]}}]})
    def test_real_key_requires_finite_authorization(self):
        with self.assertRaises(ValueError):RestProvider(ROOT,plan(),'/tmp/nonexistent-real-key')
    def test_injected_http_never_puts_key_in_url(self):
        calls=[]
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,*a):return b'{"totalTokens":42}'
        def opener(request,timeout):calls.append(request);self.assertLessEqual(timeout,25);return Response()
        provider=RestProvider(ROOT,plan(),None,opener=opener,fixture_key='fixture-key',interval=0)
        result=provider('count',{}, {'contents':[]});self.assertEqual(result['input_tokens'],42)
        self.assertNotIn('fixture-key',calls[0].full_url)
    def test_fixture_key_cannot_open_real_network(self):
        with self.assertRaises(ValueError):RestProvider(ROOT,plan(),None,fixture_key='fixture-key')
if __name__=='__main__':unittest.main()
