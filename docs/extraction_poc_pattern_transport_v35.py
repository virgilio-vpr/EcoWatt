"""Bounded v35 response capture before normalization; no retries or admission repair."""

import hashlib
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

from extraction_poc_corpus import canonical, sha
from extraction_poc_compare import GENERATION_SCHEMA, PATTERN_INSTRUCTION
from extraction_poc_runtime import EXTRACTION_SCHEMA, INSTRUCTION
from extraction_poc_diagnostic_transport_v29 import usage_bound
from extraction_poc_live_schema_v2 import wire_schema
from extraction_poc_runtime import Gemini, MAX_INPUT, MAX_OUTPUT, MODEL, strict_json

COMPACT = '\nResponda em JSON compacto, sem indentacao nem espacos dispensaveis fora das strings. Preserve todos os campos, itens, valores e evidencias exigidos; nao abrevie rotulos nem omita conteudo para caber. Se nao puder extrair, use a rejeicao prevista no contrato.'
BODY_LIMIT = 1024 * 1024


def request_payload(part, instruction, schema):
    return {'contents': [{'role': 'user', 'parts': [{'text': instruction + COMPACT}, part]}],
            'generationConfig': {'temperature': 0, 'candidateCount': 1,
                                 'maxOutputTokens': MAX_OUTPUT,
                                 'responseMimeType': 'application/json',
                                 'responseJsonSchema': wire_schema(schema)}}


def normalize(value):
    """Always return termination metadata, including for incomplete/blocked JSON."""
    if not isinstance(value, dict):
        return {'status': 'rejected_outer_json_type'}
    candidates = value.get('candidates', [])
    if not isinstance(candidates, list):
        return {'status': 'rejected_candidate_shape', 'candidate_count': None}
    reasons = [candidate.get('finishReason') if isinstance(candidate, dict) else None
               for candidate in candidates]
    feedback = value.get('promptFeedback', {})
    result = {'status': 'rejected_incomplete_or_blocked', 'candidate_count': len(candidates),
              'finish_reasons': reasons,
              'block_reason': feedback.get('blockReason') if isinstance(feedback, dict) else None,
              'model_version': value.get('modelVersion')}
    try:
        result['usage'] = usage_bound(value.get('usageMetadata', {}))
    except (ValueError, TypeError, AttributeError):
        result['status'] = 'rejected_usage_metadata'
        return result
    usage = result['usage']
    if (type(usage['input_tokens']) is not int or usage['input_tokens'] < 0
            or type(usage['output_including_thinking_bound']) is not int):
        result['status'] = 'rejected_usage_metadata'
        return result
    if usage['input_tokens'] > MAX_INPUT or usage['output_including_thinking_bound'] > MAX_OUTPUT:
        result['status'] = 'rejected_token_envelope'
        return result
    if result['block_reason']:
        return result
    if len(candidates) != 1 or reasons != ['STOP']:
        return result
    try:
        parts = candidates[0]['content']['parts']
        if not isinstance(parts, list) or any(not isinstance(p, dict) for p in parts):
            raise ValueError('invalid_parts')
        text = ''.join(p['text'] for p in parts if not p.get('thought') and 'text' in p)
        result['value'] = strict_json(text)
    except (ValueError, KeyError, TypeError, RecursionError):
        result['status'] = 'rejected_candidate_json'
        return result
    if not isinstance(result['model_version'], str) or not result['model_version'].startswith(MODEL):
        result.pop('value', None)
        result['status'] = 'rejected_model_version'
        return result
    result['status'] = 'generated'
    return result


