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
from datetime import datetime, timezone
from pathlib import Path

ENDPOINT = 'https://openrouter.ai/api/v1/chat/completions'
MODEL = 'openai/gpt-6-luna'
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--key-env', default='OPENAI_API_KEY')
    args = parser.parse_args()

    key = os.environ.get(args.key_env)
    if not key:
        raise SystemExit(f'{args.key_env} is not set')

    request_obj = {
        'model': MODEL,
        'temperature': 0,
        'max_tokens': 1,
        'messages': [{'role': 'user', 'content': 'preflight'}],
    }
    request_bytes = json.dumps(request_obj, separators=(',', ':'), sort_keys=True).encode()
    request = urllib.request.Request(
        ENDPOINT,
        data=request_bytes,
        method='POST',
        headers={
            'Authorization': f'Bearer {key}',
            'Content-Type': 'application/json',
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
            reason = response.reason
            headers = [(k, v) for k, v in response.headers.items() if k.lower() not in OMITTED_CREDENTIAL_LIKE_HEADERS]
            body = response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        reason = exc.reason
        headers = [(k, v) for k, v in exc.headers.items() if k.lower() not in OMITTED_CREDENTIAL_LIKE_HEADERS]
        body = exc.read()

    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / 'response-body.bin').write_bytes(body)
    (out / 'request-body.json').write_bytes(request_bytes)
    metadata = {
        'schema': 'mumei-audit-consumer-pilot.openrouter-preflight-capture/v0',
        'captured_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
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
        'response_body_sha256': sha_bytes(body),
        'response_body_bytes': len(body),
        'boundary': 'new raw-response-body capture only; credential-like headers are omitted; not evidence about historical preflights whose response bytes were never recorded',
    }
    (out / 'metadata.json').write_text(json.dumps(metadata, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'http_status': status, 'response_body_sha256': metadata['response_body_sha256']}, sort_keys=True))


if __name__ == '__main__':
    main()
