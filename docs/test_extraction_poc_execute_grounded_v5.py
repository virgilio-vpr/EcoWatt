import contextlib
import copy
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import extraction_poc_execute_grounded_v5 as live
import extraction_poc_corpus_v2 as corpus
from extraction_poc_offline_v2 import manual_pattern_v2


class FixtureBridge:
    def __init__(self, text, ocr=None):
        self.text, self.ocr, self.validations = text, ocr, []

    def call(self, mode, **values):
        if mode in ['text', 'ocr']:
            text = self.text if mode == 'text' else self.ocr
            return {'status': 'text', 'text': text} if text is not None else {'status': 'unavailable'}
        if mode != 'validate':
            raise AssertionError(mode)
        self.validations.append(copy.deepcopy(values['invoice']))
        return {'status': 'extracted', 'invoice': {**values['invoice'], 'warnings': []}}


class GroundedExecutorTest(unittest.TestCase):
    def setUp(self):
        fixture = next(row for row in corpus.cases() if row['id'] == 'v2-family-04-case-01')
        self.raw = {'status': 'extracted', 'invoice': copy.deepcopy(fixture['reference'])}
        self.text = '\n'.join(fixture['lines'])
        self.pattern = manual_pattern_v2(fixture)
        self.case = {key: fixture[key] for key in ['id', 'split', 'family']}
        self.case['asset_sha256'] = 'synthetic'
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

    def experiment(self, bridge, raw):
        client = SimpleNamespace(generate_candidate=lambda *args: {'status': 'generated', 'value': copy.deepcopy(raw)})
        # A deliberately wrong reference must not change the admission decision.
        reference = copy.deepcopy(self.raw['invoice'])
        reference['total_paid'] = '1.00'
        data = SimpleNamespace(path=lambda case: Path('/synthetic'), part=lambda case: {'text': 'fixture'},
                               references={self.case['id']: {'invoice': reference}})
        return live.GroundedExperiment(data, bridge, self.temporary.name, client, 'offline')

    def mutated(self, mutation):
        raw = copy.deepcopy(self.raw)
        items = raw['invoice']['items']
        index = next(i for i, row in enumerate(items) if row['item_type'] == 'idle_demand')
        if mutation == 'invented_quantity': items[index]['quantity'] = '1316.610'
        elif mutation == 'omitted': items.pop(index)
        elif mutation == 'duplicated': items.append(copy.deepcopy(items[index]))
        elif mutation == 'shifted_columns':
            items[index]['amount'], items[index]['pis_cofins_amount'] = items[index]['pis_cofins_amount'], items[index]['amount']
        return raw

    def test_full_pattern_generation_and_fallback_reject_tampering_before_php(self):
        for mutation in ['invented_quantity', 'omitted', 'duplicated', 'shifted_columns']:
            for route in ['full', 'pattern', 'fallback']:
                with self.subTest(mutation=mutation, route=route):
                    raw = self.mutated(mutation)
                    if route == 'pattern': raw['pattern'] = self.pattern
                    before = copy.deepcopy(raw)
                    bridge = FixtureBridge(self.text)
                    experiment = self.experiment(bridge, raw)
                    if route == 'fallback': result = experiment.adaptive({**self.case, 'split': 'development'})
                    else: result = experiment.generate(self.case, 'full' if route == 'full' else 'adaptive', route == 'pattern')
                    self.assertEqual(result['status'], 'rejected')
                    self.assertEqual(bridge.validations, [])
                    self.assertEqual(experiment.patterns, {})
                    self.assertEqual(raw, before)

    def test_valid_generation_admits_pattern_and_reuses_with_receipts(self):
        bridge = FixtureBridge(self.text, self.text)
        experiment = self.experiment(bridge, {**self.raw, 'pattern': self.pattern})
        generated = experiment.adaptive(self.case)
        self.assertEqual(generated['status'], 'extracted')
        self.assertEqual(generated['generation']['pattern_status'], 'experimental_grounded_roundtrip_verified')
        reused = experiment.adaptive({**self.case, 'split': 'development'})
        self.assertEqual(reused['status'], 'extracted')
        self.assertFalse(reused['llm_used'])
        self.assertEqual(reused['source_adapter'], live.VERSION)
        self.assertEqual([row['mode'] for row in reused['source_checks']], ['text', 'ocr'])

    def test_local_interpreter_output_cannot_bypass_guard(self):
        for mutation in ['invented_quantity', 'omitted', 'duplicated', 'shifted_columns']:
            bridge = FixtureBridge(self.text)
            with self.subTest(mutation=mutation), patch.object(live, 'interpret_source', return_value=self.mutated(mutation)['invoice']):
                self.assertEqual(live.read_local('/synthetic', self.pattern, bridge)['status'], 'rejected')
                self.assertEqual(bridge.validations, [])

    def test_pattern_omitting_known_source_rows_cannot_be_admitted(self):
        pattern = copy.deepcopy(self.pattern)
        pattern['rows'] = [row for row in pattern['rows'] if row['item_type'] != 'idle_demand']
        experiment = self.experiment(FixtureBridge(self.text), {**self.raw, 'pattern': pattern})
        result = experiment.adaptive(self.case)
        self.assertEqual(result['generation']['pattern_status'], 'rejected_untrusted_pattern')
        self.assertEqual(experiment.patterns, {})

    def test_conflicting_charge_sources_stop_full_generation_and_fallback_before_php(self):
        changed = self.text.replace('1.316,61', '1.316,62')
        self.assertNotEqual(changed, self.text)
        for route in ['full', 'pattern', 'fallback']:
            bridge = FixtureBridge(self.text, changed)
            raw = {**self.raw, 'pattern': self.pattern} if route == 'pattern' else self.raw
            experiment = self.experiment(bridge, raw)
            with self.subTest(route=route):
                result = experiment.adaptive({**self.case, 'split': 'development'}) if route == 'fallback' else experiment.generate(self.case, 'full', route == 'pattern')
                self.assertEqual(result['reason'], 'native_ocr_conflict')
                self.assertEqual(bridge.validations, [])

    def test_local_technical_reading_conflict_forbids_fallback_even_when_native_is_complete(self):
        parsed = live.interpret_source(self.text, self.pattern)
        changed = copy.deepcopy(parsed)
        next(row for row in changed['items'] if row['item_type'] == 'metered_demand')['quantity'] = '999.000'
        bridge = FixtureBridge(self.text, self.text)
        experiment = self.experiment(bridge, self.raw)
        experiment.patterns['fixture'] = {'pattern': self.pattern, 'local_adapter': live.VERSION, 'source_checks': [True]}
        with patch.object(live, 'interpret_source', side_effect=[parsed, changed]), \
                patch.object(experiment, 'generate', side_effect=AssertionError('fallback on conflict')):
            result = experiment.adaptive({**self.case, 'split': 'development'})
        self.assertEqual(result['reason'], 'native_ocr_conflict')
        self.assertEqual(bridge.validations, [])

    def test_ocr_completes_missing_native_readings_without_silent_value_repair(self):
        native = '\n'.join(line for line in self.text.splitlines() if not line.startswith('0000000 '))
        bridge = FixtureBridge(native, self.text)
        result = live.read_local('/synthetic', self.pattern, bridge)
        self.assertEqual(result['status'], 'extracted')
        self.assertTrue(result['method'].startswith('ocr_'))

    def test_missing_source_or_broken_declared_columns_do_not_fall_through(self):
        for native, ocr in [(None, None), (self.text.replace('BASE_ICMS', 'UNKNOWN'), self.text)]:
            bridge = FixtureBridge(native, ocr)
            result = self.experiment(bridge, self.raw).generate(self.case, 'full')
            self.assertEqual(result['status'], 'rejected')
            self.assertEqual(bridge.validations, [])

    def test_unguarded_extraction_and_historical_pattern_receipts_are_refused(self):
        experiment = self.experiment(FixtureBridge(self.text), self.raw)
        with self.assertRaises(ValueError): experiment.admit_pattern(self.case, self.pattern, self.raw)
        experiment.patterns['old'] = {'pattern': self.pattern, 'local_adapter': 'v4'}
        with self.assertRaises(live.StopRun): experiment.adaptive({**self.case, 'split': 'development'})

    def test_uncovered_technical_quantity_is_explicitly_not_claimed_as_grounded(self):
        raw = copy.deepcopy(self.raw)
        next(row for row in raw['invoice']['items'] if row['item_type'] == 'metered_demand')['quantity'] = '999.000'
        # This spy accepts PHP input: it isolates the bounded source guard's limit.
        bridge = FixtureBridge(self.text)
        result = self.experiment(bridge, raw).generate(self.case, 'full')
        self.assertEqual(result['status'], 'extracted')
        self.assertEqual(result['source_grounding']['coverage'], 'idle_demand_and_known_DIC_COSIP_rows_only')

    def test_evaluation_and_negative_splits_are_blocked(self):
        experiment = self.experiment(FixtureBridge(self.text), self.raw)
        for split in ['evaluation', 'negative']:
            for action in [experiment.adaptive, lambda case: experiment.generate(case, 'full')]:
                with self.assertRaises(live.StopRun): action({**self.case, 'split': split})

    def test_existing_runtime_patterns_are_preserved(self):
        path = Path(self.temporary.name) / 'patterns.json'
        path.write_text('historical fixture')
        with self.assertRaises(live.StopRun):
            self.experiment(FixtureBridge(self.text), self.raw)
        self.assertEqual(path.read_text(), 'historical fixture')

    def test_changed_pattern_columns_cannot_be_admitted(self):
        pattern = copy.deepcopy(self.pattern)
        pattern['regular_columns'][0:2] = reversed(pattern['regular_columns'][0:2])
        experiment = self.experiment(FixtureBridge(self.text), {**self.raw, 'pattern': pattern})
        result = experiment.adaptive(self.case)
        self.assertEqual(result['generation']['pattern_status'], 'rejected_untrusted_pattern')
        self.assertEqual(experiment.patterns, {})

    def test_omitted_and_duplicated_source_charge_rows_are_rejected_before_php(self):
        lines = self.text.splitlines()
        index = lines.index('DEMANDA LEI ESTADUAL 16.886/18')
        for changed in [lines[:index]+lines[index+2:], lines+lines[index:index+2]]:
            bridge = FixtureBridge('\n'.join(changed))
            result = self.experiment(bridge, self.raw).generate(self.case, 'full')
            self.assertEqual(result['status'], 'rejected')
            self.assertEqual(bridge.validations, [])

    def test_execute_is_blocked_without_ledger_credentials_or_network(self):
        with patch('sys.argv', ['candidate', '--execute']), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(live.main(), 1)
        self.assertIn('"credentials_loaded": false', output.getvalue())
        self.assertIn('"external_calls": 0', output.getvalue())


if __name__ == '__main__':
    unittest.main()
