"""Bounded source admission for optional overruns, reactive rows and explicit absences."""

from collections import Counter
from decimal import Decimal
import re

from extraction_poc_billing_grounding_v8 import billing_rows, ROLES, REGULAR
from extraction_poc_grounding_v5 import source_rows
from extraction_poc_patterns import normalized, number
from extraction_poc_corpus import sha

VERSION = '13.2-optional-source-grounding-v9'
KINDS = {'demand_overrun','reactive_energy_excess','reactive_demand_excess'}
NOTICES = {
    'SEM OCORRENCIA FATURADA DE UFER NESTE MES': {'reactive_energy_excess'},
    'SEM OCORRENCIA FATURADA DE UFDR NESTE MES': {'reactive_demand_excess'},
    'SEM OCORRENCIA FATURADA DE ULTRAPASSAGEM NESTE MES': {'demand_overrun'},
    'SEM OCORRENCIA FATURADA DE UFER, UFDR, ULTRAPASSAGEM OU COSIP NESTE MES': KINDS | {'cosip'},
    'SEM OCORRENCIA FATURADA DE COSIP NESTE MES': {'cosip'},
    'SEM COBRANCA DE DEMANDA OCIOSA NESTE MES': {'idle_demand'},
}
OVERRUN = re.compile(r'DEMANDA DE ULTRAPASSAGEM (FORA DE PONTA|PONTA|UNICA) KW(?: (.*))?')
REACTIVE_DEMAND = re.compile(r'(?:UFDR|DUR|DEMANDA REATIVA EXCEDENTE) (FORA DE PONTA|PONTA|UNICA) KW(?: (.*))?')
REACTIVE_ENERGY = re.compile(r'UFER (FORA DE PONTA INDU|PONTA INDU|MADRUGADA CAP) KWH(?: (.*))?')
POSTS = {'PONTA':'peak','FORA DE PONTA':'off_peak','UNICA':'unique',
         'PONTA INDU':'peak','FORA DE PONTA INDU':'off_peak','MADRUGADA CAP':'late_night_weekend'}


def optional_rows(text, ocr=False):
    table=billing_rows(text,ocr)
    lines=[(i,normalized(line)) for i,line in enumerate(text.splitlines()) if line.strip()]
    declaration=next(i for i,line in lines if line.startswith('COLUNAS REGULARES'))
    end=next(i for i,line in lines if line.startswith('TOTAL A PAGAR'))
    rows,absent,notices,seen_notices=[],set(),[],set()
    for position,(index,line) in enumerate(lines):
        if line.startswith(('SEM OCORRENCIA FATURADA','SEM COBRANCA DE DEMANDA OCIOSA')):
            if index<=end:
                raise ValueError('optional_absence_notice_outside_footer')
            if line not in NOTICES:
                raise ValueError('unsupported_optional_absence_notice')
            if line in seen_notices:
                raise ValueError('duplicate_optional_absence_notice')
            seen_notices.add(line)
            absent.update(NOTICES[line])
            notices.append({'source_line':index,'groups':sorted(NOTICES[line])})
            continue
        if line.startswith('UFER'):
            expression,kind,component,unit=REACTIVE_ENERGY,'reactive_energy_excess','energy_te','kWh'
        elif line.startswith(('UFDR','DUR','DEMANDA REATIVA')):
            expression,kind,component,unit=REACTIVE_DEMAND,'reactive_demand_excess','demand','kW'
        elif line.startswith('DEMANDA DE ULTRAPASSAGEM'):
            expression,kind,component,unit=OVERRUN,'demand_overrun','demand','kW'
        else:
            continue
        if not declaration<index<end:
            raise ValueError('optional_charge_outside_table')
        matched=expression.fullmatch(line)
        if matched is None:
            raise ValueError('unsupported_optional_anchor_or_unit')
        post,tail=matched.groups()
        nature=('capacitive' if post=='MADRUGADA CAP' else 'inductive') if kind=='reactive_energy_excess' else 'not_applicable'
        value_line=index
        if not tail:
            if position+1>=len(lines) or lines[position+1][0]>=end:
                raise ValueError('optional_charge_values_missing')
            value_line,tail=lines[position+1]
        tokens=tail.split()
        if len(tokens)!=len(REGULAR):
            raise ValueError('optional_charge_column_count')
        fields={field:number(token,field,ocr) for field,token in zip(table['columns'],tokens)}
        rate=tokens[table['columns'].index('icms_rate')]
        if Decimal(rate[:-1].replace(',','.'))/100!=Decimal(fields['icms_rate']):
            raise ValueError('optional_rate_precision_loss')
        if any(fields[key].startswith('-') for key in ['quantity','unit_price_taxed','tariff_rate']):
            raise ValueError('negative_optional_quantity_or_price')
        rows.append({'identity':(kind,component,POSTS[post],nature,unit),'fields':fields,
                     'source_line':index,'value_line':value_line})
    if any(count>1 for count in Counter(row['identity'] for row in rows).values()):
        raise ValueError('duplicate_source_optional_identity')
    present={row['identity'][0] for row in rows}
    charges=source_rows(text,ocr)
    auxiliary={name for group,name in [('COSIP','cosip'),('idle_demand','idle_demand')] if any(row['group']==group for row in charges)}
    if (present|auxiliary)&absent:
        raise ValueError('optional_presence_absence_conflict')
    return {'rows':rows,'absent':absent,'notices':notices,'auxiliary_present':auxiliary,'complete':table['complete'] and KINDS<=(present|absent),
            'source_text_sha256':sha(text.encode()),'columns':table['columns']}


