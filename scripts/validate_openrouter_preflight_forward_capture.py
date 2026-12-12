#!/usr/bin/env python3
"""Validate forward OpenRouter preflight raw-byte capture evidence."""
import argparse
import hashlib
import json
from pathlib import Path

try:
    from scripts.evidence_containment import bundle_entry_gate
except ModuleNotFoundError:  # direct script execution
    from evidence_containment import bundle_entry_gate

S = 'mumei-audit-consumer-pilot.openrouter-preflight-forward-capture/v0'
VS = 'mumei-audit-consumer-pilot.openrouter-preflight-forward-capture-validation/v0'
SOURCE_S = 'mumei-audit-consumer-pilot.openrouter-preflight-forward-capture-source/v0'
SOURCE_MANIFEST_KEYS = {'schema', 'captures', 'boundary'}
SOURCE_CAPTURE_KEYS = {'capture_id', 'source_repo', 'source_commit', 'files'}
SOURCE_FILE_KEYS = {'copied_path', 'source_path', 'source_git_blob', 'sha256', 'bytes'}
SOURCE_BOUNDARY = 'source provenance metadata only; it binds copied bytes to producer repository commits and does not establish historical network truth, correctness, adequacy, or production acceptance'
ROOT_REL = Path('evidence/openrouter-preflight-forward-capture')

CAPTURE_ORDER = [
    'lane-c-round5-2026-12-10',
    'prompt-round3-2026-12-10',
    'lane-c-provenance-live-2026-12-11',
]
SOURCE = {
    'lane-c-round5-2026-12-10': {
        'commit': 'f3669d3d97c9e96ce586f6568f349b5f3be6d63b',
        'prefix': 'docs/analysis/evidence/lane-c-round5-2026-12-10/preflight',
        'blobs': {
            'metadata.json': '3993b6c510aaa5dd80691960a3402e4e850310e4',
            'response-body.bin': '79704c9dd295bdd6dddb0b7ea342a80df1e35356',
        },
    },
    'prompt-round3-2026-12-10': {
        'commit': '542f9fadd6f63416ba827045635f3d55fd7b3694',
        'prefix': 'docs/analysis/evidence/prompt-round3/measurement/preflight',
        'blobs': {
            'metadata.json': '80744977b2ae7f4eb8cbc750ef8ee76253cbc03d',
            'response-body.bin': 'ed16338ef704dcc7c4d191fad996aa75ed4151e3',
        },
    },
    'lane-c-provenance-live-2026-12-11': {
        'commit': '67697e2925ef3d05bcc1cdeed5c91b5c7b7d36c9',
        'prefix': 'docs/analysis/evidence/lane-c-provenance-live-2026-12-11/preflight',
        'blobs': {
            'metadata.json': 'ebb8798cf3b627f9ccfde45218526d286866b78a',
            'response-body.bin': 'df7b2a1c1f439f335d9cfe523625e79e0273679e',
        },
    },
}
PINS = {
    'lane-c-round5-2026-12-10/metadata.json': ('91541e320ad6a94234b4e9f72290b0fd0313bb5eba039649e45b97b859da40f6', 713),
    'lane-c-round5-2026-12-10/response-body.bin': ('aaad4aea8af4892066ad887a86fbf7af524f8b8cbd793d0809557d0203668ab1', 3751),
    'prompt-round3-2026-12-10/metadata.json': ('df81315e1b6f72c520b36f99ae1b9996a048bf8212845aa8263c1a7054540705', 712),
    'prompt-round3-2026-12-10/response-body.bin': ('9eb510557914ebbfc852b6ddc35ec9f53d077b0f684063d01b1ffb3aaf6d6429', 822),
    'lane-c-provenance-live-2026-12-11/metadata.json': ('3c45030f0b4a825023556481dbe384e211ac7df84ddd18d4ae3d67ef8227e316', 712),
    'lane-c-provenance-live-2026-12-11/response-body.bin': ('976a57958f3ccc470663e70fd1dbe6935042703b27f30f7b4a58cc4e45945b79', 822),
    'source-manifest.json': ('ec7ba20cddf88809059ce25a4554f1abb3c202b45bf488e0b6755fa32e540ea7', 3210),
}
METADATA_KEYS = {
    'schema', 'captured_at', 'base_url_host', 'model', 'llm_api_key_set', 'openai_api_key_set',
    'status', 'ok', 'response_body_sha256', 'response_body_bytes', 'llm_response_id',
    'llm_request_id', 'response_headers', 'attempts', 'compatibility_dropped', 'error',
}
SENSITIVE_HEADERS = {'authorization', 'proxy-authorization', 'cookie', 'set-cookie', 'x-api-key', 'payment-receipt', 'payment-response'}
SAFE_HEADERS = {'content-type', 'date', 'server', 'request-id', 'x-request-id', 'cf-ray'}
REQUEST_ID_BODY_KEYS = {'request_id', 'requestid', 'request-id', 'x_request_id', 'x-request-id'}


