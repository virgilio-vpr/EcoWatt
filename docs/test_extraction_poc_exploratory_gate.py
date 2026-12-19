"""Ensure author review never becomes blind evaluation, human approval or extra budget."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

from extraction_poc_exploratory_gate import PROTOCOL, REVIEW, readiness
from extraction_poc_prepare_v2 import PreparedCorpus
from test_extraction_poc_v2_instrumentation import fixture

ROOT=Path(__file__).resolve().parent.parent


def exploratory_fixture(root):
    assets,ledger=fixture(root)
    data=PreparedCorpus(root,assets)
    protocol=json.loads((ROOT/'docs'/PROTOCOL).read_text())
    review=json.loads((ROOT/'docs'/REVIEW).read_text())
    protocol['files_sha256']=review['files_sha256']=data.review_hashes
    for row in review['documents']:
        source=data.documents[row['id']]
        row['asset_sha256']=source['asset_sha256']
        row['reference_sha256']=source['reference_sha256']
    (root/'docs'/PROTOCOL).write_text(json.dumps(protocol))
    (root/'docs'/REVIEW).write_text(json.dumps(review))
    return assets,ledger,protocol,review


class ExploratoryGateTest(unittest.TestCase):
    def test_author_review_is_limited_to_exploratory_readiness(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            assets,ledger,_,_=exploratory_fixture(root)
            before=ledger.read_bytes()
            result=readiness(root,assets,ledger)
            self.assertTrue(result['reference_ready_for_exploratory_use'])
            for field in ['human_reviewed','independent_reference_approval','blind_evaluation_claim_allowed','architecture_approved','measurement_enabled']:
                self.assertFalse(result[field])
            self.assertEqual(result['active_limits'],{'provider':200,'arm':100})
            self.assertIn('external_round_authorization_pending',result['blockers'])
            self.assertEqual(before,ledger.read_bytes())

    def test_protocol_cannot_silently_approve_architecture_or_increase_budget(self):
        for field in ['architecture_approved','blind_evaluation_claim_allowed','budget_increase_approved','external_round_authorized']:
            with self.subTest(field=field),tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                assets,ledger,protocol,_=exploratory_fixture(root)
                protocol[field]=True
                (root/'docs'/PROTOCOL).write_text(json.dumps(protocol))
                with self.assertRaisesRegex(ValueError,'bounded_exploratory_protocol_required'):
                    readiness(root,assets,ledger)

    def test_review_cannot_be_reported_as_independent_or_incomplete(self):
        for change in ['independence','missing_document','missing_visual_evidence','transcribed_total']:
            with self.subTest(change=change),tempfile.TemporaryDirectory() as folder:
                root=Path(folder)
                assets,ledger,_,review=exploratory_fixture(root)
                if change=='independence':review['reviewer_independent']=True
                elif change=='missing_document':review['documents'].pop()
                elif change=='missing_visual_evidence':review['documents'][-1]['expected_rejection_supported_visually']=False
                else:review['documents'][0]['visual_total_paid']='0.00'
                (root/'docs'/REVIEW).write_text(json.dumps(review))
                with self.assertRaises(ValueError):readiness(root,assets,ledger)

    def test_modified_review_reference_binding_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            assets,ledger,_,review=exploratory_fixture(root)
            review['files_sha256']['phase-13.2-synthetic-reference-v2.json']='modified'
            (root/'docs'/REVIEW).write_text(json.dumps(review))
            with self.assertRaisesRegex(ValueError,'complete_author_review_bound_to_sample_required'):
                readiness(root,assets,ledger)


if __name__=='__main__':
    unittest.main()
