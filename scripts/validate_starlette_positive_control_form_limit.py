#!/usr/bin/env python3
"""Validate vendored Starlette positive-control form-limit evidence."""
import argparse
import hashlib
import json
import math
import re
import shlex
from pathlib import Path

try:
    import evidence_containment as ec
except ImportError:
    import sys as _sysc
    _sysc.path.insert(0, str(Path(__file__).resolve().parent))
    import evidence_containment as ec

S = 'mumei-audit-consumer-pilot.starlette-positive-control-form-limit/v0'
VS = 'mumei-audit-consumer-pilot.starlette-positive-control-form-limit-validation/v0'
SOURCE_S = 'mumei-audit-consumer-pilot.starlette-positive-control-source/v0'
ROOT_REL = Path('evidence/starlette-positive-control-form-limit')
SOURCE_REPO = 'mumei-lang/mumei-demo'
SOURCE_COMMIT = '9de2528ba8c35f75c58ce8b61b364975ffda7ca8'
SOURCE_PRS = [846, 848, 849]
PINLIST_PIN = ('98e6f9ac6436eb788a1f5077fee59ba464212199a519b4a4d050023c1960f900', 2160)
SOURCE_BOUNDARY = 'source provenance metadata only; it binds copied bytes to one producer repository revision and does not establish measurement truth, finding truth, exploitability, correctness, adequacy, approval, or production acceptance'
TARGET_SHA256 = '346c4d5e6ed5da701a49ef198eb0ff11d9ea49298538cc620782b13ea200664f'
EXECUTION_COMMIT = '9c083e5eb5a400025cc8d026536917a323959197'
ARTIFACT_ROOT_SUFFIX = 'proofs/oss_positive_control_starlette_form_limit'
INPUT_ROW_KEYS = {'run_id', 'artifact_path', 'source_path', 'source_commit', 'upstream_git_blob_sha1', 'bytes', 'sha256'}
RUN_ROW_KEYS = {'run_id', 'order', 'command', 'workdir', 'input_dir', 'audit_json', 'sarif_json', 'stdout', 'stderr', 'exit_code', 'duration_seconds', 'external_timeout_seconds'}
ENVIRONMENT_CHECK_KEYS = {
    'llm_api_key_absent',
    'openai_api_key_absent',
    'mumei_spec_cache_dir_empty',
    'python_dotenv_disabled',
    'dotenv_absent_in_mumei_agent_checkout',
    'mumei_binary_sha256_match',
    'uv_lock_sha256_match',
    'pyproject_sha256_match',
    'python_version_match',
}
BOUNDARY = 'consumer byte pinning and structural recomputation only; never measurement truth, finding truth, exploitability, patch correctness, adequacy, approval, or production acceptance'

