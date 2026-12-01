import io
import base64
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import gemini_synthetic_probe as probe


class Response(io.BytesIO):
    status = 200


def valid_response(value=None, finish='STOP'):
    return {'candidates': [{'finishReason': finish, 'content': {'parts': [{'text': json.dumps(probe.EXPECTED if value is None else value)}]}}],
            'usageMetadata': {'promptTokenCount': 350, 'candidatesTokenCount': 100, 'totalTokenCount': 450}, 'modelVersion': probe.MODEL}


class GeminiProbeTest(unittest.TestCase):
    def test_synthetic_png_is_rendered_locally_and_temporary_files_are_removed(self):
        renderer = Path(__file__).resolve().parent.parent / 'backend/storage/ocr-local/bin/pdftoppm'
        if not renderer.is_file():
            self.skipTest('Local Poppler wrapper is not installed in this workspace.')
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(tempfile, 'tempdir', folder):
                image = probe.synthetic_png(renderer)
                self.assertTrue(image.startswith(b'\x89PNG\r\n\x1a\n'))
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_pdf_payload_contains_only_the_embedded_synthetic_document(self):
        payload = probe.payload('pdf')
        parts = payload['contents'][0]['parts']
        document = base64.b64decode(parts[1]['inlineData']['data'])
        self.assertTrue(document.startswith(b'%PDF-1.4'))
        self.assertTrue(document.endswith(b'%%EOF\n'))
        self.assertIn(b'SYNTHETIC-0001', document)
        self.assertEqual(parts[1]['inlineData']['mimeType'], 'application/pdf')
        self.assertNotIn('Total pago: 1.234,56', parts[0]['text'])
        self.assertEqual(payload['generationConfig']['responseJsonSchema']['required'], list(probe.EXPECTED))

    def test_dry_run_and_missing_confirmation_never_read_keys_or_call_network(self):
        def forbidden(*args, **kwargs):
            self.fail('Unexpected network call')
        self.assertEqual(probe.run(env_file=Path('/nonexistent'), opener=forbidden)['status'], 'dry_run')
        self.assertEqual(probe.run(True, False, opener=forbidden)['status'], 'free_tier_confirmation_required')
        self.assertEqual(probe.run(True, True, Path('/nonexistent'), forbidden)['status'], 'credential_unavailable')

    def test_one_bounded_call_and_output_contains_no_key_or_raw_response(self):
        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / '.env'
            env.write_text('GEMINI_API_KEY="PRIVATE-SYNTHETIC-KEY"\nAPP_KEY=UNRELATED-SECRET\n')
            calls = []
            def opener(request, timeout):
                calls.append(request)
                self.assertEqual(timeout, 25)
                self.assertEqual(request.get_header('X-goog-api-key'), 'PRIVATE-SYNTHETIC-KEY')
                body = json.loads(request.data)
                self.assertEqual(body['generationConfig']['maxOutputTokens'], 1024)
                self.assertNotIn('tools', body)
                return Response(json.dumps(valid_response()).encode())
            result = probe.run(True, True, env, opener)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result['status'], 'passed')
            self.assertEqual(sum(result['field_checks'].values()), 9)
            for sensitive in ['PRIVATE-SYNTHETIC-KEY', 'UNRELATED-SECRET', str(env), 'SYNTHETIC-0001']:
                self.assertNotIn(sensitive, json.dumps(result))

    def test_numeric_money_unknown_as_zero_extra_fields_and_truncation_are_rejected(self):
        for key, value in [('total_paid', 1234.56), ('idle_demand_status', 'zero'), ('credit_amount', '10.25')]:
            fields = dict(probe.EXPECTED)
            fields[key] = value
            self.assertEqual(probe.validate_response(valid_response(fields))['status'], 'rejected_field_mismatch')
        self.assertEqual(probe.validate_response(valid_response({**probe.EXPECTED, 'extra': 'x'}))['status'], 'rejected_invalid_fields')
        self.assertEqual(probe.validate_response(valid_response(finish='MAX_TOKENS'))['status'], 'rejected_incomplete_or_blocked')
        self.assertEqual(probe.validate_response({'candidates': []})['status'], 'rejected_incomplete_or_blocked')
        self.assertEqual(probe.validate_response(valid_response(value='not an object'))['status'], 'rejected_invalid_fields')
        invalid = valid_response()
        invalid['candidates'][0]['content']['parts'][0]['text'] = '{not json'
        self.assertEqual(probe.validate_response(invalid)['status'], 'rejected_invalid_json')

    def test_timeout_does_not_retry_or_expose_exception_details(self):
        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / '.env'
            env.write_text('GEMINI_API_KEY=PRIVATE-SYNTHETIC-KEY')
            calls = []
            def opener(request, timeout):
                calls.append(1)
                raise TimeoutError('PRIVATE-SYNTHETIC-KEY')
            result = probe.run(True, True, env, opener)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result['status'], 'transport_or_response_error')
            self.assertNotIn('PRIVATE', json.dumps(result))

    def test_quota_failure_is_recorded_without_retry_or_error_body(self):
        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / '.env'
            env.write_text('GEMINI_API_KEY=PRIVATE-SYNTHETIC-KEY')
            calls = []
            def opener(request, timeout):
                calls.append(1)
                raise urllib.error.HTTPError(request.full_url, 429, 'PRIVATE ERROR', {}, io.BytesIO(b'{"error":{"status":"RESOURCE_EXHAUSTED","message":"PRIVATE ERROR"}}'))
            result = probe.run(True, True, env, opener)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result['provider_status'], 'RESOURCE_EXHAUSTED')
            self.assertEqual(result['http_status'], 429)
            self.assertNotIn('PRIVATE', json.dumps(result))


if __name__ == '__main__':
    unittest.main()
