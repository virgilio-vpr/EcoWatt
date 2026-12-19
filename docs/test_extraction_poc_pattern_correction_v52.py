"""Explicit per-bill anchors are declared, not inferred from observed values."""
import copy,unittest
from pathlib import Path
from extraction_poc_runtime import strict_json
from extraction_poc_corpus import sha
from extraction_poc_compare import field_map
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_pattern_correction_v52 import project
from test_extraction_poc_pattern_correction_v50 import fixture50
ROOT=Path(__file__).resolve().parent.parent

def fixture52(case,pattern=True):
 raw=fixture50(case,pattern)
 if pattern:
  rows=raw['pattern'].pop('rows')
  for item in raw['invoice']['billed_items']:
   matches=[row for row in rows if row['item_type']==item['item_type'] and row['component']==item['tariff_component'] and row['nature']==item['reactive_nature'] and (row['slot']==item['time_slot'] or row['slot']=='unresolved')]
   if len(matches)!=1:raise ValueError('fixture_anchor_ambiguous')
   item['pattern_anchor']=matches[0]['anchor'];item['pattern_short']=matches[0]['short']
 return raw
class PatternCorrectionV52Tests(unittest.TestCase):
 def test_all_manual_invoices_remain_exact_and_have_all_billed_anchors(self):
  for case in cases():
   if case['split'] not in ['generation','development']:continue
   raw=fixture52(case,case['split']=='generation');before=copy.deepcopy(raw);result=project(raw,case['split']=='generation');self.assertEqual(field_map(result['invoice']),field_map(case['reference']));self.assertEqual(raw,before)
 def test_missing_anchor_is_not_filled_from_source_label(self):
  raw=fixture52(next(case for case in cases() if case['split']=='generation'));raw['invoice']['billed_items'][0].pop('pattern_anchor')
  with self.assertRaises((ValueError,KeyError)):project(raw,True)
 def test_old_pattern_list_is_not_rewritten_to_new_fields(self):
  path=ROOT/'backend/storage/app/private/phase-13.2/generation-development-v51/provider-response-608.bin';before=sha(path.read_bytes());outer=strict_json(path.read_bytes());raw=strict_json(''.join(p.get('text','') for p in outer['candidates'][0]['content']['parts'] if not p.get('thought')))
  with self.assertRaises(ValueError):project(raw,True)
  self.assertEqual(sha(path.read_bytes()),before)
if __name__=='__main__':unittest.main()
