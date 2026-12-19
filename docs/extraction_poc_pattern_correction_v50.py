"""Literal complete signature declares column order; canonical pattern fields are decoded mechanically."""
import copy
import extraction_poc_pattern_correction_v47 as prior
from extraction_poc_contract import validate_schema
from extraction_poc_local_v4 import canonical_declaration
from extraction_poc_patterns import SHORT
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_pattern_transport_v35 import COMPACT
VERSION='13.2-pattern-offline-correction-v50'
SIGNATURES=['COLUNAS REGULARES: QTD PRECO VALOR PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA','COLUNAS REGULARES: VALOR QTD PRECO PIS/COFINS BASE_ICMS ALIQ_ICMS ICMS TARIFA']
SIGNATURE_INSTRUCTION='\nREDE V50: pattern.signature e a declaracao COMPLETA observada, incluindo COLUNAS REGULARES:. Nao emita regular_columns nem short_columns: o decodificador local traduz os nomes da assinatura literal e a ordem fixa de linha curta do protocolo. Nao omita prefixo, nao troque ordem, nao invente assinatura. rows.short=true somente para a linha curta de cinco campos sem QTD/PRECO; false para linha regular de oito campos. Preserve cada algarismo dos campos, inclusive PIS/COFINS; nunca reestime o tributo por calculo.'

def local_schema(with_pattern=False):
 schema=prior.local_schema(with_pattern)
 if with_pattern:
  pattern=schema['properties']['pattern']['anyOf'][0]
  for key in ['regular_columns','short_columns']:pattern['properties'].pop(key);pattern['required'].remove(key)
  pattern['properties']['signature']['enum']=SIGNATURES.copy()
 return schema

def response_schema(with_pattern=False):return wire_schema(local_schema(with_pattern))
def request_payload(part,with_pattern=False):
 payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];payload['contents'][0]['parts'][0]['text']=text[:-len(COMPACT)]+SIGNATURE_INSTRUCTION+COMPACT;payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload

def project(value,with_pattern=False):
 raw=copy.deepcopy(value)
 if with_pattern and isinstance(raw,dict) and raw.get('status')=='extracted':
  pattern=raw.get('pattern');schema=local_schema(True)['properties']['pattern']['anyOf'][0]
  if type(pattern) is not dict or set(pattern)!=set(schema['required']):raise ValueError('invalid_v50_pattern_fields')
  validate_schema(pattern['signature'],schema['properties']['signature']);_,columns=canonical_declaration(pattern['signature']);pattern['regular_columns']=columns;pattern['short_columns']=list(SHORT)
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
   except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v50_contract',local_diagnostic=str(error)[:240],local_errors=[{'path':'wire_or_pattern','code':str(error)[:240]}])
  return result
