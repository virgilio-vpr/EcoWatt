"""Conservative source sufficiency for the isolated synthetic PoC, never production."""

from pathlib import Path

from extraction_poc_identity_grounding_v7 import identity_rows
from extraction_poc_technical_grounding_v6 import technical_rows
from extraction_poc_billing_grounding_v8 import billing_rows
from extraction_poc_optional_grounding_v9 import optional_rows
from extraction_poc_source_inventory_v10 import require_known_table
from extraction_poc_grounding_v5 import source_rows
from extraction_poc_corpus import sha

VERSION='13.2-native-sufficiency-v11'


def native_complete(text):
    try:
        complete=(identity_rows(text)['complete'] and technical_rows(text)['complete']
                  and billing_rows(text)['complete'] and optional_rows(text)['complete'])
        inventory=require_known_table(text)
        source_rows(text)
        return bool(complete and inventory['status']=='known_table_only')
    except (ValueError,TypeError,KeyError,ArithmeticError):
        return False


def plain_single_page_pdf(path):
    try:
        path=Path(path).resolve(strict=True)
        if not path.is_file() or path.stat().st_size>3*1024*1024:return False
        data=path.read_bytes()
        return (data.startswith(b'%PDF-1.') and data.rstrip().endswith(b'%%EOF')
                and data.count(b'/Type /Page ')==1
                and not any(marker in data for marker in [b'/Image',b'/XObject',b'/ObjStm',b'/Encrypt',b'/EmbeddedFile']))
    except OSError:
        return False


def selected_sources(path,bridge):
    native=bridge.call('text',path=str(path))
    if (native.get('status')=='text' and plain_single_page_pdf(path)
            and native_complete(native.get('text'))):
        return [('text',{**native,'source_policy':VERSION,'native_only_complete':True})]
    return [('text',native),('ocr',bridge.call('ocr',path=str(path)))]
