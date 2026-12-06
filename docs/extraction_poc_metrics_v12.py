"""Conservative acceptance reporting: empty/partial samples never count as approval."""

from collections import Counter
from decimal import Decimal

from extraction_poc_metrics_v2 import aggregate, distribution


ARMS = ('current', 'full', 'adaptive')


def criterion(status, **evidence):
    return {'status': status, **evidence}


def verdict(value, **evidence):
    return criterion('passed' if value else 'failed', **evidence)


def assess(rows, documents, attempts, shared_resources=None):
    expected = {row['id']: row for row in documents}
    if len(expected) != 60 or Counter(row['split'] for row in documents) != {
            'generation': 6, 'development': 12, 'evaluation': 30, 'negative': 12}:
        raise ValueError('comparison_manifest_shape_invalid')
    seen = set()
    for row in rows:
        identity = row['arm'], row['document_id']
        if row['arm'] not in ARMS or identity in seen or row['document_id'] not in expected:
            raise ValueError('duplicate_or_unknown_comparison_row')
        seen.add(identity)
        source = expected[row['document_id']]
        if any(row[key] != source[key] for key in ['split', 'format', 'modality', 'condition']):
            raise ValueError('comparison_row_metadata_changed')
    metrics = aggregate(rows)
    report = {'version': '13.2-metrics-v12', 'architecture_approved': False,
              'task_13_2_complete': False, 'arms': {}, 'cost_ratio': None}
    for arm in ARMS:
        selected = [row for row in rows if row['arm'] == arm]
        evaluation = [row for row in selected if row['split'] == 'evaluation']
        negative = [row for row in selected if row['split'] == 'negative']
        complete = len(selected) == 60
        checks = {'complete': verdict(complete, n=len(selected), expected=60),
                  'execution_completed': verdict(complete and not any(row.get('fatal_stop') for row in selected))}
        checks['critical_errors'] = (verdict(not any(row['scoring']['critical_silent_error'] for row in selected))
                                     if complete else criterion('not_measured', n=len(selected)))
        accepted = [row for row in selected if row['accepted']]
        checks['financial'] = (verdict(bool(accepted) and all(row.get('financial') and row['financial'].get('all_outputs_equal_by_identity') is True for row in accepted))
                               if complete else criterion('not_measured', accepted=len(accepted)))
        if len(evaluation) == 30:
            strata = metrics[arm]
            checks['coverage'] = verdict(strata['all']['accepted_exact'] >= 29 and all(
                Decimal(value['accepted_exact']) / value['documents'] >= Decimal('0.80')
                for key, value in strata.items() if key.startswith(('format/', 'modality/'))),
                exact=strata['all']['accepted_exact'], expected=30)
            checks['precision'] = verdict(all(value['prevalidation_by_field'] and all(
                count['expected'] > 0 and Decimal(count['exact']) / count['expected'] >= Decimal('0.995')
                for count in value['prevalidation_by_field'].values()) for value in strata.values()))
        else:
            checks['coverage'] = checks['precision'] = criterion('not_measured', n=len(evaluation), expected=30)
        checks['negatives'] = (verdict(not any(row['accepted'] for row in negative), n=12)
                               if len(negative) == 12 else criterion('not_measured', n=len(negative), expected=12))
        clean = bool(selected) and all(row.get('resources', {}).get('reference_alignment_excluded') is True
                                       and row.get('resources', {}).get('financial_oracle_excluded') is True for row in selected)
        timing = {}
        for group, values, limit in [
            ('native_known', [r['wall_ms'] for r in evaluation if r['condition'] == 'known_layout' and r['format'] == 'native_pdf' and r['result'].get('llm_used') is False], 2000),
            ('ocr_known', [r['wall_ms'] for r in evaluation if r['condition'] == 'known_layout' and r['format'] != 'native_pdf' and r['result'].get('llm_used') is False], 45000),
            ('llm', [r['wall_ms'] for r in evaluation if r['result'].get('llm_used') is True], 60000)]:
            stats = distribution(values)
            timing[group] = (verdict(stats['p95_nearest_rank'] <= limit, **stats) if values and clean and len(evaluation) == 30
                             else criterion('not_measured', **stats))
        checks['time'] = (verdict(all(r['wall_ms'] <= 90000 for r in selected) and
                                  all(v['status'] in ['passed', 'not_measured'] for v in timing.values()) and
                                  any(v['status'] == 'passed' for v in timing.values()))
                          if complete and clean else criterion('inconclusive', reason='incomplete_or_reference_alignment_in_interval'))
        known = [row for row in evaluation if row['condition'] == 'known_layout']
        checks['reuse'] = criterion('not_applicable')
        checks['call_reduction'] = criterion('not_applicable')
        if arm == 'adaptive':
            checks['reuse'] = checks['call_reduction'] = criterion('not_measured', n=len(known), expected=18)
            if len(known) == 18:
                reused = sum(row['postvalidation']['exact_match'] and row['result'].get('llm_used') is False for row in known)
                checks['reuse'] = verdict(reused >= 15, exact_without_llm=reused, expected=18)
                common = Decimal(9) + Decimal('0.15')
                actual = Decimal(sum(row['result'].get('llm_used') is True for row in known)) + common
                reduction = Decimal(1) - actual / (Decimal(18) + common)
                checks['call_reduction'] = verdict(reduction >= Decimal('0.50'), reduction=str(reduction))
        report['arms'][arm] = {'checks': checks, 'timing': timing, 'clean_resource_scope': clean,
                               'all_checks_passed': False}
    complete_candidates = all(report['arms'][arm]['checks']['execution_completed']['status'] == 'passed' for arm in ['full', 'adaptive'])
    resource_ok = bool(shared_resources) and all(report['arms'][arm]['clean_resource_scope'] for arm in ['full', 'adaptive'])
    unresolved = any(row.get('result') is None for row in attempts)
    inference = {arm: sum(row['method'] == 'generateContent' and row['arm'] == arm and (row.get('result') or {}).get('external_request_sent') is not False
                          for row in attempts) for arm in ['full', 'adaptive']}
    # Every measured LLM document must have a corresponding persistent reservation.
    accounting_ok = not unresolved and all(inference[arm] == sum(row['arm'] == arm and row['result'].get('llm_used') is True for row in rows)
                                           for arm in ['full', 'adaptive'])
    cost = criterion('inconclusive', reason='incomplete_or_missing_clean_telemetry_or_accounting')
    if complete_candidates and resource_ok and accounting_ok:
        try:
            shared = Decimal(shared_resources['estimated_local_equivalent_usd']) / 2
            totals = {arm: shared + Decimal('0.0136') * inference[arm] + sum(
                (Decimal(row['resources']['estimated_local_equivalent_usd']) for row in rows if row['arm'] == arm), Decimal(0))
                for arm in ['full', 'adaptive']}
            if all(value.is_finite() and value >= 0 for value in totals.values()) and totals['full'] > 0:
                report['cost_ratio'] = str(totals['adaptive'] / totals['full'])
                cost = verdict(totals['adaptive'] <= Decimal('0.80') * totals['full'], equivalent_totals={k: str(v) for k, v in totals.items()})
        except (KeyError, ValueError, ArithmeticError):
            pass
    for arm in ARMS:
        report['arms'][arm]['checks']['cost'] = cost if arm == 'adaptive' else criterion('not_applicable')
        report['arms'][arm]['all_checks_passed'] = all(value['status'] in ['passed', 'not_applicable'] for value in report['arms'][arm]['checks'].values())
    return report
