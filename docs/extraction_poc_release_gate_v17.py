"""Pure release prerequisites; never initializes credentials, ledger writes or HTTP."""

from extraction_poc_corpus import canonical, sha
from extraction_poc_protocol_v17 import capacity
from extraction_poc_runtime import StopRun


def prerequisites(plan, authorization, release, snapshot, phase, evidence=None):
    if authorization is None:
        raise StopRun('specific_v17_authorization_required_before_credentials')
    if (authorization.get('authorized_by')!='user' or not authorization.get('user_message')
            or authorization.get('plan_sha256')!=sha(canonical(plan))
            or authorization.get('approved_caps')!=plan['proposed_caps']
            or authorization.get('free_tier_confirmed') is not True
            or authorization.get('paid_service_authorized') is not False
            or authorization.get('real_documents_authorized') is not False
            or authorization.get('separate_pattern_calls_authorized') is not True
            or authorization.get('single_diagnostic_503_retry_authorized') is not True
            or authorization.get('conditional_comparison_authorized') is not True):
        raise StopRun('specific_v17_authorization_invalid')
    if (plan['proposed_caps']!=capacity(plan['ledger_initial'])['proposed_caps']
            or plan['max_new_requests']!=199 or plan['budget_usd']!={'global':'20.00','api':'15.00','local':'3.00','fees':'2.00'}
            or plan.get('resume_authorized') is not False):
        raise StopRun('protocol_caps_or_budget_changed')
    if (not release or release.get('plan_sha256')!=sha(canonical(plan))
            or release.get('files_sha256')!=plan['candidate_files_sha256']
            or not release['files_sha256']):
        raise StopRun('reviewed_candidate_release_required')
    if phase=='diagnostic':
        if snapshot!=plan['ledger_initial']:
            raise StopRun('initial_ledger_changed_or_authorization_consumed')
    elif phase=='comparison':
        evidence=evidence or {}
        if (evidence.get('diagnostic_passed') is not True or not evidence.get('diagnostic_report_sha256')
                or evidence.get('no_candidate_change_after_diagnostic') is not True
                or snapshot!=release.get('comparison_ledger_initial')
                or not plan['ledger_initial']['attempts']<snapshot['attempts']<=plan['ledger_initial']['attempts']+12):
            raise StopRun('successful_frozen_diagnostic_and_exact_ledger_required')
        review=evidence.get('fresh_reference_review',{})
        if (review.get('reviewed_by')!='user' or review.get('all_fields_reviewed') is not True
                or not review.get('manifest_sha256') or not review.get('reference_sha256')
                or review['manifest_sha256'] in plan['observed_manifest_sha256']
                or review.get('created_after_candidate_freeze') is not True
                or review.get('manifest_sha256')!=release.get('manifest_sha256')
                or review.get('reference_sha256')!=release.get('reference_sha256')):
            raise StopRun('fresh_independent_human_reference_review_required')
        if evidence.get('historical_rows_preserved') is not True or evidence.get('cumulative_local_budget_verified') is not True:
            raise StopRun('history_and_cumulative_local_budget_audit_required')
    else:
        raise StopRun('unknown_protocol_phase')
    return {'status':'prerequisites_validated','phase':phase,'external_execution_enabled':False,
            'reason':'pure_gate_only_real_runner_must_bind_inputs_and_limits_before_http',
            'architecture_approved':False,'task_13_2_complete':False}
