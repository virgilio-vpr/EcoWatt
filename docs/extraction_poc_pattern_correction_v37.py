#!/usr/bin/env python3
"""Offline semantic candidate; original validators, responses and releases stay frozen."""

import copy
import json
from pathlib import Path

from extraction_poc_compare import GENERATION_SCHEMA
from extraction_poc_contract import (EXTRACTION_SCHEMA, ITEM_SCHEMA, KINDS,
                                     decimal_schema, validate_schema, validate_extraction)
from extraction_poc_correction_v3 import (INSTRUCTION, PATTERN_INSTRUCTION,
                                         diagnose_response)
from extraction_poc_corpus import canonical, sha
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_pattern_transport_v35 import COMPACT
from extraction_poc_patterns import validate_pattern
from extraction_poc_runtime import MAX_OUTPUT, MODEL

VERSION = '13.2-pattern-offline-correction-v37'
LEDGER_SHA = 'f6b31ab8a99ba34afa823cbeb9bedab5311584376a878d39cfffd99102e2e41b'
NO_DMCR = r'(?is)^(?!.*\bDMCR\b).+$'
OPTIONAL_QUANTITY = ['idle_demand', 'other_charge']


def local_schema(with_pattern=False):
    result = copy.deepcopy(GENERATION_SCHEMA if with_pattern else EXTRACTION_SCHEMA)
    invoice = result['properties']['invoice']['anyOf'][0]
    required = copy.deepcopy(ITEM_SCHEMA)
    required['properties']['item_type']['enum'] = [kind for kind in KINDS if kind not in OPTIONAL_QUANTITY]
    required['properties']['quantity'] = decimal_schema(3, 11, False)
    optional = copy.deepcopy(ITEM_SCHEMA)
    optional['properties']['item_type']['enum'] = OPTIONAL_QUANTITY.copy()
    for branch in [required, optional]:
        branch['properties']['source_label']['pattern'] = NO_DMCR
    invoice['properties']['items']['items'] = {'anyOf': [required, optional]}
    if with_pattern:
        pattern = result['properties']['pattern']['anyOf'][0]
        rows = pattern['properties']['rows']['items']['properties']
        rows['item_type']['enum'] = [kind for kind in KINDS if kind not in ['contracted_demand', 'metered_demand']]
        for group in ['rows', 'contracted', 'metered']:
            pattern['properties'][group]['items']['properties']['anchor']['pattern'] = NO_DMCR
    return result


def response_schema(with_pattern=False):
    """Apply advisory guidance after wire conversion; local regex/count guards remain strict."""
    result = wire_schema(local_schema(with_pattern))
    invoice = result['properties']['invoice']['anyOf'][0]
    branches = invoice['properties']['items']['items']['anyOf']
    for branch in branches:
        fields = branch['properties']
        fields['quantity']['description'] = (
            'String decimal com 3 casas, leitura observada obrigatoria. Nunca null para contratada, '
            'memoria tecnica, demanda faturada, consumo, ultrapassagem ou reativos. '
            'Null permitido somente em idle_demand/other_charge sem quantidade visivel.')
        fields['source_label']['description'] = (
            'Somente rotulo, sem leituras nem identificador. DMCR e proibido como item; '
            'a nota tecnica nao tem representacao como terceira leitura neste DTO.')
        fields['time_slot']['description'] = (
            'metered_demand somente peak/off_peak, inclusive em Verde; INDU tecnico '
            'nao e natureza reativa. unresolved somente em demanda ociosa sem posto.')
    if with_pattern:
        pattern = result['properties']['pattern']['anyOf'][0]
        for group in ['rows', 'contracted', 'metered']:
            pattern['properties'][group]['items']['properties']['anchor']['description'] = (
                'Ancora textual observada, sem valores variaveis. Nunca DMCR. '
                'rows somente cobrancas; contratada e leituras pertencem a contracted/metered.')
    return result


