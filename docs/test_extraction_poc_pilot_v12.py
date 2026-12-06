import contextlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import extraction_poc_pilot_v12 as pilot
from extraction_poc_runtime import StopRun


class PilotSafetyTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.path=self.root/'usage.sqlite';db=sqlite3.connect(self.path)
        db.executescript('CREATE TABLE attempts(id INTEGER PRIMARY KEY,operation TEXT UNIQUE,arm TEXT,method TEXT,created REAL,reserved_cost TEXT,result TEXT);CREATE TABLE flags(name TEXT PRIMARY KEY,value TEXT);')
        for arm,count in [('full',188),('adaptive',144),('shared_context',204),('historical',4)]:
            db.executemany('INSERT INTO attempts(operation,arm,method,created,reserved_cost,result) VALUES(?,?,?,?,?,?)',
                           [(arm+str(i),arm,'historical',0,'0.00','{}') for i in range(count)])
        db.commit();self.digest=pilot.history_digest(db,540);db.close()
        self.plan={'ledger_initial':{'attempts':540},'initial_rows_sha256':self.digest}
        self.ledger=pilot.PilotLedger(self.path,self.plan,'fixture')
        self.addCleanup(self.ledger.db.close)
        self.env=self.root/'.env';self.env.write_text('GEMINI_API_KEY=fixture-only-not-a-real-key\n')

    def test_ten_requests_include_failed_calls_and_preserve_historical_rows(self):
        for arm,method,count in [('shared_context','models.get',1),('shared_context','countTokens',4),('full','generateContent',1),('adaptive','generateContent',4)]:
            for i in range(count):
                identifier,_=self.ledger.reserve(arm+method+str(i),arm,method)
                self.ledger.finish(identifier,{'status':'http_error','http_status':503})
        self.assertEqual(self.ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],550)
        self.assertEqual(pilot.history_digest(self.ledger.db,540),self.digest)
        with self.assertRaises(StopRun):self.ledger.reserve('extra','adaptive','generateContent')
        _,cached=self.ledger.reserve('shared_contextcountTokens0','shared_context','countTokens')
        self.assertEqual(cached['http_status'],503)
        counts=dict(self.ledger.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
        self.assertEqual(counts['full']+(counts['shared_context']+1)//2,294)
        self.assertEqual(counts['adaptive']+(counts['shared_context']+1)//2,253)

    def test_changed_historical_row_is_rejected_before_network(self):
        self.ledger.db.execute("UPDATE attempts SET result='{} ' WHERE id=1")
        self.ledger.db.commit()
        with self.assertRaisesRegex(StopRun,'historical_ledger_changed'):
            pilot.PilotLedger(self.path,self.plan,'changed')

    def test_stage_caps_block_extra_full_and_extra_counts(self):
        for i in range(4):
            identifier,_=self.ledger.reserve(str(i),'shared_context','countTokens');self.ledger.finish(identifier,{'status':'counted'})
        with self.assertRaises(StopRun):self.ledger.reserve('fifth','shared_context','countTokens')
        identifier,_=self.ledger.reserve('one','full','generateContent');self.ledger.finish(identifier,{'status':'generated'})
        with self.assertRaises(StopRun):self.ledger.reserve('two','full','generateContent')

    def test_unresolved_reservation_prevents_another_request(self):
        self.ledger.reserve('interrupted','adaptive','generateContent')
        with self.assertRaises(StopRun):self.ledger.reserve('next','adaptive','generateContent')
        with self.assertRaises(StopRun):self.ledger.reserve('interrupted','adaptive','generateContent')

    def test_missing_specific_approval_blocks_main_before_credentials_or_ledger(self):
        (self.root/'docs').mkdir()
        (self.root/'docs'/pilot.PLAN).write_text('{}')
        with patch.object(pilot,'__file__',str(self.root/'docs/runner.py')),patch('sys.argv',['runner','--execute']), \
             patch.object(pilot,'PilotClient',side_effect=AssertionError('key forbidden')), \
             patch.object(pilot,'PilotLedger',side_effect=AssertionError('write forbidden')),contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(pilot.main(),1)
        self.assertIn('specific_pilot_authorization_required_before_credentials',output.getvalue())

    def test_changed_reviewed_candidate_blocks_before_ledger_read(self):
        (self.root/'docs').mkdir()
        source=Path(__file__).resolve().parent
        plan=json.loads((source/pilot.PLAN).read_text())
        (self.root/'docs'/pilot.PLAN).write_text(json.dumps(plan))
        auth={'authorized_by':'user','user_message':'fixture approval','plan_sha256':pilot.sha(pilot.canonical(plan)),
              'paid_service_authorized':False,'real_documents_authorized':False,'free_tier_confirmed':True}
        (self.root/'docs'/pilot.AUTH).write_text(json.dumps(auth))
        (self.root/'docs'/'extraction_poc_pilot_v12.py').write_text('changed code')
        with patch.object(pilot,'ledger_snapshot',side_effect=AssertionError('ledger forbidden')):
            with self.assertRaisesRegex(StopRun,'reviewed_pilot_candidate_changed'):
                pilot.admission(self.root,self.root)

    def test_completion_reason_is_saved_without_accepting_truncation(self):
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):return json.dumps({'candidates':[{'finishReason':'MAX_TOKENS','content':{'parts':[{'text':'{incomplete'}]}}],
                                                  'usageMetadata':{'candidatesTokenCount':3984}}).encode()
        client=pilot.PilotClient(self.ledger,self.env,True,opener=lambda request,timeout:Response(),interval=0)
        result=client.call('generated','adaptive','generateContent',{'contents':[]})
        self.assertEqual(result['finish_reason'],'MAX_TOKENS')
        self.assertEqual(result['status'],'rejected_incomplete_or_blocked')
        saved=json.loads(self.ledger.db.execute('SELECT result FROM attempts WHERE id=541').fetchone()[0])
        self.assertEqual(saved['finish_reason'],'MAX_TOKENS')
        self.assertEqual(pilot.history_digest(self.ledger.db,540),self.digest)

    def test_provider_503_stops_after_one_reserved_request_without_retry(self):
        calls=[]
        def unavailable(request,timeout):
            calls.append(request.full_url)
            raise urllib.error.HTTPError(request.full_url,503,'unavailable',{},io.BytesIO(b'{}'))
        client=pilot.PilotClient(self.ledger,self.env,True,opener=unavailable,interval=0)
        with self.assertRaises(StopRun):client.call('failure','adaptive','generateContent',{'contents':[]})
        self.assertEqual(len(calls),1)
        saved=json.loads(self.ledger.db.execute('SELECT result FROM attempts WHERE id=541').fetchone()[0])
        self.assertEqual(saved['http_status'],503)


if __name__=='__main__':unittest.main()
