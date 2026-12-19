"""Explicit technical wire groups, mechanically projected to the unchanged canonical DTO."""
import copy
import extraction_poc_pattern_correction_v45 as prior
from extraction_poc_contract import object_schema,nullable,decimal_schema,validate_schema
from extraction_poc_identity_grounding_v7 import LABELS
from extraction_poc_patterns import technical
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_pattern_transport_v35 import COMPACT
VERSION='13.2-pattern-offline-correction-v47'
GROUP_INSTRUCTION='\nREPRESENTACAO DE REDE V47: em invoice, nao emita items. Emita contracted com peak/off_peak/unique (quantity string 3 casas; null APENAS nos postos nao aplicaveis da modalidade), metered com peak/off_peak (duas quantidades medidas obrigatorias string 3 casas, inclusive Verde) e billed_items (SOMENTE linhas do quadro faturado). Contrato e memoria nunca entram em billed_items. Azul contracted.peak e off_peak preenchidos/unique null; Verde contracted.unique preenchido/peak e off_peak null. Nao preencha desconhecido com zero ou null: rejeite se nao legivel. Os campos monetarios tecnicos zero/null sao representacao fixa do DTO local, sem calculo de valores da fatura. pattern.rows so cobrancas e DIC/COSIP usam ancora sem mes nem valores. Use os rotulos de cabecalho do schema, nunca os valores da UC ou do mes.'

def local_schema(with_pattern=False):
 result=prior.local_schema(with_pattern);old=result['properties']['invoice']['anyOf'][0];props={key:copy.deepcopy(value) for key,value in old['properties'].items() if key!='items'};q=decimal_schema(3,11,False)
 props['contracted']=object_schema({slot:nullable(copy.deepcopy(q)) for slot in ['peak','off_peak','unique']});props['metered']=object_schema({slot:copy.deepcopy(q) for slot in ['peak','off_peak']})
 props['billed_items']={'type':'array','minItems':1,'maxItems':120,'items':{'anyOf':copy.deepcopy(old['properties']['items']['items']['anyOf'][1:])}}
 result['properties']['invoice']={'anyOf':[object_schema(props),{'type':'null'}]}
 if with_pattern:
  pattern=result['properties']['pattern']['anyOf'][0]
  for label,key in LABELS.items():pattern['properties']['header_labels']['properties'][key]['enum']=[label]
  rows=pattern['properties']['rows'];normal,ind,cap=rows['items']['anyOf'];other=copy.deepcopy(normal);normal['properties']['item_type']['enum']=[kind for kind in normal['properties']['item_type']['enum'] if kind!='other_charge'];other['properties']['item_type']['enum']=['other_charge'];other['properties']['anchor']['enum']=['DIC','COSIP'];rows['items']['anyOf']=[normal,ind,cap,other]
 return result

def response_schema(with_pattern=False):return wire_schema(local_schema(with_pattern))
def request_payload(part,with_pattern=False):
 payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];payload['contents'][0]['parts'][0]['text']=text[:-len(COMPACT)]+GROUP_INSTRUCTION+COMPACT;payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload

def project(value,with_pattern=False):
 if type(value) is not dict or set(value)!=({'status','invoice','pattern'} if with_pattern else {'status','invoice'}):raise ValueError('invalid_wire_fields')
 validate_schema({key:value[key] for key in ['status','invoice']},local_schema(False))
 if value['status']=='rejected':
  if value['invoice'] is not None or with_pattern and value['pattern'] is not None:raise ValueError('inconsistent_rejection')
  return copy.deepcopy(value)
 if value['invoice'] is None:raise ValueError('missing_wire_invoice')
 inv=value['invoice'];mode=inv['tariff_modality'];slots=['peak','off_peak'] if mode=='blue' else ['unique'];contracts=inv['contracted']
 if any((contracts[slot] is None) != (slot not in slots) for slot in contracts):raise ValueError('inapplicable_or_unknown_contracted_post')
 items=[technical('contracted_demand',slot,contracts[slot]) for slot in slots]+copy.deepcopy(inv['billed_items'])+[technical('metered_demand',slot,inv['metered'][slot]) for slot in ['peak','off_peak']]
 result={'status':value['status'],'invoice':{**{key:inv[key] for key in ['reference_month','consumer_unit','subgroup','tariff_modality','total_paid']},'items':items}}
 if with_pattern:result['pattern']=copy.deepcopy(value['pattern'])
 prior.validate_response(result,with_pattern)
 if with_pattern:
  for label,key in LABELS.items():
   if result['pattern']['header_labels'][key]!=label:raise ValueError('nonliteral_header_anchor')
  for row in result['pattern']['rows']:
   if row['item_type']=='other_charge' and row['anchor'] not in ['DIC','COSIP']:raise ValueError('observed_value_in_other_charge_anchor')
 return result

def validate_response(value,with_pattern=False):return project(value,with_pattern)

class CandidateClient(prior.CandidateClient):
 def generate_candidate(self,case,part,pattern,arm,purpose):
  if case.get('split') not in ['generation','development']:raise ValueError('generation_development_only')
  payload=request_payload(part,pattern);identity=sha(canonical(payload));count=self.transport.call(self.transport.prefix+'count:'+identity,'shared_context','countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**payload}});tokens=count.get('document_tokens')
  if count.get('status')!='counted' or type(tokens) is not int or not 0<=tokens<=12000:return {'status':'rejected_token_count_unavailable','context':count}
  result=copy.deepcopy(self.transport.call(self.transport.prefix+'generate:'+identity,arm,'generateContent',payload));result.update(request_sha256=identity,context=count)
  if result.get('status')=='generated':
   raw=result.get('value');result['wire_value_sha256']=sha(canonical(raw))
   try:result['value']=project(raw,pattern)
   except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v47_contract',local_diagnostic=str(error)[:240],local_errors=[{'path':'wire_or_pattern','code':str(error)[:240]}])
  return result
