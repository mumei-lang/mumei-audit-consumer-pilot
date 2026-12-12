#!/usr/bin/env python3
"""Validate vendored schema-v2 Lane C live provenance evidence."""
import argparse
import hashlib
import json
from pathlib import Path

try:
    from scripts.evidence_containment import bundle_entry_gate
except ModuleNotFoundError:  # direct script execution
    from evidence_containment import bundle_entry_gate

S = 'mumei-audit-consumer-pilot.lane-c-schema-v2-provenance-live/v0'
VS = 'mumei-audit-consumer-pilot.lane-c-schema-v2-provenance-live-validation/v0'
SOURCE_S = 'mumei-audit-consumer-pilot.lane-c-schema-v2-provenance-live-source/v0'
ROOT_REL = Path('evidence/lane-c-schema-v2-provenance-live')
SOURCE_REPO = 'mumei-lang/mumei-demo'
SOURCE_COMMIT = '20812652fd13adf93c67c148e5b20d92a00e12cd'
SOURCE_PRS = [842, 843, 844]
PINLIST_PIN = ('4cd32b2149b102e5d4538988f90cb3550cbf5f4350ad1b6dd3e3d5bcbe2d3527', 1802)
SOURCE_BOUNDARY = 'source provenance metadata only; it binds copied bytes to one producer repository revision and does not establish measurement truth, runtime correctness, provider behavior, wire completeness, adequacy, approval, or production acceptance'

