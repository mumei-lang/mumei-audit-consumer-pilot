import hashlib
import io
import json
import sys
import urllib.request

import pytest

import scripts.capture_openrouter_preflight as cap

SENTINEL_KEY = 'sk-test-sentinel-never-real'


class FakeHeaders:
    def __init__(self, rows):
        self.rows = rows

    def items(self):
        return self.rows


class FakeResponse:
    def __init__(self, body, status=200, reason='OK', headers=None):
        self.body = body
        self.status = status
        self.reason = reason
        self.headers = FakeHeaders(headers or [('x-generation-id', 'gen-test')])

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


def run_main(monkeypatch, tmp_path, body=b'{"id":"gen-test"}', shape='consumer-minimal', headers=None):
    requests = []

    def opener(request, timeout):
        requests.append(request)
        return FakeResponse(body, headers=headers)

    monkeypatch.setattr(urllib.request, 'urlopen', opener)
    monkeypatch.setenv('OPENROUTER_API_KEY', SENTINEL_KEY)
    monkeypatch.setattr(sys, 'argv', [
        'capture_openrouter_preflight.py',
        '--output-dir', str(tmp_path),
        '--key-env', 'OPENROUTER_API_KEY',
        '--request-shape', shape,
    ])
    cap.main()
    return requests


def test_producer_shape_request_bytes_exact():
    raw = cap.producer_preflight_request_bytes()
    assert len(raw) == 233
    assert hashlib.sha256(raw).hexdigest() == 'ac81db4f02badd614df8edd70d93e176684163ede22b51ab15474887a91b5ce5'
    text = raw.decode()
    assert text.startswith('{"model": "openai/gpt-6-luna", "messages":')
    assert '"seed": 0' in text
    assert '"max_tokens": 32' in text
    assert '"response_format": {"type": "json_object"}' in text
    assert '"usage": {"include": true}' in text


def test_consumer_shape_request_bytes_unchanged():
    raw = cap.consumer_request_bytes()
    assert len(raw) == 111
    assert hashlib.sha256(raw).hexdigest() == '62ba8b66f943565f6c25c0a027b1da60bb835b4c7e023e988489b0eebc7199e2'


def test_unknown_shape_rejected():
    with pytest.raises(ValueError, match='unknown request shape'):
        cap.request_bytes_for_shape('other')


def test_write_bytes_once_refuses_overwrite(tmp_path):
    path = tmp_path / 'x'
    cap.write_bytes_once(path, b'one')
    with pytest.raises(FileExistsError):
        cap.write_bytes_once(path, b'two')
    assert path.read_bytes() == b'one'


def test_main_producer_shape_writes_exact_metadata(monkeypatch, tmp_path):
    requests = run_main(
        monkeypatch,
        tmp_path,
        body=b'{"id":"gen-test","object":"chat.completion","choices":[{}]}',
        shape='producer-preflight-v0',
    )
    assert len(requests) == 1
    expected = cap.producer_preflight_request_bytes()
    assert requests[0].data == expected
    assert (tmp_path / 'request-body.json').read_bytes() == expected
    metadata = json.loads((tmp_path / 'metadata.json').read_text())
    assert metadata['schema'] == 'mumei-audit-consumer-pilot.openrouter-producer-shape-preflight-capture/v0'
    assert metadata['request_shape'] == 'producer-preflight-v0'
    assert metadata['request_body_sha256'] == hashlib.sha256(expected).hexdigest()
    assert metadata['request_body_bytes'] == len(expected)
    assert metadata['producer_script_sha256'] == cap.PRODUCER_SCRIPT_SHA256
    assert metadata['producer_script_source']['repo'] == 'mumei-lang/mumei-demo'
    assert SENTINEL_KEY not in (tmp_path / 'metadata.json').read_text()
    assert SENTINEL_KEY not in (tmp_path / 'response-body.bin').read_text()


