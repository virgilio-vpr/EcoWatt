"""Typed UFER post/nature pairs of the closed v9 source grammar; original guards unchanged."""
import copy
import extraction_poc_pattern_correction_v41 as prior
from extraction_poc_contract import validate_schema
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_pattern_transport_v35 import COMPACT
VERSION='13.2-pattern-offline-correction-v43'
POST_INSTRUCTION='\nNo protocolo v9, UFER MADRUGADA CAP e sempre late_night_weekend/capacitive, nunca off_peak. UFER PONTA INDU e peak/inductive; UFER FORA DE PONTA INDU e off_peak/inductive. A mesma combinacao de posto/natureza vale em invoice.items e pattern.rows. Nao aplique esta convencao a rotulos externos nao suportados: rejeite-os.'

def restrict(schema,pattern):
 invoice=schema['properties']['invoice']['anyOf'][0];normal,ufer,optional=invoice['properties']['items']['items']['anyOf'];cap=copy.deepcopy(ufer)
 ufer['properties']['reactive_nature']['enum']=['inductive'];ufer['properties']['time_slot']['enum']=['peak','off_peak'];cap['properties']['reactive_nature']['enum']=['capacitive'];cap['properties']['time_slot']['enum']=['late_night_weekend'];invoice['properties']['items']['items']['anyOf']=[normal,ufer,cap,optional]
 if pattern:
  rows=schema['properties']['pattern']['anyOf'][0]['properties']['rows'];normal,ufer=rows['items']['anyOf'];cap=copy.deepcopy(ufer);ufer['properties']['nature']['enum']=['inductive'];ufer['properties']['slot']['enum']=['peak','off_peak'];cap['properties']['nature']['enum']=['capacitive'];cap['properties']['slot']['enum']=['late_night_weekend'];rows['items']['anyOf']=[normal,ufer,cap]
 return schema

def local_schema(with_pattern=False):return restrict(prior.local_schema(with_pattern),with_pattern)
def response_schema(with_pattern=False):return restrict(prior.response_schema(with_pattern),with_pattern)
def request_payload(part,with_pattern=False):
 payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];payload['contents'][0]['parts'][0]['text']=text[:-len(COMPACT)]+POST_INSTRUCTION+COMPACT;payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload

def validate_response(value,with_pattern=False):
 invoice=prior.validate_response(value,with_pattern);validate_schema({key:value[key] for key in ['status','invoice']},local_schema(False))
 if invoice is not None and with_pattern:
  for row in value['pattern']['rows']:
   if row['item_type']=='reactive_energy_excess':
    allowed=['late_night_weekend'] if row['nature']=='capacitive' else ['peak','off_peak']
    if row['slot'] not in allowed:raise ValueError('synthetic_protocol_ufer_pattern_post_conflict')
 return invoice

def diagnose_response(value,with_pattern=False):
 errors=prior.diagnose_response(value,with_pattern)
 if isinstance(value,dict) and isinstance(value.get('invoice'),dict):
  for i,row in enumerate(value['invoice'].get('items',[])):
   if isinstance(row,dict) and row.get('item_type')=='reactive_energy_excess':
    allowed=['late_night_weekend'] if row.get('reactive_nature')=='capacitive' else ['peak','off_peak']
    if row.get('time_slot') not in allowed:errors.append({'path':f'invoice.items[{i}].time_slot','code':'synthetic_protocol_ufer_post_conflict'})
 return errors

class CandidateClient(prior.CandidateClient):
 def generate_candidate(self,case,part,pattern,arm,purpose):
  if case.get('split') not in ['generation','development']:raise ValueError('generation_development_only')
  payload=request_payload(part,pattern);identity=sha(canonical(payload));count=self.transport.call(self.transport.prefix+'count:'+identity,'shared_context','countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**payload}});tokens=count.get('document_tokens')
  if count.get('status')!='counted' or type(tokens) is not int or not 0<=tokens<=12000:return {'status':'rejected_token_count_unavailable','context':count}
  result=copy.deepcopy(self.transport.call(self.transport.prefix+'generate:'+identity,arm,'generateContent',payload));result.update(request_sha256=identity,context=count)
  if result.get('status')=='generated':
   try:validate_response(result.get('value'),pattern)
   except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v43_contract',local_diagnostic=str(error)[:240],local_errors=diagnose_response(result.get('value'),pattern))
  return result
