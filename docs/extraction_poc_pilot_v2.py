#!/usr/bin/env python3
"""Prepare a bounded development pilot offline; never initialize an API client."""

import argparse
from decimal import Decimal
import json
from pathlib import Path

from extraction_poc_corpus import canonical, sha
from extraction_poc_prepare_v2 import code_freeze, ledger_snapshot
from extraction_poc_runtime import StopRun, strict_json

SELECTED = tuple(f'v2-family-{family:02}-case-{index:02}' for family in (1, 4) for index in (1, 2, 3))
LIMITS = {'provider': 400, 'arm': 200, 'global_requests': 600, 'pilot_requests': 15}


def projection(book):
    if book['paused'] or book['interrupted']:
        raise StopRun('ledger_requires_audit')
    shared = book['by_arm'].get('shared_context', 0) + 7
    attributed = {arm: book['by_arm'].get(arm, 0) + added + (shared + 1) // 2
                  for arm, added in [('full', 2), ('adaptive', 6)]}
    provider = book['attempts'] + 15
    reserved = Decimal(book['reserved_cost_equivalent_usd']) + Decimal('0.0136') * 8
    if (provider > LIMITS['provider'] or provider > LIMITS['global_requests']
            or shared > LIMITS['arm'] or any(count > LIMITS['arm'] for count in attributed.values())
            or reserved > Decimal('15.00')):
        raise StopRun('pilot_exceeds_existing_envelope')
    return {'provider': provider, 'attributed_by_arm': attributed,
            'shared_context': shared, 'reserved_cost_equivalent_usd': str(reserved)}


def select_documents(manifest, references, assets):
    rows = manifest['documents']
    if len({row['id'] for row in rows}) != len(rows):
        raise StopRun('duplicate_document_id')
    indexed = {row['id']: row for row in rows}
    selected = []
    assets = Path(assets).resolve(strict=True)
    for identifier in SELECTED:
        row = indexed[identifier]
        index = int(identifier[-2:])
        expected = 'generation' if index == 1 else 'development'
        expected_format = {1: 'native_pdf', 2: 'scanned_pdf', 3: 'hybrid_pdf'}[index]
        expected_mode = 'blue' if 'family-01-' in identifier else 'green'
        if (row['split'] != expected or row['format'] != expected_format
                or row['modality'] != expected_mode or row['expected_status'] != 'accept'):
            raise StopRun('pilot_generation_development_only')
        path = (assets / row['asset']).resolve(strict=True)
        if not path.is_relative_to(assets) or sha(path.read_bytes()) != row['asset_sha256']:
            raise StopRun('pilot_asset_changed')
        reference = references[identifier]
        if sha(canonical(reference)) != row['reference_sha256']:
            raise StopRun('pilot_reference_changed')
        selected.append(dict(row))
    return selected


