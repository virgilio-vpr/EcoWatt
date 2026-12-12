"""Private historical ledger fixtures; never replace the current operational ledger."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest

INITIAL_SHA='ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58'


def restore_historical_fixture(root):
    root=Path(root);cache=Path('/tmp/ecowatt-v29-initial-568-fixture.sqlite')
    if cache.is_file() and hashlib.sha256(cache.read_bytes()).hexdigest()==INITIAL_SHA:return cache
    private=root/'backend/storage/app/private/phase-13.2/fixtures/v29-initial-568.sqlite'
    live=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    source=next((p for p in [private,live] if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==INITIAL_SHA),None)
    if source is None:raise unittest.SkipTest('Historical 568-row fixture unavailable; never reset the live ledger for tests.')
    if cache.exists():raise ValueError('historical_fixture_cache_changed')
    with open(cache,'xb',opener=lambda path,flags:os.open(path,flags,0o600)) as stream:stream.write(source.read_bytes())
    return cache


class HistoricalMatrixRoot:
    def __init__(self,live_root):
        self.live_root=Path(live_root);self.live_book=self.live_root/'backend/storage/app/private/phase-13.2/usage.sqlite'
        self.before=hashlib.sha256(self.live_book.read_bytes()).hexdigest()
        baseline=restore_historical_fixture(self.live_root)
        self.folder=tempfile.TemporaryDirectory(prefix='ecowatt-v27-hermetic-');self.root=Path(self.folder.name)
        (self.root/'docs').symlink_to(self.live_root/'docs',target_is_directory=True)
        private=self.root/'backend/storage/app/private/phase-13.2';private.mkdir(parents=True)
        (self.root/'backend/app').symlink_to(self.live_root/'backend/app',target_is_directory=True)
        (self.root/'backend/storage/ocr-local').symlink_to(self.live_root/'backend/storage/ocr-local',target_is_directory=True)
        (private/'usage.sqlite').write_bytes(baseline.read_bytes());(private/'usage.sqlite').chmod(0o600)
    def close(self):
        try:
            if hashlib.sha256(self.live_book.read_bytes()).hexdigest()!=self.before:raise AssertionError('live_ledger_changed_during_historical_regression')
        finally:self.folder.cleanup()
