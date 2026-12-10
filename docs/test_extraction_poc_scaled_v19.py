import copy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from extraction_poc_scaled_v19 import pack,expand,schema,request_payload,pattern_payload,to_units,from_units,ENCODING,LIMIT
from extraction_poc_optional_fixtures_v9 import cases,manual_pattern
from extraction_poc_corpus import canonical,sha
from extraction_poc_compare import field_map
from extraction_poc_execute_offline_v19 import OfflineExperiment
from extraction_poc_execute_guarded_v11 import grounded_sources
from extraction_poc_runtime import StopRun,strict_json
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


class ScaledCodecTest(unittest.TestCase):
    def setUp(self):
        self.fixture=cases()[0];self.raw={'status':'extracted','invoice':self.fixture['reference']};self.wire=pack(self.raw)

    def test_all18_roundtrips_preserve_every_header_value_item_and_label(self):
        for c in cases():
            raw={'status':'extracted','invoice':c['reference']};decoded=expand(pack(raw))
            self.assertEqual(field_map(raw['invoice']),field_map(decoded['invoice']))
            self.assertEqual(sorted(canonical(r) for r in raw['invoice']['items']),sorted(canonical(r) for r in decoded['invoice']['items']))
            self.assertEqual(raw['invoice']['consumer_unit'],decoded['invoice']['consumer_unit'])

    def test_every_scale_and_negative_credit_roundtrips_exactly(self):
        for value,scale,units in [('12.345',3,12345),('0.45678',5,45678),('12.34',2,1234),('-12.34',2,-1234),('0.1125',4,1125),('1.0000',4,10000),('0.00',2,0)]:
            self.assertEqual(to_units(value,scale),units);self.assertEqual(from_units(units,scale),value)

    def test_json_strings_locale_percent_boolean_float_and_unknown_null_refused(self):
        for bad in ['101,000','101000','18%','1e3',101.0,True,False,None]:
            wire=copy.deepcopy(self.wire);wire['invoice']['contracted_demand']['peak']['q3']=bad
            with self.assertRaises(ValueError):expand(wire)

    def test_negative_zero_unsupported_scale_and_locale_are_not_normalized(self):
        for text,scale in [('-0.00',2),('1,23',2),('01.23',2),('1.230',2),('1e3',3),('1.00',True),('1.0',1)]:
            with self.assertRaises(ValueError):to_units(text,scale)
        raw=copy.deepcopy(self.raw);raw['invoice']['items'][1]['pis_cofins_amount']='-0.00'
        with self.assertRaises(ValueError):pack(raw)

    def test_technical_zeros_and_nulls_are_required_and_not_filled(self):
        for key in ['a2','f2','b2','r4','x2','p5','t5','q3','l']:
            wire=copy.deepcopy(self.wire);del wire['invoice']['metered_demand']['peak'][key]
            with self.assertRaises(ValueError):expand(wire)
        for key,value in [('a2',1),('f2',False),('r4','0'),('p5',0),('q3',0.0)]:
            wire=copy.deepcopy(self.wire);wire['invoice']['metered_demand']['peak'][key]=value
            with self.assertRaises(ValueError):expand(wire)

    def test_bounds_rates_and_header_identity_are_strict(self):
        self.assertLess(LIMIT,2**53)
        self.assertEqual(to_units(from_units(LIMIT,2),2),LIMIT)
        for key,bad in [('q3',-1),('q3',LIMIT+1),('r4',10001),('r4',-1)]:
            wire=copy.deepcopy(self.wire);wire['invoice']['billing']['regular'][0][key]=bad
            with self.assertRaises(ValueError):expand(wire)
        wire=copy.deepcopy(self.wire);wire['invoice']['header']['consumer_unit']=1234
        with self.assertRaises(ValueError):expand(wire)

    def test_encoding_and_status_are_explicit_without_extra_fields(self):
        self.assertEqual(expand({'encoding':ENCODING,'status':'rejected','invoice':None}),{'status':'rejected','invoice':None})
        for change in ['missing_encoding','wrong_encoding','extra','extracted_null']:
            wire=copy.deepcopy(self.wire)
            if change=='missing_encoding':del wire['encoding']
            elif change=='wrong_encoding':wire['encoding']='old'
            elif change=='extra':wire['unexpected']=0
            else:wire['invoice']=None
            with self.assertRaises(ValueError):expand(wire)
        with self.assertRaises(ValueError):strict_json('{"q3":1,"q3":2}')

    def test_local_scale_typo_is_preserved_then_blocked_by_source(self):
        for mutation in ['scale','missing','duplicate','columns','reading_swap']:
            wire=copy.deepcopy(self.wire);rows=wire['invoice']['billing']['regular'];index=next(i for i,r in enumerate(rows) if r['k']=='active_consumption')
            if mutation=='scale':rows[index]['q3']//=10
            elif mutation=='missing':rows.pop(index)
            elif mutation=='duplicate':rows.append(copy.deepcopy(rows[index]))
            elif mutation=='columns':rows[index]['a2'],rows[index]['f2']=rows[index]['f2'],rows[index]['a2']
            else:
                meters=wire['invoice']['metered_demand'];meters['peak'],meters['off_peak']=meters['off_peak'],meters['peak']
            try:raw=expand(wire)
            except ValueError:
                self.assertIn(mutation,['missing','duplicate']);continue
            bridge=FixtureBridge('\n'.join(self.fixture['lines']))
            result=grounded_sources(raw,[('text',{'status':'text','text':'\n'.join(self.fixture['lines'])})],bridge)
            self.assertEqual(result['status'],'rejected',mutation);self.assertEqual(bridge.validations,[],mutation)

    def test_typed_integer_schema_and_bounds_survive_provider_conversion(self):
        payload,upper=request_payload({'text':'synthetic'},560);self.assertLessEqual(upper,12000)
        provider=payload['generationConfig']['responseJsonSchema'];self.assertEqual(payload['generationConfig']['maxOutputTokens'],4000)
        invoice=next(r for r in provider['properties']['invoice']['anyOf'] if r.get('type')=='object')
        self.assertEqual(invoice['properties']['header']['properties']['total_paid2']['type'],'integer')
        numeric=invoice['properties']['billing']['properties']['regular']['items']['properties']['r4']
        self.assertEqual(numeric,{'type':'integer','minimum':0,'maximum':10000})
        self.assertLessEqual(pattern_payload({'text':'synthetic'},560)[1],12000)
        with self.assertRaises(ValueError):request_payload({'text':'synthetic'},560,True)
        with self.assertRaises(ValueError):request_payload({'text':'synthetic'},20000)

    def test_stored_v18_bad_reply_never_rehabilitated_or_modified(self):
        from extraction_poc_runtime import strict_json
        import extraction_poc_runtime as runtime
        path=Path(runtime.__file__).resolve().parent/'phase-13.2-diagnostic-attempts-v18.json'
        before=sha(path.read_bytes());raw=next(a['result']['value'] for a in strict_json(path.read_text()) if a['id']==562)
        with self.assertRaises(ValueError):expand(raw)
        raw['encoding']=ENCODING
        with self.assertRaises(ValueError):expand(raw)
        self.assertEqual(sha(path.read_bytes()),before)

    def test_credit_sign_null_and_idle_quantity_are_preserved_or_rejected(self):
        from extraction_poc_final_corpus_v11 import cases as final_cases
        c=next(c for c in final_cases() if c['id']=='v11r2-family-02-case-01')
        raw={'status':'extracted','invoice':c['reference']};wire=pack(raw)
        self.assertEqual(field_map(expand(wire)['invoice']),field_map(raw['invoice']))
        credit=wire['invoice']['billing']['adjustments'][0]
        self.assertLess(credit['a2'],0);self.assertIsNone(credit['q3'])
        idle=next(r for r in wire['invoice']['billing']['regular'] if r['k']=='idle_demand')
        self.assertIsNone(idle['q3'])
        for mutation in ['invented_idle','unknown_as_zero','flipped_credit']:
            changed=copy.deepcopy(wire)
            if mutation=='flipped_credit':changed['invoice']['billing']['adjustments'][0]['a2']*=-1
            else:next(r for r in changed['invoice']['billing']['regular'] if r['k']=='idle_demand')['q3']=1316610 if mutation=='invented_idle' else 0
            bridge=FixtureBridge('\n'.join(c['lines']))
            try:decoded=expand(changed)
            except ValueError:continue
            checked=grounded_sources(decoded,[('text',{'status':'text','text':'\n'.join(c['lines'])})],bridge)
            self.assertEqual(checked['status'],'rejected',mutation);self.assertEqual(bridge.validations,[])

    def test_global120_limit_remains_and_missing_technical_blocks(self):
        wire=copy.deepcopy(self.wire);rows=wire['invoice']['billing']['regular'];wire['invoice']['billing']['regular']=[copy.deepcopy(rows[0]) for _ in range(120)]
        with self.assertRaises(ValueError):expand(wire)
        wire=copy.deepcopy(self.wire);del wire['invoice']['metered_demand']['off_peak']
        with self.assertRaises(ValueError):expand(wire)


