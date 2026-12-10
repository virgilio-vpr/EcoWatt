import copy
import time
from decimal import Decimal
import unittest

from extraction_poc_corpus import canonical, sha
from extraction_poc_protocol_v17 import capacity, account_stages, StagedClient
from extraction_poc_metrics_v17 import assess
from extraction_poc_runtime import StopRun
import test_extraction_poc_v12 as fixtures

RUN='a'*64
DIGEST='b'*64


def bind(rows):
    shared_docs=sorted({r['document_id'] for r in rows})
    attempts=[{'id':1,'arm':'shared_context','method':'models.get','operation':f'protocol-v17:{RUN}:comparison:shared_context:model:metadata:{DIGEST}','result':{'status':'available'}}]
    attempts += [{'id':i+2,'arm':'shared_context','method':'countTokens','operation':f'protocol-v17:{RUN}:comparison:shared_context:{doc}:count:{DIGEST}','result':{'status':'counted','document_tokens':560}} for i,doc in enumerate(shared_docs)]
    for row in rows:
        if not row['result']['llm_used']:continue
        stages=['invoice']+(['pattern'] if row['arm']=='adaptive' and row['split']=='generation' else [])
        generation={};row['result']['generation']=generation
        for stage in stages:
            identifier=len(attempts)+1
            attempts.append({'id':identifier,'operation':f'protocol-v17:{RUN}:comparison:{row["arm"]}:{row["document_id"]}:{stage}:{DIGEST}',
                             'arm':row['arm'],'method':'generateContent','result':{'status':'generated'}})
            receipt={'attempt_ids':[identifier]}
            if stage=='invoice':generation.update(receipt)
            else:generation['pattern_generation']=receipt;generation['pattern_status']='experimental_guarded_roundtrip_verified'
    return attempts


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        helper=fixtures.ReportingTest();helper.setUp();self.documents=helper.documents
        self.rows=helper.rows('full')+helper.rows('adaptive');self.attempts=bind(self.rows)
        self.shared={'estimated_local_equivalent_usd':'0.00001'}

    def test_projection_includes_both_stages_and_shared_attribution(self):
        initial={'attempts':556,'by_arm':{'full':189,'adaptive':149,'shared_context':214,'historical':4},'reserved_cost_equivalent_usd':'4.6376'}
        p=capacity(initial)
        self.assertEqual(p['proposed_caps'],{'provider':755,'global':755,'arm':389})
        self.assertEqual(p['adaptive_attributed'],362)
        self.assertEqual(Decimal(p['cumulative_api_equivalent_usd']),Decimal('6.4464'))
        self.assertEqual(Decimal(p['cumulative_with_local_and_fees_reserves_usd']),Decimal('11.4464'))
        self.assertTrue(p['global_money_budget_fits']);self.assertTrue(p['api_budget_fits'])

    def test_six_separate_patterns_are_charged_and_old_criteria_preserved(self):
        result=assess(self.rows,self.documents,self.attempts,self.shared,RUN)
        self.assertEqual(result['stage_accounting']['counts']['adaptive']['sent_inferences'],12)
        self.assertEqual(result['stage_accounting']['counts']['adaptive']['pattern'],6)
        self.assertTrue(result['arms']['adaptive']['all_checks_passed'])
        self.assertGreater(Decimal(result['cost_ratio']),Decimal('0.2'))
        self.assertFalse(result['architecture_approved']);self.assertFalse(result['task_13_2_complete'])

    def test_patterns_can_make_cost_fail_despite_every_document_correct(self):
        # Forty-three adaptive invoice calls plus six pattern calls exceed 80% of sixty.
        changed=0
        for row in self.rows:
            if row['arm']=='adaptive' and not row['result']['llm_used'] and changed<37:
                row['result']['llm_used']=True;changed+=1
        attempts=bind(self.rows)
        result=assess(self.rows,self.documents,attempts,self.shared,RUN)
        self.assertEqual(result['arms']['adaptive']['checks']['cost']['status'],'failed')
        self.assertFalse(result['arms']['adaptive']['all_checks_passed'])

    def test_orphan_duplicate_foreign_unresolved_and_receipt_tampering_block_cost(self):
        for kind in ['orphan','duplicate','foreign','unresolved','receipt','missing_pattern']:
            rows=copy.deepcopy(self.rows);attempts=copy.deepcopy(self.attempts)
            if kind=='orphan':next(a for a in attempts if a['method']=='generateContent')['operation']=next(a for a in attempts if a['method']=='generateContent')['operation'].replace(':0:',':unknown:')
            elif kind=='duplicate':attempts.append(copy.deepcopy(attempts[0]))
            elif kind=='foreign':attempts[0]['operation']=attempts[0]['operation'].replace(RUN,'c'*64)
            elif kind=='unresolved':attempts[0]['result']=None
            elif kind=='receipt':rows[0]['result']['generation']['attempt_ids']=[99999]
            else:attempts=[a for a in attempts if ':pattern:' not in a['operation']]
            result=assess(rows,self.documents,attempts,self.shared,RUN)
            self.assertEqual(result['arms']['adaptive']['checks']['cost']['status'],'inconclusive',kind)

    def test_patterns_in_development_or_full_cannot_enter_accounting(self):
        for index in [0,66]:
            attempts=copy.deepcopy(self.attempts)
            row=self.rows[index];attempts.append({'id':999,'arm':row['arm'],'method':'generateContent','operation':f'protocol-v17:{RUN}:comparison:{row["arm"]}:{row["document_id"]}:pattern:{DIGEST}','result':{}})
            with self.assertRaises(ValueError):account_stages(self.rows,attempts,RUN)

    def test_partial_sample_or_missing_resource_evidence_cannot_pass(self):
        for rows,shared in [(self.rows[:65],self.shared),(self.rows,None)]:
            result=assess(rows,self.documents,self.attempts,shared,RUN)
            self.assertEqual(result['arms']['adaptive']['checks']['cost']['status'],'inconclusive')
        self.shared['estimated_local_equivalent_usd']='NaN'
        self.assertEqual(assess(self.rows,self.documents,self.attempts,self.shared,RUN)['arms']['adaptive']['checks']['cost']['status'],'inconclusive')

    def test_failed_pattern_still_counts_without_admitting_a_pattern(self):
        row=next(r for r in self.rows if r['arm']=='adaptive' and r['split']=='generation')
        identifier=row['result']['generation']['pattern_generation']['attempt_ids'][0]
        next(a for a in self.attempts if a['id']==identifier)['result']={'status':'malformed_provider_output'}
        row['result']['generation']['pattern_status']='rejected_untrusted_pattern'
        result=account_stages(self.rows,self.attempts,RUN)
        self.assertEqual(result['counts']['adaptive']['pattern'],6)

    def test_shared_counts_cannot_disappear_from_a_complete_comparison(self):
        attempts=[a for a in self.attempts if a['method']!='countTokens']
        result=assess(self.rows,self.documents,attempts,self.shared,RUN)
        self.assertEqual(result['arms']['adaptive']['checks']['cost']['status'],'inconclusive')

    def test_negative_local_cost_or_impossible_unsent_success_cannot_lower_cost(self):
        self.rows[0]['resources']['estimated_local_equivalent_usd']='-0.000001'
        result=assess(self.rows,self.documents,self.attempts,self.shared,RUN)
        self.assertEqual(result['arms']['adaptive']['checks']['cost']['status'],'inconclusive')
        next(a for a in self.attempts if a['method']=='generateContent')['result']['external_request_sent']=False
        with self.assertRaises(ValueError):account_stages(self.rows,self.attempts,RUN)

    def test_retry_only_one_503_in_diagnostic_and_same_payload(self):
        row=copy.deepcopy(next(r for r in self.rows if r['arm']=='adaptive' and r['split']=='generation'))
        attempts=[a for a in bind([row]) if a['method']=='generateContent'];row['result']['generation'].pop('pattern_generation');row['result']['generation'].pop('pattern_status')
        attempts=attempts[:1];attempts[0]['id']=1;attempts[0]['created']=0;attempts[0]['operation']=attempts[0]['operation'].replace(':comparison:',':diagnostic:')
        attempts[0]['result']={'status':'http_error','http_status':503}
        retry=copy.deepcopy(attempts[0]);retry.update(id=2,created=15,operation=retry['operation']+':retry503',result={'status':'generated'});attempts.append(retry)
        row['result']['generation']['attempt_ids']=[1,2]
        self.assertEqual(account_stages([row],attempts,RUN,'diagnostic')['retry_count'],1)
        attempts[0]['result']['http_status']=429
        with self.assertRaises(ValueError):account_stages([row],attempts,RUN,'diagnostic')


