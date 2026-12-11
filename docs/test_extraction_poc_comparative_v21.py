"""Evidence tampering, ambiguity and metric denominators for offline diagnostics."""
import copy
import json
from pathlib import Path
import unittest
from extraction_poc_comparative_v21 import source_record, verify_source, rule_audit, reconcile, exact_lines

class ComparativeTests(unittest.TestCase):
    def source(self, text='UFER PONTA INDU KWH'):
        return source_record(text, 'a'*64, 'text')

    def fixture(self):
        packet = json.loads(Path(__file__).with_name('phase-13.2-comparative-sources-v21.json').read_text())
        return packet['documents'][0]['sources'][0]

    def test_proven_table_classifies_four_reactive_rows(self):
        result = rule_audit(self.fixture())
        self.assertEqual(len(result['rows']), 4)
        self.assertEqual([r['identity'][0] for r in result['rows']],
                         ['reactive_energy_excess']*3+['reactive_demand_excess'])
        self.assertFalse(result['invoice_admitted'])

    def test_known_label_outside_table_abstains(self):
        source = self.fixture()
        text = source['text']+'\nUFDR FORA DE PONTA KW\n1 2 3 4 5 6 7 8'
        self.assertEqual(rule_audit(self.source(text))['status'], 'abstained')

    def test_duplicate_source_identity_abstains(self):
        text = self.fixture()['text']
        extra = 'UFER PONTA INDU KWH\n16,437 0,37123 6,10 0,27 6,10 18% 1,10 0,28774\n'
        text = text.replace('TOTAL A PAGAR', extra+'TOTAL A PAGAR')
        self.assertEqual(rule_audit(self.source(text))['status'], 'abstained')

    def test_native_ocr_difference_is_unresolved(self):
        native = self.fixture()
        ocr = source_record(native['text'].replace('16,437', '16,438'), native['asset_sha256'], 'ocr')
        self.assertEqual(reconcile([native, ocr])['status'], 'abstained')

    def test_tampered_text(self):
        source = self.source(); source['text'] += ' altered'
        with self.assertRaises(ValueError): verify_source(source)

    def test_tampered_line_evidence(self):
        source = self.source(); source['lines'][0]['literal'] = 'UFDR'
        with self.assertRaises(ValueError): verify_source(source)

    def test_tampered_hash(self):
        source = self.source(); source['text_sha256'] = '0'*64
        with self.assertRaises(ValueError): verify_source(source)

    def test_label_without_table_abstains(self):
        self.assertEqual(rule_audit(self.source())['status'], 'abstained')

    def test_note_is_not_billing_evidence(self):
        self.assertEqual(rule_audit(self.source('NOTA: UFDR FORA DE PONTA KW'))['rows'], [])

    def test_unknown_label_abstains(self):
        self.assertEqual(rule_audit(self.source('UFERX'))['status'], 'abstained')

    def test_dmcr_alone_does_not_become_charge(self):
        self.assertEqual(rule_audit(self.source('DMCR: 1,250 KW'))['rows'], [])

    def test_empty_sources_abstain(self):
        self.assertEqual(reconcile([self.source('')])['status'], 'abstained')

    def test_missing_keeps_denominator(self):
        score = exact_lines(['a', 'b'], ['a'])
        self.assertEqual((score['expected'], score['correct'], score['missing']), (2, 1, 1))
        self.assertFalse(score['all_exact'])

    def test_duplicate_is_extra(self):
        score = exact_lines(['a'], ['a', 'a'])
        self.assertEqual(score['extra'], 1); self.assertFalse(score['all_exact'])

    def test_order_matters(self):
        self.assertFalse(exact_lines(['a', 'b'], ['b', 'a'])['all_exact'])

    def test_signs_null_and_zero_are_distinct(self):
        for a, b in [('0', 'null'), ('-1,00', '1,00'), ('', '0')]:
            self.assertFalse(exact_lines([a], [b])['all_exact'])

if __name__ == '__main__':
    unittest.main()
