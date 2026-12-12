"""Build reviewable synthetic references and rehearse a finite matrix without network."""
import copy
import hashlib
import json
from pathlib import Path
from extraction_poc_final_corpus_v11 import cases
from extraction_poc_comparative_v21 import source_record
from extraction_poc_comparative_gate_v22 import validate_reading, validate_classification, semantic_score, reserve


def reading_score(expected, observed, valid=True):
    """Literal line order and whitespace-separated tokens; no numeric repair."""
    correct_lines = 0
    correct_cells = 0
    for i, text in enumerate(expected):
        found = observed[i] if valid and i < len(observed) else None
        correct_lines += found == text
        if found is not None:
            correct_cells += sum(a == b for a,b in zip(text.split(), found.split()))
    return {'expected_lines': len(expected), 'observed_lines': len(observed),
            'correct_lines': correct_lines, 'expected_cells': sum(len(t.split()) for t in expected),
            'correct_cells': correct_cells, 'missing_lines': max(0,len(expected)-len(observed)),
            'extra_lines': max(0,len(observed)-len(expected)),
            'all_exact': bool(valid and expected == observed),
            'cell_definition': 'whitespace-separated token at fixed expected line/token index; not visual table cell'}


def reference_packet(root):
    root = Path(root)
    plan = json.loads((root/'docs/phase-13.2-scaled-pilot-proposal-v20.json').read_text())
    selected = {d['id']:d for d in plan['diagnostic']['documents']}
    candidates = {c['id']:c for c in cases() if c['id'] in selected}
    documents=[]
    for key, meta in selected.items():
        c = candidates[key]
        if c['split'] not in ['generation','development']:
            raise ValueError('non_development_reference')
        text='\n'.join(c['lines'])
        if hashlib.sha256(text.encode()).hexdigest() != meta['text_sha256']:
            raise ValueError('generator_text_changed')
        source=source_record(text,meta['asset_sha256'],'reference')
        rows=[]
        for row in c['reference']['items']:
            if row['item_type'] in ['contracted_demand','metered_demand']:
                continue
            # Exact synthetic label+unit anchor, never a best-match to a model answer.
            label=row['source_label']+('' if row['quantity'] is None else ' '+row['unit'].upper())
            matches=[line for line in source['lines'] if line['literal']==label]
            if len(matches)!=1:
                raise ValueError('reference_label_not_unique')
            rows.append({'evidence_id':matches[0]['id'],'item_type':row['item_type'],
                         'nature':row['reactive_nature'],'slot':row['time_slot'],
                         'component':row['tariff_component']})
        dmcr=[line for line in source['lines'] if line['literal'].startswith('DMCR:')]
        if len(dmcr)!=1:raise ValueError('technical_sentinel_missing')
        rows.append({'evidence_id':dmcr[0]['id'],'item_type':'technical_not_billable',
                     'nature':'not_applicable','slot':'not_applicable','component':'not_applicable'})
        documents.append({'id':key,'asset_sha256':meta['asset_sha256'],'source':source,
                          'target_ids':[row['evidence_id'] for row in rows],
                          'expected_classification':rows,
                          'denominators':{'reading_lines':len(c['lines']),
                                          'reading_token_cells':sum(len(t.split()) for t in c['lines']),
                                          'classification_targets':len(rows)}})
    return {'version':'13.2-comparative-reference-candidate-v23','reference_origin':'existing_synthetic_generator',
            'independent':False,'human_reviewed':False,'approved_for_measurement':False,'documents':documents}


def contracts(root):
    result=copy.deepcopy(json.loads((Path(root)/'docs/phase-13.2-comparative-contracts-v21.json').read_text()))
    result['version']='13.2-comparative-task-contracts-v23'
    enum=result['classification']['schema']['properties']['rows']['items']['properties']['component']['enum']
    enum.append('other')
    result['classification']['instruction']+=' Classifique somente target_ids; demais linhas são contexto. Inclua o sentinela DMCR da memória como técnico. Não retorne o gabarito nem números. A categoria other de componente cobre encargos/créditos conhecidos, sem inferir natureza/posto ausentes.'
    return result


def classification_input(document):
    # Keep labels and target IDs; never transmit expected categories or financial reference.
    return {'text': json.dumps({'text': document['source']['text'], 'target_ids': document['target_ids']}, ensure_ascii=False)}


def payload(part, task, level, contract):
    if task not in ['reading','classification'] or level not in ['MINIMAL','HIGH']:
        raise ValueError('unplanned_cell')
    return {'contents':[{'role':'user','parts':[{'text':contract[task]['instruction']},copy.deepcopy(part)]}],
            'generationConfig':{'thinkingConfig':{'thinkingLevel':level},'maxOutputTokens':4000,
                                'responseMimeType':'application/json','responseJsonSchema':contract[task]['schema']}}


def rehearse(packet, contract):
    results=[]
    for i,doc in enumerate(packet['documents']):
        order=['A','B','C','D'] if i%2==0 else ['B','A','D','C']
        for cell in order:
            task='reading' if cell in ['A','B'] else 'classification'
            level='HIGH' if cell=='D' else 'MINIMAL'
            if task=='reading':
                response={'status':'read','lines':[{'id':line['id'],'page':1,'literal':line['literal'],
                           'source_location':'synthetic fixture line '+str(line['line_index'])} for line in doc['source']['lines']]}
                validate_reading(response,contract[task]['schema'])
                score=reading_score(doc['source']['text'].splitlines(),[line['literal'] for line in response['lines']])
            else:
                response={'status':'classified','rows':copy.deepcopy(doc['expected_classification'])}
                validate_classification(response,doc['source'],contract[task]['schema'])
                score=semantic_score(doc['expected_classification'],response['rows'])
            results.append({'document':doc['id'],'cell':cell,'task':task,'thinking':level,
                            'score':score,'input_tokens':None,'output_tokens':None,'thinking_tokens':None,
                            'provider_latency_ms':None,'source':'oracle_fixture_not_provider'})
    return {'version':'13.2-comparative-rehearsal-v23','external_calls':0,'credentials_loaded':False,
            'simulated_cells':len(results),'results':results,'budget':reserve(),
            'provider_accuracy_measured':False,'ready':False,
            'limitation':'Oracle fixtures verify validation/scoring/order only; no PDF/text or model comparison occurred.'}
