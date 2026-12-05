import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import extraction_poc_corpus_v2 as corpus
import extraction_poc_execute_grounded_v7 as live
from extraction_poc_identity_grounding_v7 import identity_rows, verify_identity_sources, LABELS
from extraction_poc_offline_v2 import manual_pattern_v2
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


class IdentityGroundingTest(unittest.TestCase):
    def setUp(self):
        self.fixture=next(row for row in corpus.cases() if row['id']=='v2-family-04-case-01')
        self.fixture['asset_sha256']='synthetic'
        self.invoice=copy.deepcopy(self.fixture['reference'])
        self.text='\n'.join(self.fixture['lines'])
        self.pattern=manual_pattern_v2(self.fixture)
        self.evidence=[('text',{'status':'text','text':self.text})]
        self.temporary=tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.counter=0

    def experiment(self, bridge, invoice=None, pattern=None):
        raw={'status':'extracted','invoice':copy.deepcopy(self.invoice if invoice is None else invoice)}
        if pattern is not None:raw['pattern']=copy.deepcopy(pattern)
        client=SimpleNamespace(generate_candidate=lambda *args:{'status':'generated','value':copy.deepcopy(raw)})
        reference=copy.deepcopy(self.invoice)
        reference['consumer_unit']='999999'
        data=SimpleNamespace(path=lambda row:Path('/synthetic'),part=lambda row:{'text':'mock'},
                             references={self.fixture['id']:{'invoice':reference}})
        self.counter+=1
        return live.GroundedExperiment(data,bridge,Path(self.temporary.name)/str(self.counter),client,'offline-v7')

    def test_all_18_generation_development_sources_have_complete_identity_receipts(self):
        cases=[row for row in corpus.cases() if row['split'] in ['generation','development']]
        self.assertEqual(len(cases),18)
        for case in cases:
            with self.subTest(document=case['id']):
                receipts=verify_identity_sources(case['reference'],[('text',{'status':'text','text':'\n'.join(case['lines'])})])
                self.assertTrue(receipts[0]['complete'])
                self.assertEqual(len(receipts[0]['header_bindings']),5)
                self.assertEqual(len(receipts[0]['contract_bindings']),2 if case['modality']=='blue' else 1)

    def test_each_header_tampering_is_refused_without_input_repair(self):
        for key,value in [('consumer_unit','999999'),('reference_month','2025-12'),('subgroup','AS'),
                          ('tariff_modality','blue'),('total_paid','1.00')]:
            invoice=copy.deepcopy(self.invoice)
            invoice[key]=value
            before=copy.deepcopy(invoice)
            with self.subTest(field=key),self.assertRaises(ValueError):verify_identity_sources(invoice,self.evidence)
            self.assertEqual(invoice,before)

    def test_consumer_leading_zeros_are_significant(self):
        invoice=copy.deepcopy(self.invoice)
        invoice['consumer_unit']=str(int(invoice['consumer_unit']))
        with self.assertRaisesRegex(ValueError,'source_header_fields_mismatch'):verify_identity_sources(invoice,self.evidence)
        self.assertEqual(identity_rows(self.text)['headers']['consumer_unit'],self.invoice['consumer_unit'])

    def test_contract_quantities_posts_omissions_duplicates_and_roles_are_refused(self):
        for mutation in ['quantity','post','omitted','duplicate','reclassified']:
            invoice=copy.deepcopy(self.invoice)
            rows=invoice['items']
            index=next(i for i,row in enumerate(rows) if row['item_type']=='contracted_demand')
            if mutation=='quantity':rows[index]['quantity']='999.000'
            elif mutation=='post':rows[index]['time_slot']='peak'
            elif mutation=='omitted':rows.pop(index)
            elif mutation=='duplicate':rows.append(copy.deepcopy(rows[index]))
            else:rows[index]['item_type']='measured_demand'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):verify_identity_sources(invoice,self.evidence)

    def test_contract_monetary_fields_units_and_nature_are_checked(self):
        for field,value in [('unit_price_taxed','1.00000'),('tariff_rate','1.00000'),('amount','1.00'),
                            ('pis_cofins_amount','1.00'),('icms_base','1.00'),('icms_rate','0.1800'),
                            ('icms_amount','1.00'),('unit','kWh'),('reactive_nature','inductive')]:
            invoice=copy.deepcopy(self.invoice)
            next(row for row in invoice['items'] if row['item_type']=='contracted_demand')[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):verify_identity_sources(invoice,self.evidence)

    def test_duplicate_source_headers_and_contracts_are_refused_even_if_values_agree(self):
        parsed=identity_rows(self.text)
        indexes=[row['source_line'] for row in parsed['header_bindings']+parsed['contracts']]
        for index in indexes:
            changed=self.text+'\n'+self.text.splitlines()[index]
            with self.subTest(line=index),self.assertRaises(ValueError):verify_identity_sources(self.invoice,[('text',{'status':'text','text':changed})])

    def test_missing_source_fields_and_contracts_cannot_be_assumed(self):
        parsed=identity_rows(self.text)
        indexes=[row['source_line'] for row in parsed['header_bindings']+parsed['contracts']]
        for index in indexes:
            changed='\n'.join(line for i,line in enumerate(self.text.splitlines()) if i!=index)
            with self.subTest(line=index),self.assertRaisesRegex(ValueError,'complete_identity_source_required'):
                verify_identity_sources(self.invoice,[('text',{'status':'text','text':changed})])

    def test_malformed_source_headers_and_quantities_are_not_coerced(self):
        replacements=[('Mes/Ano: 01/2025','Mes/Ano: 13/2025'),('Mes/Ano: 01/2025','Mes/Ano: 01/25'),
                      ('Subgrupo: A4','Subgrupo: A3'),('Horaria Verde','Horaria Indefinida'),
                      ('Unidade Consumidora:','Unidade Consumidora'),('0000830004','OO00830004'),
                      ('TOTAL A PAGAR 5.321,27','TOTAL A PAGAR 5.321,2'),
                      ('Demanda - KW 224,000','Demanda - KW 224,00'),('Demanda - KW 224,000','Demanda - KVA 224,000'),('Demanda - KW 224,000','Demanda UNICA - KW 224,000')]
        for before,after in replacements:
            changed=self.text.replace(before,after)
            self.assertNotEqual(changed,self.text)
            with self.subTest(after=after),self.assertRaises(ValueError):identity_rows(changed)

    def test_modality_and_source_contract_posts_must_agree(self):
        for text in [self.text.replace('Horaria Verde','Horaria Azul'),self.text.replace('Demanda - KW','Demanda ponta - KW')]:
            with self.assertRaises(ValueError):verify_identity_sources(self.invoice,[('text',{'status':'text','text':text})])

    def test_partial_native_can_use_complete_ocr_but_partial_sources_are_not_combined(self):
        native='\n'.join(line for line in self.text.splitlines() if not line.startswith('Unidade Consumidora:'))
        full=('ocr',{'status':'text','text':self.text})
        receipts=verify_identity_sources(self.invoice,[('text',{'status':'text','text':native}),full])
        self.assertEqual([row['complete'] for row in receipts],[False,True])
        partial=self.text.replace('Mes/Ano: 01/2025\n','')
        self.assertNotEqual(partial,self.text)
        with self.assertRaisesRegex(ValueError,'complete_identity_source_required'):
            verify_identity_sources(self.invoice,[('text',{'status':'text','text':native}),('ocr',{'status':'text','text':partial})])

    def test_malformed_native_field_cannot_be_ignored_for_valid_ocr(self):
        for changed in [self.text.replace('Subgrupo: A4','Subgrupo: A3'),self.text.replace('Demanda - KW','Demanda - KVA')]:
            bridge=FixtureBridge(changed,self.text)
            result=self.experiment(bridge).generate(self.fixture,'full')
            self.assertEqual(result['status'],'rejected')
            self.assertEqual(bridge.validations,[])

    def test_header_and_contract_conflicts_block_full_pattern_and_fallback_before_php(self):
        replacements=[('0000830004','0000839999'),('01/2025','02/2025'),('Subgrupo: A4','Subgrupo: AS'),
                      ('5.321,27','5.321,28'),('224,000','225,000')]
        for before,after in replacements:
            for route in ['full','pattern','fallback']:
                with self.subTest(field=before,route=route):
                    bridge=FixtureBridge(self.text,self.text.replace(before,after))
                    experiment=self.experiment(bridge,pattern=self.pattern if route=='pattern' else None)
                    case=self.fixture if route!='fallback' else {**self.fixture,'split':'development'}
                    result=experiment.adaptive(case) if route=='fallback' else experiment.generate(case,'full',route=='pattern')
                    self.assertEqual(result['reason'],'native_ocr_conflict')
                    self.assertEqual(bridge.validations,[])

    def test_generated_header_and_contract_mutations_are_blocked_in_all_routes(self):
        for mutation in ['consumer_unit','reference_month','subgroup','total_paid','contract_quantity']:
            invoice=copy.deepcopy(self.invoice)
            if mutation=='contract_quantity':next(row for row in invoice['items'] if row['item_type']=='contracted_demand')['quantity']='999.000'
            else:invoice[mutation]={'consumer_unit':'999999','reference_month':'2025-12','subgroup':'AS','total_paid':'1.00'}[mutation]
            for route in ['full','pattern','fallback']:
                with self.subTest(mutation=mutation,route=route):
                    bridge=FixtureBridge(self.text)
                    experiment=self.experiment(bridge,invoice,self.pattern if route=='pattern' else None)
                    case=self.fixture if route!='fallback' else {**self.fixture,'split':'development'}
                    result=experiment.adaptive(case) if route=='fallback' else experiment.generate(case,'full',route=='pattern')
                    self.assertEqual(result['status'],'rejected')
                    self.assertEqual(bridge.validations,[])
                    self.assertEqual(experiment.patterns,{})

    def test_local_parser_cannot_bypass_header_or_contract_guard(self):
        for mutation in ['consumer_unit','contract_quantity']:
            invoice=live.interpret_source(self.text,self.pattern)
            if mutation=='consumer_unit':invoice['consumer_unit']='999999'
            else:next(row for row in invoice['items'] if row['item_type']=='contracted_demand')['quantity']='999.000'
            bridge=FixtureBridge(self.text)
            with patch.object(live,'interpret_source',return_value=invoice):result=live.read_local('/synthetic',self.pattern,bridge)
            self.assertEqual(result['status'],'rejected')
            self.assertEqual(bridge.validations,[])

    def test_valid_generation_pattern_and_reuse_have_identity_receipts(self):
        experiment=self.experiment(FixtureBridge(self.text,self.text),pattern=self.pattern)
        generated=experiment.adaptive(self.fixture)
        self.assertEqual(generated['generation']['pattern_status'],'experimental_grounded_roundtrip_verified')
        reused=experiment.adaptive({**self.fixture,'split':'development'})
        self.assertEqual(reused['status'],'extracted')
        self.assertFalse(reused['llm_used'])
        self.assertEqual(reused['source_adapter'],live.VERSION)
        self.assertTrue(reused['identity_source_checks'])
        next(iter(experiment.patterns.values())).pop('identity_source_checks')
        with self.assertRaises(live.StopRun):experiment.adaptive({**self.fixture,'split':'development'})

    def test_native_ocr_header_conflict_in_reuse_is_terminal(self):
        experiment=self.experiment(FixtureBridge(self.text,self.text),pattern=self.pattern)
        experiment.adaptive(self.fixture)
        experiment.bridge.ocr=self.text.replace('0000830004','0000839999')
        with patch.object(experiment,'generate',side_effect=AssertionError('fallback forbidden')):
            result=experiment.adaptive({**self.fixture,'split':'development'})
        self.assertEqual(result['reason'],'native_ocr_conflict')

    def test_receipts_do_not_store_identifiers_dates_or_source_values(self):
        receipts=verify_identity_sources(self.invoice,self.evidence)
        encoded=json.dumps(receipts)
        for value in [self.invoice['consumer_unit'],self.invoice['reference_month'],self.invoice['total_paid'],'224.000']:
            self.assertNotIn(value,encoded)
        self.assertEqual(receipts[0]['coverage'],'synthetic_headers_and_contracted_demand_only')

    def test_ocr_decimal_spelling_is_exact_and_has_no_rounding_or_digit_repair(self):
        text=self.text.replace('5.321,27','5321.27').replace('224,000','224.000')
        self.assertTrue(identity_rows(text,True)['complete'])
        with self.assertRaises(ValueError):identity_rows(text,False)
        with self.assertRaises(ValueError):identity_rows(text.replace('224.000','224.00'),True)

    def test_no_reference_or_pattern_is_accepted_by_independent_gate(self):
        with self.assertRaises(TypeError):verify_identity_sources(self.invoice,self.evidence,reference=self.invoice)
        with self.assertRaises(TypeError):identity_rows(self.text,pattern=self.pattern)

    def test_v5_and_v6_guards_remain_mandatory(self):
        for kind,quantity in [('idle_demand','1316.610'),('metered_demand','999.000')]:
            invoice=copy.deepcopy(self.invoice)
            next(row for row in invoice['items'] if row['item_type']==kind)['quantity']=quantity
            bridge=FixtureBridge(self.text)
            result=self.experiment(bridge,invoice).generate(self.fixture,'full')
            self.assertEqual(result['status'],'rejected')
            self.assertEqual(bridge.validations,[])

    def test_uncovered_regular_charge_is_not_claimed_as_grounded(self):
        invoice=copy.deepcopy(self.invoice)
        next(row for row in invoice['items'] if row['item_type']=='active_consumption')['amount']='1.00'
        result=self.experiment(FixtureBridge(self.text),invoice).generate(self.fixture,'full')
        self.assertEqual(result['status'],'extracted')
        self.assertEqual(result['identity_source_checks'][0]['coverage'],'synthetic_headers_and_contracted_demand_only')

    def test_execute_and_non_development_splits_stay_blocked(self):
        experiment=self.experiment(FixtureBridge(self.text))
        for split in ['evaluation','negative']:
            with self.assertRaises(live.StopRun):experiment.adaptive({**self.fixture,'split':split})
        with patch('sys.argv',['candidate','--execute']),contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(live.main(),1)
        self.assertIn('"external_calls": 0',output.getvalue())
        self.assertIn('"credentials_loaded": false',output.getvalue())


if __name__=='__main__':unittest.main()
