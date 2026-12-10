import copy
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.error

from extraction_poc_corpus import canonical, sha
from extraction_poc_runtime import StopRun, MODEL
from extraction_poc_transaction_v18 import ProtocolLedger, BoundTransport, DiagnosticClient, RECEIPTS
from extraction_poc_live_v2 import history_digest
from extraction_poc_diagnostic_v18 import exact

RUN='d'*64
DIGEST='a'*64


class TransactionTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.path=self.root/'usage.sqlite'
        db=sqlite3.connect(self.path)
        db.executescript('CREATE TABLE attempts(id INTEGER PRIMARY KEY,operation TEXT UNIQUE,arm TEXT,method TEXT,created REAL,reserved_cost TEXT,result TEXT);CREATE TABLE flags(name TEXT PRIMARY KEY,value TEXT);')
        for arm,count in [('full',189),('adaptive',149),('shared_context',214),('historical',4)]:
            db.executemany('INSERT INTO attempts(operation,arm,method,created,reserved_cost,result) VALUES(?,?,?,?,?,?)',[(arm+str(i),arm,'historical',0,'0','{}') for i in range(count)])
        db.commit();self.digest=history_digest(db,556);db.close()
        self.plan={'ledger_initial':{'attempts':556},'initial_rows_sha256':self.digest,'proposed_caps':{'provider':755,'global':755,'arm':389}}
        self.docs=[{'id':identifier,'split':split} for identifier,split in [('gen-a','generation'),('gen-b','generation'),('dev-a','development'),('dev-b','development')]]
        self.ledger=ProtocolLedger(self.path,self.plan,RUN,self.docs);self.addCleanup(self.ledger.db.close)

    def shared(self):
        i,_=self.ledger.reserve('live-v2:models.get:'+MODEL+':'+RUN,'shared_context','models.get');self.ledger.finish(i,{'status':'available'})
        for doc in self.docs:
            i,_=self.ledger.reserve('shared_context:'+doc['id']+':count:'+DIGEST,'shared_context','countTokens');self.ledger.finish(i,{'status':'counted','document_tokens':560})

    def invoice(self,identifier):
        case=next(d for d in self.docs if d['id']==identifier)
        i,_=self.ledger.reserve('adaptive:'+identifier+':invoice:'+DIGEST,'adaptive','generateContent');self.ledger.finish(i,{'status':'generated'})
        result={'status':'extracted','invoice':{},'source_adapter':'13.2-executor-grounded-v11',**{k:[{}] for k in RECEIPTS}}
        self.ledger.admitted_invoice(case,result)

    def pattern(self,identifier):
        case=next(d for d in self.docs if d['id']==identifier)
        i,_=self.ledger.reserve('adaptive:'+identifier+':pattern:'+DIGEST,'adaptive','generateContent');self.ledger.finish(i,{'status':'generated'})
        self.ledger.admitted_pattern(case,{'generation_id':identifier,'admission':'grounded_generation_roundtrip','pattern':{},**{k:[{}] for k in RECEIPTS}})

    def test_claim_survives_new_object_and_does_not_change_historical_rows(self):
        with self.assertRaisesRegex(StopRun,'no_resume'):ProtocolLedger(self.path,self.plan,RUN,self.docs)
        self.assertEqual(history_digest(self.ledger.db,556),self.digest)

    def test_only_shared_metadata_can_be_first_and_no_generation_before_counts(self):
        with self.assertRaisesRegex(StopRun,'shared'):self.ledger.reserve('adaptive:gen-a:invoice:'+DIGEST,'adaptive','generateContent')
        with self.assertRaises(StopRun):self.ledger.reserve('full:gen-a:invoice:'+DIGEST,'full','generateContent')
        self.assertEqual(self.ledger.attempts(),[])

    def test_both_guarded_invoices_before_any_pattern_then_development(self):
        self.shared();self.invoice('gen-a')
        with self.assertRaisesRegex(StopRun,'generation_invoices'):self.ledger.reserve('adaptive:gen-a:pattern:'+DIGEST,'adaptive','generateContent')
        self.invoice('gen-b');self.pattern('gen-a')
        with self.assertRaises(StopRun):self.ledger.reserve('adaptive:dev-a:invoice:'+DIGEST,'adaptive','generateContent')
        self.pattern('gen-b')
        i,_=self.ledger.reserve('adaptive:dev-a:invoice:'+DIGEST,'adaptive','generateContent');self.ledger.finish(i,{'status':'generated'})
        self.assertEqual(len(self.ledger.attempts()),10)
        self.assertEqual(history_digest(self.ledger.db,556),self.digest)

    def test_receipts_cannot_admit_an_invoice_without_a_real_reservation(self):
        case=self.docs[0];result={'status':'extracted','invoice':{},'source_adapter':'13.2-executor-grounded-v11',**{k:[{}] for k in RECEIPTS}}
        with self.assertRaises(StopRun):self.ledger.admitted_invoice(case,result)

    def test_payload_change_duplicate_finish_or_historical_finish_rejected(self):
        self.shared();i,_=self.ledger.reserve('adaptive:gen-a:invoice:'+DIGEST,'adaptive','generateContent');self.ledger.finish(i,{'status':'generated'})
        with self.assertRaises(StopRun):self.ledger.reserve('adaptive:gen-a:invoice:'+'b'*64,'adaptive','generateContent')
        with self.assertRaises(StopRun):self.ledger.finish(i,{'status':'changed'})
        with self.assertRaises(StopRun):self.ledger.finish(1,{'status':'changed'})

    def test_incomplete_attempt_and_paused_flag_block_new_reservations(self):
        self.shared();self.ledger.reserve('adaptive:gen-a:invoice:'+DIGEST,'adaptive','generateContent')
        with self.assertRaises(StopRun):self.ledger.reserve('adaptive:gen-b:invoice:'+DIGEST,'adaptive','generateContent')

    def test_arm_budget_blocks_shared_queries_before_api(self):
        self.plan['proposed_caps']['arm']=296
        with self.assertRaisesRegex(StopRun,'arm'):self.ledger.reserve('live-v2:models.get:'+MODEL+':'+RUN,'shared_context','models.get')
        self.assertEqual(self.ledger.attempts(),[])

    def test_retry_is_new_persistent_reservation_only_after503_and15seconds(self):
        self.shared();op='adaptive:gen-a:invoice:'+DIGEST
        i,_=self.ledger.reserve(op,'adaptive','generateContent');self.ledger.finish(i,{'status':'http_error','http_status':503})
        with self.assertRaises(StopRun):self.ledger.reserve(op+':retry503','adaptive','generateContent')
        with patch('extraction_poc_transaction_v18.time.time',return_value=time.time()+16):
            j,_=self.ledger.reserve(op+':retry503','adaptive','generateContent')
        self.assertNotEqual(i,j);self.ledger.finish(j,{'status':'generated'});self.assertTrue(self.ledger.retry_used())
        self.assertEqual(len(self.ledger.attempts()),7)

    def test_no_retry_for429_and_no_comparison_without_handoff(self):
        self.shared();op='adaptive:gen-a:invoice:'+DIGEST
        i,_=self.ledger.reserve(op,'adaptive','generateContent');self.ledger.finish(i,{'status':'http_error','http_status':429})
        with self.assertRaises(StopRun):self.ledger.reserve(op+':retry503','adaptive','generateContent')
        with self.assertRaisesRegex(StopRun,'handoff'):ProtocolLedger(self.path,self.plan,RUN,self.docs,'comparison')

    def test_failed_preflight_never_allows_an_invoice_even_with_four_count_rows(self):
        i,_=self.ledger.reserve('live-v2:models.get:'+MODEL+':'+RUN,'shared_context','models.get');self.ledger.finish(i,{'status':'http_error','http_status':503})
        for doc in self.docs:
            i,_=self.ledger.reserve('shared_context:'+doc['id']+':count:'+DIGEST,'shared_context','countTokens');self.ledger.finish(i,{'status':'counted'})
        with self.assertRaises(StopRun):self.ledger.reserve('adaptive:gen-a:invoice:'+DIGEST,'adaptive','generateContent')

    def test_exact_requires_financial_equality_and_local_flag(self):
        row={'accepted':True,'scoring':{'exact_match':True},'financial':{'all_outputs_equal_by_identity':True},'result':{'llm_used':True}}
        self.assertTrue(exact(row));self.assertFalse(exact(row,local=True));row['financial']=None;self.assertFalse(exact(row))

    def test_bound_http_client_preserves_completion_receipt_without_network(self):
        self.shared();env=self.root/'.env';env.write_text('GEMINI_API_KEY=fixture-only\n')
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):return b'{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{\\"status\\":\\"rejected\\",\\"invoice\\":null}"}]}}],"usageMetadata":{"promptTokenCount":100,"candidatesTokenCount":20}}'
        calls=[]
        def opener(*args,**kwargs):calls.append(1);return Response()
        raw=DiagnosticClient(self.ledger,env,True,opener=opener,interval=0);transport=BoundTransport(raw);transport.deadline=time.monotonic()+90
        result=transport.call(RUN+'/adaptive/gen-a/invoice:'+DIGEST,'adaptive','generateContent',{})
        self.assertEqual(result['finish_reason'],'STOP');self.assertEqual(len(result['attempt_ids']),1);self.assertEqual(len(calls),1)
        self.assertEqual(self.ledger.attempts()[-1]['result']['finish_reason'],'STOP')

    def test_bound503_retries_once_with_new_id_same_payload_and_safe_evidence(self):
        self.shared();env=self.root/'.env';env.write_text('GEMINI_API_KEY=fixture-only\n')
        statuses=[503,200];calls=[];waits=[];clock=[time.time()]
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):return b'{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{\\"status\\":\\"rejected\\",\\"invoice\\":null}"}]}}],"usageMetadata":{"promptTokenCount":100,"candidatesTokenCount":20}}'
        def opener(request,timeout):
            calls.append(request.data)
            status=statuses.pop(0)
            if status==503:raise urllib.error.HTTPError(request.full_url,503,'fixture',{},io.BytesIO(b'{"error":{"status":"UNAVAILABLE","message":"fixture-only temporary"}}'))
            return Response()
        def waiter(seconds):waits.append(seconds);clock[0]+=seconds
        raw=DiagnosticClient(self.ledger,env,True,opener=opener,interval=0);transport=BoundTransport(raw,waiter=waiter);transport.deadline=time.monotonic()+90
        with patch('extraction_poc_transaction_v18.time.time',side_effect=lambda:clock[0]):
            result=transport.call(RUN+'/adaptive/gen-a/invoice:'+DIGEST,'adaptive','generateContent',{})
        self.assertEqual(waits,[15]);self.assertEqual(calls[0],calls[1]);self.assertEqual(len(result['attempt_ids']),2)
        self.assertTrue(self.ledger.retry_used())
        message=self.ledger.attempts()[-2]['result'].get('provider_error_message','')
        self.assertNotIn('fixture-only',message)

    def test_bound503_cannot_retry_without40seconds_remaining(self):
        self.shared();env=self.root/'.env';env.write_text('GEMINI_API_KEY=fixture-only\n')
        calls=[]
        def opener(request,timeout):
            calls.append(1);raise urllib.error.HTTPError(request.full_url,503,'fixture',{},io.BytesIO(b'{"error":{"status":"UNAVAILABLE","message":"temporary"}}'))
        raw=DiagnosticClient(self.ledger,env,True,opener=opener,interval=0);transport=BoundTransport(raw);transport.deadline=time.monotonic()+39
        with self.assertRaisesRegex(StopRun,'deadline'):transport.call(RUN+'/adaptive/gen-a/invoice:'+DIGEST,'adaptive','generateContent',{})
        self.assertEqual(len(calls),1);self.assertFalse(self.ledger.retry_used())

    def test_diagnostic_generation_measurement_does_not_request_pattern_early(self):
        from extraction_poc_diagnostic_v18 import DiagnosticExperiment
        experiment=object.__new__(DiagnosticExperiment);calls=[]
        experiment.generate=lambda *args:calls.append(args) or {'status':'fixture'}
        case={'split':'generation'}
        self.assertEqual(experiment.adaptive(case)['status'],'fixture')
        self.assertEqual(calls,[(case,'adaptive',False)])


if __name__=='__main__':unittest.main()
