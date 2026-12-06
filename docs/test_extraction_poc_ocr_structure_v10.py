import copy
import csv
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from extraction_poc_optional_fixtures_v9 import cases,manual_pattern
from extraction_poc_ocr_structure_v10 import reconstruct_source,numeric_lines,tsv_lines
from extraction_poc_ocr_evidence_v10 import StructuralBridge,verify_source_receipts
from extraction_poc_corpus import sha
import extraction_poc_execute_grounded_v10 as live
from test_extraction_poc_execute_grounded_v5 import FixtureBridge


def synthetic_tsv(text,space_at_split=False,pitch=20):
    lines=['level\tpage_num\tblock_num\tpar_num\tline_num\tleft\ttop\twidth\theight\tconf\ttext']
    for index,line in enumerate([line for line in text.splitlines() if line.strip()],1):
        left=100;tokens=line.split()
        for position,token in enumerate(tokens):
            lines.append(f'5\t1\t1\t1\t{index}\t{left}\t{index*40}\t{len(token)*pitch-6}\t20\t0.0\t{token}')
            split=token.endswith(',') and position+1<len(tokens) and tokens[position+1].isdigit()
            left+=pitch*(len(token)+(0 if split and not space_at_split else 1))
    return '\n'.join(lines)+'\n'


def modify_tsv(tsv,change):
    reader=csv.DictReader(io.StringIO(tsv),delimiter='\t');fields=reader.fieldnames;rows=list(reader)
    change(rows)
    output=io.StringIO();writer=csv.DictWriter(output,fieldnames=fields,delimiter='\t',lineterminator='\n');writer.writeheader();writer.writerows(rows)
    return output.getvalue()


