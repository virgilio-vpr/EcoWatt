"""Development-only source rules, independent expected invoices and PHP admission."""

import copy
from pathlib import Path
import unittest

from extraction_poc_compare import field_map
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_final_corpus_v31 import cases as v31_cases
from extraction_poc_financial_diagnostic_v2 import normalized_snapshot
from extraction_poc_literal_candidate_v30 import admit_literal, literal_text, source_pattern
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_local_v4 import interpret_source

ROOT = Path(__file__).resolve().parent.parent


def reading(text):
    return {'status': 'read', 'pages': [{'page': 1, 'lines': [line for line in text.splitlines() if line.strip()]}]}


class LiteralCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.development = [case for case in cases() if case['split'] in ['generation', 'development']]

    def test_all_development_invoices_and_financial_reports(self):
        self.assertEqual(len(self.development), 18)
        for case in self.development:
            with self.subTest(document=case['id']):
                text = '\n'.join(case['lines'])
                # Source parameters supply expected results; never the new parser.
                bridge = CountedBridge(ROOT)
                result = admit_literal(reading(text), [('text', {'status': 'text', 'text': text})], bridge)
                self.assertEqual(result['status'], 'extracted', result)
                self.assertEqual(field_map(result['invoice']), field_map(case['reference']))
                financial = bridge.call('financial', invoice=result['invoice'], reference=case['reference'])
                self.assertEqual(financial['status'], 'calculated', financial)
                self.assertEqual(normalized_snapshot(financial['observed'], result['invoice']),
                                 normalized_snapshot(financial['reference'], case['reference']))

    def test_v31_generation_development_lines_remain_exact(self):
        development = [case for case in v31_cases() if case['split'] in ['generation', 'development']]
        self.assertEqual(len(development), 18)
        for case in development:
            with self.subTest(document=case['id']):
                text = '\n'.join(case['lines'])
                result = admit_literal(reading(text), [('text', {'status': 'text', 'text': text})],
                                       CountedBridge(ROOT))
                self.assertEqual(result['status'], 'extracted', result)
                self.assertEqual(field_map(result['invoice']), field_map(case['reference']))

    def test_pattern_reuse_without_oracle_or_model(self):
        patterns = {case['family']: source_pattern('\n'.join(case['lines']))
                    for case in self.development if case['split'] == 'generation'}
        reused, refused = 0, 0
        for case in self.development:
            if case['split'] != 'development':
                continue
            try:
                invoice = interpret_source('\n'.join(case['lines']), patterns[case['family']])
            except ValueError:
                refused += 1
            else:
                self.assertEqual(field_map(invoice), field_map(case['reference']))
                reused += 1
        # Generation omits some optional anchors. Refuse, never synthesize them.
        self.assertEqual((reused, refused), (6, 6))

    def test_unknown_or_ambiguous_sources_rejected_before_php(self):
        text = '\n'.join(self.development[0]['lines'])
        mutations = [text.replace('UFER PONTA INDU', 'CONSUMO REATIVO NOVO'),
                     text.replace('UFER PONTA INDU', 'UFER PONTA'),
                     text.replace('DMCR:', 'DMCR FATURADA:'),
                     text + '\nCOBRANCA DESCONHECIDA 10,00',
                     text.replace('Subgrupo:', 'GRUPO INVALIDO:'),
                     text + '\nMes/Ano: 01/2026',
                     text.replace('BASE_ICMS', 'BASE_NOVA')]
        for changed in mutations:
            with self.subTest(mutation=changed[-100:]):
                bridge = CountedBridge(ROOT)
                result = admit_literal(reading(changed), [('text', {'status': 'text', 'text': changed})], bridge)
                self.assertEqual(result['status'], 'rejected')
                self.assertEqual(bridge.validation_calls, 0)

    def test_literal_change_or_omission_cannot_rehabilitate_response(self):
        text = '\n'.join(self.development[0]['lines'])
        for changed in [text.replace('1,250 KW', '1,251 KW'),
                        text.replace('DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA', '1,250 KW'),
                        text.replace('16,437', '16,438'),
                        text.replace('UFER PONTA INDU', 'CONSUMO ATIVO PONTA TE')]:
            with self.subTest(changed=changed[-100:]):
                bridge = CountedBridge(ROOT)
                result = admit_literal(reading(changed), [('text', {'status': 'text', 'text': text})], bridge)
                self.assertEqual(result['status'], 'rejected')
                self.assertEqual(bridge.validation_calls, 0)

    def test_native_ocr_conflict_keeps_existing_guard(self):
        text = '\n'.join(self.development[0]['lines'])
        changed = text.replace('Mes/Ano: 01/2026', 'Mes/Ano: 02/2026')
        result = admit_literal(reading(text), [('text', {'status': 'text', 'text': text}),
                                             ('ocr', {'status': 'text', 'text': changed})], CountedBridge(ROOT))
        self.assertEqual(result['status'], 'rejected')

    def test_partial_native_layer_requires_complete_ocr_replay(self):
        text = '\n'.join(self.development[0]['lines'])
        partial = '\n'.join(line for line in text.splitlines() if not line.startswith('0000000 DEMANDA'))
        result = admit_literal(reading(text), [('text', {'status': 'text', 'text': partial}),
                                             ('ocr', {'status': 'text', 'text': text})], CountedBridge(ROOT))
        self.assertEqual(result['status'], 'extracted', result)
        self.assertEqual([(row['mode'], row['complete']) for row in result['replay']], [('text', False), ('ocr', True)])
        result = admit_literal(reading(text), [('text', {'status': 'text', 'text': partial})], CountedBridge(ROOT))
        self.assertEqual(result['status'], 'rejected')

    def test_schema_rejects_semantics_extra_pages_and_malformed_lines(self):
        valid = reading('\n'.join(self.development[0]['lines']))
        self.assertEqual(literal_text(valid), '\n'.join(valid['pages'][0]['lines']))
        invalid = [None, {}, {**valid, 'invoice': {}}, {'status': 'unreadable', 'pages': []}]
        for page in [{'page': True, 'lines': ['x']}, {'page': 2, 'lines': ['x']},
                     {'page': 1, 'lines': ['x\ny']}, {'page': 1, 'lines': ['']},
                     {'page': 1, 'lines': [None]}, {'page': 1, 'lines': ['x'] * 257}]:
            invalid.append({'status': 'read', 'pages': [page]})
        doubled = copy.deepcopy(valid)
        doubled['pages'] *= 2
        invalid.append(doubled)
        for value in invalid:
            with self.subTest(value=str(value)[:100]), self.assertRaises(ValueError):
                literal_text(value)


if __name__ == '__main__':
    unittest.main()
