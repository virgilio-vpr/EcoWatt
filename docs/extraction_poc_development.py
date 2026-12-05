"""Offline generation/development conformance; never calls or configures a provider."""

import argparse
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace

import extraction_poc_corpus as corpus
from extraction_poc_compare import Bridge, Experiment, candidate, field_map, GENERATION_SCHEMA, PATTERN_INSTRUCTION
from extraction_poc_contract import VERSION, provider_schema, validate_extraction
from extraction_poc_patterns import REGULAR, SHORT, interpret, validate_pattern
from extraction_poc_runtime import EXTRACTION_SCHEMA, INSTRUCTION, strict_json


class GenerationSourceBridge(Bridge):
    """Manual text source with the real PHP validation adapter, for conformance only."""

    def __init__(self, root, source):
        super().__init__(root)
        self.source = source

    def call(self, mode, **kwargs):
        if mode in ['text', 'ocr']:
            return {'status': 'text', 'text': self.source}
        return super().call(mode, **kwargs)


def manual_pattern(family):
    """Manual conformance fixture from generation labels; not a model candidate."""
    blue = family < 3
    rows = []
    for slot, label in ([('peak', 'DEMANDA PONTA'), ('off_peak', 'DEMANDA FORA DE PONTA')] if blue else [('unique', 'DEMANDA')]):
        rows.append({'anchor': label, 'slot': slot, 'item_type': 'measured_demand', 'component': 'demand',
                     'nature': 'not_applicable', 'unit': 'kW', 'short': False})
    for slot, post in [('peak', 'PONTA'), ('off_peak', 'FORA DE PONTA')]:
        for component, label in [('energy_te', 'TE'), ('energy_tusd', 'TUSD')]:
            rows.append({'anchor': 'CONSUMO ATIVO ' + post + ' ' + label, 'slot': slot, 'item_type': 'active_consumption',
                         'component': component, 'nature': 'not_applicable', 'unit': 'kWh', 'short': False})
    rows.extend([
        {'anchor': 'DEMANDA LEI ESTADUAL 16.886/18', 'slot': 'unresolved', 'item_type': 'idle_demand',
         'component': 'demand', 'nature': 'not_applicable', 'unit': 'kW', 'short': True},
        {'anchor': 'DIC', 'slot': 'not_applicable', 'item_type': 'other_charge',
         'component': 'other', 'nature': 'not_applicable', 'unit': None, 'short': True},
    ])
    columns = ['amount', 'quantity', 'unit_price_taxed', *REGULAR[3:]] if family % 3 == 2 else REGULAR[:]
    signature = ('VALOR QTD PRECO' if family % 3 == 2 else 'QTD PRECO VALOR') + ' PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA'
    return {'header_labels': {'reference_month': 'Mes/Ano:', 'consumer_unit': 'Unidade Consumidora:', 'subgroup': 'Subgrupo:',
                              'tariff_modality': 'Modalidade tarifaria:', 'total_paid': 'TOTAL A PAGAR'},
            'regular_columns': columns, 'short_columns': SHORT[:], 'rows': rows,
            'contracted': ([{'anchor': 'Demanda ponta - KW', 'slot': 'peak'}, {'anchor': 'Demanda fora de ponta - KW', 'slot': 'off_peak'}]
                           if blue else [{'anchor': 'Demanda - KW', 'slot': 'unique'}]),
            'metered': [{'anchor': 'DEMANDA PONTA', 'slot': 'peak'}, {'anchor': 'DEMANDA F PONTA INDU', 'slot': 'off_peak'}],
            'signature': 'COLUNAS REGULARES: ' + signature}


