"""Check reporting denominators using fabricated observations, never the measured corpus."""

import copy
import unittest

from extraction_poc_live_report_v2 import arm_metrics, sum_counters


def row(identifier,split='evaluation',accepted=True,exact=True):
    return {'arm':'full','document_id':identifier,'split':split,'format':'native_pdf','modality':'blue',
            'condition':'known_layout','scoring':{'accepted':accepted,'exact_match':accepted and exact,
                                                  'safe_rejection':not accepted,'critical_silent_error':accepted and not exact},
            'prevalidation':{'expected_fields':10,'exact_fields':10 if exact else 0,
                             'by_field':{'total_paid':{'expected':1,'exact':int(exact)}}},
            'raw_observation_available':accepted,'result':{'status':'extracted' if accepted else 'rejected','llm_used':True},
            'financial':{'status':'calculated','all_report_fields_equal':True} if accepted else {},
            'extraction_and_validation_ms':10 if accepted else 20}


class LiveReportTest(unittest.TestCase):
    def test_failed_evaluation_stays_in_denominator_and_generation_is_excluded(self):
        result=arm_metrics([row('generation','generation'),row('good'),row('failed',accepted=False,exact=False)],'full')
        self.assertEqual(result['documents'],3)
        self.assertEqual(result['evaluation_documents'],2)
        self.assertEqual(result['evaluation_exact_and_accepted'],1)
        self.assertEqual(result['prevalidation_expected_fields'],20)
        self.assertEqual(result['prevalidation_exact_fields'],10)
        self.assertEqual(result['prevalidation_precision'],'0.50000000')
        self.assertEqual(result['extraction_validation_latency_ms']['p95_nearest_rank'],20)

    def test_accepted_negative_remains_a_critical_silent_error(self):
        negative=row('negative','negative',accepted=True,exact=False)
        result=arm_metrics([negative],'full')
        self.assertEqual(result['negative_documents'],1)
        self.assertEqual(result['negative_safely_rejected'],0)
        self.assertEqual(result['critical_silent_errors'],1)
        self.assertEqual(result['financial_snapshots_compared'],0)
        self.assertIsNone(result['prevalidation_precision'])

    def test_usage_keeps_thinking_and_does_not_invent_missing_metadata(self):
        counts=sum_counters([{'promptTokenCount':10,'thoughtsTokenCount':3},{'promptTokenCount':20},{}])
        self.assertEqual(dict(counts),{'promptTokenCount':30,'thoughtsTokenCount':3})
        self.assertNotIn('totalTokenCount',counts)


if __name__=='__main__':unittest.main()