PINS = {
    'docs/2026-12-11-starlette-positive-control-execution.md': ('0a7daa47e69ec460f416dd155859ba50f91a3aebb59d95b895c8b778fa4913c0', 11063),
    'docs/2026-12-11-starlette-positive-control-preregistration.md': ('13d027a3a7d6a92c99168741d41690434d7e20abcd91917958de27c4b1b1b788', 27076),
    'raw/input_snapshot_manifest.json': ('b69ea3b87cb1efe598672ebc8b5824170b59ed12465ef63b379da4170461495a', 1883),
    'raw/inputs/patched/starlette/formparsers.py': ('748b5a89cb7ab2a54b994b3cd9d96db0b5250f33c0481a193c807cc722257ec6', 12079),
    'raw/inputs/patched/starlette/requests.py': ('8691b01ae49ecfa085fe6419343678f73b77c92fc63a411106a77d8e9bf0ac44', 12708),
    'raw/inputs/vulnerable/starlette/formparsers.py': ('02ce7ad4d0c090cedc6fda32a8efe2b14bd40c24eba92f70aa9be7979a8606dc', 11143),
    'raw/inputs/vulnerable/starlette/requests.py': ('8ff5749426520d23b0ed5960ff591bcca59c32c3b2a4cf3543578a968b0b35f6', 12303),
    'raw/run_manifest.json': ('29628c1d83e14288d1ca26b2fc51e5c12cecea86fc8dcbce8f47e98e106add4d', 4406),
    'raw/starlette-LICENSE.md': ('dcb95677a02240243187e964f941847d19b17821cf99e5afae684fab328c19bf', 1518),
    'raw/starlette_form_patched.audit.json': ('cf0c34c23bf2476c450bef77933acfa72033829cfd96e6c195c577074f097a24', 108339),
    'raw/starlette_form_patched.sarif.json': ('c521c65af3a448ab6d7ac5bcf0a1d117fa9bc86f870e02d0505d9d36c9fa19ae', 3026),
    'raw/starlette_form_patched.stderr.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/starlette_form_patched.stdout.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/starlette_form_vulnerable.audit.json': ('5792491dec32dbacb7f37c74aeeccfcf9d22ea2a52185875855133979b1b1e16', 106268),
    'raw/starlette_form_vulnerable.sarif.json': ('85f001d6b3dc835947ada317b0f5369ebac5113f0cf13c27823a71868cb47354', 3026),
    'raw/starlette_form_vulnerable.stderr.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/starlette_form_vulnerable.stdout.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/target_manifest.json': ('346c4d5e6ed5da701a49ef198eb0ff11d9ea49298538cc620782b13ea200664f', 6225),
    'raw/triage_verdicts.json': ('59c534c5e4ecd08656a034af72eba622786ebce788ae788343e00c77520fd391', 21513),
    'source-manifest.json': ('888f0f51b9f3ced51d980cd99ba8a6afcafacf94135cfecba46b2c36a18184e3', 7210),
}
BLOBS = {
    'docs/2026-12-11-starlette-positive-control-execution.md': 'e68ba5362015a5e4bd4780d468161824cbb79fa2',
    'docs/2026-12-11-starlette-positive-control-preregistration.md': 'df7a73e80e44d43e4b3fec31bc218d2274eba48f',
    'raw/input_snapshot_manifest.json': '1763e9cad43c3d6199d04999ec6215e01edc78da',
    'raw/inputs/patched/starlette/formparsers.py': '3f3c598f45428436e518ea70555525fe41a0942c',
    'raw/inputs/patched/starlette/requests.py': 'd4f3f4be6d2159b0c2a5838f13ea2ce7e683398e',
    'raw/inputs/vulnerable/starlette/formparsers.py': 'b339f39dfa9602648dc9e49d06053e40e005948b',
    'raw/inputs/vulnerable/starlette/requests.py': '1b036567f6dbee53274407d595cc933bdadf263b',
    'raw/run_manifest.json': '51756847a4834c8c7f329ebdf4c274b0855e77c3',
    'raw/starlette-LICENSE.md': 'd16a60ec5b9963ef86b35a52ac92227014618e6c',
    'raw/starlette_form_patched.audit.json': '678e450d3f30f7c5c0bb6656eb4c7685b5d57d27',
    'raw/starlette_form_patched.sarif.json': '3bc4ec9da820a6882a48ccd1ece837d37bb704e3',
    'raw/starlette_form_patched.stderr.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/starlette_form_patched.stdout.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/starlette_form_vulnerable.audit.json': '51408f78b67b53d8d1c953d1e2c7d3c2aaf09b82',
    'raw/starlette_form_vulnerable.sarif.json': 'e4a6d3510f51c4dd1aa218de7080678b93a881a1',
    'raw/starlette_form_vulnerable.stderr.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/starlette_form_vulnerable.stdout.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/target_manifest.json': '1a7a4f97df90387df9e351d207d2c28000261927',
    'raw/triage_verdicts.json': '88f0a232ed4d0e36eedb5a4c74aa4c8a15368513',
}
SOURCE_PATHS = {
    'docs/2026-12-11-starlette-positive-control-execution.md': 'docs/analysis/2026-12-11-starlette-positive-control-execution.md',
    'docs/2026-12-11-starlette-positive-control-preregistration.md': 'docs/analysis/2026-12-11-starlette-positive-control-preregistration.md',
}
for name in sorted(PINS):
    if name.startswith('raw/'):
        SOURCE_PATHS[name] = 'proofs/oss_positive_control_starlette_form_limit/' + name[4:]

RAW_FILES = {
    'input_snapshot_manifest.json',
    'inputs/patched/starlette/formparsers.py',
    'inputs/patched/starlette/requests.py',
    'inputs/vulnerable/starlette/formparsers.py',
    'inputs/vulnerable/starlette/requests.py',
    'run_manifest.json',
    'starlette-LICENSE.md',
    'starlette_form_patched.audit.json',
    'starlette_form_patched.sarif.json',
    'starlette_form_patched.stderr.txt',
    'starlette_form_patched.stdout.txt',
    'starlette_form_vulnerable.audit.json',
    'starlette_form_vulnerable.sarif.json',
    'starlette_form_vulnerable.stderr.txt',
    'starlette_form_vulnerable.stdout.txt',
    'target_manifest.json',
    'triage_verdicts.json',
}
RUN_IDS = ['starlette_form_vulnerable', 'starlette_form_patched']
BUCKETS = [
    'positive_control_candidate_unconfirmed',
    'unadjudicated_machine_finding',
    'unsupported_or_inconclusive',
    'environment_or_budget_failure',
]
VERIFICATION_STATUSES = {'verified', 'refuted', 'unverifiable', 'no_runtime_atoms'}
FUNCTION_VERIFICATION_STATUSES = {'verified', 'refuted', 'unverifiable', 'blocked'}
CONCLUSIVE = {'verified', 'refuted'}
SOLVER_ENVIRONMENT_MARKERS = ('timeout', 'timed out', 'deadline exceeded')
SOLVER_INCONCLUSIVE_MARKERS = ('mumei verify failed', 'status=unknown', 'solver unknown', 'z3 unknown', 'input_error', 'inconclusive')
FORBIDDEN_SECRET_PATTERNS = ('sk-or-', 'Bearer ', 'OPENROUTER_API_KEY=', 'OPENAI_API_KEY=', 'LLM_API_KEY=')
FORBIDDEN_FLAGS = ('--enable-native-replay', '--enable-body-port', '--auto-heal', '--auto-migrate', '--llm-provenance-output')
HEX64 = re.compile(r'^[0-9a-f]{64}$')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def reject_nonjson(value):
    raise ValueError('non-json constant')


def strict_json(path):
    def hook(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate key')
            out[key] = value
        return out

    try:
        return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=hook, parse_constant=reject_nonjson)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f'strict json unreadable: {path.name}') from exc


def strict_object(path):
    value = strict_json(path)
    if not isinstance(value, dict):
        raise TypeError(f'strict json root not object: {path.name}')
    return value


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


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def zero_llm_usage(value):
    if value is None:
        return True
    return isinstance(value, dict) and type(value.get('calls')) is int and value.get('calls') == 0


