#!/usr/bin/env python3
"""Capture one raw OpenRouter chat-completion preflight response.

This records a new probe only. It cannot retroactively establish historical
preflight bytes that were deliberately not recorded. The API key is read from
the environment, never printed and never written to artifacts.
"""
import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ENDPOINT = 'https://openrouter.ai/api/v1/chat/completions'
MODEL = 'openai/gpt-6-luna'
PRODUCER_SCRIPT_SHA256 = '876c3a9f5a956917bb49d0d07a2ab966c504e0f011d2b0f2d13fe51a6851eb03'
PRODUCER_SCRIPT_SOURCE = {
    'repo': 'mumei-lang/mumei-demo',
    'commit': '9de2528ba8c35f75c58ce8b61b364975ffda7ca8',
    'path': 'scripts/capture_openrouter_preflight.py',
}
OMITTED_CREDENTIAL_LIKE_HEADERS = {
    'authorization',
    'proxy-authorization',
    'set-cookie',
    'cookie',
    'payment-receipt',
    'payment-response',
    'x-api-key',
}


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def consumer_request_bytes():
    request_obj = {
        'model': MODEL,
        'temperature': 0,
        'max_tokens': 1,
        'messages': [{'role': 'user', 'content': 'preflight'}],
    }
    return json.dumps(request_obj, separators=(',', ':'), sort_keys=True).encode()


def producer_preflight_request_bytes(model=MODEL):
    # Byte-compatible with mumei-demo capture_openrouter_preflight._request_body
    # followed by json.dumps(body).encode() when one attempt drops nothing.
    request_obj = {
        'model': model,
        'messages': [{'role': 'user', 'content': 'Reply with JSON only: {"ok": true}.'}],
        'temperature': 0,
        'seed': 0,
        'max_tokens': 32,
        'response_format': {'type': 'json_object'},
        'usage': {'include': True},
    }
    return json.dumps(request_obj).encode()


def request_bytes_for_shape(shape):
    if shape == 'consumer-minimal':
        return consumer_request_bytes()
    if shape == 'producer-preflight-v0':
        return producer_preflight_request_bytes()
    raise ValueError('unknown request shape')


def write_bytes_once(path, payload):
    try:
        with path.open('xb') as fh:
            fh.write(payload)
    except FileExistsError:
        raise FileExistsError(f'refusing to overwrite existing evidence file: {path}') from None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--key-env', default='OPENAI_API_KEY')
    parser.add_argument('--request-shape', choices=['consumer-minimal', 'producer-preflight-v0'], default='consumer-minimal')
    args = parser.parse_args()

    key = os.environ.get(args.key_env)
    if not key:
        raise SystemExit(f'{args.key_env} is not set')

    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    for name in ['metadata.json', 'request-body.json', 'response-body.bin']:
        if (out / name).exists():
            raise SystemExit(f'refusing to overwrite existing evidence file: {out / name}')

    request_bytes = request_bytes_for_shape(args.request_shape)
    request = urllib.request.Request(
        ENDPOINT,
        data=request_bytes,
        method='POST',
        headers={
            'Authorization': f'Bearer {key}',
            'Content-Type': 'application/json',
        },
    )
    secret_header_echoed = False
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
            reason = response.reason
            raw_headers = [(k, v) for k, v in response.headers.items() if k.lower() not in OMITTED_CREDENTIAL_LIKE_HEADERS]
            body = response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        reason = exc.reason
        raw_headers = [(k, v) for k, v in exc.headers.items() if k.lower() not in OMITTED_CREDENTIAL_LIKE_HEADERS]
        body = exc.read()

    headers = []
    for name, value in raw_headers:
        if key in value:
            secret_header_echoed = True
        else:
            headers.append((name, value))
    secret_echoed = key.encode() in body or secret_header_echoed
    schema = 'mumei-audit-consumer-pilot.openrouter-preflight-capture/v0'
    boundary = 'new raw-response-body capture only; credential-like headers are omitted; not evidence about historical preflights whose response bytes were never recorded'
    if args.request_shape == 'producer-preflight-v0':
        schema = 'mumei-audit-consumer-pilot.openrouter-producer-shape-preflight-capture/v0'
        boundary = 'new exact-producer-shape raw-response-body capture only; credential-like headers are omitted; one probe does not establish universal provider behavior, historical preflights, audit SDK behavior, per-call wire completeness, or network authenticity'

    write_bytes_once(out / 'request-body.json', request_bytes)
    response_body_written = not secret_echoed
    if response_body_written:
        write_bytes_once(out / 'response-body.bin', body)
    metadata = {
        'schema': schema,
        'captured_at': datetime.now(UTC).isoformat().replace('+00:00', 'Z'),
        'endpoint': ENDPOINT,
        'method': 'POST',
        'model': MODEL,
        'temperature': 0,
        'key_env': args.key_env,
        'key_present': True,
        'request_body_sha256': sha_bytes(request_bytes),
        'request_body_bytes': len(request_bytes),
        'http_status': status,
        'http_reason': reason,
        'response_headers': headers,
        'response_body_sha256': sha_bytes(body) if response_body_written else None,
        'response_body_bytes': len(body) if response_body_written else 0,
        'boundary': boundary,
    }
    if args.request_shape == 'producer-preflight-v0':
        metadata['request_shape'] = args.request_shape
        metadata['producer_script_sha256'] = PRODUCER_SCRIPT_SHA256
        metadata['producer_script_source'] = PRODUCER_SCRIPT_SOURCE
    if secret_echoed:
        metadata['error'] = 'provider credential echo; response body withheld'
    write_bytes_once(out / 'metadata.json', (json.dumps(metadata, indent=2, sort_keys=True) + '\n').encode())
    print(json.dumps({'http_status': status, 'response_body_sha256': metadata['response_body_sha256'], 'secret_echoed': secret_echoed}, sort_keys=True))
    if secret_echoed:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
