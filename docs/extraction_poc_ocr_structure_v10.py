"""Bounded OCR source reconstruction from same-run text/TSV and monospace geometry."""

from collections import defaultdict
import csv
from decimal import Decimal
from fractions import Fraction
import io
import re
from statistics import median

from extraction_poc_billing_grounding_v8 import DEMAND,ENERGY,SECTIONS,REGULAR
from extraction_poc_optional_grounding_v9 import OVERRUN,REACTIVE_DEMAND,REACTIVE_ENERGY
from extraction_poc_local_v4 import canonical_declaration
from extraction_poc_patterns import normalized,number
from extraction_poc_corpus import sha

VERSION='13.2-ocr-source-structure-v10'
EXPRESSIONS=[DEMAND,ENERGY,OVERRUN,REACTIVE_DEMAND,REACTIVE_ENERGY]


def numeric_lines(text):
    if not isinstance(text,str) or not text.strip() or len(text)>2*1024*1024:
        raise ValueError('structure_text_unavailable_or_oversized')
    lines=[(i,normalized(line)) for i,line in enumerate(text.splitlines()) if line.strip()]
    columns=[(i,line) for i,line in lines if line.startswith('COLUNAS REGULARES')]
    starts=[i for i,line in lines if line in SECTIONS]
    ends=[i for i,line in lines if line.startswith('TOTAL A PAGAR')]
    if len(columns)!=1 or len(starts)!=1 or len(ends)!=1 or not starts[0]<columns[0][0]<ends[0]:
        raise ValueError('structure_declared_table_required')
    _,fields=canonical_declaration(columns[0][1])
    if sorted(fields)!=sorted(REGULAR):raise ValueError('structure_columns_invalid')
    targets=[]
    for position,(index,line) in enumerate(lines):
        if not columns[0][0]<index<ends[0]:continue
        matched=next((matched for expression in EXPRESSIONS if (matched:=expression.fullmatch(line))),None)
        if matched is None:continue
        tail=matched.groups()[-1]
        value_line=index
        if not tail and position+1<len(lines) and lines[position+1][0]<ends[0]:
            value_line,tail=lines[position+1]
        if tail and len(tail.split())==9:targets.append({'line':value_line,'tokens':tail.split(),'columns':fields})
    return targets


def tsv_lines(tsv):
    if not isinstance(tsv,str) or len(tsv)>8*1024*1024:raise ValueError('structure_tsv_oversized')
    groups=defaultdict(list)
    reader=csv.DictReader(io.StringIO(tsv),delimiter='\t')
    required={'level','page_num','block_num','par_num','line_num','left','top','width','height','conf','text'}
    if not required<=set(reader.fieldnames or []):raise ValueError('structure_tsv_schema_invalid')
    count=0
    for row in reader:
        if row['level']!='5' or not row['text'].strip():continue
        count+=1
        if count>10000:raise ValueError('structure_tsv_word_limit')
        key=tuple(int(row[name]) for name in ['page_num','block_num','par_num','line_num'])
        box={name:int(row[name]) for name in ['left','top','width','height']}
        confidence=Decimal(row['conf'])
        if (any(value<1 for value in key) or box['left']<0 or box['top']<0 or box['width']<=0 or box['height']<=0
                or not confidence.is_finite() or not 0<=confidence<=100):raise ValueError('structure_tsv_box_invalid')
        groups[key].append({**box,'text':row['text'],'confidence':row['conf']})
    return list(groups.values())


