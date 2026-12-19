"""Keep the strict local contract while reducing provider grammar state expansion."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

import extraction_poc_live_schema_v2 as live
from extraction_poc_contract import EXTRACTION_SCHEMA, validate_extraction
from extraction_poc_corpus_v2 import invoice
from extraction_poc_runtime import StopRun
from test_extraction_poc_live_v2 import fixture


class WireCompatibilityTest(unittest.TestCase):
    def test_wire_drops_only_array_counts_and_local_contract_stays_bounded(self):
        original=copy.deepcopy(EXTRACTION_SCHEMA)
        wire=live.wire_schema(EXTRACTION_SCHEMA)
        self.assertEqual(EXTRACTION_SCHEMA,original)
        text=json.dumps(wire)
        self.assertNotIn('maxItems',text)
        self.assertNotIn('minItems',text)
        self.assertIn('maximo 120',text)
        self.assertEqual(wire['properties']['status']['enum'],['extracted','rejected'])
        self.assertFalse(wire['additionalProperties'])
        self.assertEqual(wire['properties']['invoice']['anyOf'][0]['properties']['items']['items']['properties']['item_type']['enum'],
                         original['properties']['invoice']['anyOf'][0]['properties']['items']['items']['properties']['item_type']['enum'])

    def test_empty_oversized_and_extra_fields_are_still_rejected_locally(self):
        for change in ['empty','oversized','extra']:
            with self.subTest(change=change):
                value=invoice(0,0)
                if change=='empty':value['items']=[]
                elif change=='oversized':value['items']=[value['items'][0]]*121
                else:value['unexpected']='injected'
                with self.assertRaises(ValueError):validate_extraction({'status':'extracted','invoice':value})

    def test_completed_context_counts_do_not_require_60_new_calls_in_capacity_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            assets,path,auth=fixture(root)
            book=live.AuthorizedLedger(path,root,auth)
            try:
                manifest=json.loads((root/'docs/phase-13.2-synthetic-manifest-v2.json').read_text())
                for case in manifest['documents']:
                    identifier,_=book.reserve('context:'+case['asset_sha256'],'shared_context','countTokens')
                    book.finish(identifier,{'status':'counted','document_tokens':100,'duration_ms':0})
            finally:book.db.close()
            _,_,status=live.admission(root,assets,path)
            self.assertEqual(status['attempts'],244)
            self.assertLessEqual(status['attempts']+121,400)

    def test_failed_context_is_not_silently_retried(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            assets,path,auth=fixture(root)
            manifest=json.loads((root/'docs/phase-13.2-synthetic-manifest-v2.json').read_text())
            book=live.AuthorizedLedger(path,root,auth)
            try:
                identifier,_=book.reserve('context:'+manifest['documents'][0]['asset_sha256'],'shared_context','countTokens')
                book.finish(identifier,{'status':'http_error','http_status':503})
            finally:book.db.close()
            with self.assertRaisesRegex(StopRun,'shared_context_requires_audit'):live.admission(root,assets,path)


if __name__=='__main__':unittest.main()
