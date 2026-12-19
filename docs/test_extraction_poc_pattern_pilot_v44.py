"""Finite v44 pilot rehearsed with injected HTTP and temporary historical ledgers."""

import contextlib
import copy
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from extraction_poc_compare import GENERATION_SCHEMA, PATTERN_INSTRUCTION
from extraction_poc_corpus import canonical, sha
from extraction_poc_literal_candidate_v30 import source_pattern
from extraction_poc_pattern_pilot_v32 import V11PatternData, GENERATION_ID
from extraction_poc_pattern_pilot_v44 import (PatternPilotLedger, build_plan, execution_gate,
                                            generation_request_sha, run)
from extraction_poc_pattern_correction_v43 import CandidateClient, request_payload as corrected_payload
from extraction_poc_pattern_transport_v35 import (CapturingGemini, COMPACT, BODY_LIMIT,
                                                normalize, request_payload)
from extraction_poc_runtime import strict_json

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path('/tmp/ecowatt-v22/assets')
LEDGER = ROOT / 'backend/storage/app/private/phase-13.2/usage.sqlite'


class Response(io.BytesIO):
    status = 200


def body(reason='STOP', text='{}', **changes):
    result = {'candidates': [{'finishReason': reason, 'content': {'parts': [{'text': text}]}}],
              'usageMetadata': {'promptTokenCount': 1590, 'candidatesTokenCount': 3984, 'totalTokenCount': 5574},
              'modelVersion': 'gemini-3.5-flash-lite'}
    result.update(changes)
    return result


