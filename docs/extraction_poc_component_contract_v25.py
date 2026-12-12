"""Separate literal component observation from source-bound domain attribution offline."""
import copy
import json
import re
from pathlib import Path
from extraction_poc_comparative_v21 import verify_source
from extraction_poc_comparative_gate_v22 import schema_check

RULES = {
    'v25.active_label': 'RN-5: TE/TUSD explícitos no rótulo de consumo ativo.',
    'v25.demand_label': 'RN-5: categoria de demanda comprovada no quadro, com posto explícito ou contexto Verde.',
    'v25.dic_label': 'Rótulo DIC comprovado no quadro sintético; componente de encargo/crédito, sem cálculo.',
    'v25.dmcr_memory': 'RN-5/D18: DMCR comprovado na memória técnica, não faturável.'}
OBSERVATION_FIELDS = ['item_type','nature','slot','observed_component','component_evidence_ids']


def contracts(root):
    result=copy.deepcopy(json.loads((Path(root)/'docs/phase-13.2-comparative-contracts-v23.json').read_text()))
    result['version']='13.2-component-observation-contract-v25'
    schema=result['classification']['schema']['properties']['rows']['items']
    schema['properties'].pop('component')
    schema['properties']['observed_component']={'type':'string','enum':['TE','TUSD','not_explicit','unknown']}
    schema['properties']['component_evidence_ids']={'type':'array','items':{'type':'string'}}
    schema['required']=[k for k in schema['required'] if k!='component']+['observed_component','component_evidence_ids']
    result['classification']['instruction']='''Classifique somente target_ids nas linhas fornecidas. Retorne item_type/nature/slot e seus IDs, sem valores ou cálculos. observed_component é TE ou TUSD somente se o rótulo explicitar esse literal; cite a linha em component_evidence_ids. Use not_explicit e lista vazia se o rótulo foi lido e não explicita TE/TUSD; use unknown se não puder determinar, nunca como ausência comprovada. Para UFER sem TE/TUSD, não adivinhe componente pela tarifa, natureza ou posto. Não retorne componente de domínio, regra, gabarito ou dado financeiro. DMCR na memória é técnico. Preserve desconhecido e abstenção em conflitos. Cabeçalho Verde pode fundamentar posto único, sem inventar um posto no rótulo.'''
    result['limitations']=['Experimental offline contract; no provider capacity measurement.',
                            'Observation correctness is separate from domain-resolution and invoice admission.',
                            'Six UFER components remain unresolved for composition.']
    return result


def _source(source):
    verify_source(source)
    index={line['id']:line for line in source['lines']}
    def unique(literal):
        found=[line for line in source['lines'] if line['literal']==literal]
        if len(found)!=1:raise ValueError('source_context_not_unique')
        return found[0]
    begin=unique('QUADRO DE FATURAMENTO COMPLETO')['line_index']
    totals=[line for line in source['lines'] if line['literal'].startswith('TOTAL A PAGAR ')]
    if len(totals)!=1:raise ValueError('source_total_not_unique')
    end=totals[0]['line_index']
    memory=unique('MEMORIA DO MEDIDOR - LEITURA TECNICA, NAO FATURAVEL')['line_index']
    if not begin<end<memory:raise ValueError('source_section_order')
    return index,unique,begin,end,memory


def source_role(source, evidence_id):
    """Closed source guard for the four synthetic gen/dev fixtures; no value inference."""
    index,unique,begin,end,memory=_source(source)
    if evidence_id not in index:raise ValueError('unknown_evidence_id')
    line=index[evidence_id];label=line['literal'];pos=line['line_index'];context=[]
    component='not_explicit';rule=None;domain=None
    if label=='DMCR: 1,250 KW - MEDICAO TECNICA SEM COBRANCA':
        if pos<=memory:raise ValueError('dmcr_outside_memory')
        role=('technical_not_billable','not_applicable','not_applicable');rule='v25.dmcr_memory';domain='not_applicable'
    else:
        if not begin<pos<end:raise ValueError('label_outside_billing')
        active=re.fullmatch(r'CONSUMO ATIVO (PONTA|FORA DE PONTA) (TE|TUSD) KWH',label)
        reactive=re.fullmatch(r'UFER (PONTA INDU|FORA DE PONTA INDU|MADRUGADA CAP) KWH',label)
        demand=re.fullmatch(r'(DEMANDA|DEMANDA DE ULTRAPASSAGEM|UFDR)(?: (PONTA|FORA DE PONTA|UNICA))? KW',label)
        if active:
            slot,component=active.groups();role=('active_consumption','not_applicable','peak' if slot=='PONTA' else 'off_peak')
            rule='v25.active_label';domain={'TE':'energy_te','TUSD':'energy_tusd'}[component]
        elif reactive:
            post=reactive.group(1)
            role=('reactive_energy_excess','capacitive' if post=='MADRUGADA CAP' else 'inductive',
                  {'PONTA INDU':'peak','FORA DE PONTA INDU':'off_peak','MADRUGADA CAP':'late_night_weekend'}[post])
        elif demand or label=='DEMANDA LEI ESTADUAL 16.886/18':
            kind,post=demand.groups() if demand else ('IDLE',None)
            if post is None or post=='UNICA':
                header=unique('Modalidade tarifaria: Horaria Verde')
                if header['line_index']>=begin:raise ValueError('modality_context_outside_header')
                context=[header['id']];slot='unique'
            else:slot='peak' if post=='PONTA' else 'off_peak'
            role=({'DEMANDA':'measured_demand','DEMANDA DE ULTRAPASSAGEM':'demand_overrun','UFDR':'reactive_demand_excess','IDLE':'idle_demand'}[kind],'not_applicable',slot)
            rule='v25.demand_label';domain='demand'
        elif re.fullmatch(r'DIC \d{2}/20\d{2}',label):
            role=('other_charge','not_applicable','not_applicable');rule='v25.dic_label';domain='other'
        else:raise ValueError('unknown_source_label')
    return {'role':role,'observed_component':component,'component_evidence_ids':[evidence_id] if component in ['TE','TUSD'] else [],
            'rule_id':rule,'domain_component':domain,'context_evidence_ids':context}