class StagedClientTest(unittest.TestCase):
    def setUp(self):
        self.part={'text':'synthetic'};self.case={'id':'case-1','asset_sha256':'d'*64,'split':'generation'};self.calls=[]
        self.response={'status':'generated','finish_reason':'STOP','attempt_ids':[1],'value':{'status':'rejected','invoice':None},'usage':{'promptTokenCount':100,'candidatesTokenCount':20}}
        def call(*args):self.calls.append(args);return copy.deepcopy(self.response)
        self.client=StagedClient(call,{self.case['asset_sha256']:{'status':'counted','document_tokens':560,'part_sha256':sha(canonical(self.part))}})

    def test_separate_payloads_no_recount_and_4000_output_limit(self):
        self.client.generate_candidate(self.case,self.part,False,'adaptive','invoice')
        self.client.generate_pattern(self.case,self.part,'adaptive','pattern')
        self.assertEqual(len(self.calls),2)
        self.assertTrue(all(c[2]=='generateContent' and c[3]['generationConfig']['maxOutputTokens']==4000 for c in self.calls))
        self.assertEqual(len(self.client.journal),2)

    def test_joint_wrong_scope_or_unbound_count_never_calls_transport(self):
        for action in [lambda:self.client.generate_candidate(self.case,self.part,True,'adaptive','x'),
                       lambda:self.client.generate_pattern({**self.case,'split':'development'},self.part,'adaptive','x'),
                       lambda:self.client.generate_candidate({**self.case,'split':'evaluation'},self.part,False,'full','x'),
                       lambda:self.client.generate_candidate(self.case,{'text':'changed'},False,'full','x')]:
            with self.assertRaises(StopRun):action()
        self.assertEqual(self.calls,[])

    def test_expired_document_deadline_stops_before_transport(self):
        self.client.deadline=time.monotonic()-1
        with self.assertRaises(StopRun):self.client.generate_candidate(self.case,self.part,False,'full','x')
        self.assertEqual(self.calls,[])

    def test_bad_completion_usage_and_receipts_stop_without_retry(self):
        for field,value in [('finish_reason','MAX_TOKENS'),('attempt_ids',[]),('usage',{}),('usage',{'promptTokenCount':12001,'candidatesTokenCount':1}),('usage',{'promptTokenCount':1,'candidatesTokenCount':3999,'thoughtsTokenCount':2})]:
            before=len(self.calls);saved=copy.deepcopy(self.response);self.response[field]=value
            with self.assertRaises(StopRun):self.client.generate_candidate(self.case,self.part,False,'full','x')
            self.assertEqual(len(self.calls),before+1);self.response=saved

