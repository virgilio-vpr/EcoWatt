"""Offline v12 fixture/replay evidence, strictly excluding evaluation and negatives."""

import argparse
from collections import Counter
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile

from extraction_poc_corpus import canonical, sha
from extraction_poc_optional_fixtures_v9 import materialize, manual_pattern
from extraction_poc_final_corpus_v11 import cases as source_cases
from extraction_poc_execute_guarded_v11 import grounded_sources
from extraction_poc_execute_offline_v12 import OfflineExperiment
from extraction_poc_measure_v12 import measured
from extraction_poc_wire_v12 import pack, expand, request_payload
from extraction_poc_metrics_v12 import assess
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge


class FixtureClient:
    """Supplies hand-built fixture values, never model output or a network client."""
    network_capable = False
    deadline = None

    def __init__(self, fixtures):
        self.fixtures = {case['id']: case for case in fixtures}
        self.calls = []
        self.bytes = []

    def generate_candidate(self, case, part, pattern, arm, purpose):
        fixture = self.fixtures[case['id']]
        value = {'status': 'extracted', 'invoice': copy.deepcopy(fixture['reference'])}
        if pattern:
            value['pattern'] = manual_pattern(fixture)
        wire = pack(value, pattern)
        self.calls.append({'document': case['id'], 'arm': arm, 'pattern': pattern})
        self.bytes.append({'document': case['id'], 'pattern': pattern,
                           'verbose_json_bytes': len(canonical(value)), 'tabular_json_bytes': len(canonical(wire))})
        return {'status': 'generated', 'value': wire, 'fixture_only': True}


def replay(root):
    # Reject selection before reading any saved provider response contents.
    cases = {case['id']: case for case in source_cases() if case['split'] in ['generation', 'development']}
    attempts = json.loads((root/'docs/phase-13.2-final-attempts-v11.json').read_text())
    outcomes = []
    class TextBridge:
        def __init__(self): self.validations = 0
        def call(self, mode, **values):
            if mode != 'validate': raise AssertionError('replay_has_no_source_or_network_transport')
            self.validations += 1
            return {'status': 'extracted', 'invoice': {**values['invoice'], 'warnings': []}}
    for attempt in attempts:
        case = next((case for case in cases.values() if '/'+case['id']+':' in attempt['operation']), None)
        if case is None:
            continue
        response = attempt['result']
        if response.get('status') != 'generated':
            continue
        raw = response['value']
        pattern = attempt['arm'] == 'adaptive' and case['split'] == 'generation'
        evidence = [('text', {'status': 'text', 'text': '\n'.join(case['lines'])})]
        old = grounded_sources(raw, evidence, TextBridge())
        try:
            expanded = expand(pack(raw, pattern), pattern)
            unchanged = expanded == raw
            new = grounded_sources(expanded, evidence, TextBridge())
        except (ValueError, TypeError, KeyError, ArithmeticError):
            unchanged = None
            new = {'status': 'rejected', 'reason': 'wire_shape_rejected'}
        if old['status'] == 'rejected' and new['status'] == 'extracted':
            raise ValueError('historical_bad_response_readmitted')
        if old['status'] == 'extracted' and new['status'] != 'extracted':
            raise ValueError('historical_valid_response_lost')
        outcomes.append({'attempt_id': attempt['id'], 'document': case['id'], 'split': case['split'],
                         'old_status': old['status'], 'new_status': new['status'], 'expanded_values_unchanged': unchanged})
    return outcomes


