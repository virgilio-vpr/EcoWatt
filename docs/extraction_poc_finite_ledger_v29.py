"""One-use diagnostic reservation; append new attempts, never reset historical rows."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from extraction_poc_live_v2 import history_digest
from extraction_poc_completion_budget_v28 import approved_caps

INITIAL=568
INITIAL_SHA='ab786579a132e7c2b959959e5cc91a5ae41289ae3e6df59f093a4e08cfab1b58'


def plan_id(plan):return hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def execution_gate(root,plan):
    root=Path(root);path=root/'docs/phase-13.2-diagnostic-execution-authorization-v29.json'
    if not path.is_file():raise ValueError('specific_diagnostic_execution_authorization_required_before_credentials')
    auth=json.loads(path.read_text())
    if (auth.get('authorized_by')!='user' or not auth.get('user_message') or auth.get('plan_sha256')!=plan_id(plan)
            or auth.get('max_new_requests')!=33 or auth.get('free_tier_only') is not True
            or auth.get('synthetic_only') is not True or auth.get('retry_authorized') is not False
            or auth.get('comparison_authorized') is not False or auth.get('paid_service_authorized') is not False):
        raise ValueError('diagnostic_execution_authorization_invalid')
    return auth


class FiniteLedger:
    def __init__(self,root,path,plan,fixture=False):
        self.root=Path(root);self.path=Path(path).resolve(strict=True);self.plan=plan
        self.fixture=self.path!=(self.root/'backend/storage/app/private/phase-13.2/usage.sqlite').resolve(strict=True)
        real=(self.root/'backend/storage/app/private/phase-13.2/usage.sqlite').resolve(strict=True)
        if self.path==real:execution_gate(self.root,plan)
        elif not fixture or not self.path.is_relative_to(Path('/tmp')):raise ValueError('fixture_ledger_must_be_temporary')
        if approved_caps(self.root)!={'global_provider':1100,'arm':600}:raise ValueError('approved_caps_required')
        if plan.get('max_new_requests')!=33 or len(plan.get('operations',[]))!=33:raise ValueError('finite_plan_invalid')
        if len(set(plan['operations']))!=33:raise ValueError('duplicate_plan_operation')
        cells=plan.get('matrix_cells',[])
        if len(cells)!=16 or len(set(cells))!=16 or plan['operations']!=['metadata']+[c+suffix for c in cells for suffix in [':count',':generate']]:raise ValueError('finite_stage_shape_changed')
        self.prefix='diagnostic-v29:'+plan_id(plan)+':'
        self.flag=self.prefix+'state'
        self.db=sqlite3.connect(self.path,timeout=10);self.path.chmod(0o600)
        try:
            self.db.execute('BEGIN IMMEDIATE')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?',(self.flag,)).fetchone():raise ValueError('diagnostic_authorization_consumed')
            if hashlib.sha256(self.path.read_bytes()).hexdigest()!=INITIAL_SHA:raise ValueError('initial_ledger_file_changed')
            if self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]!=INITIAL:raise ValueError('initial_ledger_count_changed')
            if self.db.execute('SELECT 1 FROM attempts WHERE result IS NULL').fetchone():raise ValueError('ledger_has_pending_attempt')
            if self.db.execute('SELECT 1 FROM flags WHERE name=?',('paused',)).fetchone():raise ValueError('ledger_paused')
            self.historical=history_digest(self.db,INITIAL)
            self.db.execute('INSERT INTO flags(name,value) VALUES(?,?)',(self.flag,json.dumps({'next':0,'pending':None,'consumed':False})))
            self.db.commit()
        except BaseException:
            if self.db.in_transaction:self.db.rollback()
            self.db.close();raise
    def _state(self):return json.loads(self.db.execute('SELECT value FROM flags WHERE name=?',(self.flag,)).fetchone()[0])
    def _save(self,state):self.db.execute('UPDATE flags SET value=? WHERE name=?',(json.dumps(state),self.flag))
    def reserve(self,operation,method):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state=self._state()
            if state['consumed'] or state['pending'] is not None:raise ValueError('phase_consumed_or_pending')
            if state['next']>=33 or self.plan['operations'][state['next']]!=operation:raise ValueError('operation_outside_finite_order')
            expected='models.get' if operation=='metadata' else 'countTokens' if operation.endswith(':count') else 'generateContent'
            if method!=expected:raise ValueError('operation_method_conflict')
            if history_digest(self.db,INITIAL)!=self.historical:raise ValueError('historical_rows_changed')
            total=self.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
            by=dict(self.db.execute('SELECT arm,COUNT(*) FROM attempts GROUP BY arm'))
            common=(by.get('shared_context',0)+1)//2
            if total>=1100 or by.get('full',0)+common+1>600 or by.get('adaptive',0)+common>600:raise ValueError('approved_cap_exceeded')
            cost=Decimal('0.0136') if method=='generateContent' else Decimal(0)
            reserved=sum((Decimal(row[0]) for row in self.db.execute('SELECT reserved_cost FROM attempts')),Decimal(0))
            if reserved+cost>Decimal('15'):raise ValueError('api_equivalent_reserve_exceeded')
            cursor=self.db.execute('INSERT INTO attempts(operation,arm,method,created,reserved_cost) VALUES(?,?,?,?,?)',
                                   (self.prefix+operation,'full',method,time.time(),str(cost)))
            state['pending']=cursor.lastrowid;self._save(state);self.db.commit();return cursor.lastrowid
        except BaseException:
            if self.db.in_transaction:self.db.rollback()
            self.consume()
            raise
    def finish(self,identifier,result):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            state=self._state()
            if state['pending']!=identifier or identifier<=INITIAL:raise ValueError('attempt_not_owned')
            if type(result.get('success')) is not bool:raise ValueError('finish_requires_explicit_success')
            cursor=self.db.execute('UPDATE attempts SET result=? WHERE id=? AND id>? AND operation=? AND result IS NULL',
                                   (json.dumps(result),identifier,INITIAL,self.prefix+self.plan['operations'][state['next']]))
            if cursor.rowcount!=1:raise ValueError('new_attempt_result_not_writable')
            state['next']+=1;state['pending']=None
            if not result['success'] or state['next']==33:state['consumed']=True
            self._save(state);self.db.commit()
        except BaseException:
            if self.db.in_transaction:self.db.rollback()
            raise
    def consume(self):
        self.db.execute('BEGIN IMMEDIATE');state=self._state();state['consumed']=True;self._save(state);self.db.commit()
    def close(self):self.db.close()
