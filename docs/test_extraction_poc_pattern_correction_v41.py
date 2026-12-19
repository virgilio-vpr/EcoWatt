"""No provider or reference repair; enforce the existing optional-source protocol."""
import copy,unittest
from pathlib import Path
from extraction_poc_runtime import strict_json
from extraction_poc_corpus import sha
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_pattern_correction_v41 import validate_response,local_schema,response_schema,CandidateClient
from test_extraction_poc_pattern_correction_v37 import fixture,MemoryTransport
ROOT=Path(__file__).resolve().parent.parent
class PatternCorrectionV41Tests(unittest.TestCase):
 def test_all_18_manual_invoices_and_six_patterns(self):
  for case in cases():
   if case['split'] in ['generation','development']:validate_response(fixture(case,case['split']=='generation'),case['split']=='generation')
 def test_wire_has_hard_nature_split(self):
  for schema in [local_schema(True),response_schema(True)]:
   groups=schema['properties']['invoice']['anyOf'][0]['properties']['items']['items']['anyOf'];self.assertEqual(len(groups),3);self.assertEqual(groups[0]['properties']['reactive_nature']['enum'],['not_applicable']);self.assertEqual(groups[1]['properties']['item_type']['enum'],['reactive_energy_excess'])
 def test_v40_stays_rejected_without_fixing_nature(self):
  path=ROOT/'backend/storage/app/private/phase-13.2/pattern-pilot-v40/provider-response-588.bin';before=sha(path.read_bytes());outer=strict_json(path.read_bytes());value=strict_json(''.join(x.get('text','') for x in outer['candidates'][0]['content']['parts'] if not x.get('thought')));original=copy.deepcopy(value)
  with self.assertRaises(ValueError):validate_response(value,True)
  transport=MemoryTransport(value);result=CandidateClient(transport).generate_candidate({'split':'generation'},{},True,'adaptive','fixture');self.assertEqual(result['status'],'rejected_v41_contract');self.assertTrue(result['local_errors']);self.assertEqual(result['value'],original);self.assertEqual(sha(path.read_bytes()),before)
if __name__=='__main__':unittest.main()
