import copy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from extraction_poc_structured_v16 import schema, pack, expand, request_payload, pattern_payload, expand_pattern
from extraction_poc_contract import validate_extraction, validate_schema
from extraction_poc_execute_offline_v16 import OfflineExperiment
from extraction_poc_optional_fixtures_v9 import cases, manual_pattern
from extraction_poc_corpus import canonical
from extraction_poc_compare import field_map
from extraction_poc_execute_guarded_v11 import grounded_sources
from extraction_poc_runtime import StopRun, strict_json
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


class GroupedCodecTest(unittest.TestCase):
    def setUp(self):
        self.case=cases()[0]
        self.raw={'status':'extracted','invoice':copy.deepcopy(self.case['reference'])}
        self.wire=pack(self.raw)

    def test_roundtrip_preserves_every_value_and_label_in_all18_gen_dev_fixtures(self):
        for case in cases():
            raw={'status':'extracted','invoice':case['reference']}
            decoded=expand(pack(raw));validate_extraction(decoded)
            self.assertEqual({k:v for k,v in decoded['invoice'].items() if k!='items'},
                             {k:v for k,v in raw['invoice'].items() if k!='items'})
            self.assertEqual(sorted(canonical(r) for r in decoded['invoice']['items']),
                             sorted(canonical(r) for r in raw['invoice']['items']))
            self.assertEqual(field_map(decoded['invoice']),field_map(raw['invoice']))

    def test_required_groups_and_meter_posts_cannot_be_omitted(self):
        for group in ['header','contracted_demand','metered_demand','billing']:
            wire=copy.deepcopy(self.wire);del wire['invoice'][group]
            with self.assertRaises(ValueError):expand(wire)
        wire=copy.deepcopy(self.wire);del wire['invoice']['metered_demand']['off_peak']
        with self.assertRaises(ValueError):expand(wire)
        wire=copy.deepcopy(self.wire);wire['invoice']['metered_demand']['peak']=None
        with self.assertRaises(ValueError):expand(wire)

    def test_header_and_blue_green_slot_conflicts_are_not_repaired(self):
        wire=copy.deepcopy(self.wire);wire['invoice']['header']['tariff_modality']='green'
        with self.assertRaisesRegex(ValueError,'modality_conflict'):expand(wire)
        wire=copy.deepcopy(self.wire);del wire['invoice']['header']['reference_month']
        with self.assertRaises(ValueError):expand(wire)

    def test_every_technical_zero_and_null_must_be_explicit(self):
        for key in ['p','t','a','f','b','r','x','q','u','n','c','l']:
            wire=copy.deepcopy(self.wire);del wire['invoice']['contracted_demand']['peak'][key]
            with self.assertRaises(ValueError):expand(wire)
        for key,value in [('p','0.00000'),('a','1.00'),('r','0.1800'),('q',None),('q','1.2'),('q',1.2)]:
            wire=copy.deepcopy(self.wire);wire['invoice']['contracted_demand']['peak'][key]=value
            with self.assertRaises(ValueError):expand(wire)

    def test_adjustment_post_unit_and_role_are_typed(self):
        for key,value in [('s','unresolved'),('u','kW'),('c','demand'),('k','idle_demand')]:
            from extraction_poc_final_corpus_v11 import cases as prepared_cases
            fixture=next(c for c in prepared_cases() if c['split']=='generation')
            wire=pack({'status':'extracted','invoice':fixture['reference']});wire['invoice']['billing']['adjustments'][0][key]=value
            with self.assertRaises(ValueError):expand(wire)
        wire=copy.deepcopy(self.wire);wire['invoice']['billing']['regular'][0]['k']='contracted_demand'
        with self.assertRaises(ValueError):expand(wire)

    def test_canonical_encoder_does_not_fill_missing_contract_or_readings(self):
        for kind in ['contracted_demand','metered_demand']:
            raw=copy.deepcopy(self.raw);raw['invoice']['items']=[r for r in raw['invoice']['items'] if r['item_type']!=kind]
            with self.assertRaises(ValueError):pack(raw)
        raw=copy.deepcopy(self.raw);next(r for r in raw['invoice']['items'] if r['item_type']=='contracted_demand')['amount']='1.00'
        with self.assertRaises(ValueError):pack(raw)

    def test_omission_duplication_and_wrong_source_values_still_stop_before_php(self):
        for mutation in ['omit','duplicate','quantity','columns']:
            wire=copy.deepcopy(self.wire);rows=wire['invoice']['billing']['regular']
            index=next(i for i,r in enumerate(rows) if r['k']=='active_consumption')
            if mutation=='omit':rows.pop(index)
            elif mutation=='duplicate':rows.append(copy.deepcopy(rows[index]))
            elif mutation=='quantity':rows[index]['q']='999.000'
            else:rows[index]['a'],rows[index]['f']=rows[index]['f'],rows[index]['a']
            bridge=FixtureBridge('\n'.join(self.case['lines']))
            result=grounded_sources(expand(wire),[('text',{'status':'text','text':'\n'.join(self.case['lines'])})],bridge)
            self.assertEqual(result['status'],'rejected',mutation);self.assertEqual(bridge.validations,[],mutation)

    def test_invented_idle_quantity_and_credit_sign_are_not_repaired(self):
        from extraction_poc_final_corpus_v11 import cases as prepared_cases
        case=next(c for c in prepared_cases() if c['split']=='generation' and c['modality']=='green')
        wire=pack({'status':'extracted','invoice':case['reference']})
        idle=next(r for r in wire['invoice']['billing']['regular'] if r['k']=='idle_demand');idle['q']='1316.610'
        expanded=expand(wire)
        self.assertEqual(next(r for r in expanded['invoice']['items'] if r['item_type']=='idle_demand')['quantity'],'1316.610')
        bridge=FixtureBridge('\n'.join(case['lines']))
        result=grounded_sources(expanded,[('text',{'status':'text','text':'\n'.join(case['lines'])})],bridge)
        self.assertEqual(result['status'],'rejected');self.assertEqual(bridge.validations,[])
        credit=wire['invoice']['billing']['adjustments'][0]
        self.assertTrue(credit['a'].startswith('-'))

    def test_rejection_extra_fields_and_duplicate_json_keys_are_explicit(self):
        self.assertEqual(expand({'status':'rejected','invoice':None}),{'status':'rejected','invoice':None})
        with self.assertRaises(ValueError):expand({'status':'extracted','invoice':None})
        wire=copy.deepcopy(self.wire);wire['invoice']['metered_demand']['peak']['unexpected']='ignore?'
        with self.assertRaises(ValueError):expand(wire)
        with self.assertRaises(ValueError):strict_json('{"peak":1,"peak":2}')

    def test_global_canonical_item_bound_is_not_weakened_by_split_arrays(self):
        wire=copy.deepcopy(self.wire)
        wire['invoice']['billing']['regular']=[copy.deepcopy(wire['invoice']['billing']['regular'][0]) for _ in range(120)]
        with self.assertRaisesRegex(ValueError,'item_limit'):expand(wire)

    def test_simple_invoice_and_separate_pattern_fit_envelope_joint_is_blocked(self):
        for builder in [request_payload,pattern_payload]:
            payload,upper=builder({'text':'synthetic'},560)
            self.assertLessEqual(upper,12000);self.assertEqual(payload['generationConfig']['maxOutputTokens'],4000)
        with self.assertRaisesRegex(ValueError,'input_reservation'):request_payload({'text':'synthetic'},560,True)
        self.assertEqual(expand_pattern({'status':'proposed','pattern':manual_pattern(self.case)}),manual_pattern(self.case))
        with self.assertRaises(ValueError):expand_pattern({'status':'proposed','pattern':None})


class StageAdmissionTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.fixture=cases()[0];self.pattern=manual_pattern(self.fixture)
        self.path=self.root/'source.pdf';self.path.write_bytes(b'%PDF-1.4\n/Type /Page /Parent 1 0 R\n%%EOF\n')
        self.case={k:v for k,v in self.fixture.items() if k not in ['reference','lines']}
        self.case['asset_sha256']='synthetic-unit-test'
        self.bridge=FixtureBridge('\n'.join(self.fixture['lines']))
        class Data:
            def part(inner,case):return {'text':'synthetic'}
            def path(inner,case):return self.path
            @property
            def references(inner):raise AssertionError('reference inside extraction')
        self.data=Data();self.calls=[]

    def client(self,wire,pattern=None):
        def invoice(*args):self.calls.append('invoice');self.assertIs(args[2],False);return {'status':'generated','value':wire}
        def proposal(*args):
            self.calls.append('pattern');self.assertTrue(self.bridge.validations)
            return {'status':'generated','value':{'status':'proposed','pattern':self.pattern if pattern is None else pattern}}
        return SimpleNamespace(generate_candidate=invoice,generate_pattern=proposal)

    def test_pattern_only_after_source_and_php_admission_then_own_generation_replay(self):
        wire=pack({'status':'extracted','invoice':self.fixture['reference']})
        experiment=OfflineExperiment(self.data,self.bridge,self.root/'runtime',self.client(wire),'fixture')
        result=experiment.generate(self.case,'adaptive',True)
        self.assertEqual(result['status'],'extracted');self.assertEqual(self.calls,['invoice','pattern'])
        self.assertEqual(result['generation']['pattern_status'],'experimental_guarded_roundtrip_verified')
        self.assertEqual(len(experiment.patterns),1)

    def test_invalid_invoice_or_native_ocr_conflict_never_requests_pattern(self):
        wire=pack({'status':'extracted','invoice':self.fixture['reference']})
        wire['invoice']['billing']['regular'][0]['q']='999.000'
        experiment=OfflineExperiment(self.data,self.bridge,self.root/'bad',self.client(wire),'fixture')
        self.assertEqual(experiment.generate(self.case,'adaptive',True)['status'],'rejected')
        self.assertEqual(self.calls,['invoice']);self.assertEqual(experiment.patterns,{})
        self.calls.clear();self.path.write_bytes(b'%PDF-1.4\n/Type /Page /XObject\n%%EOF\n')
        text='\n'.join(self.fixture['lines']);self.bridge=FixtureBridge(text,text.replace('0,41250','0,41251',1))
        wire=pack({'status':'extracted','invoice':self.fixture['reference']})
        conflict=OfflineExperiment(self.data,self.bridge,self.root/'conflict',self.client(wire),'fixture')
        self.assertEqual(conflict.generate(self.case,'adaptive',True)['status'],'rejected');self.assertEqual(self.calls,['invoice'])

    def test_bad_pattern_does_not_promote_library_or_invalidate_correct_invoice(self):
        wire=pack({'status':'extracted','invoice':self.fixture['reference']})
        experiment=OfflineExperiment(self.data,self.bridge,self.root/'pattern',self.client(wire,{}),'fixture')
        result=experiment.generate(self.case,'adaptive',True)
        self.assertEqual(result['status'],'extracted');self.assertEqual(experiment.patterns,{})
        self.assertEqual(result['generation']['pattern_status'],'rejected_untrusted_pattern')

    def test_full_generation_and_development_fallback_reject_mutations(self):
        for route in ['full','generation','fallback']:
            for mutation in ['omit','duplicate','quantity','columns','reading','reading_slot']:
                with self.subTest(route=route, mutation=mutation):
                    self.calls.clear()
                    self.bridge=FixtureBridge('\n'.join(self.fixture['lines']))
                    wire=pack({'status':'extracted','invoice':self.fixture['reference']})
                    rows=wire['invoice']['billing']['regular']
                    index=next(i for i,r in enumerate(rows) if r['k']=='active_consumption')
                    if mutation=='omit':rows.pop(index)
                    elif mutation=='duplicate':rows.append(copy.deepcopy(rows[index]))
                    elif mutation=='quantity':rows[index]['q']='999.000'
                    elif mutation=='columns':rows[index]['a'],rows[index]['f']=rows[index]['f'],rows[index]['a']
                    elif mutation=='reading':wire['invoice']['metered_demand']['peak']['q']='999.000'
                    else:
                        readings=wire['invoice']['metered_demand']
                        readings['peak'],readings['off_peak']=readings['off_peak'],readings['peak']
                    experiment=OfflineExperiment(self.data,self.bridge,self.root/(route+mutation),self.client(wire),'fixture')
                    if route=='fallback':result=experiment.adaptive({**self.case,'split':'development'})
                    else:result=experiment.generate(self.case,'full' if route=='full' else 'adaptive',route=='generation')
                    self.assertEqual(result['status'],'rejected')
                    self.assertEqual(self.calls,['invoice']);self.assertEqual(experiment.patterns,{})
                    self.assertEqual(self.bridge.validations,[])

    def test_evaluation_and_joint_legacy_client_are_blocked_before_any_call(self):
        client=SimpleNamespace(generate_candidate=lambda *args:self.fail('client must not run'))
        experiment=OfflineExperiment(self.data,self.bridge,self.root/'scope',client,'fixture')
        with self.assertRaises(StopRun):experiment.generate({**self.case,'split':'evaluation'},'full')
        with self.assertRaises(StopRun):experiment.generate(self.case,'adaptive',True)


if __name__=='__main__':unittest.main()
