#!/usr/bin/env python3
"""Read-only v33 diagnosis. No credential, transport, corpus or execution path."""

import copy
import hashlib
import json
from pathlib import Path
import sqlite3

from extraction_poc_compare import GENERATION_SCHEMA
from extraction_poc_contract import provider_schema
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_runtime import MAX_OUTPUT


LEDGER_SHA = 'e563f66faad568b0791807ff6e574f72882a988f4d53183abb081c08c4d51487'
PRESERVED = [
    'phase-13.2-pattern-pilot-plan-v33.json',
    'phase-13.2-pattern-pilot-authorization-v33.json',
    'phase-13.2-pattern-pilot-report-v33.json',
    'extraction_poc_pattern_pilot_v33.py',
    'test_extraction_poc_pattern_pilot_v33.py',
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def schema_changes(before, after, path=''):
    """List every structural difference, including advisory descriptions."""
    if isinstance(before, dict) and isinstance(after, dict):
        changes = []
        for key in sorted(set(before) | set(after)):
            location = path + '/' + key
            if key not in before:
                changes.append({'path': location, 'change': 'added', 'value': after[key]})
            elif key not in after:
                changes.append({'path': location, 'change': 'removed', 'value': before[key]})
            else:
                changes.extend(schema_changes(before[key], after[key], location))
        return changes
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        return [change for index, (left, right) in enumerate(zip(before, after))
                for change in schema_changes(left, right, path + '/' + str(index))]
    return [] if before == after else [{'path': path, 'change': 'replaced'}]


def diagnose(root):
    root = Path(root)
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = digest(ledger)
    if before != LEDGER_SHA:
        raise ValueError('v33_ledger_fingerprint_changed')
    connection = sqlite3.connect(ledger.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    try:
        count = connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
        result = json.loads(connection.execute(
            'SELECT result FROM attempts WHERE id=?', (580,)).fetchone()[0])
    finally:
        connection.close()
    if count != 580 or result['status'] != 'rejected_incomplete_or_blocked':
        raise ValueError('v33_evidence_mismatch')
    original = copy.deepcopy(GENERATION_SCHEMA)
    wire = wire_schema(GENERATION_SCHEMA)
    changes = schema_changes(provider_schema(original), wire)
    if GENERATION_SCHEMA != original or any(
            not ((item['change'] == 'removed' and item['path'].endswith(('/minItems', '/maxItems')))
                 or (item['change'] in ['added', 'replaced'] and item['path'].endswith('/description')))
            for item in changes):
        raise ValueError('unexpected_wire_contract_change')
    if digest(ledger) != before:
        raise ValueError('ledger_changed_during_diagnosis')
    usage = result['usage']
    return {
        'version': '13.2-pattern-offline-diagnostic-v34',
        'date': '2026-12-12',
        'status': 'offline_diagnosis_cause_unconfirmed',
        'external_calls': 0, 'credentials_loaded': False,
        'evaluation_or_negative_documents_opened': False,
        'ledger': {'attempts': count, 'sha256': before, 'access': 'read_only_immutable'},
        'preserved_sha256': {name: digest(root / 'docs' / name) for name in PRESERVED},
        'provider_evidence': {
            'attempt_id': 580, 'http_status': result['http_status'],
            'normalized_status': result['status'], 'usage': usage,
            'configured_max_output_tokens': MAX_OUTPUT,
            'candidate_tokens_below_output_limit': MAX_OUTPUT - usage['candidatesTokenCount'],
            'finish_reason_recorded': False, 'candidate_count_recorded': False,
            'raw_response_available_in_pilot_runtime': False,
            'thinking_tokens': usage.get('thoughtsTokenCount'),
        },
        'wire_local_validation': {
            'comparison_base': 'provider_schema(GENERATION_SCHEMA)',
            'changes': changes, 'local_schema_unchanged': True,
            'provider_grammar_acceptance_proven_by_http_200': False,
            'note': 'HTTP 200 isolado não comprova conformidade ao schema nem candidato completo.',
        },
        'diagnosis': {
            'confirmed': 'O cliente recusa antes de interpretar o JSON salvo quando há exatamente um candidato terminado em STOP.',
            'hypothesis': 'Esgotamento da saída é plausível: 3.984 tokens de candidato para limite configurado de 4.000.',
            'cause_confirmed': False,
            'limitations': [
                'O resultado persistido não permite distinguir MAX_TOKENS, bloqueio e quantidade de candidatos.',
                'thoughtsTokenCount ausente significa desconhecido, não zero medido.',
                'Contagens agregadas não permitem recuperar ou admitir candidato.',
            ],
        },
        'decision': {
            'new_generation_variant_prepared': False,
            'reason': 'Evidência insuficiente para mudar payload ou limite de tokens; preservar a versão consumida.',
            'future_plan_requirements': [
                'Plano separado e autorização explícita antes de qualquer chamada externa.',
                'Congelar prompt, schemas wire/local, envelope de tokens, custo e ativos selecionados de geração/desenvolvimento.',
                'Registrar quantidade de candidatos, finishReason, motivo de bloqueio e uso antes da admissão; preservar resposta bruta limitada em armazenamento privado.',
                'Manter validação local estrita, admissão por roundtrip, ausência de retries e ledger histórico persistente.',
            ],
            'pattern_admitted': False, 'local_replay_executed': False,
            'final_comparison_started': False, 'architecture_approved': False,
            'task_13_2_complete': False, 'advance_13_3': False,
        },
    }


if __name__ == '__main__':
    print(json.dumps(diagnose(Path(__file__).resolve().parent.parent), ensure_ascii=False, indent=2))