def geometry_proof(words,index):
    if len(words)!=9:raise ValueError('structure_nine_numeric_words_required')
    for left,right in zip(words,words[1:]):
        if right['left']<left['left']+left['width']:raise ValueError('structure_overlapping_words')
        overlap=min(left['top']+left['height'],right['top']+right['height'])-max(left['top'],right['top'])
        if 4*overlap<3*min(left['height'],right['height']):raise ValueError('structure_baseline_conflict')
    controls=[(k,Fraction(words[k+1]['left']-words[k]['left'],len(words[k]['text'])+1))
              for k in range(8) if k not in [index,index+1]]
    if len(controls)<4:raise ValueError('structure_insufficient_spacing_controls')
    pitch=median([value for _,value in controls])
    if pitch<4 or pitch>100:raise ValueError('structure_character_pitch_invalid')
    for word in words:
        if not (len(word['text'])-1)*pitch<=word['width']<=len(word['text'])*pitch:
            raise ValueError('structure_glyph_width_conflict')
    for k,_ in controls:
        delta=words[k+1]['left']-words[k]['left']
        if abs(delta-(len(words[k]['text'])+1)*pitch)>pitch/4:raise ValueError('structure_not_monospace')
    delta=words[index+1]['left']-words[index]['left']
    if abs(delta-len(words[index]['text'])*pitch)>pitch/4:raise ValueError('structure_intercolumn_space_or_ambiguous_gap')
    return {'character_pitch_numerator':pitch.numerator,'character_pitch_denominator':pitch.denominator,
            'spacing_controls':len(controls),'left_box':{k:words[index][k] for k in ['left','top','width','height']},
            'right_box':{k:words[index+1][k] for k in ['left','top','width','height']},
            'confidence':[words[index]['confidence'],words[index+1]['confidence']]}


def reconstruct_source(text,tsv):
    """Remove only one geometry-proven separator per row; never change any character."""
    targets=numeric_lines(text)
    groups=tsv_lines(tsv)
    actual=[line.split() for line in text.splitlines() if line.strip()]
    if actual!=[[word['text'] for word in group] for group in groups]:raise ValueError('structure_text_tsv_mismatch')
    original=text.splitlines()
    nonempty=[i for i,line in enumerate(original) if line.strip()]
    by_index=dict(zip(nonempty,groups))
    receipts=[]
    for target in targets:
        line=target['line']; tokens=target['tokens']; fields=target['columns']; words=by_index[line][-9:]
        if [normalized(word['text']) for word in words]!=tokens:raise ValueError('structure_value_token_mismatch')
        candidates=[]
        for index in range(8):
            if fields[index]=='icms_rate' or not re.fullmatch(r'[0-9]{1,3},',tokens[index]):continue
            if not re.fullmatch(r'[0-9]+',tokens[index+1]):continue
            joined=tokens[index]+tokens[index+1]
            values=tokens[:index]+[joined]+tokens[index+2:]
            try:
                parsed=[number(value,field,True) for field,value in zip(fields,values)]
                rate=values[fields.index('icms_rate')]
                if Decimal(rate[:-1].replace(',','.'))/100!=Decimal(parsed[fields.index('icms_rate')]):continue
                proof=geometry_proof(words,index)
            except (ValueError,ArithmeticError):continue
            candidates.append((index,proof))
        if len(candidates)!=1:raise ValueError('structure_unique_proven_join_required')
        index,proof=candidates[0]
        raw_tokens=original[line].split(); absolute=len(raw_tokens)-9+index
        # Keep every recognized character and token in its original order.
        rebuilt=raw_tokens[:absolute]+[raw_tokens[absolute]+raw_tokens[absolute+1]]+raw_tokens[absolute+2:]
        original[line]=' '.join(rebuilt)
        receipts.append({'source_line':line,'field':fields[index],'token_indexes':[absolute,absolute+1],**proof})
    rebuilt='\n'.join(original)
    if text.endswith('\n'):rebuilt+='\n'
    if ''.join(text.split())!=''.join(rebuilt.split()):raise ValueError('structure_character_sequence_changed')
    return rebuilt,{'version':VERSION,'raw_text_sha256':sha(text.encode()),'tsv_sha256':sha(tsv.encode()),
                    'reconstructed_text_sha256':sha(rebuilt.encode()),'joins':receipts,
                    'coverage':'single_split_decimal_in_nine_word_regular_rows_with_monospace_geometry_only'}
