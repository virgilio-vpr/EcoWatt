import copy
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from extraction_poc_wire_v12 import COLUMNS, expand, pack, request_payload, parse_provider_response
from extraction_poc_contract import validate_extraction
from extraction_poc_execute_offline_v12 import OfflineExperiment
from extraction_poc_measure_v12 import measured
from extraction_poc_metrics_v12 import assess
from extraction_poc_execute_guarded_v11 import grounded_sources
from extraction_poc_optional_fixtures_v9 import cases, manual_pattern
from extraction_poc_final_corpus_v11 import cases as gen_dev_cases
from extraction_poc_runtime import StopRun
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


class WireTest(unittest.TestCase):
    def setUp(self):
        self.case = cases()[0]
        self.raw = {'status': 'extracted', 'invoice': self.case['reference']}
        self.wire = pack(self.raw)

    def test_mapping_preserves_exact_strings_nulls_and_credit_sign(self):
        self.assertEqual(expand(self.wire), self.raw)
        self.assertLess(len(json.dumps(self.wire)), len(json.dumps(self.raw)))
        self.assertEqual(len(self.wire['invoice']['items'][0]), 14)
        for case in gen_dev_cases():
            if case['split'] not in ['generation', 'development']:
                continue
            raw = {'status': 'extracted', 'invoice': case['reference']}
            self.assertEqual(expand(pack(raw)), raw)
            validate_extraction(expand(pack(raw)))

    def test_missing_extra_or_numeric_cells_cannot_be_silently_fixed(self):
        for mutation in ['missing', 'extra', 'number']:
            wire = copy.deepcopy(self.wire)
            if mutation == 'missing':
                wire['invoice']['items'][0].pop()
            elif mutation == 'extra':
                wire['invoice']['items'][0].append(None)
            else:
                wire['invoice']['items'][0][4] = 1.234
            with self.assertRaises(ValueError):
                expand(wire)

    def test_invalid_decimals_are_preserved_then_rejected(self):
        for value in ['1.23', '1,234', '1.234 kW', '1.2349']:
            wire = copy.deepcopy(self.wire)
            wire['invoice']['items'][0][COLUMNS.index('quantity')] = value
            expanded = expand(wire)
            self.assertEqual(expanded['invoice']['items'][0]['quantity'], value)
            with self.assertRaises(ValueError):
                validate_extraction(expanded)

    def test_swapped_cells_and_unknown_fields_never_reach_php(self):
        for kind in ['shift', 'omit', 'duplicate', 'invent']:
            wire = copy.deepcopy(self.wire)
            rows = wire['invoice']['items']
            index = next(i for i, row in enumerate(rows) if row[0] == 'active_consumption')
            if kind == 'shift':
                rows[index][4], rows[index][6] = rows[index][6], rows[index][4]
            elif kind == 'omit':
                rows.pop(index)
            elif kind == 'duplicate':
                rows.append(copy.deepcopy(rows[index]))
            else:
                rows[index][4] = '999.000'
            bridge = FixtureBridge('\n'.join(self.case['lines']))
            checked = grounded_sources(expand(wire), [('text', {'status': 'text', 'text': '\n'.join(self.case['lines'])})], bridge)
            self.assertEqual(checked['status'], 'rejected', kind)
            self.assertEqual(bridge.validations, [], kind)
        invalid = copy.deepcopy(self.raw)
        invalid['invoice']['items'][0]['extra'] = 'ignored?'
        with self.assertRaises(ValueError):
            pack(invalid)

    def test_invented_idle_quantity_is_not_repaired(self):
        case = next(c for c in gen_dev_cases() if c['split'] == 'generation' and c['modality'] == 'green')
        raw = {'status': 'extracted', 'invoice': copy.deepcopy(case['reference'])}
        row = next(r for r in raw['invoice']['items'] if r['item_type'] == 'idle_demand')
        row['quantity'] = '1316.610'
        bridge = FixtureBridge('\n'.join(case['lines']))
        value = expand(pack(raw))
        self.assertEqual(next(r for r in value['invoice']['items'] if r['item_type'] == 'idle_demand')['quantity'], '1316.610')
        checked = grounded_sources(value, [('text', {'status': 'text', 'text': '\n'.join(case['lines'])})], bridge)
        self.assertEqual(checked['status'], 'rejected')
        self.assertEqual(bridge.validations, [])

    def test_payload_keeps_envelopes_and_explicit_per_role_rules(self):
        for pattern in [False, True]:
            payload, upper = request_payload({'text': 'synthetic'}, 560, pattern)
            self.assertLessEqual(upper, 12000)
            self.assertEqual(payload['generationConfig']['maxOutputTokens'], 4000)
            text = payload['contents'][0]['parts'][0]['text']
            self.assertIn('active_consumption SEMPRE peak/off_peak', text)
            self.assertIn('metered_demand e memoria tecnica', text)
            self.assertIn('14 celulas', text)
        with self.assertRaises(ValueError):
            request_payload({'text': 'synthetic'}, 12000, True)

    def test_generation_pattern_and_rejection_keep_original_contract(self):
        raw = {**copy.deepcopy(self.raw), 'pattern': manual_pattern(self.case)}
        self.assertEqual(expand(pack(raw, True), True), raw)
        validate_extraction(expand(pack(raw, True), True), True)
        self.assertEqual(expand({'status': 'rejected', 'invoice': None}), {'status': 'rejected', 'invoice': None})
        with self.assertRaises(ValueError):
            validate_extraction({'status': 'rejected', 'invoice': self.raw['invoice']})

    def test_transport_preserves_finish_reason_without_accepting_truncated_output(self):
        response={'candidates':[{'finishReason':'MAX_TOKENS','content':{'parts':[{'text':'{incomplete'}]}}],
                  'usageMetadata':{'candidatesTokenCount':3984}}
        parsed=parse_provider_response(response)
        self.assertEqual(parsed['finish_reason'],'MAX_TOKENS')
        self.assertNotIn('value',parsed)
        self.assertEqual(parsed['usage']['candidatesTokenCount'],3984)
        response['candidates'][0]={'finishReason':'STOP','content':{'parts':[{'text':'{"status":"rejected","invoice":null}'}]}}
        self.assertEqual(parse_provider_response(response)['status'],'generated')
        response['usageMetadata']['promptTokenCount']=12001
        self.assertEqual(parse_provider_response(response)['status'],'input_bound_exceeded')


