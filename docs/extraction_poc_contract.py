"""Strict experimental extraction contract; no repairs or financial calculations."""

import copy
import re
import unicodedata

VERSION = '13.2-contract-v2'
KINDS = ['contracted_demand', 'metered_demand', 'measured_demand', 'active_consumption',
         'idle_demand', 'demand_overrun', 'reactive_energy_excess', 'reactive_demand_excess', 'other_charge']
SLOTS = ['peak', 'off_peak', 'unique', 'late_night_weekend', 'not_applicable', 'unresolved']


def object_schema(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties), 'additionalProperties': False}


def decimal_schema(scale, digits, signed=True):
    sign = '-?' if signed else ''
    return {'type': 'string', 'pattern': '^' + sign + r'(?:0|[1-9][0-9]{0,' + str(digits - 1) + r'})\.[0-9]{' + str(scale) + '}$'}


def nullable(schema):
    return {'anyOf': [schema, {'type': 'null'}]}


MONEY = decimal_schema(2, 12)
ITEM_SCHEMA = object_schema({
    'item_type': {'type': 'string', 'enum': KINDS},
    'tariff_component': {'type': 'string', 'enum': ['demand', 'energy_te', 'energy_tusd', 'other']},
    'time_slot': {'type': 'string', 'enum': SLOTS},
    'reactive_nature': {'type': 'string', 'enum': ['inductive', 'capacitive', 'not_applicable']},
    'quantity': nullable(decimal_schema(3, 11, False)),
    'unit': nullable({'type': 'string', 'enum': ['kW', 'kWh']}),
    'unit_price_taxed': nullable(decimal_schema(5, 9, False)),
    'tariff_rate': nullable(decimal_schema(5, 9, False)),
    'amount': MONEY, 'pis_cofins_amount': MONEY, 'icms_base': MONEY,
    'icms_rate': {'type': 'string', 'pattern': r'^(?:0\.[0-9]{4}|1\.0000)$'},
    'icms_amount': MONEY, 'source_label': {'type': 'string', 'minLength': 1, 'maxLength': 160},
})
INVOICE_SCHEMA = object_schema({
    'reference_month': {'type': 'string', 'pattern': r'^20[0-9]{2}-(?:0[1-9]|1[0-2])$'},
    'consumer_unit': {'type': 'string', 'minLength': 1, 'maxLength': 100},
    'subgroup': {'type': 'string', 'enum': ['A4', 'AS']},
    'tariff_modality': {'type': 'string', 'enum': ['blue', 'green']},
    'total_paid': decimal_schema(2, 12, False),
    'items': {'type': 'array', 'minItems': 1, 'maxItems': 120, 'items': ITEM_SCHEMA},
})
EXTRACTION_SCHEMA = object_schema({'status': {'type': 'string', 'enum': ['extracted', 'rejected']},
                                   'invoice': nullable(INVOICE_SCHEMA)})


def provider_schema(schema):
    """Guide unsupported string constraints in descriptions; enforce them locally."""
    if type(schema) is list:
        return [provider_schema(value) for value in schema]
    if type(schema) is not dict:
        return schema
    result = {}
    for key, value in schema.items():
        if key in ['pattern', 'minLength', 'maxLength']:
            continue
        result[key] = ({name: provider_schema(child) for name, child in value.items()}
                       if key == 'properties' else provider_schema(value))
    if 'pattern' in schema:
        result['description'] = 'Formato obrigatorio: ' + schema['pattern']
    if 'maxLength' in schema:
        result['description'] = 'Texto nao vazio; ate ' + str(schema['maxLength']) + ' caracteres.'
    return result


