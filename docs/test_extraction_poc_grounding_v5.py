import copy
from decimal import Decimal
import unittest

import extraction_poc_grounding_v5 as grounding
import extraction_poc_corpus_v2 as corpus
from extraction_poc_compare import candidate


class FixtureBridge:
    def __init__(self): self.calls = []
    def call(self, mode, **values):
        self.calls.append(mode)
        if mode != 'validate': raise AssertionError(mode)
        return {'status': 'extracted', 'invoice': {**values['invoice'], 'warnings': []}}


class GroundingV5Test(unittest.TestCase):
    def fixture(self, family=3):
        invoice = corpus.invoice(family, 0)
        lines, _ = corpus.document_lines(invoice, 'wrapped', False)
        return {'status': 'extracted', 'invoice': invoice}, '\n'.join(lines)

    def test_actual_failure_shape_is_rejected_before_php_without_repair(self):
        raw, source = self.fixture()
        idle = next(row for row in raw['invoice']['items'] if row['item_type'] == 'idle_demand')
        idle['quantity'] = format(Decimal(idle['amount']), '.3f')
        self.assertEqual(idle['quantity'], '1316.610')
        self.assertEqual(candidate(raw, FixtureBridge())['status'], 'extracted')
        original = copy.deepcopy(raw)
        bridge = FixtureBridge()
        checked = grounding.grounded_candidate(raw, source, bridge)
        self.assertEqual(checked['status'], 'rejected')
        self.assertEqual(checked['diagnostic'], 'source_charge_fields_or_count_mismatch')
        self.assertEqual(bridge.calls, [])
        self.assertEqual(raw, original)

    def test_valid_short_rows_are_accepted_with_source_receipt(self):
        for family in [0, 3]:
            raw, source = self.fixture(family)
            before = copy.deepcopy(raw)
            checked = grounding.grounded_candidate(raw, source, FixtureBridge())
            self.assertEqual(checked['status'], 'extracted')
            self.assertEqual(checked['source_grounding']['verified_rows'], 3 if family == 0 else 2)
            self.assertEqual(raw, before)

    def test_explicit_regular_quantity_is_supported_in_declared_reordered_columns(self):
        # This isolated row tests evidence binding only, not a complete invoice/financial fixture.
        source = ('COLUNAS REGULARES: VALOR QTD PRECO PIS/COFINS BASE ICMS ALIQ ICMS ICMS TARIFA\n'
                  'LINHAS SEM QTD/PRECO: VALOR PIS/COFINS BASE ICMS ALIQ ICMS ICMS\n'
                  'DEMANDA LEI ESTADUAL 16.886/18\n10,00 5,000 2,00000 0,45 10,00 0% 0,00 1,55000')
        row = {'item_type':'idle_demand','source_label':'DEMANDA LEI ESTADUAL 16.886/18','time_slot':'unique',
               'quantity':'5.000','unit_price_taxed':'2.00000','tariff_rate':'1.55000','amount':'10.00',
               'pis_cofins_amount':'0.45','icms_base':'10.00','icms_rate':'0.0000','icms_amount':'0.00'}
        self.assertEqual(grounding.verify_charge_rows({'items':[row]}, source)['bindings'][0]['layout'], 'regular')
        row['quantity'] = None
        with self.assertRaises(ValueError): grounding.verify_charge_rows({'items':[row]}, source)

    def test_omission_duplication_money_or_tax_mutation_are_rejected(self):
        for mutation in ['omission','duplicate','amount','pis_cofins_amount','icms_base','icms_rate','icms_amount','price','credit']:
            raw, source = self.fixture()
            index = next(i for i, row in enumerate(raw['invoice']['items']) if row['item_type'] == 'idle_demand')
            if mutation == 'omission': raw['invoice']['items'].pop(index)
            elif mutation == 'duplicate': raw['invoice']['items'].append(copy.deepcopy(raw['invoice']['items'][index]))
            elif mutation == 'price': raw['invoice']['items'][index]['unit_price_taxed']='1.00000'
            elif mutation == 'credit': next(row for row in raw['invoice']['items'] if row['item_type']=='other_charge')['amount']='-1.00'
            else: raw['invoice']['items'][index][mutation]='0.1000' if mutation=='icms_rate' else '1.00'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                grounding.verify_charge_rows(raw['invoice'], source)

    def test_equivalent_ocr_headers_are_allowed_but_ambiguous_evidence_is_not(self):
        raw, source = self.fixture()
        ocr = source.replace('BASE_ICMS','BASE ICMS').replace('ALIQ_ICMS','ALIQ ICMS')
        self.assertEqual(grounding.grounded_candidate(raw, ocr, FixtureBridge(), ocr=True)['status'], 'extracted')
        for changed in ['', None, source + '\nLINHAS SEM QTD/PRECO: VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS',
                        source.replace('BASE_ICMS','BASE_INDEFINIDA'), source.replace('72,09','72,0')]:
            with self.subTest(source=str(changed)[:20]):
                self.assertEqual(grounding.grounded_candidate(raw, changed, FixtureBridge())['status'], 'rejected')

    def test_two_equal_named_idle_rows_bind_one_to_one_without_using_item_order(self):
        raw, source = self.fixture(0)
        raw['invoice']['items'].reverse()
        self.assertEqual(grounding.grounded_candidate(raw, source, FixtureBridge())['status'], 'extracted')
        idle = next(row for row in raw['invoice']['items'] if row['item_type']=='idle_demand')
        source = source.replace('DEMANDA LEI ESTADUAL 16.886/18', 'DEMANDA LEI ESTADUAL 16.886/18 UNICA', 1)
        self.assertEqual(grounding.grounded_candidate(raw, source, FixtureBridge())['status'], 'rejected')

    def test_no_reference_is_accepted_by_admission_api_and_rejections_stay_rejected(self):
        raw, source = self.fixture()
        with self.assertRaises(TypeError):
            grounding.grounded_candidate(raw, source, FixtureBridge(), reference=raw['invoice'])
        checked = grounding.grounded_candidate({'status':'rejected','invoice':None}, source, FixtureBridge())
        self.assertEqual(checked['reason'], 'model_rejected_or_incomplete')


if __name__ == '__main__': unittest.main()
