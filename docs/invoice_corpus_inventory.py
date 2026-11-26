#!/usr/bin/env python3
"""Inventory private PDFs locally without storing text or contacting a service."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


class InventoryError(Exception):
    pass


PHP_EXTRACT = r'''
ini_set('display_errors', '0');
ini_set('log_errors', '0');
require $argv[1].'/vendor/autoload.php';
try {
    $config = new Smalot\PdfParser\Config;
    $config->setDecodeMemoryLimit(104857600);
    $document = (new Smalot\PdfParser\Parser([], $config))->parseFile($argv[2]);
    $pages = [];
    foreach ($document->getPages() as $page) {
        $pages[] = $page->getText();
    }
    echo json_encode([
        'pages' => $pages,
        'image_objects' => count($document->getObjectsByType('XObject', 'Image')),
    ], JSON_THROW_ON_ERROR | JSON_INVALID_UTF8_SUBSTITUTE);
} catch (Throwable $exception) {
    exit(2);
}
'''


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def extract_native(path, backend):
    try:
        result = subprocess.run(
            ['php', '-d', 'memory_limit=384M', '-r', PHP_EXTRACT, str(backend), str(path)],
            capture_output=True, timeout=20, check=False,
        )
        if result.returncode != 0 or len(result.stdout) > 8 * 1024 * 1024:
            return None
        value = json.loads(result.stdout)
        if (not isinstance(value, dict) or not isinstance(value.get('pages'), list)
                or not all(isinstance(page, str) for page in value['pages'])
                or not isinstance(value.get('image_objects'), int)):
            return None
        return value
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def unique_month(values):
    months = sorted(set(values))
    return months[0] if len(months) == 1 else None


def metadata(text):
    """Produce provisional hints; never use these as extraction ground truth."""
    header = text[:4096]
    modes = {value.upper() for value in re.findall(r'(?:HOR[ÁA]RIA\s+|MODALIDADE(?:\s+TARIF[ÁA]RIA)?\s*[:\-]?\s*)(AZUL|VERDE)\b', header, re.I)}
    mode = {'AZUL': 'blue', 'VERDE': 'green'}.get(next(iter(modes)).upper()) if len(modes) == 1 else None
    mode_source = 'explicit_label' if mode is not None else None
    if not modes:
        peak = re.search(r'DEMANDA\s+PONTA\s*[-–]\s*KW', text, re.I)
        off_peak = re.search(r'DEMANDA\s+(?:FORA\s+(?:DE\s+)?PONTA|F\.?\s*PONTA)\s*[-–]\s*KW', text, re.I)
        unique = re.search(r'DEMANDA\s+(?:ÚNICA\s*[-–]\s*KW|[-–]\s*KW)', text, re.I)
        if peak and off_peak and not unique:
            mode, mode_source = 'blue', 'billing_labels_inference'
        elif unique and not peak and not off_peak:
            mode, mode_source = 'green', 'billing_labels_inference'
    subgroup = unique_month(re.findall(r'\b(A4|AS)\s*[-|]\s*(?:HOR[ÁA]RIA\s+)?(?:AZUL|VERDE)\b', header, re.I))
    if subgroup is None:
        subgroup = unique_month(re.findall(r'SUBGRUPO\s*[:\-]?\s*(A4|AS)\b', header, re.I))
    months = []
    for label in re.finditer(r'(?:M[ÊEÉ]S\s*/\s*ANO|REFER[ÊE]NCIA)', header, re.I):
        block = re.split(r'VENCIMENTO|DADOS\s+DE\s+MEDI[ÇC][ÃA]O|HIST[ÓO]RICO', header[label.end():label.end() + 256], maxsplit=1, flags=re.I)[0]
        for found in re.finditer(r'(?<![\d/])(0[1-9]|1[0-2])\s*/\s*(20\d{2})(?![\d/])', block):
            if re.search(r'\d{1,2}\s*/\s*$', block[:found.start()]):
                continue
            months.append(found[2] + '-' + found[1])
    month_source = 'reference_label'
    if not months:
        month_source = 'standalone_month'
        months = [year + '-' + month for month, year in re.findall(r'^\s*(0[1-9]|1[0-2])/(20\d{2})\s*$', header, re.M)]
    if not months:
        month_source = 'reading_dates_inference'
        triples = re.findall(r'(?<!\d)(\d{2}/\d{2}/20\d{2})\s+(\d{2}/\d{2}/20\d{2})\s+(\d{2}/\d{2}/20\d{2})(?!\d)', header[:2048])
        for triple in triples:
            try:
                previous, current, following = [datetime.strptime(value, '%d/%m/%Y') for value in triple]
                if 0 < (current - previous).days <= 62 and 0 < (following - current).days <= 62:
                    months.append(current.strftime('%Y-%m'))
            except ValueError:
                continue
    units = re.findall(r'(?:UNIDADE\s+CONSUMIDORA|INSTALA[ÇC][ÃA]O|\bUC|\bMTE\b)\s*[:#\-]?\s*(MTE\s*\d{5,}|\d{5,})\b', header, re.I)
    if not units:
        units = re.findall(r'^\s*(MTE\s*\d{5,})(?=\s*(?:/|$))', header, re.I | re.M)
    normalized_units = sorted({re.sub(r'\s+', '', value).upper() for value in units})
    return {
        'month_hint': unique_month(months),
        'month_source': month_source if months else None,
        'month_ambiguous': len(set(months)) > 1,
        'modality_hint': mode,
        'modality_source': mode_source,
        'subgroup_hint': subgroup.upper() if subgroup else None,
        '_unit': normalized_units[0] if len(normalized_units) == 1 else None,
    }


def assign_splits(documents):
    """Keep a consumer/month together and quarantine unresolved identities."""
    families = defaultdict(lambda: defaultdict(list))
    modes_by_month = defaultdict(set)
    for document in documents:
        modes_by_month[(document.get('consumer_group'), document.get('month_hint'))].add(document.get('modality_hint'))
    for document in documents:
        if (not document.get('consumer_group') or not document.get('month_hint')
                or not document.get('modality_hint') or document.get('inspection') != 'ok'
                or len(modes_by_month[(document.get('consumer_group'), document.get('month_hint'))]) != 1):
            document['split'] = 'quarantine'
            continue
        key = (document['consumer_group'], document['modality_hint'])
        families[key][document['month_hint']].append(document)
    for groups in families.values():
        for index, month in enumerate(sorted(groups)):
            split = 'generation' if index == 0 else 'development' if index in (1, 2) else 'evaluation'
            for document in groups[month]:
                document['split'] = split
    return documents


def inventory(sources, backend, extractor=extract_native):
    if not isinstance(sources, list) or not sources:
        raise InventoryError('Informe uma lista não vazia de pastas locais.')
    copies = defaultdict(list)
    source_counts = {}
    for index, raw in enumerate(sources, 1):
        if not isinstance(raw, str):
            raise InventoryError('As origens devem ser pastas locais.')
        folder = Path(raw)
        if not folder.is_dir() or folder.is_symlink():
            raise InventoryError('Uma origem não é uma pasta regular acessível.')
        files = sorted(folder.iterdir())
        if any(path.is_symlink() for path in files):
            raise InventoryError('Uma origem contém link simbólico; revise localmente.')
        pdfs = [path for path in files if path.is_file() and path.suffix.lower() == '.pdf']
        source_counts[f'source-{index:02}'] = {
            'pdf_files': len(pdfs),
            'other_files': sum(path.is_file() and path.suffix.lower() != '.pdf' for path in files),
            'subdirectories_not_scanned': sum(path.is_dir() for path in files),
        }
        for path in pdfs:
            copies[fingerprint(path)].append((f'source-{index:02}', path))
    documents = []
    units = {}
    for index, digest in enumerate(sorted(copies), 1):
        locations = copies[digest]
        path = locations[0][1]
        document = {
            'id': f'document-{index:03}',
            'sources': sorted({source for source, _ in locations}),
            'copies': len(locations),
            'bytes': path.stat().st_size,
            'inspection': 'unavailable',
        }
        with path.open('rb') as stream:
            valid = stream.read(5) == b'%PDF-' and 0 < document['bytes'] <= 20 * 1024 * 1024
        native = extractor(path, backend) if valid else None
        if native is not None:
            text = '\n'.join(native['pages'])
            hints = metadata(text)
            unit = hints.pop('_unit')
            if unit is not None:
                units.setdefault(unit, f'consumer-{len(units) + 1:02}')
            document.update(hints)
            document.update({
                'consumer_group': units.get(unit),
                'inspection': 'ok',
                'pages': len(native['pages']),
                'native_characters_per_page': [len(page.strip()) for page in native['pages']],
                'image_objects': native['image_objects'],
                'text_layer': 'present' if text.strip() else 'absent',
                'format_confirmed': False,
                'reference_manually_verified': False,
            })
        for _, location in locations:
            if fingerprint(location) != digest:
                raise InventoryError('Um arquivo mudou durante a inspeção; descarte esta execução.')
        documents.append(document)
    assign_splits(documents)
    return {
        'schema_version': 1,
        'task': '13.2',
        'status': 'local_inventory_only',
        'corpus_fingerprint': hashlib.sha256('\n'.join(sorted(copies)).encode()).hexdigest(),
        'source_counts': source_counts,
        'summary': {
            'file_copies': sum(len(value) for value in copies.values()),
            'unique_documents': len(documents),
            'exact_duplicate_copies': sum(len(value) - 1 for value in copies.values()),
            'consumer_groups_provisional': len(units),
            'splits': dict(Counter(document['split'] for document in documents)),
            'modalities_provisional': dict(Counter(document.get('modality_hint') or 'unknown' for document in documents)),
        },
        'split_policy': 'sha256 ordering for opaque IDs; earliest known consumer/modality month for generation, next two for development, later for evaluation; unresolved metadata quarantined; same consumer/month cannot cross splits',
        'privacy': {
            'external_calls': 0, 'originals_copied': False, 'text_saved': False,
            'paths_names_units_content_hashes_exported': False,
        },
        'limitations': [
            'Native metadata hints are not manually verified reference data.',
            'Image objects may be logos; selectable text does not prove a complete native invoice.',
            'No pattern, extraction accuracy, calculation impact or provider comparison was evaluated.',
            'Original file hashes and consumer identifiers are kept in process memory only.',
            'Freeze and archive the sanitized inventory before any pattern experiments; changed corpus must be reviewed.',
        ],
        'documents': documents,
    }


def main():
    parser = argparse.ArgumentParser(description='Inventário local sem copiar originais ou exportar texto/identificadores.')
    parser.add_argument('--sources-json', type=Path, required=True, help='JSON privado com a lista de pastas; nunca versionar.')
    parser.add_argument('--backend', type=Path, default=Path(__file__).resolve().parent.parent / 'backend')
    parser.add_argument('--expected-fingerprint', help='Fingerprint do inventário congelado; aborta se o corpus mudou.')
    args = parser.parse_args()
    try:
        sources = json.loads(args.sources_json.read_text())
        result = inventory(sources, args.backend)
        if args.expected_fingerprint and result['corpus_fingerprint'] != args.expected_fingerprint:
            raise InventoryError('O corpus diverge do inventário congelado.')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (InventoryError, OSError, ValueError):
        print('Não foi possível concluir o inventário; confira as origens e dependências localmente.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
