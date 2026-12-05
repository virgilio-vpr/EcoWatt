#!/usr/bin/env python3
"""Isolated three-arm experimental runner; never deploys or publishes a pattern."""

import argparse
from collections import Counter
from decimal import Decimal
import json
import math
from pathlib import Path
import resource
import subprocess
import tempfile
import time

import extraction_poc_corpus as corpus
from extraction_poc_contract import VERSION as CONTRACT_VERSION, validate_extraction, validate_invoice
from extraction_poc_patterns import KINDS, REGULAR, SHORT, SLOTS, interpret, normalized, resolve_idle, validate_pattern
from extraction_poc_runtime import Corpus, EXTRACTION_SCHEMA, INSTRUCTION, INVOICE_SCHEMA, Gemini, Ledger, StopRun, object_schema, strict_json

OBSERVED_V1_CORPUS_SHA = '0efea7a7b9289e244f97bd2cff412ed5152e00a8e9222ac273a1652762c2a392'

ROW_SCHEMA = object_schema({
    'anchor': {'type': 'string'}, 'slot': {'type': 'string', 'enum': SLOTS},
    'item_type': {'type': 'string', 'enum': KINDS},
    'component': {'type': 'string', 'enum': ['demand', 'energy_te', 'energy_tusd', 'other']},
    'nature': {'type': 'string', 'enum': ['inductive', 'capacitive', 'not_applicable']},
    'unit': {'anyOf': [{'type': 'string', 'enum': ['kW', 'kWh']}, {'type': 'null'}]}, 'short': {'type': 'boolean'},
})
PATTERN_SCHEMA = object_schema({
    'header_labels': object_schema({key: {'type': 'string'} for key in ['reference_month', 'consumer_unit', 'subgroup', 'tariff_modality', 'total_paid']}),
    'regular_columns': {'type': 'array', 'items': {'type': 'string', 'enum': REGULAR}},
    'short_columns': {'type': 'array', 'items': {'type': 'string', 'enum': SHORT}},
    'rows': {'type': 'array', 'items': ROW_SCHEMA},
    'contracted': {'type': 'array', 'items': object_schema({'anchor': {'type': 'string'}, 'slot': {'type': 'string', 'enum': SLOTS}})},
    'metered': {'type': 'array', 'items': object_schema({'anchor': {'type': 'string'}, 'slot': {'type': 'string', 'enum': SLOTS}})},
    'signature': {'type': 'string'},
})
GENERATION_SCHEMA = object_schema({'status': {'type': 'string', 'enum': ['extracted', 'rejected']},
                                   'invoice': {'anyOf': [INVOICE_SCHEMA, {'type': 'null'}]},
                                   'pattern': {'anyOf': [PATTERN_SCHEMA, {'type': 'null'}]}})
PATTERN_INSTRUCTION = INSTRUCTION + '''
Proponha tambem um padrao declarativo experimental reutilizavel em outros meses. Nao inclua valores observados,
UC, datas, precos, coordenadas absolutas, codigo ou regex no padrao. Somente ancoras textuais e nomes de colunas.
header_labels contem os rotulos exatos antes do valor; signature e a linha COLUNAS REGULARES completa.
rows contem os rotulos de cada tipo de linha faturavel, sem unidade KW/KWH, data ou numeros; para credito use DIC.
short=true se linha nao tem QTD/PRECO/TARIFA. short_columns sempre amount,pis_cofins_amount,icms_base,icms_rate,icms_amount.
regular_columns reflete a ordem fisica das oito colunas declaradas, usando os nomes do esquema.
contracted: ancoras de demanda contratada completas ate KW, com slot. metered: rotulos DEMANDA PONTA e DEMANDA F PONTA INDU,
sem o identificador numerico inicial. Posto de linha ociosa sem rotulo e unresolved. Nao invente linhas opcionais nao vistas.
Regras e padrao sao candidatos restritos a este experimento; nao existe publicacao automatica.'''
PATTERN_INSTRUCTION += '''
DEMANDA LEI ESTADUAL 16.886/18 deve ter anchor completo, idle_demand/demand/kW/unresolved, short=true.
contracted.anchor termina em KW e inclui separadores originais; Verde slot unique. Nunca use not_applicable para demanda.
O candidato so sera admitido se reproduzir a extracao validada na propria amostra. Ao rejeitar, pattern null.'''