def string_list(value):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        return None
    return list(value)


def function_verification_mapping_valid(value):
    if value is None:
        return True
    if not isinstance(value, dict):
        return False
    return all(isinstance(key, str) and isinstance(status, str) and status in FUNCTION_VERIFICATION_STATUSES for key, status in value.items())


def verification_surface_valid(audit):
    if audit.get('verification_status') not in VERIFICATION_STATUSES:
        return False
    rows = audit.get('file_results')
    if not isinstance(rows, list):
        return False
    for row in rows:
        if not isinstance(row, dict):
            return False
        if row.get('verification_status') not in VERIFICATION_STATUSES:
            return False
        if not function_verification_mapping_valid(row.get('function_verification')):
            return False
    directory_mapping = audit.get('function_verification')
    if directory_mapping is not None:
        if not isinstance(directory_mapping, dict):
            return False
        for key, mapping in directory_mapping.items():
            if not isinstance(key, str) or not function_verification_mapping_valid(mapping):
                return False
    return True


def extraction_totals(rows):
    statuses = {row.get('source_file'): row.get('extraction_status') for row in rows}
    full_files = sorted(path for path, status in statuses.items() if status == 'full')
    partial_files = sorted(path for path, status in statuses.items() if status == 'partial')
    failed_files = sorted(path for path, status in statuses.items() if status == 'failed')
    total = len(statuses)
    if total == 0 or len(failed_files) == total:
        status = 'failed'
    elif failed_files or partial_files:
        status = 'partial'
    else:
        status = 'full_success'
    return {
        'status': status,
        'total_files': total,
        'full_count': len(full_files),
        'partial_count': len(partial_files),
        'failed_count': len(failed_files),
        'full_files': full_files,
        'partial_files': partial_files,
        'failed_files': failed_files,
    }


def hidden_operational_errors(audit):
    messages = []
    top_errors = string_list(audit.get('errors'))
    if top_errors is not None:
        messages.extend(top_errors)
    rows = audit.get('file_results')
    if isinstance(rows, list):
        for row in rows:
            if isinstance(row, dict):
                row_errors = string_list(row.get('errors'))
                if row_errors is not None:
                    messages.extend(row_errors)
    surfaced = set()
    findings = audit.get('findings')
    if isinstance(findings, list):
        for finding in findings:
            if isinstance(finding, dict) and (finding.get('evidence_tier') == 'environment' or finding.get('triage_bucket') == 'operational'):
                message = finding.get('message')
                if isinstance(message, str):
                    surfaced.add(message)
    return [message for message in messages if message not in surfaced]


def add(problems, condition, problem):
    if not condition:
        problems.append(problem)


def exact_keys(obj, keys, label, problems):
    if not isinstance(obj, dict) or set(obj) != keys:
        problems.append(f'{label} key set mismatch')
        return False
    return True


def normalize(text):
    return ' '.join(text.casefold().split())


def function_statuses(mapping):
    if not isinstance(mapping, dict):
        return []
    statuses = []
    for value in mapping.values():
        if isinstance(value, str):
            statuses.append(value)
        elif isinstance(value, dict):
            statuses.extend(item for item in value.values() if isinstance(item, str))
    return statuses


def non_empty_conclusive_function_projection(value):
    return isinstance(value, dict) and bool(value) and all(isinstance(v, str) and v in CONCLUSIVE for v in value.values())


def non_empty_conclusive_directory_projection(value):
    return isinstance(value, dict) and bool(value) and all(non_empty_conclusive_function_projection(v) for v in value.values())


def verification_conclusive_for_miss(audit):
    directory_status = audit.get('verification_status')
    if directory_status not in CONCLUSIVE:
        return False
    directory_mapping = audit.get('function_verification')
    if directory_status == 'refuted' and not non_empty_conclusive_directory_projection(directory_mapping):
        return False
    rows = audit.get('file_results')
    if not isinstance(rows, list):
        return False
    for row in rows:
        if not isinstance(row, dict) or row.get('verification_status') not in CONCLUSIVE:
            return False
        if row.get('verification_status') == 'refuted' and not non_empty_conclusive_function_projection(row.get('function_verification')):
            return False
        if any(status not in CONCLUSIVE for status in function_statuses(row.get('function_verification'))):
            return False
    return all(status in CONCLUSIVE for status in function_statuses(directory_mapping))


def extraction_surface_complete(audit):
    extraction = audit.get('extraction_summary') if isinstance(audit.get('extraction_summary'), dict) else {}
    return extraction.get('status') == 'full_success' and not audit.get('errors') and not audit.get('skipped_rate_limited_files')


def candidate_file_match(finding):
    source = finding.get('source_file')
    if not isinstance(source, str):
        return False
    normalized = source.replace('\\', '/').rstrip('/')
    return normalized.endswith(('inputs/vulnerable/starlette/formparsers.py', 'inputs/vulnerable/starlette/requests.py'))


def candidate_match(finding, terms):
    if not isinstance(finding, dict):
        return False
    fields = []
    for key in ('message', 'rule_id', 'title', 'description', 'evidence'):
        value = finding.get(key)
        fields.append(value if isinstance(value, str) else '')
    haystack = normalize('\x1f'.join(fields))
    return candidate_file_match(finding) and any(normalize(term) in haystack for term in terms)


