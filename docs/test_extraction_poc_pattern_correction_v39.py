"""Generation/development-only regression of literal contracted anchors."""
import copy
from pathlib import Path
import unittest
from extraction_poc_runtime import strict_json
from extraction_poc_corpus import sha
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_pattern_correction_v39 import CONTRACTED_ANCHORS,local_schema,response_schema,validate_response,CandidateClient,diagnose_response
from test_extraction_poc_pattern_correction_v37 import fixture,MemoryTransport

ROOT=Path(__file__).resolve().parent.parent


class PatternCorrectionV39Tests(unittest.TestCase):
    def test_all_18_manual_invoices_and_six_patterns_still_valid(self):
        selected=[case for case in cases() if case['split'] in ['generation','development']]
        self.assertEqual(len(selected),18)
        for case in selected:validate_response(fixture(case,case['split']=='generation'),case['split']=='generation')

    def test_wire_and_local_anchor_enum_are_equal(self):
        for schema in [local_schema(True),response_schema(True)]:
            fields=schema['properties']['pattern']['anyOf'][0]['properties']['contracted']['items']['properties']
            self.assertEqual(fields['anchor']['enum'],CONTRACTED_ANCHORS)
            self.assertEqual(fields['slot']['enum'],['peak','off_peak','unique'])

    def test_v38_response_stays_rejected_and_diagnosed_without_mutation(self):
        path=ROOT/'backend/storage/app/private/phase-13.2/pattern-pilot-v38/provider-response-586.bin';before=sha(path.read_bytes())
        raw=strict_json(path.read_bytes());value=strict_json(''.join(p.get('text','') for p in raw['candidates'][0]['content']['parts'] if not p.get('thought')));original=copy.deepcopy(value)
        with self.assertRaisesRegex(ValueError,'Incomplete contracted anchor'):validate_response(value,True)
        errors=diagnose_response(value,True);self.assertTrue(any(row['path']=='pattern.contracted[0].anchor' for row in errors))
        transport=MemoryTransport(value);reply=CandidateClient(transport).generate_candidate({'split':'generation'},{'text':'synthetic'},True,'adaptive','fixture')
        self.assertEqual(reply['status'],'rejected_v39_contract');self.assertTrue(reply['local_errors']);self.assertEqual(value,original);self.assertEqual(sha(path.read_bytes()),before);self.assertEqual(len(transport.calls),2)

    def test_client_keeps_valid_fixture_and_strict_count(self):
        case=next(case for case in cases() if case['split']=='generation');value=fixture(case,True)
        transport=MemoryTransport(value);reply=CandidateClient(transport).generate_candidate(case,{'text':'synthetic'},True,'adaptive','fixture');self.assertEqual(reply['status'],'generated')
        self.assertIn('DEMANDA PONTA - KW',transport.calls[1][3]['contents'][0]['parts'][0]['text'])
        transport=MemoryTransport(value,count=12001);reply=CandidateClient(transport).generate_candidate(case,{},True,'adaptive','fixture');self.assertEqual(len(transport.calls),1)


if __name__=='__main__':unittest.main()
