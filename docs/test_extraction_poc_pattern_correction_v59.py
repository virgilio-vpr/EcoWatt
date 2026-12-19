import copy,unittest
from extraction_poc_pattern_correction_v59 import project,local_schema,response_schema
from extraction_poc_pattern_correction_v52 import project as previous
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_compare import field_map
from test_extraction_poc_pattern_correction_v52 import fixture52

class ShortIdleWireTests(unittest.TestCase):
    def test_all_eighteen_gen_dev_fixtures_preserve_canonical_values(self):
        for case in cases():
            if case['split'] not in ['generation','development']:continue
            pattern=case['split']=='generation';raw=fixture52(case,pattern);self.assertEqual(project(raw,pattern),previous(raw,pattern));self.assertEqual(field_map(project(raw,pattern)['invoice']),field_map(case['reference']))
    def test_not_applicable_idle_is_refused_without_reclassification(self):
        case=next(c for c in cases() if c['split']=='development' and c['modality']=='blue' and any(i['item_type']=='idle_demand' for i in c['reference']['items']));raw=fixture52(case,False);next(i for i in raw['invoice']['billed_items'] if i['item_type']=='idle_demand')['time_slot']='not_applicable';before=copy.deepcopy(raw)
        with self.assertRaises(ValueError):project(raw)
        self.assertEqual(raw,before)
    def test_idle_numeric_quantity_is_refused_without_repair(self):
        case=next(c for c in cases() if c['split']=='development' and any(i['item_type']=='idle_demand' for i in c['reference']['items']));raw=fixture52(case,False);next(i for i in raw['invoice']['billed_items'] if i['item_type']=='idle_demand')['quantity']='10.000';before=copy.deepcopy(raw)
        with self.assertRaises(ValueError):project(raw)
        self.assertEqual(raw,before)
    def test_wire_and_local_require_explicit_nulls_for_short_idle(self):
        for schema in [local_schema(),response_schema()]:
            idle=next(b for b in schema['properties']['invoice']['anyOf'][0]['properties']['billed_items']['items']['anyOf'] if b['properties']['item_type']['enum']==['idle_demand'])
            for field in ['quantity','unit_price_taxed','tariff_rate']:self.assertEqual(idle['properties'][field],{'type':'null'});self.assertIn(field,idle['required'])
if __name__=='__main__':unittest.main()
