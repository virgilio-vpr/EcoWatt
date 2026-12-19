#!/usr/bin/env python3
"""One-document Gemini pattern-generation pilot; count/generate only, no retry."""

import argparse
import base64
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from extraction_poc_compare import (Bridge, Experiment, GENERATION_SCHEMA, PATTERN_INSTRUCTION,
                                    field_map)
from extraction_poc_corpus import canonical, sha
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_live_v2 import history_digest
from extraction_poc_runtime import Gemini, StopRun, strict_json


VERSION = '13.2-pattern-pilot-v32'
PLAN_FILE = 'phase-13.2-pattern-pilot-plan-v32.json'
AUTH_FILE = 'phase-13.2-pattern-pilot-authorization-v32.json'
INITIAL_ATTEMPTS = 577
INITIAL_SHA = '2f2dbec57ab63bd0bf62d6014ad9d0251fe109b3c17d68a7346dbdb455799ffc'
APPROVED_CAPS = {'global_provider': 1100, 'arm': 600}
GENERATION_ID = 'v11r2-family-01-case-01'
DEVELOPMENT_ID = 'v11r2-family-01-case-02'
ASSET_SHA = {
    GENERATION_ID: '7af540aa57a4d25c3053507caec3ad93bf484c8d947d75251673da0d8fac0aca',
    DEVELOPMENT_ID: '7a6b24f528b58e64524e41debb46f88a7cab4f5a8d97b7e0dab1a141fdef1023',
}


def plan_id(plan):
    return hashlib.sha256(canonical(plan)).hexdigest()


def build_plan(root):
    root = Path(root)
    plan = strict_json((root / 'docs' / PLAN_FILE).read_text())
    expected = {
        'docs/extraction_poc_pattern_pilot_v32.py': sha(
            (root / 'docs/extraction_poc_pattern_pilot_v32.py').read_bytes()),
        'docs/extraction_poc_compare.py': sha(
            (root / 'docs/extraction_poc_compare.py').read_bytes()),
        'docs/extraction_poc_runtime.py': sha(
            (root / 'docs/extraction_poc_runtime.py').read_bytes()),
        'docs/extraction_poc_patterns.py': sha(
            (root / 'docs/extraction_poc_patterns.py').read_bytes()),
        'docs/extraction_poc_contract.py': sha(
            (root / 'docs/extraction_poc_contract.py').read_bytes()),
        'docs/extraction_poc_bridge.php': sha(
            (root / 'docs/extraction_poc_bridge.php').read_bytes()),
        'docs/extraction_poc_final_corpus_v11.py': sha(
            (root / 'docs/extraction_poc_final_corpus_v11.py').read_bytes()),
        'docs/test_extraction_poc_pattern_pilot_v32.py': sha(
            (root / 'docs/test_extraction_poc_pattern_pilot_v32.py').read_bytes()),
    }
    if plan.get('files_sha256') != expected:
        raise ValueError('pattern_pilot_code_or_inputs_changed')
    if (plan.get('version') != VERSION or plan.get('max_new_requests') != 2
            or plan.get('operations') != ['count', 'generate']
            or plan.get('model') != 'gemini-3.5-flash-lite'
            or plan.get('free_tier_only') is not True
            or plan.get('synthetic_only') is not True
            or plan.get('retry_authorized') is not False
            or plan.get('paid_service_authorized') is not False
            or plan.get('pattern_generation_authorized') is not True
            or plan.get('local_replay_required') is not True
            or plan.get('approved_caps') != APPROVED_CAPS
            or plan.get('ledger_initial_attempts') != INITIAL_ATTEMPTS
            or plan.get('ledger_initial_sha256') != INITIAL_SHA
            or plan.get('generation_document') != GENERATION_ID
            or plan.get('development_document') != DEVELOPMENT_ID
            or plan.get('asset_sha256') != ASSET_SHA):
        raise ValueError('pattern_pilot_plan_invalid')
    return plan