class Bridge:
    def __init__(self, root):
        self.root = Path(root)
        self.deadline = None

    def call(self, mode, **values):
        remaining = min(85, self.deadline - time.monotonic()) if self.deadline else 85
        if remaining <= 0:
            return {'status': 'document_timeout'}
        with tempfile.TemporaryDirectory(prefix='ecowatt-poc-bridge-') as directory:
            try:
                process = subprocess.run(['php', '-d', 'memory_limit=384M', str(self.root / 'docs/extraction_poc_bridge.php'),
                                          str(self.root / 'backend'), directory],
                                         input=corpus.canonical({'mode': mode, **values}), capture_output=True, timeout=remaining, check=False)
                if process.returncode != 0 or len(process.stdout) > 2 * 1024 * 1024:
                    return {'status': 'bridge_failed'}
                return strict_json(process.stdout)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                return {'status': 'bridge_failed'}


def normalized_data(invoice):
    result = {key: invoice.get(key) for key in ['reference_month', 'consumer_unit', 'subgroup', 'tariff_modality', 'total_paid']}
    if isinstance(result['total_paid'], str):
        result['total_paid'] = corpus.decimal(result['total_paid'], 2)
    items = []
    for row in invoice.get('items', []):
        value = {key: row.get(key) for key in row if key != 'source_label'}
        for key, scale in [('quantity', 3), ('unit_price_taxed', 5), ('tariff_rate', 5), ('amount', 2),
                           ('pis_cofins_amount', 2), ('icms_base', 2), ('icms_rate', 4), ('icms_amount', 2)]:
            if isinstance(value.get(key), str):
                value[key] = corpus.decimal(value[key], scale)
        if row.get('item_type') == 'other_charge':
            label = normalized(row.get('source_label') or '')
            value['other_label'] = 'DIC' if label.startswith('DIC') else label
        items.append(value)
    result['items'] = sorted(items, key=lambda value: corpus.canonical(value))
    return result


def field_map(invoice):
    value = normalized_data(invoice)
    result = {key: item for key, item in value.items() if key != 'items'}
    occurrences = Counter()
    for row in value['items']:
        identity = '/'.join(str(row.get(key, '')) for key in ['item_type', 'tariff_component', 'time_slot', 'reactive_nature', 'other_label'])
        occurrences[identity] += 1
        for key, item in row.items():
            result[f'items/{identity}/{occurrences[identity]}/{key}'] = item
    return result


def score(case, result, reference):
    accepted = result.get('status') == 'extracted'
    outcome = {'expected_status': case['expected_status'], 'accepted': accepted}
    if case['expected_status'] == 'reject':
        return {**outcome, 'safe_rejection': not accepted, 'critical_silent_error': accepted}
    expected = field_map(reference['invoice'])
    observed = field_map(result['invoice']) if accepted else {}
    checks = {key: key in observed and type(observed[key]) is type(value) and observed[key] == value for key, value in expected.items()}
    extra = sorted(set(observed) - set(expected))
    exact = all(checks.values()) and not extra
    return {**outcome, 'exact_match': exact, 'field_checks': checks, 'extra_fields': extra,
            'critical_silent_error': accepted and not exact}


def candidate(result, bridge, with_pattern=False):
    try:
        invoice = validate_extraction(result, with_pattern)
        if invoice is None:
            return {'status': 'rejected', 'reason': 'model_rejected_or_incomplete'}
        invoice = resolve_idle(invoice)
        validate_invoice(invoice, allow_unresolved=False)
        return bridge.call('validate', invoice=invoice)
    except (ValueError, TypeError, KeyError, ArithmeticError):
        return {'status': 'rejected', 'reason': 'deterministic_validation_failed'}