class OcrStructureTest(unittest.TestCase):
    def setUp(self):
        self.case=next(row for row in cases() if row['id']=='v9-optional-05-02')
        self.typed='\n'.join(self.case['lines'])
        self.raw=self.typed.replace('14,14558','14, 14558',1)
        self.tsv=synthetic_tsv(self.raw)
        self.invoice=copy.deepcopy(self.case['reference'])
        self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
        self.path=Path(self.temporary.name)/'synthetic.pdf';self.path.write_bytes(b'synthetic-test-asset')

    def bridge(self,tsv=None,text=None):
        delegate=FixtureBridge(None,self.raw)
        collector=lambda *args:{'text':self.raw if text is None else text,'tsv':self.tsv if tsv is None else tsv,'asset_sha256':sha(self.path.read_bytes())}
        return StructuralBridge(delegate,Path('/synthetic-root'),collector),delegate

    def test_only_separator_is_removed_with_unique_geometry_proof(self):
        rebuilt,receipt=reconstruct_source(self.raw,self.tsv)
        self.assertEqual(rebuilt,self.typed)
        self.assertEqual(len(receipt['joins']),1)
        self.assertEqual(receipt['joins'][0]['field'],'tariff_rate')
        self.assertEqual(''.join(rebuilt.split()),''.join(self.raw.split()))
        self.assertEqual(receipt['raw_text_sha256'],sha(self.raw.encode()))

    def test_physical_intercolumn_space_is_never_removed(self):
        with self.assertRaisesRegex(ValueError,'structure_unique_proven_join_required'):
            reconstruct_source(self.raw,synthetic_tsv(self.raw,True))

    def test_coordinates_must_not_overlap_or_cross_baselines(self):
        def overlap(rows):
            i=next(i for i,row in enumerate(rows) if row['text']=='14,');rows[i+1]['left']=str(int(rows[i]['left'])+1)
        def baseline(rows):next(row for row in rows if row['text']=='14558')['top']='9999'
        for change in [overlap,baseline]:
            with self.assertRaises(ValueError):reconstruct_source(self.raw,modify_tsv(self.tsv,change))

    def test_spacing_controls_must_fit_one_monospace_grid(self):
        def change(rows):
            i=next(i for i,row in enumerate(rows) if row['text']=='14,');rows[i-2]['left']=str(int(rows[i-2]['left'])+12)
        with self.assertRaises(ValueError):reconstruct_source(self.raw,modify_tsv(self.tsv,change))

    def test_text_and_tsv_must_match_every_line_and_character(self):
        with self.assertRaisesRegex(ValueError,'structure_text_tsv_mismatch'):
            reconstruct_source(self.raw,self.tsv.replace('\t14558\n','\t14559\n'))
        with self.assertRaises(ValueError):reconstruct_source(self.raw+'\nINVENTED',self.tsv)

    def test_invalid_boxes_confidence_and_tsv_schema_are_refused(self):
        for field,value in [('width','0'),('left','-1'),('conf','NaN'),('conf','101')]:
            changed=modify_tsv(self.tsv,lambda rows:rows[0].update({field:value}))
            with self.subTest(field=field),self.assertRaises((ValueError,ArithmeticError)):reconstruct_source(self.raw,changed)
        with self.assertRaises(ValueError):tsv_lines('text\n123')

    def test_confidence_zero_is_recorded_and_does_not_certify_digits(self):
        _,receipt=reconstruct_source(self.raw,self.tsv)
        self.assertEqual(receipt['joins'][0]['confidence'],['0.0','0.0'])
        self.assertGreaterEqual(receipt['joins'][0]['spacing_controls'],4)

    def test_missing_or_duplicate_column_declarations_are_not_repaired(self):
        header=next(line for line in self.raw.splitlines() if line.startswith('COLUNAS REGULARES'))
        for text in [self.raw.replace(header,''),self.raw+'\n'+header,self.raw.replace('BASE_ICMS','UNKNOWN')]:
            with self.assertRaises(ValueError):reconstruct_source(text,synthetic_tsv(text))

    def test_unsupported_multiple_fragments_remain_unmodified(self):
        raw=self.raw.replace('18,25000','18, 25000',1)
        self.assertEqual(numeric_lines(raw),[])
        rebuilt,receipt=reconstruct_source(raw,synthetic_tsv(raw))
        self.assertEqual(rebuilt,raw);self.assertEqual(receipt['joins'],[])

    def test_foreign_digit_and_incomplete_scale_cannot_be_joined(self):
        for text in [self.raw.replace('14, 14558','14, I4558'),self.raw.replace('14, 14558','14, 1455')]:
            with self.assertRaises(ValueError):reconstruct_source(text,synthetic_tsv(text))

    def test_wrapped_values_and_reordered_columns_use_declared_field(self):
        for family in ['v9-optional-01','v9-optional-03']:
            case=next(row for row in cases() if row['family']==family and row['split']=='generation')
            source='\n'.join(case['lines'])
            from extraction_poc_optional_grounding_v9 import optional_rows
            read=optional_rows(source);row=read['rows'][0];values=source.splitlines()[row['value_line']].split()
            field_index=read['columns'].index('tariff_rate')
            absolute=len(values)-8+field_index
            original=values[absolute];left,right=original.split(',')
            values[absolute:absolute+1]=[left+',',right]
            lines=source.splitlines();lines[row['value_line']]=' '.join(values);raw='\n'.join(lines)
            rebuilt,proof=reconstruct_source(raw,synthetic_tsv(raw))
            self.assertEqual(proof['joins'][0]['field'],'tariff_rate')
            self.assertEqual(''.join(rebuilt.split()),''.join(source.split()))

    def test_no_reference_or_model_value_can_be_supplied(self):
        with self.assertRaises(TypeError):reconstruct_source(self.raw,self.tsv,reference=self.invoice)
        with self.assertRaises(TypeError):reconstruct_source(self.raw,self.tsv,expected_value='14.14558')

    def test_collector_uses_same_asset_and_matching_ocr_runs(self):
        bridge,delegate=self.bridge(text=self.raw.replace('14558','14559'))
        result=bridge.call('ocr',path=str(self.path))
        self.assertEqual(result['text'],self.raw);self.assertNotIn('ocr_structure_receipt',result)
        self.assertEqual(bridge.diagnostics[0]['status'],'reconstruction_refused')
        self.assertEqual(delegate.ocr,self.raw)

    def test_transport_preserves_raw_source_and_reuses_private_cache(self):
        bridge,delegate=self.bridge()
        first=bridge.call('ocr',path=str(self.path));second=bridge.call('ocr',path=str(self.path))
        self.assertEqual(first['text'],self.typed);self.assertEqual(first,second)
        self.assertEqual(delegate.ocr,self.raw);self.assertEqual(len(bridge.diagnostics),1)
        first['ocr_structure_receipt']['joins'].clear()
        self.assertTrue(second['ocr_structure_receipt']['joins'])

    def test_cached_reconstruction_cannot_be_reused_for_changed_asset(self):
        bridge,delegate=self.bridge()
        bridge.call('ocr',path=str(self.path))
        self.path.write_bytes(b'changed-asset')
        result=bridge.call('ocr',path=str(self.path))
        self.assertEqual(result['text'],self.raw)
        self.assertNotIn('ocr_structure_receipt',result)
        self.assertEqual(bridge.diagnostics[-1]['reason'],'geometry_asset_changed_after_cache')

    def test_reconstruction_receipt_is_verified_before_php(self):
        bridge,delegate=self.bridge();source=bridge.call('ocr',path=str(self.path))
        source['ocr_structure_receipt']['tsv_sha256']='0'*64
        result=live.grounded_sources({'status':'extracted','invoice':self.invoice},[('ocr',source)],bridge)
        self.assertEqual(result['status'],'rejected');self.assertEqual(delegate.validations,[])

    def test_missing_private_evidence_and_forged_text_are_refused(self):
        for mutation in ['missing','forged','without_receipt']:
            bridge,delegate=self.bridge();source=bridge.call('ocr',path=str(self.path))
            if mutation=='missing':source.pop('_ocr_tsv')
            elif mutation=='forged':source['text']=source['text'].replace('14,14558','14,14559',1)
            else:source.pop('ocr_structure_receipt')
            checked=live.grounded_sources({'status':'extracted','invoice':self.invoice},[('ocr',source)],bridge)
            self.assertEqual(checked['status'],'rejected');self.assertEqual(delegate.validations,[])

    def test_recovered_source_passes_all_previous_guards_without_model_repair(self):
        bridge,delegate=self.bridge();source=bridge.call('ocr',path=str(self.path))
        raw={'status':'extracted','invoice':copy.deepcopy(self.invoice)};before=copy.deepcopy(raw)
        checked=live.grounded_sources(raw,[('ocr',source)],bridge)
        self.assertEqual(checked['status'],'extracted');self.assertEqual(raw,before)
        self.assertEqual(checked['source_adapter'],live.VERSION)
        self.assertEqual(len(delegate.validations),1)
        self.assertEqual(checked['ocr_structure_checks'][0]['status'],'source_reconstructed')
        self.assertNotIn('_ocr_tsv',str(checked))

    def test_invented_model_quantity_is_still_refused_before_php(self):
        bridge,delegate=self.bridge();source=bridge.call('ocr',path=str(self.path))
        invoice=copy.deepcopy(self.invoice)
        next(row for row in invoice['items'] if row['item_type']=='measured_demand')['quantity']='999.000'
        checked=live.grounded_sources({'status':'extracted','invoice':invoice},[('ocr',source)],bridge)
        self.assertEqual(checked['status'],'rejected');self.assertEqual(delegate.validations,[])

    def test_without_geometry_the_historical_split_stays_rejected(self):
        bridge=FixtureBridge(None,self.raw)
        checked=live.grounded_sources({'status':'extracted','invoice':self.invoice},[('ocr',{'status':'text','text':self.raw})],bridge)
        self.assertEqual(checked['status'],'rejected');self.assertEqual(bridge.validations,[])

    def test_valid_eight_column_source_does_not_trigger_another_ocr(self):
        bridge=StructuralBridge(FixtureBridge(None,self.typed),Path('/root'),collector=lambda *args:(_ for _ in ()).throw(AssertionError('no geometry needed')))
        self.assertEqual(bridge.call('ocr',path=str(self.path))['text'],self.typed)
        self.assertEqual(bridge.diagnostics,[])

    def test_unknown_billing_row_is_not_ignored_after_reconstruction(self):
        source=self.typed.replace('TOTAL A PAGAR','ENCARGO DESCONHECIDO\n4,00\nTOTAL A PAGAR')
        bridge=FixtureBridge(None,source)
        result=live.grounded_sources({'status':'extracted','invoice':self.invoice},[('ocr',{'status':'text','text':source})],bridge)
        self.assertEqual(result['status'],'rejected')
        self.assertEqual(result['diagnostic'],'source_table_unrecognized_or_misplaced_content')
        self.assertEqual(bridge.validations,[])

    def test_known_table_inventory_covers_all_independent_fixtures(self):
        from extraction_poc_source_inventory_v10 import audit_table
        for case in cases():
            receipt=audit_table('\n'.join(case['lines']))
            self.assertEqual(receipt['status'],'known_table_only')
            self.assertEqual(receipt['unknown_body_lines'],[])
            self.assertEqual(receipt['known_rows_outside_table'],[])

    def test_wide_padding_cannot_masquerade_as_character_pitch(self):
        values=['1234,567','12,34567','12345,67','12345,67','12345,67','18,1200%','12345,67','123,','14558']
        lines=self.raw.splitlines();index=numeric_lines(self.raw)[0]['line']
        prefix=lines[index].split()[:-9];lines[index]=' '.join(prefix+values);source='\n'.join(lines)
        def pad(rows):
            left=1000
            start=next(i for i,row in enumerate(rows) if row['text']=='123,')-7
            for k in range(9):
                rows[start+k]['left']=str(left)
                left+=20*(len(rows[start+k]['text'])+(1 if k==7 else 3))
        misleading=modify_tsv(synthetic_tsv(source,True),pad)
        with self.assertRaises(ValueError):reconstruct_source(source,misleading)
        long_prefix=self.raw.replace('14, 14558','123456789, 14558')
        with self.assertRaises(ValueError):reconstruct_source(long_prefix,synthetic_tsv(long_prefix))

    def test_execute_stays_blocked(self):
        from contextlib import redirect_stdout
        with patch('sys.argv',['candidate','--execute']),redirect_stdout(io.StringIO()) as output:self.assertEqual(live.main(),1)
        self.assertIn('"external_calls": 0',output.getvalue())


if __name__=='__main__':unittest.main()
