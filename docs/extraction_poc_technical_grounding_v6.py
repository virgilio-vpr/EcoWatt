"""Independent bounded source checks for synthetic meter-memory readings."""

from collections import Counter
import re

from extraction_poc_corpus import sha
from extraction_poc_patterns import normalized, number, technical

VERSION = '13.2-technical-source-grounding-v6'
HEADINGS = {'REGISTROS TECNICOS V2 - SEM EFEITO NO TOTAL',
            'MEMORIA DO MEDIDOR - LEITURA TECNICA, NAO FATURAVEL', 'DADOS DE MEDICAO'}
POSTS = {'PONTA': 'peak', 'F PONTA INDU': 'off_peak'}
ROW = re.compile(r'\d+ DEMANDA (F PONTA INDU|PONTA) (\d+) (\d+) (\S+) (\S+)')
DMCR = re.compile(r'DMCR: (\S+) KW - MEDICAO TECNICA SEM COBRANCA')
FOOTERS = ('SEM OCORRENCIA FATURADA', 'OCORRENCIAS UFER/UFDR',
           'SEM COBRANCA DE DEMANDA OCIOSA', 'FIM DO QUADRO;')


def technical_rows(text, ocr=False):
    """Parse fixed source anchors and token roles without a proposed pattern or reference."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2 * 1024 * 1024:
        raise ValueError('technical_source_unavailable_or_oversized')
    lines = [(index, normalized(line)) for index, line in enumerate(text.splitlines()) if line.strip()]
    headings = [index for index, line in lines if line in HEADINGS]
    if len(headings) > 1:
        raise ValueError('duplicate_technical_section')
    active, rows, excluded = False, [], []
    for index, line in lines:
        if line in HEADINGS:
            active = True
            continue
        if line.startswith(FOOTERS):
            active = False
            continue
        if line.startswith('DMCR'):
            matched = DMCR.fullmatch(line)
            if not active or not matched:
                raise ValueError('unsupported_or_misplaced_dmcr_note')
            if number(matched[1], 'quantity', ocr).startswith('-'):
                raise ValueError('negative_dmcr_note')
            excluded.append(index)
            continue
        looks_like_row = re.match(r'^\d+\s+DEMANDA\b', line)
        if looks_like_row or active:
            if not active:
                raise ValueError('technical_row_outside_section')
            matched = ROW.fullmatch(line)
            if not matched:
                raise ValueError('unrecognized_technical_row_or_columns')
            post, previous, current, multiplier, reading = matched.groups()
            # Intermediate counters and multiplier are evidence of token roles,
            # never substituted for the final kW reading.
            number(multiplier, 'unit_price_taxed', ocr)
            quantity = number(reading, 'quantity', ocr)
            if quantity.startswith('-') or multiplier.startswith('-'):
                raise ValueError('negative_technical_value')
            rows.append({'source_line': index, 'slot': POSTS[post], 'quantity': quantity,
                         'reading_token': 4, 'anchor': 'DEMANDA ' + post})
    if any(count > 1 for count in Counter(row['slot'] for row in rows).values()):
        raise ValueError('duplicate_technical_post')
    return {'rows': rows, 'section_present': bool(headings), 'excluded_dmcr_lines': excluded,
            'complete': {row['slot'] for row in rows} == {'peak', 'off_peak'},
            'source_text_sha256': sha(text.encode())}


def verify_technical_sources(invoice, evidence):
    """Require full evidence in at least one layer and agreement on every present reading."""
    parsed, present = [], {}
    for mode, source in evidence:
        if source.get('status') != 'text' or not source.get('text', '').strip():
            continue
        read = technical_rows(source['text'], mode == 'ocr')
        for row in read['rows']:
            if row['slot'] in present and present[row['slot']] != row['quantity']:
                raise ValueError('native_ocr_conflict')
            present[row['slot']] = row['quantity']
        parsed.append((mode, read))
    if not any(read['complete'] for _, read in parsed):
        raise ValueError('complete_technical_source_required')
    proposed = [(index, row) for index, row in enumerate(invoice['items']) if row['item_type'] == 'metered_demand']
    if Counter(row['time_slot'] for _, row in proposed) != Counter({'peak': 1, 'off_peak': 1}):
        raise ValueError('technical_post_or_count_mismatch')
    by_post = {row['time_slot']: (index, row) for index, row in proposed}
    for slot, quantity in present.items():
        _, row = by_post[slot]
        expected = technical('metered_demand', slot, quantity)
        if any(row.get(key) != value for key, value in expected.items() if key != 'source_label'):
            raise ValueError('technical_source_fields_mismatch')
        if 'DMCR' in normalized(row['source_label']):
            raise ValueError('dmcr_is_not_metered_demand')
    return [{'version': VERSION, 'mode': mode, 'source_text_sha256': read['source_text_sha256'],
             'section_present': read['section_present'], 'complete': read['complete'],
             'coverage': 'synthetic_meter_memory_peak_off_peak_only',
             'excluded_dmcr_lines': read['excluded_dmcr_lines'],
             'bindings': [{'invoice_item': by_post[row['slot']][0], **row} for row in read['rows']]}
            for mode, read in parsed]
