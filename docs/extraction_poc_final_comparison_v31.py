#!/usr/bin/env python3
"""Offline preparation gate for the v31 final comparison; external execution stays blocked."""

import argparse
from collections import Counter
import json
from pathlib import Path

from extraction_poc_corpus import canonical, sha


PLAN = 'phase-13.2-final-comparison-plan-v31.json'
MANIFEST = 'phase-13.2-final-manifest-v31.json'
REFERENCE = 'phase-13.2-final-reference-v31.json'
REVIEW_PACKET = 'phase-13.2-review-packet-v31.json'
AUDIT = 'phase-13.2-literal-audit-v31.json'
AUTHORIZATION = 'phase-13.2-final-comparison-authorization-v31.json'
FREEZE = 'phase-13.2-final-comparison-freeze-v31.json'


def read_json(path):
    return json.loads(Path(path).read_text())


def prepare(root):
    root = Path(root)
    plan = read_json(root / 'docs' / PLAN)
    manifest = read_json(root / 'docs' / MANIFEST)
    reference = read_json(root / 'docs' / REFERENCE)
    packet = read_json(root / 'docs' / REVIEW_PACKET)
    audit = read_json(root / 'docs' / AUDIT)
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'

    if plan['ready_for_external_execution'] or plan['execution']['execution_authorized']:
        raise ValueError('prepared_plan_must_remain_blocked')
    if plan['repository']['head'] != '22e3e1b94573de9cbf70b7c5ff536385ad327de3':
        raise ValueError('unexpected_repository_head')
    if manifest['version'] != '13.2-final-synthetic-corpus-v31' or len(manifest['documents']) != 60:
        raise ValueError('unexpected_v31_manifest')
    if Counter(row['split'] for row in manifest['documents']) != Counter({
            'generation': 6, 'development': 12, 'evaluation': 30, 'negative': 12}):
        raise ValueError('unexpected_v31_splits')
    if manifest['corpus_sha256'] != plan['corpus']['corpus_sha256']:
        raise ValueError('corpus_hash_mismatch')
    if sha((root / 'docs' / REFERENCE).read_bytes()) != plan['corpus']['reference_file_sha256']:
        raise ValueError('reference_hash_mismatch')
    if len(reference) != 60 or set(reference) != {row['id'] for row in manifest['documents']}:
        raise ValueError('unexpected_v31_reference')
    if packet['human_reviewed'] or not packet['independent_review_required']:
        raise ValueError('independent_reference_review_not_ready')
    if packet['archive_sha256'] != plan['corpus']['archive_sha256']:
        raise ValueError('review_archive_hash_mismatch')
    if audit['external_calls'] or audit['credentials_loaded']:
        raise ValueError('offline_audit_not_preserved')
    if audit['ledger_sha256_before'] != audit['ledger_sha256_after']:
        raise ValueError('audit_changed_ledger')
    if audit['ledger_sha256_before'] != plan['preservation']['ledger_sha256']:
        raise ValueError('audit_ledger_hash_mismatch')
    if (audit['documents'], audit['exact'], audit['financial_equal'],
            audit['development_reused_exact'], audit['development_pattern_rejected']) != (18, 17, 17, 5, 7):
        raise ValueError('v31_generation_development_audit_changed')
    if sha(ledger.read_bytes()) != plan['preservation']['ledger_sha256']:
        raise ValueError('real_ledger_hash_mismatch')

    code_hashes = {}
    for name, expected in plan['code_hashes'].items():
        actual = sha((root / name).read_bytes())
        if actual != expected:
            raise ValueError('code_hash_mismatch:' + name)
        code_hashes[name] = actual
    code_hashes['docs/extraction_poc_final_comparison_v31.py'] = sha(
        (root / 'docs/extraction_poc_final_comparison_v31.py').read_bytes())

    inputs = {
        'docs/' + PLAN: sha((root / 'docs' / PLAN).read_bytes()),
        'docs/' + MANIFEST: sha((root / 'docs' / MANIFEST).read_bytes()),
        'docs/' + REFERENCE: sha((root / 'docs' / REFERENCE).read_bytes()),
        'docs/' + REVIEW_PACKET: sha((root / 'docs' / REVIEW_PACKET).read_bytes()),
        'docs/' + AUDIT: sha((root / 'docs' / AUDIT).read_bytes()),
    }
    freeze = {
        'version': '13.2-final-comparison-freeze-v31',
        'status': 'prepared_not_authorized',
        'repository': plan['repository'],
        'code_hashes': code_hashes,
        'input_hashes': inputs,
        'budget': plan['budget'],
        'corpus': plan['corpus'],
        'ledger_sha256': plan['preservation']['ledger_sha256'],
        'ledger_attempts': plan['preservation']['ledger_attempts'],
        'reference_confirmed': False,
        'specific_execution_authorization': False,
        'external_calls': 0,
        'credentials_loaded': False,
        'execution_authorized': False,
        'ready_for_external_execution': False,
        'architecture_approved': False,
        'advance_13_3': False,
    }
    freeze['code_and_inputs_sha256'] = sha(canonical({
        'code_hashes': code_hashes,
        'input_hashes': inputs,
        'budget': plan['budget'],
        'corpus': plan['corpus'],
    }))
    return freeze


