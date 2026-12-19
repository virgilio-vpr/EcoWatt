"""Check unsigned review artifacts and detect divergence between frozen reference views."""

import csv
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import extraction_poc_corpus as base
import extraction_poc_corpus_v2 as corpus
from extraction_poc_review_v2 import audit, worksheet

ROOT = Path(__file__).resolve().parent.parent


def fixture(root):
    docs = root/'docs'
    docs.mkdir()
    for name in ['phase-13.2-synthetic-manifest-v2.json', 'phase-13.2-synthetic-reference-v2.json',
                 'phase-13.2-synthetic-items-v2.csv', 'phase-13.2-synthetic-manifest.json',
                 'extraction_poc_corpus.py', 'extraction_poc_corpus_v2.py']:
        shutil.copyfile(ROOT/'docs'/name, docs/name)
    assets = root/'sample'
    (assets/'assets').mkdir(parents=True)
    manifest = json.loads((docs/'phase-13.2-synthetic-manifest-v2.json').read_text())
    cases = {case['id']:case for case in corpus.cases()}
    for row in manifest['documents']:
        magic = {'png':b'\x89PNG\r\n\x1a\n','jpeg':b'\xff\xd8'}.get(row['format'],b'%PDF-')
        contents = magic+row['id'].encode()
        (assets/row['asset']).write_bytes(contents)
        (assets/'assets'/(row['id']+'.txt')).write_text('\n'.join(cases[row['id']]['lines'])+'\n')
        row['asset_sha256'] = base.sha(contents)
    manifest['corpus_sha256'] = base.sha(base.canonical(manifest['documents']))
    (docs/'phase-13.2-synthetic-manifest-v2.json').write_text(json.dumps(manifest))
    return assets


class ReviewAuditTest(unittest.TestCase):
    def test_consistent_reference_creates_unsigned_worksheet_without_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets = fixture(root)
            report = audit(root,assets)
            self.assertEqual(report['documents'],60)
            self.assertEqual(report['csv_items'],594)
            self.assertFalse(report['reference_approved'])
            self.assertFalse(report['human_reviewed'])
            self.assertTrue(all(not row['human_reviewed'] for row in report['checks']))
            text = worksheet(report,assets)
            self.assertEqual(text.count('| ☐ | ☐ | ☐ |'),60)
            self.assertIn('Revisor: ______',text)

    def test_csv_value_change_and_duplicate_row_are_detected(self):
        for change in ['value','duplicate']:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                assets = fixture(root)
                path = root/'docs/phase-13.2-synthetic-items-v2.csv'
                with path.open(newline='') as stream:
                    reader = csv.DictReader(stream)
                    fields = reader.fieldnames
                    rows = list(reader)
                if change=='value':
                    rows[0]['quantity']='0.000'
                else:
                    rows.append(rows[0])
                with path.open('w',newline='') as stream:
                    writer = csv.DictWriter(stream,fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(rows)
                with self.assertRaisesRegex(ValueError,'reference_csv_rows_differ'):
                    audit(root,assets)

    def test_source_change_cannot_be_hidden_by_unchanged_pdf_and_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets = fixture(root)
            source = assets/'assets/v2-family-01-case-01.txt'
            source.write_text(source.read_text().replace('TOTAL A PAGAR','VALOR MODIFICADO'))
            with self.assertRaisesRegex(ValueError,'review_source_changed'):
                audit(root,assets)

    def test_csv_column_omission_is_rejected_before_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assets = fixture(root)
            path = root/'docs/phase-13.2-synthetic-items-v2.csv'
            path.write_text(path.read_text().replace('source_label','missing_label',1))
            with self.assertRaisesRegex(ValueError,'reference_csv_columns_differ'):
                audit(root,assets)


if __name__=='__main__':
    unittest.main()
