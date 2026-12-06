"""Compact provider guidance; identical strict local contract and token envelopes."""

import copy
from extraction_poc_local_v4 import INSTRUCTION,PATTERN_INSTRUCTION
from extraction_poc_correction_v3 import response_schema
from extraction_poc_corpus import canonical,sha
from extraction_poc_runtime import MAX_INPUT,MAX_OUTPUT,StopRun
from extraction_poc_pilot_live_v2 import PilotGemini as NoRetryGemini

VERSION='13.2-compact-request-v11'


def compact(value):
    if isinstance(value,list):return [compact(child) for child in value]
    if not isinstance(value,dict):return value
    return {key:compact(child) for key,child in value.items() if key!='description'}


def request_payload(part,document_tokens,with_pattern=False):
    if type(document_tokens) is not int or document_tokens<0:raise ValueError('invalid_document_token_count')
    instruction=PATTERN_INSTRUCTION if with_pattern else INSTRUCTION
    instruction+='\nUFDR/DUR sem natureza explicita: not_applicable; nunca invente INDU/CAP ausente no rotulo.\n'
    schema=compact(response_schema(with_pattern))
    upper=document_tokens+len(instruction.encode())+len(canonical(schema))+2048
    if upper>MAX_INPUT:raise ValueError('candidate_input_reservation_exceeded')
    return {'contents':[{'role':'user','parts':[{'text':instruction},copy.deepcopy(part)]}],
            'generationConfig':{'temperature':0,'candidateCount':1,'maxOutputTokens':MAX_OUTPUT,
                                'responseMimeType':'application/json','responseJsonSchema':schema}},upper


class FinalGemini(NoRetryGemini):
    def generate_candidate(self,case,part,pattern,arm,purpose):
        count=self.call('context:'+case['asset_sha256'],'shared_context','countTokens',{'contents':[{'parts':[part]}]})
        if count.get('status')!='counted':raise StopRun('final_provider_count_failed')
        try:payload,upper=request_payload(part,count['document_tokens'],pattern)
        except ValueError:raise StopRun('final_candidate_input_reservation_exceeded')
        identity=sha(canonical(payload));response=self.call(purpose+':'+identity,arm,'generateContent',payload)
        return {**response,'request_sha256':identity,'input_upper_bound':upper,'request_version':VERSION,
                'context':{key:count[key] for key in ['document_tokens','duration_ms']}}
