#!/usr/bin/env python3
"""Prepare and gate a new bounded pilot using the corrected v4 request builder and local adapter."""

import argparse
import copy
from decimal import Decimal
import time
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from extraction_poc_corpus import canonical, sha
from extraction_poc_local_v4 import VERSION, request_payload, read_local, interpret_source
from extraction_poc_pilot_v2 import select_documents
from extraction_poc_prepare_v2 import ledger_snapshot, code_freeze
from extraction_poc_runtime import Corpus, Ledger, RESERVATION, StopRun, strict_json
from extraction_poc_live_v2 import history_digest
from extraction_poc_pilot_live_v2 import (PilotGemini as PreviousGemini,
                                         PilotExperiment as PreviousExperiment, measure, summarize)
from extraction_poc_telemetry_v2 import MeasuredBridge, observe_response
from extraction_poc_compare import candidate, normalized_data, pattern_key
from extraction_poc_contract import validate_invoice
from extraction_poc_patterns import validate_pattern

PLAN = 'phase-13.2-correction-pilot-v4.json'
AUTH = 'phase-13.2-correction-pilot-authorization-v4.json'
RELEASE = 'phase-13.2-correction-pilot-release-v4.json'


LIMITS = {'provider': 413, 'arm': 210, 'global_requests': 600, 'pilot_requests': 15}


def project(book):
    shared = book['by_arm'].get('shared_context', 0) + 7
    arms = {arm: book['by_arm'].get(arm, 0) + added + (shared + 1) // 2
            for arm, added in [('full', 2), ('adaptive', 6)]}
    projected = book['attempts'] + 15
    reserved = Decimal(book['reserved_cost_equivalent_usd']) + RESERVATION * 8
    if (book['paused'] or book['interrupted'] or projected > LIMITS['provider'] or projected > LIMITS['global_requests']
            or shared > LIMITS['arm'] or any(value > LIMITS['arm'] for value in arms.values()) or reserved > Decimal('15.00')):
        raise StopRun('v4_pilot_capacity_or_ledger_health_failed')
    return {'provider': projected, 'attributed_by_arm': arms, 'shared_context': shared,
            'reserved_cost_equivalent_usd': str(reserved)}


def prepare_pilot(root, assets):
    root = Path(root)
    report = strict_json((root / 'docs/phase-13.2-offline-local-v4.json').read_text())
    if (report['version'] != VERSION or report['manual_exact'] != 18 or report['manual_financial_equal'] != 18
            or report['measured_verde_development_exact'] != 2 or report['historical_verdicts_unchanged'] is not True):
        raise StopRun('offline_v4_evidence_incomplete')
    for name, digest in report['files_sha256'].items():
        if sha((root / 'docs' / name).read_bytes()) != digest:
            raise StopRun('offline_v4_evidence_source_changed')
    book = ledger_snapshot(root / 'backend/storage/app/private/phase-13.2/usage.sqlite')
    if book != report['ledger_after']:
        raise StopRun('ledger_changed_since_offline_v4_evidence')
    manifest = strict_json((root / 'docs/phase-13.2-synthetic-manifest-v2.json').read_text())
    references = strict_json((root / 'docs/phase-13.2-synthetic-reference-v2.json').read_text())
    documents = select_documents(manifest, references, assets)
    plan = copy.deepcopy(strict_json((root / 'docs/phase-13.2-correction-pilot-v3.json').read_text()))
    plan.update(version='13.2-correction-development-pilot-v4', candidate_version=VERSION,
                status='awaiting_v4_authorization_and_explicit_limit_revision',
                request_builder='extraction_poc_local_v4.request_payload',
                local_reader='extraction_poc_local_v4.read_local',
                previous_pilot_authorization_reusable=False,
                previous_pilot_results='phase-13.2-correction-pilot-summary-v3.json',
                documents=documents, ledger_before=book, projected_worst_case=project(book), proposed_limits=LIMITS,
                additional_code_sha256={name: sha((root / 'docs' / name).read_bytes()) for name in
                    ['extraction_poc_local_v4.py', 'extraction_poc_pilot_live_v4.py', 'phase-13.2-offline-local-v4.json']})
    plan['existing_authorized_limits'] = {'provider': 400, 'arm': 200, 'global_requests': 600}
    plan['explicit_limit_revision_required'] = True
    plan['historical_input_upper_bound_estimate'] = report['candidate_input_upper_bound_estimates_with_historical_560_tokens']['pattern']
    plan['budget']['projected_cumulative_protocol_equivalent_usd'] = plan['projected_worst_case']['reserved_cost_equivalent_usd']
    plan['execution_order'] = [line.replace('v3 corrected prompt and v3 annotated r3 wire schema', 'v4 corrected prompt and annotated r3 wire schema')
                               for line in plan['execution_order']]
    plan['execution_order'] += ['Generation pattern admission and development reuse both use the v4 local adapter, without repairing numbers.',
                                'Reject native/OCR conflicts and ambiguous successful patterns; no automatic schema or prompt changes.']
    plan['blocking_requirements'] = ['Explicit user approval of cumulative provider 413 and arm 210, and this specific pilot of at most 15 calls; Free Tier only.',
                                      'Fresh metadata preflight and document counts within the same cap before inference.']
    return plan


