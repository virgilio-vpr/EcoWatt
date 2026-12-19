"""No prefix repair or hidden reordering of model fields: the new signature is literal."""
import copy,unittest
from pathlib import Path
from extraction_poc_runtime import strict_json
from extraction_poc_corpus import sha
from extraction_poc_compare import field_map
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_pattern_correction_v50 import project,SIGNATURES
from test_extraction_poc_pattern_correction_v47 import wire_fixture
ROOT=Path(__file__).resolve().parent.parent

def fixture50(case,pattern=True):
 raw=wire_fixture(case,pattern)
 if pattern:
  raw['pattern'].pop('regular_columns');raw['pattern'].pop('short_columns')
 return raw

class PatternCorrectionV50Tests(unittest.TestCase):
 def test_18_manual_projections_keep_exact_values(self):
  for case in cases():
   if case['split'] not in ['generation','development']:continue
   raw=fixture50(case,case['split']=='generation');before=copy.deepcopy(raw);result=project(raw,case['split']=='generation');self.assertEqual(field_map(result['invoice']),field_map(case['reference']));self.assertEqual(raw,before)
 def test_incomplete_signature_is_not_completed(self):
  case=next(c for c in cases() if c['split']=='generation');raw=fixture50(case);raw['pattern']['signature']=raw['pattern']['signature'].replace('COLUNAS REGULARES: ','')
  with self.assertRaises(ValueError):project(raw,True)
 def test_old_v49_pattern_is_not_rehabilitated(self):
  path=ROOT/'backend/storage/app/private/phase-13.2/generation-development-v49/provider-response-600.bin';before=sha(path.read_bytes());outer=strict_json(path.read_bytes());raw=strict_json(''.join(p.get('text','') for p in outer['candidates'][0]['content']['parts'] if not p.get('thought')))
  with self.assertRaises(ValueError):project(raw,True)
  self.assertEqual(sha(path.read_bytes()),before)
if __name__=='__main__':unittest.main()
