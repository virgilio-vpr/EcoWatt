"""Closed inventory of known synthetic billed rows; unknown table content is not ignored."""

from extraction_poc_billing_grounding_v8 import billing_rows
from extraction_poc_optional_grounding_v9 import optional_rows
from extraction_poc_grounding_v5 import source_rows,ANCHOR
from extraction_poc_patterns import normalized
from extraction_poc_corpus import sha

VERSION='13.2-known-table-inventory-v10'


def audit_table(text,ocr=False):
    if not text.strip():return {'version':VERSION,'status':'empty_source','unknown_body_lines':[]}
    primary=billing_rows(text,ocr)
    optional=optional_rows(text,ocr)
    short=source_rows(text,ocr)
    lines=[(i,normalized(line)) for i,line in enumerate(text.splitlines()) if line.strip()]
    begin=next(i for i,line in lines if line.startswith('COLUNAS REGULARES'))
    end=next(i for i,line in lines if line.startswith('TOTAL A PAGAR'))
    consumed={begin}
    bindings=[]
    for family,rows in [('primary',primary['rows']),('optional',optional['rows'])]:
        for row in rows:
            consumed.update([row['source_line'],row['value_line']])
            bindings.append({'group':family,'source_line':row['source_line'],'value_line':row['value_line']})
    for row in short:
        position=next(pos for pos,(index,_) in enumerate(lines) if index==row['line'])
        matched=ANCHOR.fullmatch(lines[position][1])
        value_line=row['line'] if matched.group(3) else lines[position+1][0]
        consumed.update([row['line'],value_line])
        bindings.append({'group':row['group'],'source_line':row['line'],'value_line':value_line})
    for index,line in lines:
        if line.startswith('LINHAS SEM QTD/PRECO:'):consumed.add(index)
    unknown=[{'source_line':index,'line_sha256':sha(line.encode())} for index,line in lines if begin<index<end and index not in consumed]
    outside=[row for row in bindings if not begin<row['source_line']<end or not begin<row['value_line']<end]
    return {'version':VERSION,'status':'known_table_only' if not unknown and not outside else 'unresolved_table_content',
            'source_text_sha256':sha(text.encode()),'bindings':bindings,'unknown_body_lines':unknown,
            'known_rows_outside_table':outside,'coverage':'declared_synthetic_billing_table_only'}


def require_known_table(text,ocr=False):
    receipt=audit_table(text,ocr)
    if receipt['status']=='unresolved_table_content':raise ValueError('source_table_unrecognized_or_misplaced_content')
    return receipt
