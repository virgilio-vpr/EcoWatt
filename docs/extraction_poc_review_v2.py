#!/usr/bin/env python3
"""Audit reference consistency and prepare an unsigned human review worksheet offline."""

import argparse
from collections import Counter
import csv
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path

from extraction_poc_prepare_v2 import PreparedCorpus, ledger_snapshot
from extraction_poc_corpus import sha


def rounded(value):
    return format(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP), '.2f')


def audit(root, assets):
    root = Path(root)
    data = PreparedCorpus(root, assets)
    docs = root/'docs'
    with (docs/'phase-13.2-synthetic-items-v2.csv').open(newline='') as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames
        actual_rows = list(reader)
    first = next(ref['invoice'] for ref in data.references.values() if ref['invoice'])
    expected_header = ['document_id']+list(first['items'][0])
    if header != expected_header:
        raise ValueError('reference_csv_columns_differ')
    expected_rows = []
    checks = []
    for row in data.documents.values():
        ref = data.references[row['id']]
        source = Path(assets)/'assets'/(row['id']+'.txt')
        if source.is_symlink() or not source.resolve().is_relative_to(Path(assets).resolve()):
            raise ValueError('unsafe_review_source')
        if sha(source.read_text().removesuffix('\n').encode()) != row['text_sha256']:
            raise ValueError('review_source_changed')
        contents = data.path(row).read_bytes()
        magic = {'png': b'\x89PNG\r\n\x1a\n', 'jpeg': b'\xff\xd8'}.get(row['format'], b'%PDF-')
        if not contents.startswith(magic):
            raise ValueError('asset_format_mismatch')
        invoice = ref['invoice']
        if invoice:
            if rounded(sum((Decimal(item['amount']) for item in invoice['items']), Decimal(0))) != invoice['total_paid']:
                raise ValueError('reference_total_mismatch')
            for item in invoice['items']:
                if item['quantity'] is not None and item['unit_price_taxed'] is not None:
                    if rounded(Decimal(item['quantity'])*Decimal(item['unit_price_taxed'])) != item['amount']:
                        raise ValueError('reference_item_arithmetic_mismatch')
                if rounded(Decimal(item['icms_base'])*Decimal(item['icms_rate'])) != item['icms_amount']:
                    raise ValueError('reference_icms_mismatch')
                expected_rows.append({key: ('' if value is None else str(value)) for key,value in {'document_id':row['id'], **item}.items()})
        elif not ref.get('rejection_reason'):
            raise ValueError('negative_reference_without_reason')
        checks.append({'id': row['id'], 'split': row['split'], 'format': row['format'],
                       'source_hash_verified': True, 'asset_format_verified': True,
                       'reference_items': len(invoice['items']) if invoice else 0,
                       'manual_review_status': 'pending', 'human_reviewed': False})
    if actual_rows != expected_rows:
        raise ValueError('reference_csv_rows_differ')
    return {'status':'automated_consistency_audit_only', 'external_calls':0, 'reference_approved':False,
            'human_reviewed':False, 'documents':len(checks), 'csv_items':len(actual_rows),
            'splits':dict(Counter(row['split'] for row in checks)), 'files_sha256':data.review_hashes,
            'checks':checks, 'limitations':['Consistency checks do not replace independent visual/semantic human review.',
                                          'No comparative reader or LLM has extracted evaluation documents in this audit.']}


def worksheet(report, assets):
    text = '# Tarefa 13.2 — ficha de revisão humana da referência v2\n\n'
    text += '**Pendente de preenchimento.** A auditoria automática verificou consistência, não aprovou a referência.\n\n'
    text += 'Revisor: ______ · Data: ______ · Tempo dedicado (horas): ______\n\n'
    text += 'Conferir o [roteiro completo](phase-13.2-synthetic-review-v2.md), PDF/imagem, referência e CSV. Em cada legível: cabeçalho, itens/semântica/tributos, ausências e total. Em cada negativo: evidência da rejeição. Registrar correções por ID/campo/motivo.\n\n'
    text += '| Documento | Conjunto | Itens de referência | Cabeçalho | Itens/tributos | Ausências ou rejeição | Correções |\n| --- | --- | ---: | --- | --- | --- | --- |\n'
    for row in report['checks']:
        suffix = {'png':'.png','jpeg':'.jpg'}.get(row['format'],'.pdf')
        text += f"| [{row['id']}]({Path(assets)/'assets'/(row['id']+suffix)}) | {row['split']} | {row['reference_items']} | ☐ | ☐ | ☐ | ______ |\n"
    text += '\nHashes a vincular à confirmação, se não houver correções:\n\n'
    for name,digest in report['files_sha256'].items():
        text += f'- `{name}`: `{digest}`\n'
    text += '\nA confirmação da referência não aprova arquitetura, aumento de limites ou envio de dados reais. Não assinar automaticamente esta ficha a partir dos checks de consistência.\n'
    return text


def main():
    parser = argparse.ArgumentParser(description='Auditoria de consistência e ficha humana; sem rede ou credenciais.')
    parser.add_argument('--corpus', type=Path, default=Path('/tmp/ecowatt-13.2-synthetic-corpus-v2'))
    parser.add_argument('--output', type=Path, help='Pasta nova para relatório e ficha; sem opção apenas confere.')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    ledger = root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    try:
        before = ledger_snapshot(ledger)
        report = audit(root, args.corpus)
        after = ledger_snapshot(ledger)
        if before != after:
            raise ValueError('usage_ledger_changed')
        report['ledger_attempts'] = after['attempts']
        report['ledger_sha256'] = after['sha256']
        report['ledger_unchanged'] = True
        if args.output:
            args.output.mkdir(mode=0o700, exist_ok=False)
            (args.output/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
            (args.output/'worksheet.md').write_text(worksheet(report,args.corpus))
        print(json.dumps({key: report[key] for key in ['status','documents','csv_items','external_calls','reference_approved','ledger_attempts','ledger_unchanged']}))
        return 0
    except (ValueError,OSError,KeyError):
        print(json.dumps({'status':'reference_audit_failed','external_calls':0,'reference_approved':False}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