def run(root):
    ledger = root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = ledger_snapshot(ledger)
    rows = []
    with tempfile.TemporaryDirectory(prefix='ecowatt-rehearse-v12-') as folder:
        cases = materialize(Path(folder)/'assets', root/'backend/storage/ocr-local/bin/pdftoppm')
        client = FixtureClient(cases)
        data = SimpleNamespace(part=lambda case: {'text': 'synthetic fixture'}, path=lambda case: case['path'])
        experiment = OfflineExperiment(data, BoundedStructuralBridge(CountedBridge(root), root), Path(folder)/'runtime', client, 'offline-v12')
        for arm in ['full', 'adaptive']:
            for original in cases:
                case = {key: original[key] for key in ['id', 'family', 'split', 'format', 'modality', 'path', 'asset_sha256']}
                case.update(expected_status='accept', condition='fixture_known')
                if case['split'] not in ['generation', 'development']:
                    raise ValueError('fixture_scope_violation')
                row = measured(experiment, case, arm, {'invoice': original['reference']})
                rows.append(row)
                print(json.dumps({'arm': arm, 'document': case['id'], 'status': row['result']['status'],
                                  'exact': row['scoring'].get('exact_match'), 'llm_used': row['result'].get('llm_used')}), flush=True)
        admitted = len(experiment.patterns)
    historical = replay(root)
    # Consolidator-only interpretation of frozen results, never extraction/tuning.
    manifest = json.loads((root/'docs/phase-13.2-final-manifest-v11-r2.json').read_text())
    old_rows = json.loads(__import__('gzip').decompress((root/'docs/phase-13.2-final-results-v11.json.gz').read_bytes()))
    attempts = json.loads((root/'docs/phase-13.2-final-attempts-v11.json').read_text())
    shared = json.loads((root/'docs/phase-13.2-final-shared-preparation-v11.json').read_text())
    corrected_metrics = assess(old_rows, manifest['documents'], attempts, shared)
    after = ledger_snapshot(ledger)
    if before != after: raise ValueError('ledger_changed')
    report = {'version': '13.2-offline-v12', 'external_calls': 0, 'credentials_loaded': False,
              'ledger_before': before, 'ledger_after': after, 'fixture_source': 'v9_gen_dev_only',
              'fixture_routes': len(rows), 'fixture_exact': sum(row['scoring'].get('exact_match') is True for row in rows),
              'fixture_financial_equal': sum(row['financial'] is not None and row['financial']['all_outputs_equal_by_identity'] for row in rows),
              'patterns_admitted_fixture_only': admitted,
              'fixture_local_reuse': sum(row['arm'] == 'adaptive' and row['result'].get('llm_used') is False for row in rows),
              'mock_generation_calls': len(client.calls), 'response_serialization_bytes': client.bytes,
              'input_reservation_with_560_document_tokens': {str(pattern): request_payload({'text': 'synthetic'}, 560, pattern)[1] for pattern in [False, True]},
              'historical_gen_dev_replay': historical, 'v11_metrics_reinterpretation_only': corrected_metrics,
              'rows': rows, 'architecture_approved': False, 'task_13_2_complete': False,
              'limitations': ['Hand-built replies test wiring/guards, not new Gemini precision or blind evaluation.',
                             'Serialization bytes are not token counts or proof of fitting every 4000-token response.',
                             'Per-cell provider guidance is weaker than typed objects; mandatory local/source guards remain unchanged.',
                             'Gen/dev v11 replay uses declared fixture text, not a rerun of historical PDF/OCR measurement.',
                             'Frozen evaluation results are read only by the corrected reporting function; no new extraction or tuning.'],
              'files_sha256': {name: sha((root/'docs'/name).read_bytes()) for name in [
                  'extraction_poc_wire_v12.py', 'extraction_poc_execute_offline_v12.py', 'extraction_poc_measure_v12.py',
                  'extraction_poc_metrics_v12.py', 'extraction_poc_rehearse_v12.py']}}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Ensaio offline v12; nenhuma chamada externa ou credencial.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = run(Path(__file__).resolve().parent.parent)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({key: report[key] for key in ['fixture_routes', 'fixture_exact', 'fixture_financial_equal', 'fixture_local_reuse']}))
    raise SystemExit(0 if report['fixture_exact'] == 36 and report['fixture_financial_equal'] == 36 else 1)
