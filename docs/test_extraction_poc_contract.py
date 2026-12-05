"""Development-only contract and functional admission tests; no provider access."""

import copy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

import extraction_poc_corpus as corpus
from extraction_poc_compare import Experiment, GENERATION_SCHEMA, PATTERN_INSTRUCTION, candidate, field_map
from extraction_poc_contract import EXTRACTION_SCHEMA, INVOICE_SCHEMA, provider_schema, validate_extraction, validate_invoice
from extraction_poc_development import development_cases, manual_pattern
from extraction_poc_patterns import interpret, validate_pattern
from extraction_poc_runtime import INSTRUCTION, Ledger, StopRun


class FixtureBridge:
    def __init__(self, text):
        self.text = text
        self.calls = []

    def call(self, mode, **kwargs):
        self.calls.append(mode)
        if mode in ['text', 'ocr']:
            return {'status': 'text', 'text': self.text}
        if mode == 'validate':
            invoice = copy.deepcopy(kwargs['invoice'])
            invoice['warnings'] = []
            return {'status': 'extracted', 'invoice': invoice}
        raise AssertionError('Unexpected service access')


class ContractTest(unittest.TestCase):
    root = Path(__file__).resolve().parent.parent

    def setUp(self):
        self.cases, self.references = development_cases(self.root)
        self.generation = next(case for case in self.cases if case['id'] == 'family-01-case-01')
        self.invoice = copy.deepcopy(self.references[self.generation['id']])

    def experiment(self, directory, text=None, sha='development-only'):
        data = SimpleNamespace(root=self.root, manifest={'corpus_sha256': sha},
                               documents={self.generation['id']: self.generation}, path=lambda case: '/synthetic/source',
                               part=lambda case: {'text': 'synthetic-generation'})
        bridge = FixtureBridge(text if text is not None else '\n'.join(self.generation['lines']))
        return Experiment(data, bridge, Path(directory)), bridge

    def test_manual_fixtures_cover_only_generation_development_and_preserve_every_field(self):
        self.assertEqual(len(self.cases), 18)
        self.assertEqual({case['split'] for case in self.cases}, {'generation', 'development'})
        for case in self.cases:
            with self.subTest(case=case['id']):
                family = int(case['family'].split('-')[-1]) - 1
                parsed = interpret('\n'.join(case['lines']), manual_pattern(family))
                self.assertEqual(field_map(validate_invoice(parsed)), field_map(self.references[case['id']]))

    def test_provider_schema_keeps_enums_but_unsupported_string_constraints_stay_local(self):
        self.assertEqual(INVOICE_SCHEMA['properties']['tariff_modality']['enum'], ['blue', 'green'])
        self.assertEqual(INVOICE_SCHEMA['properties']['subgroup']['enum'], ['A4', 'AS'])
        wire = provider_schema(INVOICE_SCHEMA)
        self.assertNotIn('pattern', wire['properties']['reference_month'])
        self.assertIn('description', wire['properties']['reference_month'])
        self.assertNotIn('maxLength', wire['properties']['consumer_unit'])
        self.assertIn('pattern', INVOICE_SCHEMA['properties']['reference_month'])
        generation_wire = provider_schema(GENERATION_SCHEMA)
        self.assertIn('pattern', generation_wire['properties'])
        self.assertEqual(set(generation_wire['properties']), set(generation_wire['required']))
        bound = len(PATTERN_INSTRUCTION.encode()) + len(corpus.canonical(provider_schema(GENERATION_SCHEMA))) + 2048
        self.assertLessEqual(bound + 560, 12000)
        self.assertFalse(EXTRACTION_SCHEMA['additionalProperties'])

    def test_prompt_separates_billed_metered_dmcr_and_reactive_natures(self):
        self.assertIn('Linhas DADOS DE MEDICAO/DMCR usam metered_demand', INSTRUCTION)
        self.assertIn('reactive_nature not_applicable', INSTRUCTION)

        invoice = copy.deepcopy(self.invoice)
        technical = next(row for row in invoice['items'] if row['item_type'] == 'metered_demand')
        technical['reactive_nature'] = 'inductive'
        with self.assertRaises(ValueError):
            validate_invoice(invoice)

    def test_month_modality_decimals_float_unknown_fields_and_precision_are_rejected_without_repairs(self):
        for field, value in [('reference_month', '01/2026'), ('reference_month', '2026-13'), ('tariff_modality', 'Horaria Azul'),
                             ('subgroup', 'A3'), ('total_paid', 2119.85), ('total_paid', '2.119,85'),
                             ('total_paid', '2119.850'), ('total_paid', '1e3'), ('total_paid', '9999999999999.00')]:
            invoice = copy.deepcopy(self.invoice)
            invoice[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_invoice(invoice)
        self.invoice['unexpected'] = 'value'
        with self.assertRaises(ValueError):
            validate_invoice(self.invoice)

    def test_source_unit_string_keeps_leading_zeros_and_unknown_is_never_zero(self):
        self.invoice['consumer_unit'] = '0000000123'
        self.assertEqual(validate_invoice(self.invoice)['consumer_unit'], '0000000123')
        self.invoice['items'][0]['quantity'] = None
        before = copy.deepcopy(self.invoice)
        result = candidate({'status': 'extracted', 'invoice': self.invoice}, None)
        self.assertEqual(result['status'], 'rejected')
        self.assertEqual(self.invoice, before)

    def test_consistent_status_null_and_extra_response_fields_are_enforced(self):
        self.assertIsNone(validate_extraction({'status': 'rejected', 'invoice': None}))
        for value in [{'status': 'extracted', 'invoice': None}, {'status': 'rejected', 'invoice': self.invoice},
                      {'status': 'extracted', 'invoice': self.invoice, 'extra': True},
                      {'status': 'rejected', 'invoice': None, 'pattern': {}}]:
            with self.assertRaises(ValueError):
                validate_extraction(value, with_pattern='pattern' in value)

    def test_backend_warnings_are_preserved_but_cannot_be_supplied_by_model(self):
        self.invoice['warnings'] = ['existing_backend_warning']
        with self.assertRaises(ValueError):
            validate_extraction({'status': 'extracted', 'invoice': self.invoice})
        self.assertEqual(validate_invoice(self.invoice, from_bridge=True)['warnings'], self.invoice['warnings'])
        self.invoice['warnings'] = 'not-a-list'
        with self.assertRaises(ValueError):
            validate_invoice(self.invoice, from_bridge=True)

    def test_balanced_idle_reclassification_and_energy_component_swaps_are_rejected(self):
        for kind in ['idle_demand', 'active_consumption']:
            invoice = copy.deepcopy(self.invoice)
            row = next(row for row in invoice['items'] if row['item_type'] == kind)
            if kind == 'idle_demand':
                row.update(item_type='other_charge', tariff_component='other', time_slot='not_applicable', unit=None)
            else:
                row['tariff_component'] = 'energy_tusd' if row['tariff_component'] == 'energy_te' else 'energy_te'
            self.assertEqual(sum(Decimal(row['amount']) for row in invoice['items']), Decimal(invoice['total_paid']))
            self.assertEqual(candidate({'status': 'extracted', 'invoice': invoice}, None)['status'], 'rejected')

    def test_post_unit_reactive_nature_unknown_enum_and_float_item_are_rejected(self):
        for field, value in [('time_slot', 'off_peak'), ('unit', 'MWh'), ('reactive_nature', 'capacitive'),
                             ('tariff_component', 'anything'), ('amount', float('nan')), ('quantity', None), ('source_label', ' ')]:
            invoice = copy.deepcopy(self.invoice)
            row = next(row for row in invoice['items'] if row['item_type'] == 'active_consumption' and row['time_slot'] == 'peak')
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_invoice(invoice)

    def test_technical_dmcr_monetary_measurement_missing_and_duplicate_demand_are_rejected(self):
        for change in ['dmcr', 'money', 'missing', 'duplicate']:
            invoice = copy.deepcopy(self.invoice)
            if change == 'dmcr':
                invoice['items'][0]['source_label'] = 'DMCR'
            elif change == 'money':
                invoice['items'][0]['amount'] = '1.00'
            elif change == 'missing':
                invoice['items'].pop(0)
            else:
                invoice['items'].append(copy.deepcopy(invoice['items'][0]))
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_invoice(invoice)

    def test_explicit_idle_post_cannot_be_overwritten_by_matching(self):
        idle = [row for row in self.invoice['items'] if row['item_type'] == 'idle_demand']
        idle[0]['time_slot'], idle[1]['time_slot'] = idle[1]['time_slot'], idle[0]['time_slot']
        self.assertEqual(candidate({'status': 'extracted', 'invoice': self.invoice}, None)['status'], 'rejected')

    def test_correct_generation_roundtrip_is_admitted_and_detached_from_mutable_response(self):
        with tempfile.TemporaryDirectory() as directory:
            experiment, bridge = self.experiment(directory)
            pattern = manual_pattern(0)
            key = experiment.admit_pattern(self.generation, pattern, {'status': 'extracted', 'invoice': self.invoice})
            self.assertEqual(experiment.patterns[key]['admission'], 'generation_roundtrip')
            self.assertEqual(bridge.calls, ['text', 'validate'])
            pattern['rows'][0]['anchor'] = 'CHANGED'
            self.assertNotEqual(experiment.patterns[key]['pattern']['rows'][0]['anchor'], 'CHANGED')
            self.assertNotIn('invoice', experiment.patterns[key])

    def test_development_and_rejected_model_output_never_admit_patterns_or_read_source(self):
        with tempfile.TemporaryDirectory() as directory:
            experiment, bridge = self.experiment(directory)
            development = next(case for case in self.cases if case['split'] == 'development')
            for case, extracted in [(development, {'status': 'extracted', 'invoice': self.invoice}), (self.generation, {'status': 'rejected'})]:
                with self.assertRaises(ValueError):
                    experiment.admit_pattern(case, manual_pattern(0), extracted)
            self.assertFalse(bridge.calls)
            self.assertFalse(experiment.pattern_path.exists())

    def test_generation_flow_validates_extraction_then_requires_functional_admission(self):
        for valid in [True, False]:
            with tempfile.TemporaryDirectory() as directory:
                experiment, bridge = self.experiment(directory)
                invoice = copy.deepcopy(self.invoice)
                if not valid:
                    invoice['reference_month'] = '01/2026'
                response = {'status': 'generated', 'value': {'status': 'extracted', 'invoice': invoice, 'pattern': manual_pattern(0)}}
                experiment.client = SimpleNamespace(generate=lambda *args: copy.deepcopy(response))
                result = experiment.generate(self.generation, 'adaptive', pattern=True)
                self.assertEqual(result['status'], 'extracted' if valid else 'rejected')
                self.assertEqual(bool(experiment.patterns), valid)
                self.assertEqual('text' in bridge.calls, valid)
                self.assertEqual(result['generation']['pattern_status'], 'experimental_roundtrip_verified' if valid else 'rejected_untrusted_pattern')

    def test_roundtrip_mismatch_and_unknown_source_rows_never_enter_library(self):
        for source in ['\n'.join(self.generation['lines']), '\n'.join(self.generation['lines']) + '\nNOVA COBRANCA 1,00']:
            with tempfile.TemporaryDirectory() as directory:
                experiment, _ = self.experiment(directory, source)
                wrong = copy.deepcopy(self.invoice)
                if not source.endswith('NOVA COBRANCA 1,00'):
                    wrong['consumer_unit'] = 'DIFFERENT'
                with self.assertRaises(ValueError):
                    experiment.admit_pattern(self.generation, manual_pattern(0), {'status': 'extracted', 'invoice': wrong})
                self.assertFalse(experiment.patterns)
                self.assertFalse(experiment.pattern_path.exists())

    def test_partial_contract_anchors_bad_roles_and_old_candidate_library_are_refused(self):
        for change in ['anchor', 'role']:
            pattern = manual_pattern(0)
            if change == 'anchor':
                pattern['contracted'][0]['anchor'] = 'DEMANDA PONTA'
            else:
                pattern['rows'][-2].update(item_type='other_charge', component='other', unit=None, slot='not_applicable')
            with self.assertRaises(ValueError):
                validate_pattern(pattern)
        with tempfile.TemporaryDirectory() as directory:
            experiment, _ = self.experiment(directory)
            experiment.pattern_path.write_text(json.dumps({'old': {'pattern': manual_pattern(0)}}))
            with self.assertRaisesRegex(StopRun, 'missing_functional_admission'):
                self.experiment(directory)

    def test_observed_evaluation_is_blocked_before_any_reader_or_provider_call(self):
        sha = '0efea7a7b9289e244f97bd2cff412ed5152e00a8e9222ac273a1652762c2a392'
        with tempfile.TemporaryDirectory() as directory:
            experiment, bridge = self.experiment(directory, sha=sha)
            with self.assertRaisesRegex(StopRun, 'requires_new_reviewed_corpus'):
                experiment.run(['current', 'full', 'adaptive'])
            self.assertFalse(bridge.calls)

    def test_cli_blocks_observed_corpus_before_reading_credentials_or_temporary_assets(self):
        command = ['python3', str(self.root / 'docs/extraction_poc_compare.py')]
        plan = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(plan.returncode, 0)
        self.assertTrue(json.loads(plan.stdout)['observed_evaluation_blocked'])
        execution = subprocess.run(command + ['--execute', '--live', '--free-tier-confirmed', '--env-file', '/missing/secret-file'],
                                   capture_output=True, text=True)
        self.assertNotEqual(execution.returncode, 0)
        self.assertEqual(json.loads(execution.stdout)['reason'], 'observed_v1_evaluation_requires_new_reviewed_corpus')
        self.assertEqual(json.loads(execution.stdout)['external_calls'], 0)

    def test_shared_token_queries_are_attributed_to_both_arm_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / 'usage.sqlite', self.root, max_requests=20, max_arm=2)
            ledger.reserve('first-full', 'full', 'generateContent')
            ledger.reserve('shared-one', 'shared_context', 'countTokens')
            with self.assertRaisesRegex(StopRun, 'budget_limit'):
                ledger.reserve('second-full', 'full', 'generateContent')
            ledger.reserve('first-adaptive', 'adaptive', 'generateContent')
            ledger.reserve('shared-two', 'shared_context', 'countTokens')
            before = sum(row['attempts'] for row in ledger.counts())
            with self.assertRaisesRegex(StopRun, 'budget_limit'):
                ledger.reserve('shared-three', 'shared_context', 'countTokens')
            self.assertEqual(sum(row['attempts'] for row in ledger.counts()), before)
            ledger.db.close()

    def test_historical_export_refuses_changed_interpreter_without_touching_artifacts(self):
        paths = list((self.root / 'docs').glob('phase-13.2-comparison*.json'))
        before = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
        process = subprocess.run(['python3', str(self.root / 'docs/extraction_poc_report.py')], capture_output=True, text=True)
        self.assertNotEqual(process.returncode, 0)
        self.assertIn('Historical experiment requires measured commit', process.stderr)
        self.assertEqual(before, {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths})


if __name__ == '__main__':
    unittest.main()