def solver_failure_bucket(finding):
    message = finding.get('message')
    if not isinstance(message, str):
        return None
    text = normalize(message)
    solver_context = any(marker in text for marker in ('mumei', 'z3', 'solver', 'verify', 'verification'))
    if 'mumei verify failed to start' in text or (solver_context and any(marker in text for marker in SOLVER_ENVIRONMENT_MARKERS)):
        return 'environment_or_budget_failure'
    if any(marker in text for marker in SOLVER_INCONCLUSIVE_MARKERS):
        return 'unsupported_or_inconclusive'
    return None


def pre_adjudication_bucket(finding, matched):
    if matched:
        return 'positive_control_candidate_unconfirmed'
    solver_bucket = solver_failure_bucket(finding)
    if solver_bucket is not None:
        return solver_bucket
    if finding.get('evidence_tier') == 'environment' or finding.get('triage_bucket') == 'operational':
        return 'environment_or_budget_failure'
    if finding.get('evidence_tier') == 'unsupported_extraction' or finding.get('triage_bucket') == 'model_limitation':
        return 'unsupported_or_inconclusive'
    return 'unadjudicated_machine_finding'


def expected_source_manifest():
    rows = []
    for copied in sorted(PINS):
        if copied == 'source-manifest.json':
            continue
        rows.append({
            'bytes': PINS[copied][1],
            'copied_path': copied,
            'sha256': PINS[copied][0],
            'source_git_blob': BLOBS[copied],
            'source_path': SOURCE_PATHS[copied],
        })
    return {
        'boundary': SOURCE_BOUNDARY,
        'files': rows,
        'schema': SOURCE_S,
        'source_commit': SOURCE_COMMIT,
        'source_pull_requests': SOURCE_PRS,
        'source_repo': SOURCE_REPO,
    }


def canonical(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + '\n').encode()


def validate_pinning(repo, problems):
    root = repo / ROOT_REL
    if not root.is_dir():
        return root, None, ['evidence root missing']
    if ec.bundle_entry_gate(root, 'starlette evidence', problems):
        return None, None, problems
    pinlist = root / 'CONSUMER_PINLIST.sha256'
    if not pinlist.is_file():
        problems.append('pinlist missing')
        return root, None, problems
    pin_bytes = pinlist.read_bytes()
    add(problems, sha256(pin_bytes) == PINLIST_PIN[0] and len(pin_bytes) == PINLIST_PIN[1], 'pinlist digest/size mismatch')
    entries = {}
    malformed = False
    try:
        pin_lines = pin_bytes.decode('utf-8').splitlines()
    except UnicodeDecodeError:
        problems.append('pinlist is not utf-8')
        return root, None, problems
    for line in pin_lines:
        parts = line.split(' ', 2)
        if len(parts) != 3 or not HEX64.fullmatch(parts[0]) or not parts[1].isdigit() or not parts[2] or parts[2].startswith('/') or '..' in Path(parts[2]).parts:
            malformed = True
            continue
        if parts[2] in entries:
            malformed = True
        entries[parts[2]] = (parts[0], int(parts[1]))
    add(problems, not malformed, 'pinlist malformed or duplicate row')
    expected_entries = dict(PINS)
    add(problems, entries == expected_entries, 'pinlist rows do not exactly match pinned evidence set')
    present = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    add(problems, present == set(PINS) | {'CONSUMER_PINLIST.sha256'}, 'evidence closed file set mismatch')
    symlinks = sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_symlink())
    add(problems, not symlinks, 'evidence contains symlink entries')
    for rel, (digest, size) in PINS.items():
        path = root / rel
        if not path.is_file():
            problems.append(f'missing pinned file: {rel}')
            continue
        data = path.read_bytes()
        add(problems, len(data) == size and sha256(data) == digest, f'pinned file digest/size mismatch: {rel}')
        if rel in BLOBS:
            add(problems, git_blob_sha1(data) == BLOBS[rel], f'pinned file git blob mismatch: {rel}')
    for rel in sorted(PINS):
        if rel.endswith('.json') and (root / rel).is_file():
            try:
                strict_json(root / rel)
            except ValueError:
                problems.append(f'strict json unreadable: {rel}')
    secret_hits = []
    for rel in sorted(PINS):
        if not (root / rel).is_file():
            continue
        data = (root / rel).read_bytes()
        if any(pattern.encode() in data for pattern in FORBIDDEN_SECRET_PATTERNS):
            secret_hits.append(rel)
    add(problems, not secret_hits, 'secret-shaped bytes in vendored evidence')
    source_path = root / 'source-manifest.json'
    source = None
    if source_path.is_file():
        source_bytes = source_path.read_bytes()
        expected_source = expected_source_manifest()
        add(problems, source_bytes == canonical(expected_source), 'source manifest canonical bytes mismatch')
        try:
            source = strict_json(source_path)
        except ValueError:
            source = None
        if source is not None:
            add(problems, source == expected_source, 'source manifest semantic mismatch')
    return root, source, problems


def bucket_counts(rows, run_id):
    counts = dict.fromkeys(BUCKETS, 0)
    for row in rows:
        if row['run_id'] == run_id:
            counts[row['bucket']] += 1
    return counts


