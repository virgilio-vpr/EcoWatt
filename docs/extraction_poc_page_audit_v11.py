"""Closed known-source inventory for the synthetic-only final comparison candidate."""

import re
from extraction_poc_source_inventory_v10 import audit_table
from extraction_poc_identity_grounding_v7 import identity_rows
from extraction_poc_technical_grounding_v6 import technical_rows,HEADINGS
from extraction_poc_optional_grounding_v9 import optional_rows
from extraction_poc_billing_grounding_v8 import SECTIONS
from extraction_poc_patterns import normalized
from extraction_poc_corpus import sha

VERSION='13.2-known-page-inventory-v11'
FOOTERS={'FIM DO QUADRO; AUSENCIA ATESTADA SOMENTE PELOS AVISOS EXPLICITOS ACIMA',
         'OCORRENCIAS UFER/UFDR, ULTRAPASSAGEM E TAXA MUNICIPAL: VER LINHAS ACIMA'}


def require_known_source(text,ocr=False):
    if not isinstance(text,str):raise ValueError('page_source_text_invalid')
    if not text.strip():return {'version':VERSION,'status':'empty_source'}
    body=audit_table(text,ocr)
    if body['status']!='known_table_only':raise ValueError('page_billing_content_unresolved')
    identity=identity_rows(text,ocr);technical=technical_rows(text,ocr);optional=optional_rows(text,ocr)
    consumed=set()
    for row in body['bindings']:consumed.update([row['source_line'],row['value_line']])
    consumed.update(row['source_line'] for row in identity['header_bindings']+identity['contracts'])
    consumed.update(row['source_line'] for row in technical['rows'])
    consumed.update(technical['excluded_dmcr_lines'])
    consumed.update(row['source_line'] for row in optional['notices'])
    unknown=[]
    for index,original in enumerate(text.splitlines()):
        line=normalized(original)
        if not line or index in consumed:continue
        known=(line in SECTIONS or line in HEADINGS or line in FOOTERS or line.startswith(('COLUNAS REGULARES:','LINHAS SEM QTD/PRECO:'))
               or re.fullmatch(r'FATURA SINTETICA(?: V[0-9]+)? - SEM VALOR FISCAL - SEM DADOS DE CLIENTES',line))
        if not known:unknown.append({'source_line':index,'line_sha256':sha(line.encode())})
    if unknown:raise ValueError('page_unrecognized_content')
    return {'version':VERSION,'status':'known_source_only','source_text_sha256':sha(text.encode()),
            'recognized_nonempty_lines':sum(bool(line.strip()) for line in text.splitlines()),
            'coverage':'synthetic_protocol_known_fields_sections_and_footer_only'}
