"""Synthetic tests for private corpus isolation, grouping and safe failures."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import invoice_corpus_inventory as corpus


def sample(month='01', unit='00012345', mode='VERDE'):
    return f'UNIDADE CONSUMIDORA: {unit}\nA4 - HORÁRIA {mode}\nMÊS/ANO\n{month}/2025\nVENCIMENTO\nSEGREDO DO CLIENTE'


class CorpusInventoryTest(unittest.TestCase):
    def test_real_smalot_reads_the_existing_synthetic_fixture(self):
        backend = Path(__file__).resolve().parent.parent / 'backend'
        if not (backend / 'vendor/autoload.php').is_file():
            self.skipTest('Smalot dependency is not installed in this test workspace.')
        native = corpus.extract_native(backend / 'tests/Fixtures/ocr/native.pdf', backend)
        self.assertIsNotNone(native)
        hints = corpus.metadata('\n'.join(native['pages']))
        self.assertEqual(hints['month_hint'], '2026-01')
        self.assertEqual(hints['modality_hint'], 'blue')
        self.assertEqual(hints['subgroup_hint'], 'A4')

    def test_private_details_are_not_exported_and_exact_duplicates_are_grouped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / 'CLIENTE-PRIVADO-1'
            second = root / 'CLIENTE-PRIVADO-2'
            first.mkdir()
            second.mkdir()
            (first / 'FATURA-PRIVADA.pdf').write_bytes(b'%PDF-first')
            (second / 'COPIA-PRIVADA.pdf').write_bytes(b'%PDF-first')
            (second / 'SEGUNDO.pdf').write_bytes(b'%PDF-second')
            def extract(path, backend):
                return {'pages': [sample('01' if path.read_bytes().endswith(b'first') else '02')], 'image_objects': 1}
            result = corpus.inventory([str(first), str(second)], root, extract)
            self.assertEqual(result['summary']['file_copies'], 3)
            self.assertEqual(result['summary']['unique_documents'], 2)
            self.assertEqual(result['summary']['exact_duplicate_copies'], 1)
            self.assertEqual(result['summary']['splits'], {'generation': 1, 'development': 1})
            output = json.dumps(result)
            for private in ['00012345', 'SEGREDO DO CLIENTE', 'PRIVAD', str(root), corpus.fingerprint(first / 'FATURA-PRIVADA.pdf')]:
                self.assertNotIn(private, output)
            self.assertEqual((first / 'FATURA-PRIVADA.pdf').read_bytes(), b'%PDF-first')
            repeated = corpus.inventory([str(first), str(second)], root, extract)
            self.assertEqual(result, repeated)

    def test_corpus_fingerprint_changes_even_when_metadata_stays_the_same(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'invoice.pdf'
            path.write_bytes(b'%PDF-first')
            extract = lambda *_: {'pages': [sample()], 'image_objects': 0}
            before = corpus.inventory([str(root)], root, extract)
            path.write_bytes(b'%PDF-second')
            after = corpus.inventory([str(root)], root, extract)
            self.assertNotEqual(before['corpus_fingerprint'], after['corpus_fingerprint'])
            self.assertEqual(before['summary'], after['summary'])

    def test_cli_rejects_a_changed_corpus_before_export(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'sources.json'
            source.write_text('[]')
            with patch.object(corpus.sys, 'argv', ['inventory', '--sources-json', str(source), '--expected-fingerprint', 'expected']), patch.object(corpus, 'inventory', return_value={'corpus_fingerprint': 'changed'}), patch('builtins.print') as output:
                self.assertEqual(corpus.main(), 1)
                self.assertEqual(output.call_count, 1)
                self.assertNotIn('changed', str(output.call_args))

    def test_same_consumer_month_revisions_cannot_cross_splits(self):
        documents = [dict(id=str(index), consumer_group='c1', month_hint=month, modality_hint='blue', inspection='ok')
                     for index, month in enumerate(['2025-02', '2025-01', '2025-04', '2025-01', '2025-03', '2025-04'])]
        result = corpus.assign_splits(documents)
        for month in {row['month_hint'] for row in result}:
            self.assertEqual(len({row['split'] for row in result if row['month_hint'] == month}), 1)
        self.assertEqual([row['split'] for row in result], ['development', 'generation', 'evaluation', 'generation', 'development', 'evaluation'])

    def test_missing_or_ambiguous_metadata_is_quarantined(self):
        documents = [dict(consumer_group=None, month_hint='2025-01', modality_hint='green', inspection='ok'),
                     dict(consumer_group='c1', month_hint=None, modality_hint='green', inspection='ok'),
                     dict(consumer_group='c1', month_hint='2025-01', modality_hint=None, inspection='ok')]
        self.assertTrue(all(row['split'] == 'quarantine' for row in corpus.assign_splits(documents)))
        hints = corpus.metadata(sample() + '\nMÊS/ANO\n02/2025\nVENCIMENTO')
        self.assertIsNone(hints['month_hint'])
        self.assertTrue(hints['month_ambiguous'])

    def test_conflicting_modalities_for_the_same_consumer_month_are_quarantined(self):
        documents = [dict(consumer_group='c1', month_hint='2025-01', modality_hint=mode, inspection='ok') for mode in ['blue', 'green']]
        self.assertTrue(all(row['split'] == 'quarantine' for row in corpus.assign_splits(documents)))

    def test_billing_labels_only_give_a_provisional_modality_hint(self):
        hints = corpus.metadata('DEMANDA PONTA - KW\nDEMANDA F. PONTA - KW')
        self.assertEqual(hints['modality_hint'], 'blue')
        self.assertEqual(hints['modality_source'], 'billing_labels_inference')
        self.assertEqual(corpus.metadata('DEMANDA - KW')['modality_hint'], 'green')
        self.assertIsNone(corpus.metadata('DEMANDA PONTA - KW\nDEMANDA F. PONTA - KW\nDEMANDA - KW')['modality_hint'])

    def test_month_comes_from_reference_not_due_date_or_filename(self):
        hints = corpus.metadata(sample('03') + '\n10/04/2025')
        self.assertEqual(hints['month_hint'], '2025-03')
        self.assertEqual(hints['modality_hint'], 'green')
        self.assertEqual(hints['_unit'], '00012345')

    def test_failed_native_inspection_does_not_guess_or_expose_process_errors(self):
        with patch.object(corpus.subprocess, 'run', return_value=subprocess.CompletedProcess([], 2, b'', b'SEGREDO')):
            self.assertIsNone(corpus.extract_native(Path('private.pdf'), Path('.')))
        with patch.object(corpus.subprocess, 'run', side_effect=subprocess.TimeoutExpired(['PRIVATE'], 20)):
            self.assertIsNone(corpus.extract_native(Path('private.pdf'), Path('.')))
        with patch.object(corpus.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, b'{"pages":[42],"image_objects":0}', b'')):
            self.assertIsNone(corpus.extract_native(Path('private.pdf'), Path('.')))

    def test_native_absence_and_logos_do_not_claim_native_or_hybrid_support(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'scan.pdf').write_bytes(b'%PDF-scan')
            result = corpus.inventory([str(root)], root, lambda *_: {'pages': [''], 'image_objects': 1})
            document = result['documents'][0]
            self.assertEqual(document['text_layer'], 'absent')
            self.assertEqual(document['split'], 'quarantine')
            self.assertFalse(document['format_confirmed'])

    def test_source_mutation_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'invoice.pdf').write_bytes(b'%PDF-original')
            def mutate(path, backend):
                path.write_bytes(b'%PDF-changed')
                return {'pages': [sample()], 'image_objects': 0}
            with self.assertRaises(corpus.InventoryError):
                corpus.inventory([str(root)], root, mutate)

    def test_invalid_pdf_and_symlink_are_not_read_as_invoices(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'not.pdf').write_bytes(b'not a PDF')
            result = corpus.inventory([str(root)], root, lambda *_: self.fail('Invalid signature must not reach the parser'))
            self.assertEqual(result['summary']['splits'], {'quarantine': 1})
            (root / 'link.pdf').symlink_to(root / 'not.pdf')
            with self.assertRaises(corpus.InventoryError):
                corpus.inventory([str(root)], root)


if __name__ == '__main__':
    unittest.main()
