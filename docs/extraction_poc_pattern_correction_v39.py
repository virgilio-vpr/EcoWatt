"""Explicit synthetic contracted anchors; frozen v37 validators and raw responses stay intact."""
import copy
from pathlib import Path
import json
import extraction_poc_pattern_correction_v37 as prior
from extraction_poc_contract import validate_schema
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MODEL
from extraction_poc_patterns import validate_pattern

VERSION='13.2-pattern-offline-correction-v39'
LEDGER_SHA='0e3a797896a75182045a23fee7adce18026189c24e66183a044f8ada1897ce10'
CONTRACTED_ANCHORS=['DEMANDA PONTA - KW','DEMANDA FORA DE PONTA - KW','DEMANDA - KW']
ANCHOR_INSTRUCTION='\nNo protocolo sintetico, contracted.anchor deve ser exatamente uma das ancoras completas declaradas: DEMANDA PONTA - KW; DEMANDA FORA DE PONTA - KW; DEMANDA - KW. Inclua o separador e KW, sem o valor contratado. Nao substitua por Demanda ponta ou rotulo da tabela faturada. Se a ancora nao estiver observada, rejeite; nao invente.'


def restrict(schema):
    pattern=schema['properties']['pattern']['anyOf'][0]
    fields=pattern['properties']['contracted']['items']['properties']
    fields['anchor']['enum']=CONTRACTED_ANCHORS.copy()
    fields['anchor']['description']='Ancora COMPLETA do contrato no protocolo sintetico, incluindo - KW e sem valor numerico. Deve constar da origem.'
    fields['slot']['enum']=['peak','off_peak','unique']
    pattern['properties']['metered']['items']['properties']['slot']['enum']=['peak','off_peak']
    return schema


def local_schema(with_pattern=False):
    schema=prior.local_schema(with_pattern)
    return restrict(schema) if with_pattern else schema


def response_schema(with_pattern=False):
    schema=prior.response_schema(with_pattern)
    return restrict(schema) if with_pattern else schema


def request_payload(part,with_pattern=False):
    payload=prior.request_payload(part,with_pattern)
    if with_pattern:
        text=payload['contents'][0]['parts'][0]['text']
        payload['contents'][0]['parts'][0]['text']=text[:-len(prior.COMPACT)]+ANCHOR_INSTRUCTION+prior.COMPACT
    payload['generationConfig']['responseJsonSchema']=response_schema(with_pattern)
    return payload


def validate_response(value,with_pattern=False):
    invoice=prior.validate_response(value,with_pattern)
    if invoice is not None and with_pattern:
        pattern=local_schema(True)['properties']['pattern']['anyOf'][0]
        for group in ['contracted','metered']:
            fields=pattern['properties'][group]['items']['properties']
            for row in value['pattern'][group]:
                for key in ['anchor','slot']:validate_schema(row[key],fields[key])
    return invoice


def diagnose_response(value,with_pattern=False):
    errors=prior.diagnose_response(value,with_pattern)
    if with_pattern and isinstance(value,dict) and isinstance(value.get('pattern'),dict):
        try:validate_pattern(value['pattern'])
        except (ValueError,TypeError,KeyError) as error:errors.append({'path':'pattern','code':str(error)[:240]})
        schema=local_schema(True)['properties']['pattern']['anyOf'][0]
        for group in ['contracted','metered']:
            for index,row in enumerate(value['pattern'].get(group,[]) if isinstance(value['pattern'].get(group),list) else []):
                for key in ['anchor','slot']:
                    try:validate_schema(row[key],schema['properties'][group]['items']['properties'][key])
                    except (ValueError,KeyError,TypeError) as error:errors.append({'path':f'pattern.{group}[{index}].{key}','code':str(error)[:240]})
    return errors


class CandidateClient(prior.CandidateClient):
    def generate_candidate(self,case,part,pattern,arm,purpose):
        if case.get('split') not in ['generation','development']:raise ValueError('generation_development_only')
        payload=request_payload(part,pattern);identity=sha(canonical(payload))
        count=self.transport.call(self.transport.prefix+'count:'+identity,'shared_context','countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**payload}})
        tokens=count.get('document_tokens')
        if count.get('status')!='counted' or type(tokens) is not int or not 0<=tokens<=12000:return {'status':'rejected_token_count_unavailable','context':count}
        result=copy.deepcopy(self.transport.call(self.transport.prefix+'generate:'+identity,arm,'generateContent',payload))
        result.update(request_sha256=identity,context=count)
        if result.get('status')=='generated':
            try:validate_response(result.get('value'),pattern)
            except (ValueError,TypeError,KeyError,ArithmeticError) as error:
                result['status']='rejected_v39_contract';result['local_diagnostic']=str(error)[:240];result['local_errors']=diagnose_response(result.get('value'),pattern)
        return result


if __name__=='__main__':
    print(json.dumps({'version':VERSION,'status':'offline_only','external_calls':0,'credentials_loaded':False,'execution_authorized':False,'architecture_approved':False,'advance_13_3':False}))
