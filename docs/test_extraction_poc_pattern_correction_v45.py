"""Technical/billed separation uses only existing source and DTO requirements."""
import unittest,copy
from pathlib import Path
from extraction_poc_runtime import strict_json
from extraction_poc_corpus import sha
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_pattern_correction_v45 import validate_response,response_schema,CandidateClient
from test_extraction_poc_pattern_correction_v37 import fixture,MemoryTransport
ROOT=Path(__file__).resolve().parent.parent
class PatternCorrectionV45Tests(unittest.TestCase):
 def test_all_18_manual_invoices_and_six_patterns(self):
  for case in cases():
   if case['split'] in ['generation','development']:validate_response(fixture(case,case['split']=='generation'),case['split']=='generation')
 def test_wire_technical_null_billed_string(self):
  groups=response_schema(True)['properties']['invoice']['anyOf'][0]['properties']['items']['items']['anyOf'];self.assertEqual(len(groups),7);self.assertEqual(groups[0]['properties']['unit_price_taxed']['type'],'null');self.assertEqual(groups[1]['properties']['unit_price_taxed']['type'],'string');self.assertEqual(groups[0]['properties']['amount']['enum'],['0.00'])
 def test_v44_response_is_rejected_without_reclassification(self):
  path=ROOT/'backend/storage/app/private/phase-13.2/pattern-pilot-v44/provider-response-592.bin';before=sha(path.read_bytes());outer=strict_json(path.read_bytes());value=strict_json(''.join(p.get('text','') for p in outer['candidates'][0]['content']['parts'] if not p.get('thought')));original=copy.deepcopy(value)
  with self.assertRaises(ValueError):validate_response(value,True)
  transport=MemoryTransport(value);reply=CandidateClient(transport).generate_candidate({'split':'generation'},{},True,'adaptive','fixture');self.assertEqual(reply['status'],'rejected_v45_contract');self.assertEqual(reply['value'],original);self.assertEqual(sha(path.read_bytes()),before)
if __name__=='__main__':unittest.main()
