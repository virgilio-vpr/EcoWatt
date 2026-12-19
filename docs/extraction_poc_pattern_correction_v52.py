"""Each observed billed item explicitly declares its pattern anchor; no second row list can omit it."""
import copy
import extraction_poc_pattern_correction_v50 as prior
from extraction_poc_patterns import normalized
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_pattern_transport_v35 import COMPACT
from extraction_poc_live_schema_v2 import wire_schema
VERSION='13.2-pattern-offline-correction-v52'
ROW_INSTRUCTION='\nREDE V52: nao emita pattern.rows. Em cada billed_item declare pattern_anchor (rotulo textual reutilizavel, sem valores/mes/identificadores; DIC ou COSIP sem mes) e pattern_short (booleano: true somente na linha curta de cinco campos; false na linha regular de oito). Cada cobranca observada, incluindo DUR/UFDR, precisa dessa ancora. O projetor copia o papel/componente/posto/natureza/unidade declarados nesse MESMO billed_item para a linha do padrao. Nao omita DUR por ter sido chamado UFDR na explicacao. Nao invente ancoras ausentes. Grupos tecnicos mantem suas colecoes especificas.'

def local_schema(with_pattern=False):
 schema=prior.local_schema(with_pattern)
 if with_pattern:
  pattern=schema['properties']['pattern']['anyOf'][0];pattern['properties'].pop('rows');pattern['required'].remove('rows')
  for branch in schema['properties']['invoice']['anyOf'][0]['properties']['billed_items']['items']['anyOf']:
   branch['properties']['pattern_anchor']={'type':'string','minLength':1,'maxLength':160};branch['properties']['pattern_short']={'type':'boolean'};branch['required']+=['pattern_anchor','pattern_short']
   if branch['properties']['item_type']['enum']==['other_charge']:branch['properties']['pattern_anchor']['enum']=['DIC','COSIP']
 return schema

def response_schema(with_pattern=False):return wire_schema(local_schema(with_pattern))
def request_payload(part,with_pattern=False):
 payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];payload['contents'][0]['parts'][0]['text']=text[:-len(COMPACT)]+ROW_INSTRUCTION+COMPACT;payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload

def project(value,with_pattern=False):
 raw=copy.deepcopy(value)
 if with_pattern and isinstance(raw,dict) and raw.get('status')=='extracted':
  pattern=raw.get('pattern');schema=local_schema(True)['properties']['pattern']['anyOf'][0]
  if type(pattern) is not dict or set(pattern)!=set(schema['required']):raise ValueError('invalid_v52_pattern_fields')
  rows={}
  for item in raw['invoice']['billed_items']:
   anchor=item.pop('pattern_anchor');short=item.pop('pattern_short')
   if type(anchor) is not str or not 1<=len(anchor)<=160 or type(short) is not bool:raise ValueError('invalid_per_item_pattern_metadata')
   row={'anchor':anchor,'slot':item['time_slot'],'item_type':item['item_type'],'component':item['tariff_component'],'nature':item['reactive_nature'],'unit':item['unit'],'short':short};key=normalized(anchor)
   if key in rows and rows[key]!=row:raise ValueError('conflicting_per_item_pattern_anchor')
   rows[key]=row
  pattern['rows']=list(rows.values())
 return prior.project(raw,with_pattern)

class CandidateClient(prior.CandidateClient):
 def generate_candidate(self,case,part,pattern,arm,purpose):
  if case.get('split') not in ['generation','development']:raise ValueError('generation_development_only')
  payload=request_payload(part,pattern);identity=sha(canonical(payload));count=self.transport.call(self.transport.prefix+'count:'+identity,'shared_context','countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**payload}});tokens=count.get('document_tokens')
  if count.get('status')!='counted' or type(tokens) is not int or not 0<=tokens<=12000:return {'status':'rejected_token_count_unavailable','context':count}
  result=copy.deepcopy(self.transport.call(self.transport.prefix+'generate:'+identity,arm,'generateContent',payload));result.update(request_sha256=identity,context=count)
  if result.get('status')=='generated':
   raw=result.get('value');result['wire_value_sha256']=sha(canonical(raw))
   try:result['value']=project(raw,pattern)
   except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v52_contract',local_diagnostic=str(error)[:240],local_errors=[{'path':'wire_or_pattern','code':str(error)[:240]}])
  return result
