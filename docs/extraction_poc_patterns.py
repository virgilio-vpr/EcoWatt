"""Restricted experimental pattern interpreter; no generated code or regex execution."""

from decimal import Decimal
import itertools
import re
import unicodedata

import extraction_poc_corpus as corpus
from extraction_poc_contract import validate_role

REGULAR = ['quantity', 'unit_price_taxed', 'amount', 'pis_cofins_amount', 'icms_base', 'icms_rate', 'icms_amount', 'tariff_rate']
SHORT = ['amount', 'pis_cofins_amount', 'icms_base', 'icms_rate', 'icms_amount']
KINDS = ['measured_demand', 'active_consumption', 'idle_demand', 'other_charge', 'reactive_energy_excess', 'reactive_demand_excess', 'demand_overrun']
SLOTS = ['peak', 'off_peak', 'unique', 'late_night_weekend', 'not_applicable', 'unresolved']


def normalized(text):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c)).upper().split())


def number(value, field, ocr=False):
    if field == 'icms_rate':
        if not re.fullmatch(r'\d{1,2}(?:[,.]\d{1,4})?%', value):
            raise ValueError('Invalid tax rate')
        return corpus.decimal(Decimal(value[:-1].replace(',', '.')) / 100, 4)
    scale = 3 if field == 'quantity' else 5 if field in ['unit_price_taxed', 'tariff_rate'] else 2
    if re.fullmatch(r'-?(?:\d{1,3}(?:\.\d{3})+|\d+),\d{' + str(scale) + '}', value):
        return corpus.decimal(value.replace('.', '').replace(',', '.'), scale)
    if ocr and re.fullmatch(r'-?\d+\.\d{' + str(scale) + '}', value):
        return corpus.decimal(value, scale)
    raise ValueError('Missing digits or unsupported decimal')


def technical(kind, slot, quantity):
    return {'item_type': kind, 'tariff_component': 'demand', 'time_slot': slot, 'reactive_nature': 'not_applicable',
            'quantity': quantity, 'unit': 'kW', 'unit_price_taxed': None, 'tariff_rate': None,
            'amount': '0.00', 'pis_cofins_amount': '0.00', 'icms_base': '0.00', 'icms_rate': '0.0000',
            'icms_amount': '0.00', 'source_label': 'Demanda Contratada' if kind == 'contracted_demand' else 'Dados de medicao: ' + slot}


def resolve_idle(invoice):
    idle = [row for row in invoice['items'] if row['item_type'] == 'idle_demand']
    if not idle:
        return invoice
    contracted = {row['time_slot']: row for row in invoice['items'] if row['item_type'] == 'contracted_demand'}
    normal = {row['time_slot']: row for row in invoice['items'] if row['item_type'] == 'measured_demand'}
    slots = ['peak', 'off_peak'] if invoice['tariff_modality'] == 'blue' else ['unique']
    matches = []
    for assignment in itertools.permutations(slots, len(idle)):
        discrepancy = Decimal(0)
        for row, slot in zip(idle, assignment):
            if row['time_slot'] not in ['unresolved', slot]:
                break
            if slot not in contracted or slot not in normal:
                break
            norm = normal[slot]
            expected = (Decimal(contracted[slot]['quantity']) - Decimal(norm['quantity'])) * Decimal(norm['unit_price_taxed']) * (1 - Decimal(norm['icms_rate']))
            difference = abs(Decimal(row['amount']) - Decimal(corpus.decimal(expected, 2)))
            if difference > Decimal('0.02'):
                break
            discrepancy += difference
        else:
            matches.append((discrepancy, assignment))
    matches.sort()
    if not matches or len(matches) > 1 and matches[0][0] == matches[1][0]:
        raise ValueError('Ambiguous idle assignment')
    for row, slot in zip(idle, matches[0][1]):
        row['time_slot'] = slot
    return invoice


def validate_pattern(pattern):
    if not isinstance(pattern, dict) or set(pattern) != {'header_labels', 'regular_columns', 'short_columns', 'rows', 'contracted', 'metered', 'signature'}:
        raise ValueError('Invalid pattern fields')
    if len(str(pattern)) > 20000 or not isinstance(pattern['signature'], str) or len(pattern['signature']) > 160:
        raise ValueError('Pattern too large')
    if sorted(pattern['regular_columns']) != sorted(REGULAR) or pattern['short_columns'] != SHORT:
        raise ValueError('Invalid columns')
    if set(pattern['header_labels']) != {'reference_month', 'consumer_unit', 'subgroup', 'tariff_modality', 'total_paid'}:
        raise ValueError('Missing header anchors')
    anchors = list(pattern['header_labels'].values()) + [pattern['signature']]
    for kind in ['rows', 'contracted', 'metered']:
        rows = pattern[kind]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 24:
            raise ValueError('Invalid mapping count')
        seen = set()
        for row in rows:
            keys = {'anchor', 'slot'} if kind != 'rows' else {'anchor', 'slot', 'item_type', 'component', 'nature', 'unit', 'short'}
            if not isinstance(row, dict) or set(row) != keys or row['slot'] not in SLOTS or not isinstance(row['anchor'], str):
                raise ValueError('Invalid row metadata')
            anchor = normalized(row['anchor'])
            if anchor in seen:
                raise ValueError('Duplicate anchor')
            seen.add(anchor)
            anchors.append(row['anchor'])
            if kind == 'rows' and (row['item_type'] not in KINDS or row['component'] not in ['demand', 'energy_te', 'energy_tusd', 'other']
                                   or row['nature'] not in ['inductive', 'capacitive', 'not_applicable'] or row['unit'] not in ['kW', 'kWh', None] or type(row['short']) is not bool):
                raise ValueError('Untrusted row mapping')
            if kind == 'rows':
                validate_role(row['item_type'], row['component'], row['slot'], row['nature'], row['unit'], row['anchor'])
            elif kind == 'contracted':
                if not anchor.endswith('KW') or row['slot'] not in ['peak', 'off_peak', 'unique']:
                    raise ValueError('Incomplete contracted anchor or post')
            elif row['slot'] not in ['peak', 'off_peak']:
                raise ValueError('Invalid metered post')
    for anchor in anchors:
        if not isinstance(anchor, str) or not 1 <= len(anchor) <= 160 or any(char in anchor for char in ['\\', '{', '}', '[', ']', '*', '+', '?', '<', '>', '`', '\n', '\r']):
            raise ValueError('Executable or invalid anchor')
        if re.search(r'MTE\s*\d|\d{2}/20\d{2}|\d+,\d{2,5}', anchor, re.I):
            raise ValueError('Observed personal/numeric value in pattern')
    return pattern


