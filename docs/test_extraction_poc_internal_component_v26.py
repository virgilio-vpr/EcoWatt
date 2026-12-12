"""Internal encoding must not change reactive category, literal source or amounts."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
import extraction_poc_comparative_v21
from extraction_poc_internal_component_v26 import prepare,resolve,existing_rule,READER
from extraction_poc_component_contract_v25 import prepare as previous,validate
ROOT=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent

class InternalComponentTests(unittest.TestCase):
    def setUp(self):
        self.contract,self.packet,self.report=prepare(ROOT)
        self.doc=self.packet['documents'][0];self.source=self.doc['source']
        self.ufer=next(r for r in self.doc['expected_classification'] if r['item_type']=='reactive_energy_excess')
    def test_all_44_domain_components_resolved_offline(self):
        self.assertEqual(sum(d['resolved_domain_components'] for d in self.report['documents']),44)
        self.assertEqual(sum(d['unresolved_domain_components'] for d in self.report['documents']),0)
        self.assertTrue(all(not d['invoice_admitted'] for d in self.report['documents']))
    def test_six_internal_mappings_are_explicitly_not_literal(self):
        rows=[x for x in self.report['changes'] if x['domain_attribution'].get('attribution_kind')=='existing_internal_encoding']
        self.assertEqual(len(rows),6)
        self.assertTrue(all(x['observed_component']=='not_explicit' and x['domain_attribution']['source_literal_te_observed'] is False for x in rows))
    def test_source_and_observations_identical_to_v25(self):
        _,old,_=previous(ROOT)
        for a,b in zip(self.packet['documents'],old['documents']):self.assertEqual(a,b)
    def test_ufer_stays_reactive(self):
        before=copy.deepcopy(self.ufer);r=resolve(self.ufer,self.source,ROOT)
        self.assertEqual(r['component'],'energy_te');self.assertEqual(self.ufer,before)
        self.assertEqual(self.ufer['item_type'],'reactive_energy_excess')
    def test_active_misclassification_is_rejected(self):
        wrong={**self.ufer,'item_type':'active_consumption'}
        with self.assertRaises(ValueError):resolve(wrong,self.source,ROOT)
    def test_claiming_literal_te_is_rejected(self):
        wrong={**self.ufer,'observed_component':'TE','component_evidence_ids':[self.ufer['evidence_id']]}
        with self.assertRaises(ValueError):resolve(wrong,self.source,ROOT)
    def test_unknown_is_not_filled_by_compatibility(self):
        wrong={**self.ufer,'observed_component':'unknown'}
        self.assertEqual(resolve(wrong,self.source,ROOT)['status'],'unresolved')
    def test_three_existing_reader_definitions_are_pinned(self):self.assertEqual(len(existing_rule(ROOT)['definitions']),3)
    def test_changed_reader_blocks_mapping(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/READER;path.parent.mkdir(parents=True);path.write_text('changed')
            with self.assertRaises(ValueError):existing_rule(folder)
    def test_unreviewed_source_scope_blocks_mapping(self):
        from extraction_poc_comparative_v21 import source_record
        source=source_record(self.source['text'],'0'*64,'reference')
        with self.assertRaises(ValueError):resolve(self.ufer,source,ROOT)
    def test_domain_encoding_cannot_be_model_output(self):
        wrong={**self.ufer,'component':'energy_te'}
        with self.assertRaises(ValueError):validate({'status':'classified','rows':[wrong]},self.source,self.contract)
    def test_portuguese_source_labels_remain_unchanged(self):
        labels={r['id']:r['literal'] for r in self.source['lines']}
        self.assertEqual(labels[self.ufer['evidence_id']],'UFER PONTA INDU KWH')
        self.assertFalse(any('energy_te' in line['literal'] for line in self.source['lines']))
if __name__=='__main__':unittest.main()