def verify_optional_sources(invoice,evidence):
    parsed,present,absent,complete=[],{},set(),[]
    auxiliary=set()
    for mode,source in evidence:
        if source.get('status')!='text' or not source.get('text','').strip():
            continue
        read=optional_rows(source['text'],mode=='ocr')
        keys={row['identity'] for row in read['rows']}
        if read['complete']:
            complete.append((keys,read['absent']&KINDS))
        for row in read['rows']:
            if row['identity'] in present and present[row['identity']]!=row['fields']:
                raise ValueError('native_ocr_conflict')
            present[row['identity']]=row['fields']
        absent.update(read['absent'])
        auxiliary.update(read['auxiliary_present'])
        parsed.append((mode,read))
    if ({key[0] for key in present}|auxiliary)&absent or any(value!=complete[0] for value in complete[1:]):
        raise ValueError('native_ocr_conflict')
    if not complete:
        raise ValueError('optional_presence_or_absence_unproven')
    if set(present)!=complete[0][0]:
        raise ValueError('native_ocr_conflict')
    identity=lambda row:tuple(row[field] for field in ROLES)
    proposed=[(i,row) for i,row in enumerate(invoice['items']) if row['item_type'] in KINDS]
    if Counter(identity(row) for _,row in proposed)!=Counter({key:1 for key in present}):
        raise ValueError('source_optional_role_or_count_mismatch')
    by_key={identity(row):(i,row) for i,row in proposed}
    if any(any(by_key[key][1].get(field)!=value for field,value in fields.items()) for key,fields in present.items()):
        raise ValueError('source_optional_fields_mismatch')
    return [{'version':VERSION,'mode':mode,'complete':read['complete'],'source_text_sha256':read['source_text_sha256'],
             'coverage':'synthetic_optional_overrun_UFER_UFDR_and_known_absence_notices_only',
             'absence_bindings':read['notices'],'absent_groups':sorted(read['absent']),
             'bindings':[{'invoice_item':by_key[row['identity']][0],'source_line':row['source_line'],
                          'value_line':row['value_line'],'identity':list(row['identity'])} for row in read['rows']]}
            for mode,read in parsed]