class CapturingGemini(Gemini):
    def __init__(self, ledger, env_file, plan, runtime, opener=None, fixture_key=None):
        # The ledger enforces the specific authorization before this constructor is reached.
        if fixture_key is None:
            if getattr(ledger, 'fixture', False):
                raise ValueError('fixture_requires_injected_transport')
            super().__init__(ledger, env_file, True, opener=opener)
        else:
            if opener is None or not getattr(ledger, 'fixture', False):
                raise ValueError('fixture_key_requires_temporary_ledger_and_injected_transport')
            self.ledger, self.key, self.opener = ledger, fixture_key, opener
            self.interval, self.previous, self.deadline = 0, 0, None
        self.prefix = ledger.prefix
        self.plan = plan
        self.runtime = Path(runtime)
        if self.runtime.is_symlink() or self.runtime.stat().st_mode & 0o077:
            raise ValueError('private_runtime_required')
        self.sent = 0

    def _capture(self, identifier, raw):
        # Never persist an echoed credential, even in the private evidence directory.
        if self.key and self.key.encode() in raw:
            raise ValueError('credential_echo_refused')
        name = 'provider-response-' + str(identifier) + '.bin'
        target = self.runtime / name
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return {'private_response_file': name, 'response_sha256': hashlib.sha256(raw).hexdigest(),
                'response_bytes': len(raw)}

    def call(self, operation, arm, method, payload):
        identifier, cached = self.ledger.reserve(operation, arm, method)
        if cached is not None:
            raise ValueError('v35_fresh_count_required')
        result = {'status': 'transport_error', 'method': method, 'external_request_sent': False}
        start = time.monotonic()
        try:
            wait = max(0, self.interval - (time.monotonic() - self.previous))
            if self.deadline is not None and time.monotonic() + wait >= self.deadline:
                raise TimeoutError('document_deadline_before_send')
            if wait:
                time.sleep(wait)
            self.previous = time.monotonic()
            request = urllib.request.Request(
                'https://generativelanguage.googleapis.com/v1beta/models/' + MODEL + ':' + method,
                data=json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode(),
                headers={'x-goog-api-key': self.key, 'Content-Type': 'application/json'}, method='POST')
            timeout = min(25, max(0.01, self.deadline - time.monotonic())) if self.deadline else 25
            self.sent += 1
            result['external_request_sent'] = True
            try:
                response = self.opener(request, timeout=timeout)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                raw, status = response.read(BODY_LIMIT + 1), response.code if isinstance(response, urllib.error.HTTPError) else response.status
            result['http_status'] = status
            # Capture even an oversized/invalid/error body, bounded to BODY_LIMIT + 1 bytes.
            result.update(self._capture(identifier, raw))
            if len(raw) > BODY_LIMIT:
                result['status'] = 'rejected_response_size'
            elif status != 200:
                result['status'] = 'http_error'
            else:
                try:
                    value = strict_json(raw)
                except (ValueError, RecursionError):
                    result['status'] = 'rejected_outer_json'
                else:
                    if method == 'countTokens':
                        tokens = value.get('totalTokens') if isinstance(value, dict) else None
                        result.update(status='counted' if type(tokens) is int and 0 <= tokens <= MAX_INPUT else 'rejected_input_count',
                                      document_tokens=tokens)
                    else:
                        result.update(normalize(value))
        except (OSError, ValueError, TypeError, AttributeError):
            # Only a fixed classification is persisted; exception text may contain secrets.
            result['status'] = 'transport_or_capture_error'
        finally:
            result['duration_ms'] = round((time.monotonic() - start) * 1000, 3)
            self.ledger.finish(identifier, result)
        return result

    def generate_candidate(self, case, part, pattern, arm, purpose):
        return self.generate(case, part, PATTERN_INSTRUCTION if pattern else INSTRUCTION,
                             GENERATION_SCHEMA if pattern else EXTRACTION_SCHEMA, arm, purpose)

    def generate(self, case, part, instruction, schema, arm, purpose):
        payload = request_payload(part, instruction, schema)
        identity = sha(canonical(payload))
        # Count the complete request, rather than the document alone or a historical context count.
        count = self.call(self.prefix + 'count:' + identity, 'shared_context', 'countTokens',
                          {'generateContentRequest': {'model': 'models/' + MODEL, **payload}})
        if count['status'] != 'counted':
            return {'status': 'rejected_token_count_unavailable', 'context': count}
        response = self.call(self.prefix + 'generate:' + identity, arm, 'generateContent', payload)
        return {**response, 'request_sha256': identity, 'context': count}