def strict_bytes(raw):
    def hook(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate key')
            out[key] = value
        return out

    def constant(value):
        raise ValueError('non-finite constant ' + value)

    return json.loads(raw.decode('utf-8'), object_pairs_hook=hook, parse_constant=constant)


def strict(path):
    return strict_bytes(Path(path).read_bytes())


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def sha_file(path):
    return sha_bytes(Path(path).read_bytes())


def exact(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def check_pinset(root, problems):
    # Contamination closure is not re-implemented here: compute() runs the
    # canonical bundle_entry_gate (symlink + non-regular, root and entries)
    # as a zero-byte hard-stop before this function — or any other byte read
    # — is reached. What remains is ordinary pinlist evidence semantics.
    root = Path(root)
    pinlist = root / 'CONSUMER_PINLIST.sha256'
    if not pinlist.is_file():
        problems.append('pinlist absent')
        return {}
    pins = {}
    for line in pinlist.read_text().splitlines():
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            problems.append('malformed pinlist line')
            continue
        digest, size, rel = parts
        if rel in pins:
            problems.append('duplicate pinlist entry ' + rel)
        pins[rel] = (digest, int(size))
    actual = {
        p.relative_to(root).as_posix()
        for p in root.rglob('*')
        if p.is_file() and p.relative_to(root).as_posix() != 'CONSUMER_PINLIST.sha256'
    }
    if set(pins) != actual or set(pins) != set(PINS):
        problems.append('pinlist file set mismatch')
    out = {}
    for rel, want in PINS.items():
        path = root / rel
        got = (sha_file(path), len(path.read_bytes())) if path.is_file() and not path.is_symlink() else (None, None)
        out[rel] = {'sha256': got[0], 'bytes': got[1], 'pin_match': got == want, 'pinlist_match': pins.get(rel) == got}
        if got != want or pins.get(rel) != got:
            problems.append('pin mismatch ' + rel)
    return out


def validate_source_manifest(root, problems):
    manifest = strict(root / 'source-manifest.json')
    captures = manifest.get('captures')
    capture_list = captures if isinstance(captures, list) else []
    by_id = {x.get('capture_id'): x for x in capture_list if isinstance(x, dict)}
    ok = (
        set(manifest) == SOURCE_MANIFEST_KEYS
        and manifest.get('schema') == SOURCE_S
        and manifest.get('boundary') == SOURCE_BOUNDARY
        and len(capture_list) == 3
        and [x.get('capture_id') for x in capture_list if isinstance(x, dict)] == CAPTURE_ORDER
        and len(by_id) == 3
    )
    for cid in CAPTURE_ORDER:
        entry = by_id.get(cid, {})
        spec = SOURCE[cid]
        file_list = entry.get('files') if isinstance(entry.get('files'), list) else []
        files = {x.get('copied_path'): x for x in file_list if isinstance(x, dict)}
        entry_ok = (
            set(entry) == SOURCE_CAPTURE_KEYS
            and len(file_list) == 2
            and len(files) == 2
            and all(set(x) == SOURCE_FILE_KEYS for x in file_list if isinstance(x, dict))
            and entry.get('source_repo') == 'mumei-lang/mumei-demo'
            and entry.get('source_commit') == spec['commit']
            and set(files) == {cid + '/metadata.json', cid + '/response-body.bin'}
        )
        for name in ['metadata.json', 'response-body.bin']:
            rel = cid + '/' + name
            item = files.get(rel, {})
            want_hash, want_bytes = PINS[rel]
            entry_ok = entry_ok and item.get('source_path') == spec['prefix'] + '/' + name
            entry_ok = entry_ok and item.get('source_git_blob') == spec['blobs'][name]
            entry_ok = entry_ok and item.get('sha256') == want_hash and item.get('bytes') == want_bytes
        ok = ok and entry_ok
    if not ok:
        problems.append('source manifest mismatch')
    return {'schema_match': manifest.get('schema') == SOURCE_S, 'capture_sources_match': ok}


def check_capture(root, cid, pins, problems):
    metadata_path = root / cid / 'metadata.json'
    body_path = root / cid / 'response-body.bin'
    metadata = strict(metadata_path)
    body_raw = body_path.read_bytes()
    body = strict_bytes(body_raw)
    body_keys = sorted(body)
    body_request_id_key_present = any(str(key).lower() in REQUEST_ID_BODY_KEYS for key in body)
    header_keys = {str(k).lower() for k in metadata.get('response_headers', {})}
    credential_headers_absent = not (header_keys & SENSITIVE_HEADERS)
    headers_safe_subset = header_keys <= SAFE_HEADERS
    consistency = {
        'metadata_schema_match': metadata.get('schema') == 'mumei-demo.openrouter-preflight/v0',
        'metadata_exact_keys': set(metadata) == METADATA_KEYS,
        'status_200': metadata.get('status') == 200,
        'ok_true': metadata.get('ok') is True,
        'error_null': metadata.get('error') is None,
        'attempts_positive': type(metadata.get('attempts')) is int and metadata.get('attempts') > 0,
        'compatibility_dropped_empty': metadata.get('compatibility_dropped') == [],
        'endpoint_model_match': metadata.get('base_url_host') == 'openrouter.ai' and metadata.get('model') == 'openai/gpt-6-luna',
        'key_booleans_match': metadata.get('llm_api_key_set') is True and metadata.get('openai_api_key_set') is False,
        'body_digest_match': metadata.get('response_body_sha256') == sha_bytes(body_raw) and metadata.get('response_body_bytes') == len(body_raw),
        'response_id_matches_body': isinstance(metadata.get('llm_response_id'), str) and metadata.get('llm_response_id') == body.get('id'),
        'request_id_absent': metadata.get('llm_request_id') is None and 'x-request-id' not in header_keys and 'request-id' not in header_keys,
        'body_request_id_key_absent': not body_request_id_key_present,
        'credential_headers_absent': credential_headers_absent,
        'headers_safe_subset': headers_safe_subset,
        'body_shape_match': body.get('object') == 'chat.completion' and body.get('model') == metadata.get('model') and isinstance(body.get('choices'), list) and len(body.get('choices')) == 1 and isinstance(body.get('usage'), dict),
        'created_integer': type(body.get('created')) is int,
    }
    if not all(consistency.values()):
        problems.append('capture content mismatch ' + cid)
    spec = SOURCE[cid]
    return {
        'artifact_pins': {rel: pins[rel] for rel in [cid + '/metadata.json', cid + '/response-body.bin']},
        'source': {
            'repo': 'mumei-lang/mumei-demo',
            'commit': spec['commit'],
            'metadata_path': spec['prefix'] + '/metadata.json',
            'response_body_path': spec['prefix'] + '/response-body.bin',
            'metadata_git_blob': spec['blobs']['metadata.json'],
            'response_body_git_blob': spec['blobs']['response-body.bin'],
        },
        'facts': {
            'status': metadata.get('status'),
            'ok': metadata.get('ok'),
            'model': metadata.get('model'),
            'base_url_host': metadata.get('base_url_host'),
            'response_id_present': isinstance(metadata.get('llm_response_id'), str) and bool(metadata.get('llm_response_id')),
            'request_id_present': metadata.get('llm_request_id') is not None,
            'body_request_id_key_present': body_request_id_key_present,
            'body_id_is_response_id': isinstance(metadata.get('llm_response_id'), str) and isinstance(body.get('id'), str) and metadata.get('llm_response_id') == body.get('id'),
            'body_top_level_keys': body_keys,
            'compatibility_dropped': metadata.get('compatibility_dropped'),
            'response_body_sha256': sha_bytes(body_raw),
            'response_body_bytes': len(body_raw),
        },
        'consistency': consistency,
    }


def compute(repo):
    repo = Path(repo)
    root = repo / ROOT_REL
    problems = []
    # Canonical composition: the whole-tree contamination gate is a zero-byte
    # hard-stop — one symlink or non-regular entry anywhere under the capture
    # root (or a symlinked root/evidence-scope ancestor) means no evidence
    # byte is read at all. Detection is never read-and-judge; the gate runs
    # before the pinlist, the source manifest and every capture byte.
    gate_problems = []
    if bundle_entry_gate(root, 'forward-capture', gate_problems):
        raise ValueError('forward-capture evidence tree contamination — zero bytes read: ' + '; '.join(gate_problems[:3]))
    pins = check_pinset(root, problems)
    source = validate_source_manifest(root, problems)
    captures = {cid: check_capture(root, cid, pins, problems) for cid in CAPTURE_ORDER}
    aggregate = {
        'metadata_status_200_all': all(x['facts']['status'] == 200 for x in captures.values()),
        'ok_true_all': all(x['facts']['ok'] is True for x in captures.values()),
        'compatibility_dropped_empty_all': all(x['facts']['compatibility_dropped'] == [] for x in captures.values()),
        'raw_response_bytes_vendored_all': all(x['facts']['response_body_bytes'] > 0 for x in captures.values()),
        'response_id_present_all': all(x['facts']['response_id_present'] for x in captures.values()),
        'request_id_absent_all': not any(x['facts']['request_id_present'] for x in captures.values()),
        'body_request_id_key_absent_all': not any(x['facts']['body_request_id_key_present'] for x in captures.values()),
        'body_id_is_response_id_all': all(x['facts']['body_id_is_response_id'] for x in captures.values()),
        'metadata_body_digest_consistent_all': all(x['consistency']['body_digest_match'] for x in captures.values()),
        'response_id_matches_body_all': all(x['consistency']['response_id_matches_body'] for x in captures.values()),
        'model_and_endpoint_match_all': all(x['consistency']['endpoint_model_match'] for x in captures.values()),
        'credential_like_headers_absent_all': all(x['consistency']['credential_headers_absent'] for x in captures.values()),
    }
    result = {
        'schema': S,
        'capture_order': CAPTURE_ORDER,
        'capture_count': len(CAPTURE_ORDER),
        'source_manifest': source,
        'captures': captures,
        'aggregate': aggregate,
        'established': 'three later producer-captured preflight response bodies and metadata files are vendored byte-for-byte and internally digest/identifier consistent',
        'historical_preflights': {
            'lane_c_round4_http200': 'never_recorded_unrecoverable_producer_reported',
            'prompt_round2_http200': 'never_recorded_unrecoverable_producer_reported',
        },
        'request_id_reading': 'unresolved_provider_or_capture',
        'request_id_body_channel': {
            'established': 'for these three vendored HTTP 200 response bodies, no top-level request_id/x-request-id/requestId key is present and the top-level id field is the captured response_id',
            'body_top_level_keys': [captures[cid]['facts']['body_top_level_keys'] for cid in CAPTURE_ORDER],
            'request_id_key_present': [captures[cid]['facts']['body_request_id_key_present'] for cid in CAPTURE_ORDER],
            'id_is_response_id': [captures[cid]['facts']['body_id_is_response_id'] for cid in CAPTURE_ORDER],
            'not_established': 'universal provider behavior, header-channel emission, SDK exposure behavior in the preflight capture path, and per-audit-call wire completeness remain unresolved',
        },
        'not_established': {
            'historical_lane_c_round4_bytes': 'the historical round4 preflight response bytes were never recorded and cannot be recovered',
            'historical_prompt_round2_bytes': 'the historical prompt-round2 preflight response bytes were never recorded and cannot be recovered',
            'network_authenticity': 'these vendored bytes do not cryptographically prove the producer actually received them from OpenRouter',
            'audit_call_wire_completeness': 'preflight probes use a different client/request shape and are not per-audit-call wire evidence',
            'request_id_cause': 'response-body top-level key absence is established only for the three vendored captures; universal provider behavior, header-channel emission, SDK exposure behavior in the preflight capture path, and per-audit-call wire behavior remain unresolved',
            'provider_determinism': 'temperature 0 and repeated response-id presence are not provider determinism evidence',
            'correctness_or_acceptance': 'preflight bytes are never correctness, extraction quality, adequacy, semantic-equivalence, approval, or production-acceptance evidence',
        },
        'boundary': 'byte pinning and internal consistency validation only; producer chain-of-custody remains a boundary, and no historical missing byte is recovered',
    }
    if not all(aggregate.values()):
        problems.append('aggregate capture invariant mismatch')
    return problems, result


def validate(repo, artifact):
    try:
        candidate = strict(artifact)
    except Exception:  # noqa: BLE001 — untrusted bytes never crash the verifier
        return {'outcome': 'not_established', 'problems': ['strict json unreadable']}
    try:
        problems, expected = compute(repo)
    except Exception as exc:  # noqa: BLE001 — malformed vendored evidence is fail-closed, never fatal
        return {'outcome': 'not_established', 'problems': ['vendored evidence unreadable: ' + type(exc).__name__]}
    problems = list(problems)
    if not exact(candidate, expected):
        problems.append('independent recomputation mismatch')
    return {
        'schema': VS,
        'outcome': 'verified' if not problems else 'not_established',
        'problems': problems,
        'inventory': {
            'capture_count': expected['capture_count'],
            'statuses': [expected['captures'][cid]['facts']['status'] for cid in CAPTURE_ORDER],
            'response_id_present': [expected['captures'][cid]['facts']['response_id_present'] for cid in CAPTURE_ORDER],
            'request_id_present': [expected['captures'][cid]['facts']['request_id_present'] for cid in CAPTURE_ORDER],
        },
        'boundary': expected['boundary'],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repo')
    parser.add_argument('artifact')
    args = parser.parse_args()
    print(json.dumps(validate(args.repo, args.artifact), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
