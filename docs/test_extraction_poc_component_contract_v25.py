"""Preserve all targets while separating literal evidence and domain assignment."""
import copy
from pathlib import Path
import unittest
import extraction_poc_comparative_v21
from extraction_poc_component_contract_v25 import prepare,validate,resolve,score
from extraction_poc_comparative_packet_v23 import classification_input
ROOT=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent

class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.contract,self.packet,self.report=prepare(ROOT)
        self.doc=self.packet['documents'][0];self.source=self.doc['source']
        self.rows=self.doc['expected_classification'];self.reply={'status':'classified','rows':copy.deepcopy(self.rows)}
    def test_all_44_targets_preserved(self):self.assertEqual(sum(len(d['target_ids']) for d in self.packet['documents']),44)
    def test_ufer_component_is_not_explicit(self):
        rows=[r for d in self.packet['documents'] for r in d['expected_classification'] if r['item_type']=='reactive_energy_excess']
        self.assertEqual(len(rows),6)
        self.assertTrue(all(r['observed_component']=='not_explicit' and not r['component_evidence_ids'] for r in rows))
    def test_six_domain_attributions_remain_unresolved(self):
        self.assertEqual(sum(d['unresolved_domain_components'] for d in self.report['documents']),6)
        self.assertTrue(all(not d['composition_ready'] and not d['invoice_admitted'] for d in self.report['documents']))
    def test_38_resolved_with_rule_basis(self):
        rows=[c['domain_attribution'] for c in self.report['changes'] if c['domain_attribution']['status']=='resolved']
        self.assertEqual(len(rows),38);self.assertTrue(all(r['rule_id'] and r['basis'] and r['evidence_ids'] for r in rows))
    def test_16_explicit_te_tusd_observations(self):
        self.assertEqual(sum(r['observed_component'] in ['TE','TUSD'] for d in self.packet['documents'] for r in d['expected_classification']),16)
    def test_not_explicit_is_distinct_from_generic_unknown(self):
        expected=[r for r in self.rows if r['item_type']=='reactive_energy_excess']
        self.assertTrue(score(expected,expected)['all_observations_exact'])
        unknown=copy.deepcopy(expected);unknown[0]['observed_component']='unknown'
        self.assertFalse(score(expected,unknown)['all_observations_exact'])
    def test_invented_ufer_te_is_rejected(self):
        row=next(r for r in self.reply['rows'] if r['item_type']=='reactive_energy_excess')
        row['observed_component']='TE';row['component_evidence_ids']=[row['evidence_id']]
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_wrong_component_evidence_rejected(self):
        row=next(r for r in self.reply['rows'] if r['observed_component']=='TE')
        row['component_evidence_ids']=[self.reply['rows'][0]['evidence_id']]
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_te_and_tusd_not_interchangeable(self):
        row=next(r for r in self.reply['rows'] if r['observed_component']=='TE');row['observed_component']='TUSD'
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_unknown_does_not_trigger_domain_default(self):
        row=copy.deepcopy(self.rows[0]);row['observed_component']='unknown'
        self.assertEqual(resolve(row,self.source)['status'],'unresolved')
    def test_domain_field_not_allowed_in_model_reply(self):
        self.reply['rows'][0]['component']='demand'
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_rule_id_not_allowed_in_model_reply(self):
        self.reply['rows'][0]['rule_id']='v25.demand_label'
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_direct_resolver_rejects_domain_injection(self):
        row={**self.rows[0],'component':'energy_te'}
        with self.assertRaises(ValueError):resolve(row,self.source)
    def test_ufer_as_active_is_not_repaired(self):
        row=next(r for r in self.reply['rows'] if r['item_type']=='reactive_energy_excess');row['item_type']='active_consumption'
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
        self.assertEqual(row['item_type'],'active_consumption')
    def test_ufdr_as_measured_is_not_repaired(self):
        row=next(r for r in self.reply['rows'] if r['item_type']=='reactive_demand_excess');row['item_type']='measured_demand'
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_dmcr_never_becomes_demand(self):
        row=next(r for r in self.reply['rows'] if r['item_type']=='technical_not_billable');row['item_type']='measured_demand'
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_duplicate_ids_rejected(self):
        self.reply['rows'].append(copy.deepcopy(self.reply['rows'][0]))
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_fabricated_ids_rejected(self):
        self.reply['rows'][0]['evidence_id']='missing'
        with self.assertRaises(ValueError):validate(self.reply,self.source,self.contract)
    def test_resolver_does_not_mutate_observation(self):
        before=copy.deepcopy(self.rows);[resolve(row,self.source) for row in self.rows];self.assertEqual(self.rows,before)
    def test_input_contains_no_answer_or_domain_registry(self):
        text=classification_input(self.doc)['text']
        for key in ['expected_classification','domain_attribution','legacy_component','rule_registry','energy_te']:
            self.assertNotIn(key,text)
    def test_missing_preserves_denominator(self):
        r=score(self.rows,self.rows[:-1]);self.assertEqual(r['expected_targets'],14);self.assertEqual(r['missing_or_invalid'],1)
    def test_duplicate_score_never_exact(self):self.assertFalse(score(self.rows,self.rows+[self.rows[0]])['all_observations_exact'])
    def test_invalid_shape_scores_zero(self):self.assertEqual(score(self.rows,self.rows,False)['correct_joint_observation'],0)
    def test_verde_post_has_modality_evidence(self):
        d=self.packet['documents'][1];row=d['expected_classification'][0];r=resolve(row,d['source']);self.assertEqual(len(r['evidence_ids']),2)
    def test_no_reference_approval_or_independence_claim(self):
        for key in ['human_reviewed','independent','approved_for_measurement','ready']:self.assertFalse(self.packet[key])
if __name__=='__main__':unittest.main()
