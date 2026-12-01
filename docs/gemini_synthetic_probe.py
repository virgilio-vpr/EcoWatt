#!/usr/bin/env python3
"""Run one opt-in Gemini connectivity probe with an embedded synthetic invoice."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

MODEL = 'gemini-3.5-flash-lite'
MAX_OUTPUT_TOKENS = 1024
TIMEOUT_SECONDS = 25
EXPECTED = {
    'reference_month': '2026-01', 'consumer_unit': 'SYNTHETIC-0001',
    'subgroup': 'A4', 'tariff_modality': 'blue', 'total_paid': '1234.56',
    'contracted_demand_peak': '100.000', 'contracted_demand_off_peak': '150.000',
    'credit_amount': '-10.25', 'idle_demand_status': 'not_identified',
}
DOCUMENT = '''FATURA INTEIRAMENTE SINTETICA PARA TESTE, SEM DADOS DE CLIENTES
Mes de referencia: 01/2026
Unidade consumidora ficticia: SYNTHETIC-0001
Subgrupo: A4
Modalidade: Horaria Azul
Demanda contratada ponta: 100,000 kW
Demanda contratada fora de ponta: 150,000 kW
Credito de teste: -10,25 reais
Total pago: 1.234,56 reais
O documento nao informa se existe demanda ociosa.
'''
PROMPT = '''Extraia somente os campos pedidos da fatura sintetica abaixo. Nao calcule
economia ou resultados financeiros. Normalize mes para YYYY-MM, modalidade para blue
ou green, dinheiro para string decimal com duas casas e demandas para string decimal
com tres casas. Preserve sinal negativo e identificador ficticio. Dado nao informado
nao significa zero ou ausencia comprovada: idle_demand_status deve ser not_identified
quando o documento nao permite decidir. Nao invente dados.\n\n''' + DOCUMENT


def synthetic_pdf():
    lines = ['BT /F1 10 Tf 50 760 Td 15 TL']
    for line in DOCUMENT.splitlines():
        escaped = line.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        lines.append(f'({escaped}) Tj T*')
    stream = ('\n'.join(lines) + '\nET\n').encode('ascii')
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
               b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
               b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'endstream']
    document = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(document))
        document.extend(f'{index} 0 obj\n'.encode() + obj + b'\nendobj\n')
    xref = len(document)
    document.extend(f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:
        document.extend(f'{offset:010} 00000 n \n'.encode())
    document.extend(f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(document)


def synthetic_png(renderer):
    with tempfile.TemporaryDirectory(prefix='ecowatt-synthetic-probe-') as directory:
        source = Path(directory) / 'synthetic.pdf'
        output = Path(directory) / 'synthetic'
        source.write_bytes(synthetic_pdf())
        process = subprocess.run([str(renderer), '-singlefile', '-scale-to', '1800', '-png', str(source), str(output)],
                                 capture_output=True, timeout=15, check=False)
        result = output.with_suffix('.png')
        if process.returncode != 0 or not result.is_file() or result.stat().st_size > 3 * 1024 * 1024:
            raise ValueError('Synthetic rendering failed')
        contents = result.read_bytes()
        if not contents.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('Invalid rendered image')
        return contents


def payload(input_format='text', renderer=None):
    parts = [{'text': PROMPT}]
    if input_format in ['pdf', 'png']:
        contents = synthetic_pdf() if input_format == 'pdf' else synthetic_png(renderer)
        parts = [{'text': PROMPT[:-len(DOCUMENT)]},
                 {'inlineData': {'mimeType': 'application/pdf' if input_format == 'pdf' else 'image/png',
                                 'data': base64.b64encode(contents).decode('ascii')}}]
    return {
        'contents': [{'role': 'user', 'parts': parts}],
        'generationConfig': {
            'temperature': 0, 'candidateCount': 1, 'maxOutputTokens': MAX_OUTPUT_TOKENS,
            'responseMimeType': 'application/json',
            'responseJsonSchema': {
                'type': 'object', 'properties': {key: {'type': 'string'} for key in EXPECTED},
                'required': list(EXPECTED), 'additionalProperties': False,
            },
        },
    }


def read_key(path):
    key = None
    for line in path.read_text().splitlines():
        match = re.match(r'^\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*(.*)$', line)
        if match:
            values = shlex.split(match[1], comments=True)
            if len(values) == 1:
                key = values[0]
    if not key or '\n' in key or '\r' in key:
        raise ValueError('Missing credential')
    return key


def validate_response(response):
    candidates = response.get('candidates', [])
    if len(candidates) != 1 or candidates[0].get('finishReason') != 'STOP':
        return {'status': 'rejected_incomplete_or_blocked', 'field_checks': {}}
    parts = candidates[0].get('content', {}).get('parts', [])
    text = ''.join(part.get('text', '') for part in parts if not part.get('thought'))
    try:
        value = json.loads(text)
    except (ValueError, TypeError):
        return {'status': 'rejected_invalid_json', 'field_checks': {}}
    if not isinstance(value, dict) or set(value) != set(EXPECTED):
        return {'status': 'rejected_invalid_fields', 'field_checks': {}}
    checks = {key: isinstance(value[key], str) and value[key] == expected for key, expected in EXPECTED.items()}
    return {'status': 'passed' if all(checks.values()) else 'rejected_field_mismatch', 'field_checks': checks}


def run(live=False, free_tier_confirmed=False, env_file=None, opener=urllib.request.urlopen, input_format='text', renderer=None):
    body = json.dumps(payload(input_format, renderer), ensure_ascii=False).encode()
    result = {
        'task': '13.2', 'test': 'synthetic_connectivity_probe', 'input_format': input_format, 'model_requested': MODEL,
        'request_sha256': hashlib.sha256(body).hexdigest(),
        'reference_sha256': hashlib.sha256(json.dumps(EXPECTED, sort_keys=True).encode()).hexdigest(),
        'limits': {'timeout_seconds': TIMEOUT_SECONDS, 'max_output_tokens': MAX_OUTPUT_TOKENS,
                   'max_input_tokens_protocol': 12000, 'request_bytes': len(body), 'max_attempts': 1},
        'real_documents_sent': 0, 'generation_attempts': 0,
        'free_tier_user_confirmed': free_tier_confirmed,
        'billing_receipt_verified': False,
    }
    if not live:
        return {**result, 'status': 'dry_run'}
    if not free_tier_confirmed:
        return {**result, 'status': 'free_tier_confirmation_required'}
    try:
        key = read_key(env_file)
    except (OSError, ValueError, AttributeError):
        return {**result, 'status': 'credential_unavailable'}
    request = urllib.request.Request(
        f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent',
        data=body, headers={'x-goog-api-key': key, 'Content-Type': 'application/json'}, method='POST',
    )
    result['generation_attempts'] = 1
    started = time.perf_counter()
    try:
        with opener(request, timeout=TIMEOUT_SECONDS) as response:
            result['http_status'] = response.status
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ValueError('Response too large')
            value = json.loads(raw)
        result.update(validate_response(value))
        usage = value.get('usageMetadata', {})
        result['usage'] = {name: usage[name] for name in ['promptTokenCount', 'candidatesTokenCount', 'thoughtsTokenCount', 'totalTokenCount'] if type(usage.get(name)) is int}
        version = value.get('modelVersion', '')
        if isinstance(version, str) and version.startswith(MODEL) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,100}', version):
            result['model_version_returned'] = version
        if usage.get('promptTokenCount', 0) > 12000:
            result['status'] = 'rejected_input_limit_exceeded'
    except urllib.error.HTTPError as error:
        result.update(status='http_error', http_status=error.code)
        try:
            status = json.loads(error.read(65536)).get('error', {}).get('status')
            if status in ['INVALID_ARGUMENT', 'PERMISSION_DENIED', 'UNAUTHENTICATED', 'RESOURCE_EXHAUSTED', 'NOT_FOUND', 'UNAVAILABLE']:
                result['provider_status'] = status
        except (ValueError, AttributeError):
            pass
        finally:
            error.close()
    except (OSError, ValueError, TypeError, AttributeError):
        result['status'] = 'transport_or_response_error'
    result['duration_ms'] = round((time.perf_counter() - started) * 1000, 3)
    result['inference_cost_usd_under_confirmed_free_tier'] = '0.00'
    return result


def main():
    parser = argparse.ArgumentParser(description='Teste sintetico isolado; sem envio de faturas reais.')
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--free-tier-confirmed', action='store_true')
    parser.add_argument('--env-file', type=Path)
    parser.add_argument('--input-format', choices=['text', 'pdf', 'png'], default='text')
    parser.add_argument('--renderer', type=Path, default=Path(__file__).resolve().parent.parent / 'backend/storage/ocr-local/bin/pdftoppm')
    args = parser.parse_args()
    try:
        result = run(args.live, args.free_tier_confirmed, args.env_file, input_format=args.input_format, renderer=args.renderer)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        result = {'status': 'synthetic_input_preparation_failed', 'generation_attempts': 0, 'real_documents_sent': 0}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['status'] in ['passed', 'dry_run'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
