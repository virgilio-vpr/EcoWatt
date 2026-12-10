"""Pure offline protocol accounting for separately admitted invoices and patterns."""

from decimal import Decimal
import copy
import time
import re

from extraction_poc_runtime import StopRun
from extraction_poc_corpus import canonical, sha
from extraction_poc_structured_v16 import request_payload, pattern_payload

VERSION = '13.2-protocol-v17'
OPERATION = re.compile(r'protocol-v17:([a-f0-9]{64}):(diagnostic|comparison):(full|adaptive):([a-z0-9-]+):(invoice|pattern):([a-f0-9]{64})(:retry503)?')


def capacity(initial):
    """One finite diagnostic and one conditional comparison; no active caps changed."""
    if initial['attempts'] != sum(initial['by_arm'].values()):
        raise ValueError('initial_accounting_invalid')
    shared = initial['by_arm']['shared_context'] + 66
    full = initial['by_arm']['full'] + 60 + (shared+1)//2
    adaptive = initial['by_arm']['adaptive'] + 73 + (shared+1)//2
    reserved = Decimal(initial['reserved_cost_equivalent_usd']) + Decimal('0.0136')*133
    if not reserved.is_finite() or reserved < 0:
        raise ValueError('initial_reservation_invalid')
    return {'new_requests': 199, 'cumulative_requests': initial['attempts']+199,
            'new_shared': 66, 'new_full': 60, 'new_adaptive': 73,
            'full_attributed': full, 'adaptive_attributed': adaptive,
            'proposed_caps': {'provider': initial['attempts']+199, 'global': initial['attempts']+199,
                              'arm': max(full, adaptive)},
            'incremental_api_equivalent_usd': '1.8088', 'cumulative_api_equivalent_usd': str(reserved),
            'cumulative_with_local_and_fees_reserves_usd': str(reserved+Decimal('3.00')+Decimal('2.00')),
            'api_budget_fits': reserved <= Decimal('15.00'),
            'global_money_budget_fits': reserved+Decimal('5.00') <= Decimal('20.00')}


def account_stages(rows, attempts, run_sha256, scope='comparison'):
    """Bind each new inference reservation exactly once to its document/stage."""
    if not re.fullmatch('[a-f0-9]{64}', run_sha256) or scope not in ['diagnostic','comparison']:
        raise ValueError('invalid_accounting_scope')
    expected = {(r['arm'],r['document_id']):r for r in rows if r['arm'] in ['full','adaptive']}
    if len(expected) != sum(r['arm'] in ['full','adaptive'] for r in rows):
        raise ValueError('duplicate_document_route')
    indexed, grouped, identifiers, operations, common = {}, {}, set(), set(), []
    for attempt in attempts:
        identifier = attempt['id']
        if type(identifier) is not int or identifier <= 0 or identifier in identifiers:
            raise ValueError('duplicate_or_invalid_reservation_id')
        identifiers.add(identifier)
        result = attempt.get('result')
        if not isinstance(result,dict):
            raise ValueError('unresolved_reservation')
        if ('external_request_sent' in result and type(result['external_request_sent']) is not bool
                or result.get('status')=='generated' and result.get('external_request_sent') is False):
            raise ValueError('invalid_external_send_evidence')
        if attempt['operation'] in operations:
            raise ValueError('duplicate_operation')
        operations.add(attempt['operation'])
        if attempt['method'] != 'generateContent':
            parts=attempt['operation'].split(':')
            if (len(parts)!=7 or parts[:4]!=['protocol-v17',run_sha256,scope,'shared_context']
                    or not re.fullmatch('[a-f0-9]{64}',parts[6]) or attempt['arm']!='shared_context'):
                raise ValueError('foreign_shared_operation')
            _,_,_,_,document,stage,_=parts
            if (attempt['method']=='models.get' and document=='model' and stage=='metadata'
                    and result.get('status')=='available'):
                common.append(('metadata',document))
            elif (attempt['method']=='countTokens' and stage=='count' and document in {key[1] for key in expected}
                  and result.get('status')=='counted' and type(result.get('document_tokens')) is int and result['document_tokens']>=0):
                common.append(('count',document))
            else:
                raise ValueError('unexpected_or_failed_shared_operation')
            continue
        matched = OPERATION.fullmatch(attempt['operation'])
        if not matched:
            raise ValueError('unbound_inference_operation')
        run, phase, arm, document, stage, digest, retry = matched.groups()
        key = (arm,document)
        if run != run_sha256 or phase != scope or attempt['arm'] != arm or key not in expected:
            raise ValueError('foreign_or_orphan_inference')
        row = expected[key]
        if stage == 'pattern' and (arm != 'adaptive' or row['split'] != 'generation' or row.get('accepted') is not True):
            raise ValueError('pattern_without_admitted_generation_invoice')
        indexed[identifier] = attempt
        grouped.setdefault((arm,document,stage),[]).append((attempt,digest,bool(retry)))
    claimed = set()
    counts = {arm:{'invoice':0,'pattern':0,'reserved_inferences':0,'sent_inferences':0} for arm in ['full','adaptive']}
    retry_count = 0
    for (arm,document,stage), values in grouped.items():
        values.sort(key=lambda value:value[0]['id'])
        if not (len(values)==1 and not values[0][2] or
                scope=='diagnostic' and len(values)==2 and not values[0][2] and values[1][2]
                and values[0][1]==values[1][1] and values[0][0]['result'].get('http_status')==503
                and values[0][0]['result'].get('status')=='http_error'
                and values[1][0]['created']-values[0][0]['created']>=15):
            raise ValueError('duplicate_stage_or_ineligible_retry')
        retry_count += len(values)-1
        row = expected[(arm,document)]
        generation = row['result'].get('generation',{})
        receipt = generation if stage=='invoice' else generation.get('pattern_generation',{})
        ids = receipt.get('attempt_ids')
        if (not isinstance(ids,list) or any(type(i) is not int for i in ids)
                or ids != [v[0]['id'] for v in values] or any(i in claimed for i in ids)):
            raise ValueError('missing_or_conflicting_stage_receipt')
        claimed.update(ids)
        for attempt,_,_ in values:
            counts[arm][stage] += 1
            counts[arm]['reserved_inferences'] += 1
            counts[arm]['sent_inferences'] += attempt['result'].get('external_request_sent') is not False
    if retry_count > 1:
        raise ValueError('diagnostic_retry_allowance_exhausted')
    for (arm,document),row in expected.items():
        result=row['result'];generation=result.get('generation',{})
        invoices=grouped.get((arm,document,'invoice'),[])
        if bool(invoices) != (result.get('llm_used') is True):
            raise ValueError('document_call_flag_conflicts_with_ledger')
        for receipt in [generation,generation.get('pattern_generation',{})]:
            if receipt.get('attempt_ids') and any(i not in claimed for i in receipt['attempt_ids']):
                raise ValueError('receipt_without_reservation')
        if (generation.get('pattern_status')=='experimental_guarded_roundtrip_verified'
                and (arm,document,'pattern') not in grouped):
            raise ValueError('admitted_pattern_without_call')
    if scope=='comparison' and len(expected)==120:
        required={('metadata','model')}|{('count',doc) for _,doc in expected}
        if len(common)!=61 or set(common)!=required:
            raise ValueError('incomplete_shared_preparation')
    for (arm,document,stage),values in grouped.items():
        if stage=='pattern':
            invoices=grouped.get((arm,document,'invoice'),[])
            if (not invoices or max(v[0]['id'] for v in invoices)>=min(v[0]['id'] for v in values)
                    or invoices[-1][0]['result'].get('status')!='generated'):
                raise ValueError('pattern_precedes_successful_invoice')
    return {'status':'verified','shared_reservations':len(common),'counts':counts,'inference_ids':sorted(indexed),'retry_count':retry_count}


