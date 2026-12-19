#!/usr/bin/env python3
"""Candidate v2 executor; default preparation, gated measurement and separate artifacts."""

import argparse
import copy
from decimal import Decimal
import json
from pathlib import Path
import resource
import time

import extraction_poc_corpus as corpus
from extraction_poc_compare import Experiment, PATTERN_INSTRUCTION, GENERATION_SCHEMA, score, summarize
from extraction_poc_contract import EXTRACTION_SCHEMA, validate_invoice
from extraction_poc_metrics_v2 import aggregate, cost_comparison, score_observation
from extraction_poc_resources_v2 import ResourceInterval
from extraction_poc_prepare_v2 import PreparedCorpus, code_freeze, prepare
from extraction_poc_runtime import Gemini, INSTRUCTION, Ledger, StopRun, strict_json
from extraction_poc_telemetry_v2 import MeasuredBridge, observe_response

OBSERVED_V1_CORPUS_SHA = '0efea7a7b9289e244f97bd2cff412ed5152e00a8e9222ac273a1652762c2a392'


def observation(reference, invoice):
    return {'prevalidation': score_observation(reference, invoice),
            'raw_observation_available': isinstance(invoice, dict),
            'normalization': 'reader_output_available_after_internal_reader_validation'}


class ExperimentV2(Experiment):
    def __init__(self, data, bridge, runtime, client=None):
        self.data, self.bridge, self.client = data, bridge, client
        self.runtime = Path(runtime)
        fingerprint = code_freeze(data.root)
        self.identity = {'version': '13.2-executor-v2', 'corpus': data.manifest['corpus_sha256'],
                         'code': fingerprint['code_and_inputs_sha256'], 'active_limits': fingerprint['active_limits']}
        self.observation = None
        self.shared_preparation = []
        self.runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
        identity_path = self.runtime/'identity.json'
        if identity_path.exists() and strict_json(identity_path.read_text()) != self.identity:
            raise StopRun('experiment_code_or_input_changed_previous_results_preserved')
        results_path = self.runtime/'results.json'
        if not identity_path.exists() and any(self.runtime.iterdir()):
            raise StopRun('nonempty_runtime_without_identity')
        identity_path.write_text(json.dumps(self.identity, indent=2)+'\n')
        self.patterns = {}
        self.pattern_path = self.runtime/'patterns.json'
        if self.pattern_path.exists():
            from extraction_poc_patterns import validate_pattern
            self.patterns = strict_json(self.pattern_path.read_text())
            for entry in self.patterns.values():
                validate_pattern(entry['pattern'])
                source = data.documents.get(entry.get('generation_id'))
                if (entry.get('admission') != 'generation_roundtrip' or entry.get('experiment_code') != self.identity['code']
                        or source is None or source['split'] != 'generation' or source['asset_sha256'] != entry.get('asset_sha256')):
                    raise StopRun('pattern_library_missing_functional_admission')

    def prepare_shared(self):
        if self.client is None:
            raise StopRun('live_opt_in_required')
        path = self.runtime/'shared-preparation.json'
        self.shared_preparation = strict_json(path.read_text()) if path.exists() else []
        if any(row['response'].get('status') != 'counted' for row in self.shared_preparation):
            raise StopRun('shared_token_preparation_failed_preserved_for_audit')
        done = {row['document_id'] for row in self.shared_preparation}
        for case in sorted(self.data.documents.values(), key=lambda row: row['id']):
            if case['id'] in done:
                continue
            started = time.perf_counter()
            preparation_resources = ResourceInterval()
            try:
                response = self.client.call('context:'+case['asset_sha256'], 'shared_context', 'countTokens',
                                            {'contents': [{'parts': [self.data.part(case)]}]})
            finally:
                resource_report = preparation_resources.stop()
            self.shared_preparation.append({'document_id': case['id'], 'response': response, 'resources': resource_report,
                                            'wall_ms': round((time.perf_counter()-started)*1000, 3)})
            path.write_text(json.dumps(self.shared_preparation, indent=2)+'\n')
            if response.get('status') != 'counted':
                raise StopRun('shared_token_preparation_failed_preserved_for_audit')

    def generate(self, case, arm, pattern=False):
        if self.client is None:
            raise StopRun('live_opt_in_required')
        response = copy.deepcopy(self.client.generate(case, self.data.part(case), PATTERN_INSTRUCTION if pattern else INSTRUCTION,
                                                     GENERATION_SCHEMA if pattern else EXTRACTION_SCHEMA, arm,
                                                     self.identity['code']+'/'+arm+'/'+case['id']))
        raw = response.pop('value', {})
        reference = self.data.references[case['id']]['invoice']
        observed = observe_response(reference, raw, self.bridge, with_pattern=pattern)
        self.observation = {key: observed[key] for key in ['prevalidation', 'raw_observation_available', 'normalization']}
        result = observed['result'] if response['status'] == 'generated' else {'status': 'rejected', 'reason': response['status']}
        if pattern and response['status'] == 'generated' and isinstance(raw, dict) and isinstance(raw.get('pattern'), dict):
            try:
                self.admit_pattern(case, raw['pattern'], result)
                response['pattern_status'] = 'experimental_roundtrip_verified'
            except (ValueError, TypeError, KeyError, ArithmeticError):
                response['pattern_status'] = 'rejected_untrusted_pattern'
        return {**result, 'generation': response, 'llm_used': True}

    def run(self, arms, limit=60):
        if self.data.manifest['corpus_sha256'] == OBSERVED_V1_CORPUS_SHA:
            raise StopRun('observed_v1_evaluation_requires_new_reviewed_corpus')
        order = {'generation': 0, 'development': 1, 'evaluation': 2, 'negative': 3}
        documents = sorted(self.data.documents.values(), key=lambda row: (order[row['split']], row['family'], row['id']))
        results_path = self.runtime / 'results.json'
        results = strict_json(results_path.read_text()) if results_path.exists() else []
        done = {(row['arm'], row['document_id']) for row in results}
        stop = None
        processed = 0
        active_resources = None
        try:
            for arm in arms:
                for case in documents:
                    if (arm, case['id']) in done:
                        continue
                    if processed >= limit:
                        raise StopRun('requested_batch_limit')
                    started = time.perf_counter()
                    active_resources = ResourceInterval()
                    self.observation = None
                    self.bridge.calls.clear()
                    self.bridge.observations.clear()
                    self.bridge.deadline = time.monotonic() + 90
                    if self.client:
                        self.client.deadline = self.bridge.deadline
                    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
                    if arm == 'current':
                        result = self.bridge.call('current', path=str(self.data.path(case)))
                        self.observation = observation(self.data.references[case['id']]['invoice'], result.get('invoice'))
                        if result.get('status') == 'extracted':
                            try:
                                validate_invoice(result['invoice'], allow_unresolved=False, from_bridge=True)
                            except (ValueError, TypeError, KeyError, ArithmeticError):
                                result = {'status': 'rejected', 'reason': 'invalid_extraction_contract'}
                        result['llm_used'] = False
                    elif arm == 'full':
                        result = self.generate(case, 'full')
                    else:
                        result = self.adaptive(case)
                    measured = {'arm': arm, 'document_id': case['id'], 'split': case['split'], 'format': case['format'],
                                'modality': case['modality'], 'condition': case['condition'], 'result': result,
                                'scoring': score(case, result, self.data.references[case['id']])}
                    reference = self.data.references[case['id']]['invoice']
                    if self.observation is None:
                        raw = self.bridge.observations[-1] if self.bridge.observations else None
                        self.observation = observation(reference, raw)
                    measured.update(self.observation)
                    measured['postvalidation'] = score_observation(reference, result.get('invoice') if result.get('status') == 'extracted' else None)
                    measured['accepted'] = result.get('status') == 'extracted'
                    measured['extraction_resources'] = active_resources.stop()
                    active_resources = None
                    measured['extraction_and_validation_ms'] = round((time.perf_counter() - started) * 1000, 3)
                    if result.get('status') == 'extracted' and self.data.references[case['id']]['invoice'] is not None:
                        financial = self.bridge.call('financial', invoice=result['invoice'], reference=self.data.references[case['id']]['invoice'])
                        if financial.get('status') == 'calculated':
                            keys = set(financial['reference']) | set(financial['observed'])
                            mismatches = [key for key in keys if financial['reference'].get(key) != financial['observed'].get(key)]
                            measured['financial'] = {'status': 'calculated', 'all_report_fields_equal': not mismatches,
                                                     'mismatched_fields': sorted(mismatches), 'context': financial['context'],
                                                     'duration_ms': financial['duration_ms'], 'stages': financial.get('stages', [])}
                        else:
                            measured['financial'] = financial
                    after = resource.getrusage(resource.RUSAGE_CHILDREN)
                    measured['wall_ms'] = round((time.perf_counter() - started) * 1000, 3)
                    measured['child_cpu_ms'] = round(((after.ru_utime + after.ru_stime) - (cpu.ru_utime + cpu.ru_stime)) * 1000, 3)
                    measured['process_child_peak_rss_kib'] = after.ru_maxrss
                    measured['process_child_peak_rss_scope'] = 'runner_lifetime_not_document'
                    measured['bridge_calls'] = [row for row in self.bridge.calls if row['mode'] != 'financial']
                    measured['benchmark_oracle_calls'] = [row for row in self.bridge.calls if row['mode'] == 'financial']
                    results.append(measured)
                    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
                    done.add((arm, case['id']))
                    processed += 1
                    print(json.dumps({'arm': arm, 'document': case['id'], 'status': result.get('status'), 'completed': len(results)}), flush=True)
        except StopRun as stopped:
            stop = str(stopped)
        finally:
            if active_resources is not None:
                active_resources.stop()
        summary = summarize(results, stop)
        summary['field_and_latency_strata_v2'] = aggregate(results)
        summary['cost_comparison'] = cost_comparison(None, None)
        summary['shared_preparation'] = self.shared_preparation
        summary['estimated_local_equivalent_usd_by_arm'] = {
            arm: format(sum((Decimal(row['extraction_resources']['estimated_local_equivalent_usd'])
                             for row in results if row['arm'] == arm), Decimal(0)), '.12f')
            for arm in {row['arm'] for row in results}}
        summary['cost_scope'] = 'local_estimate_only_api_billing_and_human_hours_pending'
        summary['resource_limitations'] = ['GNU time peak RSS is per subprocess, not integrated aggregate memory.',
                                           'Reader-internal rejected partial outputs may be unavailable.',
                                           'Process-tree RSS integral is sampled; human review hours and actual billing are unverified.']
        (self.runtime / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
        return summary


def main():
    parser = argparse.ArgumentParser(description='Executor candidato v2: preparação padrão e medição com guardas.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-13.2-comparison-v2'))
    parser.add_argument('--approval', type=Path)
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--env-file', type=Path)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--free-tier', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    ledger_path = root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    external_started = False
    try:
        report = prepare(root, args.corpus, ledger_path, args.approval, args.freeze)
        if not args.execute:
            print(json.dumps(report, indent=2))
            return 0
        if report['blockers'] or not args.freeze or not args.free_tier or args.env_file is None:
            raise StopRun('measurement_gates_not_satisfied_no_credentials_loaded')
        # No CLI option overrides budgets or substitutes a new ledger.
        data = PreparedCorpus(root, args.corpus)
        data.part = lambda case: data_part(data, case)
        ledger = Ledger(ledger_path, root)
        try:
            client = Gemini(ledger, args.env_file, args.free_tier)
            experiment = ExperimentV2(data, MeasuredBridge(root), args.runtime, client)
            external_started = True
            experiment.prepare_shared()
            print(json.dumps(experiment.run(['current', 'full', 'adaptive'], limit=180), indent=2))
        finally:
            ledger.db.close()
        return 0
    except (OSError, ValueError, KeyError, StopRun) as error:
        print(json.dumps({'status': 'measurement_refused', 'external_execution_started': external_started,
                          'reason': str(error) if isinstance(error, StopRun) else 'invalid_preparation_input'}))
        return 1


def data_part(data, case):
    from extraction_poc_runtime import Corpus
    return Corpus.part(data, case)


if __name__ == '__main__':
    raise SystemExit(main())