class ReleaseGateTest(unittest.TestCase):
    def setUp(self):
        from extraction_poc_release_gate_v17 import prerequisites
        self.gate=prerequisites
        self.snapshot={'attempts':556,'by_arm':{'full':189,'adaptive':149,'shared_context':214,'historical':4},'reserved_cost_equivalent_usd':'4.6376','sha256':'e'*64}
        self.plan={'ledger_initial':self.snapshot,'proposed_caps':capacity(self.snapshot)['proposed_caps'],'max_new_requests':199,'budget_usd':{'global':'20.00','api':'15.00','local':'3.00','fees':'2.00'},'resume_authorized':False,'candidate_files_sha256':{'candidate.py':DIGEST},'observed_manifest_sha256':['observed']}
        self.auth={'authorized_by':'user','user_message':'explicit approval fixture only','plan_sha256':sha(canonical(self.plan)),'approved_caps':self.plan['proposed_caps'],'free_tier_confirmed':True,'paid_service_authorized':False,'real_documents_authorized':False,'separate_pattern_calls_authorized':True,'single_diagnostic_503_retry_authorized':True,'conditional_comparison_authorized':True}
        self.release={'plan_sha256':sha(canonical(self.plan)),'files_sha256':self.plan['candidate_files_sha256']}

    def test_missing_authorization_rejects_before_any_external_work(self):
        with self.assertRaisesRegex(StopRun,'before_credentials'):self.gate(self.plan,None,None,None,'diagnostic')

    def test_changed_caps_sources_or_consumed_ledger_cannot_pass(self):
        for kind in ['auth','source','ledger']:
            auth=copy.deepcopy(self.auth);release=copy.deepcopy(self.release);snapshot=copy.deepcopy(self.snapshot)
            if kind=='auth':auth['approved_caps']['global']=600
            elif kind=='source':release['files_sha256']={}
            else:snapshot['attempts']+=1
            with self.assertRaises(StopRun):self.gate(self.plan,auth,release,snapshot,'diagnostic')

    def test_valid_pure_gate_does_not_enable_external_execution(self):
        result=self.gate(self.plan,self.auth,self.release,self.snapshot,'diagnostic')
        self.assertFalse(result['external_execution_enabled']);self.assertFalse(result['task_13_2_complete'])

    def test_final_phase_requires_new_review_history_and_local_audit(self):
        snapshot={**self.snapshot,'attempts':566};self.release.update(comparison_ledger_initial=snapshot,manifest_sha256='fresh',reference_sha256='reference')
        evidence={'diagnostic_passed':True,'diagnostic_report_sha256':DIGEST,'no_candidate_change_after_diagnostic':True,'historical_rows_preserved':True,'cumulative_local_budget_verified':True,'fresh_reference_review':{'reviewed_by':'user','all_fields_reviewed':True,'manifest_sha256':'fresh','reference_sha256':'reference','created_after_candidate_freeze':True}}
        self.assertEqual(self.gate(self.plan,self.auth,self.release,snapshot,'comparison',evidence)['status'],'prerequisites_validated')
        for kind in ['review','history','local','diagnostic']:
            bad=copy.deepcopy(evidence)
            if kind=='review':bad['fresh_reference_review']['manifest_sha256']='observed'
            elif kind=='history':bad['historical_rows_preserved']=False
            elif kind=='local':bad['cumulative_local_budget_verified']=False
            else:bad['diagnostic_passed']=False
            with self.assertRaises(StopRun):self.gate(self.plan,self.auth,self.release,snapshot,'comparison',bad)


