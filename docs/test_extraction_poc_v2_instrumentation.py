"""Hermetic scoring, admission and ledger tests; no provider calls or blind evaluation."""

import copy
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import extraction_poc_corpus as c
import extraction_poc_corpus_v2 as v2
from extraction_poc_execute_v2 import ExperimentV2
from extraction_poc_metrics_v2 import aggregate, assignment, cost_comparison, distribution, score_observation
from extraction_poc_prepare_v2 import FILES, PreparedCorpus, code_freeze, ledger_snapshot, prepare
from extraction_poc_resources_v2 import ResourceInterval
from extraction_poc_runtime import StopRun
from extraction_poc_telemetry_v2 import MeasuredBridge, observe_response

ROOT = Path(__file__).resolve().parent.parent


class RejectingBridge:
    def call(self, mode, **values):
        return {'status': 'rejected'}


def fixture(root):
    docs = root/'docs'
    docs.mkdir()
    for name in FILES+['phase-13.2-synthetic-manifest.json']:
        shutil.copyfile(ROOT/'docs'/name, docs/name)
    (root/'backend').mkdir()
    shutil.copyfile(ROOT/'backend/composer.lock', root/'backend/composer.lock')
    assets = root/'sample'
    (assets/'assets').mkdir(parents=True)
    manifest = json.loads((docs/FILES[0]).read_text())
    for row in manifest['documents']:
        content = ('test asset '+row['id']).encode()
        (assets/row['asset']).write_bytes(content)
        row['asset_sha256'] = c.sha(content)
    manifest['corpus_sha256'] = c.sha(c.canonical(manifest['documents']))
    (docs/FILES[0]).write_text(json.dumps(manifest))
    ledger = root/'ledger.sqlite'
    with closing(sqlite3.connect(ledger)) as db:
        db.executescript('CREATE TABLE attempts(arm TEXT, result TEXT, reserved_cost TEXT); CREATE TABLE flags(name TEXT, value TEXT);')
        db.execute('INSERT INTO attempts VALUES(?,?,?)', ('historical', '{}', '0.0136'))
        db.commit()
    return assets, ledger