def development_cases(root):
    docs = root / 'docs'
    manifest = strict_json((docs / 'phase-13.2-synthetic-manifest.json').read_text())
    approval = strict_json((docs / 'phase-13.2-reference-approval.json').read_text())
    references_path = docs / 'phase-13.2-synthetic-reference.json'
    if (corpus.sha((docs / 'extraction_poc_corpus.py').read_bytes()) != manifest['generator_sha256']
            or corpus.sha(corpus.canonical(manifest['documents'])) != manifest['corpus_sha256']
            or approval.get('approved_for_comparative_measurement') is not True
            or approval['corpus_sha256'] != manifest['corpus_sha256']
            or approval['references_file_sha256'] != corpus.sha(references_path.read_bytes())):
        raise ValueError('frozen_development_source_changed')
    descriptors = {row['id']: row for row in manifest['documents'] if row['split'] in ['generation', 'development']}
    cases = [case for case in corpus.cases() if case['split'] in ['generation', 'development']]
    if len(cases) != 18 or set(descriptors) != {case['id'] for case in cases}:
        raise ValueError('invalid_development_selection')
    references = strict_json(references_path.read_text())
    for case in cases:
        if corpus.sha(corpus.canonical(references[case['id']])) != descriptors[case['id']]['reference_sha256']:
            raise ValueError('changed_development_reference')
        case['asset_sha256'] = descriptors[case['id']]['asset_sha256']
    return cases, {case['id']: references[case['id']]['invoice'] for case in cases}


