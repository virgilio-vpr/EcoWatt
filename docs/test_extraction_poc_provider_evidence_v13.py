import io
import json
import sqlite3
import unittest
import urllib.error

from extraction_poc_provider_evidence_v13 import DiagnosticClient, safe_evidence
from extraction_poc_runtime import StopRun
import test_extraction_poc_pilot_v12 as pilot_tests


class ProviderEvidenceTest(unittest.TestCase):
    def setUp(self):
        # Independent fixtures; never open the actual private usage ledger.
        self.fixture=pilot_tests.PilotSafetyTest(methodName='test_provider_503_stops_after_one_reserved_request_without_retry')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.ledger=self.fixture.ledger;self.env=self.fixture.env

    def client(self, code, body):
        calls=[]
        def unavailable(request,timeout):
            calls.append(request.full_url)
            raise urllib.error.HTTPError(request.full_url,code,'unavailable',{},io.BytesIO(body))
        return DiagnosticClient(self.ledger,self.env,True,opener=unavailable,interval=0),calls

    def saved(self):
        return json.loads(self.ledger.db.execute('SELECT result FROM attempts WHERE id=541').fetchone()[0])

    def test_503_keeps_safe_body_in_own_namespace_and_does_not_retry(self):
        body=json.dumps({'error':{'status':'UNAVAILABLE','message':'Temporary failure with fixture-only-not-a-real-key'}}).encode()
        client,calls=self.client(503,body)
        with self.assertRaises(StopRun):client.call('one','adaptive','generateContent',{'contents':[]})
        saved=self.saved()
        self.assertEqual(saved['http_status'],503)
        self.assertEqual(saved['provider_error_status'],'UNAVAILABLE')
        self.assertNotIn('fixture-only-not-a-real-key',saved['provider_error_message'])
        self.assertIn('[redacted]',saved['provider_error_message'])
        self.assertEqual(len(calls),1)
        self.assertEqual(self.ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],541)
        from extraction_poc_live_v2 import history_digest
        self.assertEqual(history_digest(self.ledger.db,540),self.fixture.digest)

    def test_400_also_preserves_error_despite_historical_lookup_mismatch(self):
        client,calls=self.client(400,b'{"error":{"status":"INVALID_ARGUMENT","message":"Bad schema"}}')
        with self.assertRaises(StopRun):client.call('bad','adaptive','generateContent',{'contents':[]})
        self.assertEqual(self.saved()['provider_error_status'],'INVALID_ARGUMENT')
        self.assertEqual(len(calls),1)

    def test_malformed_or_absent_body_does_not_invent_a_cause(self):
        client,calls=self.client(503,b'not-json')
        with self.assertRaises(StopRun):client.call('empty','adaptive','generateContent',{'contents':[]})
        self.assertNotIn('provider_error_message',self.saved())
        self.assertEqual(self.saved()['http_status'],503)
        self.assertEqual(len(calls),1)

    def test_optional_evidence_failure_still_raises_original_stop(self):
        client,calls=self.client(503,b'{"error":{"status":"UNAVAILABLE","message":"Down"}}')
        def failed(*args):raise sqlite3.OperationalError('fixture write failed')
        client._persist_error_evidence=failed
        with self.assertRaisesRegex(StopRun,'pilot_provider_failure_no_retry'):
            client.call('stopped','adaptive','generateContent',{'contents':[]})
        self.assertEqual(self.saved()['http_status'],503)
        self.assertEqual(len(calls),1)

    def test_safe_fields_are_bounded_and_status_is_not_arbitrary_text(self):
        evidence=safe_evidence({'provider_error_status':'UNAVAILABLE\nsecret','provider_error_message':'key\n'+('x'*3000)},'key')
        self.assertNotIn('provider_error_status',evidence)
        self.assertEqual(len(evidence['provider_error_message']),2000)
        self.assertNotIn('\n',evidence['provider_error_message'])
        self.assertTrue(evidence['provider_error_message'].startswith('[redacted]'))


if __name__=='__main__':unittest.main()
