#!/usr/bin/env python3
"""Offline-only preparation gate for 13.2; no API/client/credential initialization."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

import extraction_poc_corpus as corpus
from extraction_poc_corpus_v2 import VERSION
from extraction_poc_runtime import Corpus, MAX_ARM, MAX_REQUESTS, StopRun, strict_json

FILES = ['phase-13.2-synthetic-manifest-v2.json', 'phase-13.2-synthetic-reference-v2.json',
         'phase-13.2-synthetic-items-v2.csv', 'extraction_poc_corpus.py', 'extraction_poc_corpus_v2.py',
         'extraction_poc_contract.py', 'extraction_poc_patterns.py', 'extraction_poc_runtime.py',
         'extraction_poc_compare.py', 'extraction_poc_bridge.php', 'extraction_poc_metrics_v2.py',
         'extraction_poc_prepare_v2.py', 'extraction_poc_telemetry_v2.py', 'extraction_poc_execute_v2.py', 'extraction_poc_resources_v2.py']


class PreparedCorpus:
    """Validate new assets before approval; never treats preparation as review."""
    path = Corpus.path

    def __init__(self, root, assets):
        self.root, self.assets = Path(root), Path(assets)
        docs = self.root/'docs'
        self.manifest = strict_json((docs/FILES[0]).read_text())
        self.references = strict_json((docs/FILES[1]).read_text())
        if self.manifest.get('version') != VERSION:
            raise ValueError('new_v2_sample_required')
        rows = self.manifest['documents']
        self.documents = {row['id']: row for row in rows}
        if (len(self.documents) != 60 or len(rows) != 60 or set(self.references) != set(self.documents)
                or Counter(row['split'] for row in rows) != {'generation': 6, 'development': 12, 'evaluation': 30, 'negative': 12}
                or corpus.sha(corpus.canonical(rows)) != self.manifest['corpus_sha256']):
            raise ValueError('invalid_v2_manifest_or_split')
        for filename, key in [('extraction_poc_corpus_v2.py', 'generator_sha256'), ('extraction_poc_corpus.py', 'shared_renderer_sha256')]:
            if corpus.sha((docs/filename).read_bytes()) != self.manifest[key]:
                raise ValueError('changed_generator')
        old = strict_json((docs/'phase-13.2-synthetic-manifest.json').read_text())
        for key in ('id', 'asset_sha256', 'text_sha256'):
            if {row[key] for row in rows} & {row[key] for row in old['documents']}:
                raise ValueError('observed_sample_overlap')
        for row in rows:
            ref = self.references[row['id']]
            if corpus.sha(corpus.canonical(ref)) != row['reference_sha256']:
                raise ValueError('changed_reference')
            if row['expected_status'] != ref['expected_status']:
                raise ValueError('inconsistent_reference_status')
            if (row['split'] == 'negative') != (ref['invoice'] is None):
                raise ValueError('inconsistent_reference_split')
            self.path(row)
        self.review_hashes = {name: corpus.sha((docs/name).read_bytes()) for name in FILES[:3]}

    def verify_review(self, approval):
        if approval is None or not Path(approval).is_file():
            return False
        certificate = strict_json(Path(approval).read_text())
        if (certificate.get('approved_for_comparative_measurement') is not True
                or certificate.get('reviewer') != 'user' or not certificate.get('reviewed_at')
                or certificate.get('version') != VERSION or certificate.get('files_sha256') != self.review_hashes):
            raise ValueError('independent_reference_review_does_not_match_v2')
        return True


def ledger_snapshot(path):
    """Inspect the existing book without creating/migrating it or loading result payloads."""
    path = Path(path).resolve(strict=True)
    wal = Path(str(path)+'-wal')
    if wal.exists() and wal.stat().st_size:
        raise StopRun('active_ledger_requires_consistent_read')
    before = corpus.sha(path.read_bytes())
    connection = sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)
    try:
        counts = dict(connection.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
        interrupted = connection.execute('SELECT COUNT(*) FROM attempts WHERE result IS NULL').fetchone()[0]
        paused = connection.execute('SELECT COUNT(*) FROM flags WHERE name=?', ('paused',)).fetchone()[0]
        reserved = [row[0] for row in connection.execute('SELECT reserved_cost FROM attempts')]
    finally:
        connection.close()
    if corpus.sha(path.read_bytes()) != before or (wal.exists() and wal.stat().st_size):
        raise StopRun('ledger_changed_during_preparation')
    from decimal import Decimal
    return {'attempts': sum(counts.values()), 'by_arm': counts, 'sha256': before,
            'reserved_cost_equivalent_usd': str(sum(map(Decimal, reserved), Decimal(0))),
            'interrupted': interrupted, 'paused': bool(paused)}


def code_freeze(root):
    root = Path(root)
    hashes = {'docs/'+name: corpus.sha((root/'docs'/name).read_bytes()) for name in FILES}
    # Include unchanged application sources used by the PHP bridge, not environment files.
    for folder in ['backend/app', 'backend/database', 'backend/config']:
        for path in sorted((root/folder).rglob('*.php')):
            hashes[str(path.relative_to(root))] = corpus.sha(path.read_bytes())
    for name in ['pdftoppm', 'pdfinfo', 'tesseract']:
        relative = 'backend/storage/ocr-local/bin/'+name
        if (root/relative).is_file():
            hashes[relative] = corpus.sha((root/relative).read_bytes())
    for relative in ['backend/composer.lock', 'backend/vendor/composer/installed.json']:
        if (root/relative).is_file():
            hashes[relative] = corpus.sha((root/relative).read_bytes())
    return {'status': 'candidate_freeze_preparation_only', 'version': VERSION, 'files_sha256': hashes,
            'code_and_inputs_sha256': corpus.sha(corpus.canonical(hashes)),
            'active_limits': {'provider': MAX_REQUESTS, 'arm': MAX_ARM},
            'architecture_approved': False, 'external_execution_enabled': False}


def prepare(root, assets, ledger, approval=None, freeze=None):
    data = PreparedCorpus(root, assets)
    reviewed = data.verify_review(approval)
    book = ledger_snapshot(ledger)
    current = code_freeze(root)
    if freeze is not None and strict_json(Path(freeze).read_text()) != current:
        raise StopRun('code_or_inputs_changed_frozen_candidate_preserved')
    counts = book['by_arm']
    shared = counts.get('shared_context', 0)
    projected = {arm: counts.get(arm, 0)+60+(shared+60+1)//2 for arm in ['full', 'adaptive']}
    blockers = []
    if not reviewed:
        blockers.append('independent_v2_reference_review_pending')
    if book['attempts']+180 > MAX_REQUESTS or any(value > MAX_ARM for value in projected.values()) or shared+60 > MAX_ARM:
        blockers.append('complete_round_exceeds_active_limits_explicit_revision_required')
    if book['paused'] or book['interrupted']:
        blockers.append('ledger_audit_required')
    # These are explicit delivery gates, not inferred approvals or claims of completeness.
    blockers.extend(['total_cost_pending_real_measurement_and_human_review_hours', 'provider_model_quota_preflight_pending'])
    return {'status': 'offline_preparation_only', 'external_calls': 0, 'credentials_loaded': False,
            'reference_approved': reviewed, 'architecture_approved': False, 'task_13_2_complete': False,
            'measurement_enabled': False, 'blockers': blockers, 'ledger': book,
            'active_limits': current['active_limits'], 'worst_case_next_round': {'shared_counts': 60, 'full': 60, 'adaptive': 60,
            'requests': 180, 'projected_provider_attempts': book['attempts']+180, 'projected_attributed_by_arm': projected},
            'review_files_sha256': data.review_hashes, 'freeze_sha256': current['code_and_inputs_sha256']}


def main():
    parser = argparse.ArgumentParser(description='Preparação offline v2; não executa comparação ou API.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--approval', type=Path)
    parser.add_argument('--verify-freeze', type=Path)
    parser.add_argument('--write-freeze', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    ledger = root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    try:
        report = prepare(root, args.corpus, ledger, args.approval, args.verify_freeze)
        if args.write_freeze:
            # Exclusive create: a frozen candidate can only be superseded in a new file.
            with args.write_freeze.open('x') as stream:
                stream.write(json.dumps(code_freeze(root), ensure_ascii=False, indent=2)+'\n')
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, sqlite3.Error, StopRun):
        print(json.dumps({'status': 'preparation_refused', 'external_calls': 0, 'measurement_enabled': False}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
