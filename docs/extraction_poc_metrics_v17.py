"""Preserve accepted criteria while accounting for invoice and pattern attempts."""

from decimal import Decimal

from extraction_poc_metrics_v12 import assess as previous_assess, criterion, verdict
from extraction_poc_protocol_v17 import account_stages


def assess(rows, documents, attempts, shared_resources, run_sha256):
    report=previous_assess(rows,documents,attempts,shared_resources)
    report.update(version='13.2-metrics-v17',cost_ratio=None)
    cost=criterion('inconclusive',reason='incomplete_or_unbound_stages_or_missing_telemetry')
    try:
        accounting=account_stages(rows,attempts,run_sha256)
        report['stage_accounting']=accounting
        ready=all(report['arms'][arm]['checks']['execution_completed']['status']=='passed'
                  and report['arms'][arm]['clean_resource_scope'] for arm in ['full','adaptive'])
        if ready and shared_resources:
            shared=Decimal(shared_resources['estimated_local_equivalent_usd'])
            raw_local=[Decimal(r['resources']['estimated_local_equivalent_usd']) for r in rows if r['arm'] in ['full','adaptive']]
            if not all(v.is_finite() and v>=0 for v in raw_local):
                raise ValueError('invalid_local_cost')
            local={arm:sum((Decimal(r['resources']['estimated_local_equivalent_usd']) for r in rows if r['arm']==arm),Decimal(0)) for arm in ['full','adaptive']}
            if not all(v.is_finite() and v>=0 for v in [shared,*local.values()]):
                raise ValueError('invalid_local_cost')
            # Include every sent inference, including failed requests and pattern proposals.
            totals={arm:shared/2+local[arm]+Decimal('0.0136')*accounting['counts'][arm]['sent_inferences'] for arm in ['full','adaptive']}
            if totals['full']>0:
                report['cost_ratio']=str(totals['adaptive']/totals['full'])
                cost=verdict(totals['adaptive']<=Decimal('0.80')*totals['full'],equivalent_totals={k:str(v) for k,v in totals.items()})
    except (ValueError,KeyError,TypeError,ArithmeticError) as error:
        report['stage_accounting']={'status':'inconclusive','reason':str(error)[:160]}
    for arm in report['arms']:
        checks=report['arms'][arm]['checks']
        checks['cost']=cost if arm=='adaptive' else criterion('not_applicable')
        report['arms'][arm]['all_checks_passed']=all(v['status'] in ['passed','not_applicable'] for v in checks.values())
    return report
