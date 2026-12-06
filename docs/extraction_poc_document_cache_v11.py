"""Per-document immutable source snapshot, never shared across arms or documents."""

import copy
from pathlib import Path
from extraction_poc_corpus import sha


class DocumentSources:
    def __init__(self,delegate):self.delegate=delegate;self.cache={}

    def call(self,mode,**values):
        if mode not in ['text','ocr']:return self.delegate.call(mode,**values)
        path=Path(values['path']);digest=sha(path.read_bytes());key=(mode,str(path),digest)
        if key not in self.cache:
            value=self.delegate.call(mode,**values)
            if sha(path.read_bytes())!=digest:raise ValueError('document_source_changed_during_read')
            self.cache[key]=copy.deepcopy(value)
        return copy.deepcopy(self.cache[key])
