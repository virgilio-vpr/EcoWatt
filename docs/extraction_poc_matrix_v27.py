"""Mock-only finite matrix with source-cell scoring, failure stops and private journal."""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import time
from extraction_poc_internal_component_v26 import prepare,resolve
from extraction_poc_component_contract_v25 import validate,score
from extraction_poc_comparative_review_v24 import cell_score
from extraction_poc_comparative_gate_v22 import schema_check,reserve
from extraction_poc_comparative_packet_v23 import classification_input,payload

LEDGER_SHA='ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58'
COLUMNS=['QTD','PRECO','VALOR','PIS/COFINS','BASE_ICMS','ALIQ_ICMS','ICMS','TARIFA']
SHORT=COLUMNS[2:7]

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def obj(properties):return {'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}

def reading_contract():
    string={'type':'string'}
    row=obj({'label':string,'page':{'type':'integer','minimum':1},'source_location':string,
             'columns':{'type':'array','items':{'type':'string','enum':COLUMNS}},
             'values':{'type':'array','items':string}})
    return {'instruction':'Transcreva somente o quadro de faturamento em rows, com rótulos portugueses e valores literais, coluna por coluna na ordem declarada. Preserve sinais, percentuais, zeros e casas. Não classifique nem calcule, não preencha quantidade/preço/tarifa nas linhas curtas. Informe total_paid_literal e dmcr_literal da memória separadamente. Declare página e localização observável sem inventar coordenadas. Se não puder ler, use abstained, rows vazia e os dois literais vazios.',
            'schema':obj({'status':{'type':'string','enum':['read','abstained']},'rows':{'type':'array','items':row},
                          'total_paid_literal':string,'dmcr_literal':string})}

def validate_reading(value,contract):
    schema_check(value,contract['schema'])
    if len(value['rows'])>64:raise ValueError('reading_row_limit')
    if value['status']=='abstained':
        if value['rows'] or value['total_paid_literal'] or value['dmcr_literal']:raise ValueError('abstention_with_output')
        return value
    if not value['rows'] or not value['total_paid_literal'] or not value['dmcr_literal']:raise ValueError('incomplete_reading')
    labels=[row['label'] for row in value['rows']]
    if len(labels)!=len(set(labels)):raise ValueError('duplicate_reading_label')
    for row in value['rows']:
        if row['page']!=1 or not row['source_location'].strip():raise ValueError('reading_location_missing')
        if row['columns'] not in [COLUMNS,SHORT] or len(row['values'])!=len(row['columns']):raise ValueError('reading_columns_conflict')
        if not row['label'].strip() or any(not v.strip() for v in row['values']):raise ValueError('reading_literal_missing')
    return value

def cells(document,rows):
    return [{'id':f'{document}:billing:{i:02}:{column}','literal':literal}
            for i,row in enumerate(rows,1) for column,literal in zip(row['columns'],row['values'])]

def oracle_reading(visual):
    return {'status':'read','rows':[{'label':row['label'],'page':1,'source_location':'synthetic visual billing row '+str(row['visual_row']),
                                  'columns':list(COLUMNS if len(row['literal_values'])==8 else SHORT),'values':copy.deepcopy(row['literal_values'])} for row in visual['rows']],
            'total_paid_literal':visual['total_paid_literal'],'dmcr_literal':visual['dmcr_literal']}

def reading_score(document,visual,value):
    expected=oracle_reading(visual);result=cell_score(cells(document,expected['rows']),cells(document,value['rows']))
    labels=[row['label'] for row in value['rows']]==[row['label'] for row in expected['rows']]
    total=value['total_paid_literal']==expected['total_paid_literal'];dmcr=value['dmcr_literal']==expected['dmcr_literal']
    return {'cells':result,'label_order_exact':labels,'total_literal_exact':total,'dmcr_literal_exact':dmcr,
            'all_exact':value['status']=='read' and result['all_exact'] and labels and total and dmcr,
            'source_location_visually_verified':False}

class Oracle:
    is_mock=True
    def __init__(self,root,fault=None):
        self.root=Path(root);self.fault=fault;self.calls=[]
        self.contract,self.reference,_=prepare(root)
        self.docs={d['id']:d for d in self.reference['documents']}
        self.visual={d['id']:d for d in json.loads((self.root/'docs/phase-13.2-comparative-visual-transcription-v24.json').read_text())['documents']}
    def __call__(self,operation,cell,request):
        self.calls.append((operation,cell.get('id')))
        if operation=='metadata':reply={'http_status':200,'available':True}
        elif operation=='count':reply={'http_status':200,'input_tokens':100}
        else:
            doc=self.docs[cell['document']]
            value=oracle_reading(self.visual[doc['id']]) if cell['task']=='reading' else {'status':'classified','rows':copy.deepcopy(doc['expected_classification'])}
            reply={'http_status':200,'finish_reason':'STOP','value':value,
                   'usage':{'input_tokens':100,'output_tokens':100,'thinking_tokens':0}}
        if self.fault:return self.fault(operation,cell,request,reply)
        return reply

def run(root,assets,journal,transport):
    if getattr(transport,'is_mock',False) is not True:raise ValueError('only_mock_transport_allowed_before_finite_authorization')
    root=Path(root);assets=Path(assets);journal=Path(journal)
    book=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    before=hashlib.sha256(book.read_bytes()).hexdigest()
    if before!=LEDGER_SHA:raise ValueError('ledger_baseline_changed')
    contract,reference,_=prepare(root);contract['reading']=reading_contract()
    visual={d['id']:d for d in json.loads((root/'docs/phase-13.2-comparative-visual-transcription-v24.json').read_text())['documents']}
    sources={d['document']['id']:d for d in json.loads((root/'docs/phase-13.2-comparative-sources-v21.json').read_text())['documents']}
    matrix=[]
    for i,doc in enumerate(reference['documents']):
        for arm in (['A','B','C','D'] if i%2==0 else ['B','A','D','C']):
            task='reading' if arm in ['A','B'] else 'classification'
            matrix.append({'id':doc['id']+':'+arm,'document':doc['id'],'arm':arm,'task':task,'thinking':'HIGH' if arm=='D' else 'MINIMAL'})
    docs={d['id']:d for d in reference['documents']};records=[];outcomes=[];stop=None;chain='0'*64;calls=0;finished=False
    # Exclusive create: failure/completion consumes this local simulation journal; no resume.
    with open(journal,'x',opener=lambda path,flags: os.open(path,flags,0o600)) as stream:
        def event(kind,**fields):
            nonlocal chain
            record={'event':kind,'previous_sha256':chain,**fields};chain=digest(record)
            stream.write(json.dumps({**record,'sha256':chain},ensure_ascii=False)+'\n');stream.flush()
        def call(operation,cell,request):
            nonlocal calls
            if calls>=33:raise ValueError('finite_call_limit')
            calls+=1;identity=digest(request);event('call_started',number=calls,operation=operation,cell=cell.get('id'),request_sha256=identity)
            started=time.monotonic_ns();reply=transport(operation,cell,request)
            if digest(request)!=identity:raise ValueError('request_mutated_during_transport')
            record={'number':calls,'operation':operation,'cell':cell.get('id'),'wall_ms':(time.monotonic_ns()-started)//1000000,'reply':copy.deepcopy(reply)}
            records.append(record);event('call_finished',**record)
            if reply.get('http_status')!=200:raise ValueError('provider_http_failure_no_retry')
            return reply
        event('run_started',mock_only=True,ledger_sha256=before)
        try:
            if call('metadata',{},{}).get('available') is not True:raise ValueError('model_unavailable')
            for cell in matrix:
                doc=docs[cell['document']]
                if cell['arm']=='A':
                    path=assets/(doc['id']+'.pdf');data=path.read_bytes()
                    if hashlib.sha256(data).hexdigest()!=doc['asset_sha256']:raise ValueError('pdf_changed')
                    part={'inlineData':{'mimeType':'application/pdf','data':base64.b64encode(data).decode()}}
                elif cell['arm']=='B':
                    raw=sources[doc['id']]['sources'];source=raw[0] if raw[0]['text'].strip() else raw[1]
                    from extraction_poc_comparative_v21 import verify_source
                    verify_source(source);part={'text':source['text']}
                else:part=classification_input(doc)
                request=payload(part,cell['task'],cell['thinking'],contract)
                count=call('count',cell,request)
                n=count.get('input_tokens')
                if type(n) is not int or not 0<n<=12000:raise ValueError('input_tokens_outside_bound')
                reply=call('generate',cell,request)
                if reply.get('finish_reason')!='STOP':raise ValueError('completion_truncated_or_failed')
                usage=reply.get('usage',{})
                for key in ['input_tokens','output_tokens','thinking_tokens']:
                    if type(usage.get(key)) is not int or usage[key]<0:raise ValueError('usage_missing_or_invalid')
                if usage['input_tokens']>12000 or usage['output_tokens']+usage['thinking_tokens']>4000:raise ValueError('usage_token_limit')
                value=reply['value']
                if cell['task']=='reading':
                    validate_reading(value,contract['reading']);scored=reading_score(doc['id'],visual[doc['id']],value)
                else:
                    schema_check(value,contract['classification']['schema'])
                    try:
                        validate(value,doc['source'],contract)
                        scored=score(doc['expected_classification'],value['rows'])
                        scored['domain_resolved']=sum(resolve(row,doc['source'],root)['status']=='resolved' for row in value['rows'])
                    except ValueError as error:
                        if str(error) not in ['source_role_conflict','component_observation_conflict','unknown_evidence_id','duplicate_classification_id']:
                            raise
                        scored=score(doc['expected_classification'],value['rows'],valid=False)
                        scored.update(domain_resolved=0,rejection_reason=str(error))
                outcomes.append({'cell':cell, 'score':scored,'usage':usage,'invoice_admitted':False})
                event('cell_scored',cell=cell['id'],score=scored)
                exact=scored['all_exact'] if cell['task']=='reading' else scored['all_observations_exact']
                if not exact:event('content_rejected',cell=cell['id'],invoice_admitted=False)
            finished=True
        except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
            stop=str(error);event('run_stopped',reason=stop)
        finally:
            after=hashlib.sha256(book.read_bytes()).hexdigest()
            if after!=before:raise ValueError('real_ledger_changed')
            event('run_consumed',completed=finished and stop is None,requests=calls)
    return {'version':'13.2-mock-matrix-v27','status':'stopped' if stop else ('completed' if all(o['score'].get('all_exact',o['score'].get('all_observations_exact',False)) for o in outcomes) else 'completed_with_rejections'),'stop_reason':stop,
            'mock_requests':calls,'scored_cells':len(outcomes),'completed_cells':sum(bool(o['score'].get('all_exact',o['score'].get('all_observations_exact',False))) for o in outcomes),'outcomes':outcomes,'attempts':records,
            'ledger_sha256_before':before,'ledger_sha256_after':after,'journal_final_sha256':chain,
            'budget':reserve(),'external_calls':0,'credentials_loaded':False,'ready':False,
            'location_provenance_verified':False,'provider_accuracy_measured':False,
            'limitations':['Oracle fixtures simulate replies; this is not PDF/OCR/model accuracy.',
                           'Reading scope is billing cells/labels, total and DMCR, not the entire invoice.',
                           'Locations are declared but not geometrically verified; no financial admission or architecture approval.']}
