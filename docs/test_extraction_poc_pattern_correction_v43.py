"""UFER source-v9 post constraints; generation/development fixtures only."""
import unittest,copy
from pathlib import Path
from extraction_poc_runtime import strict_json
from extraction_poc_corpus import sha
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_pattern_correction_v43 import validate_response,response_schema,CandidateClient
from test_extraction_poc_pattern_correction_v37 import fixture,MemoryTransport
ROOT=Path(__file__).resolve().parent.parent
class PatternCorrectionV43Tests(unittest.TestCase):
 def test_all_18_manual_invoices_and_six_patterns(self):
  for case in cases():
   if case['split'] in ['generation','development']:validate_response(fixture(case,case['split']=='generation'),case['split']=='generation')
 def test_wire_capacitive_uses_only_late_night_weekend(self):
  branches=response_schema(True)['properties']['invoice']['anyOf'][0]['properties']['items']['items']['anyOf'];self.assertEqual(branches[2]['properties']['time_slot']['enum'],['late_night_weekend']);self.assertEqual(branches[2]['properties']['reactive_nature']['enum'],['capacitive'])
 def test_v42_response_remains_rejected_without_moving_its_post(self):
  path=ROOT/'backend/storage/app/private/phase-13.2/pattern-pilot-v42/provider-response-590.bin';before=sha(path.read_bytes());outer=strict_json(path.read_bytes());value=strict_json(''.join(p.get('text','') for p in outer['candidates'][0]['content']['parts'] if not p.get('thought')));original=copy.deepcopy(value)
  with self.assertRaises(ValueError):validate_response(value,True)
  transport=MemoryTransport(value);result=CandidateClient(transport).generate_candidate({'split':'generation'},{},True,'adaptive','fixture');self.assertEqual(result['status'],'rejected_v43_contract');self.assertTrue(result['local_errors']);self.assertEqual(result['value'],original);self.assertEqual(sha(path.read_bytes()),before)
if __name__=='__main__':unittest.main()
