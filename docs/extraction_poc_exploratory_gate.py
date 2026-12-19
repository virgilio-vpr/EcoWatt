#!/usr/bin/env python3
"""Validate the bounded exploratory review amendment without enabling external work."""

import argparse
import json
from pathlib import Path

from extraction_poc_corpus import sha
from extraction_poc_prepare_v2 import PreparedCorpus, ledger_snapshot
from extraction_poc_runtime import MAX_ARM, MAX_REQUESTS, StopRun, strict_json

PROTOCOL = 'phase-13.2-exploratory-protocol-v2.json'
REVIEW = 'phase-13.2-technical-review-v2.json'


def readiness(root, assets, ledger):
    root = Path(root)
    data = PreparedCorpus(root, assets)
    protocol = strict_json((root/'docs'/PROTOCOL).read_text())
    review = strict_json((root/'docs'/REVIEW).read_text())
    if (protocol.get('version') != '13.2-exploratory-protocol-v2'
            or protocol.get('authorized_by') != 'user'
            or protocol.get('scope') != 'exploratory_synthetic_comparison_only'
            or protocol.get('author_agent_review_allowed') is not True
            or protocol.get('files_sha256') != data.review_hashes
            or protocol.get('blind_evaluation_claim_allowed') is not False
            or protocol.get('architecture_approved') is not False
            or protocol.get('advance_to_13_3_authorized') is not False
            or protocol.get('budget_increase_approved') is not False
            or protocol.get('external_round_authorized') is not False
            or protocol.get('active_limits') != {'provider':MAX_REQUESTS,'arm':MAX_ARM}):
        raise ValueError('bounded_exploratory_protocol_required')
    records = review.get('documents', [])
    if (review.get('version') != '13.2-author-technical-review-v2'
            or review.get('scope') != 'exploratory_only'
            or review.get('files_sha256') != data.review_hashes
            or review.get('reference_ready_for_exploratory_use') is not True
            or review.get('reviewer_independent') is not False
            or review.get('human_reviewed') is not False
            or review.get('independent_reference_approval') is not False
            or review.get('blind_evaluation_claim_allowed') is not False
            or review.get('architecture_approved') is not False
            or review.get('external_calls') != 0
            or review.get('comparative_extractions_executed') != 0
            or review.get('corrections_required_for_exploratory_use') != []
            or len(records) != 60 or {row['id'] for row in records} != set(data.documents)):
        raise ValueError('complete_author_review_bound_to_sample_required')
    for row in records:
        source = data.documents[row['id']]
        if (row.get('visual_inspection_completed') is not True
                or row.get('human_reviewed') is not False
                or row.get('asset_sha256') != source['asset_sha256']
                or row.get('reference_sha256') != source['reference_sha256']):
            raise ValueError('review_document_changed_or_missing')
        if source['split'] == 'negative':
            if row.get('expected_rejection_supported_visually') is not True:
                raise ValueError('negative_review_missing')
        else:
            reference=data.references[row['id']]['invoice']
            observed={'total_paid':row.get('visual_total_paid'),'consumer_unit':row.get('visual_consumer_unit'),
                      'reference_month':row.get('visual_reference_month'),'tariff_modality':row.get('visual_modality'),
                      'subgroup':row.get('visual_subgroup')}
            if (row.get('visual_header_and_total_match') is not True
                    or row.get('critical_labels_and_absence_reviewed') is not True
                    or any(reference[key]!=value for key,value in observed.items())):
                raise ValueError('positive_review_missing_or_visual_values_differ')
    book = ledger_snapshot(ledger)
    shared = book['by_arm'].get('shared_context',0)
    attributed = {arm:book['by_arm'].get(arm,0)+60+(shared+61)//2 for arm in ['full','adaptive']}
    blockers = ['external_round_authorization_pending','provider_model_quota_preflight_pending',
                'exploratory_executor_release_and_final_freeze_pending']
    if book['attempts']+180 > MAX_REQUESTS or any(value>MAX_ARM for value in attributed.values()):
        blockers.insert(0,'full_round_exceeds_active_200_100_limits')
    if book['paused'] or book['interrupted']:
        blockers.append('ledger_audit_required')
    return {'status':'exploratory_reference_review_complete_external_execution_blocked',
            'reference_ready_for_exploratory_use':True,'independent_reference_approval':False,
            'human_reviewed':False,'blind_evaluation_claim_allowed':False,'architecture_approved':False,
            'task_13_2_complete':False,'measurement_enabled':False,'external_calls':0,'credentials_loaded':False,
            'active_limits':{'provider':MAX_REQUESTS,'arm':MAX_ARM},'ledger':book,
            'next_round_max_requests':180,'projected_provider_attempts':book['attempts']+180,
            'projected_attributed_by_arm':attributed,'blockers':blockers,
            'files_sha256':{name:sha((root/'docs'/name).read_bytes()) for name in [PROTOCOL,REVIEW]}}


def main():
    parser=argparse.ArgumentParser(description='Conferência da revisão exploratória; nenhuma execução externa.')
    parser.add_argument('--corpus',type=Path,default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    args=parser.parse_args()
    root=Path(__file__).resolve().parent.parent
    try:
        print(json.dumps(readiness(root,args.corpus,root/'backend/storage/app/private/phase-13.2/usage.sqlite'),ensure_ascii=False,indent=2))
        return 0
    except (ValueError,OSError,KeyError,StopRun):
        print(json.dumps({'status':'exploratory_review_refused','external_calls':0,'measurement_enabled':False}))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