PINS = {
    'docs/2026-12-11-lane-c-schema-v2-provenance-validation-preregistration.md': ('3a2f707d4d3fac4abdd9d98f231d8567a6090f8b20d4cb89720b3889ef8e3331', 18495),
    'docs/2026-12-11-lane-c-schema-v2-provenance-validation.md': ('f14f86a57448c23097f1a1aab569b727f6f8805f2c4f91f590952771698adb19', 12774),
    'raw/artifacts/specimens/python/py-05-intutils/audit.json': ('b6442ab457150c3b377199b66d85e9ee203543d2869a5f33f3e7fc089082425d', 11836),
    'raw/artifacts/specimens/python/py-05-intutils/audit.md': ('e25c50b92caee8d22114da924d3f930d097e1601681f285fe8f579743609253d', 1567),
    'raw/artifacts/specimens/python/py-05-intutils/coverage.json': ('d72eb2521fbeffb99f9bfee6e6c13e1acac27d6a190752293de35749e4dcbee0', 2607),
    'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl': ('7bf54b00890168af93dac09e7b1ac7497da3155f875ab9fc006e7b66b0a7829e', 2464),
    'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.markdown.jsonl': ('ccc1bff6994fb6bec24ef707b5f76c9aabfcc01fb73455890508c35d9885e9b9', 2464),
    'raw/cache-policy.json': ('20a42b46c81450bf2befeee8a4614d57cebff7961aa2cc9378dde21694e3559b', 650),
    'raw/invocations/specimens/python/py-05-intutils/attempt-01.stderr': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/invocations/specimens/python/py-05-intutils/attempt-01.stdout': ('b48e74bb92701f38a24dfc319bf297ea292ec8b8efb305618992bb367888ce25', 99),
    'raw/invocations/specimens/python/py-05-intutils/attempts.jsonl': ('0b77aad8b209a2399fdad0daea0929728aa9deede53b56aa72d83077b92ddca7', 388),
    'raw/preflight/metadata.json': ('d6ff126b8a3f5e24bbd429def07820d4b3a03bd3f31e8cb402f3d10173f3dd37', 712),
    'raw/preflight/response-body.bin': ('a4b7de88221dfb34355cdfd470903d4fc364ae82d99e2e6cfec869024149dbdc', 822),
    'raw/run.json': ('b704d1dad3792e36ca73b2204db8d5efb1232a1892132f3e13a60146de43dd1e', 1359),
    'source-manifest.json': ('3c3fd920219945d5bd500eedf17b523055ab74372386d9e1c8c51db881d942fa', 6041),
}
BLOBS = {
    'docs/2026-12-11-lane-c-schema-v2-provenance-validation-preregistration.md': 'b254191223211b5954973594519dcf5102c787ea',
    'docs/2026-12-11-lane-c-schema-v2-provenance-validation.md': 'e77fdab9ad47ae8f836b14c5a509fa91a97b48c8',
    'raw/artifacts/specimens/python/py-05-intutils/audit.json': 'dbeeacb8c5f82e5514bcc574fd1356ae53d4038a',
    'raw/artifacts/specimens/python/py-05-intutils/audit.md': 'bef69259647f0e075603040598f4a31a9029d769',
    'raw/artifacts/specimens/python/py-05-intutils/coverage.json': 'b99d9fb28f73b5c3f3180492d8f6f32618894138',
    'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl': 'c97fdcd56c1c9ee68284b12128ad4d79b0b05b80',
    'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.markdown.jsonl': '6dbcf614ee288fbd52c18554919b65e93c2f1eb3',
    'raw/cache-policy.json': 'b8641dae37b254ffbf0a30ee8b00e3ae713536ef',
    'raw/invocations/specimens/python/py-05-intutils/attempt-01.stderr': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/invocations/specimens/python/py-05-intutils/attempt-01.stdout': 'fc0853557e576217741c964ef14325f212c8ee3e',
    'raw/invocations/specimens/python/py-05-intutils/attempts.jsonl': 'a0c1eac6e3e001e5cc81c2079c290a51c6a8a421',
    'raw/preflight/metadata.json': 'e1654eab5123a685b272e8411a9c867ba4035923',
    'raw/preflight/response-body.bin': '7229d3868aa9bc3a2f54ee5577ccdb38cf5b1115',
    'raw/run.json': 'e5a258eeed0ab104119deee25aed34a2a30215eb',
}
SOURCE_PATHS = {
    'docs/2026-12-11-lane-c-schema-v2-provenance-validation-preregistration.md': 'docs/analysis/2026-12-11-lane-c-schema-v2-provenance-validation-preregistration.md',
    'docs/2026-12-11-lane-c-schema-v2-provenance-validation.md': 'docs/analysis/2026-12-11-lane-c-schema-v2-provenance-validation.md',
    'raw/artifacts/specimens/python/py-05-intutils/audit.json': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/artifacts/specimens/python/py-05-intutils/audit.json',
    'raw/artifacts/specimens/python/py-05-intutils/audit.md': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/artifacts/specimens/python/py-05-intutils/audit.md',
    'raw/artifacts/specimens/python/py-05-intutils/coverage.json': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/artifacts/specimens/python/py-05-intutils/coverage.json',
    'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl',
    'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.markdown.jsonl': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/artifacts/specimens/python/py-05-intutils/llm-provenance.markdown.jsonl',
    'raw/cache-policy.json': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/cache-policy.json',
    'raw/invocations/specimens/python/py-05-intutils/attempt-01.stderr': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/invocations/specimens/python/py-05-intutils/attempt-01.stderr',
    'raw/invocations/specimens/python/py-05-intutils/attempt-01.stdout': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/invocations/specimens/python/py-05-intutils/attempt-01.stdout',
    'raw/invocations/specimens/python/py-05-intutils/attempts.jsonl': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/invocations/specimens/python/py-05-intutils/attempts.jsonl',
    'raw/preflight/metadata.json': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/preflight/metadata.json',
    'raw/preflight/response-body.bin': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/preflight/response-body.bin',
    'raw/run.json': 'docs/analysis/evidence/lane-c-provenance-live-schema-v2-2026-12-11/run.json',
}
RAW_PREFIX = 'raw/artifacts/specimens/python/py-05-intutils/'
JSON_SIDECAR = RAW_PREFIX + 'llm-provenance.jsonl'
MARKDOWN_SIDECAR = RAW_PREFIX + 'llm-provenance.markdown.jsonl'
EVENT_KEYS = {
    'schema', 'record_type', 'run_id', 'sequence', 'timestamp_utc', 'provider', 'operation', 'model',
    'status', 'status_code', 'error_type', 'response_id', 'request_id', 'request_id_capture_state',
    'request_id_source', 'request_id_header_names', 'attribution',
}
RUN_START_KEYS = {'schema', 'record_type', 'run_id', 'timestamp_utc', 'capture_scope', 'capture_coverage', 'limitations'}
RUN_END_KEYS = {'schema', 'record_type', 'run_id', 'timestamp_utc', 'event_count'}
EXPECTED_SIDECARS = {
    JSON_SIDECAR: {
        'run_id': '04d72105ea1d4c9988f333e5769a6fc3',
        'response_ids': ['gen-1796971463-P85gXEaS7MBh1eIzQ8RA', 'gen-1796971467-yASRXRWpnDyE3eUE7Dld'],
    },
    MARKDOWN_SIDECAR: {
        'run_id': '8f50dd44978f442c9f70824724d61f4b',
        'response_ids': ['gen-1796971477-6p32Y0v6dS0Iqaht9Nn1', 'gen-1796971480-wJKcwJ44w0urRRFbfgg7'],
    },
}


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