class StagedAdmissionIntegrationTest(unittest.TestCase):
    def run_fixture(self, invalid):
        import test_extraction_poc_structured_v16 as fixtures16
        from extraction_poc_structured_v16 import pack
        from extraction_poc_execute_offline_v16 import OfflineExperiment
        helper=fixtures16.StageAdmissionTest();helper.setUp();self.addCleanup(helper.temp.cleanup)
        part=helper.data.part(helper.case)
        invoice=pack({'status':'extracted','invoice':helper.fixture['reference']})
        if invalid:del invoice['invoice']['metered_demand']
        calls=[]
        def call(operation,arm,method,payload):
            calls.append(operation)
            pattern='/pattern:' in operation
            if pattern:self.assertTrue(helper.bridge.validations)
            return {'status':'generated','finish_reason':'STOP','attempt_ids':[len(calls)],
                    'usage':{'promptTokenCount':100,'candidatesTokenCount':100},
                    'value':{'status':'proposed','pattern':helper.pattern} if pattern else invoice}
        client=StagedClient(call,{helper.case['asset_sha256']:{'status':'counted','document_tokens':560,'part_sha256':sha(canonical(part))}})
        experiment=OfflineExperiment(helper.data,helper.bridge,helper.root/'staged',client,'fixture')
        result=experiment.generate(helper.case,'adaptive',True)
        return result,experiment,calls

    def test_admitted_invoice_precedes_separate_pattern_and_both_receipts_survive(self):
        result,experiment,calls=self.run_fixture(False)
        self.assertEqual(result['status'],'extracted');self.assertEqual(len(calls),2)
        self.assertEqual(result['generation']['attempt_ids'],[1])
        self.assertEqual(result['generation']['pattern_generation']['attempt_ids'],[2])
        self.assertEqual(len(experiment.patterns),1)

    def test_missing_technical_block_never_spends_a_pattern_call(self):
        result,experiment,calls=self.run_fixture(True)
        self.assertEqual(result['status'],'rejected');self.assertEqual(len(calls),1)
        self.assertEqual(experiment.patterns,{})


if __name__=='__main__':unittest.main()
