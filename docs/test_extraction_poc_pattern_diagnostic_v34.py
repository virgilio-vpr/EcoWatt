"""Offline reproductions of the frozen v33 response and schema guards."""

import io
import json
from pathlib import Path
import unittest

from extraction_poc_compare import GENERATION_SCHEMA
from extraction_poc_contract import validate_schema
from extraction_poc_pattern_diagnostic_v34 import diagnose
from extraction_poc_runtime import Gemini


class MemoryLedger:
    def reserve(self, *args):
        return 1, None

    def finish(self, identifier, result):
        self.result = result


def simulate(body):
    # Bypass __init__: no credential reader, network opener or real ledger.
    client = object.__new__(Gemini)
    client.ledger = MemoryLedger()
    client.key = 'synthetic-key'
    client.interval = client.previous = 0
    client.deadline = None
    response = io.BytesIO(json.dumps(body).encode())
    response.status = 200
    client.opener = lambda request, timeout: response
    return client.call('offline-simulation', 'adaptive', 'generateContent', {})


class PatternDiagnosticV34Tests(unittest.TestCase):
    def test_distinct_causes_collapse_to_same_rejection(self):
        for candidates in [[], [{'finishReason': 'MAX_TOKENS'}],
                           [{'finishReason': 'SAFETY'}],
                           [{'finishReason': 'STOP'}, {'finishReason': 'STOP'}]]:
            with self.subTest(candidates=candidates):
                result = simulate({'candidates': candidates})
                self.assertEqual(result['status'], 'rejected_incomplete_or_blocked')
                self.assertNotIn('value', result)
                self.assertNotIn('finishReason', result)

    def test_incomplete_json_is_not_parsed_even_with_candidate_text(self):
        result = simulate({'candidates': [{'finishReason': 'MAX_TOKENS',
                          'content': {'parts': [{'text': '{"status":'}]}}],
                           'usageMetadata': {'candidatesTokenCount': 3984}})
        self.assertEqual(result['status'], 'rejected_incomplete_or_blocked')
        self.assertEqual(result['usage']['candidatesTokenCount'], 3984)
        self.assertNotIn('thoughtsTokenCount', result['usage'])

    def test_stop_allows_parsing_but_does_not_admit_invoice(self):
        result = simulate({'candidates': [{'finishReason': 'STOP',
                          'content': {'parts': [{'text': '{}'}]}}]})
        self.assertEqual(result['status'], 'generated')
        with self.assertRaises(ValueError):
            validate_schema(result['value'], GENERATION_SCHEMA)

    def test_local_array_bounds_still_reject_empty_and_oversized(self):
        schema = GENERATION_SCHEMA['properties']['invoice']['anyOf'][0]['properties']['items']
        for items in [[], [None] * 121]:
            with self.assertRaisesRegex(ValueError, 'invalid_item_count'):
                validate_schema(items, schema)

    def test_diagnosis_preserves_real_ledger_and_does_not_claim_cause(self):
        result = diagnose(Path(__file__).resolve().parent.parent)
        self.assertEqual(result['ledger']['attempts'], 580)
        self.assertEqual(result['external_calls'], 0)
        self.assertFalse(result['diagnosis']['cause_confirmed'])
        self.assertFalse(result['decision']['new_generation_variant_prepared'])
        self.assertEqual(result['provider_evidence']['candidate_tokens_below_output_limit'], 16)
        self.assertIsNone(result['provider_evidence']['thinking_tokens'])
        self.assertTrue(result['wire_local_validation']['local_schema_unchanged'])


if __name__ == '__main__':
    unittest.main()
