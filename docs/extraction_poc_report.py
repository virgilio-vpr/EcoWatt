"""Consolidate the frozen synthetic experiment without network or learning."""

import collections
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys

root = Path(__file__).resolve().parent.parent
frozen = json.loads((root / 'docs/phase-13.2-comparison-summary.json').read_text())
measured_source = b''.join((root / 'docs' / name).read_bytes() for name in [
    'extraction_poc_compare.py', 'extraction_poc_runtime.py', 'extraction_poc_patterns.py', 'extraction_poc_bridge.php'])
if hashlib.sha256(measured_source).hexdigest() != frozen['identity']['code']:
    raise SystemExit('Historical experiment requires measured commit 132b8a1; existing artifacts preserved.')
sys.path.insert(0, str(root / 'docs'))
from extraction_poc_compare import summarize, field_map
from extraction_poc_patterns import resolve_idle, interpret
import extraction_poc_corpus as corpus

paths = [Path('/tmp/ecowatt-13.2-comparison-v1'), Path('/tmp/ecowatt-13.2-comparison-full-v1'), Path('/tmp/ecowatt-13.2-comparison-adaptive-v1')]
results, identities, runtime_summaries = [], [], []
for path in paths:
    if (path / 'results.json').exists():
        results.extend(json.loads((path / 'results.json').read_text()))
        identities.append(json.loads((path / 'identity.json').read_text()))
        runtime_summaries.append(json.loads((path / 'summary.json').read_text()))
if len({json.dumps(value, sort_keys=True) for value in identities}) != 1:
    raise ValueError('Different frozen experiment identities')
if len({(row['arm'], row['document_id']) for row in results}) != len(results):
    raise ValueError('Duplicate observations')
complete = len(results) == 180
summary = summarize(results, None if complete else 'incomplete_comparative_coverage')
summary.update(reference_approved=True, identity=identities[0],
               measured_code_commit='132b8a18651057493425788a487d3d63b828eae4', expected_documents_per_arm=60,
               expected_evaluation_per_arm=30, expected_negative_per_arm=12,
               runtime_summaries=runtime_summaries, full_comparison_complete=complete,
               task_13_2_complete=False, task_13_3_started=False,
               production_changes=False, real_documents_transmitted=False)
