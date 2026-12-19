"""Exercise the authorized limits and preflight with an isolated ledger and fake transport."""

from contextlib import closing
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import extraction_poc_corpus as corpus
import extraction_poc_live_v2 as live
from extraction_poc_runtime import Ledger, StopRun
from test_extraction_poc_exploratory_gate import exploratory_fixture

ROOT=Path(__file__).resolve().parent.parent


def fixture(root):
    assets,path,_,_=exploratory_fixture(root)
    path.unlink()
    shutil.copyfile(ROOT/'docs/phase-13.2-gemini-synthetic-results.json',root/'docs/phase-13.2-gemini-synthetic-results.json')
    shutil.copyfile(ROOT/'docs/extraction_poc_live_v2.py',root/'docs/extraction_poc_live_v2.py')
    book=Ledger(path,root)
    for index,arm in enumerate(['full']*60+['adaptive']*60+['shared_context']*60):
        book.db.execute('INSERT INTO attempts(operation,arm,method,created,reserved_cost,result) VALUES(?,?,?,?,?,?)',
                        ('fixture-'+str(index),arm,'generateContent' if arm!='shared_context' else 'countTokens',0,'0','{}'))
    book.db.commit()
    auth=json.loads((ROOT/'docs'/live.AUTH).read_text())
    auth['reference_files_sha256']=json.loads((root/'docs'/live.REVIEW).read_text())['files_sha256']
    auth['technical_review_sha256']=corpus.sha((root/'docs'/live.REVIEW).read_bytes())
    auth['protocol_amendment_sha256']=corpus.sha((root/'docs'/live.PROTOCOL).read_bytes())
    auth['ledger_initial_rows_sha256']=live.history_digest(book.db,184)
    book.db.close()
    (root/'docs'/live.AUTH).write_text(json.dumps(auth))
    (root/'.env').write_text('GEMINI_API_KEY=unit-test-placeholder\n')
    return assets,path,auth


class Response(io.BytesIO):
    status=200


class LiveAdmissionTest(unittest.TestCase):
    def test_authorized_limits_preserve_all_184_historical_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            assets,path,auth=fixture(root)
            data,verified,before=live.admission(root,assets,path)
            self.assertEqual(before['attempts'],184)
            book=live.AuthorizedLedger(path,root,verified)
            try:
                self.assertEqual(book.max_requests,400)
                self.assertEqual(book.max_arm,200)
                self.assertEqual(live.history_digest(book.db,184),auth['ledger_initial_rows_sha256'])
                identifier,_=book.reserve('new-attempt','full','generateContent')
                book.finish(identifier,{'status':'mock'})
                self.assertEqual(book.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],185)
            finally:book.db.close()

    def test_pending_or_unbounded_authorization_cannot_load_a_key(self):
        for key,value in [('external_round_authorized',False),('paid_service_authorized',True),('limits',{'provider':401,'arm':200})]:
            with self.subTest(key=key),tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                assets,path,auth=fixture(root)
                auth[key]=value
                (root/'docs'/live.AUTH).write_text(json.dumps(auth))
                with self.assertRaises(StopRun):live.admission(root,assets,path)

    def test_reset_or_modified_history_is_refused_and_missing_book_is_not_created(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            assets,path,auth=fixture(root)
            with closing(__import__('sqlite3').connect(path)) as db:
                db.execute('UPDATE attempts SET result=? WHERE id=?',('changed',1))
                db.commit()
            with self.assertRaisesRegex(StopRun,'historical_usage_ledger_changed'):
                live.admission(root,assets,path)
            missing=root/'absent.sqlite'
            with self.assertRaises(StopRun):live.AuthorizedLedger(missing,root,auth)
            self.assertFalse(missing.exists())

    def test_arm_limit_includes_shared_preflight_and_provider_limit_is_400(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            _,path,auth=fixture(root)
            book=live.AuthorizedLedger(path,root,auth)
            try:
                identifier,_=book.reserve('preflight','shared_context','models.get')
                book.finish(identifier,{'status':'mock'})
                for index in range(109):
                    identifier,_=book.reserve('full-'+str(index),'full','generateContent')
                    book.finish(identifier,{'status':'mock'})
                with self.assertRaisesRegex(StopRun,'persistent_budget_limit'):
                    book.reserve('full-too-many','full','generateContent')
                self.assertEqual(book.db.execute("SELECT COUNT(*) FROM attempts WHERE arm='full'").fetchone()[0],169)
            finally:book.db.close()

    def test_model_preflight_is_counted_once_cached_and_contains_no_credential(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            _,path,auth=fixture(root)
            book=live.AuthorizedLedger(path,root,auth)
            calls=[]
            def opener(request,timeout):
                calls.append(request)
                return Response(json.dumps({'name':'models/'+live.MODEL,'version':'test-version',
                                            'supportedGenerationMethods':['generateContent','countTokens'],
                                            'inputTokenLimit':12000,'outputTokenLimit':4000}).encode())
            try:
                client=live.LiveGemini(book,root/'.env',True,opener=opener,interval=0)
                result=client.preflight('mock-freeze')
                self.assertEqual(result['status'],'available')
                self.assertFalse(result['billing_independently_verified'])
                self.assertEqual(client.preflight('mock-freeze'),result)
                self.assertEqual(len(calls),1)
                self.assertNotIn('unit-test-placeholder',json.dumps(result))
                self.assertEqual(book.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0],185)
            finally:book.db.close()

    def test_quota_stop_remains_persistent_without_retry(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            _,path,auth=fixture(root)
            book=live.AuthorizedLedger(path,root,auth)
            calls=[]
            def opener(request,timeout):
                calls.append(1)
                raise urllib.error.HTTPError('https://example.invalid',429,'mock',{},io.BytesIO(b'{}'))
            try:
                client=live.LiveGemini(book,root/'.env',True,opener=opener,interval=0)
                with self.assertRaises(StopRun):client.call('mock-quota','full','generateContent',{})
                with self.assertRaises(StopRun):client.call('after-quota','full','generateContent',{})
                self.assertEqual(len(calls),1)
                self.assertIsNotNone(book.db.execute("SELECT value FROM flags WHERE name='paused'").fetchone())
            finally:book.db.close()


if __name__=='__main__':unittest.main()
