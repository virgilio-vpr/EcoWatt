#!/usr/bin/env python3
"""Prepare and gate a new bounded pilot using the corrected v3 request builder."""

import argparse
import copy
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from extraction_poc_corpus import canonical, sha
from extraction_poc_correction_v3 import VERSION, request_payload
from extraction_poc_pilot_v2 import prepare, LIMITS
from extraction_poc_prepare_v2 import ledger_snapshot, code_freeze
from extraction_poc_runtime import Corpus, StopRun, strict_json
from extraction_poc_live_v2 import history_digest
from extraction_poc_pilot_live_v2 import (PilotLedger, PilotGemini as PreviousGemini,
                                         PilotExperiment as PreviousExperiment, measure, summarize)
from extraction_poc_telemetry_v2 import MeasuredBridge, observe_response

PLAN = 'phase-13.2-correction-pilot-v3.json'
AUTH = 'phase-13.2-correction-pilot-authorization-v3.json'
RELEASE = 'phase-13.2-correction-pilot-release-v3.json'


def prepare_pilot(root, assets):
    root = Path(root)
    report = strict_json((root / 'docs/phase-13.2-offline-correction-v3.json').read_text())
    if (report['version'] != VERSION or report['manual_exact'] != 18 or report['manual_php_accepted'] != 18
            or report['manual_financial_equal'] != 18 or report['original_pilot_still_rejected'] != 8):
        raise StopRun('offline_v3_evidence_incomplete')
    for name, digest in report['files_sha256'].items():
        if sha((root / 'docs' / name).read_bytes()) != digest:
            raise StopRun('offline_v3_evidence_source_changed')
    plan = prepare(root, assets)
    if plan['ledger_before'] != report['ledger_after']:
        raise StopRun('ledger_changed_since_offline_v3_evidence')
    plan.update(version='13.2-correction-development-pilot-v3', candidate_version=VERSION,
                status='awaiting_specific_v3_pilot_authorization',
                request_builder='extraction_poc_correction_v3.request_payload',
                previous_pilot_authorization_reusable=False,
                previous_pilot_results='phase-13.2-correction-pilot-summary-v2.json')
    plan['additional_code_sha256'].update({name: sha((root / 'docs' / name).read_bytes()) for name in
        ['extraction_poc_correction_v3.py', 'extraction_poc_pilot_live_v3.py', 'phase-13.2-offline-correction-v3.json']})
    plan['historical_input_upper_bound_estimate'] = max(row['estimated_upper_bound'] for row in report['historical_token_bound_estimates'])
    plan['budget']['projected_cumulative_protocol_equivalent_usd'] = plan['projected_worst_case']['reserved_cost_equivalent_usd']
    plan['execution_order'] = [line.replace('corrected prompt and r3 wire schema', 'v3 corrected prompt and v3 annotated r3 wire schema')
                               for line in plan['execution_order']]
    plan['blocking_requirements'] = ['Specific user authorization for this v3 pilot, bound to this plan and initial ledger; Free Tier only.',
                                      'Fresh metadata preflight and document counts within the 15-request cap before inference.']
    return plan


def admission(root, assets):
    root = Path(root)
    current = prepare_pilot(root, assets)
    plan = strict_json((root / 'docs' / PLAN).read_text())
    if current != plan:
        raise StopRun('v3_pilot_plan_or_initial_ledger_changed')
    auth_path = root / 'docs' / AUTH
    if not auth_path.is_file():
        raise StopRun('specific_v3_pilot_authorization_required_before_credentials')
    auth = strict_json(auth_path.read_text())
    if (auth.get('version') != '13.2-correction-pilot-authorization-v3'
            or auth.get('authorized_by') != 'user' or not auth.get('user_message')
            or auth.get('scope') != plan['scope'] or auth.get('plan_sha256') != sha(canonical(plan))
            or auth.get('limits') != LIMITS or auth.get('free_tier_confirmed') is not True
            or auth.get('paid_service_authorized') is not False or auth.get('real_documents_authorized') is not False
            or auth.get('architecture_approved') is not False
            or auth.get('initial_attempts') != plan['ledger_before']['attempts']):
        raise StopRun('specific_v3_pilot_authorization_required_before_credentials')
    return plan, auth


def fingerprint(root):
    root = Path(root)
    hashes = code_freeze(root)['files_sha256']
    for path in sorted((root / 'docs').glob('*.py')):
        if not path.name.startswith('test_'):
            hashes['docs/' + path.name] = sha(path.read_bytes())
    for name in [PLAN, AUTH]:
        hashes['docs/' + name] = sha((root / 'docs' / name).read_bytes())
    return {'version': '13.2-pilot-release-v3', 'files_sha256': hashes,
            'code_and_inputs_sha256': sha(canonical(hashes)), 'limits': LIMITS, 'candidate_version': VERSION}


class PilotGemini(PreviousGemini):
    def generate_candidate(self, case, part, pattern, arm, purpose):
        count = self.call('context:' + case['asset_sha256'], 'shared_context', 'countTokens',
                          {'contents': [{'parts': [part]}]})
        if count.get('status') != 'counted':
            raise StopRun('v3_provider_count_failed')
        try:
            payload, upper = request_payload(part, count['document_tokens'], pattern)
        except ValueError:
            raise StopRun('v3_candidate_input_reservation_exceeded')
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


def main():
    parser = argparse.ArgumentParser(description='Piloto v3 de ate 15 chamadas; preparacao offline por padrao.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-13.2-correction-pilot-live-v3'))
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