def pattern_key(pattern):
    value = json.loads(json.dumps(pattern))
    for row in value['rows'] + value['contracted'] + value['metered']:
        row['anchor'] = normalized(row['anchor'])
    for field in value['header_labels']:
        value['header_labels'][field] = normalized(value['header_labels'][field])
    value['signature'] = normalized(value['signature'])
    for key in ['rows', 'contracted', 'metered']:
        value[key] = sorted(value[key], key=lambda row: corpus.canonical(row))
    return corpus.sha(corpus.canonical(value))


class Experiment:
    def __init__(self, data, bridge, runtime, client=None):
        self.data, self.bridge, self.client = data, bridge, client
        self.runtime = Path(runtime)
        self.runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
        fingerprint = corpus.sha(b''.join((data.root / 'docs' / name).read_bytes() for name in [
            'extraction_poc_compare.py', 'extraction_poc_runtime.py', 'extraction_poc_patterns.py',
            'extraction_poc_contract.py', 'extraction_poc_bridge.php']))
        self.identity = {'corpus': data.manifest['corpus_sha256'], 'code': fingerprint,
                         'contract_version': CONTRACT_VERSION,
                         'extraction_prompt': corpus.sha(INSTRUCTION.encode()), 'generation_prompt': corpus.sha(PATTERN_INSTRUCTION.encode()),
                         'extraction_schema': corpus.sha(corpus.canonical(EXTRACTION_SCHEMA)), 'pattern_schema': corpus.sha(corpus.canonical(GENERATION_SCHEMA))}
        identity_path = self.runtime / 'identity.json'
        if identity_path.exists() and strict_json(identity_path.read_text()) != self.identity:
            raise StopRun('experiment_code_or_input_changed_previous_results_preserved')
        identity_path.write_text(json.dumps(self.identity, indent=2) + '\n')
        self.patterns = {}
        self.pattern_path = self.runtime / 'patterns.json'
        if self.pattern_path.exists():
            self.patterns = strict_json(self.pattern_path.read_text())
            for entry in self.patterns.values():
                validate_pattern(entry['pattern'])
                if entry.get('admission') != 'generation_roundtrip' or entry.get('experiment_code') != fingerprint:
                    raise StopRun('pattern_library_missing_functional_admission')
                source = data.documents.get(entry.get('generation_id'))
                if source is None or source['split'] != 'generation' or source['asset_sha256'] != entry.get('asset_sha256'):
                    raise StopRun('pattern_library_generation_source_changed')

    def admit_pattern(self, case, proposal, extracted):
        if case['split'] != 'generation' or extracted.get('status') != 'extracted':
            raise ValueError('pattern_requires_validated_generation')
        target = validate_invoice(extracted['invoice'], allow_unresolved=False, from_bridge=True)
        proposal = json.loads(json.dumps(validate_pattern(proposal)))
        path = str(self.data.path(case))
        modes = ['ocr'] if case['format'] in ['png', 'jpeg'] else ['text', 'ocr']
        for mode in modes:
            source = self.bridge.call(mode, path=path)
            if source.get('status') != 'text':
                continue
            try:
                observed = interpret(source['text'], proposal, ocr=mode == 'ocr')
                verified = candidate({'status': 'extracted', 'invoice': observed}, self.bridge)
            except (ValueError, TypeError, KeyError, ArithmeticError):
                continue
            if verified.get('status') == 'extracted' and (normalized_data(verified['invoice']) != normalized_data(target)
                    or sorted(verified['invoice'].get('warnings', [])) != sorted(target.get('warnings', []))):
                raise ValueError('pattern_generation_source_conflict')
            if verified.get('status') == 'extracted':
                key = pattern_key(proposal)
                self.patterns.setdefault(key, {'pattern': proposal, 'generation_id': case['id'], 'experimental_only': True,
                                              'admission': 'generation_roundtrip', 'experiment_code': self.identity['code'],
                                              'asset_sha256': case['asset_sha256'], 'verified_source': mode})
                self.pattern_path.write_text(json.dumps(self.patterns, indent=2) + '\n')
                return key
        raise ValueError('pattern_generation_roundtrip_failed')

    def generate(self, case, arm, pattern=False):
        if self.client is None:
            raise StopRun('live_opt_in_required')
        response = self.client.generate(case, self.data.part(case), PATTERN_INSTRUCTION if pattern else INSTRUCTION,
                                        GENERATION_SCHEMA if pattern else EXTRACTION_SCHEMA, arm,
                                        self.identity['code'] + '/' + arm + '/' + case['id'])
        response_value = response.pop('value', {})
        normalized_result = candidate(response_value, self.bridge, with_pattern=pattern) if response['status'] == 'generated' else {'status': 'rejected', 'reason': response['status']}
        if pattern and response['status'] == 'generated' and isinstance(response_value, dict) and isinstance(response_value.get('pattern'), dict):
            try:
                self.admit_pattern(case, response_value['pattern'], normalized_result)
                response['pattern_status'] = 'experimental_roundtrip_verified'
            except (ValueError, TypeError, KeyError):
                response['pattern_status'] = 'rejected_untrusted_pattern'
        return {**normalized_result, 'generation': response, 'llm_used': True}

    def adaptive(self, case):
        if case['split'] == 'generation':
            return self.generate(case, 'adaptive', True)
        native = {'status': 'rejected'}
        path = str(self.data.path(case))
        if case['format'] not in ['png', 'jpeg']:
            native = self.bridge.call('text', path=path)
        attempts = []
        partial = []
        for ocr in [False, True]:
            if ocr:
                text_result = self.bridge.call('ocr', path=path)
            else:
                text_result = native
            attempts.append({key: value for key, value in text_result.items() if key != 'text'})
            if text_result.get('status') != 'text':
                continue
            successes = []
            for key, entry in self.patterns.items():
                try:
                    invoice = interpret(text_result['text'], entry['pattern'], ocr)
                    if not ocr:
                        partial.append(invoice)
                    checked = candidate({'status': 'extracted', 'invoice': invoice}, self.bridge)
                    if checked.get('status') == 'extracted':
                        successes.append((key, checked))
                except (ValueError, TypeError, KeyError, ArithmeticError):
                    continue
            if successes:
                keys = {corpus.sha(corpus.canonical(normalized_data(result['invoice']))) for _, result in successes}
                if len(keys) != 1:
                    break
                selected, result = successes[0]
                if ocr:
                    for existing in partial:
                        before, after = field_map(existing), field_map(result['invoice'])
                        if any(key in after and after[key] != value for key, value in before.items()):
                            return {'status': 'rejected', 'reason': 'native_ocr_conflict', 'llm_used': False, 'local_attempts': attempts}
                return {**result, 'llm_used': False, 'pattern_id': selected, 'local_attempts': attempts,
                        'method': 'ocr_pattern' if ocr else 'native_pattern'}
        generated = self.generate(case, 'adaptive')
        return {**generated, 'local_attempts': attempts, 'fallback_reason': 'unknown_ambiguous_or_insufficient_pattern'}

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
        try:
            for arm in arms:
                for case in documents:
                    if (arm, case['id']) in done:
                        continue
                    if processed >= limit:
                        raise StopRun('requested_batch_limit')
                    started = time.perf_counter()
                    self.bridge.deadline = time.monotonic() + 90
                    if self.client:
                        self.client.deadline = self.bridge.deadline
                    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
                    if arm == 'current':
                        result = self.bridge.call('current', path=str(self.data.path(case)))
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
                    results.append(measured)
                    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
                    done.add((arm, case['id']))
                    processed += 1
                    print(json.dumps({'arm': arm, 'document': case['id'], 'status': result.get('status'), 'completed': len(results)}), flush=True)
        except StopRun as stopped:
            stop = str(stopped)
        summary = summarize(results, stop)
        (self.runtime / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
        return summary


def summarize(results, stop):
    summary = {'status': 'partial' if stop else 'completed_requested_arms', 'stop_reason': stop, 'arms': {}, 'architecture_approved': False}
    for arm in ['current', 'full', 'adaptive']:
        rows = [row for row in results if row['arm'] == arm]
        if not rows:
            continue
        evaluation = [row for row in rows if row['split'] == 'evaluation']
        negatives = [row for row in rows if row['split'] == 'negative']
        latencies = sorted(row['extraction_and_validation_ms'] for row in evaluation)
        checks = [check for row in evaluation for check in row['scoring'].get('field_checks', {}).values()]
        financial = [row.get('financial', {}) for row in evaluation if row['scoring']['accepted']]
        summary['arms'][arm] = {
            'documents_processed': len(rows), 'evaluation_processed': len(evaluation),
            'evaluation_exact_and_accepted': sum(row['scoring'].get('exact_match', False) for row in evaluation),
            'critical_silent_errors': sum(row['scoring']['critical_silent_error'] for row in rows if row['split'] in ['evaluation', 'negative']),
            'negative_processed': len(negatives), 'negative_safely_rejected': sum(row['scoring']['safe_rejection'] for row in negatives),
            'expected_field_checks': len(checks), 'exact_field_checks': sum(checks),
            'known_evaluation_no_llm': sum(not row['result'].get('llm_used') and row['scoring'].get('exact_match', False) for row in evaluation if row['condition'] == 'known_layout'),
            'evaluation_planned': 30, 'negative_planned': 12,
            'evaluation_extraction_validation_p95_ms': latencies[math.ceil(len(latencies) * 0.95) - 1] if latencies else None,
            'financial_snapshots_compared': sum(row.get('status') == 'calculated' for row in financial),
            'financial_snapshots_equal': sum(row.get('all_report_fields_equal', False) for row in financial),
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description='Comparação experimental isolada de 13.2; padrão dry-run.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v1'))
    parser.add_argument('--runtime', type=Path, default=Path('/tmp/ecowatt-13.2-comparison-v1'))
    parser.add_argument('--usage-ledger', type=Path,
                        default=Path(__file__).resolve().parent.parent / 'backend/storage/app/private/phase-13.2/usage.sqlite')
    parser.add_argument('--arm', choices=['current', 'full', 'adaptive', 'all'], default='all')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--free-tier-confirmed', action='store_true')
    parser.add_argument('--env-file', type=Path)
    parser.add_argument('--limit', type=int, default=180)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    try:
        manifest = strict_json((root / 'docs/phase-13.2-synthetic-manifest.json').read_text())
        if manifest['corpus_sha256'] == OBSERVED_V1_CORPUS_SHA:
            print(json.dumps({'status': 'stopped' if args.execute else 'dry_run', 'documents': len(manifest['documents']),
                              'external_calls': 0, 'contract_version': CONTRACT_VERSION, 'observed_evaluation_blocked': True,
                              'reason': 'observed_v1_evaluation_requires_new_reviewed_corpus'}))
            return 1 if args.execute else 0
        data = Corpus(root, args.corpus, root / 'docs/phase-13.2-reference-approval.json')
        if not args.execute:
            print(json.dumps({'status': 'dry_run', 'documents': len(data.documents), 'corpus_sha256': data.manifest['corpus_sha256'],
                              'review_confirmed': True, 'external_calls': 0, 'arms': ['current', 'full', 'adaptive'],
                              'contract_version': CONTRACT_VERSION,
                              'observed_evaluation_blocked': data.manifest['corpus_sha256'] == OBSERVED_V1_CORPUS_SHA}))
            return 0
        arms = ['current', 'full', 'adaptive'] if args.arm == 'all' else [args.arm]
        if any(arm != 'current' for arm in arms) and not args.live:
            raise StopRun('live_opt_in_required')
        ledger = Ledger(args.usage_ledger, root) if args.live else None
        client = Gemini(ledger, args.env_file, args.free_tier_confirmed) if ledger else None
        experiment = Experiment(data, Bridge(root), args.runtime, client)
        summary = experiment.run(arms, args.limit)
        if ledger:
            summary['external_request_counts_including_history'] = ledger.counts()
            (args.runtime / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, StopRun) as error:
        print(json.dumps({'status': 'stopped', 'reason': str(error) if isinstance(error, StopRun) else 'invalid_or_unavailable_frozen_inputs'}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
