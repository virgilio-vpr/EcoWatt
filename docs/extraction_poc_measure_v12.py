"""Measure extraction before any reference access, then score with the old protocol."""

import copy
import time

from extraction_poc_resources_v2 import ResourceInterval
from extraction_poc_metrics_v2 import score_observation
from extraction_poc_contract import validate_extraction
from extraction_poc_patterns import resolve_idle
from extraction_poc_compare import score
from extraction_poc_runtime import StopRun
from extraction_poc_document_cache_v11 import DocumentSources
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot


def measured(experiment, case, arm, reference):
    if not experiment.allow_case(case):
        raise StopRun('generation_development_only')
    if arm not in ['full', 'adaptive']:
        raise ValueError('candidate_arm_required')
    transport = experiment.bridge
    delegate = transport.delegate
    delegate.calls.clear()
    delegate.observations.clear()
    transport.cache.clear()
    experiment.raw_observation = None
    experiment.bridge = DocumentSources(transport)
    delegate.deadline = time.monotonic() + 90
    experiment.client.deadline = delegate.deadline
    resources = ResourceInterval()
    started = time.perf_counter()
    fatal = None
    try:
        result = experiment.generate(case, arm) if arm == 'full' else experiment.adaptive(case)
    except StopRun as error:
        fatal = str(error)
        result = {'status': 'rejected', 'reason': fatal, 'llm_used': True}
    finally:
        usage = resources.stop()
        wall_ms = round((time.perf_counter() - started) * 1000, 3)
        experiment.bridge = transport
        delegate.deadline = None
        experiment.client.deadline = None
    if wall_ms > 90000:
        fatal = 'document_absolute_deadline'
        result = {'status': 'rejected', 'reason': fatal, 'llm_used': result.get('llm_used', False)}
    # The reference argument has not been inspected before stopping all counters.
    raw = copy.deepcopy(experiment.raw_observation)
    if raw is None and result.get('llm_used') is False:
        raw = {'status': result.get('status'), 'invoice': result.get('invoice')}
    observed = raw.get('invoice') if isinstance(raw, dict) else None
    normalization = 'raw_partial_response'
    try:
        shaped = validate_extraction(raw, case['split'] == 'generation' and arm == 'adaptive')
        if shaped is not None:
            observed = resolve_idle(shaped)
            normalization = 'schema_and_response_only_idle_resolution'
    except (ValueError, TypeError, KeyError, ArithmeticError):
        pass
    before = score_observation(reference['invoice'], observed)
    post = score_observation(reference['invoice'], result.get('invoice'))
    scoring = score(case, result, reference)
    financial = None
    if result.get('status') == 'extracted':
        value = transport.call('financial', invoice=result['invoice'], reference=reference['invoice'])
        equal = (value.get('status') == 'calculated'
                 and normalized_snapshot(value['reference'], reference['invoice'])
                 == normalized_snapshot(value['observed'], result['invoice']))
        financial = {'status': value['status'], 'all_outputs_equal_by_identity': equal}
    return {'document_id': case['id'], 'arm': arm,
            **{key: case[key] for key in ['split', 'format', 'modality', 'condition']},
            'result': result, 'fatal_stop': fatal, 'scoring': scoring,
            'accepted': result.get('status') == 'extracted', 'prevalidation': before,
            'postvalidation': post, 'normalization': normalization, 'financial': financial,
            'wall_ms': wall_ms, 'resources': {**usage, 'reference_alignment_excluded': True,
                                            'financial_oracle_excluded': True}}
