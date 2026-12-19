"""Typed technical versus billed amounts of the existing canonical/v9 protocol."""
import copy
import extraction_poc_pattern_correction_v43 as prior
from extraction_poc_contract import validate_schema,decimal_schema
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_pattern_transport_v35 import COMPACT
VERSION='13.2-pattern-offline-correction-v45'
TECHNICAL_INSTRUCTION='\nmeasured_demand significa DEMANDA FATURADA e exige preco/tarifa observados. MEMORIA DO MEDIDOR e DADOS DE MEDICAO sao metered_demand, nao measured_demand: quantidade medida obrigatoria, preco/tarifa null, valores monetarios zero. Nao duplique memoria como demanda faturada. Contratada tambem e tecnica sem cobranca. Se uma cobranca obrigatoria nao tiver preco/tarifa legiveis, rejeite; nao invente os valores.'

def restrict(schema):
 invoice=schema['properties']['invoice']['anyOf'][0];normal,uind,ucap,optional=invoice['properties']['items']['items']['anyOf'];tech=copy.deepcopy(normal);demand=copy.deepcopy(normal);active=copy.deepcopy(normal);idle=copy.deepcopy(optional);other=copy.deepcopy(optional)
 tech['properties']['item_type']['enum']=['contracted_demand','metered_demand'];tech['properties']['tariff_component']['enum']=['demand'];tech['properties']['unit']={'type':'string','enum':['kW']}
 for key in ['unit_price_taxed','tariff_rate']:tech['properties'][key]={'type':'null'}
 for key in ['amount','pis_cofins_amount','icms_base','icms_amount']:tech['properties'][key]['enum']=['0.00']
 tech['properties']['icms_rate']['enum']=['0.0000']
 tech['properties']['source_label']['description']='Leitura de MEMORIA/DADOS DE MEDICAO usa metered_demand. Contrato usa contracted_demand. Nunca measured_demand sem preco/tarifa.'
 demand['properties']['item_type']['enum']=['measured_demand','demand_overrun','reactive_demand_excess'];demand['properties']['tariff_component']['enum']=['demand'];demand['properties']['unit']={'type':'string','enum':['kW']}
 active['properties']['item_type']['enum']=['active_consumption'];active['properties']['tariff_component']['enum']=['energy_te','energy_tusd'];active['properties']['unit']={'type':'string','enum':['kWh']};active['properties']['time_slot']['enum']=['peak','off_peak']
 for branch in [demand,active,uind,ucap]:
  for key in ['unit_price_taxed','tariff_rate']:branch['properties'][key]=decimal_schema(5,9,False)
 for branch in [uind,ucap]:branch['properties']['tariff_component']['enum']=['energy_te'];branch['properties']['unit']={'type':'string','enum':['kWh']}
 idle['properties']['item_type']['enum']=['idle_demand'];idle['properties']['tariff_component']['enum']=['demand'];idle['properties']['unit']={'type':'string','enum':['kW']}
 other['properties']['item_type']['enum']=['other_charge'];other['properties']['tariff_component']['enum']=['other'];other['properties']['unit']={'type':'null'};other['properties']['time_slot']['enum']=['not_applicable']
 invoice['properties']['items']['items']['anyOf']=[tech,demand,active,uind,ucap,idle,other];return schema

def local_schema(with_pattern=False):return restrict(prior.local_schema(with_pattern))
def response_schema(with_pattern=False):
 # Convert the new nonnullable decimal constraints through the frozen wire adapter.
 from extraction_poc_live_schema_v2 import wire_schema
 result=wire_schema(local_schema(with_pattern))
 return result

def request_payload(part,with_pattern=False):
 payload=prior.request_payload(part,with_pattern);text=payload['contents'][0]['parts'][0]['text'];payload['contents'][0]['parts'][0]['text']=text[:-len(COMPACT)]+TECHNICAL_INSTRUCTION+COMPACT;payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern);return payload

def validate_response(value,with_pattern=False):
 invoice=prior.validate_response(value,with_pattern);validate_schema({key:value[key] for key in ['status','invoice']},local_schema(False));return invoice

def diagnose_response(value,with_pattern=False):return prior.diagnose_response(value,with_pattern)

class CandidateClient(prior.CandidateClient):
 def generate_candidate(self,case,part,pattern,arm,purpose):
  if case.get('split') not in ['generation','development']:raise ValueError('generation_development_only')
  payload=request_payload(part,pattern);identity=sha(canonical(payload));count=self.transport.call(self.transport.prefix+'count:'+identity,'shared_context','countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**payload}});tokens=count.get('document_tokens')
  if count.get('status')!='counted' or type(tokens) is not int or not 0<=tokens<=12000:return {'status':'rejected_token_count_unavailable','context':count}
  result=copy.deepcopy(self.transport.call(self.transport.prefix+'generate:'+identity,arm,'generateContent',payload));result.update(request_sha256=identity,context=count)
  if result.get('status')=='generated':
   try:validate_response(result.get('value'),pattern)
   except (ValueError,TypeError,KeyError,ArithmeticError) as error:result.update(status='rejected_v45_contract',local_diagnostic=str(error)[:240],local_errors=diagnose_response(result.get('value'),pattern))
  return result
