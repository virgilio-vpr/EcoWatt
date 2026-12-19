"""Positional diagnostic normalization must preserve every factor and financial result."""

import copy
import unittest

from extraction_poc_financial_diagnostic_v2 import normalized_snapshot


def item(kind,slot):
    return {'item_type':kind,'tariff_component':'demand','time_slot':slot,'reactive_nature':'not_applicable'}


class FinancialDiagnosticTest(unittest.TestCase):
    def test_reordered_item_indices_have_identical_semantic_factors_without_mutation(self):
        invoice={'items':[item('measured_demand','peak'),item('measured_demand','off_peak')]}
        reverse={'items':list(reversed(invoice['items']))}
        left={'total':'10.00','k_values':{'2025-01':{'factor':'1.290000','item_factors':{'0':'1.280000','1':'1.300000'}}}}
        right={'total':'10.00','k_values':{'2025-01':{'factor':'1.290000','item_factors':{'1':'1.280000','0':'1.300000'}}}}
        original=copy.deepcopy(left)
        self.assertEqual(normalized_snapshot(left,invoice),normalized_snapshot(right,reverse))
        self.assertEqual(left,original)

    def test_actual_factor_money_or_warning_change_remains_a_mismatch(self):
        invoice={'items':[item('measured_demand','peak')]}
        left={'total':'10.00','warnings':[],'k_values':{'2025-01':{'factor':'1.290000','item_factors':{'0':'1.290000'}}}}
        for change in ['factor','money','warning']:
            right=copy.deepcopy(left)
            if change=='factor':right['k_values']['2025-01']['item_factors']['0']='1.300000'
            elif change=='money':right['total']='10.01'
            else:right['warnings']=['changed']
            self.assertNotEqual(normalized_snapshot(left,invoice),normalized_snapshot(right,invoice))

    def test_ambiguous_identity_or_invalid_index_is_refused(self):
        invoice={'items':[item('measured_demand','peak')]*2}
        value={'k_values':{'2025-01':{'item_factors':{'0':'1.29','1':'1.30'}}}}
        with self.assertRaisesRegex(ValueError,'ambiguous_calibration_item_identity'):normalized_snapshot(value,invoice)
        value['k_values']['2025-01']['item_factors']={'8':'1.29'}
        with self.assertRaisesRegex(ValueError,'calibration_item_index_out_of_bounds'):normalized_snapshot(value,invoice)


if __name__=='__main__':unittest.main()