def interpret(text, pattern, ocr=False):
    validate_pattern(pattern)
    lines = [normalized(line) for line in text.splitlines() if line.strip()]
    signature = normalized(pattern['signature'])
    if not any(signature in line for line in lines):
        raise ValueError('Unknown signature')
    headers = {}
    for field, anchor in pattern['header_labels'].items():
        anchor = normalized(anchor)
        values = [line[len(anchor):].strip(' :') for line in lines if line.startswith(anchor)]
        if len(values) != 1:
            raise ValueError('Ambiguous or missing header')
        value = values[0]
        if field == 'reference_month':
            if not re.fullmatch(r'(0[1-9]|1[0-2])/20\d{2}', value):
                raise ValueError('Unreadable month')
            value = value[3:] + '-' + value[:2]
        elif field == 'total_paid':
            value = number(value, 'amount', ocr)
        elif field == 'tariff_modality':
            value = 'blue' if value in ['HORARIA AZUL', 'AZUL'] else 'green' if value in ['HORARIA VERDE', 'VERDE'] else None
            if value is None:
                raise ValueError('Unknown modality')
        headers[field] = value
    invoice = {**headers, 'items': []}
    unknown = []
    consumed = set()
    for index, line in enumerate(lines):
        for mapping in sorted(pattern['contracted'], key=lambda row: -len(row['anchor'])):
            anchor = normalized(mapping['anchor'])
            if line.startswith(anchor):
                quantity = line[len(anchor):].strip(' :')
                invoice['items'].append(technical('contracted_demand', mapping['slot'], number(quantity, 'quantity', ocr)))
                consumed.add(index)
                break
        if index in consumed:
            continue
        if re.match(r'^\d+ DEMANDA ', line):
            for mapping in pattern['metered']:
                anchor = normalized(mapping['anchor'])
                position = line.find(anchor)
                if position >= 0:
                    tokens = line[position + len(anchor):].split()
                    if len(tokens) == 4:
                        invoice['items'].append(technical('metered_demand', mapping['slot'], number(tokens[-1], 'quantity', ocr)))
                        consumed.add(index)
                        break
            continue
        for mapping in sorted(pattern['rows'], key=lambda row: -len(row['anchor'])):
            anchor = normalized(mapping['anchor'])
            if not line.startswith(anchor):
                continue
            tail = line[len(anchor):].strip()
            tail = re.sub(r'^(?:KWH|KW)\s*', '', tail)
            if mapping['item_type'] == 'other_charge' and re.match(r'^\d{2}/20\d{2}', tail):
                tail = tail.split(' ', 1)[1] if ' ' in tail else ''
            if not tail and index + 1 < len(lines):
                tail = lines[index + 1]
                consumed.add(index + 1)
            columns = pattern['short_columns'] if mapping['short'] else pattern['regular_columns']
            tokens = tail.split()
            if len(tokens) != len(columns):
                raise ValueError('New charge or unrecognized row')
            values = {field: number(value, field, ocr) for field, value in zip(columns, tokens)}
            invoice['items'].append({'item_type': mapping['item_type'], 'tariff_component': mapping['component'],
                                     'time_slot': mapping['slot'], 'reactive_nature': mapping['nature'], 'unit': mapping['unit'],
                                     'quantity': None, 'unit_price_taxed': None, 'tariff_rate': None,
                                     **values, 'source_label': mapping['anchor']})
            consumed.add(index)
            break
    for index, line in enumerate(lines):
        if index in consumed or any(line.startswith(normalized(anchor)) for anchor in pattern['header_labels'].values()):
            continue
        if any(line.startswith(prefix) for prefix in ['FATURA SINTETICA', 'QUADRO DE FATURAMENTO', 'DEMONSTRATIVO MENSAL V2',
                                                     'COLUNAS REGULARES:', 'LINHAS SEM QTD/PRECO:',
                                                     'MEMORIA DO MEDIDOR', 'REGISTROS TECNICOS V2',
                                                     'DMCR:', 'SEM OCORRENCIA FATURADA', 'SEM COBRANCA DE DEMANDA OCIOSA',
                                                     'OCORRENCIAS UFER/UFDR', 'FIM DO QUADRO;', 'TOTAL A PAGAR']):
            continue
        unknown.append(line)
    if unknown:
        raise ValueError('Unknown structural content: ' + ' | '.join(unknown[:8]))
    return resolve_idle(invoice)
