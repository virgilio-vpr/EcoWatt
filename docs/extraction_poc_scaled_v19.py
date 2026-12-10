"""Explicit fixed-scale JSON integer wire; exact decoding, never locale repair."""

import copy
import re

from extraction_poc_corpus import canonical
from extraction_poc_contract import validate_schema as validate_legacy, validate_extraction
from extraction_poc_structured_v16 import schema as grouped_schema, pack as grouped_pack, expand as grouped_expand
from extraction_poc_structured_v16 import INSTRUCTION as GROUPED_INSTRUCTION, pattern_payload, expand_pattern
from extraction_poc_contract import object_schema
from extraction_poc_request_v11 import compact
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_runtime import MAX_INPUT, MAX_OUTPUT

VERSION='13.2-scaled-integer-v19'
ENCODING='ecowatt.scaled-integer.v19'
SCALES={'q':3,'p':5,'t':5,'a':2,'f':2,'b':2,'r':4,'x':2,'total_paid':2}
KEYS={key:key+str(scale) for key,scale in SCALES.items()}
LIMIT=10**14-1  # Original DTO maxima: quantity11+3, price9+5, money12+2 digits.


def numeric_schema(key,legacy):
    if legacy.get('type')=='null':return {'type':'null'}
    minimum=0 if key in ['q','p','t','r','total_paid'] else -LIMIT
    maximum=10000 if key=='r' else LIMIT
    # Technical zeros remain mandatory explicit integers, never inserted by the decoder.
    if legacy.get('enum') in [['0.00'],['0.0000']]:return {'type':'integer','enum':[0]}
    result={'type':'integer','minimum':minimum,'maximum':maximum}
    if any(branch.get('type')=='null' for branch in legacy.get('anyOf',[])):
        return {'anyOf':[result,{'type':'null'}]}
    return result


def schema():
    def visit(node):
        if isinstance(node,list):return [visit(child) for child in node]
        if not isinstance(node,dict):return node
        if node.get('type')=='object':
            return object_schema({KEYS.get(key,key):numeric_schema(key,child) if key in SCALES else visit(child)
                                  for key,child in node['properties'].items()})
        return {key:visit(value) for key,value in node.items()}
    result=visit(grouped_schema(False))
    return object_schema({'encoding':{'type':'string','enum':[ENCODING]},**result['properties']})


def validate(value,rule):
    if 'anyOf' in rule:
        for branch in rule['anyOf']:
            try:validate(value,branch);return
            except ValueError:pass
        raise ValueError('invalid_scaled_union')
    kind=rule['type']
    if kind=='integer':
        if type(value) is not int:raise ValueError('json_integer_required_no_coercion')
        if 'enum' in rule and value not in rule['enum']:raise ValueError('explicit_technical_zero_required')
        if not rule.get('minimum',-LIMIT)<=value<=rule.get('maximum',LIMIT):raise ValueError('scaled_integer_out_of_range')
    elif kind=='object':
        if type(value) is not dict or set(value)!=set(rule['required']):raise ValueError('invalid_scaled_fields')
        for key,child in rule['properties'].items():validate(value[key],child)
    elif kind=='array':
        if type(value) is not list or not rule.get('minItems',0)<=len(value)<=rule.get('maxItems',120):
            raise ValueError('invalid_scaled_array')
        for child in value:validate(child,rule['items'])
    else:validate_legacy(value,rule)


def from_units(value,scale):
    if type(scale) is not int or scale not in [2,3,4,5]:raise ValueError('unsupported_fixed_scale')
    if type(value) is not int or abs(value)>LIMIT:raise ValueError('json_integer_required_or_out_of_range')
    whole,fraction=divmod(abs(value),10**scale)
    return ('-' if value<0 else '')+str(whole)+'.'+str(fraction).zfill(scale)


def to_units(value,scale):
    # Called only after full canonical fixture validation, never on a provider reply.
    if type(scale) is not int or scale not in [2,3,4,5]:raise ValueError('unsupported_fixed_scale')
    if type(value) is not str or re.fullmatch(r'-?(?:0|[1-9][0-9]*)\.[0-9]{'+str(scale)+'}',value) is None:
        raise ValueError('canonical_decimal_string_required')
    negative=value.startswith('-');whole,fraction=value.lstrip('-').split('.')
    if len(fraction)!=scale:raise ValueError('canonical_scale_required')
    units=int(whole+fraction)
    if units>LIMIT:raise ValueError('scaled_integer_out_of_range')
    if units==0 and negative:raise ValueError('negative_zero_not_representable_no_silent_normalization')
    return -units if negative else units