def validate_semantics(root, problems):
    target = strict_object(root / 'raw/target_manifest.json')
    inputs_manifest = strict_object(root / 'raw/input_snapshot_manifest.json')
    run_manifest = strict_object(root / 'raw/run_manifest.json')
    triage = strict_object(root / 'raw/triage_verdicts.json')
    audits = {run_id: strict_object(root / f'raw/{run_id}.audit.json') for run_id in RUN_IDS}
    vulnerable_sarif = strict_json(root / 'raw/starlette_form_vulnerable.sarif.json')
    patched_sarif = strict_json(root / 'raw/starlette_form_patched.sarif.json')
    add(problems, isinstance(vulnerable_sarif, dict) and isinstance(patched_sarif, dict), 'sarif roots not objects')

    add(problems, sha256((root / 'raw/target_manifest.json').read_bytes()) == TARGET_SHA256, 'target manifest sha256 mismatch')
    add(problems, set(target) == {'artifact_policy', 'cohort_id', 'lane', 'license_file', 'positive_control', 'preregistration', 'registration_status', 'schema', 'selection', 'targets', 'toolchain'}, 'target top-level keys mismatch')
    add(problems, target.get('schema') == 'mumei-demo.oss-positive-control-target-manifest/v0', 'target schema mismatch')
    add(problems, target.get('registration_status') == 'pre_registered', 'target registration status mismatch')
    add(problems, target.get('cohort_id') == 'starlette-form-limit-positive-control-2026-12-11', 'cohort id mismatch')
    lane = target.get('lane')
    add(problems, isinstance(lane, dict) and lane.get('lane_id') == 'deterministic_static_lane_no_llm' and lane.get('llm_calls_permitted') is False and lane.get('target_code_executed') is False and lane.get('network_exploit_or_server_execution_permitted') is False, 'lane boundary mismatch')
    add(problems, isinstance(lane, dict) and lane.get('required_unset_env') == ['LLM_API_KEY', 'OPENAI_API_KEY'] and lane.get('required_empty_env') == ['MUMEI_SPEC_CACHE_DIR'] and lane.get('required_env_assignments') == {'PYTHON_DOTENV_DISABLED': '1'}, 'lane environment contract mismatch')
    positive = target.get('positive_control')
    add(problems, isinstance(positive, dict) and positive.get('advisory') == {'cve': 'CVE-2026-54283', 'cwe': 'CWE-770', 'ghsa': 'GHSA-82w8-qh3p-5jfq', 'pysec': 'PYSEC-2026-249'}, 'advisory metadata mismatch')
    add(problems, isinstance(positive, dict) and positive.get('confirmation_requires_independent_human') is True, 'independent-human requirement missing')
    terms = positive.get('candidate_match_terms') if isinstance(positive, dict) else []
    add(problems, terms == ['max_fields', 'max_part_size', 'field count', 'field size', 'resource limit', 'unbounded form', 'form parser', 'parameter propagation'], 'candidate terms mismatch')
    targets = target.get('targets')
    add(problems, isinstance(targets, list) and [t.get('run_id') for t in targets if isinstance(t, dict)] == RUN_IDS, 'target run order mismatch')
    policy = target.get('artifact_policy')
    add(problems, isinstance(policy, dict) and set(policy.get('exact_execution_files', [])) == RAW_FILES, 'artifact policy exact set mismatch')
    raw_present = {p.relative_to(root / 'raw').as_posix() for p in (root / 'raw').rglob('*') if p.is_file()}
    add(problems, raw_present == RAW_FILES, 'raw closed artifact set mismatch')
    license_pin = target.get('license_file')
    license_data = (root / 'raw/starlette-LICENSE.md').read_bytes()
    add(problems, isinstance(license_pin, dict) and license_pin.get('path') == 'starlette-LICENSE.md' and len(license_data) == license_pin.get('bytes') and sha256(license_data) == license_pin.get('sha256'), 'license bytes do not match target pin')
    policy_runs = policy.get('runs', []) if isinstance(policy, dict) else []
    policy_input_dirs = {row.get('run_id'): row.get('input_dir') for row in policy_runs if isinstance(row, dict)}

    target_rows = []
    if isinstance(targets, list):
        for target_row in targets:
            if isinstance(target_row, dict):
                for file_row in target_row.get('files', []):
                    target_rows.append((target_row['run_id'], file_row))
    add(problems, isinstance(inputs_manifest, dict) and set(inputs_manifest) == {'target_manifest_sha256', 'extracted_at_utc', 'extraction_method', 'files'}, 'input snapshot top-level keys mismatch')
    add(problems, isinstance(inputs_manifest, dict) and inputs_manifest.get('target_manifest_sha256') == TARGET_SHA256, 'input snapshot target hash mismatch')
    add(problems, isinstance(inputs_manifest, dict) and inputs_manifest.get('extraction_method') == 'git-show-read-only', 'input extraction method mismatch')
    input_rows = inputs_manifest.get('files') if isinstance(inputs_manifest, dict) else []
    add(problems, isinstance(input_rows, list) and len(input_rows) == 4, 'input snapshot row count mismatch')
    add(problems, isinstance(input_rows, list) and all(isinstance(row, dict) and set(row) == INPUT_ROW_KEYS for row in input_rows), 'input snapshot row keys mismatch')
    expected_inputs = []
    if len(target_rows) == 4:
        for run_id, file_row in target_rows:
            filename = file_row['path'].split('/')[-1]
            expected_inputs.append({
                'run_id': run_id,
                'artifact_path': f"inputs/{'vulnerable' if run_id == RUN_IDS[0] else 'patched'}/starlette/{filename}",
                'source_path': file_row['path'],
                'source_commit': next(t['commit_sha'] for t in targets if t['run_id'] == run_id),
                'upstream_git_blob_sha1': file_row['git_blob_sha1'],
                'bytes': file_row['bytes'],
                'sha256': file_row['sha256'],
            })
        add(problems, input_rows == expected_inputs, 'input snapshot rows do not match target pins')
    for row in input_rows if isinstance(input_rows, list) else []:
        rel = row.get('artifact_path') if isinstance(row, dict) else None
        rp = ec.pin_read_problems(root / 'raw', rel) if isinstance(rel, str) else ['input artifact_path is not a string']
        if rp:
            problems.extend(rp)
            continue
        artifact = root / 'raw' / row['artifact_path']
        if not artifact.is_file():
            problems.append('vendored upstream input missing: ' + row['artifact_path'])
            continue
        data = artifact.read_bytes()
        add(problems, len(data) == row['bytes'] and sha256(data) == row['sha256'], 'vendored upstream input byte mismatch')

    add(problems, set(run_manifest) == {'target_manifest_sha256', 'started_at_utc', 'completed_at_utc', 'mumei_demo_commit', 'toolchain', 'environment_checks', 'runs'}, 'run manifest top-level keys mismatch')
    add(problems, run_manifest.get('target_manifest_sha256') == TARGET_SHA256, 'run manifest target hash mismatch')
    add(problems, run_manifest.get('mumei_demo_commit') == EXECUTION_COMMIT, 'execution commit mismatch')
    add(problems, run_manifest.get('toolchain') == target.get('toolchain'), 'run toolchain mismatch')
    checks = run_manifest.get('environment_checks')
    add(problems, isinstance(checks, dict) and set(checks) == ENVIRONMENT_CHECK_KEYS and all(v is True for v in checks.values()), 'environment checks not exact true set')
    runs = run_manifest.get('runs')
    add(problems, isinstance(runs, list) and len(runs) == 2 and [r.get('run_id') for r in runs] == RUN_IDS and [r.get('order') for r in runs] == [1, 2], 'run order mismatch')
    run_input_paths = {}
    for row in runs if isinstance(runs, list) else []:
        run_id = row.get('run_id')
        add(problems, isinstance(row, dict) and set(row) == RUN_ROW_KEYS, f'{run_id} run row keys mismatch')
        if not isinstance(row, dict) or set(row) != RUN_ROW_KEYS:
            continue
        expected_input_dir = policy_input_dirs.get(run_id)
        add(problems, isinstance(expected_input_dir, str) and row['input_dir'] == expected_input_dir, f'{run_id} input_dir mismatch')
        add(problems, type(row['external_timeout_seconds']) is int and row['external_timeout_seconds'] == 600, f'{run_id} timeout mismatch')
        add(problems, type(row['exit_code']) is int and row['exit_code'] == 0, f'{run_id} nonzero exit')
        add(problems, type(row['duration_seconds']) in {int, float} and math.isfinite(row['duration_seconds']) and 0 <= row['duration_seconds'] <= row['external_timeout_seconds'], f'{run_id} invalid duration')
        command = row['command']
        add(problems, isinstance(command, str), f'{run_id} command not string')
        if not isinstance(command, str):
            continue
        for required in ['env -u LLM_API_KEY -u OPENAI_API_KEY', 'MUMEI_SPEC_CACHE_DIR=', 'PYTHON_DOTENV_DISABLED=1', 'MUMEI_BIN=', 'PYTHONPATH=', '-m agent audit', '--language python', '--format json', '--fail-on never']:
            add(problems, required in command, f'{run_id} command missing required fragment: {required}')
        try:
            tokens = shlex.split(command)
        except ValueError:
            tokens = []
            add(problems, False, f'{run_id} command not shell-parseable')
        fixed_tokens = {
            0: 'env', 1: '-u', 2: 'LLM_API_KEY', 3: '-u', 4: 'OPENAI_API_KEY',
            5: 'MUMEI_SPEC_CACHE_DIR=', 6: 'PYTHON_DOTENV_DISABLED=1', 10: '-m', 11: 'agent',
            12: 'audit', 13: '--code-file', 15: '--language', 16: 'python', 17: '--format',
            18: 'json', 19: '--output', 21: '--sarif-output', 23: '--fail-on', 24: 'never',
            25: '>', 27: '2>',
        }
        add(problems, len(tokens) == 29 and all(index < len(tokens) and tokens[index] == expected for index, expected in fixed_tokens.items()), f'{run_id} command frozen token shape mismatch')
        if len(tokens) == 29:
            add(problems, tokens[7].startswith('MUMEI_BIN=/'), f'{run_id} MUMEI_BIN not absolute assignment')
            add(problems, tokens[8].startswith('PYTHONPATH=/'), f'{run_id} PYTHONPATH not absolute assignment')
            add(problems, tokens[9].startswith('/'), f'{run_id} python executable not absolute')
            root_tail = f'/{ARTIFACT_ROOT_SUFFIX}/'
            audit_tail = f'{root_tail}{run_id}.audit.json'
            artifact_prefix = None
            audit_output = tokens[20]
            if audit_output.startswith('/') and audit_output.endswith(audit_tail):
                artifact_prefix = audit_output[:-len(audit_tail)]
            add(problems, artifact_prefix is not None, f'{run_id} output not under artifact root')
            if artifact_prefix is not None:
                evidence_prefix = artifact_prefix + root_tail
                expected_exact = {
                    '--code-file': (tokens[14], evidence_prefix + expected_input_dir),
                    '--sarif-output': (tokens[22], evidence_prefix + f'{run_id}.sarif.json'),
                    'stdout redirect': (tokens[26], evidence_prefix + f'{run_id}.stdout.txt'),
                    'stderr redirect': (tokens[28], evidence_prefix + f'{run_id}.stderr.txt'),
                }
                for label, (actual, expected) in expected_exact.items():
                    add(problems, actual == expected, f'{run_id} command {label} is not direct evidence path')
                if tokens[14] == evidence_prefix + expected_input_dir:
                    run_input_paths[run_id] = tokens[14]
        add(problems, not any(flag in command for flag in FORBIDDEN_FLAGS), f'{run_id} forbidden flag present')
        add(problems, not any(control in command for control in [';', '&&', '||', '|', '`', '$(']), f'{run_id} unexpected shell control syntax')
        expected_names = {'audit_json': f'{run_id}.audit.json', 'sarif_json': f'{run_id}.sarif.json', 'stdout': f'{run_id}.stdout.txt', 'stderr': f'{run_id}.stderr.txt'}
        add(problems, all(row[key] == expected for key, expected in expected_names.items()), f'{run_id} artifact filename mismatch')

    for run_id, audit in audits.items():
        extraction = audit.get('extraction_summary')
        input_prefix = run_input_paths.get(run_id, '')
        expected_sources = sorted(input_prefix.rstrip('/') + '/' + name for name in ['formparsers.py', 'requests.py']) if input_prefix else []
        add(problems, audit.get('language') == 'python' and audit.get('total_files') == 2, f'{run_id} audit coverage mismatch')
        if input_prefix:
            add(problems, audit.get('source_dir') == input_prefix, f'{run_id} audit source_dir mismatch')
        add(problems, string_list(audit.get('errors')) == [], f'{run_id} errors not empty string array')
        add(problems, string_list(audit.get('skipped_rate_limited_files')) == [], f'{run_id} skipped files not empty string array')
        add(problems, zero_llm_usage(audit.get('llm_usage')), f'{run_id} nonzero llm usage')
        rows = audit.get('file_results')
        add(problems, isinstance(rows, list) and len(rows) == 2, f'{run_id} file_results count mismatch')
        object_rows = [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
        actual_sources = sorted(row.get('source_file') for row in object_rows)
        if expected_sources:
            add(problems, actual_sources == expected_sources, f'{run_id} file_results source coverage mismatch')
        for file_row in object_rows:
            add(problems, file_row.get('spec_extraction_llm') is False, f'{run_id} llm-influenced extraction')
            add(problems, zero_llm_usage(file_row.get('llm_usage')), f'{run_id} per-file nonzero llm usage')
            add(problems, file_row.get('extraction_status') in {'full', 'partial', 'failed'}, f'{run_id} invalid file extraction status')
            add(problems, string_list(file_row.get('errors')) is not None, f'{run_id} file errors not string array')
        if isinstance(extraction, dict):
            expected_summary = extraction_totals(object_rows)
            for key, expected in expected_summary.items():
                add(problems, extraction.get(key) == expected, f'{run_id} extraction summary {key} mismatch')
        else:
            add(problems, False, f'{run_id} extraction summary missing')
        add(problems, hidden_operational_errors(audit) == [], f'{run_id} operational errors not surfaced as environment findings')
        add(problems, verification_surface_valid(audit), f'{run_id} verification surface malformed')
        findings = audit.get('findings')
        add(problems, isinstance(findings, list), f'{run_id} findings not list')
        for finding in findings if isinstance(findings, list) else []:
            add(problems, isinstance(finding, dict) and finding.get('evidence_tier') != 'llm_hypothesis', f'{run_id} llm hypothesis finding')
            source_file = finding.get('source_file') if isinstance(finding, dict) else None
            operational_root = isinstance(finding, dict) and (finding.get('evidence_tier') == 'environment' or finding.get('triage_bucket') == 'operational') and source_file == input_prefix.rstrip('/')
            if isinstance(source_file, str) and input_prefix:
                add(problems, source_file.startswith(input_prefix.rstrip('/') + '/') or operational_root, f'{run_id} finding source escapes pinned input directory')

    rows = triage.get('rows')
    add(problems, set(triage) == {'target_manifest_sha256', 'adjudication_state', 'positive_control_detection_state', 'rows'}, 'triage top-level keys mismatch')
    add(problems, triage.get('target_manifest_sha256') == TARGET_SHA256, 'triage target hash mismatch')
    add(problems, triage.get('adjudication_state') == 'pending_independent_human', 'adjudication state mismatch')
    add(problems, isinstance(rows, list) and len(rows) == sum(len(audits[r]['findings']) for r in RUN_IDS), 'triage row count mismatch')
    expected_rows = []
    if isinstance(rows, list):
        for run_id in RUN_IDS:
            for index, finding in enumerate(audits[run_id]['findings']):
                matched = bool(run_id == RUN_IDS[0] and candidate_match(finding, terms))
                expected_rows.append({
                    'run_id': run_id,
                    'file': finding.get('source_file'),
                    'finding_index': index,
                    'fingerprint': finding.get('fingerprint'),
                    'bucket': pre_adjudication_bucket(finding, matched),
                    'candidate_match': matched,
                    'adjudicator': None,
                    'source_lines': [],
                    'rationale': 'Independent human adjudication is pending; machine output is not confirmed truth.',
                })
        add(problems, rows == expected_rows, 'triage rows independent recomputation mismatch')

    vulnerable_candidates = any(row['run_id'] == RUN_IDS[0] and row['candidate_match'] for row in expected_rows)
    vulnerable_failures = any(row['run_id'] == RUN_IDS[0] and row['bucket'] in {'environment_or_budget_failure', 'unsupported_or_inconclusive'} for row in expected_rows)
    vulnerable_process_failure = any(row.get('run_id') == RUN_IDS[0] and row.get('exit_code') != 0 for row in runs)
    vulnerable_incomplete = not extraction_surface_complete(audits[RUN_IDS[0]])
    vulnerable_verification_incomplete = not verification_conclusive_for_miss(audits[RUN_IDS[0]])
    if vulnerable_candidates:
        detection = 'candidate_unadjudicated'
    elif vulnerable_failures or vulnerable_incomplete or vulnerable_process_failure or vulnerable_verification_incomplete:
        detection = 'inconclusive_environment_or_extraction'
    else:
        detection = 'missed_no_machine_candidate'
    add(problems, triage.get('positive_control_detection_state') == detection, 'detection state independent recomputation mismatch')

    report = (root / 'docs/2026-12-11-starlette-positive-control-execution.md').read_text(encoding='utf-8')
    prereg = (root / 'docs/2026-12-11-starlette-positive-control-preregistration.md').read_text(encoding='utf-8')
    for required in [
        'not proof of correctness',
        'not proof of defect absence',
        'independent human adjudication',
        'Canonical pre-adjudication bucket counts',
        'Per-function verification surface',
        'incomplete operational surface; not a complete noise-surface count',
        'detection-state explanation',
        '`.mumei/execution-log.jsonl` was not vendored',
    ]:
        add(problems, required in report, 'report missing required boundary: ' + required)
    counts = bucket_counts(expected_rows, RUN_IDS[1])
    expected_line = f"- patched-run machine findings before human adjudication: {sum(counts.values())} (incomplete operational surface; not a complete noise-surface count)"
    add(problems, expected_line in report, 'report exact patched incomplete surface line mismatch')
    for required in ['CVE-2026-54283', 'GHSA-82w8-qh3p-5jfq', 'PYSEC-2026-249', 'CWE-770', 'Mumei audit output', 'human adjudication']:
        add(problems, required in prereg, 'preregistration missing required binding: ' + required)

    function_counts = {}
    for run_id in RUN_IDS:
        per_file = {}
        for file_row in audits[run_id]['file_results']:
            filename = file_row['source_file'].replace('\\', '/').rstrip('/').split('/')[-1]
            counts = {}
            for status in function_statuses(file_row.get('function_verification')):
                counts[status] = counts.get(status, 0) + 1
            per_file[filename] = counts
        function_counts[run_id] = per_file

    metrics = {
        'pinlist_entries': len(PINS),
        'vendored_evidence_files': len(PINS) + 1,
        'raw_measurement_files': len(RAW_FILES),
        'machine_findings_total': sum(len(audits[r]['findings']) for r in RUN_IDS),
        'vulnerable_machine_findings': len(audits[RUN_IDS[0]]['findings']),
        'patched_machine_findings': len(audits[RUN_IDS[1]]['findings']),
        'vulnerable_pre_registered_candidates': sum(1 for row in expected_rows if row['run_id'] == RUN_IDS[0] and row['candidate_match']),
        'vulnerable_bucket_counts': bucket_counts(expected_rows, RUN_IDS[0]),
        'patched_bucket_counts': bucket_counts(expected_rows, RUN_IDS[1]),
        'positive_control_detection_state': detection,
        'adjudication_state': triage.get('adjudication_state'),
        'vulnerable_operational_surface': 'complete' if extraction_surface_complete(audits[RUN_IDS[0]]) and not vulnerable_process_failure and not vulnerable_verification_incomplete else 'incomplete',
        'patched_operational_surface': 'complete' if extraction_surface_complete(audits[RUN_IDS[1]]) and not any(r.get('run_id') == RUN_IDS[1] and r.get('exit_code') != 0 for r in runs) and verification_conclusive_for_miss(audits[RUN_IDS[1]]) else 'incomplete',
        'per_function_verification_counts': function_counts,
        'independent_human_adjudication': 'pending_not_established',
        'target_manifest_sha256': TARGET_SHA256,
        'source_commit': SOURCE_COMMIT,
    }
    return metrics, detection, expected_rows


def validate(repo, artifact=None):
    problems = []
    root, _source, problems = validate_pinning(repo, problems)
    if root is None or not root.is_dir():
        metrics = {}
        detection = 'not_established'
    else:
        try:
            metrics, detection, _rows = validate_semantics(root, problems)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            problems.append('semantic validation unreadable: ' + type(exc).__name__)
            metrics = {}
            detection = 'not_established'
    expected = {
        'schema': VS,
        'outcome': 'verified' if not problems else 'not_established',
        'problems': problems,
        'metrics': metrics,
        'positive_control_detection_state': detection,
        'boundary': BOUNDARY,
    }
    if artifact is not None:
        try:
            candidate = strict_json(artifact)
        except ValueError:
            expected['outcome'] = 'not_established'
            expected['problems'] = list(problems) + ['candidate artifact strict json unreadable']
            return expected
        if not exact(candidate, expected):
            expected['outcome'] = 'not_established'
            expected['problems'] = list(problems) + ['candidate artifact independent recomputation mismatch']
    return expected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repo', type=Path)
    parser.add_argument('artifact', type=Path, nargs='?')
    args = parser.parse_args()
    print(json.dumps(validate(args.repo, args.artifact), sort_keys=True))


if __name__ == '__main__':
    main()