class MeasurementTest(unittest.TestCase):
    def test_reference_alignment_and_financial_are_outside_interval(self):
        state = {'active': False}
        class Interval:
            def __init__(self): state['active'] = True
            def stop(self):
                state['active'] = False
                return {'estimated_local_equivalent_usd': '0.00'}
        class Reference(dict):
            def __getitem__(self, key):
                if state['active']: raise AssertionError('reference inside extraction')
                return super().__getitem__(key)
        case = {**cases()[0], 'expected_status':'accept', 'condition':'fixture_known'}
        delegate = SimpleNamespace(calls=[], observations=[], deadline=None)
        def financial(mode, **values):
            self.assertEqual(mode, 'financial')
            self.assertFalse(state['active'])
            return {'status':'calculated','reference':'snapshot','observed':'snapshot'}
        transport = SimpleNamespace(delegate=delegate, cache={}, call=financial)
        experiment = SimpleNamespace(bridge=transport, client=SimpleNamespace(deadline=None), allow_case=lambda case:True,
                                     generate=lambda case, arm: {'status':'extracted','invoice':case['reference'],'llm_used':True})
        with patch('extraction_poc_measure_v12.ResourceInterval', Interval), patch('extraction_poc_measure_v12.normalized_snapshot', lambda snapshot, invoice:snapshot):
            row = measured(experiment, case, 'full', Reference(invoice=case['reference']))
        self.assertTrue(row['resources']['reference_alignment_excluded'])
        self.assertIsNone(delegate.deadline)
        self.assertIs(experiment.bridge, transport)

    def test_executor_never_reads_expected_reference_and_blocks_evaluation(self):
        case = cases()[0]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'source.pdf'
            path.write_bytes(b'%PDF-1.4\n/Type /Page /Parent 1 0 R\n%%EOF\n')
            class Data:
                def part(self, case): return {'text':'synthetic'}
                def path(self, case): return path
                @property
                def references(self): raise AssertionError('reference entered executor')
            bridge = FixtureBridge('\n'.join(case['lines']))
            client = SimpleNamespace(generate_candidate=lambda *args: {'status':'generated','value':pack({'status':'extracted','invoice':case['reference']})})
            experiment = OfflineExperiment(Data(), bridge, Path(folder)/'runtime', client, 'fixture')
            self.assertEqual(experiment.generate(case, 'full')['status'], 'extracted')
            with self.assertRaises(StopRun):
                experiment.generate({**case, 'split':'evaluation'}, 'full')

    def test_compact_generation_keeps_native_ocr_conflict_before_php(self):
        case=cases()[0]
        text='\n'.join(case['lines'])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'source.pdf'
            path.write_bytes(b'%PDF-1.4\n/Type /Page /XObject\n%%EOF\n')
            bridge=FixtureBridge(text,text.replace('0,41250','0,41251',1))
            data=SimpleNamespace(part=lambda case:{'text':'synthetic'},path=lambda case:path)
            client=SimpleNamespace(generate_candidate=lambda *args:{'status':'generated','value':pack({'status':'extracted','invoice':case['reference']})})
            experiment=OfflineExperiment(data,bridge,Path(folder)/'runtime',client,'fixture')
            result=experiment.generate(case,'full')
            self.assertEqual(result['status'],'rejected')
            self.assertEqual(bridge.validations,[])