def translate(value,encode):
    if isinstance(value,list):return [translate(child,encode) for child in value]
    if not isinstance(value,dict):return copy.deepcopy(value)
    result={}
    reverse={new:old for old,new in KEYS.items()}
    for key,child in value.items():
        original=key if encode else reverse.get(key)
        if original in SCALES:
            name=KEYS[original] if encode else original
            result[name]=None if child is None else (to_units(child,SCALES[original]) if encode else from_units(child,SCALES[original]))
        else:result[key]=translate(child,encode)
    return result


def expand(value):
    if type(value) is not dict or len(canonical(value))>1024*1024:
        raise ValueError('invalid_or_oversized_scaled_response')
    validate(value,schema())
    converted=translate({key:child for key,child in value.items() if key!='encoding'},False)
    raw=grouped_expand(converted)
    validate_extraction(raw)
    return raw


def pack(raw):
    """Encode valid manual fixtures; preserve values or reject unsupported negative zero."""
    grouped=grouped_pack(raw)
    result={'encoding':ENCODING,**translate(grouped,True)}
    expanded=expand(result)
    if expanded['invoice'] is not None:
        before,after=raw['invoice'],expanded['invoice']
        if ({k:v for k,v in before.items() if k!='items'}!={k:v for k,v in after.items() if k!='items'}
                or sorted(canonical(r) for r in before['items'])!=sorted(canonical(r) for r in after['items'])):
            raise ValueError('scaled_encoding_changed_canonical_values')
    return result


INSTRUCTION=GROUPED_INSTRUCTION.replace('total_paid com2 casas','total_paid2 em centavos inteiros')
INSTRUCTION=INSTRUCTION.replace('inclusive precos/tarifas null, campos monetarios "0.00" e r "0.0000".',
                                'inclusive p5/t5 null, campos monetarios a2/f2/b2/x2 inteiros 0 e r4 inteiro 0.')
INSTRUCTION=INSTRUCTION.replace('Esses blocos sao obrigatorios inclusive na geracao conjunta.', 'Blocos tecnicos obrigatorios.')
INSTRUCTION=INSTRUCTION.replace('Campos curtos seguem ALIASES. Valores numericos sao strings com ponto: q3 casas, p/t5, a/f/b/x2, r proporcional4; preserve null literal.',
'''encoding deve ser ecowatt.scaled-integer.v19. Use exclusivamente INTEIROS JSON nos campos escalados,
sem aspas, virgulas, ponto decimal/milhar, porcentagem ou notacao cientifica; preserve null literal.
q3=quantidade x1000; p5/t5=preco/tarifa x100000; a2/f2/b2/x2=valor monetario x100; r4=aliquota FRACIONARIA x10000.
Exemplos independentes: quantidade 12,345 vira q3:12345; preco 0,45678 vira p5:45678;
valor R$12,34 vira a2:1234; credito -R$12,34 vira a2:-1234; aliquota 11,25% vira r4:1125, nunca112500.
total_paid2=total pago em centavos; mes e UC continuam strings, preservando zeros da UC.
q3/p5/t5 podem ser null somente onde o schema permitir; null,0,ausencia e desconhecido nao sao intercambiaveis.
Para tecnicos, todos os zeros/null devem constar; nao complete campos. Se nao couber exatamente na escala, rejeite sem arredondar.
Somente codifique o numero observado; nao calcule valores, tarifas, quantidade, tributos ou economia ausentes.
Outras chaves: k=item_type,c=tariff_component,s=time_slot,n=reactive_nature,u=unit,l=source_label.
p5=unit_price_taxed;t5=tariff_rate;a2=amount;f2=pis_cofins_amount;b2=icms_base;r4=icms_rate;x2=icms_amount.''')


def request_payload(part,document_tokens,with_pattern=False):
    if with_pattern:raise ValueError('separate_invoice_and_pattern_required')
    if type(document_tokens) is not int or document_tokens<0:raise ValueError('invalid_document_token_count')
    provider=compact(wire_schema(schema()))
    upper=document_tokens+len(INSTRUCTION.encode())+len(canonical(provider))+2048
    if upper>MAX_INPUT:raise ValueError('candidate_input_reservation_exceeded')
    return {'contents':[{'role':'user','parts':[{'text':INSTRUCTION},copy.deepcopy(part)]}],
            'generationConfig':{'temperature':0,'candidateCount':1,'maxOutputTokens':MAX_OUTPUT,
                                'responseMimeType':'application/json','responseJsonSchema':provider}},upper
