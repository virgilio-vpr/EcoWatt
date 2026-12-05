"""Independent decimal generation/development fixtures; never read observed evaluation."""

from decimal import Decimal
from pathlib import Path

from extraction_poc_corpus import item, decimal, document_lines, asset, sha, canonical
from extraction_poc_offline_v2 import manual_pattern_v2
from extraction_poc_patterns import validate_pattern

VERSION = '13.2-independent-optional-fixtures-v9'
ABSENCES = ['SEM OCORRENCIA FATURADA DE UFER NESTE MES',
            'SEM OCORRENCIA FATURADA DE UFDR NESTE MES',
            'SEM OCORRENCIA FATURADA DE ULTRAPASSAGEM NESTE MES']


def cases():
    """Build new positive and absent cases from explicit parameters, not old case values."""
    result = []
    for family in range(6):
        blue = family % 2 == 0
        mode = 'blue' if blue else 'green'
        alias = ['UFDR', 'DUR', 'DEMANDA REATIVA EXCEDENTE'][family // 2]
        for index in range(3):
            positive = index != 2
            contracts = {'peak':Decimal(73+family*3), 'off_peak':Decimal(121+family*5)} if blue else {'unique':Decimal(157+family*4)}
            prices = {slot:Decimal('23.75000' if slot=='peak' else '14.25000' if slot=='off_peak' else '19.25000')+family for slot in contracts}
            measured = {slot:Decimal(decimal(value*(Decimal('1.20')+Decimal(index)/100 if positive else 1),3)) for slot,value in contracts.items()}
            rows = []
            for slot,quantity in contracts.items():
                rows.append(item('contracted_demand',slot,'Demanda Contratada',quantity=quantity,taxed=False))
                label = {'peak':'DEMANDA PONTA','off_peak':'DEMANDA FORA DE PONTA','unique':'DEMANDA'}[slot]
                rows.append(item('measured_demand',slot,label,measured[slot],prices[slot],measured[slot]*prices[slot]))
                if positive:
                    label='DEMANDA DE ULTRAPASSAGEM '+{'peak':'PONTA','off_peak':'FORA DE PONTA','unique':'UNICA'}[slot]
                    excess=measured[slot]-quantity
                    rows.append(item('demand_overrun',slot,label,excess,prices[slot]*2,excess*prices[slot]*2))
            for slot,quantity in [('peak',Decimal('613.375')+family*11+index*7),('off_peak',Decimal('2417.625')+family*31+index*19)]:
                for component,price in [('energy_te',Decimal('0.41250')),('energy_tusd',Decimal('0.79125') if slot=='peak' else Decimal('0.16375'))]:
                    label='CONSUMO ATIVO '+('PONTA' if slot=='peak' else 'FORA DE PONTA')+(' TE' if component=='energy_te' else ' TUSD')
                    rows.append(item('active_consumption',slot,label,quantity,price,quantity*price,component,unit='kWh'))
            if positive:
                for slot,nature,label,quantity in [('peak','inductive','UFER PONTA INDU','13.125'),
                                                  ('off_peak','inductive','UFER FORA DE PONTA INDU','21.375'),
                                                  ('late_night_weekend','capacitive','UFER MADRUGADA CAP','5.625')]:
                    quantity=Decimal(quantity)+family+index
                    rows.append(item('reactive_energy_excess',slot,label,quantity,'0.41250',quantity*Decimal('0.41250'),'energy_te',nature,'kWh'))
                slot='off_peak' if blue else 'unique'
                quantity=Decimal('9.375')+family+index
                label=alias+(' FORA DE PONTA' if blue else ' UNICA')
                rows.append(item('reactive_demand_excess',slot,label,quantity,prices[slot],quantity*prices[slot]))
            meters = measured if blue else {'peak':Decimal(decimal(measured['unique']*Decimal('0.70'),3)), 'off_peak':measured['unique']}
            rows.extend(item('metered_demand',slot,'Dados de medicao: '+slot,quantity=value,taxed=False) for slot,value in meters.items())
            reference={'reference_month':f'2026-{index+1:02}','consumer_unit':f'0042{family+1:06}',
                       'subgroup':'A4' if blue else 'AS','tariff_modality':mode,
                       'total_paid':decimal(sum((Decimal(row['amount']) for row in rows),Decimal(0)),2),'items':rows}
            style=['wrapped','reordered','linear'][family//2]
            lines,_=document_lines(reference,style,False)
            lines[0]='FATURA SINTETICA V9 - SEM VALOR FISCAL - SEM DADOS DE CLIENTES'
            lines=[line for line in lines if not line.startswith('SEM OCORRENCIA FATURADA')]
            stop=next(i for i,line in enumerate(lines) if line.startswith('FIM DO QUADRO;'))
            lines[stop:stop]=([] if positive else ABSENCES)+['SEM OCORRENCIA FATURADA DE COSIP NESTE MES']
            result.append({'id':f'v9-optional-{family+1:02}-{index+1:02}','family':f'v9-optional-{family+1:02}',
                           'modality':mode,'split':'generation' if index==0 else 'development',
                           'format':['native_pdf','scanned_pdf','hybrid_pdf'][index],
                           'optional_present':positive,'reactive_demand_alias':alias,
                           'reference':reference,'lines':lines,
                           'meter_line_indexes':[i for i,line in enumerate(lines) if line.startswith('0000000 DEMANDA')]})
    return result


def manual_pattern(case):
    pattern=manual_pattern_v2(case)
    pattern['rows']=[{'anchor':row['source_label'],'slot':row['time_slot'],'item_type':row['item_type'],
                      'component':row['tariff_component'],'nature':row['reactive_nature'],'unit':row['unit'],'short':False}
                     for row in case['reference']['items'] if row['item_type'] not in ['contracted_demand','metered_demand']]
    return validate_pattern(pattern)


def materialize(folder, renderer):
    folder=Path(folder)
    folder.mkdir(mode=0o700,parents=False,exist_ok=False)
    descriptions=[]
    for case in cases():
        contents,suffix=asset(case,renderer)
        path=folder/(case['id']+'.'+suffix)
        path.write_bytes(contents)
        descriptions.append({**case,'path':str(path),'asset_sha256':sha(contents),
                             'reference_sha256':sha(canonical(case['reference']))})
    return descriptions