def execution_gate(root, plan):
    root = Path(root)
    path = root / 'docs' / AUTH_FILE
    if not path.is_file():
        raise ValueError('specific_pattern_pilot_authorization_required')
    auth = strict_json(path.read_text())
    required = {
        'version': '13.2-pattern-pilot-authorization-v32',
        'authorized_by': 'user',
        'plan_sha256': plan_id(plan),
        'max_new_requests': 2,
        'free_tier_only': True,
        'synthetic_only': True,
        'retry_authorized': False,
        'paid_service_authorized': False,
        'pattern_generation_authorized': True,
        'local_replay_required': True,
        'approved_caps': APPROVED_CAPS,
        'ledger_initial_attempts': INITIAL_ATTEMPTS,
        'ledger_initial_sha256': INITIAL_SHA,
        'architecture_approved': False,
        'final_comparison_authorized': False,
        'advance_13_3': False,
    }
    if any(auth.get(key) != value for key, value in required.items()):
        raise ValueError('pattern_pilot_authorization_mismatch')
    if not isinstance(auth.get('user_message'), str) or not auth['user_message'].strip():
        raise ValueError('pattern_pilot_user_message_required')
    return auth


class V11PatternData:
    def __init__(self, root, assets):
        self.root, self.assets = Path(root), Path(assets)
        selected = {case['id']: case for case in cases()
                    if case['id'] in [GENERATION_ID, DEVELOPMENT_ID]}
        if set(selected) != {GENERATION_ID, DEVELOPMENT_ID}:
            raise ValueError('pattern_pilot_documents_missing')
        self.documents = {}
        self.references = {}
        for case_id, case in selected.items():
            case = dict(case)
            case['asset_sha256'] = ASSET_SHA[case_id]
            self.documents[case_id] = case
            self.references[case_id] = {'invoice': case['reference']}
        self.manifest = {
            'corpus_sha256': sha(canonical({
                case_id: ASSET_SHA[case_id] for case_id in [GENERATION_ID, DEVELOPMENT_ID]
            }))
        }

    def path(self, row):
        path = self.assets / (row['id'] + '.pdf')
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(self.assets.resolve()):
            raise ValueError('unsafe_pattern_pilot_asset')
        if sha(path.read_bytes()) != row['asset_sha256']:
            raise ValueError('pattern_pilot_asset_changed')
        return path

    def part(self, row):
        return {'inlineData': {'mimeType': 'application/pdf',
                               'data': base64.b64encode(self.path(row).read_bytes()).decode()}}


class PatternPilotLedger:
    def __init__(self, root, path, plan, auth):
        self.root, self.path = Path(root), Path(path).resolve(strict=True)
        self.plan, self.auth = plan, auth
        self.prefix = 'pattern-pilot-v32:' + plan_id(plan) + ':'
        self.flag = self.prefix + 'state'
        self.db = sqlite3.connect(self.path, timeout=10)
        self.path.chmod(0o600)
        try:
            self.db.execute('BEGIN IMMEDIATE')
            if sha(self.path.read_bytes()) != INITIAL_SHA:
                raise ValueError('initial_pattern_pilot_ledger_changed')
            if self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0] != INITIAL_ATTEMPTS:
                raise ValueError('initial_pattern_pilot_attempt_count_changed')
            if self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone():
                raise ValueError('pattern_pilot_ledger_has_pending_attempt')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?', ('paused',)).fetchone():
                raise ValueError('pattern_pilot_ledger_paused')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?', (self.flag,)).fetchone():
                raise ValueError('pattern_pilot_authorization_consumed')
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
                raise ValueError('pattern_pilot_consumed_or_pending')
            if state['next'] >= 2:
                raise ValueError('pattern_pilot_call_limit')
            expected_method = ['countTokens', 'generateContent'][state['next']]
            expected_arm = ['shared_context', 'adaptive'][state['next']]
            if method != expected_method or arm != expected_arm:
                raise ValueError('pattern_pilot_operation_method_conflict')
            if state['next'] == 0:
                if operation != 'context:' + ASSET_SHA[GENERATION_ID]:
                    raise ValueError('pattern_pilot_count_operation_conflict')
            elif not operation.startswith(self.prefix):
                raise ValueError('pattern_pilot_generate_operation_conflict')
            if history_digest(self.db, INITIAL_ATTEMPTS) != self.historical:
                raise ValueError('pattern_pilot_historical_rows_changed')
            total = self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
            by_arm = dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            shared = by_arm.get('shared_context', 0) + (1 if arm == 'shared_context' else 0)
            attribution = (shared + 1) // 2
            if total >= APPROVED_CAPS['global_provider']:
                raise ValueError('pattern_pilot_global_cap')
            for measured in ['full', 'adaptive']:
                count = by_arm.get(measured, 0) + (1 if arm == measured else 0) + attribution
                if count > APPROVED_CAPS['arm']:
                    raise ValueError('pattern_pilot_arm_cap')
            reserved = sum((Decimal(row[0]) for row in self.db.execute(
                'SELECT reserved_cost FROM attempts')), Decimal(0))
            cost = Decimal('0.0136') if method == 'generateContent' else Decimal(0)
            if reserved + cost > Decimal('15'):
                raise ValueError('pattern_pilot_api_reserve')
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
                raise ValueError('pattern_pilot_attempt_not_owned')
            success = result.get('http_status') == 200 and result.get('status') in [
                'counted', 'generated']
            cursor = self.db.execute(
                'UPDATE attempts SET result=? WHERE id=? AND id>? AND result IS NULL',
                (json.dumps(result), identifier, INITIAL_ATTEMPTS))
            if cursor.rowcount != 1:
                raise ValueError('pattern_pilot_attempt_result_not_writable')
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