def prepare(root, assets):
    root = Path(root)
    docs = root / 'docs'
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = ledger_snapshot(ledger)
    freeze = code_freeze(root)
    if strict_json((docs / 'phase-13.2-correction-freeze-v2.json').read_text()) != freeze:
        raise StopRun('corrected_candidate_changed')
    manifest = strict_json((docs / 'phase-13.2-synthetic-manifest-v2.json').read_text())
    references = strict_json((docs / 'phase-13.2-synthetic-reference-v2.json').read_text())
    selected = select_documents(manifest, references, assets)
    projected = projection(before)
    if before != ledger_snapshot(ledger):
        raise StopRun('ledger_changed_during_preparation')
    return {
        'version': '13.2-correction-development-pilot-v1',
        'status': 'offline_proposal_awaiting_pilot_authorization',
        'external_execution_enabled': False, 'external_calls': 0, 'credentials_loaded': False,
        'scope': 'synthetic_generation_development_diagnostic_only',
        'reference_review': 'existing_agent_technical_review_only_not_independent',
        'blind_evaluation_claim_allowed': False, 'architecture_approved': False,
        'task_13_2_complete': False, 'documents': selected,
        'selection_policy': 'first generation and two development cases of first Azul and first Verde family; no selection by model success',
        'coverage_limits': ['A4 only; two of six synthetic families',
                            'Observed development sample; no generalization or blind evaluation claim',
                            'No evaluation or negative extraction; no evidence of safe negative rejection'],
        'corrected_candidate_sha256': freeze['code_and_inputs_sha256'],
        'additional_code_sha256': {name: sha((docs / name).read_bytes()) for name in
                                   ['extraction_poc_pilot_v2.py', 'extraction_poc_live_schema_v2.py']},
        'ledger_before': before, 'projected_worst_case': projected,
        'proposed_limits': LIMITS, 'new_authorization_recorded': False,
        'request_schedule': [
            {'stage': 'model_metadata_preflight', 'arm': 'shared_context', 'max_requests': 1},
            {'stage': 'fresh_document_token_counts', 'arm': 'shared_context', 'max_requests': 6},
            {'stage': 'full_extraction_on_two_generation_documents', 'arm': 'full', 'max_requests': 2},
            {'stage': 'extraction_and_pattern_on_two_generation_documents', 'arm': 'adaptive', 'max_requests': 2},
            {'stage': 'development_fallback_extraction_if_local_reuse_fails', 'arm': 'adaptive', 'max_requests': 4}],
        'execution_order': ['Fresh isolated runtime and empty pattern library; preserve the original ledger and frozen results.',
                            'Check authorization hashes and reserve the complete 15-request pilot against the current ledger before credentials.',
                            'One fresh metadata preflight, then six fresh document counts; use a pilot-specific operation namespace.',
                            'Two full extractions and two joint invoice/pattern generations with corrected prompt and r3 wire schema.',
                            'Strict local validation and real PHP replay of each pattern on its own generation document before admission.',
                            'Try admitted patterns on the four development documents using native text then local OCR.',
                            'At most one extraction-only fallback per development document; no pattern generation from development.',
                            'Record exact fields, warnings, pattern admission, LLM use, financial outputs, resources, tokens and all failures.'],
        'success_criteria': {'full_generation_exact': '2/2', 'adaptive_generation_exact': '2/2',
                             'generation_patterns_functionally_admitted': '2/2',
                             'development_exact_with_admitted_patterns_and_no_llm': '4/4',
                             'financial_values_factors_and_warnings_equal_by_item_identity': 'all accepted documents',
                             'critical_silent_errors': 0,
                             'fallback_counts_as_successful_pattern_reuse': False},
        'decision_rules': ['Any accepted wrong critical field: stop and diagnose.',
                           'Transport failure or quota interruption: inconclusive; do not retry automatically.',
                           'Valid extraction but rejected pattern or failed reuse: correction not established; diagnose using development only.',
                           'All criteria met: prepare a new independent evaluation; pilot alone never closes 13.2.'],
        'stop_conditions': ['15 total new requests or any cumulative limit reached',
                            'HTTP 400/401/403/404/429, quota, input bound, interrupted or paused ledger',
                            'Unavailable model, unknown paid tier, changed code/input/authorization',
                            'No hidden retries, schema changes, paid fallback or automatic continuation into a full comparison'],
        'input_token_limit': 12000, 'output_token_limit': 4000,
        'wire_schema_policy': 'existing_r3_array_bounds_advisory_on_wire_strict_locally',
        'budget': {'global_usd_unchanged': '20.00', 'api_reserve_usd_unchanged': '15.00',
                   'additional_protocol_equivalent_max_usd': '0.1088',
                   'protocol_reservation_is_not_current_price_or_observed_billing': True,
                   'tier': 'Gemini Free Tier only, explicit confirmation required',
                   'paid_service_authorized': False, 'real_documents_authorized': False},
        'blocking_requirements': ['Explicit authorization for this specific 15-request diagnostic pilot and Free Tier confirmation.',
                                  'A separate bounded runner must enforce this plan and authorization before live execution.']}


def main():
    parser = argparse.ArgumentParser(description='Preparar piloto offline de seis documentos; sem acesso à API.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        report = prepare(Path(__file__).resolve().parent.parent, args.corpus)
        if args.output:
            with args.output.open('x') as stream:
                stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, StopRun):
        print(json.dumps({'status': 'pilot_preparation_refused', 'external_calls': 0,
                          'credentials_loaded': False, 'external_execution_enabled': False}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
