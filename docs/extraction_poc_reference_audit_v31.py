"""Validate the frozen synthetic reference through existing PHP, without extraction."""

import argparse
import json
from pathlib import Path

from extraction_poc_corpus import canonical, sha
from extraction_poc_local_audit_v11 import CountedBridge
from extraction_poc_resources_v2 import ResourceInterval


def audit(root, corpus):
    root, corpus = Path(root), Path(corpus)
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = sha(ledger.read_bytes())
    manifest = json.loads((corpus / 'manifest.json').read_text())
    references = json.loads((corpus / 'references.json').read_text())
    if manifest['corpus_sha256'] != sha(canonical(manifest['documents'])):
        raise ValueError('manifest_digest_mismatch')
    if manifest['generator_sha256'] != sha((root / 'docs/extraction_poc_final_corpus_v31.py').read_bytes()):
        raise ValueError('generator_changed')
    rows, bridge, interval = [], CountedBridge(root), ResourceInterval()
    try:
        for document in manifest['documents']:
            identifier = document['id']
            if sha((corpus / document['asset']).read_bytes()) != document['asset_sha256']:
                raise ValueError('frozen_asset_changed')
            reference = references[identifier]
            if sha(canonical(reference)) != document['reference_sha256']:
                raise ValueError('frozen_reference_changed')
            result = bridge.call('validate', invoice=reference['invoice']) if reference['invoice'] else {'status': 'negative_expected_rejection'}
            rows.append({'document': identifier, 'split': document['split'], 'reference_validation': result['status']})
    finally:
        resources = interval.stop()
    after = sha(ledger.read_bytes())
    if before != after:
        raise ValueError('operational_ledger_changed')
    return {'version': '13.2-reference-preparation-v31', 'documents': len(rows),
            'references_validated_by_php': sum(row['reference_validation'] == 'extracted' for row in rows),
            'negative_expectations': sum(row['reference_validation'] == 'negative_expected_rejection' for row in rows),
            'corpus_sha256': manifest['corpus_sha256'],
            'reference_file_sha256': sha((corpus / 'references.json').read_bytes()),
            'human_reviewed': False, 'external_calls': 0, 'credentials_loaded': False,
            'extraction_performed': False, 'execution_authorized': False,
            'ledger_sha256_before': before, 'ledger_sha256_after': after, 'resources': resources, 'rows': rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--corpus', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Preserve existing evidence.')
    report = audit(Path(__file__).resolve().parent.parent, args.corpus)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    raise SystemExit(0 if report['references_validated_by_php'] == 48 and report['negative_expectations'] == 12 else 1)
