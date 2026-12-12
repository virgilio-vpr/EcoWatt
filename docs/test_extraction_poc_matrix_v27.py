"""Finite mock protocol must stop on faults, preserve history and keep denominators."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import extraction_poc_comparative_v21
from extraction_poc_matrix_v27 import Oracle,run,reading_contract,validate_reading,oracle_reading,reading_score
from poc_test_support import HistoricalMatrixRoot
ROOT=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent
ASSETS=Path('/tmp/ecowatt-v22/assets')

class MatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        live_root=ROOT;fixture=HistoricalMatrixRoot(live_root)
        cls.addClassCleanup(lambda:globals().__setitem__('ROOT',live_root))
        cls.addClassCleanup(fixture.close)
        globals()['ROOT']=fixture.root
        # Recreate only the four generation/development fixtures if temporary assets expired.
        if not all((ASSETS/(d['id']+'.pdf')).is_file() for d in Oracle(ROOT).reference['documents']):
            from extraction_poc_final_corpus_v11 import cases
            from extraction_poc_corpus import asset
            ASSETS.mkdir(parents=True,exist_ok=True)
            selected={d['id']:d for d in Oracle(ROOT).reference['documents']}
            import hashlib
            for case in cases():
                if case['id'] not in selected:continue
                data,_=asset(case,ROOT/'backend/storage/ocr-local/bin/pdftoppm')
                if hashlib.sha256(data).hexdigest()!=selected[case['id']]['asset_sha256']:raise ValueError('test_fixture_changed')
                (ASSETS/(case['id']+'.pdf')).write_bytes(data)
    def simulate(self,fault=None):
        with tempfile.TemporaryDirectory() as folder:
            journal=Path(folder)/'journal.jsonl';transport=Oracle(ROOT,fault)
            report=run(ROOT,ASSETS,journal,transport)
            events=[json.loads(l) for l in journal.read_text().splitlines()]
            self.assertEqual(events[-1]['event'],'run_consumed')
            self.assertEqual(journal.stat().st_mode&0o777,0o600)
            self.assertEqual(report['ledger_sha256_before'],report['ledger_sha256_after'])
            self.assertEqual(len(transport.calls),report['mock_requests'])
            return report,events
    def test_complete_33_requests_16_cells(self):
        r,e=self.simulate();self.assertEqual((r['mock_requests'],r['completed_cells']),(33,16));self.assertEqual(r['external_calls'],0)
        self.assertFalse(r['ready']);self.assertFalse(r['location_provenance_verified'])
        self.assertEqual(sum(o['score'].get('cells',{}).get('expected',0) for o in r['outcomes']),604)
        self.assertEqual(sum(o['score'].get('expected_targets',0) for o in r['outcomes']),88)
    def test_timeout_consumes_journal_without_retry(self):
        def fault(op,c,p,r):
            if op=='generate':raise TimeoutError('mock_timeout')
            return r
        result,events=self.simulate(fault)
        self.assertEqual(result['mock_requests'],3);self.assertEqual(result['stop_reason'],'mock_timeout')
        self.assertFalse(events[-1]['completed'])
    def test_transport_exception_never_marks_completed(self):
        def fault(op,c,p,r):raise RuntimeError('mock_transport_failed')
        result,events=self.simulate(fault)
        self.assertEqual(result['mock_requests'],1);self.assertFalse(events[-1]['completed'])
    def test_metadata_failure_stops_once(self):
        r,_=self.simulate(lambda op,c,p,r:{**r,'http_status':503} if op=='metadata' else r)
        self.assertEqual(r['mock_requests'],1);self.assertEqual(r['status'],'stopped')
    def test_count_overflow_no_generation(self):
        r,_=self.simulate(lambda op,c,p,r:{**r,'input_tokens':12001} if op=='count' else r)
        self.assertEqual(r['mock_requests'],2)
    def test_bool_count_rejected(self):
        r,_=self.simulate(lambda op,c,p,r:{**r,'input_tokens':True} if op=='count' else r)
        self.assertEqual(r['stop_reason'],'input_tokens_outside_bound')
    def test_no_retry_on_generation_503(self):
        r,_=self.simulate(lambda op,c,p,r:{**r,'http_status':503} if op=='generate' else r)
        self.assertEqual((r['mock_requests'],r['completed_cells']),(3,0))
    def test_truncation_stops(self):
        r,_=self.simulate(lambda op,c,p,r:{**r,'finish_reason':'MAX_TOKENS'} if op=='generate' else r)
        self.assertEqual(r['stop_reason'],'completion_truncated_or_failed')
    def test_missing_thinking_usage_stops(self):
        def fault(op,c,p,r):
            if op=='generate':r['usage'].pop('thinking_tokens')
            return r
        r,_=self.simulate(fault);self.assertEqual(r['stop_reason'],'usage_missing_or_invalid')
    def test_thinking_counts_inside_output_cap(self):
        def fault(op,c,p,r):
            if op=='generate':r['usage']['thinking_tokens']=4000
            return r
        r,_=self.simulate(fault);self.assertEqual(r['stop_reason'],'usage_token_limit')
    def test_schema_failure_stops(self):
        def fault(op,c,p,r):
            if op=='generate':r['value']['rows'][0]['page']=True
            return r
        r,_=self.simulate(fault);self.assertEqual(r['status'],'stopped');self.assertEqual(r['completed_cells'],0)
    def test_sign_error_scored_not_accepted(self):
        def fault(op,c,p,r):
            if op=='generate' and c['task']=='reading':r['value']['rows'][-1]['values'][0]='31,41'
            return r
        r,_=self.simulate(fault);self.assertEqual(r['status'],'completed_with_rejections');self.assertEqual(r['scored_cells'],16)
        self.assertEqual(r['outcomes'][0]['score']['cells']['expected'],101)
        self.assertFalse(r['outcomes'][0]['invoice_admitted'])
    def test_abstention_keeps_cell_denominator(self):
        def fault(op,c,p,r):
            if op=='generate' and c['task']=='reading':r['value']={'status':'abstained','rows':[],'total_paid_literal':'','dmcr_literal':''}
            return r
        r,_=self.simulate(fault);self.assertEqual(r['outcomes'][0]['score']['cells']['expected'],101)
        self.assertEqual(r['outcomes'][0]['score']['cells']['correct'],0)
    def test_request_mutation_stops(self):
        def fault(op,c,p,r):
            if op=='count':p['injected']='changed'
            return r
        r,_=self.simulate(fault);self.assertEqual(r['stop_reason'],'request_mutated_during_transport')
    def test_no_live_transport_allowed(self):
        with self.assertRaises(ValueError):run(ROOT,ASSETS,Path('/tmp/not-created-v27'),lambda *a:None)
    def test_no_resume_after_success(self):
        with tempfile.TemporaryDirectory() as folder:
            journal=Path(folder)/'run';run(ROOT,ASSETS,journal,Oracle(ROOT));second=Oracle(ROOT)
            with self.assertRaises(FileExistsError):run(ROOT,ASSETS,journal,second)
            self.assertEqual(second.calls,[])
    def test_request_never_contains_answer_key(self):
        def inspect(op,c,p,r):
            raw=json.dumps(p)
            for key in ['expected_classification','literal_values','domain_attribution','rule_registry']:self.assertNotIn(key,raw)
            return r
        self.simulate(inspect)
    def test_wrong_ufer_class_is_rejected_not_repaired(self):
        def fault(op,c,p,r):
            if op=='generate' and c['task']=='classification':
                row=next((x for x in r['value']['rows'] if x['item_type']=='reactive_energy_excess'),None)
                if row:row['item_type']='active_consumption'
            return r
        r,_=self.simulate(fault);self.assertEqual(r['status'],'completed_with_rejections');self.assertEqual(r['mock_requests'],33)
        self.assertTrue(any(o['score'].get('rejection_reason')=='source_role_conflict' for o in r['outcomes']))
    def test_bad_pdf_content_still_measures_text_pair(self):
        def fault(op,c,p,r):
            if op=='generate' and c['arm']=='A':r['value']['rows'][0]['values'][0]='999999,000'
            return r
        r,_=self.simulate(fault)
        self.assertEqual(r['mock_requests'],33);self.assertEqual(r['scored_cells'],16)
        self.assertEqual(r['outcomes'][0]['cell']['arm'],'A');self.assertFalse(r['outcomes'][0]['score']['all_exact'])
        self.assertEqual(r['outcomes'][1]['cell']['arm'],'B');self.assertTrue(r['outcomes'][1]['score']['all_exact'])
    def test_dmcr_not_a_billing_row(self):
        visual=next(iter(Oracle(ROOT).visual.values()));reply=oracle_reading(visual)
        reply['rows'][0]['label']=visual['dmcr_literal']
        self.assertFalse(reading_score(visual['id'],visual,reply)['all_exact'])
    def test_column_swap_rejected(self):
        reply=oracle_reading(next(iter(Oracle(ROOT).visual.values())));reply['rows'][0]['columns'].reverse()
        with self.assertRaises(ValueError):validate_reading(reply,reading_contract())
    def test_page_two_rejected(self):
        reply=oracle_reading(next(iter(Oracle(ROOT).visual.values())));reply['rows'][0]['page']=2
        with self.assertRaises(ValueError):validate_reading(reply,reading_contract())
    def test_journal_hash_chain(self):
        from extraction_poc_matrix_v27 import digest
        _,events=self.simulate();previous='0'*64
        for event in events:
            self.assertEqual(event['previous_sha256'],previous);current=event.pop('sha256');self.assertEqual(digest(event),current);previous=current
if __name__=='__main__':unittest.main()
