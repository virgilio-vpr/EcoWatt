#!/usr/bin/env python3
"""Finite v42 pilot of the v37 quantity/DMCR candidate; no implicit network release."""

import argparse
import ast
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from extraction_poc_compare import Bridge, field_map
from extraction_poc_execute_guarded_v11 import GroundedExperiment
from extraction_poc_corpus import canonical, sha
from extraction_poc_pattern_transport_v35 import CapturingGemini
from extraction_poc_pattern_correction_v41 import (CandidateClient, request_payload, local_schema, response_schema, VERSION as CANDIDATE_VERSION)
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot
from extraction_poc_live_v2 import history_digest
from extraction_poc_pattern_pilot_v32 import (ASSET_SHA, DEVELOPMENT_ID, GENERATION_ID,
                                               V11PatternData)
from extraction_poc_runtime import StopRun, strict_json


VERSION = '13.2-pattern-pilot-v42'
PLAN_FILE = 'phase-13.2-pattern-pilot-plan-v42.json'
AUTH_FILE = 'phase-13.2-pattern-pilot-authorization-v42.json'
INITIAL_ATTEMPTS = 588
INITIAL_SHA = '01c41c1545ff31548ecd2258db0fa2c3355c75a5c29b77ab547c3202ce6f3c04'
APPROVED_CAPS = {'global_provider': 1100, 'arm': 600}


def plan_id(plan):
    return hashlib.sha256(canonical(plan)).hexdigest()


def frozen_files(root):
    pending = ['extraction_poc_pattern_pilot_v42', 'test_extraction_poc_pattern_pilot_v42']
    files = {}
    while pending:
        module = pending.pop()
        path = Path(root) / 'docs' / (module + '.py')
        name = 'docs/' + path.name
        if name in files or not path.is_file():
            continue
        source = path.read_bytes()
        files[name] = sha(source)
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.module:
                pending.append(node.module)
            elif isinstance(node, ast.Import):
                pending.extend(alias.name for alias in node.names)
    files['docs/extraction_poc_bridge.php'] = sha((Path(root) / 'docs/extraction_poc_bridge.php').read_bytes())
    return files


def generation_request_sha(root):
    data = V11PatternData(Path(root), Path('/tmp/ecowatt-v22/assets'))
    return sha(canonical(request_payload(data.part(data.documents[GENERATION_ID]), True)))


def contract_identity():
    payload = request_payload({'text': 'contract_identity_only'}, True)
    return {'version': CANDIDATE_VERSION,
            'local_schema_sha256': sha(canonical(local_schema(True))),
            'wire_schema_sha256': sha(canonical(response_schema(True))),
            'instruction_sha256': sha(payload['contents'][0]['parts'][0]['text'].encode())}


def build_plan(root):
    root = Path(root)
    plan = strict_json((root / 'docs' / PLAN_FILE).read_text())
    expected = frozen_files(root)
    if plan.get('files_sha256') != expected:
        raise ValueError('pattern_pilot_v42_code_or_inputs_changed')
    if (plan.get('version') != VERSION or plan.get('max_new_requests') != 2
            or plan.get('operations') != ['count', 'generate']
            or plan.get('model') != 'gemini-3.5-flash-lite'
            or plan.get('free_tier_only') is not True
            or plan.get('synthetic_only') is not True
            or plan.get('retry_authorized') is not False
            or plan.get('paid_service_authorized') is not False
            or plan.get('pattern_generation_authorized') is not True
            or plan.get('local_replay_required') is not True
            or plan.get('count_reused') is not False
            or plan.get('count_complete_request') is not True
            or plan.get('compact_json_requested') is not True
            or plan.get('candidate_contract') != contract_identity()
            or plan.get('local_adapter') != '13.2-executor-grounded-v11'
            or plan.get('wire_schema_policy') != 'remove_array_bounds_keep_local_validation'
            or plan.get('approved_caps') != APPROVED_CAPS
            or plan.get('ledger_initial_attempts') != INITIAL_ATTEMPTS
            or plan.get('ledger_initial_sha256') != INITIAL_SHA
            or plan.get('generation_document') != GENERATION_ID
            or plan.get('development_document') != DEVELOPMENT_ID
            or plan.get('asset_sha256') != ASSET_SHA
            or plan.get('max_input') != 12000
            or plan.get('max_output_including_thinking') != 4000
            or plan.get('max_http_seconds') != 25
            or plan.get('max_document_seconds') != 90
            or plan.get('generation_request_sha256') != generation_request_sha(root)):
        raise ValueError('pattern_pilot_v42_plan_invalid')
    return plan