def test_secret_echo_withholds_response_body(monkeypatch, tmp_path):
    body = json.dumps({'id': 'gen-leak', 'echo': SENTINEL_KEY}).encode()
    requests = []

    def opener(request, timeout):
        requests.append(request)
        return FakeResponse(body)

    monkeypatch.setattr(urllib.request, 'urlopen', opener)
    monkeypatch.setenv('OPENROUTER_API_KEY', SENTINEL_KEY)
    monkeypatch.setattr(sys, 'argv', [
        'capture_openrouter_preflight.py',
        '--output-dir', str(tmp_path),
        '--key-env', 'OPENROUTER_API_KEY',
    ])
    with pytest.raises(SystemExit) as exc:
        cap.main()
    assert exc.value.code == 2
    assert len(requests) == 1
    assert not (tmp_path / 'response-body.bin').exists()
    metadata = (tmp_path / 'metadata.json').read_text()
    assert 'withheld' in metadata
    assert SENTINEL_KEY not in metadata


def test_existing_output_fails_before_network(monkeypatch, tmp_path):
    (tmp_path / 'request-body.json').write_bytes(b'old')
    called = False

    def opener(_request, timeout):
        nonlocal called
        called = True
        return FakeResponse(b'{}')

    monkeypatch.setattr(urllib.request, 'urlopen', opener)
    monkeypatch.setenv('OPENROUTER_API_KEY', SENTINEL_KEY)
    monkeypatch.setattr(sys, 'argv', [
        'capture_openrouter_preflight.py',
        '--output-dir', str(tmp_path),
        '--key-env', 'OPENROUTER_API_KEY',
    ])
    with pytest.raises(SystemExit):
        cap.main()
    assert called is False
    assert (tmp_path / 'request-body.json').read_bytes() == b'old'


def test_http_error_still_writes_nonsecret_response(monkeypatch, tmp_path):
    payload = b'{"error":{"message":"bad request"}}'
    requests = []

    def opener(request, timeout):
        requests.append(request)
        raise urllib.error.HTTPError(cap.ENDPOINT, 400, 'Bad Request', FakeHeaders([]), io.BytesIO(payload))

    monkeypatch.setattr(urllib.request, 'urlopen', opener)
    monkeypatch.setenv('OPENROUTER_API_KEY', SENTINEL_KEY)
    monkeypatch.setattr(sys, 'argv', [
        'capture_openrouter_preflight.py',
        '--output-dir', str(tmp_path),
        '--key-env', 'OPENROUTER_API_KEY',
    ])
    cap.main()
    assert len(requests) == 1
    assert (tmp_path / 'response-body.bin').read_bytes() == payload
    metadata = json.loads((tmp_path / 'metadata.json').read_text())
    assert metadata['http_status'] == 400
    assert metadata['http_reason'] == 'Bad Request'


def test_secret_echo_header_is_omitted_and_response_withheld(monkeypatch, tmp_path):
    body = b'{"id":"gen-no-body-echo"}'
    requests = []

    def opener(request, timeout):
        requests.append(request)
        return FakeResponse(body, headers=[('x-debug-echo', SENTINEL_KEY), ('x-generation-id', 'gen-no-body-echo')])

    monkeypatch.setattr(urllib.request, 'urlopen', opener)
    monkeypatch.setenv('OPENROUTER_API_KEY', SENTINEL_KEY)
    monkeypatch.setattr(sys, 'argv', [
        'capture_openrouter_preflight.py',
        '--output-dir', str(tmp_path),
        '--key-env', 'OPENROUTER_API_KEY',
    ])
    with pytest.raises(SystemExit) as exc:
        cap.main()
    assert exc.value.code == 2
    assert len(requests) == 1
    metadata_text = (tmp_path / 'metadata.json').read_text()
    assert SENTINEL_KEY not in metadata_text
    metadata = json.loads(metadata_text)
    assert ['x-generation-id', 'gen-no-body-echo'] in metadata['response_headers']
    assert not any(name == 'x-debug-echo' for name, _value in metadata['response_headers'])
    assert not (tmp_path / 'response-body.bin').exists()
