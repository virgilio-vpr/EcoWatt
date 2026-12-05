import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import extraction_poc_execute_grounded_v9 as live
from extraction_poc_optional_fixtures_v9 import cases,manual_pattern,ABSENCES
from extraction_poc_optional_grounding_v9 import optional_rows,verify_optional_sources,KINDS
from extraction_poc_patterns import REGULAR
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


class OptionalGroundingTest(unittest.TestCase):
    def setUp(self):
        self.cases=cases()
        self.case=self.cases[0]
        self.case['asset_sha256']='synthetic'
        self.absent=self.cases[2]
        self.invoice=copy.deepcopy(self.case['reference'])
        self.text='\n'.join(self.case['lines'])
        self.pattern=manual_pattern(self.case)
        self.evidence=[('text',{'status':'text','text':self.text})]
        self.temporary=tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.counter=0

    def experiment(self,bridge,invoice=None,pattern=None):
        raw={'status':'extracted','invoice':copy.deepcopy(self.invoice if invoice is None else invoice)}
        if pattern is not None:raw['pattern']=copy.deepcopy(pattern)
        client=SimpleNamespace(generate_candidate=lambda *args:{'status':'generated','value':copy.deepcopy(raw)})
        refs={row['id']:{'invoice':copy.deepcopy(row['reference'])} for row in self.cases}
        refs[self.case['id']]['invoice']['consumer_unit']='999999'
        data=SimpleNamespace(path=lambda row:Path('/synthetic'),part=lambda row:{'text':'mock'},references=refs)
        self.counter+=1
        return live.GroundedExperiment(data,bridge,Path(self.temporary.name)/str(self.counter),client,'offline-v9')

    def test_new_fixtures_do_not_call_observed_invoice_or_case_builders(self):
        with patch('extraction_poc_corpus_v2.cases',side_effect=AssertionError('observed cases forbidden')), \
             patch('extraction_poc_corpus_v2.invoice',side_effect=AssertionError('observed values forbidden')), \
             patch('extraction_poc_corpus.invoice',side_effect=AssertionError('observed values forbidden')):
            built=cases()
        self.assertEqual(len(built),18)
        self.assertEqual({row['split'] for row in built},{'generation','development'})
        self.assertEqual(sum(row['optional_present'] for row in built),12)
        self.assertEqual(len({row['id'] for row in built}),18)
        self.assertEqual({row['reactive_demand_alias'] for row in built},{'UFDR','DUR','DEMANDA REATIVA EXCEDENTE'})

    def test_all_new_fixtures_have_exact_source_bindings_or_explicit_absence(self):
        for case in self.cases:
            with self.subTest(document=case['id']):
                read=verify_optional_sources(case['reference'],[('text',{'status':'text','text':'\n'.join(case['lines'])})])[0]
                self.assertTrue(read['complete'])
                self.assertEqual(len(read['bindings']),(6 if case['modality']=='blue' else 5) if case['optional_present'] else 0)
                if not case['optional_present']:self.assertTrue(KINDS<=set(read['absent_groups']))

    def test_every_numeric_field_in_each_optional_kind_is_checked(self):
        for kind in KINDS:
            for field in REGULAR:
                invoice=copy.deepcopy(self.invoice)
                next(row for row in invoice['items'] if row['item_type']==kind)[field]={'quantity':'999.000','unit_price_taxed':'1.00000','tariff_rate':'1.00000','icms_rate':'0.1700'}.get(field,'1.00')
                original=copy.deepcopy(invoice)
                with self.subTest(kind=kind,field=field),self.assertRaisesRegex(ValueError,'source_optional_fields_mismatch'):
                    verify_optional_sources(invoice,self.evidence)
                self.assertEqual(invoice,original)

    def test_omitted_duplicated_and_swapped_optional_roles_are_rejected(self):
        for kind in KINDS:
            for mutation in ['omitted','duplicated','post','nature','component','unit']:
                invoice=copy.deepcopy(self.invoice)
                rows=invoice['items']; index=next(i for i,row in enumerate(rows) if row['item_type']==kind)
                if mutation=='omitted':rows.pop(index)
                elif mutation=='duplicated':rows.append(copy.deepcopy(rows[index]))
                else:rows[index][{'post':'time_slot','nature':'reactive_nature','component':'tariff_component','unit':'unit'}[mutation]]={'post':'unique','nature':'capacitive','component':'other','unit':'kWh' if kind!='reactive_energy_excess' else 'kW'}[mutation]
                with self.subTest(kind=kind,mutation=mutation),self.assertRaises(ValueError):verify_optional_sources(invoice,self.evidence)

    def test_absence_without_notice_is_unproven_and_does_not_become_zero(self):
        for notice in ABSENCES:
            text='\n'.join(line for line in self.absent['lines'] if line!=notice)
            with self.subTest(notice=notice),self.assertRaisesRegex(ValueError,'optional_presence_or_absence_unproven'):
                verify_optional_sources(self.absent['reference'],[('text',{'status':'text','text':text})])
        invoice=copy.deepcopy(self.absent['reference'])
        extra=copy.deepcopy(next(row for row in self.invoice['items'] if row['item_type']=='reactive_energy_excess'))
        for field in ['quantity','unit_price_taxed','tariff_rate','amount','pis_cofins_amount','icms_base','icms_rate','icms_amount']:
            extra[field]={'quantity':'0.000','unit_price_taxed':'0.00000','tariff_rate':'0.00000','icms_rate':'0.0000'}.get(field,'0.00')
        invoice['items'].append(extra)
        with self.assertRaises(ValueError):verify_optional_sources(invoice,[('text',{'status':'text','text':'\n'.join(self.absent['lines'])})])

    def test_presence_and_explicit_absence_of_same_group_conflict(self):
        for notice in ABSENCES:
            with self.subTest(notice=notice),self.assertRaisesRegex(ValueError,'optional_presence_absence_conflict'):
                optional_rows(self.text+'\n'+notice)

    def test_known_cosip_and_idle_absence_notices_cannot_contradict_source_rows(self):
        for label in ['COSIP - SAO PAULO - MUNICIPAL','DEMANDA LEI ESTADUAL 16.886/18']:
            changed=self.text.replace('TOTAL A PAGAR',label+'\n2,00 0,00 0,00 0% 0,00\nTOTAL A PAGAR')
            with self.subTest(label=label),self.assertRaisesRegex(ValueError,'optional_presence_absence_conflict'):optional_rows(changed)

    def test_unknown_duplicate_and_misplaced_notices_are_refused(self):
        source='\n'.join(self.absent['lines'])
        for changed in [source.replace(ABSENCES[0],'SEM OCORRENCIA FATURADA DE REATIVOS TALVEZ'),
                        source+'\n'+ABSENCES[0],source.replace(ABSENCES[0],'').replace('COLUNAS REGULARES',ABSENCES[0]+'\nCOLUNAS REGULARES')]:
            with self.assertRaises(ValueError):optional_rows(changed)

    def test_duplicate_demand_reactive_aliases_cannot_double_count_one_identity(self):
        read=optional_rows(self.text)
        row=next(row for row in read['rows'] if row['identity'][0]=='reactive_demand_excess')
        fragment='\n'.join(self.text.splitlines()[row['source_line']:row['value_line']+1]).replace('UFDR','DUR')
        with self.assertRaisesRegex(ValueError,'duplicate_source_optional_identity'):
            optional_rows(self.text.replace('TOTAL A PAGAR',fragment+'\nTOTAL A PAGAR'))

    def test_columns_and_fractional_rates_cannot_be_shifted_or_rounded(self):
        read=optional_rows(self.text)
        row=read['rows'][0]; lines=self.text.splitlines(); index=row['value_line']; tokens=lines[index].split()
        for values in [tokens[:-1],tokens+['1,00'],tokens[1:]+tokens[:1],['UNREADABLE']+tokens[1:]]:
            source='\n'.join(lines[:index]+[' '.join(values)]+lines[index+1:])
            with self.assertRaises(ValueError):optional_rows(source)
        tokens[read['columns'].index('icms_rate')]='18,1234%'
        source='\n'.join(lines[:index]+[' '.join(tokens)]+lines[index+1:])
        with self.assertRaisesRegex(ValueError,'optional_rate_precision_loss'):optional_rows(source)

    def test_unknown_posts_nature_units_and_out_of_table_charges_are_refused(self):
        for before,after in [('UFER PONTA INDU KWH','UFER PONTA INDU KW'),('UFER PONTA INDU','UFER PONTA CAP'),
                             ('UFDR FORA DE PONTA','UFDR MISTERIOSA'),('DEMANDA DE ULTRAPASSAGEM PONTA','DEMANDA DE ULTRAPASSAGEM UNICA X')]:
            text=self.text.replace(before,after); self.assertNotEqual(text,self.text)
            with self.assertRaises(ValueError):optional_rows(text)
        with self.assertRaises(ValueError):optional_rows(self.text+'\nUFDR PONTA KW 1,000 1,00000 1,00 0,00 1,00 18% 0,18 1,00000')

    def test_native_ocr_numeric_and_presence_conflicts_are_terminal(self):
        read=optional_rows(self.text); row=read['rows'][0]; lines=self.text.splitlines(); index=row['value_line']; values=lines[index].split(); values[0]='999,000'
        changed='\n'.join(lines[:index]+[' '.join(values)]+lines[index+1:])
        with self.assertRaisesRegex(ValueError,'native_ocr_conflict'):verify_optional_sources(self.invoice,self.evidence+[('ocr',{'status':'text','text':changed})])
        with self.assertRaisesRegex(ValueError,'native_ocr_conflict'):
            verify_optional_sources(self.invoice,self.evidence+[('ocr',{'status':'text','text':'\n'.join(self.absent['lines'])})])

    def test_partial_absence_evidence_requires_one_complete_source(self):
        source='\n'.join(self.absent['lines'])
        first=source.replace(ABSENCES[0],''); second=source.replace(ABSENCES[1],'')
        partial=[('text',{'status':'text','text':first}),('ocr',{'status':'text','text':second})]
        with self.assertRaisesRegex(ValueError,'optional_presence_or_absence_unproven'):verify_optional_sources(self.absent['reference'],partial)
        result=verify_optional_sources(self.absent['reference'],partial[:1]+[('ocr',{'status':'text','text':source})])
        self.assertEqual([row['complete'] for row in result],[False,True])

    def test_generated_tampering_is_blocked_in_full_pattern_and_fallback_before_php(self):
        for kind in KINDS:
            for mutation in ['quantity','omitted','duplicated']:
                invoice=copy.deepcopy(self.invoice); rows=invoice['items']; index=next(i for i,row in enumerate(rows) if row['item_type']==kind)
                if mutation=='quantity':rows[index]['quantity']='999.000'
                elif mutation=='omitted':rows.pop(index)
                else:rows.append(copy.deepcopy(rows[index]))
                for route in ['full','pattern','fallback']:
                    with self.subTest(kind=kind,mutation=mutation,route=route):
                        bridge=FixtureBridge(self.text)
                        experiment=self.experiment(bridge,invoice,self.pattern if route=='pattern' else None)
                        case=self.case if route!='fallback' else {**self.case,'split':'development'}
                        result=experiment.adaptive(case) if route=='fallback' else experiment.generate(case,'full',route=='pattern')
                        self.assertEqual(result['status'],'rejected'); self.assertEqual(bridge.validations,[]); self.assertEqual(experiment.patterns,{})

    def test_generation_reuses_positive_and_explicitly_absent_development(self):
        bridge=FixtureBridge(self.text)
        experiment=self.experiment(bridge,pattern=self.pattern)
        result=experiment.adaptive(self.case)
        self.assertEqual(result['generation']['pattern_status'],'experimental_grounded_roundtrip_verified')
        for case in [self.cases[1],self.absent]:
            bridge.text='\n'.join(case['lines'])
            reused=experiment.adaptive(case)
            self.assertEqual(reused['status'],'extracted'); self.assertFalse(reused['llm_used'])
            self.assertTrue(reused['optional_source_checks'][0]['complete'])
        next(iter(experiment.patterns.values())).pop('optional_source_checks')
        with self.assertRaises(live.StopRun):experiment.adaptive(self.absent)

    def test_pattern_omitting_optional_rows_and_local_parser_tampering_are_refused(self):
        pattern=copy.deepcopy(self.pattern)
        pattern['rows']=[row for row in pattern['rows'] if row['item_type']!='reactive_energy_excess']
        experiment=self.experiment(FixtureBridge(self.text),pattern=pattern)
        result=experiment.adaptive(self.case)
        self.assertEqual(result['generation']['pattern_status'],'rejected_untrusted_pattern'); self.assertEqual(experiment.patterns,{})
        invoice=live.interpret_source(self.text,self.pattern)
        next(row for row in invoice['items'] if row['item_type']=='demand_overrun')['amount']='1.00'
        bridge=FixtureBridge(self.text)
        with patch.object(live,'interpret_source',return_value=invoice):result=live.read_local('/synthetic',self.pattern,bridge)
        self.assertEqual(result['status'],'rejected'); self.assertEqual(bridge.validations,[])

    def test_reuse_conflict_never_calls_fallback(self):
        bridge=FixtureBridge(self.text,self.text)
        experiment=self.experiment(bridge,pattern=self.pattern); experiment.adaptive(self.case)
        bridge.ocr='\n'.join(self.absent['lines'])
        before=len(bridge.validations)
        with patch.object(experiment,'generate',side_effect=AssertionError('fallback forbidden')):result=experiment.adaptive(self.cases[1])
        self.assertEqual(result['reason'],'native_ocr_conflict'); self.assertEqual(len(bridge.validations),before)

    def test_legacy_generation_development_absence_notices_stay_supported(self):
        import extraction_poc_corpus_v2 as legacy
        selected=[row for row in legacy.cases() if row['split'] in ['generation','development']]
        self.assertEqual(len(selected),18)
        for row in selected:
            self.assertTrue(verify_optional_sources(row['reference'],[('text',{'status':'text','text':'\n'.join(row['lines'])})])[0]['complete'])

    def test_receipts_do_not_store_observed_values_and_accept_no_oracle(self):
        encoded=json.dumps(verify_optional_sources(self.invoice,self.evidence))
        self.assertNotIn('"quantity":',encoded); self.assertNotIn('"amount":',encoded)
        with self.assertRaises(TypeError):verify_optional_sources(self.invoice,self.evidence,reference=self.invoice)
        with self.assertRaises(TypeError):optional_rows(self.text,pattern=self.pattern)

    def test_split_ocr_tariff_is_rejected_without_joining_digits_or_php(self):
        case=next(row for row in self.cases if row['id']=='v9-optional-05-02')
        original='\n'.join(case['lines'])
        changed=original.replace('14,14558','14, 14558',1)
        self.assertNotEqual(changed,original)
        bridge=FixtureBridge(None,changed)
        raw={'status':'extracted','invoice':copy.deepcopy(case['reference'])}
        before=copy.deepcopy(raw)
        checked=live.grounded_sources(raw,[('ocr',{'status':'text','text':changed})],bridge)
        self.assertEqual(checked['status'],'rejected')
        self.assertEqual(checked['diagnostic'],'billing_source_column_count')
        self.assertEqual(bridge.validations,[])
        self.assertEqual(raw,before)

    def test_previous_guards_are_still_mandatory(self):
        for mutation in ['consumer_unit','metered_demand','active_consumption']:
            invoice=copy.deepcopy(self.invoice)
            if mutation=='consumer_unit':invoice['consumer_unit']='999999'
            else:next(row for row in invoice['items'] if row['item_type']==mutation)['quantity']='999.000'
            bridge=FixtureBridge(self.text)
            self.assertEqual(self.experiment(bridge,invoice).generate(self.case,'full')['status'],'rejected')
            self.assertEqual(bridge.validations,[])

    def test_execute_and_evaluation_splits_stay_blocked(self):
        experiment=self.experiment(FixtureBridge(self.text))
        for split in ['evaluation','negative']:
            with self.assertRaises(live.StopRun):experiment.adaptive({**self.case,'split':split})
        with patch('sys.argv',['candidate','--execute']),contextlib.redirect_stdout(io.StringIO()) as output:self.assertEqual(live.main(),1)
        self.assertIn('"external_calls": 0',output.getvalue()); self.assertIn('"credentials_loaded": false',output.getvalue())


if __name__=='__main__':unittest.main()
