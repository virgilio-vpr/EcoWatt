"""Build an inactive external-validation proposal without credentials or API calls."""

import argparse
import json
from pathlib import Path
import sqlite3

from extraction_poc_corpus import canonical, sha
from extraction_poc_final_compare_v11 import fingerprint
from extraction_poc_live_v2 import history_digest
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_protocol_v17 import capacity
from extraction_poc_release_gate_v17 import prerequisites
from extraction_poc_runtime import StopRun, strict_json


FILES=['extraction_poc_protocol_v17.py','extraction_poc_metrics_v17.py',
       'extraction_poc_release_gate_v17.py','extraction_poc_prepare_protocol_v17.py',
       'test_extraction_poc_protocol_v17.py']


def build(root):
    docs=root/'docs'
    ledger=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    initial=ledger_snapshot(ledger)
    if initial['interrupted'] or initial['paused']:
        raise StopRun('ledger_audit_required')
    if initial!=strict_json((docs/'phase-13.2-structured-offline-v16.json').read_text())['ledger_after']:
        raise StopRun('v16_initial_ledger_changed')
    projected=capacity(initial)
    candidates=fingerprint(root)['files_sha256']
    candidates.update({'docs/'+name:sha((docs/name).read_bytes()) for name in FILES})
    manifest=strict_json((docs/'phase-13.2-final-manifest-v11-r2.json').read_text())
    ids=['v11r2-family-01-case-01','v11r2-family-02-case-01','v11r2-family-01-case-02','v11r2-family-02-case-03']
    documents=[next(row for row in manifest['documents'] if row['id']==identifier) for identifier in ids]
    if any(row['split'] not in ['generation','development'] for row in documents):
        raise StopRun('diagnostic_generation_development_only')
    db=sqlite3.connect(ledger.as_uri()+'?mode=ro&immutable=1',uri=True)
    try: digest=history_digest(db,initial['attempts'])
    finally: db.close()
    if ledger_snapshot(ledger)!=initial:
        raise StopRun('ledger_changed_during_protocol_preparation')
    observed=[p for p in [docs/'phase-13.2-synthetic-manifest.json',docs/'phase-13.2-synthetic-manifest-v2.json',docs/'phase-13.2-final-manifest-v11.json',docs/'phase-13.2-final-manifest-v11-r2.json'] if p.is_file()]
    plan={'version':'13.2-external-protocol-proposal-v17','date':'2026-12-10',
          'status':'inactive_proposal_pending_explicit_cap_approval_and_runtime_binding',
          'external_execution_enabled':False,'external_calls':0,'credentials_loaded':False,
          'ledger_initial':initial,'initial_rows_sha256':digest,
          'current_approved_caps':{'provider':588,'arm':296,'global':600},
          'proposed_caps':projected['proposed_caps'],'max_new_requests':199,
          'projection':projected,'budget_usd':{'global':'20.00','api':'15.00','local':'3.00','fees':'2.00'},
          'cost_convention':{'per_sent_inference_usd':'0.0136','cpu_hour_usd':'0.10','rss_gib_hour_usd':'0.01','adaptive_max_full_ratio':'0.80','real_charge_independently_verified':False},
          'local_budget':{'diagnostic_max_usd':'0.10','comparison_limit':'3.00 minus audited historical local carry minus diagnostic actual local cost','historical_local_carry_verified':False,'missing_telemetry_must_not_be_zeroed':True},
          'diagnostic':{'documents':documents,'order':['metadata_and_four_document_counts','both_complete_invoices_source_php_and_reference_checks','two_pattern_proposals_and_own_generation_replay','two_independent_developments_with_local_reuse_or_guarded_fallback'],
                        'max_requests':12,'shared':5,'adaptive_base_inferences':6,'single_extra_503':1,
                        'full_inferences':0,'required_complete_invoices':2,'required_admitted_patterns':2,'required_exact_local_developments':2,
                        'stop_on_first_invalid_invoice_or_pattern':True,'critical_accepted_errors':0,
                        'financial_equality_required':True,'correct_rejection_is_safe_but_not_diagnostic_success':True,
                        'diagnostic_data_is_observed_not_blind':True},
          'comparison':{'max_requests':187,'shared':61,'full_invoices':60,'adaptive_invoices_or_fallbacks_max':60,'separate_pattern_proposals_max':6,
                        'arms':['current','full','adaptive'],'split_counts':{'generation':6,'development':12,'evaluation':30,'negative':12},
                        'requires_successful_unchanged_diagnostic':True,'requires_new_frozen_corpus':True,'requires_independent_user_reference_review':True,
                        'fresh_patterns_empty_at_start':True,'diagnostic_patterns_not_reused':True,'reference_values_never_passed_into_extractor':True,
                        'final_regression_and_explicit_architecture_decision_required':True},
          'retry_policy':{'phase':'diagnostic','http_status':503,'method':'generateContent','arm':'adaptive','max_extra_for_entire_protocol':1,'wait_seconds':15,'minimum_remaining_attempt_seconds':25,'same_payload_new_reservation':True,'comparison_retry_enabled':False},
          'timeouts':{'document_absolute_seconds':90,'request_seconds':25,'invoice_and_pattern_share_document_deadline':True},
          'token_limits':{'input':12000,'output_including_thoughts':4000,'complete_provider_schema_and_output_unmeasured':True},
          'stop_rules':['No reference/evaluation-driven repair or tuning.','No grammar simplification, model switch, larger tokens or retry after a failed protocol.','Any diagnostic invoice/pattern failure blocks the comparison.','Provider failure beyond the single eligible diagnostic503 stops and consumes authorization.','Any accepted critical candidate error stops; preserve row and raw response.','Budget, changed ledger/source/packet, unknown billing or missing telemetry blocks before the next call.','No resume, repeated pilot, borrowed phase allowance or reset of history.'],
          'resume_authorized':False,'unused_diagnostic_allowance_may_not_expand_comparison':True,
          'paid_service_authorized':False,'real_documents_authorized':False,'production_deployment_authorized':False,
          'candidate_files_sha256':candidates,'observed_manifest_sha256':[sha(p.read_bytes()) for p in observed],
          'required_before_live':['Explicit approval of provider/global755 and attributed arm389, separate pattern inference and one diagnostic503 retry.','Final runner and transactional ledger must bind both phases, frozen files/assets/receipts and deadlines; adapters/gates here remain offline prototypes.','Cumulative historical local accounting must be reconciled before comparison; missing telemetry keeps economic conclusion inconclusive.','Fresh final packet after candidate freeze, all60 fields/IDs/hashes reviewed by user, no blind reuse of observed corpora.'],
          'acceptance_criteria_source':'docs/phase-13.1-assessment.md',
          'acceptance_criteria_source_sha256':sha((docs/'phase-13.1-assessment.md').read_bytes()),
          'approved_cost_decision_sha256':sha((docs/'phase-13.2-final-cost-decision-v11.json').read_bytes()),
          'architecture_approved':False,'task_13_2_complete':False,'task_13_3_started':False}
    return plan


def main():
    parser=argparse.ArgumentParser(description='Proposta v17 offline; nao habilita execucao externa.')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent.parent
    if args.execute:
        # Authorization is intentionally absent; never create an approval or runner here.
        try:prerequisites({},None,None,None,'diagnostic')
        except StopRun as error:
            print(json.dumps({'status':'blocked','reason':str(error),'external_calls':0,'credentials_loaded':False}));return 1
    plan=build(root)
    if args.output:
        with args.output.open('x') as stream:stream.write(json.dumps(plan,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'status':plan['status'],'proposed_caps':plan['proposed_caps'],'external_calls':0,'credentials_loaded':False}))
    return 0


if __name__=='__main__':raise SystemExit(main())
