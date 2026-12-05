import contextlib
import copy
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import extraction_poc_pilot_live_v4 as live
from extraction_poc_local_v4 import VERSION, request_payload
from extraction_poc_runtime import StopRun


class PilotV4Test(unittest.TestCase):
    root = Path(__file__).resolve().parent.parent

    def test_plan_needs_new_limits_without_enabling_api(self):
        book = json.loads((self.root / 'docs/phase-13.2-offline-local-v4.json').read_text())['ledger_after']
        with patch.object(live, 'ledger_snapshot', return_value=book):
            plan = live.prepare_pilot(self.root, Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
        self.assertEqual(plan['projected_worst_case']['provider'], 413)
        self.assertEqual(plan['projected_worst_case']['attributed_by_arm'], {'full': 200, 'adaptive': 210})
        self.assertTrue(plan['explicit_limit_revision_required'])
        self.assertFalse(plan['external_execution_enabled'])
        self.assertFalse(plan['previous_pilot_authorization_reusable'])
        self.assertEqual(len(plan['documents']), 6)

    def test_payload_is_v4_for_both_generation_modes(self):
        for joint in [False, True]:
            client = object.__new__(live.PilotGemini)
            calls = []
            def call(operation, arm, method, payload):
                calls.append(payload)
                return {'status': 'counted', 'document_tokens': 560, 'duration_ms': 1} if method == 'countTokens' else {'status': 'generated'}
            client.call = call
            part = {'text': 'synthetic'}
            result = client.generate_candidate({'asset_sha256': 'source'}, part, joint, 'adaptive', 'test')
            self.assertEqual(calls[-1], request_payload(part, 560, joint)[0])
            self.assertEqual(result['candidate_version'], VERSION)

    def test_cumulative_and_stage_limits_are_persistent(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'usage.sqlite'
            db = sqlite3.connect(path)
            db.executescript('CREATE TABLE attempts(id INTEGER PRIMARY KEY,operation TEXT UNIQUE,arm TEXT,method TEXT,created REAL,reserved_cost TEXT,result TEXT); CREATE TABLE flags(name TEXT PRIMARY KEY,value TEXT);')
            for arm, count in [('full', 126), ('adaptive', 132), ('shared_context', 136), ('historical', 4)]:
                db.executemany('INSERT INTO attempts(operation,arm,method,created,reserved_cost,result) VALUES(?,?,?,?,?,?)',
                               [(arm + str(index), arm, 'historical', 0, '0.00', '{}') for index in range(count)])
            db.commit()
            auth = {'initial_attempts': 398, 'initial_rows_sha256': live.history_digest(db, 398)}
            db.close()
            ledger = live.PilotLedger(path, auth, 'fixture')
            try:
                for arm, method, count in [('shared_context', 'models.get', 1), ('shared_context', 'countTokens', 6),
                                           ('full', 'generateContent', 2), ('adaptive', 'generateContent', 6)]:
                    for index in range(count):
                        identifier, _ = ledger.reserve(arm + method + str(index), arm, method)
                        ledger.finish(identifier, {'status': 'ok'})
                self.assertEqual(ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0], 413)
                with self.assertRaises(StopRun):
                    ledger.reserve('extra', 'adaptive', 'generateContent')
                self.assertEqual(live.history_digest(ledger.db, 398), auth['initial_rows_sha256'])
            finally:
                ledger.db.close()

    def test_v4_admission_and_development_both_use_local_reader(self):
        measured = json.loads((self.root / 'docs/phase-13.2-correction-pilot-summary-v3.json').read_text())
        entry = next(iter(measured['experimental_patterns_not_promoted'].values()))
        manifest = json.loads((self.root / 'docs/phase-13.2-synthetic-manifest-v2.json').read_text())
        source = next(row for row in manifest['documents'] if row['id'] == entry['generation_id'])
        # Use the frozen accepted extraction, which includes the backend warnings.
        import gzip
        rows = json.loads(gzip.decompress((self.root / 'docs/phase-13.2-correction-pilot-results-v3.json.gz').read_bytes()))
        result = next(row['result'] for row in rows if row['arm'] == 'adaptive' and row['document_id'] == source['id'])
        checked = {**copy.deepcopy(result), 'method': 'ocr_pattern_v4', 'attempts': [], 'llm_used': False}
        with tempfile.TemporaryDirectory() as temporary:
            data = SimpleNamespace(path=lambda row: Path('/synthetic'))
            experiment = live.PilotExperiment(data, object(), temporary, object(), 'fixture')
            with patch.object(live, 'read_local', return_value=checked) as reader:
                key = experiment.admit_pattern(source, entry['pattern'], result)
                self.assertEqual(experiment.patterns[key]['local_adapter'], VERSION)
                development = {**source, 'split': 'development'}
                reused = experiment.adaptive(development)
                self.assertFalse(reused['llm_used'])
                self.assertEqual(reader.call_count, 2)
            with patch.object(live, 'read_local', return_value={'status':'rejected','reason':'native_ocr_conflict','attempts':[]}), \
                    patch.object(experiment, 'generate', side_effect=AssertionError('fallback forbidden on conflict')):
                self.assertEqual(experiment.adaptive(development)['reason'], 'native_ocr_conflict')

    def test_missing_authorization_stops_before_credentials(self):
        plan = {'scope': 'diagnostic', 'ledger_before': {'attempts': 398}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'docs').mkdir()
            (root / 'docs' / live.PLAN).write_text(json.dumps(plan))
            with patch.object(live, '__file__', str(root / 'docs/runner.py')), patch.object(live, 'prepare_pilot', return_value=plan), \
                    patch('sys.argv', ['runner','--execute']), patch.object(live, 'PilotLedger', side_effect=AssertionError('no write')), \
                    patch.object(live, 'PilotGemini', side_effect=AssertionError('no credentials')), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(live.main(), 1)
        self.assertIn('specific_v4_pilot_authorization_required_before_credentials', output.getvalue())

    def test_old_limits_or_missing_explicit_revision_cannot_authorize_pilot(self):
        plan = {'scope':'diagnostic','ledger_before':{'attempts':398}}
        valid = {'version':'13.2-correction-pilot-authorization-v4','authorized_by':'user','user_message':'authorized',
                 'scope':'diagnostic','plan_sha256':live.sha(live.canonical(plan)), 'limits':live.LIMITS,
                 'free_tier_confirmed':True,'paid_service_authorized':False,'real_documents_authorized':False,
                 'architecture_approved':False,'initial_attempts':398,'explicit_limit_revision_approved':True}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'docs').mkdir()
            (root / 'docs' / live.PLAN).write_text(json.dumps(plan))
            for update in [{'explicit_limit_revision_approved':False}, {'limits':{'provider':400,'arm':200}}]:
                (root / 'docs' / live.AUTH).write_text(json.dumps({**valid, **update}))
                with patch.object(live, 'prepare_pilot', return_value=plan), self.assertRaises(StopRun):
                    live.admission(root, root)


if __name__ == '__main__':
    unittest.main()
