"""Development-only schema and guarded-client rehearsal; no credential or network."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from extraction_poc_compare import Bridge, GENERATION_SCHEMA, field_map
from extraction_poc_contract import validate_schema
from extraction_poc_corpus import canonical, sha
from extraction_poc_correction_v3 import diagnose_response
from extraction_poc_execute_guarded_v11 import GroundedExperiment
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_literal_candidate_v30 import source_pattern
from extraction_poc_pattern_correction_v37 import (CandidateClient, local_schema, prepare,
                                                  request_payload, response_schema,
                                                  validate_response)
from extraction_poc_pattern_pilot_v32 import V11PatternData, GENERATION_ID, DEVELOPMENT_ID
from extraction_poc_pattern_pilot_v36 import financial_equal
from extraction_poc_runtime import strict_json

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path('/tmp/ecowatt-v22/assets')
PRIVATE_RESPONSE = ROOT / 'backend/storage/app/private/phase-13.2/pattern-pilot-v36/provider-response-584.bin'


def fixture(case, pattern=False):
    result = {'status': 'extracted', 'invoice': copy.deepcopy(case['reference'])}
    if pattern:
        result['pattern'] = source_pattern('\n'.join(case['lines']))
    return result


def historical_response():
    outer = strict_json(PRIVATE_RESPONSE.read_bytes())
    return strict_json(''.join(part.get('text', '') for part in outer['candidates'][0]['content']['parts']
                               if not part.get('thought')))


class MemoryTransport:
    """Only simulates normalized responses; there is no opener or credential reader."""
    prefix = 'offline-v37:'

    def __init__(self, value, count=1693, status='generated'):
        self.value, self.count, self.status = copy.deepcopy(value), count, status
        self.calls = []

    def call(self, operation, arm, method, payload):
        self.calls.append((operation, arm, method, copy.deepcopy(payload)))
        if len(self.calls) > 2:
            raise AssertionError('no retries or extra operations')
        if method == 'countTokens':
            return {'status': 'counted', 'document_tokens': self.count, 'http_status': 200}
        self_request = self.calls[0][3]['generateContentRequest']
        if {key: value for key, value in self_request.items() if key != 'model'} != payload:
            raise AssertionError('generation differs from counted payload')
        result = {'status': self.status, 'http_status': 200}
        if self.status == 'generated':
            result['value'] = copy.deepcopy(self.value)
        return result


class PatternCorrectionV37Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.development = [case for case in cases() if case['split'] in ['generation', 'development']]
        cls.generation = next(case for case in cls.development if case['id'] == GENERATION_ID)

    def test_all_18_manual_development_invoices_and_six_patterns_remain_valid(self):
        self.assertEqual(len(self.development), 18)
        self.assertEqual(sum(case['split'] == 'generation' for case in self.development), 6)
        for case in self.development:
            with self.subTest(document=case['id']):
                value = fixture(case, case['split'] == 'generation')
                validate_response(value, case['split'] == 'generation')

    def test_nullable_quantity_is_limited_to_idle_and_other_charges(self):
        fields = local_schema()['properties']['invoice']['anyOf'][0]['properties']['items']['items']
        for row in self.generation['reference']['items']:
            if row['item_type'] in ['idle_demand', 'other_charge']:
                continue
            with self.subTest(kind=row['item_type']):
                invalid = copy.deepcopy(row)
                invalid['quantity'] = None
                with self.assertRaises(ValueError):
                    validate_schema(invalid, fields)
        for kind in ['idle_demand', 'other_charge']:
            row = next(row for case in self.development for row in case['reference']['items']
                       if row['item_type'] == kind and row['quantity'] is None)
            validate_schema(row, fields)

    def test_dmcr_is_rejected_even_with_a_quantity_and_valid_slot(self):
        value = fixture(self.generation)
        row = next(row for row in value['invoice']['items'] if row['item_type'] == 'metered_demand')
        row['source_label'] = 'dmcr'
        with self.assertRaises(ValueError):
            validate_response(value)

    def test_pattern_excludes_technical_rows_and_dmcr_in_each_anchor_group(self):
        for group in ['rows', 'contracted', 'metered']:
            value = fixture(self.generation, True)
            value['pattern'][group][0]['anchor'] = 'DMCR'
            with self.subTest(group=group), self.assertRaises(ValueError):
                validate_response(value, True)
        for kind in ['contracted_demand', 'metered_demand']:
            value = fixture(self.generation, True)
            value['pattern']['rows'][0]['item_type'] = kind
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_response(value, True)

    def test_wire_keeps_the_hard_quantity_split_and_semantic_guidance(self):
        original = copy.deepcopy(GENERATION_SCHEMA)
        schema = response_schema(True)
        branches = schema['properties']['invoice']['anyOf'][0]['properties']['items']['items']['anyOf']
        self.assertEqual(branches[0]['properties']['quantity']['type'], 'string')
        self.assertNotIn('anyOf', branches[0]['properties']['quantity'])
        self.assertEqual(branches[1]['properties']['item_type']['enum'], ['idle_demand', 'other_charge'])
        self.assertIn('DMCR', branches[0]['properties']['source_label']['description'])
        self.assertNotIn('minItems', json.dumps(schema))
        self.assertNotIn('maxItems', json.dumps(schema))
        self.assertEqual(GENERATION_SCHEMA, original)

    def test_local_arrays_and_extra_fields_remain_strict(self):
        for change in ['empty', 'oversized', 'extra']:
            value = fixture(self.generation)
            if change == 'empty':
                value['invoice']['items'] = []
            elif change == 'oversized':
                value['invoice']['items'] *= 121
            else:
                value['invoice']['unexpected'] = 'extra'
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_response(value)

    def test_preserved_v36_response_is_still_rejected_and_unchanged(self):
        before = sha(PRIVATE_RESPONSE.read_bytes())
        raw = historical_response()
        original = copy.deepcopy(raw)
        with self.assertRaises(ValueError):
            validate_response(raw, True)
        errors = diagnose_response(raw, True)
        self.assertIn({'path': 'invoice.items[15].quantity', 'code': 'missing_quantity'}, errors)
        self.assertEqual(raw, original)
        self.assertEqual(sha(PRIVATE_RESPONSE.read_bytes()), before)

    def test_client_sends_and_counts_the_corrected_payload_without_mutating_response(self):
        raw = fixture(self.generation, True)
        transport = MemoryTransport(raw)
        result = CandidateClient(transport).generate_candidate(self.generation, {'text': 'synthetic'}, True, 'adaptive', 'fixture')
        self.assertEqual(result['status'], 'generated')
        self.assertEqual(len(transport.calls), 2)
        self.assertIn('Quantity nunca null', transport.calls[1][3]['contents'][0]['parts'][0]['text'])
        self.assertEqual(result['request_sha256'], sha(canonical(transport.calls[1][3])))
        self.assertEqual(raw, transport.value)

    def test_client_rejects_old_response_without_repair_or_retry(self):
        raw = historical_response()
        transport = MemoryTransport(raw)
        result = CandidateClient(transport).generate_candidate(self.generation, {'text': 'synthetic'}, True, 'adaptive', 'fixture')
        self.assertEqual(result['status'], 'rejected_v37_contract')
        self.assertEqual(result['value'], raw)
        self.assertEqual(transport.value, raw)
        self.assertEqual(len(transport.calls), 2)

    def test_out_of_envelope_count_prevents_generation(self):
        for count in [12001, -1, True, None]:
            transport = MemoryTransport({}, count=count)
            result = CandidateClient(transport).generate_candidate(self.generation, {}, True, 'adaptive', 'fixture')
            self.assertEqual(result['status'], 'rejected_token_count_unavailable')
            self.assertEqual(len(transport.calls), 1)

    def test_non_generation_development_scope_is_blocked_before_transport(self):
        transport = MemoryTransport({})
        for split in ['evaluation', 'negative']:
            with self.assertRaises(ValueError):
                CandidateClient(transport).generate_candidate({'split': split}, {}, True, 'adaptive', 'fixture')
        self.assertEqual(transport.calls, [])

    def test_incomplete_provider_result_is_not_retried_or_locally_repaired(self):
        transport = MemoryTransport({}, status='rejected_incomplete_or_blocked')
        result = CandidateClient(transport).generate_candidate(self.generation, {}, True, 'adaptive', 'fixture')
        self.assertEqual(result['status'], 'rejected_incomplete_or_blocked')
        self.assertEqual(len(transport.calls), 2)

    def test_rejection_still_requires_null_invoice_and_pattern(self):
        validate_response({'status': 'rejected', 'invoice': None, 'pattern': None}, True)
        value = fixture(self.generation, True)
        value['status'] = 'rejected'
        with self.assertRaises(ValueError):
            validate_response(value, True)

    def test_prepare_loads_no_credential_and_never_claims_provider_success(self):
        with patch('extraction_poc_runtime.read_key', side_effect=AssertionError('credential reader')):
            result = prepare(ROOT)
        self.assertEqual(result['external_calls'], 0)
        self.assertFalse(result['execution_authorized'])
        self.assertFalse(result['provider_grammar_compatibility_verified'])
        self.assertFalse(result['input_tokens_measured'])

    def test_real_php_and_scanned_reuse_with_explicit_mock_generation(self):
        data = V11PatternData(ROOT, ASSETS)
        transport = MemoryTransport(fixture(self.generation, True))
        bridge = Bridge(ROOT)
        with tempfile.TemporaryDirectory(prefix='ecowatt-v37-test-') as folder:
            experiment = GroundedExperiment(data, bridge, Path(folder), CandidateClient(transport), code='offline-v37-fixture')
            generated = experiment.generate(data.documents[GENERATION_ID], 'adaptive', True)
            self.assertEqual(generated['status'], 'extracted', generated.get('diagnostic'))
            self.assertEqual(generated['generation']['pattern_status'], 'experimental_grounded_roundtrip_verified')
            reused = experiment.adaptive(data.documents[DEVELOPMENT_ID])
            self.assertEqual(reused['status'], 'extracted')
            self.assertFalse(reused['llm_used'])
            self.assertEqual(field_map(reused['invoice']), field_map(data.references[DEVELOPMENT_ID]['invoice']))
            self.assertTrue(financial_equal(bridge, generated['invoice'], data.references[GENERATION_ID]['invoice']))
            self.assertTrue(financial_equal(bridge, reused['invoice'], data.references[DEVELOPMENT_ID]['invoice']))
            self.assertEqual(len(transport.calls), 2)
            for key in ['source_checks', 'technical_source_checks', 'identity_source_checks',
                        'billing_source_checks', 'optional_source_checks', 'ocr_structure_checks', 'page_source_checks']:
                self.assertTrue(generated[key], key)
                self.assertTrue(reused[key], key)

    def test_schema_does_not_replace_source_grounding_for_zero_readings(self):
        value = fixture(self.generation, True)
        row = next(row for row in value['invoice']['items'] if row['item_type'] == 'metered_demand')
        row['quantity'] = '0.000'
        validate_response(value, True)
        data = V11PatternData(ROOT, ASSETS)
        transport = MemoryTransport(value)
        with tempfile.TemporaryDirectory(prefix='ecowatt-v37-source-') as folder:
            experiment = GroundedExperiment(data, Bridge(ROOT), Path(folder), CandidateClient(transport), code='offline-v37-invalid-source')
            result = experiment.generate(data.documents[GENERATION_ID], 'adaptive', True)
            self.assertEqual(result['status'], 'rejected')
            self.assertNotEqual(result['generation'].get('pattern_status'), 'experimental_grounded_roundtrip_verified')


if __name__ == '__main__':
    unittest.main()
