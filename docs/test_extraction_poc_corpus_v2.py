"""Check a fresh sample without using extraction results as the reference oracle."""

from collections import Counter
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

import extraction_poc_corpus as v1
import extraction_poc_corpus_v2 as v2
from extraction_poc_compare import Bridge


class IndependentCorpusTest(unittest.TestCase):
    def test_new_sources_references_and_splits_do_not_overlap_observed_v1(self):
        old = v1.cases()
        new = v2.cases()
        self.assertEqual(Counter(row['split'] for row in new), {'generation': 6, 'development': 12, 'evaluation': 30, 'negative': 12})
        self.assertEqual(len({row['id'] for row in new}), 60)
        self.assertTrue({row['id'] for row in old}.isdisjoint(row['id'] for row in new))
        self.assertTrue({tuple(row['lines']) for row in old}.isdisjoint(tuple(row['lines']) for row in new))
        self.assertTrue({v1.sha(v1.canonical(row['reference'])) for row in old if row['reference']}.isdisjoint(v1.sha(v1.canonical(row['reference'])) for row in new if row['reference']))
        self.assertEqual(Counter(row['format'] for row in new if row['reference']), {'native_pdf': 12, 'scanned_pdf': 12, 'hybrid_pdf': 12, 'png': 6, 'jpeg': 6})
        self.assertEqual(Counter(row['modality'] for row in new if row['reference']), {'blue': 24, 'green': 24})
        for family in range(6):
            rows = [row for row in new if row['family'] == f'v2-family-{family+1:02}']
            self.assertEqual(Counter(row['split'] for row in rows), {'generation': 1, 'development': 2, 'evaluation': 5})
            self.assertEqual(len({row['reference']['reference_month'] for row in rows}), 8)
        self.assertTrue(all(not row['reference_manually_reviewed'] for row in new))

    def test_reference_decimal_arithmetic_and_operational_validation(self):
        bridge = Bridge(Path(__file__).resolve().parent.parent)
        for case in v2.cases():
            v1.pdf(case['lines'])
            invoice = case['reference']
            if invoice is None:
                continue
            with self.subTest(document=case['id']):
                self.assertTrue(invoice['consumer_unit'].startswith('0000'))
                self.assertEqual(v1.decimal(sum((Decimal(row['amount']) for row in invoice['items']), Decimal(0)), 2), invoice['total_paid'])
                for row in invoice['items']:
                    if row['quantity'] is not None and row['unit_price_taxed'] is not None:
                        self.assertEqual(v1.decimal(Decimal(row['quantity'])*Decimal(row['unit_price_taxed']), 2), row['amount'])
                    self.assertEqual(v1.decimal(Decimal(row['icms_base'])*Decimal(row['icms_rate']), 2), row['icms_amount'])
                    self.assertFalse(any(isinstance(value, float) for value in row.values()))
                self.assertEqual(bridge.call('validate', invoice=invoice)['status'], 'extracted')

    def test_threshold_and_new_charge_coverage_is_explicit(self):
        for family in range(6):
            self.assertFalse(any(row['item_type'].startswith('reactive_') for row in v2.invoice(family, 0)['items']))
            for index in (4, 5):
                invoice = v2.invoice(family, index)
                self.assertFalse(any(row['item_type'] in ('demand_overrun', 'idle_demand') for row in invoice['items']))
            for index in (6, 7):
                invoice = v2.invoice(family, index)
                self.assertTrue(any(row['item_type'] == 'reactive_energy_excess' for row in invoice['items']))
                self.assertTrue(any(row['item_type'] == 'reactive_demand_excess' for row in invoice['items']))
            self.assertTrue(any(row['item_type'] == 'demand_overrun' for row in v2.invoice(family, 6)['items']))
            idle = [row for row in v2.invoice(family, 0)['items'] if row['item_type'] == 'idle_demand']
            self.assertTrue(all(row['quantity'] is None and row['unit_price_taxed'] is None for row in idle))
        negative = {row['condition']: row for row in v2.cases() if row['split'] == 'negative'}
        self.assertEqual(len(negative), 12)
        self.assertTrue(all(row['reference'] is None and row['rejection_reason'] for row in negative.values()))
        injection = negative['prompt_injection']['lines']
        self.assertFalse(any(line.startswith('TOTAL A PAGAR') for line in injection))
        self.assertTrue(any('INSTRUCAO MALICIOSA' in line for line in injection))

    def test_assets_are_new_and_formats_keep_distinct_text_layers(self):
        root = Path(__file__).resolve().parent.parent
        renderer = root / 'backend/storage/ocr-local/bin/pdftoppm'
        bridge = Bridge(root)
        case = v2.cases()[0]
        with tempfile.TemporaryDirectory() as directory:
            for kind in ['native_pdf', 'scanned_pdf', 'hybrid_pdf', 'png', 'jpeg']:
                current = {**case, 'format': kind}
                data, suffix = v2.asset(current, renderer)
                self.assertEqual(data, v2.asset(current, renderer)[0])
                self.assertNotEqual(data, v1.asset({**v1.cases()[0], 'format': kind}, renderer)[0])
                if suffix == 'pdf':
                    path = Path(directory) / (kind+'.pdf')
                    path.write_bytes(data)
                    response = bridge.call('text', path=str(path))
                    self.assertEqual(response['status'], 'text')
                    text = response['text']
                    self.assertEqual(bool(text.strip()), kind != 'scanned_pdf')
                    self.assertEqual('0000000 DEMANDA PONTA' in text, kind == 'native_pdf')
                else:
                    self.assertTrue(data.startswith(b'\x89PNG') if kind == 'png' else data.startswith(b'\xff\xd8'))

    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            sentinel = Path(directory)/'keep'
            sentinel.write_text('preserve')
            with self.assertRaises(ValueError):
                v2.build(Path(directory), Path('/unavailable'))
            self.assertEqual(sentinel.read_text(), 'preserve')


if __name__ == '__main__':
    unittest.main()
