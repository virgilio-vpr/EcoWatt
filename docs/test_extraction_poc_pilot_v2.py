import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import extraction_poc_pilot_v2 as pilot
from extraction_poc_runtime import StopRun


class DevelopmentPilotTest(unittest.TestCase):
    root = Path(__file__).resolve().parent.parent

    def book(self):
        return {'attempts': 368, 'by_arm': {'full': 122, 'adaptive': 120, 'shared_context': 122, 'historical': 4},
                'paused': False, 'interrupted': 0, 'reserved_cost_equivalent_usd': '3.3320'}

    def test_counts_include_preflight_shared_attribution_and_all_fallbacks(self):
        projected = pilot.projection(self.book())
        self.assertEqual(projected['provider'], 383)
        self.assertEqual(projected['attributed_by_arm'], {'full': 189, 'adaptive': 191})
        self.assertEqual(projected['reserved_cost_equivalent_usd'], '3.4408')

    def test_capacity_checks_each_limit_and_ledger_health(self):
        for update in [{'attempts': 386}, {'paused': True}, {'interrupted': 1},
                       {'reserved_cost_equivalent_usd': '14.90'},
                       {'by_arm': {'full': 140, 'adaptive': 120, 'shared_context': 122}},
                       {'by_arm': {'full': 122, 'adaptive': 131, 'shared_context': 122}}]:
            with self.subTest(update=update), self.assertRaises(StopRun):
                pilot.projection({**self.book(), **update})

    def fixture(self, folder):
        rows, references = [], {}
        for identifier in pilot.SELECTED:
            index = int(identifier[-2:])
            content = identifier.encode()
            (folder / identifier).write_bytes(content)
            reference = {'invoice': {'fixture': identifier}}
            references[identifier] = reference
            rows.append({'id': identifier, 'split': 'generation' if index == 1 else 'development',
                         'modality': 'blue' if 'family-01-' in identifier else 'green',
                         'format': {1: 'native_pdf', 2: 'scanned_pdf', 3: 'hybrid_pdf'}[index],
                         'expected_status': 'accept', 'asset': identifier, 'asset_sha256': pilot.sha(content),
                         'reference_sha256': pilot.sha(pilot.canonical(reference))})
        return {'documents': rows}, references

    def test_selection_refuses_evaluation_and_negative_reclassification(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            manifest, references = self.fixture(folder)
            self.assertEqual(len(pilot.select_documents(manifest, references, folder)), 6)
            for split in ['evaluation', 'negative']:
                changed = copy.deepcopy(manifest)
                changed['documents'][0]['split'] = split
                with self.assertRaises(StopRun):
                    pilot.select_documents(changed, references, folder)

    def test_changed_asset_reference_and_path_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            manifest, references = self.fixture(folder)
            altered = copy.deepcopy(references)
            altered[pilot.SELECTED[0]]['invoice']['fixture'] = 'changed'
            with self.assertRaises(StopRun):
                pilot.select_documents(manifest, altered, folder)
            changed = copy.deepcopy(manifest)
            changed['documents'][0]['asset'] = '/etc/hosts'
            with self.assertRaises(StopRun):
                pilot.select_documents(changed, references, folder)
            (folder / pilot.SELECTED[0]).write_text('changed')
            with self.assertRaises(StopRun):
                pilot.select_documents(manifest, references, folder)

    def test_real_preparation_never_reads_credentials_or_opens_network(self):
        archived_book = json.loads((self.root / 'docs/phase-13.2-correction-pilot-v2.json').read_text())['ledger_before']
        with patch.object(pilot, 'ledger_snapshot', return_value=archived_book), patch('urllib.request.urlopen', side_effect=AssertionError('network forbidden')), \
                patch('extraction_poc_runtime.Gemini.__init__', side_effect=AssertionError('credentials forbidden')):
            report = pilot.prepare(self.root, Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
        self.assertFalse(report['external_execution_enabled'])
        self.assertFalse(report['new_authorization_recorded'])
        self.assertEqual(sum(row['max_requests'] for row in report['request_schedule']), 15)
        self.assertEqual({row['split'] for row in report['documents']}, {'generation', 'development'})
        self.assertFalse(report['success_criteria']['fallback_counts_as_successful_pattern_reuse'])

    def test_old_candidate_is_preserved_and_changed_code_is_refused(self):
        with patch.object(pilot, 'code_freeze', return_value={'changed': True}):
            with self.assertRaisesRegex(StopRun, 'corrected_candidate_changed'):
                pilot.prepare(self.root, Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))


if __name__ == '__main__':
    unittest.main()
