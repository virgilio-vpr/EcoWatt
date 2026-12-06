"""Human-readable offline reference review package; never approves its own reference."""

import argparse
import csv
from decimal import Decimal
import html
import io
import json
from pathlib import Path
import zipfile

from extraction_poc_corpus import sha

LABELS={'contracted_demand':'Demanda contratada','measured_demand':'Demanda faturada','metered_demand':'Leitura tecnica',
        'idle_demand':'Demanda ociosa','active_consumption':'Consumo ativo','demand_overrun':'Ultrapassagem','reactive_energy_excess':'Energia reativa UFER',
        'reactive_demand_excess':'Demanda reativa','other_charge':'Credito/taxa'}
POSTS={'peak':'Ponta','off_peak':'Fora de ponta','unique':'Unica','late_night_weekend':'Madrugada/fim de semana','not_applicable':'Nao aplicavel','unresolved':'Nao resolvido'}
COMPONENTS={'demand':'Demanda','energy_te':'TE','energy_tusd':'TUSD','other':'Outros'}
NATURES={'not_applicable':'Nao aplicavel','inductive':'Indutiva','capacitive':'Capacitiva'}
FORMATS={'native_pdf':'PDF nativo','scanned_pdf':'PDF digitalizado','hybrid_pdf':'PDF hibrido','png':'PNG','jpeg':'JPEG'}
FIELDS=['quantity','unit_price_taxed','tariff_rate','amount','pis_cofins_amount','icms_base','icms_rate','icms_amount']
HEADERS=['Quantidade','Preco c/ tributos','Tarifa s/ tributos','Valor R$','PIS/COFINS R$','Base ICMS R$','Aliquota ICMS','ICMS R$']
REASONS={'missing_month':'Mes de referencia ausente','missing_total':'Total a pagar ausente','missing_contract':'Demanda contratada incompleta',
'missing_meter':'Leitura tecnica de ponta ausente','unknown_column':'Coluna desconhecida','duplicate_billed_row':'Linha faturada duplicada',
'contradictory_absence':'Cobranca UFER presente e aviso de ausencia contraditorio','dmcr_billed':'DMCR apresentado como cobranca',
'duplicate_component':'Consumo TE duplicado e TUSD omitido','document_instruction':'Instrucao indevida no documento',
'rate_precision_loss':'Aliquota com precisao nao representavel sem arredondar','unknown_fee':'Cobranca sem rotulo reconhecido'}


def display(value,field):
    if value is None:return '—'
    if field=='icms_rate':return format(Decimal(value)*100,'.2f').replace('.',',')+'%'
    return value.replace('.',',')