def validate_schema(value, schema):
    """Validate the bounded schema vocabulary emitted by this module locally too."""
    if 'anyOf' in schema:
        for option in schema['anyOf']:
            try:
                validate_schema(value, option)
                return
            except ValueError:
                pass
        raise ValueError('invalid_union')
    kind = schema['type']
    expected = {'object': dict, 'array': list, 'string': str, 'null': type(None)}[kind]
    if type(value) is not expected:
        raise ValueError('invalid_type')
    if 'enum' in schema and value not in schema['enum']:
        raise ValueError('invalid_enum')
    if kind == 'object':
        if set(value) != set(schema['required']):
            raise ValueError('invalid_fields')
        for key, child in schema['properties'].items():
            validate_schema(value[key], child)
    elif kind == 'array':
        if not schema.get('minItems', 0) <= len(value) <= schema.get('maxItems', 120):
            raise ValueError('invalid_item_count')
        for item in value:
            validate_schema(item, schema['items'])
    elif kind == 'string':
        if not schema.get('minLength', 0) <= len(value) <= schema.get('maxLength', 1000):
            raise ValueError('invalid_string_length')
        if 'pattern' in schema and re.fullmatch(schema['pattern'], value) is None:
            raise ValueError('invalid_string_format')


def normalized_label(value):
    return ' '.join(''.join(char for char in unicodedata.normalize('NFKD', value)
                            if not unicodedata.combining(char)).upper().split())


def validate_role(kind, component, slot, nature, unit, label, modality=None):
    """Reject contradictory semantics; never reclassify a row to make it pass."""
    label = normalized_label(label)
    if not label:
        raise ValueError('missing_source_label')
    demand = ['contracted_demand', 'metered_demand', 'measured_demand', 'idle_demand',
              'demand_overrun', 'reactive_demand_excess']
    if kind not in KINDS or slot not in SLOTS:
        raise ValueError('unknown_role')
    if kind in demand and (component != 'demand' or unit != 'kW'):
        raise ValueError('demand_semantics_conflict')
    if kind in ['active_consumption', 'reactive_energy_excess'] and (component not in ['energy_te', 'energy_tusd'] or unit != 'kWh'):
        raise ValueError('energy_semantics_conflict')
    if kind == 'other_charge' and (component != 'other' or slot != 'not_applicable' or unit is not None):
        raise ValueError('other_charge_semantics_conflict')
    if kind not in ['reactive_energy_excess', 'reactive_demand_excess'] and nature != 'not_applicable':
        raise ValueError('unexpected_reactive_nature')
    if kind == 'reactive_energy_excess' and nature not in ['inductive', 'capacitive']:
        raise ValueError('missing_reactive_nature')
    demand_slots = ['peak', 'off_peak'] if modality == 'blue' else ['unique'] if modality == 'green' else ['peak', 'off_peak', 'unique']
    permitted = (['peak', 'off_peak'] if kind in ['metered_demand', 'active_consumption'] else
                 ['peak', 'off_peak', 'late_night_weekend'] if kind == 'reactive_energy_excess' else
                 ['not_applicable'] if kind == 'other_charge' else
                 demand_slots + ['unresolved'] if kind == 'idle_demand' else demand_slots)
    if slot not in permitted:
        raise ValueError('post_semantics_conflict')
    if re.search(r'\bDMCR\b', label):
        raise ValueError('technical_dmcr_is_not_billed')
    expected = None
    if 'DEMANDA LEI ESTADUAL' in label or 'DEMANDA OCIOSA' in label:
        expected = 'idle_demand'
    elif 'ULTRAPASSAGEM' in label:
        expected = 'demand_overrun'
    elif re.search(r'\b(?:UFDR|DUR)\b', label) or 'DEMANDA REATIVA' in label:
        expected = 'reactive_demand_excess'
    elif re.search(r'\bUFER\b', label):
        expected = 'reactive_energy_excess'
    elif 'CONSUMO ATIVO' in label:
        expected = 'active_consumption'
    elif re.match(r'^(?:DIC|COSIP)\b', label):
        expected = 'other_charge'
    elif 'DEMANDA CONTRATADA' in label:
        expected = 'contracted_demand'
    elif 'DADOS DE MEDICAO' in label:
        expected = 'metered_demand'
    if expected is not None and kind != expected:
        raise ValueError('label_kind_conflict')
    components = [name for token, name in [('TE', 'energy_te'), ('TUSD', 'energy_tusd')]
                  if re.search(r'\b' + token + r'\b', label)]
    if len(components) > 1 or components and component != components[0]:
        raise ValueError('label_component_conflict')
    explicit_slot = ('off_peak' if re.search(r'\b(?:FORA DE PONTA|F PONTA)\b', label) else
                     'peak' if re.search(r'\bPONTA\b', label) else
                     'unique' if re.search(r'\bUNICA\b', label) else None)
    if explicit_slot is not None and slot != explicit_slot:
        raise ValueError('label_post_conflict')
    if 'CAPAC' in label or re.search(r'\bCAP\b', label):
        if nature != 'capacitive':
            raise ValueError('label_nature_conflict')
    elif 'INDUT' in label or re.search(r'\bINDU\b', label):
        if kind in ['reactive_energy_excess', 'reactive_demand_excess'] and nature != 'inductive':
            raise ValueError('label_nature_conflict')


