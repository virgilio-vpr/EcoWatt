import tempfile,time,unittest
from pathlib import Path
from extraction_poc_source_snapshot_v55 import DocumentSourceBridge

class Delegate:
    deadline=None
    validation_calls=0
    def __init__(self):self.calls=[];self.reply={'status':'text','text':'original','evidence':{'raw':True}}
    def call(self,mode,**values):self.calls.append(mode);return self.reply.copy()

class SourceSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'original.pdf';self.path.write_bytes(b'original');self.delegate=Delegate();self.bridge=DocumentSourceBridge(self.delegate);self.bridge.begin_document(self.path)
    def call(self,mode='text'):return self.bridge.call(mode,path=str(self.path))
    def test_modes_are_independent_and_results_are_defensive_copies(self):
        self.call()['evidence']['raw']=False
        self.assertTrue(self.call()['evidence']['raw']);self.call('ocr');self.call('ocr');self.assertEqual(self.delegate.calls,['text','ocr']);self.assertEqual(self.bridge.hits,2)
    def test_changed_source_is_refused_even_on_cache_hit(self):
        self.call();self.path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'original_changed'):self.call()
    def test_validation_and_financial_never_use_source_cache(self):
        self.bridge.call('validate',invoice={});self.bridge.call('validate',invoice={});self.bridge.call('financial',invoice={},reference={});self.assertEqual(self.delegate.calls,['validate','validate','financial']);self.assertEqual(self.bridge.hits,0)
    def test_deadline_applies_to_hits_and_failure_is_not_cached(self):
        self.delegate.reply={'status':'bridge_failed'};self.call();self.call();self.assertEqual(len(self.delegate.calls),2)
        self.delegate.reply={'status':'text','text':'source'};self.call();self.delegate.deadline=time.monotonic()-1;self.assertEqual(self.call()['status'],'document_timeout')
    def test_source_mutated_by_reader_is_refused_before_caching(self):
        original=self.delegate.call
        def changed(mode,**values):
            result=original(mode,**values);self.path.write_bytes(b'changed-during-read');return result
        self.delegate.call=changed
        with self.assertRaisesRegex(ValueError,'changed_during_read'):self.call()
        self.assertEqual(self.bridge.cache,{})
    def test_new_document_clears_cache_and_wrong_document_is_refused(self):
        other=Path(self.temp.name)/'other.pdf';other.write_bytes(b'other');self.call()
        with self.assertRaisesRegex(ValueError,'scope_mismatch'):self.bridge.call('ocr',path=str(other))
        self.bridge.begin_document(other);self.bridge.call('text',path=str(other));self.assertEqual(self.delegate.calls,['text','text']);self.assertEqual(self.bridge.hits,0)
if __name__=='__main__':unittest.main()
