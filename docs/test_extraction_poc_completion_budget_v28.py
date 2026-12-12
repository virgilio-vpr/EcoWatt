"""Reserve the complete candidate route, without hiding counts or resetting history."""
import unittest
import json
from pathlib import Path
import tempfile
import extraction_poc_comparative_v21
from decimal import Decimal
from extraction_poc_completion_budget_v28 import route,approved_caps
from poc_test_support import restore_historical_fixture
class CompletionBudgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        restore_historical_fixture(Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent)
    def authorization(self):
        root=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent
        return json.loads((root/'docs/phase-13.2-completion-cap-authorization-v28.json').read_text())
    def test_actual_cap_authorization_applies(self):
        root=Path(extraction_poc_comparative_v21.__file__).resolve().parent.parent
        self.assertEqual(approved_caps(root),{'global_provider':1100,'arm':600})
    def test_no_authorization_keeps_previous_caps(self):
        with tempfile.TemporaryDirectory() as folder:self.assertEqual(approved_caps(folder),{'global_provider':755,'arm':389})
    def invalid(self,field,value):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'docs';path.mkdir();auth=self.authorization();auth[field]=value
            (path/'phase-13.2-completion-cap-authorization-v28.json').write_text(json.dumps(auth))
            with self.assertRaises(ValueError):approved_caps(folder)
    def test_changed_route_needs_new_approval(self):self.invalid('route_sha256','0'*64)
    def test_paid_service_cannot_be_enabled(self):self.invalid('paid_service_authorized',True)
    def test_cash_budget_cannot_be_raised(self):self.invalid('budget_usd',{'global':'30.00','api':'25.00','local':'3.00','fees':'2.00'})
    def test_complete_route_request_count(self):
        r=route();self.assertEqual((r['diagnostic_requests'],r['comparison_requests'],r['new_requests']),(33,493,526))
    def test_current_caps_cannot_finish_this_route(self):self.assertFalse(route()['fits_active_caps'])
    def test_projected_arm_and_global(self):self.assertEqual(route()['after'],{'global_provider':1094,'integral':575,'adaptive':516})
    def test_proposed_caps_are_only_a_proposal(self):
        r=route();self.assertTrue(r['fits_proposed_caps']);self.assertFalse(r['ready']);self.assertFalse(r['paid_service_authorized'])
    def test_decimal_reservation(self):
        r=route();self.assertEqual(Decimal(r['equivalent_generation_reservation_new_usd']),Decimal('3.5632'));self.assertEqual(Decimal(r['equivalent_generation_reservation_cumulative_usd']),Decimal('8.2280'))
    def test_no_retries_or_historical_reset(self):
        r=route();self.assertFalse(r['retry_authorized']);self.assertEqual(r['baseline']['global_provider'],568)
if __name__=='__main__':unittest.main()