class PatternPilotGemini(Gemini):
    def __init__(self, ledger, env_file, plan):
        super().__init__(ledger, env_file, True)
        self.prefix = 'pattern-pilot-v32:' + plan_id(plan) + ':'

    def generate(self, case, part, instruction, schema, arm, purpose):
        return super().generate(case, part, instruction, schema, arm, self.prefix + purpose)


def prepare(root):
    root = Path(root)
    plan = build_plan(root)
    return {
        'status': 'pattern_pilot_prepared',
        'external_calls': 0,
        'credentials_loaded': False,
        'plan_sha256': plan_id(plan),
        'generation_document': GENERATION_ID,
        'development_document': DEVELOPMENT_ID,
        'max_new_requests': 2,
        'retry_authorized': False,
        'execution_authorized': False,
    }


def run(root, assets, env_file, runtime):
    root, assets, runtime = Path(root), Path(assets), Path(runtime)
    plan = build_plan(root)
    auth = execution_gate(root, plan)
    if runtime.exists():
        raise ValueError('pattern_pilot_runtime_must_be_fresh')
    runtime.mkdir(mode=0o700)
    ledger = None
    client = None
    try:
        data = V11PatternData(root, assets)
        ledger = PatternPilotLedger(
            root, root / 'backend/storage/app/private/phase-13.2/usage.sqlite', plan, auth)
        client = PatternPilotGemini(ledger, env_file, plan)
        experiment = Experiment(data, Bridge(root), runtime, client)
        generation = experiment.generate(data.documents[GENERATION_ID], 'adaptive', pattern=True)
        if generation.get('generation', {}).get('pattern_status') != 'experimental_roundtrip_verified':
            raise ValueError('pattern_pilot_generation_not_admitted')
        experiment.client = None
        reuse = experiment.adaptive(data.documents[DEVELOPMENT_ID])
        exact = reuse.get('status') == 'extracted' and (
            field_map(reuse['invoice']) == field_map(data.references[DEVELOPMENT_ID]['invoice']))
        result = {
            'version': VERSION,
            'status': 'completed' if exact and reuse.get('llm_used') is False else 'completed_with_rejection',
            'plan_sha256': plan_id(plan),
            'generation_document': GENERATION_ID,
            'development_document': DEVELOPMENT_ID,
            'generation': generation,
            'reuse': reuse,
            'reuse_exact': exact,
            'reuse_llm_used': reuse.get('llm_used'),
            'external_calls': 2,
            'credentials_loaded': True,
            'retry_performed': False,
            'ledger_attempts_after': ledger.db.execute(
                'SELECT COUNT(*) FROM attempts').fetchone()[0],
            'ledger_sha256_after': sha(ledger.path.read_bytes()),
        }
        (runtime / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps({
            'status': result['status'],
            'reuse_exact': exact,
            'reuse_llm_used': reuse.get('llm_used'),
            'external_calls': 2,
        }))
        return 0 if exact and reuse.get('llm_used') is False else 1
    except (OSError, ValueError, KeyError, TypeError, StopRun, sqlite3.Error) as error:
        print(json.dumps({
            'status': 'blocked_or_stopped',
            'reason': str(error),
            'credentials_exposed': False,
        }))
        return 1
    finally:
        if ledger is not None:
            ledger.consume()
            ledger.close()


def main():
    parser = argparse.ArgumentParser(description='One-document Gemini pattern pilot; external execution opt-in.')
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--assets', type=Path, default=Path('/tmp/ecowatt-v22/assets'))
    parser.add_argument('--env-file', type=Path,
                        default=Path('/mnt/c/Users/virgi/Documents/projetos/EcoWatt/.env'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-pattern-pilot-v32'))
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
