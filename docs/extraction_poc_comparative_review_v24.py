"""Bind a separate visual transcription to candidate cells without repairing either source."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from extraction_poc_comparative_v21 import verify_source


def review(candidate, visual):
    expected={d['id']:d for d in candidate['documents']}
    if len(expected)!=4 or len(visual['documents'])!=4 or {d['id'] for d in visual['documents']}!=set(expected):
        raise ValueError('review_scope_changed')
    if len({d['id'] for d in visual['documents']})!=4:
        raise ValueError('duplicate_review_document')
    documents=[];unresolved=[]
    regular=visual['regular_columns'];short=visual['short_columns']
    if regular!=['QTD','PRECO','VALOR','PIS/COFINS','BASE_ICMS','ALIQ_ICMS','ICMS','TARIFA'] or short!=['VALOR','PIS/COFINS','BASE_ICMS','ALIQ_ICMS','ICMS']:
        raise ValueError('visual_column_order_changed')
    for transcribed in visual['documents']:
        doc=expected[transcribed['id']];source=doc['source'];verify_source(source);lines=source['lines']
        if doc['asset_sha256']!=transcribed['asset_sha256'] or transcribed['page']!=1:
            raise ValueError('review_asset_or_page_changed')
        literals=[line['literal'] for line in lines]
        if transcribed['observed_page_lines'] != literals:
            raise ValueError('visual_page_transcription_disagrees')
        def unique(text):
            positions=[i for i,line in enumerate(literals) if line==text]
            if len(positions)!=1:raise ValueError('visual_anchor_not_unique:'+text)
            return positions[0]
        start=unique('QUADRO DE FATURAMENTO COMPLETO')
        columns=unique('COLUNAS REGULARES: '+' '.join(regular))
        unique('LINHAS SEM QTD/PRECO: '+' '.join(short))
        end=unique('TOTAL A PAGAR '+transcribed['total_paid_literal'])
        memory=unique('MEMORIA DO MEDIDOR - LEITURA TECNICA, NAO FATURAVEL')
        dmcr=unique(transcribed['dmcr_literal'])
        if not start<columns<end<memory<dmcr:raise ValueError('visual_section_order')
        header=transcribed['header_literals']
        for label,key in [('Mes/Ano: ','month'),('Unidade Consumidora: ','consumer_unit'),('Subgrupo: ','subgroup'),('Modalidade tarifaria: Horaria ','modality')]:
            if unique(label+header[key])>=start:raise ValueError('header_outside_header')
        targets=doc['expected_classification']
        if len({r['evidence_id'] for r in targets})!=len(targets):raise ValueError('duplicate_target')
        target_ids={r['evidence_id'] for r in targets}
        bound=[];seen=[]
        for position,row in enumerate(transcribed['rows'],1):
            if row['visual_row']!=position:raise ValueError('visual_row_order')
            label=unique(row['label'])
            if not columns<label<label+1<end:raise ValueError('billing_row_outside_table')
            if label in seen or (seen and label<=seen[-1]):raise ValueError('billing_duplicate_or_order')
            seen.append(label)
            if lines[label]['id'] not in target_ids:raise ValueError('billing_target_missing')
            values=literals[label+1].split()
            if values!=row['literal_values']:raise ValueError('visual_cells_disagree:'+row['label'])
            if len(values) not in [5,8]:raise ValueError('visual_column_count')
            names=regular if len(values)==8 else short
            for name,value in zip(names,values):
                bound.append({'id':f"{doc['id']}:billing:{position:02}:{name}",
                              'visual_row':position,'label':row['label'],'column':name,'literal':value,
                              'label_evidence':lines[label]['id'],'values_evidence':lines[label+1]['id']})
        actual_target_ids={lines[i]['id'] for i in seen}|{lines[dmcr]['id']}
        if actual_target_ids!=target_ids:raise ValueError('unreviewed_semantic_target')
        for target in targets:
            line=next(line for line in lines if line['id']==target['evidence_id'])
            if target['item_type']=='reactive_energy_excess' and target['component']=='energy_te' and ' TE ' not in ' '+line['literal']+' ':
                unresolved.append({'document':doc['id'],'evidence_id':target['evidence_id'],
                                   'field':'component','candidate_value':'energy_te','source_label':line['literal'],
                                   'finding':'TE is a generator/domain convention, not explicit in this source label.'})
        documents.append({'id':doc['id'],'asset_sha256':doc['asset_sha256'],
                          'visual_lines_checked':len(literals),'visual_rows':len(seen),'literal_cells_checked':len(bound),
                          'cells':bound,'short_rows_have_unobserved_quantity_price_tariff':sum(len(r['literal_values'])==5 for r in transcribed['rows']),
                          'semantic_targets_bound':len(targets)})
    return {'version':'13.2-comparative-review-v24','reviewed_by':'agent','human_reviewed':False,
            'independent_reviewer':False,'approved_for_measurement':False,'external_calls':0,
            'documents':documents,'rows_checked':sum(d['visual_rows'] for d in documents),
            'literal_cells_checked':sum(d['literal_cells_checked'] for d in documents),
            'literal_page_lines_checked':sum(d['visual_lines_checked'] for d in documents),
            'unresolved_semantic_expectations':unresolved,
            'verdict':'literal_billing_cells_match_candidate_but_semantic_reference_requires_revision',
            'limitations':['No financial computation/admission.',
                           'Header numbers, meter-memory numbers and contract values are outside the 302 billing-cell denominator.',
                           'No independent human certificate or geometry bounding boxes.',
                           'Other implicit domain mappings still require documented rule provenance.']}


def cell_score(expected, observed):
    """Match fixed cell IDs and literal values; missing/extra/duplicates are never repaired."""
    ids=[c['id'] for c in expected]
    if len(set(ids))!=len(ids):raise ValueError('duplicate_reference_cell')
    counts=Counter(c['id'] for c in observed)
    actual={c['id']:c['literal'] for c in observed if counts[c['id']]==1}
    correct=sum(c['id'] in actual and actual[c['id']]==c['literal'] for c in expected)
    return {'expected':len(expected),'observed':len(observed),'correct':correct,
            'missing':sum(key not in counts for key in ids),
            'extra':sum(n for key,n in counts.items() if key not in ids),
            'duplicates':sum(n-1 for n in counts.values()),
            'all_exact':len(expected)==len(observed)==correct}


def run(root,visual_path):
    root=Path(root);visual_path=Path(visual_path)
    candidate_path=root/'docs/phase-13.2-comparative-reference-candidate-v23.json'
    result=review(json.loads(candidate_path.read_text()),json.loads(visual_path.read_text()))
    result['inputs_sha256']={str(p.name):hashlib.sha256(p.read_bytes()).hexdigest() for p in [candidate_path,visual_path]}
    return result