def request_payload(part, with_pattern=False):
    instruction = PATTERN_INSTRUCTION if with_pattern else INSTRUCTION
    return {'contents': [{'role': 'user', 'parts': [{'text': instruction + COMPACT}, copy.deepcopy(part)]}],
            'generationConfig': {'temperature': 0, 'candidateCount': 1,
                                 'maxOutputTokens': MAX_OUTPUT,
                                 'responseMimeType': 'application/json',
                                 'responseJsonSchema': response_schema(with_pattern)}}


def validate_response(value, with_pattern=False):
    """Stricter candidate gate only; never alter a field to obtain acceptance."""
    # The frozen invoice schema validator has no boolean vocabulary; pattern.short
    # remains checked by validate_pattern, which already validates its exact bool type.
    invoice = validate_extraction(value, with_pattern)
    validate_schema({key: value[key] for key in ['status', 'invoice']}, local_schema(False))
    if invoice is not None and with_pattern:
        if not isinstance(value['pattern'], dict):
            raise ValueError('missing_extracted_pattern')
        validate_pattern(value['pattern'])
        pattern_schema = local_schema(True)['properties']['pattern']['anyOf'][0]
        for group in ['rows', 'contracted', 'metered']:
            fields = pattern_schema['properties'][group]['items']['properties']
            for row in value['pattern'][group]:
                validate_schema(row['anchor'], fields['anchor'])
                if group == 'rows':
                    validate_schema(row['item_type'], fields['item_type'])
    return invoice


class CandidateClient:
    """Payload adapter for an explicitly injected, separately authorized finite transport."""
    def __init__(self, transport):
        self.transport = transport

    def generate_candidate(self, case, part, pattern, arm, purpose):
        if case.get('split') not in ['generation', 'development']:
            raise ValueError('generation_development_only')
        payload = request_payload(part, pattern)
        identity = sha(canonical(payload))
        count = self.transport.call(self.transport.prefix + 'count:' + identity,
                                    'shared_context', 'countTokens',
                                    {'generateContentRequest': {'model': 'models/' + MODEL, **payload}})
        tokens = count.get('document_tokens')
        if count.get('status') != 'counted' or type(tokens) is not int or not 0 <= tokens <= 12000:
            return {'status': 'rejected_token_count_unavailable', 'context': count}
        reply = copy.deepcopy(self.transport.call(self.transport.prefix + 'generate:' + identity,
                                                  arm, 'generateContent', payload))
        reply.update(request_sha256=identity, context=count)
        if reply.get('status') == 'generated':
            try:
                validate_response(reply.get('value'), pattern)
            except (ValueError, TypeError, KeyError, ArithmeticError):
                reply['status'] = 'rejected_v37_contract'
                reply['local_errors'] = diagnose_response(reply.get('value'), pattern)
        return reply


def prepare(root):
    root = Path(root)
    ledger = root / 'backend/storage/app/private/phase-13.2/usage.sqlite'
    if sha(ledger.read_bytes()) != LEDGER_SHA:
        raise ValueError('v37_initial_ledger_changed')
    # No provider, credential reader or live execution path is constructed here.
    return {'version': VERSION, 'status': 'offline_candidate_not_authorized',
            'external_calls': 0, 'credentials_loaded': False, 'execution_authorized': False,
            'fresh_complete_request_count_required': True,
            'provider_grammar_compatibility_verified': False,
            'input_tokens_measured': False, 'max_input': 12000, 'max_output': 4000,
            'local_schema_sha256': sha(canonical(local_schema(True))),
            'wire_schema_sha256': sha(canonical(response_schema(True))),
            'instruction_sha256': sha((PATTERN_INSTRUCTION + COMPACT).encode()),
            'ledger_sha256': LEDGER_SHA,
            'architecture_approved': False, 'task_13_2_complete': False, 'advance_13_3': False}


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Preparação exclusivamente offline v37.')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if args.execute:
        print(json.dumps({'status': 'blocked', 'reason': 'new_specific_plan_and_authorization_required',
                          'external_calls': 0, 'credentials_loaded': False}))
        raise SystemExit(1)
    print(json.dumps(prepare(Path(__file__).resolve().parent.parent), ensure_ascii=False, indent=2))
