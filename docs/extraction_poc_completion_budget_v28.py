"""Conservative closure-route reservation; never authorizes or calls a provider."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from extraction_poc_prepare_v2 import ledger_snapshot


def route():
    diagnostic={'metadata':1,'counts':16,'generations':16}
    full={'reading':60,'classification':60}
    adaptive={'reading_or_fallback':60,'classification_or_fallback':60,'patterns':6}
    full_gen=sum(full.values());adaptive_gen=sum(adaptive.values())
    comparison={'metadata':1,'full_generations':full_gen,'adaptive_generations':adaptive_gen,
                'fresh_full_counts':full_gen,'fresh_adaptive_counts':adaptive_gen}
    diagnostic_requests=sum(diagnostic.values());comparison_requests=sum(comparison.values())
    new_requests=diagnostic_requests+comparison_requests
    # Count each arm's own count/generation and conservatively round the shared metadata up in both arms.
    after={'global_provider':568+new_requests,
           'integral':301+diagnostic_requests+full_gen*2+1,
           'adaptive':263+adaptive_gen*2+1}
    generations=diagnostic['generations']+full_gen+adaptive_gen
    per_generation=(Decimal(12000)*Decimal('0.30')+Decimal(4000)*Decimal('2.50'))/Decimal(1000000)
    equivalent=generations*per_generation
    return {'version':'13.2-completion-route-v28','baseline':{'global_provider':568,'integral':301,'adaptive':263},
            'diagnostic':diagnostic,'diagnostic_requests':diagnostic_requests,
            'comparison':comparison,'comparison_requests':comparison_requests,'new_requests':new_requests,
            'after':after,'active_caps':{'global_provider':755,'arm':389},
            'proposed_caps_not_approved':{'global_provider':1100,'arm':600},
            'fits_active_caps':after['global_provider']<=755 and max(after['integral'],after['adaptive'])<=389,
            'fits_proposed_caps':after['global_provider']<=1100 and max(after['integral'],after['adaptive'])<=600,
            'equivalent_generation_reservation_new_usd':str(equivalent),
            'equivalent_generation_reservation_cumulative_usd':str(Decimal('4.6648')+equivalent),
            'paid_service_authorized':False,'retry_authorized':False,'external_calls':0,'ready':False,
            'caveats':['This is a conservative route budget, not a frozen final execution packet.',
                       'Final comparison assumes up to 2 generation calls per document per arm and six extra pattern generations.',
                       'Local reuse/early negative rejection may reduce requests; savings cannot fund unplanned calls.',
                       'Counts and metadata are requests even though no generation-price estimate is attributed to them.',
                       'Historical reservations are not repriced; local/fees/account tier require separate audit.',
                       'If the pipeline needs more than this route, stop and repropose; no sample reduction or implicit cap increase.',
                       'No guarantee of criterion satisfaction or architecture approval.']}


def approved_caps(root):
    path=Path(root)/'docs/phase-13.2-completion-cap-authorization-v28.json'
    if not path.is_file():return {'global_provider':755,'arm':389}
    auth=json.loads(path.read_text())
    expected=hashlib.sha256(json.dumps(route(),sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if (auth.get('authorized_by')!='user' or auth.get('user_message')!='Autorizar tetos 1.100/600'
            or auth.get('route_sha256')!=expected or auth.get('approved_caps')!={'global_provider':1100,'arm':600}
            or auth.get('budget_usd')!={'global':'20.00','api':'15.00','local':'3.00','fees':'2.00'}
            or auth.get('free_tier_only') is not True or auth.get('synthetic_only') is not True
            or auth.get('paid_service_authorized') is not False or auth.get('retry_authorized') is not False):
        raise ValueError('closure_cap_authorization_changed')
    return auth['approved_caps']


def assessment(root):
    root=Path(root);ledger=ledger_snapshot(root/'backend/storage/app/private/phase-13.2/usage.sqlite')
    if ledger['attempts']!=568 or ledger['sha256']!='ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58':
        raise ValueError('closure_baseline_changed')
    budget=route();caps=approved_caps(root)
    budget['caps_at_draft']=budget['active_caps'];budget['active_caps']=caps
    budget['fits_active_caps']=budget['after']['global_provider']<=caps['global_provider'] and max(budget['after']['integral'],budget['after']['adaptive'])<=caps['arm']
    if caps['global_provider']==1100:
        budget['original_proposed_caps']=budget.pop('proposed_caps_not_approved')
        budget['cap_authorization_file']='phase-13.2-completion-cap-authorization-v28.json'
    return {'version':'13.2-closure-assessment-v28','ledger':ledger,'route_budget':budget,
            'status':'not_complete','mark_13_2_done':False,'advance_13_3':False,
            'criteria':[
                {'criterion':'551 offline tool tests','status':'passed_offline_not_architecture_evidence','evidence':'phase-13.2-matrix-freeze-candidate-v27.json'},
                {'criterion':'>=99.5% precision, >=29/30 correct accepted, >=80% per stratum','status':'not_measured_for_current_candidate','historical':'Earlier complete comparisons failed; v20 rejected the first Azul invoice.'},
                {'criterion':'12/12 negatives and zero critical error accepted','status':'not_measured_for_current_candidate'},
                {'criterion':'15/18 known cases reused without external call','status':'not_measured_for_current_candidate','historical':'Exploratory v2 had 0/18.'},
                {'criterion':'Financial equality on accepted cases','status':'not_measured_for_current_candidate'},
                {'criterion':'>=50% fewer known calls; total adaptive cost <=80% integral; latency targets','status':'not_measured_or_cost_inconclusive'},
                {'criterion':'Independent reviewed frozen reference and new evaluation','status':'pending'},
                {'criterion':'Protected live adapter and finite release','status':'pending'},
                {'criterion':'Final API/frontend/E2E regression and explicit architecture decision','status':'pending'}],
            'external_calls':0,'credentials_loaded':False,'architecture_approved':False}
