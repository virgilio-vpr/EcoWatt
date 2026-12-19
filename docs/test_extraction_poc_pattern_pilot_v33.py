"""Offline tests for the v33 wire-schema pattern pilot."""

from pathlib import Path
import unittest

from extraction_poc_compare import GENERATION_SCHEMA
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_pattern_pilot_v32 import (ASSET_SHA, DEVELOPMENT_ID, GENERATION_ID,
                                               V11PatternData)
from extraction_poc_pattern_pilot_v33 import build_plan, plan_id


ROOT = Path(__file__).resolve().parent.parent


def has_array_bounds(value):
    if isinstance(value, dict):
        return 'minItems' in value or 'maxItems' in value or any(
            has_array_bounds(child) for child in value.values())
    if isinstance(value, list):
        return any(has_array_bounds(child) for child in value)
    return False


class PatternPilotV33Tests(unittest.TestCase):
    def test_wire_schema_removes_array_bounds_but_local_schema_keeps_them(self):
        self.assertTrue(has_array_bounds(GENERATION_SCHEMA))
        self.assertFalse(has_array_bounds(wire_schema(GENERATION_SCHEMA)))

    def test_v33_plan_is_frozen_for_two_calls_and_new_ledger(self):
        plan = build_plan(ROOT)
        self.assertEqual(plan['max_new_requests'], 1)
        self.assertTrue(plan['count_reused'])
        self.assertEqual(plan['count_cached_attempt_id'], 578)
        self.assertEqual(plan['ledger_initial_attempts'], 579)
        self.assertEqual(plan['ledger_initial_sha256'],
                         '3d5f2f42c5d919b7bdcc82a3b3dff8a094d255d79908fb1e62890a23f190f6c1')
        self.assertEqual(plan['wire_schema_policy'],
                         'remove_array_bounds_keep_local_validation')
        self.assertEqual(len(plan_id(plan)), 64)

    def test_selected_v11_documents_match_prior_assets(self):
        data = V11PatternData(ROOT, Path('/tmp/ecowatt-v22/assets'))
        self.assertEqual(set(data.documents), {GENERATION_ID, DEVELOPMENT_ID})
        self.assertEqual(data.documents[GENERATION_ID]['asset_sha256'], ASSET_SHA[GENERATION_ID])
        self.assertEqual(data.documents[DEVELOPMENT_ID]['asset_sha256'], ASSET_SHA[DEVELOPMENT_ID])


if __name__ == '__main__':
    unittest.main()
