import contextlib
import copy
import io
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import extraction_poc_corpus_v2 as corpus
import extraction_poc_execute_grounded_v6 as live
from extraction_poc_technical_grounding_v6 import technical_rows, verify_technical_sources
from extraction_poc_offline_v2 import manual_pattern_v2
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


class TechnicalGroundingTest(unittest.TestCase):
    def setUp(self):
        self.fixture = next(row for row in corpus.cases() if row['id'] == 'v2-family-04-case-01')
        self.fixture['asset_sha256'] = 'synthetic'
        self.invoice = copy.deepcopy(self.fixture['reference'])
        self.text = '\n'.join(self.fixture['lines'])
        self.pattern = manual_pattern_v2(self.fixture)
        self.evidence = [('text', {'status':'text','text':self.text})]
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.counter = 0

    def experiment(self, bridge, invoice=None, pattern=None):
        raw = {'status':'extracted', 'invoice':copy.deepcopy(self.invoice if invoice is None else invoice)}
        if pattern is not None: raw['pattern'] = pattern
        client = SimpleNamespace(generate_candidate=lambda *args: {'status':'generated', 'value':copy.deepcopy(raw)})
        # A wrong scoring reference must have no influence on admission.
        reference = copy.deepcopy(self.invoice)
        reference['total_paid'] = '1.00'
        data = SimpleNamespace(path=lambda row:Path('/synthetic'), part=lambda row:{'text':'mock'},
                               references={self.fixture['id']:{'invoice':reference}})
        self.counter += 1
        return live.GroundedExperiment(data,bridge,Path(self.temporary.name)/str(self.counter),client,'offline-v6')

    def test_all_generation_development_sources_have_exact_independent_meter_bindings(self):
        cases = [row for row in corpus.cases() if row['split'] in ['generation','development']]
        self.assertEqual(len(cases),18)
        for case in cases:
            with self.subTest(document=case['id']):
                receipts = verify_technical_sources(case['reference'], [('text',{'status':'text','text':'\n'.join(case['lines'])})])
                self.assertEqual(len(receipts[0]['bindings']),2)
                self.assertTrue(receipts[0]['complete'])
                self.assertEqual(len(receipts[0]['excluded_dmcr_lines']),1)

    def test_exact_quantity_and_reordered_items_bind_without_mutation(self):
        original = copy.deepcopy(self.invoice)
        self.invoice['items'].reverse()
        receipts = verify_technical_sources(self.invoice,self.evidence)
        self.assertEqual(len(receipts[0]['bindings']),2)
        self.assertEqual(list(reversed(self.invoice['items'])),original['items'])
        self.assertEqual({row['anchor'] for row in receipts[0]['bindings']},{'DEMANDA PONTA','DEMANDA F PONTA INDU'})

    def test_invented_intermediate_or_dmcr_quantity_omission_duplication_and_post_swap_are_refused(self):
        for mutation in ['invented','intermediate','dmcr','omitted','duplicated','swapped','reclassified']:
            invoice = copy.deepcopy(self.invoice)
            rows = invoice['items']
            index = next(i for i,row in enumerate(rows) if row['item_type']=='metered_demand')
            if mutation in ['invented','intermediate','dmcr']:
                rows[index]['quantity'] = {'invented':'999.000','intermediate':'100.000','dmcr':'1.250'}[mutation]
            elif mutation=='omitted': rows.pop(index)
            elif mutation=='duplicated': rows.append(copy.deepcopy(rows[index]))
            elif mutation=='reclassified': rows[index]['item_type']='measured_demand'
            else:
                for row in rows:
                    if row['item_type']=='metered_demand': row['time_slot']='peak' if row['time_slot']=='off_peak' else 'off_peak'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                verify_technical_sources(invoice,self.evidence)

    def test_prices_taxes_units_and_nature_are_not_allowed_on_technical_readings(self):
        for field,value in [('unit_price_taxed','1.00000'),('tariff_rate','1.00000'),('amount','1.00'),
                            ('pis_cofins_amount','1.00'),('icms_base','1.00'),('icms_rate','0.1800'),
                            ('icms_amount','1.00'),('unit','kWh'),('reactive_nature','inductive'),('source_label','DMCR')]:
            invoice=copy.deepcopy(self.invoice)
            next(row for row in invoice['items'] if row['item_type']=='metered_demand')[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):verify_technical_sources(invoice,self.evidence)

    def test_source_duplicate_missing_or_unsupported_post_and_extra_tokens_are_refused(self):
        lines=self.text.splitlines()
        index=next(i for i,line in enumerate(lines) if line.startswith('0000000 DEMANDA PONTA'))
        variants=[lines[:index]+lines[index+1:], lines[:index]+[lines[index]]+lines[index:],
                  [line.replace('DEMANDA PONTA 100','DEMANDA DESCONHECIDA 100') for line in lines],
                  [line+' 1,000' if i==index else line for i,line in enumerate(lines)],
                  [line.replace('0,10000','INVALID') if i==index else line for i,line in enumerate(lines)],
                  [line.replace('0,10000','0,1000') if i==index else line for i,line in enumerate(lines)]]
        for variant in variants:
            with self.subTest(source=variant[index]),self.assertRaises(ValueError):
                verify_technical_sources(self.invoice,[('text',{'status':'text','text':'\n'.join(variant)})])

    def test_memory_heading_and_location_are_required_without_treating_missing_as_zero(self):
        heading='REGISTROS TECNICOS V2 - SEM EFEITO NO TOTAL'
        for text in [self.text.replace(heading,''),self.text+'\n'+heading,
                     self.text.replace(heading,'SEM OCORRENCIA FATURADA'),
                     '\n'.join(line for line in self.text.splitlines() if not line.startswith('0000000 '))]:
            with self.subTest(source=text[:25]),self.assertRaises(ValueError):
                verify_technical_sources(self.invoice,[('text',{'status':'text','text':text})])

    def test_partial_native_can_be_completed_by_full_ocr_and_conflicting_partial_cannot(self):
        native='\n'.join(line for line in self.text.splitlines() if '0000000 DEMANDA PONTA' not in line)
        receipts=verify_technical_sources(self.invoice,[('text',{'status':'text','text':native}),('ocr',{'status':'text','text':self.text})])
        self.assertEqual([len(row['bindings']) for row in receipts],[1,2])
        self.assertEqual([row['complete'] for row in receipts],[False,True])
        off=next(row['quantity'] for row in self.invoice['items'] if row['item_type']=='metered_demand' and row['time_slot']=='off_peak')
        changed=native.replace(off.replace('.',','),'999,000')
        self.assertNotEqual(native,changed)
        with self.assertRaisesRegex(ValueError,'native_ocr_conflict'):
            verify_technical_sources(self.invoice,[('text',{'status':'text','text':changed}),('ocr',{'status':'text','text':self.text})])

    def test_two_incomplete_layers_are_not_silently_combined_into_full_evidence(self):
        native='\n'.join(line for line in self.text.splitlines() if '0000000 DEMANDA PONTA' not in line)
        ocr='\n'.join(line for line in self.text.splitlines() if '0000000 DEMANDA F PONTA' not in line)
        with self.assertRaisesRegex(ValueError,'complete_technical_source_required'):
            verify_technical_sources(self.invoice,[('text',{'status':'text','text':native}),('ocr',{'status':'text','text':ocr})])

    def test_ocr_decimal_spelling_is_supported_without_rounding_or_digit_repairs(self):
        text='REGISTROS TECNICOS V2 - SEM EFEITO NO TOTAL\n0000000 DEMANDA PONTA 100 200 0.10000 12.345\n0000000 DEMANDA F PONTA INDU 100 200 0.10000 67.890'
        self.assertEqual([row['quantity'] for row in technical_rows(text,True)['rows']],['12.345','67.890'])
        for changed in [text.replace('12.345','12.34'),text.replace('12.345','I2.345')]:
            with self.assertRaises(ValueError):technical_rows(changed,True)
        with self.assertRaises(ValueError):technical_rows(text,False)

    def test_known_dmcr_note_is_excluded_and_alternate_dmcr_or_billed_rows_are_refused(self):
        self.assertEqual(len(technical_rows(self.text)['rows']),2)
        changed=self.text.replace('DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA','DMCR 3,000 17,00000 51,00')
        with self.assertRaises(ValueError):technical_rows(changed)

    def test_no_reference_or_pattern_is_accepted_by_technical_gate(self):
        with self.assertRaises(TypeError):verify_technical_sources(self.invoice,self.evidence,reference=self.invoice)
        with self.assertRaises(TypeError):technical_rows(self.text,pattern=self.pattern)

    def test_tampered_technical_quantity_is_blocked_in_full_pattern_and_fallback_before_php(self):
        invoice=copy.deepcopy(self.invoice)
        next(row for row in invoice['items'] if row['item_type']=='metered_demand')['quantity']='999.000'
        original=copy.deepcopy(invoice)
        for route in ['full','pattern','fallback']:
            bridge=FixtureBridge(self.text)
            experiment=self.experiment(bridge,invoice,self.pattern if route=='pattern' else None)
            case=self.fixture if route!='fallback' else {**self.fixture,'split':'development'}
            result=experiment.adaptive(case) if route=='fallback' else experiment.generate(case,'full',route=='pattern')
            self.assertEqual(result['status'],'rejected')
            self.assertEqual(result['diagnostic'],'technical_source_fields_mismatch')
            self.assertEqual(bridge.validations,[])
            self.assertEqual(experiment.patterns,{})
        self.assertEqual(invoice,original)

    def test_missing_duplicate_and_swapped_metered_items_are_blocked_across_generated_routes(self):
        for mutation in ['missing','duplicate','swapped']:
            invoice=copy.deepcopy(self.invoice)
            rows=invoice['items']
            index=next(i for i,row in enumerate(rows) if row['item_type']=='metered_demand')
            if mutation=='missing': rows.pop(index)
            elif mutation=='duplicate': rows.append(copy.deepcopy(rows[index]))
            else:
                for row in rows:
                    if row['item_type']=='metered_demand': row['time_slot']='peak' if row['time_slot']=='off_peak' else 'off_peak'
            for route in ['full','pattern','fallback']:
                with self.subTest(mutation=mutation,route=route):
                    bridge=FixtureBridge(self.text)
                    experiment=self.experiment(bridge,invoice,self.pattern if route=='pattern' else None)
                    case=self.fixture if route!='fallback' else {**self.fixture,'split':'development'}
                    result=experiment.adaptive(case) if route=='fallback' else experiment.generate(case,'full',route=='pattern')
                    self.assertEqual(result['status'],'rejected')
                    self.assertEqual(bridge.validations,[])
                    self.assertEqual(experiment.patterns,{})

    def test_malformed_native_reading_cannot_be_ignored_in_favor_of_ocr(self):
        broken=self.text.replace('0,10000','UNREADABLE',1)
        bridge=FixtureBridge(broken,self.text)
        result=self.experiment(bridge).generate(self.fixture,'full')
        self.assertEqual(result['status'],'rejected')
        self.assertEqual(bridge.validations,[])

    def test_source_technical_conflict_blocks_all_generated_routes_before_php(self):
        reading=next(row['quantity'] for row in self.invoice['items'] if row['item_type']=='metered_demand' and row['time_slot']=='peak')
        changed=self.text.replace('0,10000 '+reading.replace('.',','),'0,10000 999,000')
        self.assertNotEqual(changed,self.text)
        for route in ['full','pattern','fallback']:
            bridge=FixtureBridge(self.text,changed)
            experiment=self.experiment(bridge,pattern=self.pattern if route=='pattern' else None)
            case=self.fixture if route!='fallback' else {**self.fixture,'split':'development'}
            result=experiment.adaptive(case) if route=='fallback' else experiment.generate(case,'full',route=='pattern')
            self.assertEqual(result['reason'],'native_ocr_conflict')
            self.assertEqual(bridge.validations,[])

    def test_pattern_generation_and_reuse_require_technical_receipts(self):
        experiment=self.experiment(FixtureBridge(self.text,self.text),pattern=self.pattern)
        result=experiment.adaptive(self.fixture)
        self.assertEqual(result['status'],'extracted')
        self.assertEqual(result['generation']['pattern_status'],'experimental_grounded_roundtrip_verified')
        reused=experiment.adaptive({**self.fixture,'split':'development'})
        self.assertFalse(reused['llm_used'])
        self.assertEqual(reused['source_adapter'],live.VERSION)
        self.assertTrue(reused['technical_source_checks'])
        next(iter(experiment.patterns.values())).pop('technical_source_checks')
        with self.assertRaises(live.StopRun):experiment.adaptive({**self.fixture,'split':'development'})

    def test_local_parser_cannot_bypass_independent_technical_guard(self):
        invoice=live.interpret_source(self.text,self.pattern)
        next(row for row in invoice['items'] if row['item_type']=='metered_demand')['quantity']='999.000'
        bridge=FixtureBridge(self.text)
        with patch.object(live,'interpret_source',return_value=invoice):result=live.read_local('/synthetic',self.pattern,bridge)
        self.assertEqual(result['status'],'rejected')
        self.assertEqual(bridge.validations,[])

    def test_pattern_omitting_metered_row_is_not_admitted(self):
        pattern=copy.deepcopy(self.pattern)
        pattern['metered']=pattern['metered'][:1]
        experiment=self.experiment(FixtureBridge(self.text),pattern=pattern)
        result=experiment.adaptive(self.fixture)
        self.assertEqual(result['generation']['pattern_status'],'rejected_untrusted_pattern')
        self.assertEqual(experiment.patterns,{})

    def test_local_source_conflict_forbids_fallback(self):
        experiment=self.experiment(FixtureBridge(self.text,self.text),pattern=self.pattern)
        experiment.adaptive(self.fixture)
        reading=next(row['quantity'] for row in self.invoice['items'] if row['item_type']=='metered_demand' and row['time_slot']=='peak')
        changed=self.text.replace('0,10000 '+reading.replace('.',','),'0,10000 999,000')
        experiment.bridge.ocr=changed
        with patch.object(experiment,'generate',side_effect=AssertionError('fallback forbidden')):
            result=experiment.adaptive({**self.fixture,'split':'development'})
        self.assertEqual(result['reason'],'native_ocr_conflict')

    def test_v5_charge_guard_is_still_mandatory_before_php(self):
        invoice=copy.deepcopy(self.invoice)
        next(row for row in invoice['items'] if row['item_type']=='idle_demand')['quantity']='1316.610'
        bridge=FixtureBridge(self.text)
        result=self.experiment(bridge,invoice).generate(self.fixture,'full')
        self.assertEqual(result['status'],'rejected')
        self.assertEqual(bridge.validations,[])

    def test_uncovered_header_is_still_not_claimed_as_source_verified(self):
        invoice=copy.deepcopy(self.invoice)
        invoice['consumer_unit']='999999'
        result=self.experiment(FixtureBridge(self.text),invoice).generate(self.fixture,'full')
        self.assertEqual(result['status'],'extracted')
        self.assertEqual(result['technical_source_checks'][0]['coverage'],'synthetic_meter_memory_peak_off_peak_only')

    def test_execute_remains_blocked_before_credentials(self):
        with patch('sys.argv',['candidate','--execute']),contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(live.main(),1)
        self.assertIn('"external_calls": 0',output.getvalue())
        self.assertIn('"credentials_loaded": false',output.getvalue())


if __name__=='__main__':unittest.main()