def authorization(root, path, freeze):
    root, path = Path(root), Path(path)
    if not path.is_file():
        raise ValueError('specific_execution_authorization_required')
    auth = read_json(path)
    required = {
        'version': '13.2-final-comparison-authorization-v31',
        'specific_execution_authorized': True,
        'reference_confirmed': True,
        'protocol_variant_accepted': True,
        'free_tier_only': True,
        'synthetic_only': True,
        'paid_service_authorized': False,
        'retry_authorized': False,
        'architecture_approved': False,
        'advance_13_3': False,
        'ledger_attempts': 577,
        'ledger_sha256': freeze['ledger_sha256'],
        'code_and_inputs_sha256': freeze['code_and_inputs_sha256'],
        'budget': freeze['budget'],
    }
    if any(auth.get(key) != value for key, value in required.items()):
        raise ValueError('specific_execution_authorization_mismatch')
    payload = {key: value for key, value in auth.items() if key != 'authorization_file_sha256'}
    if auth.get('authorization_file_sha256') != sha(canonical(payload)):
        raise ValueError('authorization_file_hash_mismatch')
    if not isinstance(auth.get('user_message'), str):
        raise ValueError('authorization_user_message_required')
    return auth


def execute_gate(root, authorization_path, freeze_path):
    root = Path(root)
    freeze = read_json(freeze_path)
    if freeze != prepare(root):
        raise ValueError('freeze_changed')
    auth = authorization(root, authorization_path, freeze)
    if auth['specific_execution_authorized'] is not True:
        raise ValueError('specific_execution_authorization_required')
    return {
        'status': 'authorization_valid_but_external_runner_not_installed',
        'external_execution_started': False,
        'credentials_loaded': False,
        'reason': 'final_external_runner_pending',
    }


def main():
    parser = argparse.ArgumentParser(description='Offline v31 final-comparison preparation gate.')
    parser.add_argument('--write-freeze', type=Path)
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--authorization', type=Path)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    try:
        freeze = prepare(root)
        if args.write_freeze:
            if args.write_freeze.exists():
                parser.error('Freeze output already exists; preserve prior evidence.')
            args.write_freeze.write_text(json.dumps(freeze, ensure_ascii=False, indent=2) + '\n')
        if args.execute:
            if not args.freeze or not args.authorization:
                raise ValueError('specific_execution_authorization_required')
            result = execute_gate(root, args.authorization, args.freeze)
        else:
            result = {
                'status': 'prepared_not_authorized',
                'external_calls': 0,
                'credentials_loaded': False,
                'ready_for_external_execution': False,
                'freeze_sha256': freeze['code_and_inputs_sha256'],
            }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if not args.execute else 1
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(json.dumps({
            'status': 'measurement_refused',
            'external_execution_started': False,
            'credentials_loaded': False,
            'reason': str(error),
        }))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