class ReportingTest(unittest.TestCase):
    def setUp(self):
        self.documents = [{'id':str(i), 'split':'generation' if i<6 else 'development' if i<18 else 'evaluation' if i<48 else 'negative',
                           'format':'native_pdf','modality':'blue','condition':'known_layout' if 18<=i<36 else 'new_layout'} for i in range(60)]

    def rows(self, arm, count=60, clean=True):
        result=[]
        for case in self.documents[:count]:
            accepted=case['split']!='negative'
            llm=arm=='full' or case['split']=='generation'
            obs={'expected_fields':1,'exact_fields':1,'by_field':{'quantity':{'expected':1,'exact':1}},'exact_match':accepted}
            result.append({'document_id':case['id'],'arm':arm,**{k:case[k] for k in ['split','format','modality','condition']},
                           'result':{'llm_used':llm},'accepted':accepted,'scoring':{'critical_silent_error':False},
                           'prevalidation':obs,'postvalidation':obs,'financial':{'all_outputs_equal_by_identity':True} if accepted else None,
                           'wall_ms':100,'resources':{'reference_alignment_excluded':clean,'financial_oracle_excluded':clean,'estimated_local_equivalent_usd':'0.00001'}})
        return result

    def attempts(self, rows):
        return [{'arm':r['arm'],'method':'generateContent','result':{'status':'generated'}} for r in rows if r['result']['llm_used']]

    def test_empty_or_partial_arms_do_not_approve_coverage_time_or_cost(self):
        rows=self.rows('full')+self.rows('adaptive',13)
        report=assess(rows,self.documents,self.attempts(rows),{'estimated_local_equivalent_usd':'0.00001'})
        adaptive=report['arms']['adaptive']
        self.assertEqual(adaptive['checks']['coverage']['status'],'not_measured')
        self.assertEqual(adaptive['checks']['cost']['status'],'inconclusive')
        self.assertEqual(adaptive['checks']['time']['status'],'inconclusive')
        self.assertIsNone(report['cost_ratio'])
        self.assertFalse(report['arms']['current']['all_checks_passed'])

    def test_reference_polluted_intervals_cannot_approve_time_or_cost(self):
        rows=self.rows('full',clean=False)+self.rows('adaptive',clean=False)
        report=assess(rows,self.documents,self.attempts(rows),{'estimated_local_equivalent_usd':'0.00001'})
        self.assertIsNone(report['cost_ratio'])
        self.assertEqual(report['arms']['full']['checks']['time']['status'],'inconclusive')

    def test_complete_clean_comparison_can_pass_without_auto_architecture_decision(self):
        rows=self.rows('full')+self.rows('adaptive')
        report=assess(rows,self.documents,self.attempts(rows),{'estimated_local_equivalent_usd':'0.00001'})
        self.assertTrue(report['arms']['adaptive']['all_checks_passed'])
        self.assertFalse(report['architecture_approved'])
        self.assertFalse(report['task_13_2_complete'])

    def test_duplicate_or_relabelled_rows_cannot_fill_denominators(self):
        rows=self.rows('full',1)
        with self.assertRaises(ValueError): assess(rows+rows,self.documents,[])
        rows[0]['split']='evaluation'
        with self.assertRaises(ValueError): assess(rows,self.documents,[])

    def test_small_bad_stratum_cannot_hide_in_global_precision(self):
        rows=self.rows('full')
        evaluation=[r for r in rows if r['split']=='evaluation']
        for row in evaluation:
            row['prevalidation']={'expected_fields':1000,'exact_fields':1000,'by_field':{'quantity':{'expected':1000,'exact':1000}},'exact_match':True}
        bad=evaluation[0]
        bad['format']='jpeg'
        self.documents[int(bad['document_id'])]['format']='jpeg'
        bad['prevalidation']={'expected_fields':1,'exact_fields':0,'by_field':{'quantity':{'expected':1,'exact':0}},'exact_match':False}
        report=assess(rows,self.documents,self.attempts(rows),{'estimated_local_equivalent_usd':'0.00'})
        self.assertEqual(report['arms']['full']['checks']['precision']['status'],'failed')

    def test_unresolved_reservation_or_missing_telemetry_prevents_cost_approval(self):
        rows=self.rows('full')+self.rows('adaptive')
        attempts=self.attempts(rows);attempts[0]['result']=None
        report=assess(rows,self.documents,attempts,{'estimated_local_equivalent_usd':'0.00'})
        self.assertIsNone(report['cost_ratio'])
        report=assess(rows,self.documents,self.attempts(rows),None)
        self.assertIsNone(report['cost_ratio'])


if __name__=='__main__': unittest.main()