class PatternPilotV44Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ecowatt-v44-test-')
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.book = self.folder / 'usage.sqlite'
        shutil.copyfile(LEDGER, self.book)
        self.plan = build_plan(ROOT)

    def ledger(self):
        ledger = PatternPilotLedger(ROOT, self.book, self.plan, {}, fixture=True)
        self.addCleanup(ledger.close)
        return ledger

    def client(self, opener):
        runtime = self.folder / 'private'
        runtime.mkdir(mode=0o700)
        return CapturingGemini(self.ledger(), '/no/credential', self.plan, runtime,
                               opener=opener, fixture_key='synthetic-v44-key')

    def count_op(self, ledger):
        return ledger.prefix + 'count:' + self.plan['generation_request_sha256']

    def test_new_plan_is_not_an_authorization(self):
        self.assertEqual(self.plan['max_new_requests'], 2)
        self.assertFalse(self.plan['count_reused'])
        with patch('extraction_poc_runtime.read_key', side_effect=AssertionError('credential opened')):
            with self.assertRaisesRegex(ValueError, 'specific_pattern_pilot_v44_authorization_required'):
                run(ROOT, ASSETS, '/no/credential', self.folder / 'run')
        self.assertFalse((self.folder / 'run').exists())

    def test_real_ledger_cannot_be_opened_without_specific_authorization(self):
        before = sha(LEDGER.read_bytes())
        with self.assertRaisesRegex(ValueError, 'specific_pattern_pilot_v44_authorization_required'):
            PatternPilotLedger(ROOT, LEDGER, self.plan, {})
        self.assertEqual(sha(LEDGER.read_bytes()), before)

    def test_compact_prompt_keeps_original_schema_and_output_cap(self):
        schema = copy.deepcopy(GENERATION_SCHEMA)
        payload = corrected_payload({'text': 'synthetic'}, True)
        self.assertTrue(payload['contents'][0]['parts'][0]['text'].endswith(COMPACT))
        self.assertEqual(payload['generationConfig']['maxOutputTokens'], 4000)
        self.assertEqual(GENERATION_SCHEMA, schema)
        self.assertEqual(generation_request_sha(ROOT), self.plan['generation_request_sha256'])

    def test_count_uses_complete_exact_generation_request(self):
        sent = []
        def opener(request, timeout):
            self.assertLessEqual(timeout, 25)
            sent.append(strict_json(request.data))
            return Response(json.dumps({'totalTokens': 1590} if len(sent) == 1 else body('MAX_TOKENS')).encode())
        client = self.client(opener)
        data = V11PatternData(ROOT, ASSETS)
        case = data.documents[GENERATION_ID]
        result = CandidateClient(client).generate_candidate(case, data.part(case), True, 'adaptive', 'fixture')
        self.assertEqual({k: v for k, v in sent[0]['generateContentRequest'].items() if k != 'model'}, sent[1])
        self.assertEqual(result['finish_reasons'], ['MAX_TOKENS'])
        self.assertEqual(client.sent, 2)
        self.assertEqual(client.ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0], 592)
        self.assertTrue(client.ledger._state()['consumed'])

    def test_incomplete_json_keeps_termination_and_unknown_thinking(self):
        result = normalize(body('MAX_TOKENS', '{"status":'))
        self.assertEqual(result['status'], 'rejected_incomplete_or_blocked')
        self.assertEqual(result['candidate_count'], 1)
        self.assertEqual(result['finish_reasons'], ['MAX_TOKENS'])
        self.assertIsNone(result['usage']['thinking_tokens'])
        self.assertEqual(result['usage']['output_including_thinking_bound'], 3984)
        self.assertNotIn('value', result)

    def test_blocking_and_candidate_count_are_distinguishable(self):
        for candidates, feedback, count in [([], {'blockReason': 'SAFETY'}, 0),
                                             ([{'finishReason': 'STOP'}] * 2, {}, 2)]:
            result = normalize(body(candidates=candidates, promptFeedback=feedback))
            self.assertEqual(result['candidate_count'], count)
            self.assertEqual(result['block_reason'], feedback.get('blockReason'))
            self.assertNotIn('value', result)

    def test_stop_with_broken_json_is_distinct(self):
        result = normalize(body(text='{'))
        self.assertEqual(result['status'], 'rejected_candidate_json')
        self.assertEqual(result['finish_reasons'], ['STOP'])

    def test_missing_and_excess_usage_are_rejected(self):
        for usage, expected in [({}, 'rejected_usage_metadata'),
                                ({'promptTokenCount': 1590, 'candidatesTokenCount': 3984, 'totalTokenCount': 6000}, 'rejected_token_envelope'),
                                ({'promptTokenCount': 12001, 'candidatesTokenCount': 1, 'totalTokenCount': 12002}, 'rejected_token_envelope')]:
            self.assertEqual(normalize(body(usageMetadata=usage))['status'], expected)

    def test_capture_precedes_outer_json_parsing_and_is_private(self):
        client = self.client(lambda request, timeout: Response(b'{broken'))
        result = client.call(self.count_op(client.ledger), 'shared_context', 'countTokens', {})
        path = client.runtime / result['private_response_file']
        self.assertEqual(path.read_bytes(), b'{broken')
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(result['status'], 'rejected_outer_json')
        self.assertTrue(client.ledger._state()['consumed'])

    def test_provider_error_is_preserved_without_retry(self):
        calls = []
        def opener(request, timeout):
            calls.append(request)
            raise urllib.error.HTTPError(request.full_url, 503, 'synthetic', {}, io.BytesIO(b'{"error":"unavailable"}'))
        client = self.client(opener)
        result = client.call(self.count_op(client.ledger), 'shared_context', 'countTokens', {})
        self.assertEqual(result['http_status'], 503)
        self.assertTrue((client.runtime / result['private_response_file']).is_file())
        with self.assertRaises(ValueError):
            client.call(self.count_op(client.ledger), 'shared_context', 'countTokens', {})
        self.assertEqual(len(calls), 1)

    def test_credential_echo_is_never_persisted(self):
        client = self.client(lambda request, timeout: Response(b'synthetic-v44-key'))
        result = client.call(self.count_op(client.ledger), 'shared_context', 'countTokens', {})
        self.assertEqual(result['status'], 'transport_or_capture_error')
        self.assertEqual(list(client.runtime.iterdir()), [])
        self.assertNotIn('synthetic-v44-key', json.dumps(result))

    def test_oversized_response_is_bounded_and_refused(self):
        client = self.client(lambda request, timeout: Response(b'x' * (BODY_LIMIT + 100)))
        result = client.call(self.count_op(client.ledger), 'shared_context', 'countTokens', {})
        self.assertEqual(result['response_bytes'], BODY_LIMIT + 1)
        self.assertEqual(result['status'], 'rejected_response_size')

    def test_generation_cannot_change_request_after_count(self):
        ledger = self.ledger()
        identifier, _ = ledger.reserve(self.count_op(ledger), 'shared_context', 'countTokens')
        ledger.finish(identifier, {'status': 'counted', 'http_status': 200})
        with self.assertRaisesRegex(ValueError, 'count_generation_request_changed'):
            ledger.reserve(ledger.prefix + 'generate:' + '0' * 64, 'adaptive', 'generateContent')
        self.assertTrue(ledger._state()['consumed'])

    def test_authorization_remains_consumed_after_reopening(self):
        ledger = self.ledger()
        ledger.consume()
        with self.assertRaisesRegex(ValueError, 'authorization_consumed'):
            PatternPilotLedger(ROOT, self.book, self.plan, {}, fixture=True)

    def test_failed_generation_records_report_and_does_not_replay(self):
        calls = []
        def opener(request, timeout):
            calls.append(request)
            return Response(json.dumps({'totalTokens': 1590} if len(calls) == 1 else body('MAX_TOKENS', '{')).encode())
        runtime = self.folder / 'run'
        with contextlib.redirect_stdout(io.StringIO()):
            code = run(ROOT, ASSETS, '/no/credential', runtime, fixture_ledger=self.book, opener=opener)
        result = json.loads((runtime / 'result.json').read_text())
        self.assertEqual(code, 1)
        self.assertFalse(result['pattern_admitted'])
        self.assertFalse(result['local_replay_executed'])
        self.assertEqual(len(calls), 2)

    def test_mock_generation_and_scanned_reuse_pass_all_preserved_guards(self):
        data = V11PatternData(ROOT, ASSETS)
        case = data.documents[GENERATION_ID]
        candidate = {'status': 'extracted', 'invoice': data.references[GENERATION_ID]['invoice'],
                     'pattern': source_pattern('\n'.join(case['lines']))}
        calls = []
        def opener(request, timeout):
            calls.append(request)
            return Response(json.dumps({'totalTokens': 1590} if len(calls) == 1 else body(text=json.dumps(candidate, separators=(',', ':')))).encode())
        runtime = self.folder / 'run'
        with contextlib.redirect_stdout(io.StringIO()):
            code = run(ROOT, ASSETS, '/no/credential', runtime, fixture_ledger=self.book, opener=opener)
        result = json.loads((runtime / 'result.json').read_text())
        self.assertEqual(code, 0, {key: result[key] for key in ['status', 'pattern_admitted', 'generation_exact', 'reuse_exact']})
        self.assertEqual(result['status'], 'completed')
        for key in ['pattern_admitted', 'generation_exact', 'generation_financial_equal',
                    'local_replay_executed', 'reuse_exact', 'reuse_financial_equal']:
            self.assertTrue(result[key], key)
        self.assertEqual(result['reuse']['method'], 'ocr_pattern_guarded_v11')
        for key in ['source_checks', 'technical_source_checks', 'identity_source_checks',
                    'billing_source_checks', 'optional_source_checks', 'ocr_structure_checks', 'page_source_checks']:
            self.assertTrue(result['generation'][key], key)
            self.assertTrue(result['reuse'][key], key)
        self.assertFalse(result['reuse']['llm_used'])
        self.assertTrue(result['historical_590_rows_preserved'])
        self.assertEqual(result['ledger_sha256_after'], sha(self.book.read_bytes()))
        self.assertEqual(len(calls), 2)
        self.assertEqual(result['ledger_attempts_after'], 592)
        self.assertEqual(result['external_calls'], 0)
        self.assertEqual(result['provider_operations'], 2)
        self.assertFalse(result['credentials_loaded'])
        self.assertEqual(result['transport'], 'injected_mock')


    def test_first_count_must_match_frozen_candidate_request(self):
        ledger = self.ledger()
        with self.assertRaisesRegex(ValueError, 'v44_request_not_frozen'):
            ledger.reserve(ledger.prefix + 'count:' + '0' * 64, 'shared_context', 'countTokens')
        self.assertTrue(ledger._state()['consumed'])
        self.assertEqual(ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0], 590)

    def test_consumed_v36_authorization_does_not_release_v44(self):
        (self.folder / 'docs').mkdir()
        shutil.copyfile(ROOT / 'docs/phase-13.2-pattern-pilot-authorization-v36.json',
                        self.folder / 'docs/phase-13.2-pattern-pilot-authorization-v44.json')
        with self.assertRaisesRegex(ValueError, 'pattern_pilot_v44_authorization_mismatch'):
            execution_gate(self.folder, self.plan)

    def test_v36_response_is_preserved_and_rejected_by_the_integrated_v37_gate(self):
        path = ROOT / 'backend/storage/app/private/phase-13.2/pattern-pilot-v36/provider-response-584.bin'
        original = path.read_bytes()
        calls = []
        def opener(request, timeout):
            calls.append(request)
            return Response(json.dumps({'totalTokens': 1693}).encode() if len(calls) == 1 else original)
        runtime = self.folder / 'run'
        with contextlib.redirect_stdout(io.StringIO()):
            code = run(ROOT, ASSETS, '/no/credential', runtime, fixture_ledger=self.book, opener=opener)
        result = json.loads((runtime / 'result.json').read_text())
        self.assertEqual(code, 1)
        self.assertEqual(result['generation']['generation']['status'], 'rejected_v43_contract')
        self.assertFalse(result['pattern_admitted'])
        self.assertFalse(result['local_replay_executed'])
        self.assertEqual(result['external_calls'], 0)
        self.assertEqual(result['provider_operations'], 2)
        self.assertEqual((runtime / 'provider-response-592.bin').read_bytes(), original)
        self.assertEqual(path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