def validate(value, source, contract):
    schema_check(value,contract['classification']['schema'])
    ids=[r['evidence_id'] for r in value['rows']]
    if len(ids)!=len(set(ids)):raise ValueError('duplicate_classification_id')
    if value['status']=='abstained' and ids:raise ValueError('abstention_with_output')
    if value['status']=='classified' and not ids:raise ValueError('empty_classification')
    for row in value['rows']:
        bound=source_role(source,row['evidence_id'])
        if (row['item_type'],row['nature'],row['slot'])!=bound['role']:
            raise ValueError('source_role_conflict')
        if row['observed_component']=='unknown':
            if row['component_evidence_ids']:raise ValueError('unknown_with_component_evidence')
        elif any(row[key]!=bound[key] for key in ['observed_component','component_evidence_ids']):
            raise ValueError('component_observation_conflict')
    return value


def resolve(row, source):
    """Local attribution is a separate output; never rewrite the observed/model row."""
    if set(row)!=set(['evidence_id']+OBSERVATION_FIELDS):raise ValueError('unexpected_observation_fields')
    bound=source_role(source,row['evidence_id'])
    if (row['item_type'],row['nature'],row['slot'])!=bound['role']:
        raise ValueError('source_role_conflict')
    if row['observed_component']=='unknown':
        return {'status':'unresolved','component':None,'rule_id':None,'reason':'reading_unknown'}
    if any(row[key]!=bound[key] for key in ['observed_component','component_evidence_ids']):
        raise ValueError('component_observation_conflict')
    if bound['rule_id'] is None:
        return {'status':'unresolved','component':None,'rule_id':None,'reason':'no_proven_domain_rule_for_ufer_component'}
    return {'status':'resolved','component':bound['domain_component'],'rule_id':bound['rule_id'],
            'basis':RULES[bound['rule_id']],'evidence_ids':[row['evidence_id']]+bound['context_evidence_ids']}


def score(expected, observed, valid=True):
    ids=[r['evidence_id'] for r in expected]
    if len(ids)!=len(set(ids)):raise ValueError('duplicate_reference_id')
    from collections import Counter
    counts=Counter(r['evidence_id'] for r in observed)
    actual={r['evidence_id']:r for r in observed if counts[r['evidence_id']]==1} if valid else {}
    correct=sum(key in actual and actual[key]['observed_component']!='unknown' and
                all(actual[key][field]==row[field] for field in OBSERVATION_FIELDS)
                for key,row in zip(ids,expected))
    return {'expected_targets':len(expected),'observed_targets':len(observed),'correct_joint_observation':correct,
            'missing_or_invalid':sum(key not in actual for key in ids),
            'extra_targets':sum(n for key,n in counts.items() if key not in ids),
            'duplicates':sum(n-1 for n in counts.values()),
            'all_observations_exact':bool(valid and len(expected)==len(observed)==correct)}


def prepare(root):
    root=Path(root);old=json.loads((root/'docs/phase-13.2-comparative-reference-candidate-v23.json').read_text())
    packet=copy.deepcopy(old);packet['version']='13.2-component-reference-candidate-v25'
    packet['rule_registry']=RULES;packet['ready']=False;changes=[];reports=[]
    contract=contracts(root)
    for doc in packet['documents']:
        original=copy.deepcopy(doc['expected_classification']);new=[]
        for previous in original:
            bound=source_role(doc['source'],previous['evidence_id'])
            if (previous['item_type'],previous['nature'],previous['slot'])!=bound['role']:raise ValueError('legacy_role_disagrees')
            row={key:value for key,value in previous.items() if key!='component'}
            row.update(observed_component=bound['observed_component'],component_evidence_ids=bound['component_evidence_ids'])
            new.append(row)
            changes.append({'document':doc['id'],'evidence_id':row['evidence_id'],'legacy_component':previous['component'],
                            'observed_component':row['observed_component'],'domain_attribution':resolve(row,doc['source'])})
        if len(new)!=len(original):raise ValueError('target_denominator_changed')
        doc['expected_classification']=new
        validate({'status':'classified','rows':new},doc['source'],contract)
        attributed=[resolve(row,doc['source']) for row in new]
        reports.append({'document':doc['id'],'observation_score':score(new,new),
                        'resolved_domain_components':sum(r['status']=='resolved' for r in attributed),
                        'unresolved_domain_components':sum(r['status']=='unresolved' for r in attributed),
                        'source_component_resolution_complete':all(r['status']=='resolved' for r in attributed),
                        'composition_ready':False,'invoice_admitted':False})
    rehearsal={'version':'13.2-component-offline-v25','external_calls':0,'credentials_loaded':False,
               'manual_oracle_fixture':True,'documents':reports,'changes':changes,
               'ready':False,'architecture_approved':False,
               'limitation':'Oracle reference checks offline guards only; it does not measure Gemini or approve the reference.'}
    return contract,packet,rehearsal
