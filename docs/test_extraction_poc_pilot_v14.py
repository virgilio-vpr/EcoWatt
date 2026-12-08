import contextlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.error

import extraction_poc_pilot_v14 as pilot
from extraction_poc_runtime import StopRun


class RevisedPilotTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.path=self.root/'usage.sqlite';db=sqlite3.connect(self.path)
        db.executescript('CREATE TABLE attempts(id INTEGER PRIMARY KEY,operation TEXT UNIQUE,arm TEXT,method TEXT,created REAL,reserved_cost TEXT,result TEXT);CREATE TABLE flags(name TEXT PRIMARY KEY,value TEXT);')
        for arm,count in [('full',189),('adaptive',144),('shared_context',209),('historical',4)]:
            db.executemany('INSERT INTO attempts(operation,arm,method,created,reserved_cost,result) VALUES(?,?,?,?,?,?)',
                           [(arm+str(i),arm,'historical',0,'0.00','{}') for i in range(count)])
        db.commit();self.digest=pilot.history_digest(db,546);db.close()
        self.plan={'ledger_initial':{'attempts':546},'initial_rows_sha256':self.digest}
        self.ledger=pilot.PilotLedger(self.path,self.plan,'fixture');self.addCleanup(self.ledger.db.close)
        self.env=self.root/'.env';self.env.write_text('GEMINI_API_KEY=fixture-not-real\n')

    def client(self, responses):
        calls=[];waits=[]
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):
                return b'{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{\\"status\\":\\"rejected\\",\\"invoice\\":null}"}]}}],"usageMetadata":{"promptTokenCount":100,"candidatesTokenCount":20}}'
        def opener(request,timeout):
            calls.append(request.data)
            status=responses.pop(0)
            if status!=200:
                raise urllib.error.HTTPError(request.full_url,status,'fixture',{},io.BytesIO(b'{"error":{"status":"UNAVAILABLE","message":"temporary fixture-not-real"}}'))
            return Response()
        client=pilot.PilotClient(self.ledger,self.env,True,opener=opener,interval=0,waiter=waits.append)
        client.deadline=time.monotonic()+90
        return client,calls,waits

    def test_one_503_recovery_records_both_attempts_and_same_payload(self):
        client,calls,waits=self.client([503,200])
        result=client.call('one','adaptive','generateContent',{'contents':[]})
        self.assertEqual(result['status'],'generated');self.assertEqual(result['finish_reason'],'STOP')
        self.assertEqual(waits,[15]);self.assertEqual(len(calls),2);self.assertEqual(calls[0],calls[1])
        rows=self.ledger.db.execute('SELECT operation,result FROM attempts WHERE id>546 ORDER BY id').fetchall()
        self.assertTrue(rows[1][0].endswith(':retry503'))
        self.assertEqual(json.loads(rows[0][1])['http_status'],503)
        self.assertNotIn('fixture-not-real',json.loads(rows[0][1])['provider_error_message'])
        self.assertEqual(pilot.history_digest(self.ledger.db,546),self.digest)

    def test_second_503_stops_and_new_client_cannot_obtain_another_retry(self):
        client,calls,waits=self.client([503,503])
        with self.assertRaises(StopRun):client.call('one','adaptive','generateContent',{})
        self.assertEqual(len(calls),2);self.assertEqual(waits,[15])
        another,other_calls,other_waits=self.client([503])
        with self.assertRaises(StopRun):another.call('two','adaptive','generateContent',{})
        self.assertEqual(len(other_calls),1);self.assertEqual(other_waits,[])
        self.assertEqual(self.ledger.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ?',('%:retry503',)).fetchone()[0],1)

    def test_400_429_and_count_503_are_not_retried(self):
        for index,status in enumerate([400,503]):
            client,calls,waits=self.client([status])
            arm,method=('adaptive','generateContent') if status==400 else ('shared_context','countTokens')
            with self.assertRaises(StopRun):client.call(str(index),arm,method,{})
            self.assertEqual(len(calls),1);self.assertEqual(waits,[])
        client,calls,waits=self.client([429])
        with self.assertRaises(StopRun):client.call('quota','adaptive','generateContent',{})
        self.assertEqual(len(calls),1);self.assertEqual(waits,[])
        self.assertIsNotNone(self.ledger.db.execute("SELECT 1 FROM flags WHERE name='paused'").fetchone())

    def test_transport_timeout_is_not_retried(self):
        calls=[];waits=[]
        def timeout(request,timeout):
            calls.append(request.full_url)
            raise TimeoutError('fixture timeout')
        client=pilot.PilotClient(self.ledger,self.env,True,opener=timeout,interval=0,waiter=waits.append)
        client.deadline=time.monotonic()+90
        with self.assertRaises(StopRun):client.call('timeout','adaptive','generateContent',{})
        self.assertEqual(len(calls),1);self.assertEqual(waits,[])
        self.assertFalse(self.ledger.retry_used())

    def test_extra_slot_cannot_be_used_for_a_fifth_base_generation(self):
        for i in range(4):
            identifier,_=self.ledger.reserve('base'+str(i),'adaptive','generateContent')
            self.ledger.finish(identifier,{'status':'generated'})
        with self.assertRaises(StopRun):self.ledger.reserve('fifth','adaptive','generateContent')
        self.assertFalse(self.ledger.retry_used())

    def test_insufficient_document_deadline_stops_before_wait_or_extra_request(self):
        client,calls,waits=self.client([503])
        client.deadline=time.monotonic()+35
        with self.assertRaisesRegex(StopRun,'exceeds_document_deadline'):
            client.call('deadline','adaptive','generateContent',{})
        self.assertEqual(len(calls),1);self.assertEqual(waits,[])
        self.assertFalse(self.ledger.retry_used())

    def test_retry_reservation_requires_503_and_cannot_replace_interrupted_attempt(self):
        with self.assertRaises(StopRun):self.ledger.reserve('missing:retry503','adaptive','generateContent')
        identifier,_=self.ledger.reserve('pending','adaptive','generateContent')
        with self.assertRaises(StopRun):self.ledger.reserve('pending:retry503','adaptive','generateContent')
        self.ledger.finish(identifier,{'status':'http_error','http_status':400})
        with self.assertRaises(StopRun):self.ledger.reserve('pending:retry503','adaptive','generateContent')

    def test_ten_request_cap_and_projected_attribution_include_failed_attempt(self):
        for method,count in [('models.get',1),('countTokens',4)]:
            for i in range(count):
                identifier,_=self.ledger.reserve(method+str(i),'shared_context',method)
                self.ledger.finish(identifier,{'status':'available' if method=='models.get' else 'counted'})
        for i in range(4):
            identifier,_=self.ledger.reserve('gen'+str(i),'adaptive','generateContent')
            self.ledger.finish(identifier,{'status':'http_error','http_status':503})
        identifier,_=self.ledger.reserve('gen0:retry503','adaptive','generateContent')
        self.ledger.finish(identifier,{'status':'generated'})
        with self.assertRaises(StopRun):self.ledger.reserve('eleven','adaptive','generateContent')
        with self.assertRaises(StopRun):self.ledger.reserve('full','full','generateContent')
        counts=dict(self.ledger.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
        self.assertEqual(sum(counts.values()),556)
        self.assertEqual(counts['full']+(counts['shared_context']+1)//2,296)
        self.assertEqual(counts['adaptive']+(counts['shared_context']+1)//2,256)
        self.assertEqual(pilot.history_digest(self.ledger.db,546),self.digest)

    def test_missing_authorization_blocks_before_credentials_and_ledger(self):
        (self.root/'docs').mkdir();(self.root/'docs'/pilot.PLAN).write_text('{}')
        with patch.object(pilot,'__file__',str(self.root/'docs/runner.py')),patch('sys.argv',['runner','--execute']), \
             patch.object(pilot,'PilotClient',side_effect=AssertionError('credential forbidden')), \
             patch.object(pilot,'PilotLedger',side_effect=AssertionError('ledger forbidden')),contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(pilot.main(),1)
        self.assertIn('specific_pilot_authorization_required_before_credentials',output.getvalue())

    def test_release_metadata_uses_new_proposed_caps_instead_of_inherited_v11_limits(self):
        (self.root/'docs').mkdir()
        (self.root/'docs'/pilot.PLAN).write_text(json.dumps({'retry_policy':{'max_extra_per_run':1}}))
        (self.root/'docs'/pilot.AUTH).write_text('{}')
        with patch.object(pilot,'previous_fingerprint',return_value={'files_sha256':{},'limits':{'arm':294,'new_requests':181}}):
            release=pilot.fingerprint(self.root)
        self.assertEqual(release['limits'],{'new_requests':10,'provider':588,'arm':296,'global_requests':600})
        self.assertEqual(release['retry_policy']['max_extra_per_run'],1)

    def test_old_broad_authorization_does_not_approve_new_cap_or_retry_policy(self):
        (self.root/'docs').mkdir();plan={}
        (self.root/'docs'/pilot.PLAN).write_text(json.dumps(plan))
        auth={'authorized_by':'user','user_message':'fixture broad approval','plan_sha256':pilot.sha(pilot.canonical(plan)),
              'free_tier_confirmed':True,'real_documents_authorized':False,'paid_service_authorized':False}
        (self.root/'docs'/pilot.AUTH).write_text(json.dumps(auth))
        with self.assertRaisesRegex(StopRun,'specific_pilot_authorization_invalid'):
            pilot.admission(self.root,self.root)


if __name__=='__main__':unittest.main()
