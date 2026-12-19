"""Offline tests for the one-document Gemini pattern pilot."""

from pathlib import Path
import unittest

from extraction_poc_pattern_pilot_v32 import (ASSET_SHA, DEVELOPMENT_ID, GENERATION_ID,
                                              V11PatternData, build_plan, plan_id)


ROOT = Path(__file__).resolve().parent.parent


class PatternPilotV32Tests(unittest.TestCase):
    def test_selected_v11_documents_and_assets_match_prior_plan(self):
        data = V11PatternData(ROOT, Path('/tmp/ecowatt-v22/assets'))
        self.assertEqual(set(data.documents), {GENERATION_ID, DEVELOPMENT_ID})
        self.assertEqual(data.documents[GENERATION_ID]['asset_sha256'], ASSET_SHA[GENERATION_ID])
        self.assertEqual(data.documents[DEVELOPMENT_ID]['asset_sha256'], ASSET_SHA[DEVELOPMENT_ID])
        self.assertEqual(data.path(data.documents[GENERATION_ID]).name,
                         GENERATION_ID + '.pdf')

    def test_plan_is_frozen_and_blocks_external_execution(self):
        plan = build_plan(ROOT)
        self.assertEqual(plan['max_new_requests'], 2)
        self.assertFalse(plan['retry_authorized'])
        self.assertFalse(plan['paid_service_authorized'])
        self.assertEqual(plan['generation_document'], GENERATION_ID)
        self.assertEqual(plan['development_document'], DEVELOPMENT_ID)
        self.assertTrue(plan['local_replay_required'])
        self.assertEqual(len(plan_id(plan)), 64)


if __name__ == '__main__':
    unittest.main()
