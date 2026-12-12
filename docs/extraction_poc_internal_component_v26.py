"""Source-bound compatibility with existing ENEL encoding; never a literal TE claim."""
import copy
import hashlib
import json
from pathlib import Path
from extraction_poc_component_contract_v25 import prepare as prepare_v25, resolve as resolve_v25, validate

READER='backend/app/Invoices/Readers/EnelInvoiceReader.php'
READER_SHA256='034dcc7fd0d1fff5e21259ef7173e87110b2566554af6dfc34656f89df839566'
RULE='v26.existing_enel_ufer_encoding'


def existing_rule(root):
    path=Path(root)/READER
    if hashlib.sha256(path.read_bytes()).hexdigest()!=READER_SHA256:
        raise ValueError('existing_enel_reader_changed_requires_review')
    entries=[]
    for index,line in enumerate(path.read_text().splitlines(),1):
        if "'item_type' => 'reactive_energy_excess'" in line:
            if "'tariff_component' => 'energy_te'" not in line or '(?:TE\\s+)?' not in line:
                raise ValueError('existing_ufer_encoding_not_confirmed')
            entries.append({'line':index,'definition':line.strip()})
    if len(entries)!=3:raise ValueError('existing_ufer_rule_scope_changed')
    return {'rule_id':RULE,'path':READER,'sha256':READER_SHA256,'definitions':entries,
            'basis':'Compatibility with the existing ENEL reader: UFER remains reactive_energy_excess while energy_te is its internal tariff_component; literal TE is optional.',
            'legal_or_regulatory_claim':False,'production_changed':False}


def resolve(row,source,root):
    result=resolve_v25(row,source)
    if result['status']!='unresolved' or result.get('reason')!='no_proven_domain_rule_for_ufer_component':
        return result
    # Limit this candidate to the frozen reviewed gen/dev sources, not arbitrary invoices.
    candidate=json.loads((Path(root)/'docs/phase-13.2-comparative-reference-candidate-v23.json').read_text())
    if not any(source==doc['source'] for doc in candidate['documents']):
        raise ValueError('internal_encoding_source_not_in_reviewed_scope')
    proof=existing_rule(root)
    return {'status':'resolved','component':'energy_te','rule_id':RULE,
            'attribution_kind':'existing_internal_encoding','source_literal_te_observed':False,
            'basis':proof['basis'],'evidence_ids':[row['evidence_id']],
            'implementation_evidence':{'path':READER,'sha256':READER_SHA256,'lines':[r['line'] for r in proof['definitions']]}}


def prepare(root):
    root=Path(root);contract,packet,previous=prepare_v25(root)
    proof=existing_rule(root)
    contract=copy.deepcopy(contract);packet=copy.deepcopy(packet)
    contract['version']='13.2-internal-component-contract-v26'
    contract['limitations']=['Offline diagnostic candidate, not provider-ready.',
                              'Model observes TE/TUSD literals; existing-reader encoding is assigned locally with provenance.',
                              'No inference, invoice admission, production integration or financial calculation.']
    packet['version']='13.2-internal-component-reference-candidate-v26'
    packet['rule_registry'][RULE]=proof['basis']
    packet['existing_reader_rule']=proof
    reports=[];changes=[]
    for doc in packet['documents']:
        rows=doc['expected_classification']
        validate({'status':'classified','rows':rows},doc['source'],contract)
        attributed=[resolve(row,doc['source'],root) for row in rows]
        old_rows=next(d for d in previous['documents'] if d['document']==doc['id'])
        for row,rule in zip(rows,attributed):
            changes.append({'document':doc['id'],'evidence_id':row['evidence_id'],
                            'observed_component':row['observed_component'],'domain_attribution':rule})
        reports.append({'document':doc['id'],'observation_score':old_rows['observation_score'],
                        'resolved_domain_components':sum(r['status']=='resolved' for r in attributed),
                        'unresolved_domain_components':sum(r['status']=='unresolved' for r in attributed),
                        'composition_ready':False,'invoice_admitted':False})
    return contract,packet,{'version':'13.2-internal-component-offline-v26','external_calls':0,
                           'credentials_loaded':False,'manual_oracle_fixture':True,
                           'existing_reader_rule':proof,'documents':reports,'changes':changes,
                           'ready':False,'architecture_approved':False,
                           'limitation':'Existing internal encoding is now documented; no claim that TE appears on UFER labels, no measured provider accuracy.'}
