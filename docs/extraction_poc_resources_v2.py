"""Sample process-tree RSS over non-overlapping extraction intervals on Linux."""

from decimal import Decimal
import os
from pathlib import Path
import resource
import threading
import time


def tree_rss_kib(pid):
    pending, visited, total = [pid], set(), 0
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        try:
            status = Path(f'/proc/{current}/status').read_text()
            total += next((int(line.split()[1]) for line in status.splitlines() if line.startswith('VmRSS:')), 0)
            pending.extend(int(value) for value in Path(f'/proc/{current}/task/{current}/children').read_text().split())
        except (OSError, ValueError):
            pass  # A short-lived descendant can disappear between samples.
    return total


class ResourceInterval:
    def __init__(self, interval=0.02):
        self.interval = interval
        self.samples = []
        self.event = threading.Event()
        self.started = time.perf_counter()
        self.parent_cpu = time.process_time()
        self.child_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        self._sample()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        self.report = None

    def _sample(self):
        self.samples.append((time.perf_counter(), tree_rss_kib(os.getpid())))

    def _loop(self):
        while not self.event.wait(self.interval):
            self._sample()

    def stop(self):
        if self.report is not None:
            return self.report
        self.event.set()
        self.thread.join()
        self._sample()
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        parent_seconds = Decimal(str(max(0, time.process_time()-self.parent_cpu)))
        child_seconds = Decimal(str(max(0, child.ru_utime+child.ru_stime-self.child_cpu.ru_utime-self.child_cpu.ru_stime)))
        memory_kib_seconds = Decimal(0)
        gaps = []
        for before, after in zip(self.samples, self.samples[1:]):
            elapsed = Decimal(str(after[0]-before[0]))
            gaps.append(elapsed)
            memory_kib_seconds += (Decimal(before[1])+Decimal(after[1]))/2*elapsed
        cpu_hours = (parent_seconds+child_seconds)/Decimal(3600)
        gib_hours = memory_kib_seconds/Decimal(1048576)/Decimal(3600)
        local_cost = cpu_hours*Decimal('0.10')+gib_hours*Decimal('0.01')
        self.report = {'scope': 'python_and_descendants_extraction_only', 'cpu_seconds': str(parent_seconds+child_seconds),
                       'sampled_rss_gib_hours': str(gib_hours), 'sampled_tree_peak_rss_kib': max(value for _, value in self.samples),
                       'samples': len(self.samples), 'requested_interval_ms': str(Decimal(str(self.interval))*1000),
                       'maximum_sample_gap_seconds': str(max(gaps, default=Decimal(0))),
                       'estimated_local_equivalent_usd': format(local_cost, '.12f'),
                       'rate_convention': {'cpu_hour_usd': '0.10', 'rss_gib_hour_usd': '0.01'},
                       'memory_method': 'trapezoidal_process_tree_rss_samples_shared_pages_counted_per_process',
                       'limitations': ['Sampling can miss short-lived children; RSS is not PSS or an exact memory integral.',
                                       'Polling overhead is included; benchmark financial oracle is excluded.']}
        return self.report
