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
import extraction_poc_execute_grounded_v8 as live
from extraction_poc_billing_grounding_v8 import billing_rows, verify_billing_sources, REGULAR
from extraction_poc_offline_v2 import manual_pattern_v2
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


class BillingGroundingTest(unittest.TestCase):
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
        return live.GroundedExperiment(data,bridge,Path(self.temporary.name)/str(self.counter),client,'offline-v8')

    def test_all_18_generation_development_sources_have_exact_billing_receipts(self):
        cases=[row for row in corpus.cases() if row['split'] in ['generation','development']]
        self.assertEqual(len(cases),18)
        for case in cases:
            with self.subTest(document=case['id']):
                receipts=verify_billing_sources(case['reference'],[('text',{'status':'text','text':'\n'.join(case['lines'])})])
                self.assertTrue(receipts[0]['complete'])
                self.assertEqual(len(receipts[0]['bindings']),6 if case['modality']=='blue' else 5)

    def test_every_numeric_field_is_compared_for_demand_te_and_tusd(self):
        for component in ['demand','energy_te','energy_tusd']:
            for field in REGULAR:
                invoice=copy.deepcopy(self.invoice)
                row=next(row for row in invoice['items'] if row['tariff_component']==component and row['item_type'] in ['measured_demand','active_consumption'])
                row[field]={'quantity':'999.000','unit_price_taxed':'1.00000','tariff_rate':'1.00000','icms_rate':'0.1700'}.get(field,'1.00')
                before=copy.deepcopy(invoice)
                with self.subTest(component=component,field=field),self.assertRaisesRegex(ValueError,'source_billing_fields_mismatch'):
                    verify_billing_sources(invoice,self.evidence)
                self.assertEqual(invoice,before)

    def test_model_omissions_duplications_component_post_and_unit_changes_are_refused(self):
        for mutation in ['omitted','duplicated','component','post','unit','nature','reclassified']:
            invoice=copy.deepcopy(self.invoice)
            rows=invoice['items']
            index=next(i for i,row in enumerate(rows) if row['item_type']=='active_consumption')
            if mutation=='omitted':rows.pop(index)
            elif mutation=='duplicated':rows.append(copy.deepcopy(rows[index]))
            elif mutation=='component':rows[index]['tariff_component']='energy_te'
            elif mutation=='post':rows[index]['time_slot']='off_peak'
            elif mutation=='unit':rows[index]['unit']='kW'
            elif mutation=='nature':rows[index]['reactive_nature']='inductive'
            else:rows[index]['item_type']='other_charge'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):verify_billing_sources(invoice,self.evidence)

    def test_invoice_order_does_not_determine_one_to_one_bindings(self):
        original=copy.deepcopy(self.invoice)
        self.invoice['items'].reverse()
        receipts=verify_billing_sources(self.invoice,self.evidence)
        self.assertEqual(len(receipts[0]['bindings']),5)
        for binding in receipts[0]['bindings']:
            row=self.invoice['items'][binding['invoice_item']]
            self.assertEqual(row['item_type'],binding['identity'][0])
            self.assertEqual(row['tariff_component'],binding['identity'][1])
            self.assertEqual(row['time_slot'],binding['identity'][2])
        self.assertEqual(list(reversed(self.invoice['items'])),original['items'])

    def test_duplicate_source_row_even_identical_is_refused(self):
        lines=self.text.splitlines()
        index=lines.index('CONSUMO ATIVO PONTA TE KWH')
        changed='\n'.join(lines[:index]+lines[index:index+2]+lines[index:])
        with self.assertRaisesRegex(ValueError,'duplicate_source_billing_identity'):billing_rows(changed)

    def test_missing_source_row_requires_another_complete_source(self):
        lines=self.text.splitlines()
        index=lines.index('CONSUMO ATIVO PONTA TE KWH')
        native='\n'.join(lines[:index]+lines[index+2:])
        evidence=[('text',{'status':'text','text':native})]
        with self.assertRaisesRegex(ValueError,'complete_billing_source_required'):verify_billing_sources(self.invoice,evidence)
        receipts=verify_billing_sources(self.invoice,evidence+[('ocr',{'status':'text','text':self.text})])
        self.assertEqual([row['complete'] for row in receipts],[False,True])
        self.assertEqual([len(row['bindings']) for row in receipts],[4,5])

    def test_two_partial_sources_are_not_silently_united(self):
        lines=self.text.splitlines()
        variants=[]
        for label in ['CONSUMO ATIVO PONTA TE KWH','CONSUMO ATIVO PONTA TUSD KWH']:
            index=lines.index(label)
            variants.append('\n'.join(lines[:index]+lines[index+2:]))
        with self.assertRaisesRegex(ValueError,'complete_billing_source_required'):
            verify_billing_sources(self.invoice,[(mode,{'status':'text','text':text}) for mode,text in zip(['text','ocr'],variants)])

    def test_regular_column_declarations_must_be_unique_complete_and_in_section(self):
        header='COLUNAS REGULARES: QTD PRECO VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA'
        for changed in [self.text.replace(header,''),self.text+'\n'+header,
                        self.text.replace('QTD PRECO VALOR','QTD QTD VALOR'),self.text.replace('BASE_ICMS','UNKNOWN'),
                        header+'\n'+self.text.replace(header,''),self.text.replace('DEMONSTRATIVO MENSAL V2 - ITENS FATURADOS','')]:
            with self.subTest(source=changed[:25]),self.assertRaises(ValueError):billing_rows(changed)

    def test_reordered_regular_columns_and_equivalent_ocr_labels_are_supported(self):
        case=next(row for row in corpus.cases() if row['split']=='development' and row['family']=='v2-family-02')
        source='\n'.join(case['lines']).replace('BASE_ICMS','BASE ICMS').replace('ALIQ_ICMS','ALIQ ICMS')
        self.assertEqual(billing_rows(source,True)['columns'][0],'amount')
        self.assertTrue(verify_billing_sources(case['reference'],[('ocr',{'status':'text','text':source})])[0]['complete'])

    def test_missing_extra_or_shifted_value_tokens_are_refused(self):
        lines=self.text.splitlines()
        index=lines.index('CONSUMO ATIVO PONTA TE KWH')+1
        tokens=lines[index].split()
        for changed in [tokens[:-1],tokens+['1,00'],tokens[1:]+tokens[:1],['UNREADABLE']+tokens[1:]]:
            source='\n'.join(lines[:index]+[' '.join(changed)]+lines[index+1:])
            with self.subTest(tokens=changed),self.assertRaises(ValueError):verify_billing_sources(self.invoice,[('text',{'status':'text','text':source})])

    def test_unknown_units_components_posts_and_rows_outside_table_are_refused(self):
        for before,after in [('CONSUMO ATIVO PONTA TE KWH','CONSUMO ATIVO PONTA TE KW'),
                             ('CONSUMO ATIVO PONTA TE KWH','CONSUMO ATIVO PONTA XYZ KWH'),
                             ('CONSUMO ATIVO PONTA TE KWH','CONSUMO ATIVO UNICA TE KWH'),
                             ('DEMANDA KW','DEMANDA KVA')]:
            changed=self.text.replace(before,after)
            self.assertNotEqual(changed,self.text)
            with self.subTest(after=after),self.assertRaises(ValueError):billing_rows(changed)
        with self.assertRaisesRegex(ValueError,'billing_row_outside_declared_table'):
            billing_rows(self.text+'\nCONSUMO ATIVO PONTA TE KWH\n1,000 1,00000 1,00 0,00 1,00 18% 0,18 1,00000')

    def test_fractional_icms_rate_must_convert_without_rounding(self):
        source=self.text.replace('18%','18,12%')
        self.assertTrue(all(row['fields']['icms_rate']=='0.1812' for row in billing_rows(source)['rows']))
        for percent in ['18,1234%','18,001%']:
            with self.subTest(percent=percent),self.assertRaisesRegex(ValueError,'billing_source_rate_precision_loss'):
                billing_rows(self.text.replace('18%',percent))

    def test_native_ocr_conflicts_in_each_numeric_field_are_refused(self):
        lines=self.text.splitlines()
        index=lines.index('CONSUMO ATIVO PONTA TE KWH')+1
        tokens=lines[index].split()
        for position,field in enumerate(REGULAR):
            changed=list(tokens)
            changed[position]={'quantity':'999,000','unit_price_taxed':'1,00000','tariff_rate':'1,00000','icms_rate':'17%'}.get(field,'1,00')
            source='\n'.join(lines[:index]+[' '.join(changed)]+lines[index+1:])
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'native_ocr_conflict'):
                verify_billing_sources(self.invoice,self.evidence+[('ocr',{'status':'text','text':source})])

    def test_tampering_is_blocked_across_full_pattern_and_fallback_before_php(self):
        for mutation in ['amount','quantity','tariff_rate','icms_amount','omitted','duplicate','shifted']:
            invoice=copy.deepcopy(self.invoice)
            rows=invoice['items']
            index=next(i for i,row in enumerate(rows) if row['item_type']=='active_consumption' and row['tariff_component']=='energy_te')
            if mutation=='omitted':rows.pop(index)
            elif mutation=='duplicate':rows.append(copy.deepcopy(rows[index]))
            elif mutation=='shifted':rows[index]['unit_price_taxed'],rows[index]['tariff_rate']=rows[index]['tariff_rate'],rows[index]['unit_price_taxed']
            else:rows[index][mutation]={'quantity':'999.000','tariff_rate':'1.00000'}.get(mutation,'1.00')
            for route in ['full','pattern','fallback']:
                with self.subTest(mutation=mutation,route=route):
                    bridge=FixtureBridge(self.text)
                    experiment=self.experiment(bridge,invoice,self.pattern if route=='pattern' else None)
                    case=self.fixture if route!='fallback' else {**self.fixture,'split':'development'}
                    result=experiment.adaptive(case) if route=='fallback' else experiment.generate(case,'full',route=='pattern')
                    self.assertEqual(result['status'],'rejected')
                    self.assertEqual(bridge.validations,[])
                    self.assertEqual(experiment.patterns,{})

    def test_source_conflict_blocks_generated_routes_and_reuse_without_fallback(self):
        changed=self.text.replace('0,31973','0,31974',1)
        self.assertNotEqual(changed,self.text)
        for route in ['full','pattern','fallback','reuse']:
            bridge=FixtureBridge(self.text,self.text if route=='reuse' else changed)
            experiment=self.experiment(bridge,pattern=self.pattern if route in ['pattern','reuse'] else None)
            if route=='reuse':
                experiment.adaptive(self.fixture)
                bridge.ocr=changed
                with patch.object(experiment,'generate',side_effect=AssertionError('fallback forbidden')):
                    result=experiment.adaptive({**self.fixture,'split':'development'})
            elif route=='fallback':result=experiment.adaptive({**self.fixture,'split':'development'})
            else:result=experiment.generate(self.fixture,'full',route=='pattern')
            self.assertEqual(result['reason'],'native_ocr_conflict')
            if route!='reuse':self.assertEqual(bridge.validations,[])

    def test_malformed_native_cannot_be_ignored_for_valid_ocr(self):
        bridge=FixtureBridge(self.text.replace('CONSUMO ATIVO PONTA TE KWH','CONSUMO ATIVO PONTA TE KVA'),self.text)
        result=self.experiment(bridge).generate(self.fixture,'full')
        self.assertEqual(result['status'],'rejected')
        self.assertEqual(bridge.validations,[])

    def test_local_parser_cannot_bypass_numeric_guard(self):
        invoice=live.interpret_source(self.text,self.pattern)
        next(row for row in invoice['items'] if row['item_type']=='active_consumption')['amount']='1.00'
        bridge=FixtureBridge(self.text)
        with patch.object(live,'interpret_source',return_value=invoice):result=live.read_local('/synthetic',self.pattern,bridge)
        self.assertEqual(result['status'],'rejected')
        self.assertEqual(bridge.validations,[])

    def test_valid_generation_and_reuse_require_all_billing_receipts(self):
        experiment=self.experiment(FixtureBridge(self.text,self.text),pattern=self.pattern)
        generated=experiment.adaptive(self.fixture)
        self.assertEqual(generated['generation']['pattern_status'],'experimental_grounded_roundtrip_verified')
        reused=experiment.adaptive({**self.fixture,'split':'development'})
        self.assertEqual(reused['status'],'extracted')
        self.assertFalse(reused['llm_used'])
        self.assertEqual(reused['source_adapter'],live.VERSION)
        self.assertEqual(len(reused['billing_source_checks'][0]['bindings']),5)
        next(iter(experiment.patterns.values())).pop('billing_source_checks')
        with self.assertRaises(live.StopRun):experiment.adaptive({**self.fixture,'split':'development'})

    def test_pattern_omitting_a_billing_anchor_is_not_admitted(self):
        pattern=copy.deepcopy(self.pattern)
        pattern['rows']=[row for row in pattern['rows'] if row['component']!='energy_te']
        experiment=self.experiment(FixtureBridge(self.text),pattern=pattern)
        result=experiment.adaptive(self.fixture)
        self.assertEqual(result['generation']['pattern_status'],'rejected_untrusted_pattern')
        self.assertEqual(experiment.patterns,{})

    def test_receipts_do_not_store_observed_numeric_values(self):
        receipts=verify_billing_sources(self.invoice,self.evidence)
        encoded=json.dumps(receipts)
        for key in ['quantity','unit_price_taxed','amount','icms_amount']:
            self.assertNotIn('"'+key+'":',encoded)
        self.assertEqual(receipts[0]['coverage'],'synthetic_billed_demand_and_active_TE_TUSD_only')

    def test_no_pattern_or_reference_is_accepted_and_previous_guards_remain_mandatory(self):
        with self.assertRaises(TypeError):verify_billing_sources(self.invoice,self.evidence,reference=self.invoice)
        with self.assertRaises(TypeError):billing_rows(self.text,pattern=self.pattern)
        for mutation in ['consumer_unit','idle_demand','metered_demand']:
            invoice=copy.deepcopy(self.invoice)
            if mutation=='consumer_unit':invoice['consumer_unit']='999999'
            else:next(row for row in invoice['items'] if row['item_type']==mutation)['quantity']='999.000'
            bridge=FixtureBridge(self.text)
            result=self.experiment(bridge,invoice).generate(self.fixture,'full')
            self.assertEqual(result['status'],'rejected')
            self.assertEqual(bridge.validations,[])

    def test_reactive_and_overrun_rows_are_explicitly_outside_this_guard(self):
        invoice=copy.deepcopy(self.invoice)
        for kind,label in [('demand_overrun','DEMANDA DE ULTRAPASSAGEM UNICA'),('reactive_demand_excess','UFDR UNICA')]:
            row=copy.deepcopy(next(row for row in invoice['items'] if row['item_type']=='measured_demand'))
            row.update(item_type=kind,source_label=label,amount='1.00')
            invoice['items'].append(row)
        self.assertTrue(verify_billing_sources(invoice,self.evidence)[0]['complete'])

    def test_execute_and_evaluation_splits_remain_blocked(self):
        experiment=self.experiment(FixtureBridge(self.text))
        for split in ['evaluation','negative']:
            with self.assertRaises(live.StopRun):experiment.adaptive({**self.fixture,'split':split})
        with patch('sys.argv',['candidate','--execute']),contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(live.main(),1)
        self.assertIn('"external_calls": 0',output.getvalue())
        self.assertIn('"credentials_loaded": false',output.getvalue())


if __name__=='__main__':unittest.main()
