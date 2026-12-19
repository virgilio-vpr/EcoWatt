"""Reuse one immutable original-source observation per document; keep all guards active."""
import copy
from pathlib import Path
import time
from extraction_poc_corpus import sha

class DocumentSourceBridge:
    def __init__(self, delegate):
        self.delegate = delegate
        self.path = None
        self.digest = None
        self.cache = {}
        self.hits = 0

    @property
    def deadline(self):
        return self.delegate.deadline

    @property
    def validation_calls(self):
        return self.delegate.validation_calls

    def begin_document(self, path):
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            raise ValueError('snapshot_regular_original_required')
        self.path = path.resolve(strict=True)
        self.digest = sha(self.path.read_bytes())
        self.cache = {}
        self.hits = 0

    def call(self, mode, **values):
        if mode not in ('text', 'ocr'):
            return self.delegate.call(mode, **values)
        path = Path(values.get('path', '')).resolve(strict=True)
        if self.path != path or set(values) != {'path'}:
            raise ValueError('snapshot_document_scope_mismatch')
        if sha(path.read_bytes()) != self.digest:
            raise ValueError('snapshot_original_changed')
        deadline = self.delegate.deadline
        if deadline is not None and time.monotonic() >= deadline:
            return {'status': 'document_timeout'}
        if mode in self.cache:
            self.hits += 1
            return copy.deepcopy(self.cache[mode])
        result = self.delegate.call(mode, **values)
        if sha(path.read_bytes()) != self.digest:
            raise ValueError('snapshot_original_changed_during_read')
        if result.get('status') == 'text' and isinstance(result.get('text'), str):
            self.cache[mode] = copy.deepcopy(result)
        return result
