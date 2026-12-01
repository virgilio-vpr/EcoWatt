"""Hermetic tests for the comparative harness and its admission/safety boundaries."""

import copy
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
import urllib.error

import extraction_poc_corpus as corpus
from extraction_poc_compare import Bridge, Experiment, candidate, field_map, score
from extraction_poc_patterns import REGULAR, SHORT, interpret, validate_pattern
from extraction_poc_runtime import Corpus, Gemini, Ledger, StopRun, strict_json


def pattern():
    rows = []
    for label, kind, component, slot, unit, short in [
        ('DEMANDA PONTA', 'measured_demand', 'demand', 'peak', 'kW', False),
        ('DEMANDA FORA DE PONTA', 'measured_demand', 'demand', 'off_peak', 'kW', False),
        ('CONSUMO ATIVO PONTA TUSD', 'active_consumption', 'energy_tusd', 'peak', 'kWh', False),
        ('CONSUMO ATIVO PONTA TE', 'active_consumption', 'energy_te', 'peak', 'kWh', False),
        ('CONSUMO ATIVO FORA DE PONTA TUSD', 'active_consumption', 'energy_tusd', 'off_peak', 'kWh', False),
        ('CONSUMO ATIVO FORA DE PONTA TE', 'active_consumption', 'energy_te', 'off_peak', 'kWh', False),
        ('DEMANDA LEI ESTADUAL 16.886/18', 'idle_demand', 'demand', 'unresolved', 'kW', True),
        ('DIC', 'other_charge', 'other', 'not_applicable', None, True),
    ]:
        rows.append({'anchor': label, 'item_type': kind, 'component': component, 'slot': slot, 'nature': 'not_applicable', 'unit': unit, 'short': short})
    return {'header_labels': {'reference_month': 'Mes/Ano:', 'consumer_unit': 'Unidade Consumidora:', 'subgroup': 'Subgrupo:',
                              'tariff_modality': 'Modalidade tarifaria:', 'total_paid': 'TOTAL A PAGAR'},
            'regular_columns': REGULAR, 'short_columns': SHORT, 'rows': rows,
            'contracted': [{'anchor': 'Demanda ponta - KW', 'slot': 'peak'}, {'anchor': 'Demanda fora de ponta - KW', 'slot': 'off_peak'}],
            'metered': [{'anchor': 'DEMANDA PONTA', 'slot': 'peak'}, {'anchor': 'DEMANDA F PONTA INDU', 'slot': 'off_peak'}],
            'signature': 'COLUNAS REGULARES: QTD PRECO VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA'}


class Response(io.BytesIO):
    status = 200


