"""Offline experimental executor with mandatory bounded v11 source admission."""

import argparse
import copy
import json
from pathlib import Path

from extraction_poc_compare import field_map, normalized_data, pattern_key
from extraction_poc_contract import validate_extraction, validate_invoice
from extraction_poc_corpus import canonical, sha
from extraction_poc_execute_grounded_v9 import grounded_sources as previous_grounded_sources
from extraction_poc_ocr_evidence_v10 import verify_source_receipts
from extraction_poc_native_policy_v11 import selected_sources
from extraction_poc_page_audit_v11 import require_known_source
from extraction_poc_local_v4 import interpret_source
from extraction_poc_patterns import validate_pattern,resolve_idle
from extraction_poc_runtime import StopRun

VERSION = '13.2-executor-grounded-v11'


def sources(path, bridge):
    return selected_sources(path,bridge)


def reject(reason, **details):
    return {'status': 'rejected', 'reason': reason, **details}


def grounded_sources(raw, evidence, bridge, with_pattern=False):
    """Verify OCR geometry receipts before the preserved v9 admission boundary."""
    try:
        invoice = validate_extraction(raw, with_pattern)
        if invoice is None:
            return reject('model_rejected_or_incomplete')
        receipts = verify_source_receipts(evidence)
        page_receipts=[{'mode':mode,**require_known_source(source.get('text'),mode=='ocr')} for mode,source in evidence if source.get('status')=='text']
        checked = previous_grounded_sources(raw, evidence, bridge, with_pattern)
        if checked['status'] == 'extracted':
            checked.update(ocr_structure_checks=receipts,page_source_checks=page_receipts,source_adapter=VERSION)
        return checked
    except (ValueError, TypeError, KeyError, ArithmeticError) as error:
        reason = 'native_ocr_conflict' if str(error) == 'native_ocr_conflict' else 'structure_source_or_contract_validation_failed'
        return reject(reason, diagnostic=str(error)[:160])


def read_local(path, pattern, bridge):
    """Parse both sources before admission; missing native readings may use OCR."""
    evidence = sources(path, bridge)
    parsed, attempts = [], []
    for mode, source in evidence:
        attempt = {'mode': mode, 'source_status': source.get('status')}
        attempts.append(attempt)
        if source.get('status') != 'text':
            continue
        try:
            invoice = interpret_source(source['text'], pattern, mode == 'ocr')
            parsed.append((mode, invoice))
            attempt['parse_status'] = 'parsed'
        except (ValueError, TypeError, KeyError, ArithmeticError) as error:
            attempt.update(parse_status='rejected', reason=str(error)[:160])
    if len(parsed) == 2:
        before, after = (field_map(invoice) for _, invoice in parsed)
        if any(key in after and value != after[key] for key, value in before.items()):
            return reject('native_ocr_conflict', attempts=attempts, llm_used=False)
    for mode, invoice in parsed:
        checked = grounded_sources({'status': 'extracted', 'invoice': invoice}, evidence, bridge)
        if checked.get('reason') == 'native_ocr_conflict':
            return {**checked, 'attempts': attempts, 'llm_used': False}
        if checked['status'] == 'extracted':
            return {**checked, 'method': mode + '_pattern_guarded_v11', 'attempts': attempts, 'llm_used': False}
    return reject('no_valid_local_source', attempts=attempts, llm_used=False)


