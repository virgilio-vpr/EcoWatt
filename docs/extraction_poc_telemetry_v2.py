"""Measure each isolated PHP bridge process and retain partial rejected LLM observations."""

import copy
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from extraction_poc_compare import candidate
from extraction_poc_contract import validate_extraction
from extraction_poc_metrics_v2 import score_observation
from extraction_poc_patterns import resolve_idle
from extraction_poc_runtime import strict_json


class MeasuredBridge:
    def __init__(self, root):
        self.root = Path(root)
        self.deadline = None
        self.calls = []
        self.observations = []

    def call(self, mode, **values):
        budget = min(85, self.deadline-time.monotonic()) if self.deadline else 85
        started, cpu = time.perf_counter(), time.process_time()
        record = {'mode': mode, 'status': 'document_timeout', 'child_cpu_ms': None,
                  'child_process_peak_rss_kib': None, 'stages': []}
        result = {'status': 'document_timeout'}
        with tempfile.TemporaryDirectory(prefix='ecowatt-poc-telemetry-') as folder:
            metrics = Path(folder)/'resource.txt'
            command = ['/usr/bin/time', '-f', '%U %S %M', '-o', str(metrics), 'php', '-d', 'memory_limit=384M',
                       str(self.root/'docs/extraction_poc_bridge.php'), str(self.root/'backend'), folder]
            process = None
            try:
                if budget <= 0:
                    raise subprocess.TimeoutExpired(command, 0)
                process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, start_new_session=True)
                output, _ = process.communicate(json.dumps({'mode': mode, **values}).encode(), timeout=budget)
                if process.returncode == 0 and len(output) <= 2*1024*1024:
                    result = strict_json(output)
                else:
                    result = {'status': 'bridge_failed'}
            except subprocess.TimeoutExpired:
                if process is not None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.communicate()
            except (OSError, ValueError, TypeError):
                result = {'status': 'bridge_failed'}
            if metrics.is_file():
                from decimal import Decimal
                fields = metrics.read_text().strip().split()
                if len(fields) == 3:
                    try:
                        record['child_cpu_ms'] = str((Decimal(fields[0])+Decimal(fields[1]))*1000)
                        record['child_process_peak_rss_kib'] = int(fields[2])
                    except (ArithmeticError, ValueError):
                        pass
        record.update(status=result['status'], wall_ms=round((time.perf_counter()-started)*1000, 3),
                      parent_cpu_ms=round((time.process_time()-cpu)*1000, 3),
                      php_peak_bytes=result.get('php_peak_bytes'), stages=result.get('stages', []))
        self.calls.append(record)
        if mode == 'validate':
            self.observations.append(copy.deepcopy(values.get('invoice')))
        return result


def observe_response(reference, raw_response, bridge, with_pattern=False):
    """Instrument before admission; scoring has no influence over candidate validation."""
    raw_invoice = raw_response.get('invoice') if isinstance(raw_response, dict) else None
    observed = copy.deepcopy(raw_invoice)
    normalization = 'raw_partial_response'
    try:
        validated_shape = validate_extraction(raw_response, with_pattern)
        if validated_shape is not None:
            observed = resolve_idle(validated_shape)
            normalization = 'schema_and_source_only_idle_resolution'
    except (ValueError, TypeError, KeyError, ArithmeticError):
        pass
    before = score_observation(reference, observed)
    admitted = candidate(raw_response, bridge, with_pattern)
    after = score_observation(reference, admitted.get('invoice') if admitted.get('status') == 'extracted' else None)
    return {'result': admitted, 'prevalidation': before, 'postvalidation': after,
            'raw_observation_available': isinstance(raw_invoice, dict), 'normalization': normalization,
            'accepted': admitted.get('status') == 'extracted'}