def run(root, output):
    cases, references = development_cases(root)
    if output.exists():
        raise ValueError('output_already_exists')
    ledger_path = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    if Path(str(ledger_path) + '-wal').exists() and Path(str(ledger_path) + '-wal').stat().st_size:
        raise ValueError('accounting_has_active_wal')
    ledger_before = corpus.sha(ledger_path.read_bytes())
    db = sqlite3.connect(ledger_path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    total_before = db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
    old = strict_json((root / 'docs/phase-13.2-comparison-summary.json').read_text())
    bridge = Bridge(root)
    rows, replay = [], []
    for case in cases:
        family = int(case['family'].split('-')[-1]) - 1
        parsed = interpret('\n'.join(case['lines']), manual_pattern(family))
        validated = candidate({'status': 'extracted', 'invoice': parsed}, bridge)
        exact = validated.get('status') == 'extracted' and field_map(validated['invoice']) == field_map(references[case['id']])
        financial = bridge.call('financial', invoice=validated['invoice'], reference=references[case['id']]) if exact else {}
        admitted = False
        if exact and case['split'] == 'generation':
            with tempfile.TemporaryDirectory(prefix='ecowatt-offline-admission-') as directory:
                data = SimpleNamespace(root=root, manifest={'corpus_sha256': 'offline-manual-conformance'},
                                       path=lambda selected: '/synthetic/manual-source')
                experiment = Experiment(data, GenerationSourceBridge(root, '\n'.join(case['lines'])), Path(directory))
                experiment.admit_pattern(case, manual_pattern(family), validated)
                admitted = True
        cached_context = db.execute('SELECT result FROM attempts WHERE operation=?', ('context:' + case['asset_sha256'],)).fetchone()
        if cached_context is None:
            raise ValueError('missing_cached_context')
        tokens = strict_json(cached_context[0])['document_tokens']
        rows.append({'id': case['id'], 'split': case['split'], 'family': case['family'],
                     'manual_text_fixture_exact': exact,
                     'financial_equal': financial.get('status') == 'calculated' and financial['reference'] == financial['observed'],
                     'manual_roundtrip_admitted': admitted, 'cached_document_tokens': tokens,
                     'database': financial.get('database'), 'llm_generated': False, 'pdf_or_ocr_exercised': False})
        for arm in ['full', 'adaptive']:
            operation = old['identity']['code'] + '/' + arm + '/' + case['id'] + ':%'
            found = db.execute('SELECT result FROM attempts WHERE operation LIKE ?', (operation,)).fetchall()
            if len(found) != 1:
                raise ValueError('missing_or_ambiguous_cached_development_response')
            response = strict_json(found[0][0])
            try:
                invoice = validate_extraction(response.get('value'), with_pattern=arm == 'adaptive' and case['split'] == 'generation')
                status = 'contract_valid' if invoice is not None else 'model_rejected'
            except (ValueError, TypeError, KeyError, ArithmeticError):
                status = 'contract_rejected'
            replay.append({'id': case['id'], 'split': case['split'], 'arm': arm, 'status': status})
    old_patterns = strict_json((root / 'docs/phase-13.2-experimental-patterns.json').read_text())
    pattern_replay = []
    for key, entry in old_patterns.items():
        if entry['generation_id'] not in {case['id'] for case in cases if case['split'] == 'generation'}:
            raise ValueError('non_generation_pattern_not_allowed')
        try:
            validate_pattern(entry['pattern'])
            status = 'structurally_valid_requires_roundtrip'
        except (ValueError, TypeError, KeyError):
            status = 'rejected_semantics_or_anchor'
        pattern_replay.append({'id': key, 'generation_id': entry['generation_id'], 'status': status})
    db.close()
    if corpus.sha(ledger_path.read_bytes()) != ledger_before:
        raise ValueError('accounting_changed_during_offline_run')
    bounds = {name: len(instruction.encode()) + len(corpus.canonical(provider_schema(schema))) + 2048
              for name, instruction, schema in [('full', INSTRUCTION, EXTRACTION_SCHEMA), ('generation', PATTERN_INSTRUCTION, GENERATION_SCHEMA)]}
    report = {'status': 'offline_development_only', 'contract_version': VERSION, 'external_calls': 0,
              'ledger_attempts_before': total_before, 'ledger_attempts_after': total_before, 'ledger_unchanged': True,
              'ledger_sha256': ledger_before, 'generation_documents': 6, 'development_documents': 12,
              'evaluation_documents_processed': 0, 'negative_evaluation_documents_processed': 0,
              'manual_fixture_exact': sum(row['manual_text_fixture_exact'] for row in rows),
              'manual_fixture_financial_equal': sum(row['financial_equal'] for row in rows),
              'manual_generation_roundtrips': sum(row['manual_roundtrip_admitted'] for row in rows),
              'manual_patterns_are_llm_output': False, 'architecture_approved': False, 'task_13_2_complete': False,
              'prompt_schema_byte_bound_excluding_document_tokens': bounds,
              'cached_input_reservation_fits': all(bounds['generation' if row['split'] == 'generation' else 'full'] + row['cached_document_tokens'] <= 12000 for row in rows),
              'cached_response_contract_valid': sum(row['status'] == 'contract_valid' for row in replay),
              'cached_response_contract_rejected': sum(row['status'] == 'contract_rejected' for row in replay),
              'documents': rows, 'cached_development_replay': replay, 'previous_candidate_replay': pattern_replay,
              'code_sha256': {name: corpus.sha((root / 'docs' / name).read_bytes()) for name in [
                  'extraction_poc_contract.py', 'extraction_poc_compare.py', 'extraction_poc_patterns.py',
                  'extraction_poc_runtime.py', 'extraction_poc_development.py']}}
    output.mkdir(parents=True, mode=0o700)
    (output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'external_calls', 'ledger_attempts_after', 'manual_fixture_exact',
                                                'manual_fixture_financial_equal', 'cached_response_contract_valid',
                                                'prompt_schema_byte_bound_excluding_document_tokens']}, indent=2))
    return 0 if all(row['manual_text_fixture_exact'] and row['financial_equal'] for row in rows) else 1


def main():
    parser = argparse.ArgumentParser(description='Preparação offline da PoC, somente geração/desenvolvimento.')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--output', type=Path, default=Path('/tmp/ecowatt-13.2-offline-v2'))
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'status': 'dry_run', 'external_calls': 0, 'generation': 6, 'development': 12, 'evaluation': 0}))
        return 0
    return run(Path(__file__).resolve().parent.parent, args.output)


if __name__ == '__main__':
    raise SystemExit(main())
