import copy
import unittest

import extraction_poc_correction_v3 as correction
import extraction_poc_corpus_v2 as generator
from extraction_poc_contract import EXTRACTION_SCHEMA, validate_extraction
from extraction_poc_compare import GENERATION_SCHEMA
from extraction_poc_live_schema_v2 import wire_schema


class OfflineCorrectionV3Test(unittest.TestCase):
    def fixture(self):
        return {'status': 'extracted', 'invoice': generator.invoice(0, 0)}

    def without_descriptions(self, value):
        if isinstance(value, dict):
            return {key: self.without_descriptions(child) for key, child in value.items() if key != 'description'}
        if isinstance(value, list):
            return [self.without_descriptions(child) for child in value]
        return value

    def test_wire_guidance_preserves_types_enums_required_and_unions(self):
        for joint, schema in [(False, EXTRACTION_SCHEMA), (True, GENERATION_SCHEMA)]:
            before = copy.deepcopy(schema)
            self.assertEqual(self.without_descriptions(correction.response_schema(joint)),
                             self.without_descriptions(wire_schema(schema)))
            self.assertEqual(schema, before)

    def test_request_contains_corrected_prompt_for_both_modes_within_budget(self):
        for joint in [False, True]:
            part = {'inlineData': {'mimeType': 'application/pdf', 'data': 'synthetic-placeholder'}}
            original = copy.deepcopy(part)
            request, upper = correction.request_payload(part, 560, joint)
            self.assertLessEqual(upper, 12000)
            instruction = request['contents'][0]['parts'][0]['text']
            self.assertIn('quantity obrigatoria = leitura medida em kW', instruction)
            self.assertIn('DMCR faturado: rejeite', instruction)
            self.assertIn('Verde; nunca unique', instruction)
            self.assertNotIn('nao recebem quantidade de faturamento', instruction)
            if joint:
                self.assertIn('preserve numeros de leis', instruction)
                self.assertIn('anchor DEMANDA LEI ESTADUAL 16.886/18', instruction)
            self.assertEqual(request['generationConfig']['responseJsonSchema'], correction.response_schema(joint))
            self.assertEqual(part, original)

    def test_over_budget_or_invalid_counts_are_rejected_without_client(self):
        for count in [-1, True, 0.5, 12000]:
            with self.subTest(count=count), self.assertRaises(ValueError):
                correction.request_payload({'text': 'fixture'}, count, True)

    def test_missing_quantity_and_technical_price_remain_rejected_with_paths(self):
        for field, value, code in [('quantity', None, 'missing_quantity'), ('tariff_rate', '0.10000', 'technical_price')]:
            raw = self.fixture()
            index = next(i for i, item in enumerate(raw['invoice']['items']) if item['item_type'] == 'metered_demand')
            raw['invoice']['items'][index][field] = value
            before = copy.deepcopy(raw)
            errors = correction.diagnose_response(raw)
            self.assertIn({'path': f'invoice.items[{index}].{field}', 'code': code}, errors)
            self.assertEqual(raw, before)
            with self.assertRaises(ValueError):
                validate_extraction(raw)

    def test_decimal_union_failure_identifies_field_without_coercion(self):
        raw = self.fixture()
        raw['invoice']['items'][0]['quantity'] = '83.00'
        before = copy.deepcopy(raw)
        self.assertIn({'path': 'invoice.items[0].quantity', 'code': 'invalid_union'}, correction.diagnose_response(raw))
        self.assertEqual(raw, before)
        with self.assertRaises(ValueError):
            validate_extraction(raw)

    def test_wrong_memory_post_extra_dmcr_and_reactive_nature_are_rejected(self):
        for update in [{'time_slot': 'unique'}, {'reactive_nature': 'inductive'},
                       {'source_label': 'DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA'}]:
            raw = self.fixture()
            index = next(i for i, item in enumerate(raw['invoice']['items']) if item['item_type'] == 'metered_demand')
            raw['invoice']['items'][index].update(update)
            self.assertTrue(correction.diagnose_response(raw))
            with self.assertRaises(ValueError):
                validate_extraction(raw)

    def test_valid_fixture_has_no_diagnostic_errors_and_is_not_modified(self):
        raw = self.fixture()
        before = copy.deepcopy(raw)
        self.assertEqual(correction.diagnose_response(raw), [])
        self.assertEqual(raw, before)


if __name__ == '__main__':
    unittest.main()
