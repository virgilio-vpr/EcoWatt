"""Private local OCR geometry collection; no provider, credentials or model values."""

import copy
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from extraction_poc_corpus import sha
from extraction_poc_source_inventory_v10 import require_known_table
from extraction_poc_ocr_structure_v10 import numeric_lines,reconstruct_source


def collect_geometry(root,path):
    root,path=Path(root),Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size>3*1024*1024:raise ValueError('geometry_input_not_bounded')
    binaries=root/'backend/storage/ocr-local/bin'
    def run(arguments,timeout):
        return subprocess.run(['/usr/bin/prlimit','--as=805306368','--cpu=40','--fsize=104857600','--',*map(str,arguments)],
                              capture_output=True,check=True,timeout=timeout,env={**os.environ,'OMP_THREAD_LIMIT':'1'})
    with tempfile.TemporaryDirectory(prefix='ecowatt-ocr-geometry-') as directory:
        folder=Path(directory);image=path
        if path.read_bytes()[:5]==b'%PDF-':
            info=run([binaries/'pdfinfo',path],10).stdout.decode()
            if not re.search(r'^Pages:\s+1\s*$',info,re.MULTILINE):raise ValueError('geometry_single_page_only')
            run([binaries/'pdftoppm','-f','1','-l','1','-singlefile','-r','300','-scale-to','4096','-png',path,folder/'page'],30)
            image=folder/'page.png'
        data=image.read_bytes()
        if not data.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('geometry_png_render_required')
        width,height=struct.unpack('>II',data[16:24])
        if width<1 or height<1 or max(width,height)>4096 or width*height>20000000:raise ValueError('geometry_image_limit')
        run([binaries/'tesseract',image,folder/'words','-l','por+eng','--psm','6','-c','preserve_interword_spaces=1','txt','tsv'],40)
        text=(folder/'words.txt').read_text();tsv=(folder/'words.tsv').read_text()
        if len(text)>2*1024*1024 or len(tsv)>8*1024*1024:raise ValueError('geometry_output_limit')
        return {'text':text,'tsv':tsv,'asset_sha256':sha(path.read_bytes())}


class StructuralBridge:
    """Keep raw OCR intact in its delegate; expose a separately receipted source candidate."""
    def __init__(self,delegate,root,collector=collect_geometry):
        self.delegate,self.root,self.collector=delegate,Path(root),collector
        self.cache={}
        self.diagnostics=[]

    @property
    def validation_calls(self):return self.delegate.validation_calls

    def call(self,mode,**values):
        raw=self.delegate.call(mode,**values)
        if mode!='ocr' or raw.get('status')!='text' or not raw.get('text','').strip():return raw
        try:
            if not numeric_lines(raw['text']):return raw
        except (ValueError,TypeError,KeyError,ArithmeticError):return raw
        key=(values['path'],sha(raw['text'].encode()))
        if key in self.cache:
            cached=self.cache[key]
            receipt=cached.get('ocr_structure_receipt')
            if receipt and sha(Path(values['path']).read_bytes())!=receipt['asset_sha256']:
                self.diagnostics.append({'status':'reconstruction_refused','reason':'geometry_asset_changed_after_cache'})
                return raw
            return copy.deepcopy(cached)
        result=copy.deepcopy(raw)
        try:
            evidence=self.collector(self.root,values['path'])
            if sha(Path(values['path']).read_bytes())!=evidence['asset_sha256']:raise ValueError('geometry_asset_changed')
            if [line.split() for line in evidence['text'].splitlines() if line.strip()]!=[line.split() for line in raw['text'].splitlines() if line.strip()]:
                raise ValueError('geometry_ocr_runs_disagree')
            rebuilt,receipt=reconstruct_source(raw['text'],evidence['tsv'])
            if not receipt['joins']:raise ValueError('geometry_no_proven_join')
            result.update(text=rebuilt,ocr_structure_receipt={**receipt,'asset_sha256':evidence['asset_sha256']},
                          _ocr_original_text=raw['text'],_ocr_tsv=evidence['tsv'])
            self.diagnostics.append({'asset_sha256':evidence['asset_sha256'],'status':'source_reconstructed','receipt':result['ocr_structure_receipt']})
        except (ValueError,TypeError,KeyError,ArithmeticError,OSError,subprocess.SubprocessError) as error:
            self.diagnostics.append({'raw_text_sha256':key[1],'status':'reconstruction_refused','reason':str(error)[:180]})
        self.cache[key]=copy.deepcopy(result)
        return result


def verify_source_receipts(evidence):
    receipts=[]
    for mode,source in evidence:
        if source.get('status')!='text':continue
        if not isinstance(source.get('text'),str):raise ValueError('structure_source_text_invalid')
        receipt=source.get('ocr_structure_receipt')
        private=any(key in source for key in ['_ocr_original_text','_ocr_tsv'])
        if receipt is None:
            if private:raise ValueError('structure_receipt_required')
            receipts.append({'mode':mode,'status':'unchanged','text_sha256':sha(source.get('text','').encode()),'body_inventory':require_known_table(source['text'],mode=='ocr')})
            continue
        if mode!='ocr' or not private:raise ValueError('structure_evidence_required')
        rebuilt,checked=reconstruct_source(source['_ocr_original_text'],source['_ocr_tsv'])
        if rebuilt!=source['text'] or any(receipt.get(key)!=value for key,value in checked.items()) or not checked['joins']:
            raise ValueError('structure_receipt_mismatch')
        if not re.fullmatch(r'[0-9a-f]{64}',receipt.get('asset_sha256','')):raise ValueError('structure_asset_hash_required')
        receipts.append({'mode':mode,'status':'source_reconstructed',**receipt,'body_inventory':require_known_table(source['text'],True)})
    return receipts
