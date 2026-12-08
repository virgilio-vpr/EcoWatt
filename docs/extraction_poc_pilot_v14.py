"""Proposed adaptive-only pilot: one global 503 retry, approval required before keys."""

import argparse
from collections import Counter
from decimal import Decimal
import copy
import json
from pathlib import Path
import sqlite3
import time
from types import SimpleNamespace

from extraction_poc_corpus import canonical, sha
from extraction_poc_runtime import Ledger, Corpus, StopRun, strict_json, RESERVATION
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_live_v2 import history_digest
from extraction_poc_final_compare_v11 import fingerprint as previous_fingerprint
from extraction_poc_provider_evidence_v13 import DiagnosticClient
from extraction_poc_wire_v12 import request_payload, parse_provider_response
from extraction_poc_execute_offline_v12 import OfflineExperiment
from extraction_poc_measure_v12 import measured
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_bounded_bridge_v11 import BoundedStructuralBridge
from extraction_poc_resources_v2 import ResourceInterval

PLAN = 'phase-13.2-pilot-proposal-v14.json'
AUTH = 'phase-13.2-pilot-authorization-v14.json'
RELEASE = 'phase-13.2-pilot-release-v14.json'
ALLOWED = {('shared_context', 'models.get'): 1, ('shared_context', 'countTokens'): 4,
           ('adaptive', 'generateContent'): 5}


def fingerprint(root):
    frozen = previous_fingerprint(root)
    frozen['version'] = '13.2-pilot-release-v14'
    frozen['files_sha256'].update({'docs/'+name: sha((root/'docs'/name).read_bytes()) for name in [PLAN, AUTH]})
    frozen['code_and_inputs_sha256'] = sha(canonical(frozen['files_sha256']))
    frozen['new_requests_max'] = 10
    frozen['limits'] = {'new_requests': 10, 'provider': 588, 'arm': 296, 'global_requests': 600}
    frozen['retry_policy'] = strict_json((root/'docs'/PLAN).read_text())['retry_policy']
    return frozen


def admission(root, assets):
    docs = root/'docs'
    plan = strict_json((docs/PLAN).read_text())
    if not (docs/AUTH).is_file():
        raise StopRun('specific_pilot_authorization_required_before_credentials')
    auth = strict_json((docs/AUTH).read_text())
    if (auth.get('authorized_by') != 'user' or not auth.get('user_message')
            or auth.get('plan_sha256') != sha(canonical(plan))
            or auth.get('paid_service_authorized') is not False
            or auth.get('real_documents_authorized') is not False
            or auth.get('free_tier_confirmed') is not True
            or auth.get('arm_cap_296_authorized') is not True
            or auth.get('single_503_retry_authorized') is not True):
        raise StopRun('specific_pilot_authorization_invalid')
    if (plan.get('status') != 'ready_pending_specific_user_authorization'
            or plan.get('calls_max') != {'models.get': 1, 'countTokens': 4, 'full.generateContent': 0, 'adaptive.generateContent': 5, 'total_new': 10}
            or plan.get('proposed_caps') != {'provider': 588, 'arm': 296, 'global': 600}
            or plan.get('resume_authorized') is not False
            or plan.get('retry_policy') != {'http_status': 503, 'method': 'generateContent', 'arm': 'adaptive', 'max_extra_per_run': 1, 'wait_seconds': 15, 'minimum_attempt_budget_seconds': 25}):
        raise StopRun('pilot_plan_invalid')
    if (sha((docs/'extraction_poc_pilot_v14.py').read_bytes()) != plan.get('guarded_runner_sha256')
            or not plan.get('candidate_files_sha256')
            or any(sha((docs/name).read_bytes()) != digest for name, digest in plan['candidate_files_sha256'].items())
            or not plan.get('dependency_files_sha256')
            or any(sha((root/name).read_bytes()) != digest for name, digest in plan['dependency_files_sha256'].items())):
        raise StopRun('reviewed_pilot_candidate_changed')
    manifest = strict_json((docs/'phase-13.2-final-manifest-v11-r2.json').read_text())
    registered = {row['id']: row for row in manifest['documents']}
    documents = {row['id']: row for row in plan['documents']}
    if (len(documents) != 4 or Counter(row['split'] for row in documents.values()) != {'generation': 2, 'development': 2}
            or any(registered.get(key) != row for key, row in documents.items())
            or plan['full_generation_ids'] != []
            or not set(plan['full_generation_ids']) <= set(plan['adaptive_generation_ids'])
            or set(plan['adaptive_generation_ids']) != {key for key, row in documents.items() if row['split'] == 'generation'}
            or set(plan['adaptive_development_ids']) != {key for key, row in documents.items() if row['split'] == 'development'}):
        raise StopRun('pilot_scope_not_exact_registered_gen_dev')
    review_path = docs/'phase-13.2-final-reference-review-v11.json'
    review = strict_json(review_path.read_text())
    refpath = docs/'phase-13.2-final-reference-v11-r2.json'
    if (sha(review_path.read_bytes()) != plan['existing_reference_review_sha256']
            or review.get('reviewed_by') != 'user' or review.get('all_fields_reviewed') is not True
            or review.get('reference_file_sha256') != sha(refpath.read_bytes())
            or review.get('corpus_sha256') != manifest['corpus_sha256']):
        raise StopRun('pilot_reference_review_changed')
    references = strict_json(refpath.read_text())
    data = SimpleNamespace(root=root, assets=assets, documents=documents,
                           references={key: references[key] for key in documents})
    data.path = lambda row: Corpus.path(data, row)
    data.part = lambda row: Corpus.part(data, row)
    for row in documents.values():
        data.path(row)
        if sha(canonical(data.references[row['id']])) != row['reference_sha256']:
            raise StopRun('pilot_reference_changed')
    if ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite') != plan['ledger_initial']:
        raise StopRun('pilot_initial_ledger_changed_or_authorization_consumed')
    return data, plan


