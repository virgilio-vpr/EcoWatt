import unittest
from extraction_poc_request_v15 import request_payload, expand
from extraction_poc_wire_v12 import request_payload as old_payload, expand as old_expand


class RequestGuidanceTest(unittest.TestCase):
    def test_schema_decoder_and_limits_are_unchanged_and_scope_is_explicit(self):
        for pattern in [False,True]:
            old,_=old_payload({'text':'synthetic'},560,pattern)
            new,upper=request_payload({'text':'synthetic'},560,pattern)
            self.assertEqual(new['generationConfig'],old['generationConfig'])
            self.assertLessEqual(upper,12000)
            self.assertEqual(new['generationConfig']['maxOutputTokens'],4000)
            text=new['contents'][0]['parts'][0]['text']
            self.assertIn('invoice.items contem TAMBEM contratadas e memoria tecnica',text)
            self.assertIn('unidade null literal; jamais kW/kWh',text)
            if pattern:
                self.assertIn('REGRAS EXCLUSIVAS DO OBJETO pattern, NAO DE invoice.items:',text)
                self.assertIn('invoice.items continua contendo a fatura completa',text)
        self.assertIs(expand,old_expand)

    def test_over_envelope_request_is_rejected_without_external_client(self):
        with self.assertRaises(ValueError):request_payload({'text':'synthetic'},12000,True)

    def test_literal_decoder_does_not_start_repairing_wrong_values(self):
        value={'status':'extracted','invoice':{'reference_month':'2026-01','consumer_unit':'000123','subgroup':'A4',
               'tariff_modality':'blue','total_paid':'1.00','items':[['idle_demand','demand','unresolved','not_applicable',
               '1316.610','kW',None,None,'1.00','0.00','1.00','0.0000','0.00','DEMANDA LEI ESTADUAL 16.886/18']]}}
        expanded=expand(value)
        self.assertEqual(expanded['invoice']['items'][0]['quantity'],'1316.610')
        self.assertEqual(value['invoice']['items'][0][4],'1316.610')


if __name__=='__main__':unittest.main()
