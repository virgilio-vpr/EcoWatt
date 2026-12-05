import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import extraction_poc_pilot_live_v3 as live
from extraction_poc_correction_v3 import request_payload, VERSION
from extraction_poc_runtime import StopRun


class PilotV3Test(unittest.TestCase):
    root = Path(__file__).resolve().parent.parent
    assets = Path('/tmp/ecowatt-13.2-synthetic-corpus-v2')

    def test_current_plan_fits_provider_and_exact_adaptive_limit(self):
        archived_book = json.loads((self.root / 'docs' / live.PLAN).read_text())['ledger_before']
        with patch('extraction_poc_pilot_v2.ledger_snapshot', return_value=archived_book):
            plan = live.prepare_pilot(self.root, self.assets)
        self.assertEqual(plan['projected_worst_case']['provider'], 398)
        self.assertEqual(plan['projected_worst_case']['attributed_by_arm'], {'full': 194, 'adaptive': 200})
        self.assertEqual(plan['candidate_version'], VERSION)
        self.assertFalse(plan['previous_pilot_authorization_reusable'])
        self.assertFalse(plan['external_execution_enabled'])
        self.assertEqual(len(plan['documents']), 6)

    def test_generation_sends_v3_payload_for_both_modes_without_credentials(self):
        for pattern in [False, True]:
            calls = []
            client = object.__new__(live.PilotGemini)
            def call(operation, arm, method, payload):
                calls.append((operation, arm, method, payload))
                return {'status': 'counted', 'document_tokens': 560, 'duration_ms': 1} if method == 'countTokens' else {'status': 'generated', 'value': {'status': 'rejected', 'invoice': None}}
            client.call = call
            part = {'text': 'synthetic source'}
            result = client.generate_candidate({'asset_sha256': 'fixed'}, part, pattern, 'adaptive', 'unique')
            expected, upper = request_payload(part, 560, pattern)
            self.assertEqual(calls[-1][3], expected)
            self.assertEqual(result['input_upper_bound'], upper)
            self.assertEqual(result['candidate_version'], VERSION)
            self.assertEqual([row[2] for row in calls], ['countTokens', 'generateContent'])

    def test_token_overflow_or_failed_count_prevents_generation(self):
        for response in [{'status': 'counted', 'document_tokens': 12000, 'duration_ms': 1}, {'status': 'http_error'}]:
            client = object.__new__(live.PilotGemini)
            with patch.object(client, 'call', return_value=response) as transport:
                with self.assertRaises(StopRun):
                    client.generate_candidate({'asset_sha256': 'fixed'}, {'text': 'source'}, True, 'adaptive', 'unique')
                self.assertEqual(transport.call_count, 1)

    def test_previous_authorization_cannot_authorize_new_pilot(self):
        plan = {'scope': 'diagnostic', 'ledger_before': {'attempts': 383}}
        old = json.loads((self.root / 'docs/phase-13.2-correction-pilot-authorization-v2.json').read_text())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'docs').mkdir()
            (root / 'docs' / live.PLAN).write_text(json.dumps(plan))
            (root / 'docs' / live.AUTH).write_text(json.dumps(old))
            with patch.object(live, 'prepare_pilot', return_value=plan), self.assertRaisesRegex(StopRun, 'specific_v3_pilot_authorization'):
                live.admission(root, root)

    def test_execute_is_refused_before_ledger_write_or_credentials(self):
        plan = {'scope': 'diagnostic', 'ledger_before': {'attempts': 383}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'docs').mkdir()
            (root / 'docs' / live.PLAN).write_text(json.dumps(plan))
            with patch.object(live, '__file__', str(root / 'docs/runner.py')), \
                    patch.object(live, 'prepare_pilot', return_value=plan), \
                    patch('sys.argv', ['pilot', '--execute']), \
                    patch.object(live, 'PilotLedger', side_effect=AssertionError('ledger write forbidden')), \
                    patch.object(live, 'PilotGemini', side_effect=AssertionError('credentials forbidden')), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(live.main(), 1)
        self.assertIn('specific_v3_pilot_authorization_required_before_credentials', output.getvalue())


if __name__ == '__main__':
    unittest.main()