def admission(root, assets):
    root = Path(root)
    current = prepare_pilot(root, assets)
    plan = strict_json((root / 'docs' / PLAN).read_text())
    if current != plan:
        raise StopRun('v4_pilot_plan_or_initial_ledger_changed')
    auth_path = root / 'docs' / AUTH
    if not auth_path.is_file():
        raise StopRun('specific_v4_pilot_authorization_required_before_credentials')
    auth = strict_json(auth_path.read_text())
    if (auth.get('version') != '13.2-correction-pilot-authorization-v4'
            or auth.get('authorized_by') != 'user' or not auth.get('user_message')
            or auth.get('scope') != plan['scope'] or auth.get('plan_sha256') != sha(canonical(plan))
            or auth.get('limits') != LIMITS or auth.get('free_tier_confirmed') is not True
            or auth.get('explicit_limit_revision_approved') is not True
            or auth.get('paid_service_authorized') is not False or auth.get('real_documents_authorized') is not False
            or auth.get('architecture_approved') is not False
            or auth.get('initial_attempts') != plan['ledger_before']['attempts']):
        raise StopRun('specific_v4_pilot_authorization_required_before_credentials')
    return plan, auth


def fingerprint(root):
    root = Path(root)
    hashes = code_freeze(root)['files_sha256']
    for path in sorted((root / 'docs').glob('*.py')):
        if not path.name.startswith('test_'):
            hashes['docs/' + path.name] = sha(path.read_bytes())
    for name in [PLAN, AUTH]:
        hashes['docs/' + name] = sha((root / 'docs' / name).read_bytes())
    return {'version': '13.2-pilot-release-v4', 'files_sha256': hashes,
            'code_and_inputs_sha256': sha(canonical(hashes)), 'limits': LIMITS, 'candidate_version': VERSION}