def execution_gate(root, plan):
    root = Path(root)
    path = root / 'docs' / AUTH_FILE
    if not path.is_file():
        raise ValueError('specific_pattern_pilot_v42_authorization_required')
    auth = strict_json(path.read_text())
    required = {
        'version': '13.2-pattern-pilot-authorization-v42',
        'authorized_by': 'user',
        'plan_sha256': plan_id(plan),
        'max_new_requests': 2,
        'free_tier_only': True,
        'synthetic_only': True,
        'retry_authorized': False,
        'paid_service_authorized': False,
        'pattern_generation_authorized': True,
        'local_replay_required': True,
        'count_reused': False,
        'count_complete_request': True,
        'compact_json_requested': True,
        'candidate_contract': plan['candidate_contract'],
        'wire_schema_policy': 'remove_array_bounds_keep_local_validation',
        'approved_caps': APPROVED_CAPS,
        'ledger_initial_attempts': INITIAL_ATTEMPTS,
        'ledger_initial_sha256': INITIAL_SHA,
        'architecture_approved': False,
        'final_comparison_authorized': False,
        'advance_13_3': False,
    }
    if any(auth.get(key) != value for key, value in required.items()):
        raise ValueError('pattern_pilot_v42_authorization_mismatch')
    if not isinstance(auth.get('user_message'), str) or not auth['user_message'].strip():
        raise ValueError('pattern_pilot_v42_user_message_required')
    return auth


class PatternPilotLedger:
    def __init__(self, root, path, plan, auth, fixture=False):
        self.root, self.path = Path(root), Path(path).resolve(strict=True)
        real = (self.root / 'backend/storage/app/private/phase-13.2/usage.sqlite').resolve(strict=True)
        self.fixture = self.path != real
        if self.fixture:
            if not fixture or not self.path.is_relative_to(Path('/tmp')):
                raise ValueError('temporary_fixture_required')
        elif execution_gate(self.root, plan) != auth:
            raise ValueError('v42_authorization_required_before_ledger')
        self.plan, self.auth = plan, auth
        self.prefix = 'pattern-pilot-v42:' + plan_id(plan) + ':'
        self.flag = self.prefix + 'state'
        self.db = sqlite3.connect(self.path, timeout=10)
        self.path.chmod(0o600)
        try:
            self.db.execute('BEGIN IMMEDIATE')
            if sha(self.path.read_bytes()) != INITIAL_SHA:
                raise ValueError('initial_pattern_pilot_v42_ledger_changed')
            if self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0] != INITIAL_ATTEMPTS:
                raise ValueError('initial_pattern_pilot_v42_attempt_count_changed')
            if self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone():
                raise ValueError('pattern_pilot_v42_ledger_has_pending_attempt')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?', ('paused',)).fetchone():
                raise ValueError('pattern_pilot_v42_ledger_paused')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?', (self.flag,)).fetchone():
                raise ValueError('pattern_pilot_v42_authorization_consumed')
            self.historical = history_digest(self.db, INITIAL_ATTEMPTS)
            self.db.execute('INSERT INTO flags(name,value) VALUES(?,?)',
                            (self.flag, json.dumps({'next': 0, 'pending': None, 'consumed': False})))
            self.db.commit()
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            self.db.close()
            raise

    def _state(self):
        row = self.db.execute('SELECT value FROM flags WHERE name=?', (self.flag,)).fetchone()
        return json.loads(row[0])

    def _save(self, state):
        self.db.execute('UPDATE flags SET value=? WHERE name=?', (json.dumps(state), self.flag))

    def reserve(self, operation, arm, method):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state = self._state()
            if state['consumed'] or state['pending'] is not None:
                raise ValueError('pattern_pilot_v42_consumed_or_pending')
            if state['next'] >= 2:
                raise ValueError('pattern_pilot_v42_call_limit')
            expected_method = ['countTokens', 'generateContent'][state['next']]
            expected_arm = ['shared_context', 'adaptive'][state['next']]
            if method != expected_method or arm != expected_arm:
                raise ValueError('pattern_pilot_v42_operation_method_conflict')
            if history_digest(self.db, INITIAL_ATTEMPTS) != self.historical:
                raise ValueError('pattern_pilot_v42_historical_rows_changed')
            expected_operation = self.prefix + ('count:' if state['next'] == 0 else 'generate:')
            if not operation.startswith(expected_operation):
                raise ValueError('pattern_pilot_v42_operation_conflict')
            identity = operation[len(expected_operation):]
            if len(identity) != 64 or any(char not in '0123456789abcdef' for char in identity):
                raise ValueError('v42_request_identity_invalid')
            if state['next'] == 0:
                if identity != self.plan['generation_request_sha256']:
                    raise ValueError('v42_request_not_frozen')
                state['request_sha256'] = identity
            elif identity != state.get('request_sha256'):
                raise ValueError('v42_count_generation_request_changed')
            total = self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
            by_arm = dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            shared = by_arm.get('shared_context', 0) + (1 if arm == 'shared_context' else 0)
            attribution = (shared + 1) // 2
            if total >= APPROVED_CAPS['global_provider']:
                raise ValueError('pattern_pilot_v42_global_cap')
            for measured in ['full', 'adaptive']:
                count = by_arm.get(measured, 0) + (1 if arm == measured else 0) + attribution
                if count > APPROVED_CAPS['arm']:
                    raise ValueError('pattern_pilot_v42_arm_cap')
            reserved = sum((Decimal(row[0]) for row in self.db.execute(
                'SELECT reserved_cost FROM attempts')), Decimal(0))
            cost = Decimal('0.0136') if method == 'generateContent' else Decimal(0)
            if reserved + cost > Decimal('15'):
                raise ValueError('pattern_pilot_v42_api_reserve')
            cursor = self.db.execute(
                'INSERT INTO attempts(operation,arm,method,created,reserved_cost) VALUES(?,?,?,?,?)',
                (operation, arm, method, time.time(), str(cost)))
            state['pending'] = cursor.lastrowid
            self._save(state)
            self.db.commit()
            return cursor.lastrowid, None
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            self.consume()
            raise

    def finish(self, identifier, result):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state = self._state()
            if state['pending'] != identifier or identifier <= INITIAL_ATTEMPTS:
                raise ValueError('pattern_pilot_v42_attempt_not_owned')
            success = result.get('http_status') == 200 and result.get('status') in [
                'counted', 'generated']
            cursor = self.db.execute(
                'UPDATE attempts SET result=? WHERE id=? AND id>? AND result IS NULL',
                (json.dumps(result), identifier, INITIAL_ATTEMPTS))
            if cursor.rowcount != 1:
                raise ValueError('pattern_pilot_v42_attempt_result_not_writable')
            state['next'] += 1
            state['pending'] = None
            if not success or state['next'] == 2:
                state['consumed'] = True
            self._save(state)
            self.db.commit()
        except BaseException:
            if self.db.in_transaction:
                self.db.rollback()
            raise

    def consume(self):
        self.db.execute('BEGIN IMMEDIATE')
        state = self._state()
        state['consumed'] = True
        self._save(state)
        self.db.commit()

    def close(self):
        self.db.close()


