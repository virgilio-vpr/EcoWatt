#!/usr/bin/env python3
"""Cold-process local extraction audit; references/scoring outside measured intervals."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import time

from extraction_poc_optional_fixtures_v9 import materialize,manual_pattern
from extraction_poc_execute_grounded_v10 import read_local as baseline_reader
from extraction_poc_execute_guarded_v11 import read_local as candidate_reader
from extraction_poc_ocr_evidence_v10 import StructuralBridge
from extraction_poc_telemetry_v2 import MeasuredBridge
from extraction_poc_resources_v2 import ResourceInterval
from extraction_poc_prepare_v2 import ledger_snapshot
from extraction_poc_compare import field_map
from extraction_poc_corpus import sha


class CountedBridge(MeasuredBridge):
    @property
    def validation_calls(self):return len(self.observations)


def audit(root):
    root=Path(root);ledger=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    before=ledger_snapshot(ledger);rows=[]
    with tempfile.TemporaryDirectory(prefix='ecowatt-local-audit-v11-') as temporary:
        cases=materialize(Path(temporary)/'assets',root/'backend/storage/ocr-local/bin/pdftoppm')
        patterns={case['family']:manual_pattern(case) for case in cases if case['split']=='generation'}
        work=[('baseline_v10',case) for case in cases if case['format']=='native_pdf']
        work += [('candidate_v11',case) for case in cases]
        for version,case in work:
            delegate=CountedBridge(root);bridge=StructuralBridge(delegate,root)
            resources=ResourceInterval();started=time.perf_counter()
            try:
                result=(baseline_reader if version=='baseline_v10' else candidate_reader)(case['path'],patterns[case['family']],bridge)
            finally:
                elapsed=Decimal(str(time.perf_counter()-started));usage=resources.stop()
            # No reference or financial oracle is included in extraction resource counters.
            exact=result.get('status')=='extracted' and field_map(result['invoice'])==field_map(case['reference'])
            rows.append({'version':version,'document':case['id'],'format':case['format'],'status':result['status'],
                         'exact':exact,'reason':result.get('reason'),'wall_seconds':str(elapsed),'resources':usage,
                         'calls':[{key:call.get(key) for key in ['mode','status','wall_ms','child_cpu_ms','child_process_peak_rss_kib']} for call in delegate.calls],
                         'geometry_collections':len(bridge.diagnostics)})
            print(json.dumps({'version':version,'document':case['id'],'seconds':str(elapsed),'exact':exact,
                              'ocr_calls':sum(call['mode']=='ocr' for call in delegate.calls)}),flush=True)
    after=ledger_snapshot(ledger)
    if before!=after:raise ValueError('ledger_changed')
    summaries=[]
    for version in ['baseline_v10','candidate_v11']:
        for group,formats,target in [('native',['native_pdf'],Decimal(2)),('ocr',['scanned_pdf','hybrid_pdf'],Decimal(45))]:
            selected=[row for row in rows if row['version']==version and row['format'] in formats]
            if not selected:continue
            values=sorted(Decimal(row['wall_seconds']) for row in selected)
            p95=values[(95*len(values)+99)//100-1]
            summaries.append({'version':version,'group':group,'n':len(values),'p95_seconds':str(p95),'target_seconds':str(target),
                              'target_met':p95<=target,'all_exact':all(row['exact'] for row in selected),
                              'estimated_local_equivalent_usd':str(sum((Decimal(row['resources']['estimated_local_equivalent_usd']) for row in selected),Decimal(0)))})
    return {'version':'13.2-local-audit-v11','external_calls':0,'credentials_loaded':False,'ledger_before':before,'ledger_after':after,
            'rows':rows,'summaries':summaries,'architecture_approved':False,'task_13_2_complete':False,
            'limitations':['Cold independent PHP processes; native baseline N=6 and candidate OCR N=12 do not prove production capacity.',
                           'References and financial scoring are excluded from resource intervals; rate conventions are approved accounting equivalents.',
                           'No LLM inference, paid service or real invoice is used.'],
            'files_sha256':{name:sha((root/'docs'/name).read_bytes()) for name in ['extraction_poc_local_audit_v11.py','extraction_poc_native_policy_v11.py','extraction_poc_execute_guarded_v11.py']}}


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    report=audit(Path(__file__).resolve().parent.parent)
    with args.output.open('x') as stream:stream.write(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report['summaries']))
    return 0 if all(row['all_exact'] and row['target_met'] for row in report['summaries'] if row['version']=='candidate_v11') else 1


if __name__=='__main__':raise SystemExit(main())
