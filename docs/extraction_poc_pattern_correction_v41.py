"""Nature typing for the closed v9 synthetic protocol; no changes to canonical guards."""
import copy
import extraction_poc_pattern_correction_v39 as prior
from extraction_poc_contract import validate_schema
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_pattern_transport_v35 import COMPACT

VERSION='13.2-pattern-offline-correction-v41'
NATURE_INSTRUCTION='\nNeste protocolo sintetico fechado v9, UFDR/DUR/DEMANDA REATIVA EXCEDENTE nao traz INDU ou CAP e usa reactive_nature not_applicable. Nao deduza inductive pelo nome UFDR nem pela vizinhanca UFER. UFER PONTA INDU/FORA DE PONTA INDU usa inductive; UFER MADRUGADA CAP usa capacitive. A mesma regra vale para pattern.rows.nature. Rotulo de natureza nao suportada pelo protocolo deve ser recusado, sem inventar mapeamento.'


def restrict(schema,with_pattern):
    invoice=schema['properties']['invoice']['anyOf'][0]
    required,optional=invoice['properties']['items']['items']['anyOf']
    ufer=copy.deepcopy(required);ufer['properties']['item_type']['enum']=['reactive_energy_excess'];ufer['properties']['reactive_nature']['enum']=['inductive','capacitive']
    required['properties']['item_type']['enum']=[kind for kind in required['properties']['item_type']['enum'] if kind!='reactive_energy_excess']
    for branch in [required,optional]:branch['properties']['reactive_nature']['enum']=['not_applicable']
    invoice['properties']['items']['items']['anyOf']=[required,ufer,optional]
    if with_pattern:
        rows=schema['properties']['pattern']['anyOf'][0]['properties']['rows'];normal=rows['items'];reactive=copy.deepcopy(normal)
        normal['properties']['item_type']['enum']=[kind for kind in normal['properties']['item_type']['enum'] if kind!='reactive_energy_excess'];normal['properties']['nature']['enum']=['not_applicable']
        reactive['properties']['item_type']['enum']=['reactive_energy_excess'];reactive['properties']['nature']['enum']=['inductive','capacitive'];rows['items']={'anyOf':[normal,reactive]}
    return schema


def local_schema(with_pattern=False):return restrict(prior.local_schema(with_pattern),with_pattern)
def response_schema(with_pattern=False):return restrict(prior.response_schema(with_pattern),with_pattern)


def request_payload(part,with_pattern=False):
    payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];compact=COMPACT
    payload['contents'][0]['parts'][0]['text']=text[:-len(compact)]+NATURE_INSTRUCTION+compact
    payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload


def validate_response(value,with_pattern=False):
    invoice=prior.validate_response(value,with_pattern)
    validate_schema({key:value[key] for key in ['status','invoice']},local_schema(False))
    if invoice is not None and with_pattern:
        for row in value['pattern']['rows']:
            allowed=['inductive','capacitive'] if row['item_type']=='reactive_energy_excess' else ['not_applicable']
            if row['nature'] not in allowed:raise ValueError('synthetic_protocol_pattern_nature_conflict')
    return invoice


def diagnose_response(value,with_pattern=False):
    errors=prior.diagnose_response(value,with_pattern)
    if isinstance(value,dict) and isinstance(value.get('invoice'),dict):
        for i,row in enumerate(value['invoice'].get('items',[])):
            if isinstance(row,dict) and row.get('item_type')!='reactive_energy_excess' and row.get('reactive_nature')!='not_applicable':errors.append({'path':f'invoice.items[{i}].reactive_nature','code':'synthetic_protocol_nature_conflict'})
    if with_pattern and isinstance(value,dict) and isinstance(value.get('pattern'),dict):
        for i,row in enumerate(value['pattern'].get('rows',[])):
            if isinstance(row,dict) and row.get('item_type')!='reactive_energy_excess' and row.get('nature')!='not_applicable':errors.append({'path':f'pattern.rows[{i}].nature','code':'synthetic_protocol_nature_conflict'})
    return errors


class CandidateClient(prior.CandidateClient):
    def generate_candidate(self,case,part,pattern,arm,purpose):
        if case.get('split') not in ['generation','development']:raise ValueError('generation_development_only')
        payload=request_payload(part,pattern);identity=sha(canonical(payload))
        count=self.transport.call(self.transport.prefix+'count:'+identity,'shared_context','countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**payload}});tokens=count.get('document_tokens')
        if count.get('status')!='counted' or type(tokens) is not int or not 0<=tokens<=12000:return {'status':'rejected_token_count_unavailable','context':count}
        result=copy.deepcopy(self.transport.call(self.transport.prefix+'generate:'+identity,arm,'generateContent',payload));result.update(request_sha256=identity,context=count)
        if result.get('status')=='generated':
            try:validate_response(result.get('value'),pattern)
            except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v41_contract',local_diagnostic=str(error)[:240],local_errors=diagnose_response(result.get('value'),pattern))
        return result