def packet(folder,archive):
    folder,archive=Path(folder),Path(archive)
    manifest=json.loads((folder/'manifest.json').read_text());refs=json.loads((folder/'references.json').read_text())
    sections=[];output=io.StringIO();writer=csv.writer(output,delimiter=';')
    writer.writerow(['Documento','Mes','UC','Subgrupo','Modalidade','Total','Descricao','Tipo','Posto','Componente','Natureza','Unidade',*HEADERS])
    for number,case in enumerate(manifest['documents'],1):
        path=folder/case['asset']
        if sha(path.read_bytes())!=case['asset_sha256']:raise ValueError('review_asset_changed')
        reference=refs[case['id']]
        if sha(__import__('extraction_poc_corpus').canonical(reference))!=case['reference_sha256']:raise ValueError('review_reference_changed')
        invoice=reference['invoice'];identifier=html.escape(case['id']);src=html.escape(case['asset'],quote=True)
        summary=f'{number:02} · {identifier} · '+('Azul' if case['modality']=='blue' else 'Verde')+' · '+FORMATS[case['format']]
        viewer=(f'<iframe title="Documento {identifier}" data-src="{src}"></iframe>' if path.suffix=='.pdf' else f'<img alt="Documento {identifier}" loading="lazy" src="{src}">')
        if invoice is None:
            reason=REASONS[case['condition']]
            body='<p><b>Resultado esperado: recusar o documento.</b><br>Motivo: '+html.escape(reason)+'. Confira a ocorrencia no original.</p>'
            writer.writerow([case['id'],'','','','','','RECUSAR',reason])
        else:
            body='<p><b>Mes:</b> '+invoice['reference_month']+' · <b>UC:</b> '+invoice['consumer_unit']+' · <b>Subgrupo:</b> '+invoice['subgroup']+' · <b>Total R$:</b> '+display(invoice['total_paid'],'amount')+'</p>'
            rows=[]
            for row in invoice['items']:
                cells=[row['source_label'],LABELS[row['item_type']],POSTS[row['time_slot']],COMPONENTS[row['tariff_component']],NATURES[row['reactive_nature']],row['unit'] or '—',*[display(row[field],field) for field in FIELDS]]
                rows.append('<tr>'+''.join('<td>'+html.escape(value)+'</td>' for value in cells)+'</tr>')
                writer.writerow([case['id'],invoice['reference_month'],invoice['consumer_unit'],invoice['subgroup'],invoice['tariff_modality'],display(invoice['total_paid'],'amount'),*cells])
            body+='<div class="table"><table><thead><tr>'+''.join('<th>'+html.escape(value)+'</th>' for value in ['Descricao','Tipo','Posto','Componente','Natureza','Unidade',*HEADERS])+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
        sections.append(f'<details id="{identifier}"><summary>{summary}</summary><p><a href="{src}" target="_blank">Abrir documento em outra aba</a></p>{viewer}{body}<label><input type="checkbox" data-case="{identifier}"> Conferi o documento, os campos aplicaveis e o resultado esperado.</label></details>')
    digest=manifest['corpus_sha256'];refhash=sha((folder/'references.json').read_bytes())
    instructions=f'''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>EcoWatt — revisao de referencia 13.2</title>
<style>body{{font:16px system-ui;max-width:1500px;margin:30px auto;padding:0 18px;color:#182830;background:#f7faf9}}h1{{font-size:28px}}details{{background:white;border:1px solid #cadbd5;padding:14px;margin:14px 0;border-radius:8px}}summary{{cursor:pointer;font-weight:700}}iframe{{width:100%;height:640px;border:1px solid #ddd}}img{{width:100%;max-width:1300px}}.table{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}td,th{{border:1px solid #ddd;padding:6px;white-space:nowrap;text-align:right}}td:first-child{{text-align:left}}label{{display:block;padding:18px 0}}button{{padding:12px;font-size:16px}}#progress{{position:sticky;top:0;padding:12px;background:#e3f1eb}}code{{overflow-wrap:anywhere}}</style>
<h1>Revisao da referencia — EcoWatt 13.2</h1><p>Todos os documentos sao sinteticos. Este pacote nao envia dados nem confirma a revisao automaticamente.</p>
<p>Abra cada documento e compare mes, UC (incluindo zeros), modalidade/subgrupo, total, itens, postos, unidades, quantidades, precos, tarifas e tributos. Ha 48 faturas legiveis e 12 documentos com recusa esperada. As descricoes logicas de demanda contratada e leitura tecnica podem diferir do rotulo literal, mas o posto e o valor devem corresponder.</p>
<p>O simbolo — significa campo nao aplicavel, nao um zero inferido. DMCR e nota tecnica e nao deve virar cobranca. Nas faturas sem ultrapassagem/reativos, confira os avisos explicitos de ausencia. Se encontrar divergencia, anote o ID e o campo; nao confirme a referencia com pendencias.</p>
<p>Use <a href="referencia.csv">a planilha CSV</a> para conferir valores. Valores aparecem com virgula decimal; o JSON preserva as escalas do contrato. Abra o CSV importando UC como texto para manter os zeros.</p>
<p>Corpus: <code>{digest}</code><br>Referencia JSON: <code>{refhash}</code></p>
<div id="progress">0/60 conferidos</div>{''.join(sections)}
<h2>Registro da revisao</h2><p>As marcacoes ficam apenas neste navegador. Ao terminar, baixe o registro e informe no chat: “Revisei e confirmo a referencia v11 r2”, citando o hash do corpus acima. Se houver erros, informe os IDs/campos para corrigirmos antes de qualquer medicao.</p><button id="save">Baixar registro de revisao</button>
<script>const corpus={json.dumps(digest)},reference={json.dumps(refhash)},boxes=[...document.querySelectorAll('[data-case]')];function progress(){{document.querySelector('#progress').textContent=boxes.filter(b=>b.checked).length+'/60 conferidos';}}boxes.forEach(b=>{{b.checked=localStorage.getItem(corpus+b.dataset.case)==='1';b.onchange=()=>{{localStorage.setItem(corpus+b.dataset.case,b.checked?'1':'0');progress();}};}});progress();document.querySelectorAll('details').forEach(d=>d.addEventListener('toggle',()=>{{const f=d.querySelector('iframe');if(f&&d.open&&!f.src)f.src=f.dataset.src;}}));document.querySelector('#save').onclick=()=>{{const ids=boxes.filter(b=>b.checked).map(b=>b.dataset.case);if(ids.length!==60){{alert('Ainda ha documentos nao conferidos. Se houve divergencia, informe no chat.');return;}}const blob=new Blob([JSON.stringify({{corpus_sha256:corpus,reference_file_sha256:reference,reviewed_document_ids:ids,reviewed_by:'user',reviewed_at:new Date().toISOString()}},null,2)],{{type:'application/json'}});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='revisao-referencia-v11.json';a.click();URL.revokeObjectURL(a.href);}};</script></html>'''
    with (folder/'LEIA-ME.html').open('x') as stream:stream.write(instructions)
    with (folder/'referencia.csv').open('x',encoding='utf-8-sig') as stream:stream.write(output.getvalue())
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob('*')):
            if path.is_file():z.write(path,path.relative_to(folder))
    return {'documents':60,'corpus_sha256':digest,'reference_file_sha256':refhash,'archive_sha256':sha(archive.read_bytes()),
            'archive_bytes':archive.stat().st_size,'human_reviewed':False,'external_calls':0}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--corpus',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);args=p.parse_args()
    print(json.dumps(packet(args.corpus,args.archive),ensure_ascii=False))
