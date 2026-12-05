"""Independent bounded source checks for billed demand and active TE/TUSD rows."""

from collections import Counter
from decimal import Decimal
import re

from extraction_poc_corpus import sha
from extraction_poc_local_v4 import canonical_declaration
from extraction_poc_patterns import normalized, number, REGULAR

VERSION = '13.2-billing-source-grounding-v8'
SECTIONS = {'DEMONSTRATIVO MENSAL V2 - ITENS FATURADOS', 'QUADRO DE FATURAMENTO COMPLETO'}
DEMAND = re.compile(r'DEMANDA(?: (FORA DE PONTA|PONTA))? KW(?: (.*))?')
ENERGY = re.compile(r'CONSUMO ATIVO (FORA DE PONTA|PONTA) (TUSD|TE) KWH(?: (.*))?')
EXCLUDED_DEMAND = ('DEMANDA LEI ESTADUAL', 'DEMANDA DE ULTRAPASSAGEM', 'DEMANDA REATIVA EXCEDENTE')
ROLES = ['item_type', 'tariff_component', 'time_slot', 'reactive_nature', 'unit']
ENERGY_KEYS = {('active_consumption', component, slot, 'not_applicable', 'kWh')
               for component in ['energy_te', 'energy_tusd'] for slot in ['peak', 'off_peak']}


def billing_rows(text, ocr=False):
    """Use source declarations and fixed anchors, never the proposed pattern."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2 * 1024 * 1024:
        raise ValueError('billing_source_unavailable_or_oversized')
    lines = [(index, normalized(line)) for index,line in enumerate(text.splitlines()) if line.strip()]
    starts = [index for index,line in lines if line in SECTIONS]
    ends = [index for index,line in lines if line.startswith('TOTAL A PAGAR')]
    declarations = [(index,line) for index,line in lines if line.startswith('COLUNAS REGULARES')]
    if len(starts)!=1 or len(ends)!=1 or len(declarations)!=1:
        raise ValueError('billing_section_or_columns_missing_or_duplicated')
    column_index, declaration = declarations[0]
    _, columns = canonical_declaration(declaration)
    if sorted(columns)!=sorted(REGULAR) or not starts[0] < column_index < ends[0]:
        raise ValueError('billing_source_column_declaration_invalid')
    rows = []
    for position,(index,line) in enumerate(lines):
        is_energy = line.startswith('CONSUMO ATIVO')
        is_demand = line.startswith('DEMANDA') and ' - ' not in line and not line.startswith(EXCLUDED_DEMAND)
        if not (is_energy or is_demand):
            continue
        if not column_index < index < ends[0]:
            raise ValueError('billing_row_outside_declared_table')
        matched = (ENERGY if is_energy else DEMAND).fullmatch(line)
        if matched is None:
            raise ValueError('unrecognized_billing_anchor_or_unit')
        if is_energy:
            post, component, tail = matched.groups()
            kind, component, unit = 'active_consumption', 'energy_' + component.lower(), 'kWh'
        else:
            post, tail = matched.groups()
            kind, component, unit = 'measured_demand', 'demand', 'kW'
        slot = {'PONTA':'peak', 'FORA DE PONTA':'off_peak', None:'unique'}[post]
        value_line = index
        if not tail:
            if position+1>=len(lines) or lines[position+1][0]>=ends[0]:
                raise ValueError('billing_source_values_missing')
            value_line, tail = lines[position+1]
        tokens = tail.split()
        if len(tokens)!=len(REGULAR):
            raise ValueError('billing_source_column_count')
        fields = {field:number(token,field,ocr) for field,token in zip(columns,tokens)}
        rate_token = tokens[columns.index('icms_rate')]
        if Decimal(rate_token[:-1].replace(',', '.')) / 100 != Decimal(fields['icms_rate']):
            raise ValueError('billing_source_rate_precision_loss')
        if any(fields[key].startswith('-') for key in ['quantity','unit_price_taxed','tariff_rate']):
            raise ValueError('negative_billing_quantity_or_price')
        rows.append({'identity':(kind,component,slot,'not_applicable',unit), 'fields':fields,
                     'source_line':index, 'value_line':value_line})
    if any(count>1 for count in Counter(row['identity'] for row in rows).values()):
        raise ValueError('duplicate_source_billing_identity')
    keys = {row['identity'] for row in rows}
    demands = keys - ENERGY_KEYS
    complete = ENERGY_KEYS <= keys and demands in [
        {('measured_demand','demand','unique','not_applicable','kW')},
        {('measured_demand','demand',slot,'not_applicable','kW') for slot in ['peak','off_peak']}]
    return {'rows':rows,'complete':complete,'columns':columns,'source_text_sha256':sha(text.encode())}


def verify_billing_sources(invoice, evidence):
    """Bind all covered items one-to-one; missing rows are never inferred as zero."""
    parsed, present = [], {}
    for mode,source in evidence:
        if source.get('status')!='text' or not source.get('text','').strip():
            continue
        read = billing_rows(source['text'],mode=='ocr')
        for row in read['rows']:
            key = row['identity']
            if key in present and present[key]!=row['fields']:
                raise ValueError('native_ocr_conflict')
            present[key] = row['fields']
        parsed.append((mode,read))
    if not any(read['complete'] for _,read in parsed):
        raise ValueError('complete_billing_source_required')
    proposed = [(index,row) for index,row in enumerate(invoice['items'])
                if row['item_type'] in ['measured_demand','active_consumption']]
    identity = lambda row:tuple(row[key] for key in ROLES)
    if Counter(identity(row) for _,row in proposed)!=Counter({key:1 for key in present}):
        raise ValueError('source_billing_role_or_count_mismatch')
    by_key = {identity(row):(index,row) for index,row in proposed}
    for key,fields in present.items():
        if any(by_key[key][1].get(field)!=value for field,value in fields.items()):
            raise ValueError('source_billing_fields_mismatch')
    return [{'version':VERSION,'mode':mode,'source_text_sha256':read['source_text_sha256'],
             'complete':read['complete'],'coverage':'synthetic_billed_demand_and_active_TE_TUSD_only',
             'columns':read['columns'],
             'bindings':[{'invoice_item':by_key[row['identity']][0], 'source_line':row['source_line'],
                          'value_line':row['value_line'], 'identity':list(row['identity'])} for row in read['rows']]}
            for mode,read in parsed]