class ScaledExecutorTest(unittest.TestCase):
    def setUp(self):
        import test_extraction_poc_structured_v16 as fixtures
        self.helper=fixtures.StageAdmissionTest();self.helper.setUp();self.addCleanup(self.helper.temp.cleanup)
        self.case=self.helper.case;self.path=self.helper.path;self.raw={'status':'extracted','invoice':self.helper.fixture['reference']}
        self.calls=[]

    def client(self,wire):
        def invoice(*args):
            self.calls.append('invoice');self.assertIs(args[2],False)
            return {'status':'generated','value':copy.deepcopy(wire)}
        def pattern(*args):
            self.calls.append('pattern');self.assertTrue(self.helper.bridge.validations)
            return {'status':'generated','value':{'status':'proposed','pattern':self.helper.pattern}}
        return SimpleNamespace(generate_candidate=invoice,generate_pattern=pattern)

    def test_valid_invoice_then_pattern_and_local_reuse_with_old_receipts(self):
        experiment=OfflineExperiment(self.helper.data,self.helper.bridge,self.helper.root/'valid',self.client(pack(self.raw)),'offline')
        result=experiment.adaptive(self.case)
        self.assertEqual(result['status'],'extracted');self.assertEqual(self.calls,['invoice','pattern'])
        self.assertEqual(len(experiment.patterns),1)
        reused=experiment.adaptive({**self.case,'split':'development'})
        self.assertEqual(reused['status'],'extracted');self.assertFalse(reused['llm_used'])

    def test_scale_invention_full_generation_and_fallback_before_php(self):
        for route in ['full','generation','fallback']:
            self.calls.clear();self.helper.bridge.validations.clear()
            wire=pack(self.raw);next(r for r in wire['invoice']['billing']['regular'] if r['k']=='active_consumption')['q3']=999000
            experiment=OfflineExperiment(self.helper.data,self.helper.bridge,self.helper.root/route,self.client(wire),'offline')
            if route=='full':result=experiment.generate(self.case,'full')
            elif route=='generation':result=experiment.adaptive(self.case)
            else:result=experiment.adaptive({**self.case,'split':'development'})
            self.assertEqual(result['status'],'rejected');self.assertEqual(self.calls,['invoice']);self.assertEqual(self.helper.bridge.validations,[])

    def test_native_ocr_conflict_never_spends_pattern_or_admits(self):
        self.path.write_bytes(b'%PDF-1.4\n/Type /Page /XObject\n%%EOF\n')
        text='\n'.join(self.helper.fixture['lines']);self.helper.bridge=FixtureBridge(text,text.replace('0,41250','0,41251',1))
        experiment=OfflineExperiment(self.helper.data,self.helper.bridge,self.helper.root/'conflict',self.client(pack(self.raw)),'offline')
        result=experiment.adaptive(self.case)
        self.assertEqual(result['status'],'rejected');self.assertEqual(self.calls,['invoice']);self.assertEqual(experiment.patterns,{})

    def test_no_evaluation_or_joint_client_call(self):
        experiment=OfflineExperiment(self.helper.data,self.helper.bridge,self.helper.root/'scope',self.client(pack(self.raw)),'offline')
        with self.assertRaises(StopRun):experiment.generate({**self.case,'split':'evaluation'},'full')
        self.assertEqual(self.calls,[])


if __name__=='__main__':unittest.main()
