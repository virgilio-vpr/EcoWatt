"""Visual source binding and fixed-cell scoring reject silent repairs."""
import copy
import json
from pathlib import Path
import unittest
import extraction_poc_comparative_v21
from extraction_poc_comparative_review_v24 import review,cell_score

ROOT=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent
class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.reference=json.loads((ROOT/'docs/phase-13.2-comparative-reference-candidate-v23.json').read_text())
        self.visual=json.loads(Path(__file__).with_name('phase-13.2-comparative-visual-transcription-v24.json').read_text())
    def test_unbilled_memory_transcription_checked(self):
        self.visual['documents'][0]['observed_page_lines'][-5]='wrong DMCR'
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_candidate_receipt_change_rejected(self):
        self.reference['documents'][0]['source']['text']+=' altered'
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_all_billing_cells_bound(self):
        r=review(self.reference,self.visual)
        self.assertEqual((r['rows_checked'],r['literal_cells_checked']),(40,302))
        self.assertEqual(r['literal_page_lines_checked'],154)
        self.assertEqual(len(r['unresolved_semantic_expectations']),6)
        self.assertFalse(r['approved_for_measurement']);self.assertFalse(r['human_reviewed'])
    def test_sign_change_rejected(self):
        self.visual['documents'][0]['rows'][-1]['literal_values'][0]='31,41'
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_swapped_columns_rejected(self):
        v=self.visual['documents'][0]['rows'][0]['literal_values'];v[0],v[1]=v[1],v[0]
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_rounding_rejected(self):
        self.visual['documents'][0]['rows'][0]['literal_values'][1]='26,9138'
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_missing_row_rejected(self):
        self.visual['documents'][0]['rows'].pop()
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_wrong_asset_rejected(self):
        self.visual['documents'][0]['asset_sha256']='0'*64
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_omitted_target_rejected(self):
        self.reference['documents'][0]['expected_classification'].pop()
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_declaration_order_rejected(self):
        self.visual['regular_columns'].reverse()
        with self.assertRaises(ValueError):review(self.reference,self.visual)
    def test_duplicate_cells_cannot_score(self):
        e=[{'id':'a','literal':'0'}];self.assertFalse(cell_score(e,e+e)['all_exact'])
    def test_missing_keeps_denominator(self):
        r=cell_score([{'id':'a','literal':'-31,41'}],[]);self.assertEqual((r['expected'],r['missing'],r['correct']),(1,1,0))
    def test_zero_is_not_missing(self):self.assertEqual(cell_score([{'id':'a','literal':'0'}],[{'id':'a','literal':''}])['correct'],0)
    def test_format_is_not_repaired(self):self.assertEqual(cell_score([{'id':'a','literal':'18%'}],[{'id':'a','literal':'0.18'}])['correct'],0)
if __name__=='__main__':unittest.main()
