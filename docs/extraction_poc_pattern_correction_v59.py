"""Short idle-demand rows of the synthetic protocol cannot carry quantity or unit prices."""
import copy
import extraction_poc_pattern_correction_v57 as prior
from extraction_poc_contract import validate_schema
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_pattern_transport_v35 import COMPACT
VERSION='13.2-pattern-offline-correction-v59'
INSTRUCTION='\nREDE V59, ESCOPO DESTE PROTOCOLO SINTETICO: idle_demand e linha curta de cinco campos, VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS. quantity, unit_price_taxed e tariff_rate devem ser null; nao copie VALOR nem PIS/COFINS para quantity. Leia todos os cinco campos monetarios/aliquota exatamente, inclusive PIS/COFINS nao nulo mesmo se ICMS for zero. Nao calcule tributos, nao mova valores entre colunas. Outros formatos de demanda ociosa ficam fora deste candidato limitado.'

def local_schema(with_pattern=False):
    schema=prior.local_schema(with_pattern)
    for branch in schema['properties']['invoice']['anyOf'][0]['properties']['billed_items']['items']['anyOf']:
        if branch['properties']['item_type']['enum']==['idle_demand']:
            for field in ['quantity','unit_price_taxed','tariff_rate']:branch['properties'][field]={'type':'null'}
    return schema

def response_schema(with_pattern=False):return wire_schema(local_schema(with_pattern))
def request_payload(part,with_pattern=False):
    payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];payload['contents'][0]['parts'][0]['text']=text[:-len(COMPACT)]+INSTRUCTION+COMPACT;payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload

def project(value,with_pattern=False):
    if isinstance(value,dict) and value.get('status')=='extracted':
        for item in value['invoice']['billed_items']:
            if item.get('item_type')=='idle_demand':
                for field in ['quantity','unit_price_taxed','tariff_rate']:validate_schema(item[field],{'type':'null'})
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
   except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v59_contract',local_diagnostic=str(error)[:240],local_errors=[{'path':'wire_or_pattern','code':str(error)[:240]}])
  return result