class GroundedExperiment:
    """Generation, pattern admission, reuse and fallback share guarded boundaries."""

    def __init__(self, data, bridge, runtime, client, code):
        self.data, self.bridge, self.client = data, bridge, client
        self.runtime = Path(runtime)
        self.runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.pattern_path = self.runtime / 'patterns.json'
        if self.pattern_path.exists():
            raise StopRun('fresh_grounded_runtime_required_previous_patterns_preserved')
        self.identity, self.patterns, self.observation = {'code': code}, {}, None

    def allow_case(self,case):
        return case['split'] in ['generation','development']

    def generate(self, case, arm, pattern=False):
        if not self.allow_case(case):
            raise StopRun('generation_development_only')
        response = copy.deepcopy(self.client.generate_candidate(case, self.data.part(case), pattern, arm,
                                    self.identity['code'] + '/' + arm + '/' + case['id']))
        raw = response.pop('value', {})
        result = reject(response['status'])
        if response['status'] == 'generated':
            result = grounded_sources(raw, sources(self.data.path(case), self.bridge), self.bridge, pattern)
        # Scoring is deliberately outside admission and receives no PHP boundary.
        from extraction_poc_metrics_v2 import score_observation
        observed = raw.get('invoice') if isinstance(raw, dict) else None
        normalization='raw_partial_response'
        try:
            shaped=validate_extraction(raw,pattern)
            if shaped is not None:
                observed=resolve_idle(shaped);normalization='schema_and_source_only_idle_resolution'
        except (ValueError,TypeError,KeyError,ArithmeticError):pass
        self.observation = {'prevalidation': score_observation(self.data.references[case['id']]['invoice'], observed),
                            'raw_observation_available': isinstance(observed, dict), 'normalization': normalization}
        if pattern and result['status'] == 'extracted':
            try:
                self.admit_pattern(case, raw['pattern'], result)
                response['pattern_status'] = 'experimental_grounded_roundtrip_verified'
            except (ValueError, TypeError, KeyError, ArithmeticError):
                response['pattern_status'] = 'rejected_untrusted_pattern'
        return {**result, 'generation': response, 'llm_used': True}

    def admit_pattern(self, case, proposal, extracted):
        if (case['split'] != 'generation' or extracted.get('status') != 'extracted'
                or extracted.get('source_adapter') != VERSION or not extracted.get('source_checks') or not extracted.get('technical_source_checks') or not extracted.get('identity_source_checks') or not extracted.get('billing_source_checks') or not extracted.get('optional_source_checks') or not extracted.get('ocr_structure_checks') or not extracted.get('page_source_checks')):
            raise ValueError('grounded_generation_required')
        target = validate_invoice(extracted['invoice'], allow_unresolved=False, from_bridge=True)
        proposal = copy.deepcopy(validate_pattern(proposal))
        checked = read_local(self.data.path(case), proposal, self.bridge)
        if (checked['status'] != 'extracted' or normalized_data(checked['invoice']) != normalized_data(target)
                or sorted(checked['invoice'].get('warnings', [])) != sorted(target.get('warnings', []))):
            raise ValueError('grounded_generation_roundtrip_failed')
        key = pattern_key(proposal)
        self.patterns.setdefault(key, {'pattern': proposal, 'generation_id': case['id'], 'experimental_only': True,
            'admission': 'grounded_generation_roundtrip', 'experiment_code': self.identity['code'],
            'asset_sha256': case['asset_sha256'], 'local_adapter': VERSION,
            'source_checks': checked['source_checks'], 'technical_source_checks': checked['technical_source_checks'], 'identity_source_checks': checked['identity_source_checks'], 'billing_source_checks': checked['billing_source_checks'], 'optional_source_checks': checked['optional_source_checks'], 'ocr_structure_checks': checked['ocr_structure_checks'],'page_source_checks':checked['page_source_checks']})
        self.pattern_path.write_text(json.dumps(self.patterns, indent=2) + '\n')
        return key

    def adaptive(self, case):
        if not self.allow_case(case):
            raise StopRun('generation_development_only')
        if case['split'] == 'generation':
            return self.generate(case, 'adaptive', True)
        successes, attempts = [], []
        for key, entry in self.patterns.items():
            if entry.get('local_adapter') != VERSION or not entry.get('source_checks') or not entry.get('technical_source_checks') or not entry.get('identity_source_checks') or not entry.get('billing_source_checks') or not entry.get('optional_source_checks') or not entry.get('ocr_structure_checks') or not entry.get('page_source_checks'):
                raise StopRun('grounded_pattern_receipt_required')
            checked = read_local(self.data.path(case), entry['pattern'], self.bridge)
            attempts.append({'pattern_id': key, 'status': checked['status'], 'attempts': checked['attempts']})
            if checked.get('reason') == 'native_ocr_conflict':
                return {**checked, 'local_attempts': attempts}
            if checked['status'] == 'extracted':
                successes.append((key, checked))
        if successes and len({sha(canonical(normalized_data(value['invoice']))) for _, value in successes}) == 1:
            key, checked = successes[0]
            return {**checked, 'pattern_id': key, 'local_attempts': attempts}
        return {**self.generate(case, 'adaptive'), 'local_attempts': attempts,
                'fallback_reason': 'unknown_ambiguous_or_insufficient_pattern'}


def main():
    parser = argparse.ArgumentParser(description='Executor candidato v11; chamadas externas desabilitadas.')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    print(json.dumps({'status': 'blocked' if args.execute else 'offline_candidate',
                      'reason': 'new_specific_proposal_and_authorization_required',
                      'external_calls': 0, 'credentials_loaded': False, 'external_execution_enabled': False}))
    return 1 if args.execute else 0


if __name__ == '__main__':
    raise SystemExit(main())
