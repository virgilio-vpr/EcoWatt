"""Projection is explicit and rejects missing readings; historical responses stay rejected."""
import copy,unittest
from pathlib import Path
from extraction_poc_runtime import strict_json
from extraction_poc_corpus import sha
from extraction_poc_compare import field_map
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_pattern_correction_v47 import project,CandidateClient
from test_extraction_poc_pattern_correction_v37 import fixture,MemoryTransport
ROOT=Path(__file__).resolve().parent.parent

def wire_fixture(case,pattern=True):
 raw=fixture(case,pattern);invoice=raw['invoice'];items=invoice.pop('items');invoice['contracted']={slot:None for slot in ['peak','off_peak','unique']};invoice['metered']={};invoice['billed_items']=[]
 for row in items:
  if row['item_type']=='contracted_demand':invoice['contracted'][row['time_slot']]=row['quantity']
  elif row['item_type']=='metered_demand':invoice['metered'][row['time_slot']]=row['quantity']
  else:invoice['billed_items'].append(row)
 return raw

class PatternCorrectionV47Tests(unittest.TestCase):
 def test_all_18_projections_are_exact_and_preserve_input(self):
  for case in cases():
   if case['split'] not in ['generation','development']:continue
   raw=wire_fixture(case,case['split']=='generation');original=copy.deepcopy(raw);result=project(raw,case['split']=='generation');self.assertEqual(field_map(result['invoice']),field_map(case['reference']));self.assertEqual(raw,original)
 def test_missing_null_or_inapplicable_reading_is_rejected(self):
  case=next(c for c in cases() if c['split']=='generation')
  for kind in ['missing','null','contract']:
   raw=wire_fixture(case)
   if kind=='missing':raw['invoice']['metered'].pop('peak')
   elif kind=='null':raw['invoice']['metered']['peak']=None
   else:raw['invoice']['contracted']['unique']='1.000'
   with self.assertRaises(ValueError):project(raw,True)
 def test_old_v46_body_is_not_projected_or_reclassified(self):
  path=ROOT/'backend/storage/app/private/phase-13.2/pattern-pilot-v46/provider-response-594.bin';before=sha(path.read_bytes());outer=strict_json(path.read_bytes());raw=strict_json(''.join(p.get('text','') for p in outer['candidates'][0]['content']['parts'] if not p.get('thought')))
  with self.assertRaises(ValueError):project(raw,True)
  transport=MemoryTransport(raw);reply=CandidateClient(transport).generate_candidate({'split':'generation'},{},True,'adaptive','fixture');self.assertEqual(reply['status'],'rejected_v47_contract');self.assertEqual(sha(path.read_bytes()),before)
if __name__=='__main__':unittest.main()
