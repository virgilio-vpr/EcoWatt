"""Exercise candidate reference scope, immutable history and simulated task scoring."""
import copy
from pathlib import Path
import unittest
import extraction_poc_comparative_v21
from extraction_poc_comparative_packet_v23 import reference_packet, contracts, rehearse, payload, reading_score, classification_input

ROOT=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent

class PacketTests(unittest.TestCase):
    def test_classification_input_excludes_answer_key(self):
        value=classification_input(reference_packet(ROOT)['documents'][0])['text']
        self.assertNotIn('expected_classification',value)
        self.assertNotIn('reactive_energy_excess',value)
        self.assertNotIn('denominators',value)
    def test_reference_is_not_independent_or_approved(self):
        p=reference_packet(ROOT)
        self.assertEqual(len(p['documents']),4)
        for key in ['independent','human_reviewed','approved_for_measurement']:self.assertFalse(p[key])
    def test_targets_unique_and_grounded(self):
        for d in reference_packet(ROOT)['documents']:
            self.assertEqual(len(d['target_ids']),len(set(d['target_ids'])))
            self.assertTrue(set(d['target_ids']) <= {line['id'] for line in d['source']['lines']})
    def test_dmcr_sentinel_every_document(self):
        for d in reference_packet(ROOT)['documents']:
            self.assertEqual(sum(r['item_type']=='technical_not_billable' for r in d['expected_classification']),1)
    def test_sixteen_mock_cells_no_provider_claim(self):
        r=rehearse(reference_packet(ROOT),contracts(ROOT))
        self.assertEqual(r['simulated_cells'],16)
        self.assertEqual(r['external_calls'],0);self.assertFalse(r['provider_accuracy_measured'])
        self.assertTrue(all(c['score']['all_exact'] for c in r['results']))
    def test_c_and_d_have_same_denominator(self):
        r=rehearse(reference_packet(ROOT),contracts(ROOT))['results']
        for d in reference_packet(ROOT)['documents']:
            pair=[x for x in r if x['document']==d['id'] and x['cell'] in ['C','D']]
            self.assertEqual(pair[0]['score']['expected'],pair[1]['score']['expected'])
    def test_payload_only_thinking_changes(self):
        c=contracts(ROOT);a=payload({'text':'source'},'classification','MINIMAL',c);b=payload({'text':'source'},'classification','HIGH',c)
        a['generationConfig']['thinkingConfig']['thinkingLevel']='HIGH';self.assertEqual(a,b)
        self.assertNotIn('temperature',a['generationConfig'])
    def test_payload_copies_input(self):
        part={'text':'source'};p=payload(part,'reading','MINIMAL',contracts(ROOT));p['contents'][0]['parts'][1]['text']='changed';self.assertEqual(part['text'],'source')
    def test_unknown_cell_rejected(self):
        with self.assertRaises(ValueError):payload({},'pattern','HIGH',contracts(ROOT))
    def test_missing_reading_keeps_cells(self):
        r=reading_score(['-1,00 null 0','second'],[])
        self.assertEqual((r['expected_cells'],r['correct_cells'],r['missing_lines']),(4,0,2))
    def test_invalid_reading_scores_zero(self):
        self.assertEqual(reading_score(['a'],['a'],False)['correct_cells'],0)
    def test_duplicate_lines_not_exact(self):self.assertFalse(reading_score(['a'],['a','a'])['all_exact'])
    def test_signs_never_repaired(self):self.assertEqual(reading_score(['-1,00'],['1,00'])['correct_cells'],0)

if __name__=='__main__':unittest.main()
