"""Constrain idle-demand slots to roles already accepted by the canonical contract."""
import copy
import extraction_poc_pattern_correction_v52 as prior
from extraction_poc_contract import validate_schema
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_pattern_transport_v35 import COMPACT
VERSION='13.2-pattern-offline-correction-v57'
INSTRUCTION='\nREDE V57: idle_demand nunca usa time_slot not_applicable. Se DEMANDA LEI ESTADUAL nao explicita o posto e houver mais de um posto aplicavel, declare unresolved. Preserve valores observados: o resolvedor original podera verificar o posto sem alterar numeros. Nao adivinhe ponta/fora de ponta pela ordem fisica. Nao converta ausente em zero.'

def local_schema(with_pattern=False):
    schema=prior.local_schema(with_pattern)
    for branch in schema['properties']['invoice']['anyOf'][0]['properties']['billed_items']['items']['anyOf']:
        if branch['properties']['item_type']['enum']==['idle_demand']:
            branch['properties']['time_slot']['enum']=['peak','off_peak','unique','unresolved']
    return schema

def response_schema(with_pattern=False):return wire_schema(local_schema(with_pattern))
def request_payload(part,with_pattern=False):
    payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];payload['contents'][0]['parts'][0]['text']=text[:-len(COMPACT)]+INSTRUCTION+COMPACT;payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload

def project(value,with_pattern=False):
    if isinstance(value,dict) and value.get("status")=="extracted":
        idle=next(b for b in local_schema(with_pattern)["properties"]["invoice"]["anyOf"][0]["properties"]["billed_items"]["items"]["anyOf"] if b["properties"]["item_type"]["enum"]==["idle_demand"])
        for item in value["invoice"]["billed_items"]:
            if item.get("item_type")=="idle_demand":validate_schema(item["time_slot"],idle["properties"]["time_slot"])
    return prior.project(value,with_pattern)

class CandidateClient(prior.CandidateClient):
 def generate_candidate(self,case,part,pattern,arm,purpose):
  if case.get('split') not in ['generation','development']:raise ValueError('generation_development_only')
  payload=request_payload(part,pattern);identity=sha(canonical(payload));count=self.transport.call(self.transport.prefix+'count:'+identity,'shared_context','countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**payload}});tokens=count.get('document_tokens')
  if count.get('status')!='counted' or type(tokens) is not int or not 0<=tokens<=12000:return {'status':'rejected_token_count_unavailable','context':count}
  result=copy.deepcopy(self.transport.call(self.transport.prefix+'generate:'+identity,arm,'generateContent',payload));result.update(request_sha256=identity,context=count)
  if result.get('status')=='generated':
   raw=result.get('value');result['wire_value_sha256']=sha(canonical(raw))
   try:result['value']=project(raw,pattern)
   except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v57_contract',local_diagnostic=str(error)[:240],local_errors=[{'path':'wire_or_pattern','code':str(error)[:240]}])
  return result
