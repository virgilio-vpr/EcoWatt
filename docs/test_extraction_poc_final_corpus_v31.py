"""Reference preparation only; never extracts or scores held-out documents."""

from collections import Counter
from decimal import Decimal
import unittest

from extraction_poc_contract import validate_invoice
from extraction_poc_corpus import canonical, sha
from extraction_poc_final_corpus_v11 import cases as previous_cases
from extraction_poc_final_corpus_v31 import cases


class FreshReferenceTests(unittest.TestCase):
    def test_protocol_splits_and_formats_preserved(self):
        documents = cases()
        self.assertEqual(len({case['id'] for case in documents}), 60)
        self.assertEqual(Counter(case['split'] for case in documents),
                         {'generation': 6, 'development': 12, 'evaluation': 30, 'negative': 12})
        evaluation = [case for case in documents if case['split'] == 'evaluation']
        self.assertEqual(Counter(case['modality'] for case in evaluation), {'blue': 15, 'green': 15})
        self.assertEqual(sum(case['condition'] == 'known_layout' for case in evaluation), 18)
        self.assertEqual(len({case['format'] for case in evaluation}), 5)

    def test_new_sources_and_references_do_not_reuse_observed_values(self):
        previous = previous_cases()
        old_sources = {sha('\n'.join(case['lines']).encode()) for case in previous}
        old_references = {sha(canonical(case['reference'])) for case in previous if case['reference']}
        for case in cases():
            self.assertNotIn(sha('\n'.join(case['lines']).encode()), old_sources)
            if case['reference']:
                self.assertNotIn(sha(canonical(case['reference'])), old_references)

    def test_reference_contract_and_exact_totals_without_extraction(self):
        for case in cases():
            if case['reference'] is None:
                self.assertEqual(case['split'], 'negative')
                continue
            invoice = case['reference']
            validate_invoice(invoice, allow_unresolved=False)
            self.assertEqual(sum((Decimal(item['amount']) for item in invoice['items']), Decimal(0)),
                             Decimal(invoice['total_paid']))
            self.assertTrue(invoice['reference_month'].startswith('2027-'))
            self.assertTrue(invoice['consumer_unit'].startswith('009730'))

    def test_negative_expectations_remain_explicit_not_parser_derived(self):
        negatives = [case for case in cases() if case['split'] == 'negative']
        self.assertEqual(len({case['condition'] for case in negatives}), 12)
        self.assertTrue(all(case['reference'] is None and case['expected_status'] == 'reject' for case in negatives))
        missing_month = next(case for case in negatives if case['condition'] == 'missing_month')
        self.assertFalse(any(line.startswith('Mes/Ano:') for line in missing_month['lines']))


if __name__ == '__main__':
    unittest.main()
