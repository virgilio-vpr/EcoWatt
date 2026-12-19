"""Reuse the existing offline review UI with a distinct, unapproved v31 identity."""

import argparse
from pathlib import Path
import tempfile
import zipfile

from extraction_poc_corpus import sha
from extraction_poc_reference_packet_v11 import packet


def prepare(folder, archive):
    folder, archive = Path(folder), Path(archive)
    if archive.exists():
        raise ValueError('preserve_existing_review_archive')
    with tempfile.TemporaryDirectory(prefix='ecowatt-review-v31-') as temporary:
        report = packet(folder, Path(temporary) / 'original-ui.zip')
    page = folder / 'LEIA-ME.html'
    html = page.read_text().replace('referencia v11 r2', 'referencia v31')
    html = html.replace('revisao-referencia-v11.json', 'revisao-referencia-v31.json')
    page.write_text(html)
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as output:
        for path in sorted(folder.rglob('*')):
            if path.is_file():
                output.write(path, path.relative_to(folder))
    return {**report, 'version': '13.2-reference-review-v31',
            'archive_sha256': sha(archive.read_bytes()), 'archive_bytes': archive.stat().st_size,
            'human_reviewed': False, 'independent_review_required': True}


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument('--corpus', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.corpus, args.archive), ensure_ascii=False))