def strict_jsonl(path):
    return [strict_bytes(line.encode('utf-8')) for line in Path(path).read_text().splitlines() if line]


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def sha_file(path):
    return sha_bytes(Path(path).read_bytes())


def git_blob_sha1(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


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
    pinlist_raw = pinlist.read_bytes()
    if (sha_bytes(pinlist_raw), len(pinlist_raw)) != PINLIST_PIN:
        problems.append('pinlist digest or byte count mismatch')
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
        blob_match = git_blob_sha1(raw) == BLOBS[rel] if rel in BLOBS and readable else None
        out[rel] = {
            'sha256': got[0],
            'bytes': got[1],
            'pin_match': got == want,
            'pinlist_match': pins.get(rel) == got,
            'git_blob_match': blob_match,
        }
        if got != want or pins.get(rel) != got or (rel in BLOBS and not blob_match):
            problems.append('pin mismatch ' + rel)
    return out


def validate_source_manifest(root, problems):
    manifest = strict(root / 'source-manifest.json')
    entries = manifest.get('files') if isinstance(manifest.get('files'), list) else []
    by_path = {x.get('copied_path'): x for x in entries if isinstance(x, dict)}
    ok = (
        set(manifest) == {'schema', 'source_repo', 'source_commit', 'source_pull_requests', 'files', 'boundary'}
        and manifest.get('schema') == SOURCE_S
        and manifest.get('source_repo') == SOURCE_REPO
        and manifest.get('source_commit') == SOURCE_COMMIT
        and manifest.get('source_pull_requests') == SOURCE_PRS
        and manifest.get('boundary') == SOURCE_BOUNDARY
        and len(entries) == len(SOURCE_PATHS)
        and set(by_path) == set(SOURCE_PATHS)
    )
    for rel, source_path in SOURCE_PATHS.items():
        entry = by_path.get(rel, {})
        want_hash, want_bytes = PINS[rel]
        ok = ok and set(entry) == {'copied_path', 'source_path', 'source_git_blob', 'sha256', 'bytes'}
        ok = ok and entry.get('source_path') == source_path
        ok = ok and entry.get('source_git_blob') == BLOBS[rel]
        ok = ok and entry.get('sha256') == want_hash and entry.get('bytes') == want_bytes
    if not ok:
        problems.append('source manifest mismatch')
    return {
        'schema_match': manifest.get('schema') == SOURCE_S,
        'repo_match': manifest.get('source_repo') == SOURCE_REPO,
        'commit_match': manifest.get('source_commit') == SOURCE_COMMIT,
        'pull_requests_match': manifest.get('source_pull_requests') == SOURCE_PRS,
        'file_entries_match': ok,
    }


def validate_sidecar(path, rel, problems):
    rows = strict_jsonl(path)
    starts = [row for row in rows if row.get('record_type') == 'run_start']
    events = [row for row in rows if row.get('record_type') == 'event']
    ends = [row for row in rows if row.get('record_type') == 'run_end']
    spec = EXPECTED_SIDECARS[rel]
    run_id = spec['run_id']
    shape = {
        'row_count_four': len(rows) == 4,
        'one_run_start': len(starts) == 1,
        'two_events': len(events) == 2,
        'one_run_end': len(ends) == 1,
        'start_keys_exact': len(starts) == 1 and set(starts[0]) == RUN_START_KEYS,
        'event_keys_exact': all(set(row) == EVENT_KEYS for row in events),
        'end_keys_exact': len(ends) == 1 and set(ends[0]) == RUN_END_KEYS,
        'schema_v2_all_rows': all(row.get('schema') == 'mumei-agent.llm-provenance/v2' for row in rows),
        'run_id_exact': all(row.get('run_id') == run_id for row in rows),
        'sequence_exact': [row.get('sequence') for row in events] == [1, 2],
        'end_event_count_exact': len(ends) == 1 and ends[0].get('event_count') == 2,
        'capture_scope_exact': len(starts) == 1 and starts[0].get('capture_scope') == 'openai_compatible_chat_completions_final_response',
        'capture_coverage_exact': len(starts) == 1 and starts[0].get('capture_coverage') == 'agent_config_create_client_only',
        'limitations_nonempty': len(starts) == 1 and type(starts[0].get('limitations')) is list and len(starts[0]['limitations']) == 7,
        'row_type_order_exact': [row.get('record_type') for row in rows] == ['run_start', 'event', 'event', 'run_end'],
    }
    facts = {
        'success_count': sum(row.get('status') == 'success' for row in events),
        'error_count': sum(row.get('status') != 'success' for row in events),
        'response_ids': [row.get('response_id') for row in events],
        'request_ids': [row.get('request_id') for row in events],
        'capture_states': [row.get('request_id_capture_state') for row in events],
        'capture_sources': [row.get('request_id_source') for row in events],
        'header_name_rows': [row.get('request_id_header_names') for row in events],
        'models': [row.get('model') for row in events],
        'operations': [row.get('operation') for row in events],
        'providers': [row.get('provider') for row in events],
        'run_id': run_id,
    }
    semantics = {
        'response_ids_exact': facts['response_ids'] == spec['response_ids'],
        'response_ids_distinct_nonempty': len(set(facts['response_ids'])) == 2 and all(type(x) is str and x for x in facts['response_ids']),
        'request_ids_all_null': facts['request_ids'] == [None, None],
        'capture_states_all_absent': facts['capture_states'] == ['absent', 'absent'],
        'capture_sources_all_none': facts['capture_sources'] == ['none', 'none'],
        'header_name_rows_all_empty': facts['header_name_rows'] == [[], []],
        'success_status_exact': all(row.get('status') == 'success' for row in events),
        'status_code_error_type_null': all(row.get('status_code') is None and row.get('error_type') is None for row in events),
        'model_operation_provider_exact': facts['models'] == ['openai/gpt-6-luna', 'openai/gpt-6-luna'] and facts['operations'] == ['chat.completions.create', 'chat.completions.create'] and facts['providers'] == ['openai-compatible', 'openai-compatible'],
        'attribution_null': all(row.get('attribution') == {'callsite': None, 'source_file': None} for row in events),
    }
    if not all(shape.values()) or not all(semantics.values()):
        problems.append('schema v2 sidecar mismatch ' + rel)
    return {
        'artifact': rel,
        'run_id': run_id,
        'facts': facts,
        'shape_checks': shape,
        'semantic_checks': semantics,
        'null_only_capture_state_reading': 'all_null_absent',
        'capture_path_reading': 'observed_success_events_absent_none_empty_header_rows',
    }


def compute(repo):
    repo = Path(repo)
    root = repo / ROOT_REL
    problems = []
    # Canonical composition: the whole-tree contamination gate is a zero-byte
    # hard-stop — one symlink or non-regular entry anywhere under the capture
    # root (or a symlinked root/evidence-scope ancestor) means no evidence
    # byte is read at all. Detection is never read-and-judge; the gate runs
    # before the pinlist, the source manifest and every raw/cache/preflight/
    # invocation byte.
    gate_problems = []
    if bundle_entry_gate(root, 'schema-v2-provenance-live', gate_problems):
        raise ValueError('schema-v2-provenance-live evidence tree contamination — zero bytes read: ' + '; '.join(gate_problems[:3]))
    pins = check_pinset(root, problems)
    source = validate_source_manifest(root, problems)

    run = strict(root / 'raw/run.json')
    run_checks = {
        'measurement_input_commit_exact': run['pins'].get('mumei_demo_commit') == 'a6b10a8d5369f830b2e61e3be2fe7392ce031d4d',
        'mumei_agent_commit_exact': run['pins'].get('mumei_agent_commit') == '4bd93e39687621f74a34ffe72ec00b2a803249f3',
        'mumei_commit_exact': run['pins'].get('mumei_commit') == 'becfff7bcabd343dc3539afed9efd8711ab5917d',
        'binary_sha256_exact': run['pins'].get('mumei_bin_sha256') == 'cea02126aaf1edb4c77cfe6bf259a3d2cf0be8ac5363bff2b61b655ec89e8947',
        'key_booleans_exact': run['pins'].get('llm_key_set') is True and run['pins'].get('openai_api_key_set') is False,
        'schema_version_exact': run['protocol'].get('llm_provenance_schema_version') == 2,
        'capture_enabled_exact': run['protocol'].get('llm_provenance_capture') is True,
        'command_schema_v2_exact': '--llm-provenance-schema-version 2' in run['protocol'].get('command', ''),
        'specimen_exact': run['protocol'].get('specimens') == ['specimens/python/py-05-intutils'],
        'attempt_policy_exact': run['protocol'].get('max_attempts') == 2 and run['protocol'].get('jobs') == 1 and run['protocol'].get('audit_timeout') == 900 and run['protocol'].get('invocation_timeout') == 3900,
        'run_timestamps_exact': run.get('started_at') == '2026-12-11T06:44:20Z' and run.get('ended_at') == '2026-12-11T06:44:45Z',
    }

    cache = strict(root / 'raw/cache-policy.json')
    cache_checks = {
        'schema_exact': cache.get('schema') == 'mumei-demo.lane-c-cache-policy/v0',
        'cache_disabled_by_empty_value': cache.get('cache_disabled_by_empty_value') is True,
        'cache_dir_present_empty': cache.get('mumei_spec_cache_dir_present') is True and cache.get('mumei_spec_cache_dir_empty') is True,
        'dotenv_absent': cache.get('dotenv_absent_in_mumei_agent_checkout') is True,
        'override_absent': cache.get('load_dotenv_override_true_absent') is True,
        'schema_version_four': cache.get('spec_cache_schema_version') == 4,
        'blob_pins_exact': cache.get('code_to_spec_blob') == 'c9b4d4adc080b63700c72724e2d28e41ab558106' and cache.get('config_blob') == 'c5314db2d71b3e00d7de42209432017a2f68caf2',
        'cache_timestamp_exact': cache.get('recorded_at') == '2026-12-11T06:43:57.526423Z',
    }

    preflight = strict(root / 'raw/preflight/metadata.json')
    body_raw = (root / 'raw/preflight/response-body.bin').read_bytes()
    body = strict_bytes(body_raw)
    preflight_checks = {
        'status_200': preflight.get('status') == 200,
        'ok_true': preflight.get('ok') is True,
        'error_null': preflight.get('error') is None,
        'compatibility_dropped_empty': preflight.get('compatibility_dropped') == [],
        'endpoint_model_exact': preflight.get('base_url_host') == 'openrouter.ai' and preflight.get('model') == 'openai/gpt-6-luna',
        'key_booleans_exact': preflight.get('llm_api_key_set') is True and preflight.get('openai_api_key_set') is False,
        'body_digest_match': preflight.get('response_body_sha256') == sha_bytes(body_raw) and preflight.get('response_body_bytes') == len(body_raw),
        'response_id_matches_body': preflight.get('llm_response_id') == body.get('id'),
        'preflight_request_id_null': preflight.get('llm_request_id') is None,
        'request_id_headers_absent': 'request-id' not in preflight.get('response_headers', {}) and 'x-request-id' not in preflight.get('response_headers', {}),
        'preflight_timestamp_exact': preflight.get('captured_at') == '2026-12-11T06:43:27.604880Z',
        'preflight_cache_run_order': preflight.get('captured_at') == '2026-12-11T06:43:27.604880Z' and cache.get('recorded_at') == '2026-12-11T06:43:57.526423Z' and run.get('started_at') == '2026-12-11T06:44:20Z' and run.get('ended_at') == '2026-12-11T06:44:45Z',
    }

    sidecars = {
        'audit.json': validate_sidecar(root / JSON_SIDECAR, JSON_SIDECAR, problems),
        'audit.md': validate_sidecar(root / MARKDOWN_SIDECAR, MARKDOWN_SIDECAR, problems),
    }

    coverage = strict(root / (RAW_PREFIX + 'coverage.json'))
    binding = coverage.get('llm_provenance', {})
    artifact_rows = binding.get('artifacts') if isinstance(binding.get('artifacts'), list) else []
    binding_checks = {
        'schema_v1_exact': binding.get('schema') == 'mumei-demo.lane-c-llm-provenance-binding/v1',
        'capture_schema_v2_exact': binding.get('capture_schema') == 'mumei-agent.llm-provenance/v2',
        'exactly_two_artifacts': len(artifact_rows) == 2,
        'artifact_outputs_exact': sorted(row.get('output') for row in artifact_rows if isinstance(row, dict)) == ['audit.json', 'audit.md'] and len({row.get('output') for row in artifact_rows if isinstance(row, dict)}) == 2,
        'capture_meta_exact': coverage.get('meta', {}).get('llm_provenance_capture') is True and coverage.get('meta', {}).get('llm_provenance_capture_schema') == 'mumei-agent.llm-provenance/v2',
        'operational_boundary_present': 'operational provenance only' in binding.get('evidence_boundary', '') and 'production-acceptance evidence' in binding.get('evidence_boundary', ''),
    }
    expected_binding = {
        'audit.json': {'path': 'llm-provenance.jsonl', 'run_id': '04d72105ea1d4c9988f333e5769a6fc3'},
        'audit.md': {'path': 'llm-provenance.markdown.jsonl', 'run_id': '8f50dd44978f442c9f70824724d61f4b'},
    }
    binding_rows = {}
    for row in artifact_rows:
        output = row.get('output')
        want = expected_binding.get(output, {})
        rel = RAW_PREFIX + row.get('path', '')
        raw = (root / rel).read_bytes() if (root / rel).is_file() else b''
        checks = {
            'path_exact': row.get('path') == want.get('path'),
            'run_id_exact': row.get('run_id') == want.get('run_id'),
            'event_count_exact': row.get('event_count') == 2,
            'sha256_match': row.get('sha256') == sha_bytes(raw),
            'bytes_match': row.get('bytes') == len(raw),
        }
        binding_rows[output] = {'row': row, 'checks': checks}
        binding_checks[output + '_row_exact'] = all(checks.values())

    audit = strict(root / (RAW_PREFIX + 'audit.json'))
    usage = audit.get('llm_usage', {})
    audit_checks = {
        'success_true': audit.get('success') is True,
        'verification_status_verified': audit.get('verification_status') == 'verified',
        'errors_empty': audit.get('errors') == [] and audit.get('heal_errors') == [],
        'findings_empty': audit.get('findings') == [],
        'usage_exact': usage == {'calls': 2, 'prompt_tokens': 3946, 'completion_tokens': 1745, 'total_tokens': 5691},
        'lower_bound_holds': usage.get('calls') == 2 and len(sidecars['audit.json']['facts']['response_ids']) >= usage['calls'],
    }

    attempts = strict_jsonl(root / 'raw/invocations/specimens/python/py-05-intutils/attempts.jsonl')
    stdout_raw = (root / 'raw/invocations/specimens/python/py-05-intutils/attempt-01.stdout').read_bytes()
    stderr_raw = (root / 'raw/invocations/specimens/python/py-05-intutils/attempt-01.stderr').read_bytes()
    attempt_checks = {
        'exactly_one_attempt': len(attempts) == 1,
        'success_exit_zero': len(attempts) == 1 and attempts[0].get('outcome') == 'success' and attempts[0].get('exit_code') == 0,
        'failure_signature_null': len(attempts) == 1 and attempts[0].get('failure_signature') is None,
        'stdout_digest_match': len(attempts) == 1 and attempts[0].get('stdout_sha256') == sha_bytes(stdout_raw),
        'stderr_digest_match': len(attempts) == 1 and attempts[0].get('stderr_sha256') == sha_bytes(stderr_raw),
        'stderr_empty': stderr_raw == b'',
        'attempt_keys_exact': len(attempts) == 1 and set(attempts[0]) == {'attempt', 'ended_at', 'exit_code', 'failure_signature', 'outcome', 'seconds', 'specimen', 'started_at', 'stderr_sha256', 'stdout_sha256'},
        'attempt_specimen_exact': len(attempts) == 1 and attempts[0].get('specimen') == 'specimens/python/py-05-intutils' and attempts[0].get('attempt') == 1,
        'attempt_times_exact': len(attempts) == 1 and attempts[0].get('started_at') == '2026-12-11T06:44:20Z' and attempts[0].get('ended_at') == '2026-12-11T06:44:45Z' and attempts[0].get('seconds') == 24.4,
    }

    report = ' '.join((root / 'docs/2026-12-11-lane-c-schema-v2-provenance-validation.md').read_text().split())
    prereg = ' '.join((root / 'docs/2026-12-11-lane-c-schema-v2-provenance-validation-preregistration.md').read_text().split())
    digest_rows_present = all(PINS[rel][0] in report and str(PINS[rel][1]) in report for rel in PINS if rel.startswith('raw/'))
    report_checks = {
        'raw_digest_rows_present': digest_rows_present,
        'merge_patch_digest_present': 'f058849e17e960b5f78ca0babe535c68e56d2aec228d59b38088306bf45924e9' in report and '61163 bytes' in report and '0ffe961c3de35748904b753de094f378669b42d2' in report,
        'capture_path_boundary_present': 'capture-path fact' in report and 'does not prove provider non-emission' in report and 'complete wire visibility' in report,
        'unresolved_reading_present': 'unresolved_provider_or_capture' in report and 'all_null_absent' in report,
        'no_wire_truth_claim': 'wire truth' in report and 'not proof of either provider non-emission or a capture defect' in report,
        'prereg_command_present': '--llm-provenance-schema-version 2' in prereg,
        'prereg_forward_input_gate_present': 'merge commit of this pre-registration PR' in prereg and 'scratch worktree is clean at exactly the merge commit' in prereg,
        'prereg_boundary_present': 'capture-state fields may narrow which capture-path facts' in prereg and 'do not prove provider emission, provider non-emission' in prereg,
    }

    scan_hits = []
    for path in root.rglob('*'):
        if path.is_file() and path.name != 'CONSUMER_PINLIST.sha256':
            data = path.read_bytes()
            for token in [b'sk-or-', b'OPENROUTER_API_KEY=', b'/home/ubuntu', b'Bearer ']:
                if token in data:
                    scan_hits.append(path.relative_to(root).as_posix() + ':' + token.decode('ascii', 'replace'))
    if scan_hits:
        problems.append('secret or local path scan hit')

    aggregate_checks = {
        'run_protocol': run_checks,
        'cache_policy': cache_checks,
        'preflight': preflight_checks,
        'coverage_binding': binding_checks,
        'audit': audit_checks,
        'invocation': attempt_checks,
        'report': report_checks,
        'no_secret_or_local_path_scan_hits': not scan_hits,
    }
    for section, checks in aggregate_checks.items():
        if section != 'no_secret_or_local_path_scan_hits' and not all(checks.values()):
            problems.append('schema v2 aggregate mismatch ' + section)

    response_ids = [value for sidecar in sidecars.values() for value in sidecar['facts']['response_ids']]
    request_ids = [value for sidecar in sidecars.values() for value in sidecar['facts']['request_ids']]
    states = [value for sidecar in sidecars.values() for value in sidecar['facts']['capture_states']]
    sources = [value for sidecar in sidecars.values() for value in sidecar['facts']['capture_sources']]
    header_rows = [value for sidecar in sidecars.values() for value in sidecar['facts']['header_name_rows']]
    state_counts = {state: states.count(state) for state in ['unobserved', 'absent', 'unambiguous', 'conflict', 'invalid']}
    source_counts = {source_name: sources.count(source_name) for source_name in ['response_header', 'sdk_fallback', 'none']}
    header_row_counts = {'[]': 0, '[x-request-id]': 0, '[request-id]': 0, '[x-request-id,request-id]': 0}
    for row in header_rows:
        label = '[' + ','.join(row) + ']'
        if label in header_row_counts:
            header_row_counts[label] += 1
    if all(value is None for value in request_ids):
        if any(state in {'conflict', 'invalid'} for state in states):
            null_reading = 'null_with_conflict_or_invalid'
        elif all(state == 'absent' for state in states):
            null_reading = 'all_null_absent'
        elif all(state == 'unobserved' for state in states):
            null_reading = 'all_null_unobserved'
        else:
            null_reading = 'mixed_null_states'
    else:
        null_reading = 'some_request_id_present'

    result = {
        'schema': S,
        'artifact_pins': pins,
        'source': {
            'repo': SOURCE_REPO,
            'commit': SOURCE_COMMIT,
            'pull_requests': SOURCE_PRS,
            'manifest': source,
        },
        'run_protocol': {
            'measurement_input_commit': run['pins']['mumei_demo_commit'],
            'mumei_agent_commit': run['pins']['mumei_agent_commit'],
            'mumei_commit': run['pins']['mumei_commit'],
            'specimens': run['protocol']['specimens'],
            'llm_provenance_schema_version': run['protocol']['llm_provenance_schema_version'],
            'checks': run_checks,
        },
        'cache_policy': {'checks': cache_checks},
        'preflight': {
            'status': preflight.get('status'),
            'response_id_present': type(preflight.get('llm_response_id')) is str,
            'request_id_present': preflight.get('llm_request_id') is not None,
            'checks': preflight_checks,
        },
        'sidecars': sidecars,
        'coverage_binding': {'checks': binding_checks, 'artifacts': binding_rows},
        'audit': {'llm_usage': usage, 'checks': audit_checks},
        'invocation': {'attempt_count': len(attempts), 'checks': attempt_checks},
        'report': {'checks': report_checks},
        'capture_state_summary': {
            'observed_success_events_across_two_sidecars': sum(sidecar['facts']['success_count'] for sidecar in sidecars.values()),
            'per_sidecar_success_events': 2,
            'response_id_captured_across_two_sidecars': sum(value is not None for value in response_ids),
            'request_id_null_across_two_sidecars': sum(value is None for value in request_ids),
            'state_counts': state_counts,
            'source_counts': source_counts,
            'header_name_rows': header_row_counts,
            'null_only_capture_state_reading': null_reading,
        },
        'established': 'within the vendored schema-v2 bytes, all four observed successful audit events across the two sidecars recorded response IDs, null request IDs, capture state absent, source none, and empty canonical header-name rows; the v1 binding to capture schema v2 is byte-consistent',
        'not_established': [
            'provider non-emission or any other wire-level cause of request-ID absence',
            'complete wire visibility or universal provider behavior',
            'pre-change audit-call capture behavior or historical sidecar reinterpretation',
            'correctness, defect absence, finding truth or falsity, extraction quality, semantic equivalence, adequacy, approval, or production acceptance',
            'network authenticity or producer chain-of-custody beyond source-repository byte pinning',
        ],
        'boundary': 'consumer byte pinning and structural recomputation only; schema-v2 capture-state rows are capture-path facts, never wire truth, implementation correctness proof, provider-behavior proof, measurement truth, or production-acceptance evidence',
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
            'file_count': len(PINS),
            'observed_success_events_across_two_sidecars': expected['capture_state_summary']['observed_success_events_across_two_sidecars'],
            'per_sidecar_success_events': expected['capture_state_summary']['per_sidecar_success_events'],
            'null_only_capture_state_reading': expected['capture_state_summary']['null_only_capture_state_reading'],
            'source_commit': SOURCE_COMMIT,
        },
        'boundary': 'consumer byte pinning and structural recomputation only; never wire truth, provider behavior, correctness, adequacy, approval, or production acceptance',
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repo', type=Path)
    parser.add_argument('artifact', type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(args.repo, args.artifact), sort_keys=True))


if __name__ == '__main__':
    main()
