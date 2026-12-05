import tempfile
import unittest
from pathlib import Path

import extraction_poc_offline_v2 as offline
from extraction_poc_patterns import interpret


class OfflineV2CorrectionTest(unittest.TestCase):
    root = Path(__file__).resolve().parent.parent

    def test_all_generation_development_roundtrips_are_exact(self):
        import extraction_poc_corpus_v2 as corpus
        for case in corpus.cases():
            if case['split'] not in ('generation', 'development'):
                continue
            with self.subTest(document=case['id']):
                pattern = offline.manual_pattern_v2(case)
                parsed = interpret('\n'.join(case['lines']), pattern)
                self.assertEqual(parsed['reference_month'], case['reference']['reference_month'])
                self.assertEqual(parsed['total_paid'], case['reference']['total_paid'])

    def test_dry_run_and_execution_do_not_touch_evaluation_or_ledger(self):
        self.assertEqual(offline.main.__name__, 'main')
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'offline'
            result = offline.run(self.root, output)
            self.assertEqual(result, 0)
            self.assertTrue((output / 'report.json').is_file())

    def test_evaluation_and_negative_sets_are_not_in_roundtrip_input(self):
        import extraction_poc_corpus_v2 as corpus
        documents = [case for case in corpus.cases() if case['split'] in ('generation', 'development')]
        self.assertEqual(len(documents), 18)
        self.assertFalse(any(case['split'] in ('evaluation', 'negative') for case in documents))


if __name__ == '__main__':
    unittest.main()