def prepare(root):
    root = Path(root)
    plan = build_plan(root)
    return {
        'status': 'pattern_pilot_v42_prepared',
        'external_calls': 0,
        'credentials_loaded': False,
        'plan_sha256': plan_id(plan),
        'generation_document': GENERATION_ID,
        'development_document': DEVELOPMENT_ID,
        'max_new_requests': 2,
        'retry_authorized': False,
        'execution_authorized': False,
        'compact_json_requested': True,
        'candidate_contract': plan['candidate_contract'],
        'count_complete_request': True,
        'wire_schema_policy': 'remove_array_bounds_keep_local_validation',
    }


class LocalOnlyExperiment(GroundedExperiment):
    def generate(self, case, arm, pattern=False):
        if self.client is None:
            return {'status': 'rejected', 'reason': 'local_reuse_failed_no_fallback_authorized', 'llm_used': False}
        return super().generate(case, arm, pattern)


def financial_equal(bridge, invoice, reference):
    financial = bridge.call('financial', invoice=invoice, reference=reference)
    return (financial.get('status') == 'calculated'
            and normalized_snapshot(financial['observed'], invoice)
            == normalized_snapshot(financial['reference'], reference))


def run(root, assets, env_file, runtime, *, fixture_ledger=None, opener=None):
    root, assets, runtime = Path(root), Path(assets), Path(runtime)
    plan = build_plan(root)
    auth = execution_gate(root, plan) if fixture_ledger is None else {}
    if runtime.exists():
        raise ValueError('pattern_pilot_v42_runtime_must_be_fresh')
    # Validate both selected assets before writing a ledger or loading a credential.
    data = V11PatternData(root, assets)
    runtime.mkdir(mode=0o700)
    ledger = None
    result = {'version': VERSION, 'status': 'stopped', 'plan_sha256': plan_id(plan),
              'pattern_admitted': False, 'local_replay_executed': False,
              'generation_exact': False, 'generation_financial_equal': False,
              'reuse_exact': False, 'reuse_financial_equal': False,
              'external_calls': 0, 'provider_operations': 0, 'credentials_loaded': False,
              'transport': 'injected_mock' if fixture_ledger is not None else 'provider_rest',
              'retry_performed': False,
              'architecture_approved': False, 'task_13_2_complete': False, 'advance_13_3': False}
    try:
        ledger = PatternPilotLedger(root, fixture_ledger or root / 'backend/storage/app/private/phase-13.2/usage.sqlite',
                                    plan, auth, fixture=fixture_ledger is not None)
        transport = CapturingGemini(ledger, env_file, plan, runtime, opener=opener,
                                 fixture_key='synthetic-v42-key' if fixture_ledger is not None else None)
        client = CandidateClient(transport)
        result['credentials_loaded'] = fixture_ledger is None
        deadline = time.monotonic() + 90
        bridge = Bridge(root)
        bridge.deadline = transport.deadline = deadline
        experiment = LocalOnlyExperiment(data, bridge, runtime, client, code=plan_id(plan))
        generation = experiment.generate(data.documents[GENERATION_ID], 'adaptive', pattern=True)
        result['generation'] = generation
        result['pattern_admitted'] = generation.get('generation', {}).get('pattern_status') == 'experimental_grounded_roundtrip_verified'
        if generation.get('status') == 'extracted':
            result['generation_exact'] = field_map(generation['invoice']) == field_map(data.references[GENERATION_ID]['invoice'])
            if result['generation_exact']:
                result['generation_financial_equal'] = financial_equal(bridge, generation['invoice'], data.references[GENERATION_ID]['invoice'])
        if not (result['pattern_admitted'] and result['generation_exact'] and result['generation_financial_equal']):
            return 1
        experiment.client = None
        result['local_replay_executed'] = True
        reuse = experiment.adaptive(data.documents[DEVELOPMENT_ID])
        result['reuse'] = reuse
        result['reuse_exact'] = reuse.get('status') == 'extracted' and field_map(reuse['invoice']) == field_map(data.references[DEVELOPMENT_ID]['invoice'])
        if result['reuse_exact']:
            result['reuse_financial_equal'] = financial_equal(bridge, reuse['invoice'], data.references[DEVELOPMENT_ID]['invoice'])
        passed = result['reuse_exact'] and result['reuse_financial_equal'] and reuse.get('llm_used') is False
        result['status'] = 'completed' if passed else 'completed_with_rejection'
        return 0 if passed else 1
    except (OSError, ValueError, KeyError, TypeError, StopRun, sqlite3.Error):
        result['status'] = 'blocked_or_stopped'
        return 1
    finally:
        if ledger is not None:
            result['provider_operations'] = transport.sent if 'transport' in locals() else 0
            result['external_calls'] = result['provider_operations'] if fixture_ledger is None else 0
            ledger.consume()
            result['ledger_attempts_after'] = ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
            if history_digest(ledger.db, INITIAL_ATTEMPTS) != ledger.historical:
                raise ValueError('v42_historical_prefix_changed')
            result['historical_588_rows_preserved'] = True
            ledger.close()
            result['ledger_sha256_after'] = sha(ledger.path.read_bytes())
        target = runtime / 'result.json'
        with target.open('x') as stream:
            target.chmod(0o600)
            stream.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps({key: result[key] for key in ['status', 'external_calls', 'pattern_admitted', 'local_replay_executed']}))


def main():
    parser = argparse.ArgumentParser(description='One-document v42 Gemini pattern pilot.')
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--assets', type=Path, default=Path('/tmp/ecowatt-v22/assets'))
    parser.add_argument('--env-file', type=Path,
                        default=Path('/mnt/c/Users/virgi/Documents/projetos/EcoWatt/.env'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-pattern-pilot-v42'))
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    try:
        if args.prepare:
            print(json.dumps(prepare(root), ensure_ascii=False, indent=2))
            return 0
        if not args.execute:
            print(json.dumps({
                'status': 'specific_authorization_required',
                'external_calls': 0,
                'credentials_loaded': False,
            }))
            return 1
        return run(root, args.assets, args.env_file, args.runtime)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({
            'status': 'blocked_or_stopped',
            'reason': str(error),
            'credentials_exposed': False,
        }))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