class InstrumentationTest(unittest.TestCase):
    def setUp(self):
        self.reference = v2.invoice(0, 0)

    def test_rejected_but_partially_correct_response_is_counted_before_validation(self):
        result = observe_response(self.reference, {'status': 'extracted', 'invoice': self.reference}, RejectingBridge())
        self.assertFalse(result['accepted'])
        self.assertEqual(result['prevalidation']['exact_fields'], result['prevalidation']['expected_fields'])
        self.assertEqual(result['postvalidation']['exact_fields'], 0)
        self.assertEqual(result['postvalidation']['expected_fields'], result['prevalidation']['expected_fields'])

    def test_semantic_error_with_balanced_total_remains_one_error_in_alignment(self):
        observed = copy.deepcopy(self.reference)
        row = next(row for row in observed['items'] if row['tariff_component'] == 'energy_te')
        row['tariff_component'] = 'energy_tusd'
        result = score_observation(self.reference, observed)
        self.assertEqual(result['expected_fields']-result['exact_fields'], 1)
        self.assertFalse(result['exact_match'])
        self.assertEqual(result['by_field']['tariff_component']['exact'], len(observed['items'])-1)

    def test_reordering_duplicate_labels_does_not_create_spurious_errors(self):
        observed = copy.deepcopy(self.reference)
        observed['items'].reverse()
        self.assertTrue(score_observation(self.reference, observed)['exact_match'])
        self.assertEqual(assignment([[4, 1, 3], [2, 0, 5], [3, 2, 2]]), [(0, 1), (1, 0), (2, 2)])

    def test_missing_null_float_and_nonfinite_do_not_turn_into_correct_zero(self):
        for bad in [None, 0.0, 'NaN', '0.00']:
            observed = copy.deepcopy(self.reference)
            observed['total_paid'] = bad
            self.assertFalse(next(row for row in score_observation(self.reference, observed)['checks'] if row['path']=='total_paid')['exact'])
        observed = copy.deepcopy(self.reference)
        row = next(row for row in observed['items'] if row['quantity'] is None)
        del row['quantity']
        failed = [row for row in score_observation(self.reference, observed)['checks'] if not row['exact']]
        self.assertEqual(len(failed), 1)
        self.assertFalse(failed[0]['observed_present'])

    def test_invented_item_preserves_recall_but_penalizes_precision_and_exactness(self):
        observed = copy.deepcopy(self.reference)
        observed['items'].append(copy.deepcopy(observed['items'][0]))
        result = score_observation(self.reference, observed)
        self.assertFalse(result['exact_match'])
        self.assertEqual(result['item_recall'], '1.000000')
        self.assertEqual(result['unmatched_observed_items'], 1)
        self.assertLess(result['item_precision'], '1.000000')
        observed['items'][0]['injected'] = 'unknown'
        self.assertTrue(score_observation(self.reference, observed)['extra_fields_or_items'])

    def test_reject_all_cannot_hide_denominator_and_malformed_output_is_bounded(self):
        empty = score_observation(self.reference, {'items': 'invalid'})
        self.assertEqual(empty['exact_fields'], 0)
        self.assertGreater(empty['expected_fields'], 100)
        large = score_observation(self.reference, {'items': [None]*121})
        self.assertEqual(large['observation_truncated_items'], 1)
        self.assertEqual(large['observed_items'], 121)

    def test_aggregation_excludes_development_but_retains_failed_evaluations(self):
        good = score_observation(self.reference, self.reference)
        bad = score_observation(self.reference, None)
        rows = [{'arm': 'full', 'split': split, 'format': 'png', 'modality': 'blue', 'condition': 'known_layout',
                 'accepted': accepted, 'prevalidation': metrics, 'postvalidation': metrics, 'wall_ms': wall}
                for split, accepted, metrics, wall in [('generation', True, good, 1), ('development', True, good, 2),
                                                     ('evaluation', True, good, 10), ('evaluation', False, bad, 20)]]
        result = aggregate(rows)['full']
        self.assertEqual(result['all']['documents'], 2)
        self.assertEqual(result['all']['prevalidation_expected_fields'], 2*good['expected_fields'])
        self.assertEqual(result['all']['prevalidation_exact_fields'], good['exact_fields'])
        self.assertEqual(result['format/png']['latency_ms'], {'n': 2, 'median': 15, 'p95_nearest_rank': 20, 'maximum': 20})
        self.assertIsNone(distribution([])['p95_nearest_rank'])
        self.assertEqual(cost_comparison('0.00', '0.00')['status'], 'inconclusive')
        self.assertEqual(cost_comparison('10', '8')['adaptive_to_full_ratio'], '0.800000')

    def test_reference_review_is_not_inferred_and_v1_certificate_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets, _ = fixture(root)
            data = PreparedCorpus(root, assets)
            self.assertFalse(data.verify_review(None))
            approval = root/'approval.json'
            approval.write_text(json.dumps({'approved_for_comparative_measurement': True, 'reviewer': 'user', 'reviewed_at': 'test', 'version': v2.VERSION,
                                            'files_sha256': data.review_hashes}))
            self.assertTrue(data.verify_review(approval))
            approval.write_text((ROOT/'docs/phase-13.2-reference-approval.json').read_text())
            with self.assertRaises(ValueError):
                data.verify_review(approval)

    def test_asset_tampering_and_symlinks_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets, _ = fixture(root)
            data = PreparedCorpus(root, assets)
            row = next(iter(data.documents.values()))
            path = data.path(row)
            original = path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                PreparedCorpus(root, assets)
            path.unlink()
            outside = root/'outside'
            outside.write_bytes(original)
            path.symlink_to(outside)
            with self.assertRaises(ValueError):
                PreparedCorpus(root, assets)

    def test_readonly_ledger_preserves_bytes_rejects_wal_and_never_creates_book(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            _, ledger = fixture(root)
            before = ledger.read_bytes()
            self.assertEqual(ledger_snapshot(ledger)['attempts'], 1)
            self.assertEqual(ledger.read_bytes(), before)
            Path(str(ledger)+'-wal').write_bytes(b'active')
            with self.assertRaises(StopRun):
                ledger_snapshot(ledger)
            missing = root/'missing.sqlite'
            with self.assertRaises(FileNotFoundError):
                ledger_snapshot(missing)
            self.assertFalse(missing.exists())

    def test_freeze_changes_and_active_budget_block_before_transport(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets, ledger = fixture(root)
            with closing(sqlite3.connect(ledger)) as db:
                db.executemany('INSERT INTO attempts VALUES(?,?,?)', [('full', '{}', '0.0136')]*60+[('adaptive', '{}', '0.0136')]*60+[('shared_context', '{}', '0')]*60+[('historical', '{}', '0')]*3)
                db.commit()
            report = prepare(root, assets, ledger)
            self.assertEqual(report['ledger']['attempts'], 184)
            self.assertEqual(report['active_limits'], {'provider': 200, 'arm': 100})
            self.assertEqual(report['worst_case_next_round']['projected_provider_attempts'], 364)
            self.assertEqual(report['worst_case_next_round']['projected_attributed_by_arm'], {'full': 180, 'adaptive': 180})
            self.assertFalse(report['measurement_enabled'])
            frozen = root/'freeze.json'
            frozen.write_text(json.dumps(code_freeze(root)))
            prepare(root, assets, ledger, freeze=frozen)
            (root/'docs/extraction_poc_metrics_v2.py').write_text('changed')
            with self.assertRaises(StopRun):
                prepare(root, assets, ledger, freeze=frozen)

    def test_measured_bridge_records_process_resources_and_keeps_raw_out_of_telemetry(self):
        bridge = MeasuredBridge(ROOT)
        result = bridge.call('validate', invoice=self.reference)
        self.assertEqual(result['status'], 'extracted')
        record = bridge.calls[0]
        self.assertGreater(record['child_process_peak_rss_kib'], 0)
        self.assertIsNotNone(record['child_cpu_ms'])
        self.assertNotIn('invoice', record)
        self.assertEqual(bridge.observations, [self.reference])

    def test_executor_collects_partial_rejection_with_mock_transport_on_generation_only(self):
        case = {**v2.cases()[0], 'asset_sha256':'unit-test-asset'}
        data = SimpleNamespace(root=ROOT, manifest={'corpus_sha256':'unit-test-only'}, documents={case['id']:case},
                               references={case['id']:{'invoice':self.reference}}, part=lambda row:{})
        raw = copy.deepcopy(self.reference)
        raw['items'][2]['tariff_component']='energy_te'
        client = SimpleNamespace(generate=lambda *args:{'status':'generated','value':{'status':'extracted','invoice':raw}})
        with tempfile.TemporaryDirectory() as folder:
            experiment = ExperimentV2(data, MeasuredBridge(ROOT), Path(folder)/'runtime', client)
            summary = experiment.run(['full'], limit=1)
            row = json.loads((Path(folder)/'runtime/results.json').read_text())[0]
            self.assertFalse(row['accepted'])
            self.assertGreater(row['prevalidation']['exact_fields'], 0)
            self.assertEqual(row['postvalidation']['exact_fields'], 0)
            self.assertEqual(summary['arms']['full']['evaluation_processed'], 0)
            self.assertEqual(summary['cost_comparison']['status'], 'inconclusive')

    def test_three_arm_runner_and_shared_resume_use_mock_generation_fixture_only(self):
        case = {**v2.cases()[0], 'asset_sha256':'unit-test-asset'}
        data = SimpleNamespace(root=ROOT, manifest={'corpus_sha256':'mock-only-three-arm'}, documents={case['id']:case},
                               references={case['id']:{'invoice':self.reference}}, part=lambda row:{}, path=lambda row:Path('/mock'))
        calls = []
        def generate(case, part, instruction, schema, arm, purpose):
            raw = {'status':'extracted', 'invoice':copy.deepcopy(self.reference)}
            if arm == 'adaptive':
                raw['pattern'] = None
            return {'status':'generated', 'value':raw}
        def context(*args):
            calls.append(args)
            return {'status':'counted', 'document_tokens':123}
        client = SimpleNamespace(generate=generate, call=context)
        class MockBridge:
            deadline = None
            def __init__(self, reference):
                self.reference, self.calls, self.observations = reference, [], []
            def call(self, mode, **values):
                if mode == 'financial':
                    return {'status':'calculated', 'reference':{'total':'1.00'}, 'observed':{'total':'1.00'},
                            'context':'mock-only', 'duration_ms':0}
                return {'status':'extracted', 'invoice':copy.deepcopy(self.reference)}
        with tempfile.TemporaryDirectory() as folder:
            experiment = ExperimentV2(data, MockBridge(self.reference), Path(folder)/'runtime', client)
            experiment.prepare_shared()
            experiment.prepare_shared()
            self.assertEqual(len(calls), 1)
            summary = experiment.run(['current', 'full', 'adaptive'], limit=3)
            self.assertEqual(set(summary['arms']), {'current','full','adaptive'})
            self.assertTrue(all(value['evaluation_processed']==0 for value in summary['arms'].values()))
            rows = json.loads((Path(folder)/'runtime/results.json').read_text())
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(row['postvalidation']['exact_match'] for row in rows))
            replay = experiment.run(['current', 'full', 'adaptive'], limit=3)
            self.assertEqual(replay['arms']['full']['documents_processed'], 1)

    def test_resource_interval_integrates_nonoverlapping_samples_and_stops_polling(self):
        from decimal import Decimal
        meter = ResourceInterval(interval=0.001)
        report = meter.stop()
        self.assertIs(report, meter.stop())
        self.assertFalse(meter.thread.is_alive())
        self.assertGreater(report['sampled_tree_peak_rss_kib'], 0)
        self.assertGreaterEqual(report['samples'], 2)
        expected = Decimal(report['cpu_seconds'])/3600*Decimal('0.10')+Decimal(report['sampled_rss_gib_hours'])*Decimal('0.01')
        self.assertEqual(report['estimated_local_equivalent_usd'], format(expected, '.12f'))

    def test_cli_execute_cannot_load_credential_when_approvals_are_pending(self):
        import extraction_poc_execute_v2 as runner
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'runtime'
            with patch('sys.argv', ['execute-v2', '--execute', '--free-tier', '--runtime', str(path)]), patch.object(runner, 'Gemini', side_effect=AssertionError('credential access')):
                self.assertEqual(runner.main(), 1)
            self.assertFalse(path.exists())


if __name__ == '__main__':
    unittest.main()
