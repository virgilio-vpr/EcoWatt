"""Bounded provider request and ledger bridge; construction needs separate execution approval."""
import copy
import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from extraction_poc_runtime import NoRedirect,strict_json
from gemini_synthetic_probe import read_key
from extraction_poc_finite_ledger_v29 import execution_gate

MODEL='gemini-3.5-flash-lite'


def wire_request(operation,payload):
    endpoint='https://generativelanguage.googleapis.com/v1beta/models/'+MODEL
    if operation=='metadata':return 'GET',endpoint,None
    if operation=='count':return 'POST',endpoint+':countTokens',{'generateContentRequest':{'model':'models/'+MODEL,**copy.deepcopy(payload)}}
    if operation=='generate':return 'POST',endpoint+':generateContent',copy.deepcopy(payload)
    raise ValueError('unknown_provider_operation')


def usage_bound(usage):
    prompt=usage.get('promptTokenCount');output=usage.get('candidatesTokenCount');thought=usage.get('thoughtsTokenCount');total=usage.get('totalTokenCount')
    if usage.get('toolUsePromptTokenCount',0)!=0:raise ValueError('unexpected_tool_usage')
    valid=lambda n:type(n) is int and n>=0
    if thought is not None and not valid(thought):raise ValueError('invalid_thought_usage')
    if total is not None and not valid(total):raise ValueError('invalid_total_usage')
    bound=None;basis='insufficient_metadata'
    if valid(prompt) and valid(output):
        if valid(thought):bound=output+thought;basis='reported_candidate_and_thought_tokens'
        if valid(total):
            residual=total-prompt
            if residual<output or (bound is not None and residual<bound):raise ValueError('inconsistent_usage_total')
            bound=residual;basis='reported_total_minus_prompt_upper_bound'
    return {'input_tokens':prompt,'output_tokens':output,'thinking_tokens':thought,
            'output_including_thinking_bound':bound,'accounting_basis':basis}


def normalized_reply(operation,value):
    if operation=='metadata':
        methods=value.get('supportedGenerationMethods',[])
        return {'http_status':200,'available':value.get('name')=='models/'+MODEL and all(m in methods for m in ['generateContent','countTokens']) and type(value.get('inputTokenLimit')) is int and value['inputTokenLimit']>=12000 and type(value.get('outputTokenLimit')) is int and value['outputTokenLimit']>=4000,
                'model_metadata':value}
    if operation=='count':return {'http_status':200,'input_tokens':value.get('totalTokens'),'provider_response':value}
    candidates=value.get('candidates',[])
    if len(candidates)!=1:raise ValueError('provider_candidate_count')
    candidate=candidates[0];parts=candidate.get('content',{}).get('parts',[])
    if any(p.get('thought') is True for p in parts):raise ValueError('unexpected_thought_content')
    text=''.join(p['text'] for p in parts if 'text' in p)
    usage=value.get('usageMetadata',{})
    return {'http_status':200,'finish_reason':candidate.get('finishReason'),'value':strict_json(text),
            'usage':usage_bound(usage),
            'model_version':value.get('modelVersion'),'provider_response':value}


class RestProvider:
    def __init__(self,root,plan,env_file,opener=None,fixture_key=None,interval=6):
        # No credentials before finite authorization. Fixture keys are accepted only with an injected opener.
        if fixture_key is None:
            execution_gate(root,plan);self.key=read_key(Path(env_file))
        elif opener is None:raise ValueError('fixture_key_requires_injected_transport')
        else:self.key=fixture_key
        self.open=opener or urllib.request.build_opener(NoRedirect).open
        self.interval=interval;self.previous=0;self.deadline=None;self.model_version=None
    def __call__(self,operation,cell,payload):
        if self.deadline is None:self.deadline=time.monotonic()+90
        wait=max(0,self.interval-(time.monotonic()-self.previous))
        if time.monotonic()+wait>=self.deadline:raise TimeoutError('document_deadline_before_send')
        if wait:time.sleep(wait)
        method,url,body=wire_request(operation,payload)
        request=urllib.request.Request(url,data=json.dumps(body).encode() if body is not None else None,
                                       headers={'x-goog-api-key':self.key,'Content-Type':'application/json'},method=method)
        self.previous=time.monotonic();started=time.monotonic_ns()
        try:
            with self.open(request,timeout=min(25,max(0.01,self.deadline-time.monotonic()))) as response:
                data=response.read(2*1024*1024+1);status=response.status
            if len(data)>2*1024*1024:raise ValueError('provider_response_size_limit')
            if self.key and self.key.encode() in data:raise ValueError('provider_echoed_credential')
            try:value=strict_json(data)
            except (ValueError,RecursionError):
                return {'http_status':status,'normalization_error':'provider_outer_json_invalid',
                        'provider_body_utf8':data.decode(errors='replace'),'provider_body_sha256':hashlib.sha256(data).hexdigest()}
            try:
                result=normalized_reply(operation,value) if status==200 else {'http_status':status,'provider_response':value}
            except (ValueError,KeyError,TypeError) as error:
                result={'http_status':status,'normalization_error':str(error),'provider_response':value}
            if operation=='generate' and status==200 and not result.get('normalization_error'):
                version=result.get('model_version')
                if not isinstance(version,str) or not version:result['normalization_error']='provider_model_version_missing'
                elif self.model_version is None:self.model_version=version
                elif self.model_version!=version:result['normalization_error']='provider_model_version_changed'
            result['provider_http_ms']=(time.monotonic_ns()-started)//1000000
            return result
        except urllib.error.HTTPError as error:
            # Never print credentials or retry; status and bounded safe error are enough to stop.
            try:raw=error.read(2000).decode(errors='replace')
            finally:error.close()
            return {'http_status':error.code,'error_message':raw.replace(self.key,'[redacted]') if self.key else raw}


class ProtectedTransport:
    def __init__(self,ledger,provider):self.ledger=ledger;self.provider=provider;self.cell=None
    def __call__(self,operation,cell,request):
        key='metadata' if operation=='metadata' else cell['id']+':'+('count' if operation=='count' else 'generate')
        method='models.get' if operation=='metadata' else 'countTokens' if operation=='count' else 'generateContent'
        identifier=self.ledger.reserve(key,method)
        if hasattr(self.provider,'deadline') and self.cell!=cell.get('id'):
            self.provider.deadline=time.monotonic()+90;self.cell=cell.get('id')
        try:
            reply=self.provider(operation,cell,request)
        except BaseException as error:
            self.ledger.finish(identifier,{'success':False,'operation':operation,'error_type':type(error).__name__})
            raise
        self.ledger.finish(identifier,{'success':reply.get('http_status')==200,'operation':operation,'cell':cell.get('id'),'reply':reply})
        return reply
