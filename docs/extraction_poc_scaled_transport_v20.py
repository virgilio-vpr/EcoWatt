"""One-use v19 numeric trial: eleven reservations, unchanged cumulative caps, no retry."""

from decimal import Decimal
import copy
import json
from pathlib import Path
import re
import sqlite3
import time

from extraction_poc_corpus import canonical, sha
from extraction_poc_live_v2 import history_digest
from extraction_poc_runtime import StopRun, strict_json, RESERVATION, MODEL
from extraction_poc_provider_evidence_v13 import DiagnosticClient

RECEIPTS=['source_checks','technical_source_checks','identity_source_checks','billing_source_checks',
          'optional_source_checks','ocr_structure_checks','page_source_checks']


class ProtocolLedger:
    def __init__(self,path,plan,run_sha,documents,phase='diagnostic',handoff=None):
        if phase!='diagnostic' or not re.fullmatch('[a-f0-9]{64}',run_sha):
            raise StopRun('unknown_protocol_phase_or_identity')
        if phase=='comparison' and not (handoff or {}).get('validated_fresh_comparison_release'):
            raise StopRun('fresh_comparison_handoff_required')
        self.path=Path(path).resolve(strict=True);self.plan=plan;self.run=run_sha;self.phase=phase
        self.documents={row['id']:row for row in documents};self.initial=plan['ledger_initial']['attempts']
        self.prefix='protocol-v17:'+run_sha+':'
        self.namespace=self.prefix+phase+':'
        self.db=sqlite3.connect(self.path,timeout=10)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            if history_digest(self.db,self.initial)!=plan['initial_rows_sha256']:
                raise StopRun('historical_ledger_changed')
            count=self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
            expected=self.initial if phase=='diagnostic' else handoff['attempts_at_handoff']
            if count!=expected or self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone():
                raise StopRun('initial_ledger_changed_or_interrupted')
            self.db.execute('CREATE TABLE IF NOT EXISTS protocol_events_v20(run TEXT,phase TEXT,event TEXT,payload TEXT,PRIMARY KEY(run,phase,event))')
            if self.db.execute('SELECT 1 FROM protocol_events_v20 WHERE run=? AND phase=? AND event=?',(self.run,self.phase,'claimed')).fetchone():
                raise StopRun('phase_already_claimed_no_resume')
            self.db.execute('INSERT INTO protocol_events_v20 VALUES(?,?,?,?)',(self.run,self.phase,'claimed','{}'))
            self.db.commit()
        except Exception:
            self.db.rollback();self.db.close();raise

    def event(self,name):
        row=self.db.execute('SELECT payload FROM protocol_events_v20 WHERE run=? AND phase=? AND event=?',(self.run,self.phase,name)).fetchone()
        return strict_json(row[0]) if row else None

    def _record(self,name,value):
        self.db.execute('INSERT INTO protocol_events_v20 VALUES(?,?,?,?)',(self.run,self.phase,name,json.dumps(value)))
        self.db.commit()

    def admitted_invoice(self,case,result):
        if (case['id'] not in self.documents or result.get('status')!='extracted'
                or result.get('source_adapter')!='13.2-executor-grounded-v11'
                or not all(result.get(k) for k in RECEIPTS)):
            raise StopRun('guarded_invoice_receipts_required')
        sent=self.db.execute('SELECT result FROM attempts WHERE operation LIKE ? AND method=? ORDER BY id DESC LIMIT 1',(self.namespace+'adaptive:'+case['id']+':invoice:%','generateContent')).fetchone()
        if not sent or not sent[0] or strict_json(sent[0]).get('status')!='generated':
            raise StopRun('successful_invoice_reservation_required')
        self._record('invoice_admitted:'+case['id'],{'invoice_sha256':sha(canonical(result['invoice']))})

    def admitted_pattern(self,case,entry):
        if (case['id'] not in self.documents or case['split']!='generation'
                or self.event('invoice_admitted:'+case['id']) is None
                or entry.get('generation_id')!=case['id']
                or entry.get('admission')!='grounded_generation_roundtrip'
                or not all(entry.get(k) for k in RECEIPTS)):
            raise StopRun('guarded_pattern_roundtrip_receipts_required')
        sent=self.db.execute('SELECT result FROM attempts WHERE operation LIKE ? AND method=? ORDER BY id DESC LIMIT 1',(self.namespace+'adaptive:'+case['id']+':pattern:%','generateContent')).fetchone()
        if not sent or not sent[0] or strict_json(sent[0]).get('status')!='generated':
            raise StopRun('successful_pattern_reservation_required')
        self._record('pattern_admitted:'+case['id'],{'pattern_sha256':sha(canonical(entry['pattern']))})

    def retry_used(self):
        return bool(self.db.execute('SELECT 1 FROM attempts WHERE operation LIKE ? AND operation LIKE ?', (self.prefix+'%','%:retry503')).fetchone())

    def _operation(self,operation,arm,method):
        if method=='models.get' and operation=='live-v2:models.get:'+MODEL+':'+self.run:
            operation='shared_context:model:metadata:'+self.run
        if operation.endswith(':retry503'):raise StopRun('retry_not_authorized_for_numeric_trial')
        parts=operation.split(':');retry=len(parts)==5 and parts[-1]=='retry503'
        if len(parts)!=(5 if retry else 4) or not re.fullmatch('[a-f0-9]{64}',parts[3]) or parts[0]!=arm:
            raise StopRun('unbound_protocol_operation')
        _,doc,stage,_=parts[:4]
        if method=='models.get':
            valid=arm=='shared_context' and doc=='model' and stage=='metadata' and not retry
        elif method=='countTokens':
            valid=arm=='shared_context' and doc in self.documents and stage=='count' and not retry
        else:
            valid=(method=='generateContent' and arm in ['full','adaptive'] and doc in self.documents
                   and stage in ['invoice','pattern'] and (self.phase!='diagnostic' or arm=='adaptive'))
        if not valid:raise StopRun('operation_outside_phase_scope')
        if stage=='pattern' and (arm!='adaptive' or self.documents[doc]['split']!='generation'):
            raise StopRun('pattern_generation_scope_required')
        return operation,doc,stage,retry

    def reserve(self,operation,arm,method):
        relative,doc,stage,retry=self._operation(operation,arm,method)
        operation=self.namespace+relative
        self.db.execute('BEGIN IMMEDIATE')
        try:
            prior=self.db.execute('SELECT id,result FROM attempts WHERE operation=?',(operation,)).fetchone()
            if prior:
                if prior[1] is None:raise StopRun('interrupted_attempt_requires_audit')
                self.db.commit();return prior[0],strict_json(prior[1])
            counts=dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            protocol=self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ?',(self.prefix+'%',)).fetchone()[0]
            own=self.db.execute('SELECT COUNT(*) FROM attempts WHERE operation LIKE ?',(self.namespace+'%',)).fetchone()[0]
            limit=11
            caps=self.plan['proposed_caps']
            if (sum(counts.values())!=self.initial+protocol or protocol>=11 or own>=limit
                    or sum(counts.values())>=min(caps['global'],caps['provider'])
                    or self.db.execute('SELECT 1 FROM flags WHERE name=?',('paused',)).fetchone()
                    or self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone()):
                raise StopRun('persistent_protocol_limit_or_audit_required')
            shared=counts.get('shared_context',0)+(arm=='shared_context')
            if any(counts.get(key,0)+(arm==key)+(shared+1)//2>caps['arm'] for key in ['full','adaptive']):
                raise StopRun('attributed_arm_limit')
            if method=='generateContent':
                prepared=self.db.execute("SELECT COUNT(*) FROM attempts WHERE operation LIKE ? AND method IN ('models.get','countTokens') AND result IS NOT NULL",(self.namespace+'%',)).fetchone()[0]
                complete=self.db.execute("SELECT method,result FROM attempts WHERE operation LIKE ? AND method IN ('models.get','countTokens')",(self.namespace+'%',)).fetchall()
                if prepared!=len(self.documents)+1 or any(strict_json(r[1]).get('status')!=('available' if r[0]=='models.get' else 'counted') for r in complete):
                    raise StopRun('complete_shared_preparation_required')
                group=self.namespace+arm+':'+doc+':'+stage+':'
                bases=self.db.execute('SELECT operation,result,created FROM attempts WHERE operation LIKE ?',(group+'%',)).fetchall()
                if retry:
                    original=self.namespace+relative[:-len(':retry503')]
                    base=next((r for r in bases if r[0]==original),None)
                    value=strict_json(base[1]) if base and base[1] else {}
                    if (self.phase!='diagnostic' or arm!='adaptive' or self.retry_used() or len(bases)!=1
                            or value.get('status')!='http_error' or value.get('http_status')!=503
                            or time.time()-base[2]<15):
                        raise StopRun('single_diagnostic_503_retry_not_eligible')
                elif bases:raise StopRun('stage_already_reserved_payload_change_forbidden')
                if stage=='pattern':
                    required=[key for key,row in self.documents.items() if row['split']=='generation'] if self.phase=='diagnostic' else [doc]
                    if any(self.event('invoice_admitted:'+key) is None for key in required):
                        raise StopRun('complete_guarded_generation_invoices_required')
                if self.phase=='diagnostic' and self.documents[doc]['split']=='development':
                    if any(self.event('pattern_admitted:'+key) is None for key,row in self.documents.items() if row['split']=='generation'):
                        raise StopRun('two_patterns_required_before_development_fallback')
                base_total=self.db.execute("SELECT COUNT(*) FROM attempts WHERE operation LIKE ? AND method='generateContent' AND operation NOT LIKE ?",(self.namespace+'%','%:retry503')).fetchone()[0]
                if not retry and base_total>=(6 if self.phase=='diagnostic' else 126):
                    raise StopRun('phase_base_inference_limit')
            else:
                group=self.namespace+arm+':'+doc+':'+stage+':'
                if self.db.execute('SELECT 1 FROM attempts WHERE operation LIKE ?',(group+'%',)).fetchone():
                    raise StopRun('shared_stage_already_reserved')
            cost=RESERVATION if method=='generateContent' else Decimal(0)
            reserved=sum((Decimal(r[0]) for r in self.db.execute('SELECT reserved_cost FROM attempts')),Decimal(0))
            if reserved+cost>Decimal('15.00'):raise StopRun('api_reservation_limit')
            inserted=self.db.execute('INSERT INTO attempts(operation,arm,method,created,reserved_cost) VALUES(?,?,?,?,?)',(operation,arm,method,time.time(),str(cost)))
            self.db.commit();return inserted.lastrowid,None
        except Exception:
            self.db.rollback();raise

    def finish(self,identifier,result):
        row=self.db.execute('SELECT operation,result FROM attempts WHERE id=? AND id>?',(identifier,self.initial)).fetchone()
        if not row or not row[0].startswith(self.namespace) or row[1] is not None:
            raise StopRun('historical_or_finished_reservation_immutable')
        self.db.execute('UPDATE attempts SET result=? WHERE id=? AND result IS NULL',(json.dumps(result),identifier))
        if result.get('http_status')==429 or result.get('status')=='input_bound_exceeded':
            self.db.execute('INSERT OR REPLACE INTO flags VALUES(?,?)',('paused',str(result.get('http_status') or 'token_bound')))
        self.db.commit()

    def attempts(self):
        rows=self.db.execute('SELECT id,operation,arm,method,created,reserved_cost,result FROM attempts WHERE operation LIKE ? ORDER BY id',(self.namespace+'%',))
        return [dict(zip(['id','operation','arm','method','created','reserved_cost','result'],row[:-1]+(strict_json(row[-1]) if row[-1] else None,))) for row in rows]


class BoundTransport:
    """Canonical operation binding with exactly one transport attempt per stage."""
    def __init__(self,raw):
        self.raw,self.ledger=raw,raw.ledger
        self.deadline=None

    def call(self,operation,arm,method,payload):
        if method=='generateContent':
            purpose,digest=operation.rsplit(':',1)
            run,requested_arm,doc,stage=purpose.split('/')
            if run!=self.ledger.run or requested_arm!=arm:raise StopRun('foreign_stage_purpose')
            relative=f'{arm}:{doc}:{stage}:{digest}'
        else:relative=operation
        self.raw.deadline=self.deadline
        result=self.raw.call(relative,arm,method,payload)
        ids=[r[0] for r in self.ledger.db.execute('SELECT id FROM attempts WHERE operation=?',(self.ledger.namespace+relative,))]
        return {**result,'attempt_ids':ids}

from extraction_poc_scaled_v19 import request_payload, pattern_payload
class StagedClient:
    """Injected transport adapter; no credentials, network opener or live CLI."""
    def __init__(self, call, counted_documents):
        self.call, self.counted_documents = call, counted_documents
        self.deadline = None
        self.journal = []

    def _generate(self, case, part, arm, purpose, pattern):
        if arm not in ['full','adaptive'] or pattern and (arm!='adaptive' or case['split']!='generation'):
            raise StopRun('pattern_generation_scope_required')
        if case['split'] not in ['generation','development']:
            raise StopRun('offline_adapter_generation_development_only')
        counted=self.counted_documents.get(case['asset_sha256'],{})
        if counted.get('status')!='counted' or counted.get('part_sha256')!=sha(canonical(part)):
            raise StopRun('fresh_bound_document_count_required')
        try:
            payload,upper=(pattern_payload if pattern else request_payload)(part,counted['document_tokens'])
        except (KeyError,TypeError,ValueError):
            raise StopRun('stage_input_envelope_exceeded')
        if self.deadline is not None and time.monotonic()>=self.deadline:
            raise StopRun('stage_document_deadline')
        owner=getattr(self.call,'__self__',None)
        if owner is not None and hasattr(owner,'deadline'):
            owner.deadline=self.deadline
        response=self.call(purpose+':'+sha(canonical(payload)),arm,'generateContent',payload)
        self.journal.append(copy.deepcopy(response))
        if self.deadline is not None and time.monotonic()>self.deadline:
            raise StopRun('stage_document_deadline')
        usage=response.get('usage',{})
        ids=response.get('attempt_ids')
        if (not isinstance(ids,list) or not ids or any(type(i) is not int or i<=0 for i in ids) or len(set(ids))!=len(ids)):
            raise StopRun('persistent_stage_receipt_required')
        if response.get('status')!='generated' or response.get('finish_reason')!='STOP':
            raise StopRun('stage_provider_completion_failed')
        if not all(type(usage.get(k)) is int and usage[k]>=0 for k in ['promptTokenCount','candidatesTokenCount']):
            raise StopRun('stage_usage_unavailable')
        thoughts=usage.get('thoughtsTokenCount',0)
        if type(thoughts) is not int or thoughts<0 or usage['promptTokenCount']>12000 or usage['candidatesTokenCount']+thoughts>4000:
            raise StopRun('stage_returned_token_envelope_exceeded')
        return {**response,'input_upper_bound':upper,'stage':'pattern' if pattern else 'invoice'}

    def generate_candidate(self, case, part, pattern, arm, purpose):
        if pattern:
            raise StopRun('joint_invoice_pattern_not_allowed')
        return self._generate(case,part,arm,purpose,False)

    def generate_pattern(self, case, part, arm, purpose):
        return self._generate(case,part,arm,purpose,True)
