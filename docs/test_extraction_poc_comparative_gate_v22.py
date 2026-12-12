"""Reject fabricated provenance, malformed task outputs and budget escapes."""
import copy
import json
from pathlib import Path
import unittest
from extraction_poc_comparative_v21 import source_record
from extraction_poc_comparative_gate_v22 import validate_reading, validate_classification, semantic_score, reserve, schema_check

class GateTests(unittest.TestCase):
    def setUp(self):
        self.contracts = json.loads(Path(__file__).with_name('phase-13.2-comparative-contracts-v21.json').read_text())
        self.source = source_record('UFER PONTA INDU KWH\n16,437', 'a'*64, 'text')
        self.row = {'evidence_id':'text:p1:l0','item_type':'reactive_energy_excess',
                    'nature':'inductive','slot':'peak','component':'energy_te'}
        self.value = {'status':'classified','rows':[self.row]}
    def check(self, value):
        return validate_classification(value, self.source, self.contracts['classification']['schema'])
    def test_grounded_classification(self): self.check(self.value)
    def test_fabricated_id(self):
        self.row['evidence_id']='invented'
        with self.assertRaises(ValueError): self.check(self.value)
    def test_duplicate_id(self):
        self.value['rows'] *= 2
        with self.assertRaises(ValueError): self.check(self.value)
    def test_number_cannot_be_returned_in_classification(self):
        self.row['amount']='6.10'
        with self.assertRaises(ValueError): self.check(self.value)
    def test_wrong_enum(self):
        self.row['nature']='reactive'
        with self.assertRaises(ValueError): self.check(self.value)
    def test_partial_abstention_is_rejected(self):
        self.value['status']='abstained'
        with self.assertRaises(ValueError): self.check(self.value)
    def test_forged_source_receipt(self):
        self.source['lines'][0]['literal']='UFDR'
        with self.assertRaises(ValueError): self.check(self.value)
    def test_empty_classified_reply(self):
        self.value['rows']=[]
        with self.assertRaises(ValueError): self.check(self.value)
    def test_reading_bool_page_rejected(self):
        value={'status':'read','lines':[{'id':'1','page':True,'literal':'a','source_location':'line 1'}]}
        with self.assertRaises(ValueError): validate_reading(value,self.contracts['reading']['schema'])
    def test_reading_duplicate_location_id(self):
        line={'id':'1','page':1,'literal':'a','source_location':'line 1'}
        with self.assertRaises(ValueError): validate_reading({'status':'read','lines':[line,line]},self.contracts['reading']['schema'])
    def test_reading_nonexistent_page(self):
        line={'id':'1','page':2,'literal':'a','source_location':'line 1'}
        with self.assertRaises(ValueError): validate_reading({'status':'read','lines':[line]},self.contracts['reading']['schema'])
    def test_perfect_semantic_score(self): self.assertTrue(semantic_score([self.row],[self.row])['all_exact'])
    def test_missing_denominator(self):
        result=semantic_score([self.row],[])
        self.assertEqual((result['expected'],result['correct_joint'],result['missing_or_invalid']),(1,0,1))
    def test_unknown_does_not_pass(self):
        actual={**self.row,'slot':'unknown'}
        self.assertEqual(semantic_score([self.row],[actual])['correct_joint'],0)
    def test_duplicates_never_pass(self): self.assertFalse(semantic_score([self.row],[self.row,self.row])['all_exact'])
    def test_invalid_does_not_disappear(self):
        result=semantic_score([self.row],[self.row],False)
        self.assertEqual((result['expected'],result['correct_joint']),(1,0))
    def test_type_confusion_counted(self):
        actual={**self.row,'item_type':'active_consumption'}
        self.assertEqual(semantic_score([self.row],[actual])['confusion'][0]['observed'],'active_consumption')
    def test_worst_case_reservation(self):
        r=reserve();self.assertEqual(r['after'],{'provider_global':601,'integral':334,'adaptive':263});self.assertFalse(r['ready'])
    def test_arm_overflow(self): self.assertFalse(reserve(integral=380)['within_request_caps_and_api_reserve'])
    def test_global_overflow(self): self.assertFalse(reserve(ledger_total=750)['within_request_caps_and_api_reserve'])
    def test_api_overflow(self): self.assertFalse(reserve(prior='14.99')['within_request_caps_and_api_reserve'])
    def test_nonfinite_cost_rejected(self):
        with self.assertRaises(ValueError): reserve(prior='NaN')
    def test_unknown_schema_keyword_rejected(self):
        with self.assertRaises(ValueError): schema_check('a',{'type':'string','pattern':'.*'})

if __name__ == '__main__': unittest.main()