class PilotLedger(Ledger):
    """Apply pilot and cumulative caps in the same transaction as each reservation."""
    def __init__(self, path, auth, namespace):
        self.path = Path(path).resolve(strict=True)
        self.max_requests, self.max_arm = LIMITS['provider'], LIMITS['arm']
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
                    or sum(counts.values()) >= LIMITS['provider'] or sum(counts.values()) >= LIMITS['global_requests']
                    or self.db.execute('SELECT 1 FROM flags WHERE name=?', ('paused',)).fetchone()
                    or self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone()):
                raise StopRun('pilot_persistent_limit_or_audit_required')
            shared = counts.get('shared_context', 0) + (arm == 'shared_context')
            if shared > LIMITS['arm'] or any(counts.get(key, 0) + (arm == key) + (shared + 1) // 2 > LIMITS['arm'] for key in ['full', 'adaptive']):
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


class PilotGemini(PreviousGemini):
    def generate_candidate(self, case, part, pattern, arm, purpose):
        count = self.call('context:' + case['asset_sha256'], 'shared_context', 'countTokens',
                          {'contents': [{'parts': [part]}]})
        if count.get('status') != 'counted':
            raise StopRun('v4_provider_count_failed')
        try:
            payload, upper = request_payload(part, count['document_tokens'], pattern)
        except ValueError:
            raise StopRun('v4_candidate_input_reservation_exceeded')
        identity = sha(canonical(payload))
        result = self.call(purpose + ':' + identity, arm, 'generateContent', payload)
        return {**result, 'request_sha256': identity, 'input_upper_bound': upper,
                'candidate_version': VERSION,
                'context': {key: count[key] for key in ['document_tokens', 'duration_ms']}}


class PilotExperiment(PreviousExperiment):
    def generate(self, case, arm, pattern=False):
        response = copy.deepcopy(self.client.generate_candidate(case, self.data.part(case), pattern, arm,
                                    self.identity['code'] + '/' + arm + '/' + case['id']))
        raw = response.pop('value', {})
        reference = self.data.references[case['id']]['invoice']
        observed = observe_response(reference, raw, self.bridge, with_pattern=pattern)
        self.observation = {key: observed[key] for key in ['prevalidation', 'raw_observation_available', 'normalization']}
        result = observed['result'] if response['status'] == 'generated' else {'status': 'rejected', 'reason': response['status']}
        if pattern and response['status'] == 'generated' and isinstance(raw, dict) and isinstance(raw.get('pattern'), dict):
            try:
                self.admit_pattern(case, raw['pattern'], result)
                response['pattern_status'] = 'experimental_roundtrip_verified'
            except (ValueError, TypeError, KeyError, ArithmeticError):
                response['pattern_status'] = 'rejected_untrusted_pattern'
        return {**result, 'generation': response, 'llm_used': True}


    def admit_pattern(self, case, proposal, extracted):
        if case['split'] != 'generation' or extracted.get('status') != 'extracted':
            raise ValueError('pattern_requires_validated_generation')
        target = validate_invoice(extracted['invoice'], allow_unresolved=False, from_bridge=True)
        proposal = copy.deepcopy(validate_pattern(proposal))
        checked = read_local(self.data.path(case), proposal, self.bridge)
        if (checked['status'] != 'extracted' or normalized_data(checked['invoice']) != normalized_data(target)
                or sorted(checked['invoice'].get('warnings', [])) != sorted(target.get('warnings', []))):
            raise ValueError('v4_generation_roundtrip_failed')
        key = pattern_key(proposal)
        self.patterns.setdefault(key, {'pattern': proposal, 'generation_id': case['id'], 'experimental_only': True,
            'admission': 'generation_roundtrip', 'experiment_code': self.identity['code'], 'asset_sha256': case['asset_sha256'],
            'verified_source': checked['method'], 'local_adapter': VERSION})
        self.pattern_path.write_text(json.dumps(self.patterns, indent=2) + '\n')
        return key

    def adaptive(self, case):
        if case['split'] == 'generation':
            return self.generate(case, 'adaptive', True)
        successes, attempts = [], []
        for key, entry in self.patterns.items():
            if entry.get('local_adapter') != VERSION:
                raise StopRun('v4_pattern_admission_receipt_required')
            checked = read_local(self.data.path(case), entry['pattern'], self.bridge)
            attempts.append({'pattern_id': key, 'status': checked['status'], 'attempts': checked['attempts']})
            if checked.get('reason') == 'native_ocr_conflict':
                return {**checked, 'local_attempts': attempts}
            if checked['status'] == 'extracted':
                successes.append((key, checked))
        if successes:
            identities = {sha(canonical(normalized_data(value['invoice']))) for _, value in successes}
            if len(identities) == 1:
                key, checked = successes[0]
                return {**checked, 'pattern_id': key, 'local_attempts': attempts}
        result = self.generate(case, 'adaptive')
        return {**result, 'local_attempts': attempts, 'fallback_reason': 'unknown_ambiguous_or_insufficient_pattern'}


def main():
    parser = argparse.ArgumentParser(description='Piloto v4 de ate 15 chamadas; preparacao offline por padrao.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-13.2-correction-pilot-live-v4'))
    parser.add_argument('--write-release', action='store_true')
    parser.add_argument('--write-plan', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--env-file', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    ledger_path = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    ledger = None
    rows, patterns, stop = [], {}, None
    started = False
    try:
        current = prepare_pilot(root, args.corpus)
        if args.write_plan:
            with (root / 'docs' / PLAN).open('x') as stream:
                stream.write(json.dumps(current, ensure_ascii=False, indent=2) + '\n')
        if not args.execute and not args.write_release:
            print(json.dumps({'status': current['status'], 'external_calls': 0, 'credentials_loaded': False,
                              'projected_worst_case': current['projected_worst_case']}))
            return 0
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
