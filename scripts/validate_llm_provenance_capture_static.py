#!/usr/bin/env python3
"""Validate static request-ID capture implementation evidence vendored from mumei-agent."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

try:
    from scripts.evidence_containment import bundle_entry_gate
except ModuleNotFoundError:  # direct script execution
    from evidence_containment import bundle_entry_gate

S = 'mumei-audit-consumer-pilot.llm-provenance-capture-static/v0'
VS = 'mumei-audit-consumer-pilot.llm-provenance-capture-static-validation/v0'
SOURCE_S = 'mumei-audit-consumer-pilot.mumei-agent-llm-provenance-capture-source/v0'
ROOT_REL = Path('evidence/mumei-agent-llm-provenance-capture')
SOURCE_REPO = 'mumei-lang/mumei-agent'
SOURCE_COMMIT = 'b0cd42a6d65469e655913cb3bcdac06797dd3d0c'
SOURCE_PR = 1730
SOURCE_BOUNDARY = 'source provenance metadata only; it binds copied bytes to one producer repository revision and does not establish runtime correctness, live provider behavior, historical audit-call wire completeness, adequacy, or production acceptance'

PINS = {
    'agent/config.py': ('fa34ffe2cf15aae663b2be2e91155a90b3c3398d53b52835bc21b4d0561a00ce', 17285),
    'agent/llm_provenance.py': ('f0ef11fb761a3dcf9a314d21c5d75a5a267e55f55577294ab0469bed4ea4b0de', 18486),
    'docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md': ('760985e5a2c919352219adaf9b222b9c197479fb21856eae394165312fce9038', 4934),
    'source-manifest.json': ('13faccf0f2297a32d92eaf63f4130536b10fc1258b7fe9615ba1bbcc5285d24c', 1230),
}
BLOBS = {
    'agent/config.py': 'c5314db2d71b3e00d7de42209432017a2f68caf2',
    'agent/llm_provenance.py': '33e1f467584911b51e2a95a2705db403070424e4',
    'docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md': '9f0b4786febe31e780710cd95d13f64b33d9a6a4',
}
SOURCE_PATHS = {
    'agent/config.py': 'agent/config.py',
    'agent/llm_provenance.py': 'agent/llm_provenance.py',
    'docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md': 'docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md',
}
FILE_ENTRY_KEYS = {'copied_path', 'source_path', 'source_git_blob', 'sha256', 'bytes'}
MANIFEST_KEYS = {'schema', 'source_repo', 'source_commit', 'source_pr', 'files', 'boundary'}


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


def git_blob_sha256_input(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def exact(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def compact(text):
    return ' '.join(text.split())


def has(text, fragment):
    return compact(fragment) in compact(text)


def ordered(text, first, second):
    text = compact(text)
    first = compact(first)
    second = compact(second)
    a = text.find(first)
    b = text.find(second)
    return a >= 0 and b > a


def function_segment(tree, source, name):
    segments = [
        ast.get_source_segment(source, node) or ''
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    ]
    return max(segments, key=len, default='')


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
        readable = path.is_file() and not path.is_symlink()
        raw = path.read_bytes() if readable else b''
        got = (sha_bytes(raw), len(raw)) if readable else (None, None)
        blob_match = git_blob_sha256_input(raw) == BLOBS.get(rel) if rel in BLOBS and readable else True
        out[rel] = {
            'sha256': got[0],
            'bytes': got[1],
            'pin_match': got == want,
            'pinlist_match': pins.get(rel) == got,
            'git_blob_match': blob_match,
        }
        if got != want or pins.get(rel) != got or not blob_match:
            problems.append('pin mismatch ' + rel)
    return out


def validate_manifest(root, problems):
    manifest = strict(root / 'source-manifest.json')
    entries = manifest.get('files') if isinstance(manifest.get('files'), list) else []
    by_path = {x.get('copied_path'): x for x in entries if isinstance(x, dict)}
    ok = (
        set(manifest) == MANIFEST_KEYS
        and manifest.get('schema') == SOURCE_S
        and manifest.get('source_repo') == SOURCE_REPO
        and manifest.get('source_commit') == SOURCE_COMMIT
        and manifest.get('source_pr') == SOURCE_PR
        and manifest.get('boundary') == SOURCE_BOUNDARY
        and len(entries) == 3
        and len(by_path) == 3
        and set(by_path) == set(SOURCE_PATHS)
    )
    for rel, source_path in SOURCE_PATHS.items():
        entry = by_path.get(rel, {})
        want_hash, want_bytes = PINS[rel]
        ok = ok and set(entry) == FILE_ENTRY_KEYS
        ok = ok and entry.get('source_path') == source_path
        ok = ok and entry.get('source_git_blob') == BLOBS[rel]
        ok = ok and entry.get('sha256') == want_hash and entry.get('bytes') == want_bytes
    if not ok:
        problems.append('source manifest mismatch')
    return {
        'schema_match': manifest.get('schema') == SOURCE_S,
        'repo_match': manifest.get('source_repo') == SOURCE_REPO,
        'commit_match': manifest.get('source_commit') == SOURCE_COMMIT,
        'file_entries_match': ok,
    }


def static_provenance_checks(source):
    tree = ast.parse(source)
    note = function_segment(tree, source, '_note_response_headers')
    state = function_segment(tree, source, '_request_id_header_state')
    response_fn = function_segment(tree, source, '_response_request_id')
    error_fn = function_segment(tree, source, '_exception_request_id')
    record = function_segment(tree, source, 'record_openai_response')
    checks = {
        'syntax_valid': True,
        'thread_local_capture_state_present': '_CAPTURED_RESPONSE_HEADERS = threading.local()' in source,
        'request_id_header_names_exact': '_REQUEST_ID_HEADER_NAMES = ("x-request-id", "request-id")' in source,
        'hook_iterates_only_allowlist': all(has(note, fragment) for fragment in [
            'for name in _REQUEST_ID_HEADER_NAMES:',
            'value = headers.get(name)',
        ]) and not any(token in note for token in ['.items()', '.keys()', '.values()', 'dict(headers)', 'copy.copy']),
        'hook_bounds_retained_values': '_MAX_TEXT_CHARS + 1' in note,
        'state_reads_allowlist': all(has(state, fragment) for fragment in [
            'for name in _REQUEST_ID_HEADER_NAMES:',
            'value = headers.get(name)',
        ]),
        'conflicting_distinct_values_fail_closed': has(state, 'if any(value != first for value in values[1:]): return "conflict", None'),
        'malformed_values_fail_closed': has(state, 'safe = _safe_text(first) if safe is None: return "invalid", None'),
        'success_conflict_invalid_precedes_sdk_fallback': ordered(
            response_fn,
            'if state in {"conflict", "invalid"}: return None',
            'return _safe_text(getattr(response, "_request_id", None))',
        ),
        'error_conflict_invalid_precedes_sdk_fallback': ordered(
            error_fn,
            'if state in {"conflict", "invalid"}: return None',
            'return _safe_text(getattr(exc, "request_id", None))',
        ),
        'success_record_uses_hook_headers': '"request_id": _response_request_id(response, response_headers)' in record,
        'printable_ascii_length_bound': '_SAFE_TEXT_RE = re.compile(r"^[!-~]+$")' in source and 'len(value) > max_chars' in source,
        'retry_collapse_limitation_documented': 'sdk-internal retry attempts are collapsed into the final success or error event' in source,
        'streaming_and_alternate_accessor_limitations_documented': 'successful streaming completions, alternate SDK accessors' in source,
    }
    return checks


def static_config_checks(source):
    tree = ast.parse(source)
    capture = function_segment(tree, source, '_capture_llm_provenance')
    hook = function_segment(tree, source, 'response_hook')
    wrapper = function_segment(tree, source, 'create_with_provenance')
    raw_guard = function_segment(tree, source, 'uses_raw_response_control_header')
    harmful_mutations = ['extra_headers[', 'extra_headers.update', 'extra_headers.setdefault', 'kwargs["extra_headers"]', "kwargs['extra_headers']", 'with_raw_response(']
    checks = {
        'syntax_valid': True,
        'response_hook_registered_on_response_event': all(fragment in capture for fragment in [
            'event_hooks.get("response")',
            'response_hooks.append(response_hook)',
        ]),
        'response_hook_passive_header_read': all(fragment in hook for fragment in [
            'headers = getattr(response, "headers", None)',
            '_note_response_headers(headers)',
        ]) and not any(token in hook for token in harmful_mutations),
        'duplicate_response_hook_guarded': '_mumei_llm_provenance_hook' in capture,
        'raw_response_control_header_detected': 'x-stainless-raw-response' in raw_guard,
        'raw_accessor_excluded_from_capture_path': 'in_capture_path = not uses_raw_response_control_header(kwargs)' in wrapper,
        'thread_capture_cleared_before_call': ordered(wrapper, '_clear_response_headers()', 'response = create(*args, **kwargs)'),
        'error_capture_consumed_without_header_recording': ordered(wrapper, '_consume_response_headers()', 'record_openai_error(exc, model=model)'),
        'success_capture_consumes_headers': 'response_headers = _consume_response_headers()' in wrapper,
        'success_recording_receives_captured_headers': 'record_openai_response(response, model=model, response_headers=response_headers)' in wrapper,
        'streaming_success_rows_excluded': 'kwargs.get("stream") is not True' in wrapper,
        'capture_wrapper_does_not_add_raw_response_control_header': not any(token in capture for token in harmful_mutations),
    }
    return checks


def report_checks(text):
    return {
        'status_boundary_present': 'static capture-path mismatch established' in text and 'provider emission in real audit calls remains unmeasured' in text,
        'sdk_x_only_fact_present': '`APIResponse.request_id` and `AsyncAPIResponse.request_id` read only the\n   HTTP `x-request-id` header' in text,
        'openrouter_token_not_emission_present': '`Access-Control-Expose-Headers` token' in text and 'not\n   evidence of emission' in text,
        'no_live_provider_claim': 'does not measure a live provider\ncall' in text or 'does not measure a live provider call' in text,
        'no_wire_completeness_claim': 'per-audit-call wire completeness' in text,
        'no_production_acceptance_claim': 'production acceptance' in text,
    }


def compute(repo):
    repo = Path(repo)
    root = repo / ROOT_REL
    problems = []
    # Canonical composition: the whole-tree contamination gate is a zero-byte
    # hard-stop — one symlink or non-regular entry anywhere under the capture
    # root (or a symlinked root/evidence-scope ancestor) means no evidence
    # byte is read at all. Detection is never read-and-judge; the gate runs
    # before the pinlist, the source manifest and every vendored byte.
    gate_problems = []
    if bundle_entry_gate(root, 'llm-provenance-capture', gate_problems):
        raise ValueError('llm-provenance-capture evidence tree contamination — zero bytes read: ' + '; '.join(gate_problems[:3]))
    pins = check_pinset(root, problems)
    manifest = validate_manifest(root, problems)
    config_raw = (root / 'agent/config.py').read_bytes()
    provenance_raw = (root / 'agent/llm_provenance.py').read_bytes()
    report_raw = (root / 'docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md').read_bytes()
    try:
        config_source = config_raw.decode('utf-8')
        provenance_source = provenance_raw.decode('utf-8')
        report_text = report_raw.decode('utf-8')
        config_checks = static_config_checks(config_source)
        provenance_checks = static_provenance_checks(provenance_source)
    except (SyntaxError, UnicodeDecodeError, ValueError):
        problems.append('vendored python source unparsable')
        config_checks = {'syntax_valid': False}
        provenance_checks = {'syntax_valid': False}
        report_text = ''
    doc_checks = report_checks(report_text)
    no_secret_shapes = not any(token in config_raw + provenance_raw + report_raw for token in [b'sk-', b'Bearer '])
    if not all(config_checks.values()):
        problems.append('config static capture shape mismatch')
    if not all(provenance_checks.values()):
        problems.append('llm provenance static capture shape mismatch')
    if not all(doc_checks.values()):
        problems.append('upstream analysis report boundary mismatch')
    if not no_secret_shapes:
        problems.append('secret-shaped literal present')
    result = {
        'schema': S,
        'artifact_pins': pins,
        'source': {
            'repo': SOURCE_REPO,
            'commit': SOURCE_COMMIT,
            'pull_request': SOURCE_PR,
            'files': SOURCE_PATHS,
        },
        'source_manifest': manifest,
        'static_analysis': {
            'agent_config': config_checks,
            'llm_provenance': provenance_checks,
            'upstream_report': doc_checks,
            'no_secret_shape_literals': no_secret_shapes,
        },
        'established': 'the pinned post-change implementation source statically contains a capture path that observes only the x-request-id and request-id response-header names for request-ID capture, accepts matching values across the two distinct header names, fails conflicting or malformed values closed to null, excludes direct raw accessors and successful streaming rows, and passes final response headers into the existing request_id field without adding a raw-response control header',
        'not_established': [
            'runtime correctness beyond the pinned static source shape and upstream test evidence',
            'live provider emission of request-id or x-request-id in audit calls',
            'historical audit-call request IDs or wire completeness for pre-change captures',
            'universal provider behavior',
            'network authenticity',
            'correctness, extraction quality, adequacy, semantic equivalence, approval, or production acceptance',
        ],
        'boundary': 'static byte-pinned implementation-shape evidence only; it narrows the prospective capture-path cause but is not live network evidence, not execution correctness proof, and not measurement truth',
    }
    return problems, result


def validate(repo, artifact):
    try:
        candidate = strict(artifact)
    except Exception:  # noqa: BLE001 — malformed candidate evidence is fail-closed, never fatal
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
            'source_commit': SOURCE_COMMIT,
            'file_count': len(PINS),
            'request_id_header_names': ['x-request-id', 'request-id'],
        },
        'boundary': expected['boundary'],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repo', type=Path)
    parser.add_argument('artifact', type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(args.repo, args.artifact), sort_keys=True))


if __name__ == '__main__':
    main()