class StagedClient:
    """Injected transport adapter; no credentials, network opener or live CLI."""
    def __init__(self, call, counted_documents):
        self.call, self.counted_documents = call, counted_documents
        self.deadline = None
        self.journal = []

    def _generate(self, case, part, arm, purpose, pattern):
        if arm not in ['full','adaptive'] or pattern and (arm!='adaptive' or case['split']!='generation'):
            raise StopRun('pattern_generation_scope_required')
        if case['split'] not in ['generation','development']:
            raise StopRun('offline_adapter_generation_development_only')
        counted=self.counted_documents.get(case['asset_sha256'],{})
        if counted.get('status')!='counted' or counted.get('part_sha256')!=sha(canonical(part)):
            raise StopRun('fresh_bound_document_count_required')
        try:
            payload,upper=(pattern_payload if pattern else request_payload)(part,counted['document_tokens'])
        except (KeyError,TypeError,ValueError):
            raise StopRun('stage_input_envelope_exceeded')
        if self.deadline is not None and time.monotonic()>=self.deadline:
            raise StopRun('stage_document_deadline')
        owner=getattr(self.call,'__self__',None)
        if owner is not None and hasattr(owner,'deadline'):
            owner.deadline=self.deadline
        response=self.call(purpose+':'+sha(canonical(payload)),arm,'generateContent',payload)
        self.journal.append(copy.deepcopy(response))
        if self.deadline is not None and time.monotonic()>self.deadline:
            raise StopRun('stage_document_deadline')
        usage=response.get('usage',{})
        ids=response.get('attempt_ids')
        if (not isinstance(ids,list) or not ids or any(type(i) is not int or i<=0 for i in ids) or len(set(ids))!=len(ids)):
            raise StopRun('persistent_stage_receipt_required')
        if response.get('status')!='generated' or response.get('finish_reason')!='STOP':
            raise StopRun('stage_provider_completion_failed')
        if not all(type(usage.get(k)) is int and usage[k]>=0 for k in ['promptTokenCount','candidatesTokenCount']):
            raise StopRun('stage_usage_unavailable')
        thoughts=usage.get('thoughtsTokenCount',0)
        if type(thoughts) is not int or thoughts<0 or usage['promptTokenCount']>12000 or usage['candidatesTokenCount']+thoughts>4000:
            raise StopRun('stage_returned_token_envelope_exceeded')
        return {**response,'input_upper_bound':upper,'stage':'pattern' if pattern else 'invoice'}

    def generate_candidate(self, case, part, pattern, arm, purpose):
        if pattern:
            raise StopRun('joint_invoice_pattern_not_allowed')
        return self._generate(case,part,arm,purpose,False)

    def generate_pattern(self, case, part, arm, purpose):
        return self._generate(case,part,arm,purpose,True)
