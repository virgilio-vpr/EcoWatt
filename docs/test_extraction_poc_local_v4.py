import copy
import unittest

import extraction_poc_local_v4 as local
import extraction_poc_corpus_v2 as corpus
from extraction_poc_offline_v2 import manual_pattern_v2
from extraction_poc_compare import field_map
from extraction_poc_contract import validate_invoice


class LocalV4Test(unittest.TestCase):
    def fixture(self):
        case = next(row for row in corpus.cases() if row['id'] == 'v2-family-01-case-01')
        return case, manual_pattern_v2(case)

    def test_ocr_column_spaces_parse_without_modifying_any_data_line_or_pattern(self):
        case, pattern = self.fixture()
        text = '\n'.join(case['lines']).replace('BASE_ICMS', 'BASE ICMS').replace('ALIQ_ICMS', 'ALIQ ICMS')
        original = copy.deepcopy(pattern)
        prepared, _, changes = local.prepare_source(text, pattern)
        self.assertEqual(len(changes), 2)
        for before, after in zip(text.splitlines(), prepared.splitlines()):
            if not before.startswith(('COLUNAS REGULARES:', 'LINHAS SEM QTD/PRECO:')):
                self.assertEqual(before, after)
        self.assertEqual(field_map(local.interpret_source(text, pattern, True)), field_map(case['reference']))
        self.assertEqual(pattern, original)

    def test_changed_order_unknown_duplicate_or_missing_column_header_is_rejected(self):
        case, pattern = self.fixture()
        text = '\n'.join(case['lines'])
        signature = pattern['signature']
        for changed in [text.replace('QTD PRECO VALOR', 'VALOR QTD PRECO'),
                        text.replace('BASE_ICMS', 'TOTAL_ICMS'), text + '\n' + signature,
                        text.replace(signature, ''), text.replace('LINHAS SEM QTD/PRECO:', 'LINHAS INDEFINIDAS:')]:
            with self.subTest(changed=changed[:30]), self.assertRaises(ValueError):
                local.interpret_source(changed, pattern, True)

    def test_signature_must_agree_with_pattern_column_mapping(self):
        case, pattern = self.fixture()
        pattern['regular_columns'][0], pattern['regular_columns'][2] = pattern['regular_columns'][2], pattern['regular_columns'][0]
        with self.assertRaisesRegex(ValueError, 'pattern_signature_column_conflict'):
            local.interpret_source('\n'.join(case['lines']), pattern)

    def test_five_field_idle_and_credit_rows_preserve_null_quantity_and_exact_values(self):
        case, pattern = self.fixture()
        invoice = local.interpret_source('\n'.join(case['lines']), pattern)
        for row in invoice['items']:
            if row['item_type'] in ['idle_demand', 'other_charge']:
                self.assertIsNone(row['quantity'])
                self.assertIsNone(row['unit_price_taxed'])
                self.assertIsNone(row['tariff_rate'])
        self.assertEqual(field_map(invoice), field_map(case['reference']))
        corrupted = '\n'.join(case['lines']).replace('767,97 42,05 767,97 0% 0,00', '1,000 2,00000 767,97 42,05 767,97 0% 0,00 3,00000')
        self.assertNotEqual(corrupted, '\n'.join(case['lines']))
        with self.assertRaises(ValueError):
            local.interpret_source(corrupted, pattern)

    def test_v4_payload_explains_short_columns_and_stays_in_existing_envelope(self):
        for joint in [False, True]:
            payload, upper = local.request_payload({'text': 'fixture'}, 560, joint)
            self.assertLessEqual(upper, 12000)
            self.assertIn('5 campos = amount,pis_cofins_amount,icms_base,icms_rate,icms_amount', payload['contents'][0]['parts'][0]['text'])
        with self.assertRaises(ValueError):
            local.request_payload({'text': 'fixture'}, 12000, True)

    def test_ocr_can_supply_missing_measurements_but_never_overwrite_conflicting_native_credit(self):
        case, pattern = self.fixture()
        full = '\n'.join(case['lines'])
        partial = '\n'.join(line for line in case['lines'] if not line.startswith('0000000 DEMANDA '))
        class FixtureBridge:
            def __init__(self, native): self.native = native
            def call(self, mode, **values):
                if mode in ['text', 'ocr']:
                    return {'status': 'text', 'text': self.native if mode == 'text' else full}
                if mode == 'validate':
                    return {'status': 'extracted', 'invoice': {**values['invoice'], 'warnings': []}}
                raise AssertionError(mode)
        checked = local.read_local('synthetic', pattern, FixtureBridge(partial))
        self.assertEqual(checked['status'], 'extracted')
        self.assertEqual(checked['method'], 'ocr_pattern_v4')
        corrupted = partial.replace('-23,17', '-24,17')
        self.assertNotEqual(corrupted, partial)
        checked = local.read_local('synthetic', pattern, FixtureBridge(corrupted))
        self.assertEqual(checked['reason'], 'native_ocr_conflict')


if __name__ == '__main__':
    unittest.main()
