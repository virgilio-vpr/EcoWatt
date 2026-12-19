#!/usr/bin/env python3
"""Explain positional calibration diagnostics without changing measured extraction results."""

import argparse
import copy
import json
from pathlib import Path

from extraction_poc_compare import Bridge, field_map
from extraction_poc_runtime import strict_json


def normalized_snapshot(snapshot,invoice):
    """Replace only item-array indices by unique semantic identities; never change factors."""
    result=copy.deepcopy(snapshot)
    items=invoice['items']
    for month,values in result.get('k_values',{}).items():
        factors=values.get('item_factors',{})
        factors=enumerate(factors) if isinstance(factors,list) else factors.items()
        identified={}
        for index,value in factors:
            position=int(index)
            if position<0 or position>=len(items):raise ValueError('calibration_item_index_out_of_bounds')
            item=items[position]
            identity='/'.join(item[key] for key in ['item_type','tariff_component','time_slot','reactive_nature'])
            if identity in identified:raise ValueError('ambiguous_calibration_item_identity')
            identified[identity]=value
        values['item_factors']=identified
    return result


def diagnose(root,runtime):
    root,runtime=Path(root),Path(runtime)
    refs=strict_json((root/'docs/phase-13.2-synthetic-reference-v2.json').read_text())
    rows=strict_json((runtime/'results.json').read_text())
    bridge=Bridge(root)
    documents=[]
    for row in rows:
        if row['arm']!='current' or row['split']!='evaluation' or not row['scoring']['accepted']:continue
        reference=refs[row['document_id']]['invoice']
        observed=row['result']['invoice']
        if field_map(reference)!=field_map(observed):raise ValueError('input_fields_differ_no_metadata_normalization_allowed')
        calculated=bridge.call('financial',invoice=observed,reference=reference)
        if calculated.get('status')!='calculated':raise ValueError('offline_financial_diagnostic_failed')
        raw=sorted(key for key in set(calculated['reference'])|set(calculated['observed']) if calculated['reference'].get(key)!=calculated['observed'].get(key))
        left=normalized_snapshot(calculated['reference'],reference)
        right=normalized_snapshot(calculated['observed'],observed)
        after=sorted(key for key in set(left)|set(right) if left.get(key)!=right.get(key))
        documents.append({'id':row['document_id'],'inputs_exact':True,
                          'frozen_snapshot_mismatches':row['financial'].get('mismatched_fields',[]),
                          'diagnostic_raw_mismatches':raw,'after_position_identity_mismatches':after,
                          'all_outputs_equal_after_position_identity':not after,
                          'reference_k_values':calculated['reference'].get('k_values'),
                          'observed_k_values':calculated['observed'].get('k_values'),
                          'reference_k_values_by_identity':left.get('k_values'),
                          'observed_k_values_by_identity':right.get('k_values')})
    return {'status':'post_measurement_financial_metadata_diagnostic','external_calls':0,'comparative_reextractions':0,
            'frozen_results_changed':False,'financial_engine_changed':False,
            'documents':documents,'accepted_evaluations_diagnosed':len(documents),
            'raw_snapshots_equal':sum(not row['diagnostic_raw_mismatches'] for row in documents),
            'equal_after_position_identity':sum(row['all_outputs_equal_after_position_identity'] for row in documents),
            'scope':'Only k_values.item_factors positional keys remapped to unique input-item identities. All values, factors, warnings and other outputs compared unchanged.',
            'not_a_new_extraction_or_latency_measurement':True}


def main():
    parser=argparse.ArgumentParser(description='Diagnóstico financeiro local dos dados já extraídos; sem API ou nova leitura.')
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=diagnose(Path(__file__).resolve().parent.parent,args.runtime)
    with args.output.open('x') as stream:stream.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({key:result[key] for key in ['status','accepted_evaluations_diagnosed','raw_snapshots_equal','equal_after_position_identity','external_calls']}))


if __name__=='__main__':main()
