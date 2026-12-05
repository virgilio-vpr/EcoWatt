#!/usr/bin/env python3
"""Execute only the explicitly authorized, bounded generation/development pilot."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import time
from types import SimpleNamespace

from extraction_poc_corpus import canonical, sha
from extraction_poc_pilot_v2 import prepare, LIMITS
from extraction_poc_prepare_v2 import ledger_snapshot, code_freeze
from extraction_poc_runtime import Ledger, Corpus, StopRun, strict_json, MODEL, RESERVATION
from extraction_poc_live_v2 import history_digest
from extraction_poc_live_schema_v2 import LiveGemini as WireGemini
from extraction_poc_execute_v2 import ExperimentV2
from extraction_poc_compare import score
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot
from extraction_poc_telemetry_v2 import MeasuredBridge
from extraction_poc_resources_v2 import ResourceInterval

PLAN = 'phase-13.2-correction-pilot-v2.json'
AUTH = 'phase-13.2-correction-pilot-authorization-v2.json'
RELEASE = 'phase-13.2-correction-pilot-release-v2.json'


def fingerprint(root):
    root = Path(root)
    hashes = code_freeze(root)['files_sha256']
    for path in sorted((root / 'docs').glob('*.py')):
        if not path.name.startswith('test_'):
            hashes['docs/' + path.name] = sha(path.read_bytes())
    for name in [PLAN, AUTH]:
        hashes['docs/' + name] = sha((root / 'docs' / name).read_bytes())
    return {'version': '13.2-pilot-release-v1', 'files_sha256': hashes,
            'code_and_inputs_sha256': sha(canonical(hashes)), 'model': MODEL, 'limits': LIMITS}


def admission(root, assets):
    root = Path(root)
    plan = strict_json((root / 'docs' / PLAN).read_text())
    auth = strict_json((root / 'docs' / AUTH).read_text())
    current = prepare(root, assets)
    if current != plan:
        raise StopRun('pilot_plan_or_initial_ledger_changed')
    if (auth.get('authorized_by') != 'user' or auth.get('user_message') != 'Está autorizado!'
            or auth.get('scope') != plan['scope'] or auth.get('plan_sha256') != sha(canonical(plan))
            or auth.get('limits') != LIMITS or auth.get('free_tier_confirmed') is not True
            or auth.get('paid_service_authorized') is not False
            or auth.get('real_documents_authorized') is not False):
        raise StopRun('specific_pilot_authorization_required')
    return plan, auth


class PilotLedger(Ledger):
    """Apply pilot and cumulative caps in the same transaction as each reservation."""
    def __init__(self, path, auth, namespace):
        self.path = Path(path).resolve(strict=True)
        self.max_requests, self.max_arm = 400, 200
        self.db = sqlite3.connect(self.path, timeout=10)
        self.namespace = 'pilot:' + namespace + ':'
        self.auth = auth
        if history_digest(self.db, auth['initial_attempts']) != auth['initial_rows_sha256']:
            self.db.close()
            raise StopRun('historical_ledger_changed')

    def reserve(self, operation, arm, method):
        operation = self.namespace + operation
        allowed = {('shared_context', 'models.get'): 1, ('shared_context', 'countTokens'): 6,
                   ('full', 'generateContent'): 2, ('adaptive', 'generateContent'): 6}
        if (arm, method) not in allowed:
            raise StopRun('pilot_operation_not_allowed')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            prior = self.db.execute('SELECT id,result FROM attempts WHERE operation=?', (operation,)).fetchone()
            if prior:
                if prior[1] is None:
                    raise StopRun('interrupted_attempt_requires_audit')
                self.db.commit()
                return prior[0], strict_json(prior[1])
            counts = dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            pilot_total = self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ?', (self.namespace + '%',)).fetchone()[0]
            stage = self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ? AND arm=? AND method=?',
                                    (self.namespace + '%', arm, method)).fetchone()[0]
            if (pilot_total >= 15 or stage >= allowed[(arm, method)]
                    or sum(counts.values()) >= 400 or sum(counts.values()) >= 600
                    or self.db.execute('SELECT 1 FROM flags WHERE name=?', ('paused',)).fetchone()
                    or self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone()):
                raise StopRun('pilot_persistent_limit_or_audit_required')
            shared = counts.get('shared_context', 0) + (arm == 'shared_context')
            if shared > 200 or any(counts.get(key, 0) + (arm == key) + (shared + 1) // 2 > 200 for key in ['full', 'adaptive']):
                raise StopRun('pilot_cumulative_arm_limit')
            cost = RESERVATION if method == 'generateContent' else Decimal(0)
            reserved = sum((Decimal(row[0]) for row in self.db.execute('SELECT reserved_cost FROM attempts')), Decimal(0))
            if reserved + cost > Decimal('15.00'):
                raise StopRun('pilot_monetary_limit')
            row = self.db.execute('INSERT INTO attempts(operation,arm,method,created,reserved_cost) VALUES(?,?,?,?,?)',
                                  (operation, arm, method, time.time(), str(cost)))
            self.db.commit()
            return row.lastrowid, None
        except Exception:
            self.db.rollback()
            raise


class PilotGemini(WireGemini):
    def call(self, operation, arm, method, payload):
        result = super().call(operation, arm, method, payload)
        if result.get('status') in ['transport_error', 'http_error', 'document_timeout', 'input_bound_exceeded']:
            raise StopRun('pilot_provider_failure_no_retry')
        return result


class PilotExperiment(ExperimentV2):
    def __init__(self, data, bridge, runtime, client, code):
        self.data, self.bridge, self.runtime, self.client = data, bridge, Path(runtime), client
        self.identity = {'code': code}
        self.patterns = {}
        self.pattern_path = self.runtime / 'patterns.json'
        self.observation = None


def measure(experiment, case, arm):
    bridge = experiment.bridge
    bridge.calls.clear()
    bridge.observations.clear()
    experiment.observation = None
    bridge.deadline = time.monotonic() + 90
    experiment.client.deadline = bridge.deadline
    resources = ResourceInterval()
    started = time.perf_counter()
    try:
        result = experiment.generate(case, 'full') if arm == 'full' else experiment.adaptive(case)
    finally:
        resource_report = resources.stop()
    reference = experiment.data.references[case['id']]
    scoring = score(case, result, reference)
    financial = None
    if result.get('status') == 'extracted':
        calculated = bridge.call('financial', invoice=result['invoice'], reference=reference['invoice'])
        financial = {'status': calculated['status'], 'all_outputs_equal_by_item_identity': False}
        if calculated['status'] == 'calculated':
            left = normalized_snapshot(calculated['reference'], reference['invoice'])
            right = normalized_snapshot(calculated['observed'], result['invoice'])
            financial.update(all_outputs_equal_by_item_identity=left == right,
                             mismatched_fields=sorted(key for key in set(left) | set(right) if left.get(key) != right.get(key)))
    return {'document_id': case['id'], 'split': case['split'], 'arm': arm, 'result': result,
            'scoring': scoring, 'prevalidation': experiment.observation, 'financial': financial,
            'resources': resource_report, 'bridge_calls': list(bridge.calls),
            'wall_ms': round((time.perf_counter() - started) * 1000, 3)}


def summarize(rows, patterns, stop):
    full = [row for row in rows if row['arm'] == 'full']
    generation = [row for row in rows if row['arm'] == 'adaptive' and row['split'] == 'generation']
    development = [row for row in rows if row['split'] == 'development']
    exact = lambda row: row['scoring'].get('exact_match') is True
    counts = {'full_generation_exact': sum(map(exact, full)),
              'adaptive_generation_exact': sum(map(exact, generation)),
              'patterns_admitted': len(patterns),
              'development_exact_without_llm': sum(exact(row) and row['result'].get('llm_used') is False for row in development)}
    accepted = [row for row in rows if row['scoring']['accepted']]
    financial_equal = all(row['financial'] and row['financial']['all_outputs_equal_by_item_identity'] for row in accepted)
    success = not stop and counts == {'full_generation_exact': 2, 'adaptive_generation_exact': 2, 'patterns_admitted': 2,
                                      'development_exact_without_llm': 4} and financial_equal
    return {'status': 'pilot_success' if success else ('pilot_inconclusive' if stop and 'provider' in stop else 'correction_not_established'),
            'stop_reason': stop, 'counts': counts, 'accepted_documents': len(accepted),
            'financial_outputs_equal_for_all_accepted': financial_equal if accepted else None,
            'critical_silent_errors': sum(row['scoring']['critical_silent_error'] for row in rows),
            'scope': 'synthetic_generation_development_diagnostic_only', 'blind_evaluation_claim_allowed': False,
            'architecture_approved': False, 'task_13_2_complete': False}


def main():
    parser = argparse.ArgumentParser(description='Piloto autorizado, até 15 chamadas; preparação offline por padrão.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-13.2-correction-pilot-live-v1'))
    parser.add_argument('--write-release', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--env-file', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    ledger_path = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    ledger = None
    rows, patterns, stop = [], {}, None
    started = False
    try:
        plan, auth = admission(root, args.corpus)
        release = fingerprint(root)
        if args.write_release:
            with (root / 'docs' / RELEASE).open('x') as stream:
                stream.write(json.dumps(release, indent=2) + '\n')
        if not args.execute:
            print(json.dumps({'status': 'pilot_ready_offline', 'external_calls': 0, 'credentials_loaded': False}))
            return 0
        if strict_json((root / 'docs' / RELEASE).read_text()) != release:
            raise StopRun('pilot_release_changed')
        args.runtime.mkdir(mode=0o700, parents=False, exist_ok=False)
        (args.runtime / 'identity.json').write_text(json.dumps(release, indent=2) + '\n')
        data = SimpleNamespace(root=root, assets=args.corpus, documents={row['id']: row for row in plan['documents']},
                               references=strict_json((root / 'docs/phase-13.2-synthetic-reference-v2.json').read_text()))
        data.path = lambda row: Corpus.path(data, row)
        data.part = lambda row: Corpus.part(data, row)
        ledger = PilotLedger(ledger_path, auth, release['code_and_inputs_sha256'])
        # Capacity and historical identity are checked before loading the key.
        if ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0] != auth['initial_attempts']:
            raise StopRun('pilot_initial_ledger_changed')
        client = PilotGemini(ledger, args.env_file or root / '.env', True)
        started = True
        preflight = client.preflight(release['code_and_inputs_sha256'])
        (args.runtime / 'preflight.json').write_text(json.dumps(preflight, indent=2) + '\n')
        print(json.dumps({'stage': 'preflight', 'status': preflight['status']}), flush=True)
        if preflight['status'] != 'available':
            raise StopRun('pilot_provider_preflight_unavailable')
        for case in data.documents.values():
            result = client.call('context:' + case['asset_sha256'], 'shared_context', 'countTokens',
                                 {'contents': [{'parts': [data.part(case)]}]})
            if result['status'] != 'counted':
                raise StopRun('pilot_provider_count_failed')
        experiment = PilotExperiment(data, MeasuredBridge(root), args.runtime, client, release['code_and_inputs_sha256'])
        sequence = [(case, 'full') for case in data.documents.values() if case['split'] == 'generation']
        sequence += [(case, 'adaptive') for split in ['generation', 'development'] for case in data.documents.values() if case['split'] == split]
        for case, arm in sequence:
            row = measure(experiment, case, arm)
            rows.append(row)
            patterns = experiment.patterns
            (args.runtime / 'results.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
            print(json.dumps({'document': case['id'], 'arm': arm, 'status': row['result']['status'],
                              'exact': row['scoring'].get('exact_match'), 'patterns': len(patterns)}), flush=True)
            if row['scoring']['critical_silent_error']:
                raise StopRun('critical_silent_error_stop_and_diagnose')
    except (StopRun, OSError, ValueError, KeyError, sqlite3.Error) as error:
        stop = str(error) if isinstance(error, StopRun) else 'invalid_local_input_or_runtime'
        print(json.dumps({'status': 'stopped', 'reason': stop, 'external_execution_started': started}), flush=True)
    finally:
        if ledger is not None:
            preserved = history_digest(ledger.db, auth['initial_attempts']) == auth['initial_rows_sha256']
            ledger.db.close()
            summary = summarize(rows, patterns, stop)
            summary.update(ledger_after=ledger_snapshot(ledger_path), historical_rows_preserved=preserved,
                           external_execution_started=started)
            (args.runtime / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
            print(json.dumps({'summary': summary['status'], 'ledger_attempts': summary['ledger_after']['attempts']}), flush=True)
    return 1 if stop else 0


if __name__ == '__main__':
    raise SystemExit(main())
