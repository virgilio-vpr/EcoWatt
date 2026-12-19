"""Offline final-comparison preparation gate tests."""

import json
from pathlib import Path
import tempfile
import unittest

from extraction_poc_final_comparison_v31 import execute_gate, prepare


ROOT = Path(__file__).resolve().parent.parent


class FinalComparisonV31Tests(unittest.TestCase):
    def test_preparation_freeze_is_blocked_and_ledger_preserved(self):
        freeze = prepare(ROOT)
        self.assertFalse(freeze['ready_for_external_execution'])
        self.assertFalse(freeze['execution_authorized'])
        self.assertFalse(freeze['credentials_loaded'])
        self.assertEqual(freeze['external_calls'], 0)
        self.assertEqual(freeze['ledger_attempts'], 577)
        self.assertEqual(freeze['ledger_sha256'],
                         '2f2dbec57ab63bd0bf62d6014ad9d0251fe109b3c17d68a7346dbdb455799ffc')

    def test_missing_specific_authorization_blocks_before_credentials(self):
        freeze = prepare(ROOT)
        with tempfile.TemporaryDirectory() as folder:
            freeze_path = Path(folder) / 'freeze.json'
            freeze_path.write_text(json.dumps(freeze))
            with self.assertRaisesRegex(ValueError, 'specific_execution_authorization_required'):
                execute_gate(ROOT, Path(folder) / 'authorization.json', freeze_path)


if __name__ == '__main__':
    unittest.main()
