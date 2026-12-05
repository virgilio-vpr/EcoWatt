#!/usr/bin/env python3
"""Offline generation/development correction rehearsal for the v2 synthetic corpus."""

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

import extraction_poc_corpus_v2 as corpus_v2
from extraction_poc_compare import field_map
from extraction_poc_contract import validate_invoice
from extraction_poc_patterns import REGULAR, SHORT, interpret, validate_pattern


def sha(value):
    return hashlib.sha256(value).digest().hex()


def manual_pattern_v2(case):
    blue = case['modality'] == 'blue'
    if blue:
        contracted = [
            {'anchor': 'Demanda ponta - KW', 'slot': 'peak'},
            {'anchor': 'Demanda fora de ponta - KW', 'slot': 'off_peak'},
        ]
    else:
        contracted = [{'anchor': 'Demanda - KW', 'slot': 'unique'}]

    rows = []
    metered_slots = [('peak', 'DEMANDA PONTA'), ('off_peak', 'DEMANDA F PONTA INDU')]
    for slot, anchor in ((('peak', 'DEMANDA PONTA'), ('off_peak', 'DEMANDA FORA DE PONTA')) if blue
                         else [('unique', 'DEMANDA')]):
        rows.append({'anchor': anchor, 'slot': slot, 'item_type': 'measured_demand',
                     'component': 'demand', 'nature': 'not_applicable', 'unit': 'kW', 'short': False})

    demand_slot = [('peak', 'PONTA'), ('off_peak', 'FORA DE PONTA')]
    for slot, post in demand_slot:
        for component, label in [('energy_te', 'TE'), ('energy_tusd', 'TUSD')]:
            rows.append({'anchor': 'CONSUMO ATIVO ' + post + ' ' + label, 'slot': slot,
                         'item_type': 'active_consumption', 'component': component,
                         'nature': 'not_applicable', 'unit': 'kWh', 'short': False})

    rows.append({'anchor': 'DEMANDA LEI ESTADUAL 16.886/18', 'slot': 'unresolved',
                 'item_type': 'idle_demand', 'component': 'demand',
                 'nature': 'not_applicable', 'unit': 'kW', 'short': True})
    rows.append({'anchor': 'DIC', 'slot': 'not_applicable',
                 'item_type': 'other_charge', 'component': 'other',
                 'nature': 'not_applicable', 'unit': None, 'short': True})

    signature = next(line for line in case['lines'] if line.startswith('COLUNAS REGULARES'))
    if 'VALOR QTD PRECO' in signature:
        columns = ['amount', 'quantity', 'unit_price_taxed', *REGULAR[3:]]
    else:
        columns = REGULAR[:]

    pattern = {
        'header_labels': {
            'reference_month': 'Mes/Ano:',
            'consumer_unit': 'Unidade Consumidora:',
            'subgroup': 'Subgrupo:',
            'tariff_modality': 'Modalidade tarifaria:',
            'total_paid': 'TOTAL A PAGAR',
        },
        'regular_columns': columns,
        'short_columns': SHORT[:],
        'rows': rows,
        'contracted': contracted,
        'metered': ([{'anchor': 'DEMANDA PONTA', 'slot': 'peak'},
                     {'anchor': 'DEMANDA F PONTA INDU', 'slot': 'off_peak'}] if blue
                    else [{'anchor': 'DEMANDA PONTA', 'slot': 'peak'},
                          {'anchor': 'DEMANDA F PONTA INDU', 'slot': 'off_peak'}]),
        'signature': signature,
    }
    validate_pattern(pattern)
    return pattern


def ledger_snapshot(path):
    path = Path(path)
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True) as db:
        attempts = db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
        interrupted = db.execute('SELECT COUNT(*) FROM attempts WHERE result IS NULL').fetchone()[0]
    return {'attempts': attempts, 'interrupted': interrupted}


def run(root, output):
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    before = ledger.read_bytes()
    before_count = ledger_snapshot(ledger)
    documents = [case for case in corpus_v2.cases() if case['split'] in ('generation', 'development')]
    if len(documents) != 18:
        raise ValueError('expected_18_generation_development_documents')

    rows = []
    generation_roundtrips = 0
    for case in documents:
        pattern = manual_pattern_v2(case)
        parsed = interpret('\n'.join(case['lines']), pattern)
        invoice = validate_invoice(parsed)
        exact = field_map(invoice) == field_map(case['reference'])
        rows.append({
            'id': case['id'],
            'split': case['split'],
            'pattern_validation': 'valid',
            'roundtrip_exact': exact,
            'financial_arithmetic_exact': all(
                row['quantity'] is None or row['unit_price_taxed'] is None
                or __import__('decimal').Decimal(row['quantity']) * __import__('decimal').Decimal(row['unit_price_taxed'])
                == __import__('decimal').Decimal(row['amount'])
                for row in invoice['items']
            ),
        })
        if case['split'] == 'generation' and exact:
            generation_roundtrips += 1

    after_count = ledger_snapshot(ledger)
    if ledger.read_bytes() != before or before_count != after_count:
        raise ValueError('ledger_changed_during_offline_correction')

    report = {
        'status': 'offline_generation_development_correction',
        'external_calls': 0,
        'evaluation_documents_processed': 0,
        'negative_documents_processed': 0,
        'generation_documents': sum(row['split'] == 'generation' for row in rows),
        'development_documents': sum(row['split'] == 'development' for row in rows),
        'exact_roundtrips': sum(row['roundtrip_exact'] for row in rows),
        'generation_roundtrips': generation_roundtrips,
        'ledger_before': before_count,
        'ledger_after': after_count,
        'ledger_unchanged': True,
        'architecture_approved': False,
        'task_13_2_complete': False,
        'documents': rows,
        'code_sha256': sha(Path(__file__).read_bytes()),
    }
    if output.exists():
        raise ValueError('output_already_exists')
    output.mkdir(mode=0o700)
    (output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in (
        'status', 'external_calls', 'exact_roundtrips', 'generation_roundtrips',
        'ledger_before', 'ledger_after', 'architecture_approved', 'task_13_2_complete',
    )}, indent=2))
    return 0 if report['exact_roundtrips'] == 18 and generation_roundtrips == 6 else 1


def main():
    parser = argparse.ArgumentParser(description='Correção offline v2, sem API ou avaliação.')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--output', type=Path, default=Path('/tmp/ecowatt-13.2-offline-correction-v2'))
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'status': 'dry_run', 'external_calls': 0,
                          'generation': 6, 'development': 12, 'evaluation': 0, 'negative': 0}))
        return 0
    return run(Path(__file__).resolve().parent.parent, args.output)


if __name__ == '__main__':
    raise SystemExit(main())
