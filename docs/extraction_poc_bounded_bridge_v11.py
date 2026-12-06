"""Bound the additional geometry subprocess by the document's remaining deadline."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from extraction_poc_ocr_evidence_v10 import StructuralBridge,collect_geometry


class BoundedStructuralBridge(StructuralBridge):
    def __init__(self,delegate,root):
        super().__init__(delegate,root,collector=self._collect)

    def _collect(self,root,path):
        deadline=self.delegate.deadline
        if deadline is None:return collect_geometry(root,path)
        remaining=deadline-time.monotonic()
        if remaining<=0:raise ValueError('document_geometry_deadline_exhausted')
        script='import json,sys;from extraction_poc_ocr_evidence_v10 import collect_geometry;print(json.dumps(collect_geometry(sys.argv[1],sys.argv[2])))'
        with tempfile.TemporaryDirectory(prefix='ecowatt-v11-budget-') as folder:
            environment={**os.environ,'TMPDIR':folder,'PYTHONPATH':str(Path(root)/'docs'),'PYTHONDONTWRITEBYTECODE':'1'}
            process=subprocess.Popen([sys.executable,'-c',script,str(root),str(path)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                     start_new_session=True,env=environment)
            try:
                output,_=process.communicate(timeout=remaining)
            except subprocess.TimeoutExpired:
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.communicate()
                raise ValueError('document_geometry_deadline_exhausted')
            if process.returncode!=0 or len(output)>12*1024*1024:raise ValueError('bounded_geometry_failed')
            return json.loads(output)
