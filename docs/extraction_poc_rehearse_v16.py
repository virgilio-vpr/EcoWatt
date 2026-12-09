"""Offline v16 fixture/replay evidence, strictly excluding evaluation and negatives."""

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
from extraction_poc_execute_offline_v16 import OfflineExperiment
from extraction_poc_measure_v16 import measured
from extraction_poc_structured_v16 import pack, expand, request_payload, pattern_payload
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
            raise AssertionError('invoice_stage_must_be_separate')
        wire = pack(value)
        self.calls.append({'document': case['id'], 'arm': arm, 'stage': 'invoice'})
        self.bytes.append({'document': case['id'], 'stage': 'invoice',
                           'verbose_json_bytes': len(canonical(value)), 'grouped_json_bytes': len(canonical(wire))})
        return {'status': 'generated', 'value': wire, 'fixture_only': True}

    def generate_pattern(self, case, part, arm, purpose):
        self.calls.append({'document': case['id'], 'arm': arm, 'stage': 'pattern'})
        return {'status': 'generated', 'value': {'status': 'proposed', 'pattern': manual_pattern(self.fixtures[case['id']])}, 'fixture_only': True}


def replay(root):
    # Only the four already observed gen/dev responses; never evaluation/negative.
    from extraction_poc_wire_v12 import expand as old_expand
    from extraction_poc_runtime import strict_json
    attempts = strict_json((root/'docs/phase-13.2-pilot-attempts-v14.json').read_text())
    selected = {552, 553, 554, 556}
    outcomes = []
    for attempt in attempts:
        if attempt['id'] not in selected:
            continue
        raw = attempt['result']['value']
        joint = attempt['id'] in {552, 553}
        try:
            decoded = old_expand(raw, joint)
            # Strict fixture encoder must refuse the incomplete historical invoice.
            pack({'status': decoded['status'], 'invoice': decoded['invoice']})
        except (ValueError, TypeError, KeyError, ArithmeticError) as error:
            outcomes.append({'attempt_id': attempt['id'], 'strict_encoding': 'rejected', 'reason': str(error)[:160]})
        else:
            raise ValueError('invalid_historical_response_rehabilitated')
    if len(outcomes) != 4:
        raise ValueError('historical_gen_dev_selection_incomplete')
    return outcomes


def run(root):
    ledger = root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = ledger_snapshot(ledger)
    rows = []
    with tempfile.TemporaryDirectory(prefix='ecowatt-rehearse-v16-') as folder:
        cases = materialize(Path(folder)/'assets', root/'backend/storage/ocr-local/bin/pdftoppm')
        client = FixtureClient(cases)
        data = SimpleNamespace(part=lambda case: {'text': 'synthetic fixture'}, path=lambda case: case['path'])
        experiment = OfflineExperiment(data, BoundedStructuralBridge(CountedBridge(root), root), Path(folder)/'runtime', client, 'offline-v16')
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
    after = ledger_snapshot(ledger)
    if before != after: raise ValueError('ledger_changed')
    report = {'version': '13.2-offline-v16', 'external_calls': 0, 'credentials_loaded': False,
              'ledger_before': before, 'ledger_after': after, 'fixture_source': 'v9_gen_dev_only',
              'fixture_routes': len(rows), 'fixture_exact': sum(row['scoring'].get('exact_match') is True for row in rows),
              'fixture_financial_equal': sum(row['financial'] is not None and row['financial']['all_outputs_equal_by_identity'] for row in rows),
              'patterns_admitted_fixture_only': admitted,
              'fixture_local_reuse': sum(row['arm'] == 'adaptive' and row['result'].get('llm_used') is False for row in rows),
              'mock_generation_calls': len(client.calls), 'response_serialization_bytes': client.bytes,
              'input_reservation_with_560_document_tokens': {'invoice': request_payload({'text': 'synthetic'},560)[1], 'pattern': pattern_payload({'text': 'synthetic'},560)[1], 'joint': 'blocked_above_12000'},
              'historical_gen_dev_replay': historical, 'mock_invoice_calls': sum(c['stage']=='invoice' for c in client.calls), 'mock_pattern_calls': sum(c['stage']=='pattern' for c in client.calls),
              'rows': rows, 'architecture_approved': False, 'task_13_2_complete': False,
              'limitations': ['Respostas manuais verificam encadeamento e guardas, sem medir Gemini ou melhora cega.',
                             'Bytes serializados nao sao tokens nem prova de resposta completa em 4000 tokens.',
                             'Schema e gramaticas do provedor nao exercitados; nenhum cliente externo habilitado.',
                             'Dois estagios exigem protocolo e orcamento futuros; chamada conjunta bloqueada por entrada.',
                             'Nenhum dado de avaliacao/negativos lido para ajuste ou nova extracao.'],
              'files_sha256': {name: sha((root/'docs'/name).read_bytes()) for name in [
                  'extraction_poc_structured_v16.py', 'extraction_poc_execute_offline_v16.py', 'extraction_poc_measure_v16.py',
                  'extraction_poc_rehearse_v16.py']}}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Ensaio offline v16; nenhuma chamada externa ou credencial.')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = run(Path(__file__).resolve().parent.parent)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({key: report[key] for key in ['fixture_routes', 'fixture_exact', 'fixture_financial_equal', 'fixture_local_reuse']}))
    raise SystemExit(0 if report['fixture_exact'] == 36 and report['fixture_financial_equal'] == 36 else 1)