for arm, metrics in summary['arms'].items():
    rows = [row for row in results if row['arm'] == arm]
    evaluation = [row for row in rows if row['split'] == 'evaluation']
    metrics['strata'] = {}
    for dimension in ['format', 'modality', 'condition']:
        metrics['strata'][dimension] = {}
        for label in sorted({row[dimension] for row in evaluation}):
            group = [row for row in evaluation if row[dimension] == label]
            times = sorted(row['extraction_and_validation_ms'] for row in group)
            fields = [value for row in group for value in row['scoring'].get('field_checks', {}).values()]
            metrics['strata'][dimension][label] = {
                'n': len(group), 'exact_and_accepted': sum(row['scoring'].get('exact_match', False) for row in group),
                'critical_silent_errors': sum(row['scoring']['critical_silent_error'] for row in group),
                'field_checks': len(fields), 'correct_fields': sum(fields),
                'extraction_validation_ms': {'median': times[len(times)//2] if len(times)%2 else sum(times[len(times)//2-1:len(times)//2+1])/2,
                                             'p95_nearest_rank': times[math.ceil(len(times)*.95)-1], 'max': times[-1]}}
    field_totals = collections.defaultdict(lambda: {'expected': 0, 'correct': 0})
    for row in evaluation:
        for field, value in row['scoring'].get('field_checks', {}).items():
            category = field.split('/')[-1]
            field_totals[category]['expected'] += 1
            field_totals[category]['correct'] += int(value)
    metrics['per_field'] = dict(sorted(field_totals.items()))
    metrics['critical_silent_error_documents'] = [row['document_id'] for row in rows if row['split'] in ['evaluation', 'negative'] and row['scoring']['critical_silent_error']]
    metrics['rejection_reasons'] = dict(collections.Counter(row['result'].get('reason') or row['result'].get('exception_type') or row['result'].get('generation', {}).get('status') or row['result'].get('status') for row in rows if row['result']['status'] != 'extracted'))
    cpu_seconds = sum((Decimal(str(row['child_cpu_ms'])) / 1000 for row in rows), Decimal(0))
    memory_gib_hours = sum((Decimal(row['process_child_peak_rss_kib']) / 1048576 * Decimal(str(row['wall_ms'])) / 3600000 for row in rows), Decimal(0))
    proxy = cpu_seconds / 3600 * Decimal('.10') + memory_gib_hours * Decimal('.01')
    metrics['local_resources_including_benchmark_oracle'] = {'child_cpu_seconds': str(cpu_seconds),
        'cumulative_child_peak_rss_kib': max(row['process_child_peak_rss_kib'] for row in rows),
        'memory_proxy_gib_hours': str(memory_gib_hours), 'estimated_cpu_memory_proxy_usd': str(proxy.quantize(Decimal('.000001'))),
        'exact_integrated_stage_memory_available': False, 'human_review_hours': None}
db = sqlite3.connect(root / 'backend/storage/app/private/phase-13.2/usage.sqlite')
attempts = []
for identifier, operation, arm, method, reserved, response in db.execute('SELECT id,operation,arm,method,reserved_cost,result FROM attempts ORDER BY id'):
    value = json.loads(response) if response else {'status': 'unresolved'}
    value.pop('value', None)
    attempts.append({'id': identifier, 'operation': operation, 'arm': arm, 'method': method,
                     'reserved_shadow_usd': reserved, 'result': value})
references = json.loads((root / 'docs/phase-13.2-synthetic-reference.json').read_text())
raw_responses = {}
for operation, response in db.execute("SELECT operation,result FROM attempts WHERE method='generateContent' AND result IS NOT NULL"):
    raw_responses[operation.split(':', 1)[0]] = json.loads(response)
for row in results:
    if row['split'] != 'evaluation':
        continue
    expected = field_map(references[row['document_id']]['invoice'])
    operation = identities[0]['code'] + '/' + row['arm'] + '/' + row['document_id']
    response = raw_responses.get(operation)
    if response is not None:
        raw = response.get('value')
        invoice = raw.get('invoice') if isinstance(raw, dict) else None
        try:
            observed = field_map(resolve_idle(invoice)) if isinstance(invoice, dict) else {}
            status = 'model_fields_before_common_validation'
        except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
            observed, status = {}, 'malformed_model_fields_unscorable'
        checks = {key: key in observed and type(observed[key]) is type(value) and observed[key] == value for key,value in expected.items()}
        row['prevalidation_diagnostic'] = {'status': status, 'field_checks': checks, 'observed_field_values': observed,
                                           'extra_fields': sorted(set(observed)-set(expected))}
    else:
        row['prevalidation_diagnostic'] = {'status': 'accepted_local_output' if row['scoring']['accepted'] else 'no_local_partial_output_available',
                                          'field_checks': row['scoring']['field_checks']}
for arm, metrics in summary['arms'].items():
    rows = [row for row in results if row['arm'] == arm and row['split'] == 'evaluation']
    checks = [value for row in rows for value in row['prevalidation_diagnostic']['field_checks'].values()]
    metrics['prevalidation_diagnostic'] = {'expected_field_checks': len(checks), 'exact_field_checks': sum(checks),
        'local_partial_outputs_unavailable': sum(row['prevalidation_diagnostic']['status'] == 'no_local_partial_output_available' for row in rows),
        'per_field': {}}
    for row in rows:
        for key, value in row['prevalidation_diagnostic']['field_checks'].items():
            count = metrics['prevalidation_diagnostic']['per_field'].setdefault(key.split('/')[-1], {'expected':0,'correct':0})
            count['expected'] += 1
            count['correct'] += int(value)
for arm, metrics in summary['arms'].items():
    evaluations = [row for row in results if row['arm'] == arm and row['split'] == 'evaluation']
    expected = metrics['prevalidation_diagnostic']['expected_field_checks']
    correct = metrics['prevalidation_diagnostic']['exact_field_checks']
    observed = sum(len(row['prevalidation_diagnostic'].get('observed_field_values', field_map(row['result']['invoice']) if row['scoring']['accepted'] else {})) for row in evaluations)
    metrics['prevalidation_diagnostic']['observed_fields'] = observed
    metrics['prevalidation_diagnostic']['precision_of_available_outputs'] = str(Decimal(correct)/Decimal(observed)) if observed else None
    metrics['prevalidation_diagnostic']['reference_field_recall_including_missing'] = str(Decimal(correct)/Decimal(expected)) if expected else None
    metrics['prevalidation_diagnostic']['expected_items'] = sum(key.endswith('/item_type') for row in evaluations for key in row['scoring']['field_checks'])
    metrics['prevalidation_diagnostic']['matched_items'] = sum(value for row in evaluations for key,value in row['prevalidation_diagnostic']['field_checks'].items() if key.endswith('/item_type'))
summary['external_requests_including_history'] = len(attempts)
summary['external_request_counts'] = [{'arm': arm, 'method': method, 'n': count} for (arm, method), count in sorted(collections.Counter((row['arm'],row['method']) for row in attempts).items())]
summary['shadow_reservation_usd'] = str(sum((Decimal(row['reserved_shadow_usd']) for row in attempts), Decimal(0)))
summary['free_tier_expected_api_usd'] = '0.00'
summary['billing_independently_verified'] = False
summary['cost_reduction_criterion_conclusive'] = False
summary['limitations'] = ['Only one provider executed; other providers not benchmarked.',
    'No paid API or real document processing authorized by this benchmark.',
    'Local token-count metadata reused across arms; no extraction response shared.',
    'Full arm timing includes first token-count HTTP; adaptive can reuse that metadata.',
    'Initial local measurement overlapped regression; latency is not an isolated production capacity test.',
    'Memory is a cumulative subprocess peak proxy, not exact integrated stage memory.',
    'Resource accounting measures child CPU; Python driver CPU is not separately integrated.',
    'Rejected local partial outputs were not captured; their prevalidation fields remain missing.',
    'Human review duration not timed; total cost and savings gate remain inconclusive.',
    'Negative prompt-injection acceptance by local reader does not prove instruction execution or data exfiltration.']
out = Path('/tmp/ecowatt-13.2-export')
out.mkdir(exist_ok=True)
for name, value in [('phase-13.2-comparison-results.json', results), ('phase-13.2-comparison-summary.json', summary),
                    ('phase-13.2-comparison-attempts.json', attempts)]:
    (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
adaptive = paths[-1]/'patterns.json'
if adaptive.exists():
    patterns = json.loads(adaptive.read_text())
    summary['adaptive_pattern_candidates_stored'] = len(patterns)
    sources = {case['id']: case for case in corpus.cases()}
    summary['adaptive_generation_source_replay'] = []
    for key, entry in patterns.items():
        try:
            interpret('\n'.join(sources[entry['generation_id']]['lines']), entry['pattern'])
            status, reason = 'parsed', None
        except (ValueError, TypeError, KeyError, ArithmeticError, IndexError) as error:
            status, reason = 'rejected', type(error).__name__ + ': ' + str(error)
        summary['adaptive_generation_source_replay'].append({'pattern_id': key, 'generation_id': entry['generation_id'], 'status': status, 'reason': reason})
    (out/'phase-13.2-experimental-patterns.json').write_bytes(adaptive.read_bytes())
print(json.dumps({arm: {key: metrics[key] for key in ['documents_processed','evaluation_exact_and_accepted','negative_safely_rejected','known_evaluation_no_llm','evaluation_extraction_validation_p95_ms']} for arm, metrics in summary['arms'].items()},indent=2))

(out/'phase-13.2-comparison-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