class PilotLedger(Ledger):
    def __init__(self, path, plan, namespace):
        self.path = Path(path).resolve(strict=True)
        self.namespace = 'pilot-v14:'+namespace+':'
        self.initial = plan['ledger_initial']['attempts']
        self.db = sqlite3.connect(self.path, timeout=10)
        if history_digest(self.db, self.initial) != plan['initial_rows_sha256']:
            self.db.close()
            raise StopRun('historical_ledger_changed')

    def retry_used(self):
        return bool(self.db.execute('SELECT 1 FROM attempts WHERE operation LIKE ?',
                                    (self.namespace+'%:retry503',)).fetchone())

    def reserve(self, operation, arm, method):
        if (arm, method) not in ALLOWED:
            raise StopRun('pilot_operation_not_allowed')
        retry = operation.endswith(':retry503')
        original = self.namespace+operation[:-len(':retry503')] if retry else None
        operation = self.namespace+operation
        self.db.execute('BEGIN IMMEDIATE')
        try:
            prior = self.db.execute('SELECT id,result FROM attempts WHERE operation=?', (operation,)).fetchone()
            if prior:
                if prior[1] is None: raise StopRun('interrupted_attempt_requires_audit')
                self.db.commit()
                return prior[0], strict_json(prior[1])
            if retry:
                previous = self.db.execute('SELECT result FROM attempts WHERE operation=? AND arm=? AND method=? AND id>?',
                                           (original, 'adaptive', 'generateContent', self.initial)).fetchone()
                if (arm != 'adaptive' or method != 'generateContent' or self.retry_used()
                        or previous is None or previous[0] is None
                        or strict_json(previous[0]).get('status') != 'http_error'
                        or strict_json(previous[0]).get('http_status') != 503):
                    raise StopRun('single_503_retry_not_eligible')
            counts = dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            own = self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ?', (self.namespace+'%',)).fetchone()[0]
            stage = self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ? AND arm=? AND method=?',
                                    (self.namespace+'%', arm, method)).fetchone()[0]
            base = self.db.execute("SELECT COUNT(*) FROM attempts WHERE operation LIKE ? AND operation NOT LIKE ? AND arm='adaptive' AND method='generateContent'",
                                   (self.namespace+'%', '%:retry503')).fetchone()[0]
            if (sum(counts.values()) != self.initial+own or own >= 10 or stage >= ALLOWED[(arm, method)]
                    or (arm == 'adaptive' and not retry and base >= 4)
                    or sum(counts.values()) >= 588 or sum(counts.values()) >= 600
                    or self.db.execute('SELECT 1 FROM flags WHERE name=?', ('paused',)).fetchone()
                    or self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone()):
                raise StopRun('pilot_persistent_limit_or_audit_required')
            shared = counts.get('shared_context', 0)+(arm == 'shared_context')
            if any(counts.get(key, 0)+(arm == key)+(shared+1)//2 > 296 for key in ['full', 'adaptive']):
                raise StopRun('pilot_attributed_arm_limit')
            reserve = RESERVATION if method == 'generateContent' else Decimal(0)
            reserved = sum((Decimal(row[0]) for row in self.db.execute('SELECT reserved_cost FROM attempts')), Decimal(0))
            if reserved+reserve > Decimal('15.00'): raise StopRun('pilot_api_reservation_limit')
            row = self.db.execute('INSERT INTO attempts(operation,arm,method,created,reserved_cost) VALUES(?,?,?,?,?)',
                                  (operation, arm, method, time.time(), str(reserve)))
            self.db.commit()
            return row.lastrowid, None
        except Exception:
            self.db.rollback()
            raise


class PilotClient(DiagnosticClient):
    def __init__(self, *args, waiter=time.sleep, **kwargs):
        super().__init__(*args, **kwargs)
        self.waiter = waiter

    def call(self, operation, arm, method, payload):
        try:
            return super().call(operation, arm, method, payload)
        except StopRun:
            row = self.ledger.db.execute('SELECT result FROM attempts WHERE operation=? AND arm=? AND method=? AND id>?',
                                         (self.ledger.namespace+operation, arm, method, self.ledger.initial)).fetchone()
            value = strict_json(row[0]) if row and row[0] else {}
            if (arm != 'adaptive' or method != 'generateContent' or operation.endswith(':retry503')
                    or value.get('status') != 'http_error' or value.get('http_status') != 503
                    or self.ledger.retry_used()):
                raise
            # The extra reservation is distinct and atomic. Interrupted attempts
            # never qualify; authorization gates prevent restarting the process.
            if self.deadline is None or time.monotonic()+15+25 >= self.deadline:
                raise StopRun('single_503_retry_exceeds_document_deadline')
            self.waiter(15)
            if time.monotonic()+25 >= self.deadline:
                raise StopRun('single_503_retry_exceeds_document_deadline')
            return super().call(operation+':retry503', arm, method, payload)


def main():
    parser = argparse.ArgumentParser(description='Piloto v14; revisao especifica de teto/retry antes de credenciais.')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--write-release', action='store_true')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-pilot-v14-assets'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-13.2-pilot-v14'))
    parser.add_argument('--env-file', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    ledger, rows, stop, shared, started = None, [], None, None, False
    try:
        data, plan = admission(root, args.corpus)
        release = fingerprint(root)
        if args.write_release:
            with (root/'docs'/RELEASE).open('x') as stream: stream.write(json.dumps(release, indent=2)+'\n')
        if not args.execute:
            print(json.dumps({'status': 'prerequisites_ready', 'external_calls': 0, 'credentials_loaded': False})); return 0
        if strict_json((root/'docs'/RELEASE).read_text()) != release: raise StopRun('pilot_release_changed')
        args.runtime.mkdir(mode=0o700, exist_ok=False)
        (args.runtime/'identity.json').write_text(json.dumps(release, indent=2)+'\n')
        ledger = PilotLedger(root/'backend/storage/app/private/phase-13.2/usage.sqlite', plan, release['code_and_inputs_sha256'])
        client = PilotClient(ledger, args.env_file or root/'.env', True)
        started = True
        interval = ResourceInterval()
        preflight = client.preflight(release['code_and_inputs_sha256'])
        (args.runtime/'preflight.json').write_text(json.dumps(preflight, indent=2)+'\n')
        if preflight.get('status') != 'available': raise StopRun('pilot_preflight_unavailable')
        for case in data.documents.values():
            count = client.call('context:'+case['asset_sha256'], 'shared_context', 'countTokens', {'contents': [{'parts': [data.part(case)]}]})
            if count.get('status') != 'counted': raise StopRun('pilot_count_failed')
            request_payload(data.part(case), count['document_tokens'], case['split'] == 'generation')
        shared = interval.stop()
        experiment = OfflineExperiment(data, BoundedStructuralBridge(CountedBridge(root), root), args.runtime, client, release['code_and_inputs_sha256'])
        work = [('full', key) for key in plan['full_generation_ids']]
        work += [('adaptive', key) for key in plan['adaptive_generation_ids']+plan['adaptive_development_ids']]
        for arm, key in work:
            row = measured(experiment, data.documents[key], arm, data.references[key])
            rows.append(row)
            (args.runtime/'results.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n')
            print(json.dumps({'arm': arm, 'document': key, 'status': row['result']['status'], 'exact': row['scoring'].get('exact_match')}), flush=True)
            local = sum((Decimal(r['resources']['estimated_local_equivalent_usd']) for r in rows), Decimal(shared['estimated_local_equivalent_usd']))
            if local > Decimal('0.10'): raise StopRun('pilot_local_budget_exhausted')
            if row['fatal_stop']: raise StopRun(row['fatal_stop'])
            if row['scoring']['critical_silent_error']: raise StopRun('pilot_accepted_critical_error')
    except (StopRun, OSError, ValueError, KeyError, sqlite3.Error) as error:
        stop = str(error)
        print(json.dumps({'status': 'blocked_or_stopped', 'reason': stop, 'external_execution_started': started}), flush=True)
    finally:
        if ledger is not None:
            if shared is None and 'interval' in locals(): shared = interval.stop()
            attempts = [dict(zip(['id', 'operation', 'arm', 'method', 'result'], row)) for row in ledger.db.execute(
                'SELECT id,operation,arm,method,result FROM attempts WHERE operation LIKE ? ORDER BY id', (ledger.namespace+'%',))]
            for attempt in attempts: attempt['result'] = strict_json(attempt['result']) if attempt['result'] else None
            exact = len(rows) == 4 and all(row['scoring'].get('exact_match') is True and row['financial'] and row['financial']['all_outputs_equal_by_identity'] for row in rows)
            generation = [row for row in rows if row['arm'] == 'adaptive' and row['split'] == 'generation']
            development = [row for row in rows if row['arm'] == 'adaptive' and row['split'] == 'development']
            success = (not stop and exact and len(generation) == 2 and all(row['result']['generation'].get('pattern_status') == 'experimental_guarded_roundtrip_verified' for row in generation)
                       and len(development) == 2 and all(row['result'].get('llm_used') is False for row in development)
                       and all((a['result'] or {}).get('finish_reason') == 'STOP' and (a['result'] or {}).get('usage') for a in attempts if a['method'] == 'generateContent' and (a['result'] or {}).get('status') == 'generated'))
            preserved = history_digest(ledger.db, plan['ledger_initial']['attempts']) == plan['initial_rows_sha256']
            ledger.db.close()
            summary = {'status': 'interrupted' if stop else 'diagnostic_completed', 'stop_reason': stop, 'pilot_success': bool(success),
                       'architecture_approved': False, 'task_13_2_complete': False, 'authorization_consumed': started, 'retry_policy': plan['retry_policy'],
                       'retry_used': any(a['operation'].endswith(':retry503') for a in attempts),
                       'historical_rows_preserved': preserved, 'shared_resources': shared, 'attempts': attempts,
                       'rows': rows, 'ledger_after': ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite')}
            (args.runtime/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    return 1 if stop else 0


if __name__ == '__main__': raise SystemExit(main())