class ComparisonTest(unittest.TestCase):
    root = Path(__file__).resolve().parent.parent

    def test_pattern_reuses_different_values_and_resolves_inverted_idle_rows(self):
        for index in [0, 1, 3, 5]:
            case = next(row for row in corpus.cases() if row['id'] == f'family-01-case-{index + 1:02}')
            invoice = interpret('\n'.join(case['lines']), pattern())
            self.assertEqual(field_map(invoice), field_map(case['reference']))

    def test_new_charges_and_unknown_structures_are_never_silently_omitted(self):
        for index in [6, 7]:
            case = next(row for row in corpus.cases() if row['id'] == f'family-01-case-{index + 1:02}')
            with self.assertRaises(ValueError):
                interpret('\n'.join(case['lines']), pattern())
        with self.assertRaises(ValueError):
            interpret('\n'.join(corpus.cases()[0]['lines']) + '\nFATURAMENTO DESCONHECIDO 123,00', pattern())

    def test_generated_code_regex_observed_dates_units_and_bad_columns_are_rejected(self):
        for key, value in [('signature', 'exec(*args)'), ('signature', 'MTE0000001'), ('signature', '01/2026'), ('regular_columns', ['amount'])]:
            proposal = copy.deepcopy(pattern())
            proposal[key] = value
            with self.assertRaises(ValueError):
                validate_pattern(proposal)

    def test_scorer_marks_misclassified_balanced_data_as_critical_and_counts_missing_fields(self):
        case = corpus.cases()[0]
        invoice = copy.deepcopy(case['reference'])
        row = next(row for row in invoice['items'] if row['item_type'] == 'active_consumption')
        row['tariff_component'] = 'energy_te'
        result = score(case, {'status': 'extracted', 'invoice': invoice}, {'invoice': case['reference']})
        self.assertTrue(result['critical_silent_error'])
        self.assertFalse(result['exact_match'])
        rejected = score(case, {'status': 'rejected'}, {'invoice': case['reference']})
        self.assertGreater(len(rejected['field_checks']), 100)
        self.assertFalse(any(rejected['field_checks'].values()))
        self.assertFalse(rejected['critical_silent_error'])
        negative = next(row for row in corpus.cases() if row['split'] == 'negative')
        self.assertTrue(score(negative, {'status': 'extracted'}, {'invoice': None})['critical_silent_error'])

    def test_persistent_budget_atomic_reservation_and_uncertain_attempts_are_not_reset(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'usage.sqlite'
            ledger = Ledger(path, self.root, max_requests=6, max_arm=1)
            identifier, cached = ledger.reserve('full-a', 'full', 'generateContent')
            self.assertIsNone(cached)
            with self.assertRaises(StopRun):
                ledger.reserve('full-a', 'full', 'generateContent')
            ledger.finish(identifier, {'status': 'http_error', 'http_status': 500})
            ledger.db.close()
            restarted = Ledger(path, self.root, max_requests=6, max_arm=1)
            self.assertEqual(restarted.reserve('full-a', 'full', 'generateContent')[1]['http_status'], 500)
            with self.assertRaises(StopRun):
                restarted.reserve('full-b', 'full', 'generateContent')
            restarted.reserve('adaptive-a', 'adaptive', 'generateContent')
            with self.assertRaises(StopRun):
                restarted.reserve('context-a', 'shared_context', 'countTokens')
            restarted.db.close()

    def test_competing_workers_cannot_spend_the_last_reservation_twice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'usage.sqlite'
            Ledger(path, self.root, max_requests=5).db.close()
            def worker(index):
                ledger = Ledger(path, self.root, max_requests=5)
                try:
                    ledger.reserve(f'worker-{index}', 'full', 'generateContent')
                    return True
                except StopRun:
                    return False
                finally:
                    ledger.db.close()
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sum(pool.map(worker, range(2))), 1)

    def test_quota_failure_pauses_new_requests_and_never_leaks_key_or_response_body(self):
        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / '.env'
            env.write_text('GEMINI_API_KEY=PRIVATE-KEY')
            ledger = Ledger(Path(folder) / 'usage.sqlite', self.root)
            calls = []
            def opener(request, timeout):
                calls.append(request)
                self.assertNotIn(b'PRIVATE-KEY', request.data)
                raise urllib.error.HTTPError(request.full_url, 429, 'PRIVATE-ERROR', {}, io.BytesIO(b'PRIVATE-KEY'))
            client = Gemini(ledger, env, True, opener, interval=0)
            result = client.call('quota', 'full', 'generateContent', {})
            self.assertEqual(result['http_status'], 429)
            with self.assertRaises(StopRun):
                client.call('another', 'adaptive', 'generateContent', {})
            self.assertEqual(len(calls), 1)
            self.assertNotIn('PRIVATE', json.dumps(result))
            ledger.db.close()

    def test_document_deadline_prevents_network_and_token_count_failure_blocks_generation(self):
        with tempfile.TemporaryDirectory() as folder:
            env = Path(folder) / '.env'
            env.write_text('GEMINI_API_KEY=PRIVATE-KEY')
            ledger = Ledger(Path(folder) / 'usage.sqlite', self.root)
            def forbidden(*args, **kwargs):
                self.fail('Unexpected network call')
            client = Gemini(ledger, env, True, forbidden, interval=0)
            client.deadline = time.monotonic() - 1
            self.assertEqual(client.call('expired', 'full', 'generateContent', {})['status'], 'document_timeout')
            client.deadline = None
            client.opener = lambda *a, **kw: Response(b'{}')
            self.assertEqual(client.generate({'asset_sha256': 'synthetic'}, {'text': 'synthetic'}, 'test', {}, 'full', 'test')['status'], 'rejected_token_count_unavailable')
            self.assertEqual(sum(row['attempts'] for row in ledger.counts()), 6)
            ledger.db.close()

    def test_strict_json_rejects_duplicate_keys_and_nonfinite_numbers(self):
        for value in ['{"amount":"1.00","amount":"0.00"}', '{"amount":NaN}']:
            with self.assertRaises(ValueError):
                strict_json(value)

    def test_reference_approval_manifest_and_generator_are_bound_before_asset_access(self):
        names = ['phase-13.2-synthetic-manifest.json', 'phase-13.2-synthetic-reference.json',
                 'phase-13.2-reference-approval.json', 'extraction_poc_corpus.py']
        for target in ['approval', 'reference', 'manifest', 'generator']:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / 'docs').mkdir()
                for name in names:
                    (root / 'docs' / name).write_bytes((self.root / 'docs' / name).read_bytes())
                approval = root / 'docs/phase-13.2-reference-approval.json'
                if target == 'approval':
                    value = json.loads(approval.read_text())
                    value['approved_for_comparative_measurement'] = False
                    approval.write_text(json.dumps(value))
                elif target == 'reference':
                    path = root / 'docs/phase-13.2-synthetic-reference.json'
                    path.write_text(path.read_text() + ' ')
                elif target == 'manifest':
                    path = root / 'docs/phase-13.2-synthetic-manifest.json'
                    value = json.loads(path.read_text())
                    value['documents'][0]['asset_sha256'] = '0' * 64
                    path.write_text(json.dumps(value))
                else:
                    (root / 'docs/extraction_poc_corpus.py').write_text('modified')
                with self.assertRaises(ValueError):
                    Corpus(root, root / 'absent-assets', approval)

    def test_malformed_model_root_is_rejected_before_bridge_access(self):
        for value in [None, [], 'extracted', 123]:
            self.assertEqual(candidate(value, None)['status'], 'rejected')

    def test_changed_experiment_cannot_overwrite_or_reuse_previous_measurement(self):
        data = SimpleNamespace(root=self.root, manifest={'corpus_sha256': 'test-only'})
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            Experiment(data, None, runtime, None)
            identity = runtime / 'identity.json'
            altered = json.loads(identity.read_text())
            altered['code'] = 'different-experiment'
            identity.write_text(json.dumps(altered))
            preserved = identity.read_bytes()
            with self.assertRaisesRegex(StopRun, 'experiment_code_or_input_changed'):
                Experiment(data, None, runtime, None)
            self.assertEqual(identity.read_bytes(), preserved)

    def test_real_bridge_keeps_current_reader_validation_and_finance_in_memory(self):
        if not (self.root / 'backend/vendor/autoload.php').is_file():
            self.skipTest('PHP dependencies unavailable.')
        bridge = Bridge(self.root)
        invoice = corpus.invoice(0, 0)
        self.assertEqual(bridge.call('validate', invoice=invoice)['status'], 'extracted')
        result = bridge.call('financial', invoice=invoice, reference=invoice)
        self.assertEqual(result['status'], 'calculated')
        self.assertEqual(result['database'], 'sqlite_memory')
        self.assertEqual(result['reference'], result['observed'])
        self.assertIn('total_monthly_savings', result['observed'])
        altered = copy.deepcopy(invoice)
        next(row for row in altered['items'] if row['item_type'] == 'other_charge')['amount'] = '-1000.00'
        self.assertEqual(bridge.call('validate', invoice=altered)['status'], 'rejected')


if __name__ == '__main__':
    unittest.main()