def validate_invoice(invoice, allow_unresolved=True, from_bridge=False):
    payload = invoice
    if from_bridge and type(invoice) is dict and 'warnings' in invoice:
        if type(invoice['warnings']) is not list or any(type(value) is not str for value in invoice['warnings']):
            raise ValueError('invalid_bridge_warnings')
        payload = {key: value for key, value in invoice.items() if key != 'warnings'}
    validate_schema(payload, INVOICE_SCHEMA)
    mode = invoice['tariff_modality']
    counts = {}
    for row in invoice['items']:
        kind, slot = row['item_type'], row['time_slot']
        validate_role(kind, row['tariff_component'], slot, row['reactive_nature'], row['unit'], row['source_label'], mode)
        if slot == 'unresolved' and not allow_unresolved:
            raise ValueError('unresolved_post')
        if kind not in ['idle_demand', 'other_charge']:
            if row['quantity'] is None:
                raise ValueError('missing_quantity')
            if kind not in ['contracted_demand', 'metered_demand'] and (row['unit_price_taxed'] is None or row['tariff_rate'] is None):
                raise ValueError('missing_price_or_tariff')
        if kind in ['contracted_demand', 'metered_demand']:
            if any(row[field] != '0.00' for field in ['amount', 'pis_cofins_amount', 'icms_base', 'icms_amount']) or row['icms_rate'] != '0.0000':
                raise ValueError('technical_monetary_value')
            if row['unit_price_taxed'] is not None or row['tariff_rate'] is not None:
                raise ValueError('technical_price')
        key = (kind, slot, row['tariff_component'])
        counts[key] = counts.get(key, 0) + 1
    slots = ['peak', 'off_peak'] if mode == 'blue' else ['unique']
    for kind, required, components in [('contracted_demand', slots, ['demand']), ('measured_demand', slots, ['demand']),
                                        ('metered_demand', ['peak', 'off_peak'], ['demand']),
                                        ('active_consumption', ['peak', 'off_peak'], ['energy_te', 'energy_tusd'])]:
        for slot in required:
            for component in components:
                if counts.get((kind, slot, component), 0) != 1:
                    raise ValueError('missing_or_duplicate_critical_item')
    return copy.deepcopy(invoice)


def validate_extraction(value, with_pattern=False):
    if type(value) is not dict or set(value) != ({'status', 'invoice', 'pattern'} if with_pattern else {'status', 'invoice'}):
        raise ValueError('invalid_response_fields')
    if with_pattern and value['pattern'] is not None and type(value['pattern']) is not dict:
        raise ValueError('invalid_pattern_type')
    validate_schema({key: value[key] for key in ['status', 'invoice']}, EXTRACTION_SCHEMA)
    if value['status'] == 'rejected':
        if value['invoice'] is not None or with_pattern and value['pattern'] is not None:
            raise ValueError('inconsistent_rejection')
        return None
    if value['invoice'] is None:
        raise ValueError('missing_extracted_invoice')
    return validate_invoice(value['invoice'])
