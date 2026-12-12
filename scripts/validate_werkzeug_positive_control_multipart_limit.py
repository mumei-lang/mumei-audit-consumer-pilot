#!/usr/bin/env python3
"""Validate vendored Werkzeug positive-control multipart-limit evidence.

Consumer byte pinning and structural/semantic recomputation only — never
measurement truth, finding truth, exploitability, patch correctness,
adequacy, approval, or production acceptance. Improvements over the
Starlette reference validator, deliberate: whole-bundle symlink/nonregular
contamination pregate hard-stops before any evidence byte is read (no
read-and-judge), the pinlist itself goes through pinlist_read_closure /
pin_read_problems, strict JSON additionally rejects overflow-to-inf numerics
(`1e999`) rather than only duplicate keys and NaN/Infinity literals, the
audit command is validated as the frozen 28-token JSON argv array it is
(never shell-string fragment matching), and a nonzero audit exit code is
valid-but-degraded operational evidence mapped into detection recomputation
rather than an unconditional invalidation.

Commit distinction: SOURCE_COMMIT (880cc7c8) is the evidence-publication
merge the bytes were copied from; EXECUTION_COMMIT (a69e0078) is the
machinery merge the measurement ran at, pinned in the run manifest — they
are deliberately different revisions of the producer repository.

Scope limitation: an active same-directory racing attacker is out of scope —
evidence bundles are read from controlled private copies. Pre-planted
symlinks, dangling symlinks, and non-regular entries are always closed.
"""
import argparse
import hashlib
import json
import math
import posixpath
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_containment as ec

S = 'mumei-audit-consumer-pilot.werkzeug-positive-control-multipart-limit/v0'
VS = 'mumei-audit-consumer-pilot.werkzeug-positive-control-multipart-limit-validation/v0'
SOURCE_S = 'mumei-audit-consumer-pilot.werkzeug-positive-control-source/v0'
ROOT_REL = Path('evidence/werkzeug-positive-control-multipart-limit')
SOURCE_REPO = 'mumei-lang/mumei-demo'
SOURCE_COMMIT = '880cc7c8587b80176dc0ab7af0b48e2af8c66e0e'
SOURCE_PRS = [853, 856, 857]
PINLIST_PIN = ('003cc72c7a126a997418c9bcc25bbf24e65be5ed25f250a3fe703893e7467059', 2199)
SOURCE_BOUNDARY = 'source provenance metadata only; it binds copied bytes to one producer repository revision and does not establish measurement truth, finding truth, exploitability, correctness, adequacy, approval, or production acceptance'
TARGET_SHA256 = 'c76390579ba1e1bbadb97382d020f8a669b6f6991b3912f4b0b3724e4191696c'
EXECUTION_COMMIT = 'a69e00786199c9ca77817e5d72e6f9efbc969169'
PREREGISTRATION_MERGE_COMMIT = '40ff738f57ba28ad61ee47d71add70aa4cbb46b6'
PREREGISTRATION_DOC_SHA256 = 'd6e547dc1fed2dbae7853b4e3c804823aaf57bc8ddfbb41626433e7d171f8e3e'
# Immutable public fact: the merge committer timestamp of the pre-registration
# merge commit (2026-12-12T07:35:44Z). Pinned as a constant because the
# consumer validator never opens a producer git checkout.
PREREGISTRATION_MERGE_EPOCH = 1797060944.0
ARTIFACT_ROOT_SUFFIX = 'proofs/oss_positive_control_werkzeug_multipart_limit'
INPUT_ROW_KEYS = {'run_id', 'artifact_path', 'source_path', 'source_commit', 'upstream_git_blob_sha1', 'bytes', 'sha256'}
RUN_ROW_KEYS = {'run_id', 'order', 'command', 'workdir', 'input_dir', 'audit_json', 'sarif_json', 'stdout', 'stderr', 'exit_code', 'duration_seconds', 'external_timeout_seconds', 'started_at_utc'}
RUN_MANIFEST_KEYS = {'target_manifest_sha256', 'started_at_utc', 'completed_at_utc', 'mumei_demo_commit', 'toolchain', 'environment_checks', 'harness_provenance', 'process_env_keys', 'preregistration_merge_commit', 'preregistration_doc_sha256', 'runs'}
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
HARNESS_PROVENANCE_KEYS = {
    'base_interpreter', 'checkout_pycache_free', 'checkout_startup_customization_free',
    'checkout_venv_free', 'dotenv_absent_in_checkout', 'environment_built_from_pinned_lock',
    'environment_construction_command', 'environment_construction_cwd', 'environment_construction_env_keyset',
    'environment_construction_env_values', 'environment_construction_exit_code', 'mumei_agent_checkout_clean',
    'mumei_agent_commit_match', 'mumei_agent_ignored_files', 'mumei_agent_untracked_files',
    'pyproject_sha256_match', 'python_executable', 'python_executable_outside_checkout',
    'uv_binary_path', 'uv_binary_sha256_match', 'uv_lock_sha256_match', 'uv_version',
    'venv_probe_argv', 'venv_probe_base_executable_matches', 'venv_probe_base_prefix_match',
    'venv_probe_cwd', 'venv_probe_env_keyset', 'venv_probe_executed_after_construction',
    'venv_probe_executed_before_each_audit', 'venv_probe_runs', 'venv_probe_sys_executable_matches',
    'venv_probe_sys_prefix_matches', 'venv_probe_version_matches', 'venv_python_distinct_from_base',
    'venv_python_inside_build_root', 'venv_python_realpath_matches_base',
}
ENV_KEYSET = sorted(['HOME', 'LC_ALL', 'MUMEI_BIN', 'MUMEI_SPEC_CACHE_DIR', 'PATH', 'PYTHONHASHSEED', 'PYTHONPATH', 'PYTHON_DOTENV_DISABLED', 'TMPDIR'])
STATIC_ENV_ASSIGNMENTS = {
    'PATH': '/usr/bin:/bin',
    'LC_ALL': 'C.UTF-8',
    'MUMEI_SPEC_CACHE_DIR': '',
    'PYTHON_DOTENV_DISABLED': '1',
    'PYTHONHASHSEED': '0',
}
PROBE_ROW_KEYS = {'phase', 'exit_code', 'stdout', 'stderr', 'stdout_json', 'env'}
PROBE_STDOUT_JSON_KEYS = {'base_executable', 'base_executable_realpath', 'base_prefix', 'executable', 'prefix', 'real_executable', 'version'}
PROBE_PHASES = ['after_construction', 'before_werkzeug_multipart_vulnerable', 'before_werkzeug_multipart_patched']
BASE_INTERPRETER_KEYS = {'path', 'realpath', 'installation_root'}
PROBE_CODE = 'import json,os,sys; print(json.dumps({"base_executable":sys._base_executable,"base_executable_realpath":os.path.realpath(sys._base_executable),"base_prefix":sys.base_prefix,"executable":sys.executable,"prefix":sys.prefix,"real_executable":os.path.realpath(sys.executable),"version":sys.version.split()[0]},sort_keys=True,separators=(",",":")))'

BOUNDARY = 'consumer byte pinning and structural recomputation only; never measurement truth, finding truth, exploitability, patch correctness, adequacy, approval, or production acceptance'

PINS = {
    'docs/2026-12-12-werkzeug-positive-control-execution.md': ('b57719cf56672dd7aba96a162d4a522496e4280d6eacbcf5cde8a2b907d8a7d0', 15607),
    'docs/2026-12-12-werkzeug-positive-control-preregistration.md': ('d6e547dc1fed2dbae7853b4e3c804823aaf57bc8ddfbb41626433e7d171f8e3e', 57355),
    'raw/input_snapshot_manifest.json': ('cbec065ccee672e98f23927704b754877e730e62ad73b861543b6dd619627f76', 1935),
    'raw/inputs/patched/werkzeug/formparser.py': ('9a4acff23e02631b61b98b4d44fb129ffc71ceca4b2c94657238293cd00605ba', 15849),
    'raw/inputs/patched/werkzeug/sansio/multipart.py': ('7cc1a063d0af3034603602a8cf3d9c048a7488dd84304d8820e061df4ebf11cb', 11637),
    'raw/inputs/vulnerable/werkzeug/formparser.py': ('f6d38540d88e220c2b62d43a17bc01a8c64778d8b6ece58247e3b5b45f61ea0a', 15305),
    'raw/inputs/vulnerable/werkzeug/sansio/multipart.py': ('bbf5cbb3af2dbcfd803bbd3862ae73660ed9374037dd241a65f404e3482c76ea', 11490),
    'raw/run_manifest.json': ('5039580b1d6c70fe6309d2c81f222b2d3f41ff144b15ab34f938bc819dbbfd9d', 14038),
    'raw/target_manifest.json': ('c76390579ba1e1bbadb97382d020f8a669b6f6991b3912f4b0b3724e4191696c', 7287),
    'raw/triage_verdicts.json': ('f424cbc70c07c67c55caf618fb58500dc4852241a7cd825adc3adca6316ca18c', 15688),
    'raw/werkzeug-LICENSE.txt': ('3b49dcee4105eb37bac10faf1be260408fe85d252b8e9df2e0979fc1e094437b', 1475),
    'raw/werkzeug_multipart_patched.audit.json': ('93bbded1266e2a921a55f913826ee9ea725b11f07264b7feec843ed34a2ca58e', 68691),
    'raw/werkzeug_multipart_patched.sarif.json': ('ca06144a51230faa93cd4a32963d64cf835547da7b26853586c68a1e4e66ebad', 3029),
    'raw/werkzeug_multipart_patched.stderr.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/werkzeug_multipart_patched.stdout.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/werkzeug_multipart_vulnerable.audit.json': ('433767dab066d09da265ac695049f84ccb9a42cbdda0fd580cfb0ea223f9a0a6', 68811),
    'raw/werkzeug_multipart_vulnerable.sarif.json': ('adce3ddd7e6011d8be825bab8d9ad3b320de4e302568c2523f4332a57cc11e8d', 3029),
    'raw/werkzeug_multipart_vulnerable.stderr.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'raw/werkzeug_multipart_vulnerable.stdout.txt': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'source-manifest.json': ('713882e074c2139573397eee29881b4bfe2640e37e23c5f571bb3a72fcb11442', 7356),
}
BLOBS = {
    'docs/2026-12-12-werkzeug-positive-control-execution.md': 'd223ca96375118474bd241a38a733f9a0128cf10',
    'docs/2026-12-12-werkzeug-positive-control-preregistration.md': '0d6fbfd0a8810b712dd3db700584dceb8ac1cf57',
    'raw/input_snapshot_manifest.json': '8c3fa300551a3fedba40a920861c812869ab254f',
    'raw/inputs/patched/werkzeug/formparser.py': '3c6875e265d3560a685d2f98d4f15bfbe0559112',
    'raw/inputs/patched/werkzeug/sansio/multipart.py': '731be0336537c8ce283b9d8dca17be821c8c6afa',
    'raw/inputs/vulnerable/werkzeug/formparser.py': 'e4b1f27fdec294785acc099e967ad1ddfdb4b53c',
    'raw/inputs/vulnerable/werkzeug/sansio/multipart.py': 'fc873537877a2036449149cb43de4e679a925b6c',
    'raw/run_manifest.json': '88278699297426fd14f1550f7308444586f67025',
    'raw/target_manifest.json': '06c83539c4f14312ed9bff1a8caddefdf398af21',
    'raw/triage_verdicts.json': '19bb695fac2303073039879d4e48e625ddb02eef',
    'raw/werkzeug-LICENSE.txt': 'c37cae49ec77ad6ebb25568c1605f1fee5313cfb',
    'raw/werkzeug_multipart_patched.audit.json': '1a61d3fe43e303020d0e36b40722e1cb15efd26d',
    'raw/werkzeug_multipart_patched.sarif.json': '7cef4f9e8f12b0c75390af1a576d0386b5a12b8c',
    'raw/werkzeug_multipart_patched.stderr.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/werkzeug_multipart_patched.stdout.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/werkzeug_multipart_vulnerable.audit.json': 'e8ef91b524a329638c6e3ecf38945d7d5a2e5db4',
    'raw/werkzeug_multipart_vulnerable.sarif.json': 'd970352980002c29207fc773eab355367aac55da',
    'raw/werkzeug_multipart_vulnerable.stderr.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'raw/werkzeug_multipart_vulnerable.stdout.txt': 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391',
    'source-manifest.json': '2aaec66ce64fc4e5d2ca6aeec4ff7a261b1044ba',
}
SOURCE_PATHS = {
    'docs/2026-12-12-werkzeug-positive-control-execution.md': 'docs/analysis/2026-12-12-werkzeug-positive-control-execution.md',
    'docs/2026-12-12-werkzeug-positive-control-preregistration.md': 'docs/analysis/2026-12-12-werkzeug-positive-control-preregistration.md',
    'raw/input_snapshot_manifest.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/input_snapshot_manifest.json',
    'raw/inputs/patched/werkzeug/formparser.py': 'proofs/oss_positive_control_werkzeug_multipart_limit/inputs/patched/werkzeug/formparser.py',
    'raw/inputs/patched/werkzeug/sansio/multipart.py': 'proofs/oss_positive_control_werkzeug_multipart_limit/inputs/patched/werkzeug/sansio/multipart.py',
    'raw/inputs/vulnerable/werkzeug/formparser.py': 'proofs/oss_positive_control_werkzeug_multipart_limit/inputs/vulnerable/werkzeug/formparser.py',
    'raw/inputs/vulnerable/werkzeug/sansio/multipart.py': 'proofs/oss_positive_control_werkzeug_multipart_limit/inputs/vulnerable/werkzeug/sansio/multipart.py',
    'raw/run_manifest.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/run_manifest.json',
    'raw/target_manifest.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/target_manifest.json',
    'raw/triage_verdicts.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/triage_verdicts.json',
    'raw/werkzeug-LICENSE.txt': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug-LICENSE.txt',
    'raw/werkzeug_multipart_patched.audit.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_patched.audit.json',
    'raw/werkzeug_multipart_patched.sarif.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_patched.sarif.json',
    'raw/werkzeug_multipart_patched.stderr.txt': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_patched.stderr.txt',
    'raw/werkzeug_multipart_patched.stdout.txt': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_patched.stdout.txt',
    'raw/werkzeug_multipart_vulnerable.audit.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_vulnerable.audit.json',
    'raw/werkzeug_multipart_vulnerable.sarif.json': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_vulnerable.sarif.json',
    'raw/werkzeug_multipart_vulnerable.stderr.txt': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_vulnerable.stderr.txt',
    'raw/werkzeug_multipart_vulnerable.stdout.txt': 'proofs/oss_positive_control_werkzeug_multipart_limit/werkzeug_multipart_vulnerable.stdout.txt',
}

RAW_FILES = {
    'input_snapshot_manifest.json',
    'inputs/patched/werkzeug/formparser.py',
    'inputs/patched/werkzeug/sansio/multipart.py',
    'inputs/vulnerable/werkzeug/formparser.py',
    'inputs/vulnerable/werkzeug/sansio/multipart.py',
    'run_manifest.json',
    'werkzeug-LICENSE.txt',
    'werkzeug_multipart_patched.audit.json',
    'werkzeug_multipart_patched.sarif.json',
    'werkzeug_multipart_patched.stderr.txt',
    'werkzeug_multipart_patched.stdout.txt',
    'werkzeug_multipart_vulnerable.audit.json',
    'werkzeug_multipart_vulnerable.sarif.json',
    'werkzeug_multipart_vulnerable.stderr.txt',
    'werkzeug_multipart_vulnerable.stdout.txt',
    'target_manifest.json',
    'triage_verdicts.json',
}
RUN_IDS = ['werkzeug_multipart_vulnerable', 'werkzeug_multipart_patched']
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
UTC_Z = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def reject_nonjson(value):
    raise ValueError('non-json constant')


def strict_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError('non-finite numeric literal (overflow)')
    return value


def strict_json(path):
    """Strict JSON: duplicate keys, NaN/Infinity literals, AND overflow-to-inf
    numerics like `1e999` are all fail-closed. Python's json accepts `1e999`
    as inf unless parse_float is hooked — the Starlette reference validator
    missed that and this validator deliberately does not copy the weakness."""
    def hook(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate key')
            out[key] = value
        return out

    try:
        return json.loads(
            path.read_text(encoding='utf-8'),
            object_pairs_hook=hook,
            parse_constant=reject_nonjson,
            parse_float=strict_float,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f'strict json unreadable: {path.name}') from exc


def strict_object(path):
    value = strict_json(path)
    if not isinstance(value, dict):
        raise TypeError(f'strict json root not object: {path.name}')
    return value


def git_blob_sha1(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\x00' + raw).hexdigest()


def exact(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def zero_llm_usage(value):
    if value is None:
        return True
    return isinstance(value, dict) and type(value.get('calls')) is int and value.get('calls') == 0


def string_list(value):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        return None
    return list(value)


def add(problems, condition, problem):
    if not condition:
        problems.append(problem)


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


def extraction_surface_complete(audit):
    extraction = audit.get('extraction_summary') if isinstance(audit.get('extraction_summary'), dict) else {}
    return extraction.get('status') == 'full_success' and not audit.get('errors') and not audit.get('skipped_rate_limited_files')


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


def candidate_file_match(finding):
    source = finding.get('source_file')
    if not isinstance(source, str):
        return False
    normalized = source.replace('\\', '/').rstrip('/')
    return normalized.endswith((
        'inputs/vulnerable/werkzeug/sansio/multipart.py',
        'inputs/vulnerable/werkzeug/formparser.py',
    ))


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
    """Closed byte pinning with hard-stop contamination pregate: when the
    whole-bundle gate finds symlink or non-regular contamination, no evidence
    byte inside the bundle is ever read afterwards."""
    root = repo / ROOT_REL
    if not root.is_dir():
        return root, None, ['evidence root missing']
    if ec.bundle_entry_gate(root, 'werkzeug-positive-control', problems):
        return root, None, problems
    pinlist = root / 'CONSUMER_PINLIST.sha256'
    pinlist_problems = ec.pinlist_read_closure(root, 'CONSUMER_PINLIST.sha256')
    problems.extend(pinlist_problems)
    if pinlist_problems or not pinlist.is_file():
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
    add(problems, entries == dict(PINS), 'pinlist rows do not exactly match pinned evidence set')
    present = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and not p.is_symlink()}
    add(problems, present == set(PINS) | {'CONSUMER_PINLIST.sha256'}, 'evidence closed file set mismatch')
    for rel, (digest, size) in PINS.items():
        read_problems = ec.pin_read_problems(root, rel)
        problems.extend(read_problems)
        if read_problems:
            continue
        path = root / rel
        if not path.is_file():
            problems.append(f'missing pinned file: {rel}')
            continue
        data = path.read_bytes()
        add(problems, len(data) == size and sha256(data) == digest, f'pinned file digest/size mismatch: {rel}')
        if rel in BLOBS:
            add(problems, git_blob_sha1(data) == BLOBS[rel], f'pinned file git blob mismatch: {rel}')
    for rel in sorted(PINS):
        if rel.endswith('.json') and (root / rel).is_file() and not (root / rel).is_symlink():
            try:
                strict_json(root / rel)
            except ValueError:
                problems.append(f'strict json unreadable: {rel}')
    secret_hits = []
    for rel in sorted(PINS):
        if not (root / rel).is_file() or (root / rel).is_symlink():
            continue
        data = (root / rel).read_bytes()
        if any(pattern.encode() in data for pattern in FORBIDDEN_SECRET_PATTERNS):
            secret_hits.append(rel)
    add(problems, not secret_hits, 'secret-shaped bytes in vendored evidence')
    source_path = root / 'source-manifest.json'
    source = None
    if source_path.is_file() and not source_path.is_symlink():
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


def parse_epoch(text):
    if not isinstance(text, str) or not UTC_Z.fullmatch(text):
        return None
    from datetime import UTC, datetime
    try:
        parsed = datetime.strptime(text, '%Y-%m-%dT%H:%M:%S.%fZ').replace(tzinfo=UTC) if '.' in text else datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC)
    except ValueError:
        return None
    if parsed.tzinfo != UTC:
        return None
    return parsed.timestamp()


TRIAGE_ROW_KEYS = {'run_id', 'file', 'finding_index', 'fingerprint', 'bucket', 'candidate_match', 'adjudicator', 'source_lines', 'rationale'}
TRIAGE_KEYS = {'target_manifest_sha256', 'positive_control_detection_state', 'adjudication_state', 'rows'}
PRE_ADJUDICATION_FORBIDDEN_BUCKETS = {'true_positive', 'false_positive', 'confirmed_vulnerability', 'not_a_vulnerability'}
DETECTION_STATES = {'candidate_unadjudicated', 'inconclusive_environment_or_extraction', 'missed_no_machine_candidate'}
ADJUDICATION_STATES = {'pending_independent_human', 'completed_independent_human'}
INPUT_MANIFEST_KEYS = {'extracted_at_utc', 'extraction_method', 'files', 'target_manifest_sha256'}
AUDIT_ROW_KEYS_INPUT_ROW_KEYS = INPUT_ROW_KEYS


def is_contained(path_text, root_text):
    """Lexical containment with normalization: recorded paths are lexical
    strings, so `.`/`..` components must be collapsed before the prefix
    comparison — otherwise `/checkout/../checkout/x` bypasses the checkout
    containment closure. posixpath.normpath is purely lexical and performs
    no filesystem access."""
    if not isinstance(path_text, str) or not isinstance(root_text, str):
        return False
    normalized = posixpath.normpath(path_text)
    root = posixpath.normpath(root_text).rstrip('/')
    return normalized == root or normalized.startswith(root + '/')


def canonical_probe_stdout(stdout_json):
    return json.dumps(stdout_json, separators=(',', ':'), sort_keys=True) + '\n'


def validate_command_array(row, run_id, artifact_root_abs, input_dir, problems):
    """Validate the frozen 28-token JSON audit argv as an argv array — never
    shell-string fragment semantics, never redirect tokens."""
    command = row.get('command')
    if not isinstance(command, list) or len(command) != 28 or any(not isinstance(t, str) for t in command):
        problems.append(f'run command is not the exact 28-token argv array for {run_id}')
        return None
    if command[0] != '/usr/bin/env' or command[1] != '-i':
        problems.append(f'run command does not start with /usr/bin/env -i for {run_id}')
        return None
    assignments = {}
    env_tokens = command[2:11]
    names = sorted(token.split('=', 1)[0] for token in env_tokens)
    if names != ENV_KEYSET:
        problems.append(f'run command env keyset is not the exact closed 9-key allowlist for {run_id}')
        return None
    for token in env_tokens:
        if '=' not in token:
            problems.append(f'run command env token is not a NAME=value assignment for {run_id}')
            return None
        key, value = token.split('=', 1)
        assignments[key] = value
    for key, expected in STATIC_ENV_ASSIGNMENTS.items():
        if assignments.get(key) != expected:
            problems.append(f'run command static env assignment {key} mismatch for {run_id}')
    for key in ('HOME', 'TMPDIR', 'MUMEI_BIN', 'PYTHONPATH'):
        value = assignments.get(key, '')
        if key in ('HOME', 'TMPDIR', 'MUMEI_BIN', 'PYTHONPATH') and (not value.startswith('/') or '\x00' in value):
            problems.append(f'run command dynamic env {key} is not an absolute pinned path for {run_id}')
    if is_contained(assignments.get('HOME', '/'), artifact_root_abs) or is_contained(assignments.get('TMPDIR', '/'), artifact_root_abs):
        problems.append(f'run command HOME/TMPDIR inside the artifact root for {run_id}')
    if command[12:] != ['-B', '-m', 'agent', 'audit', '--code-file', command[17], '--language', 'python', '--format', 'json', '--output', command[23], '--sarif-output', command[25], '--fail-on', 'never']:
        problems.append(f'run command audit argv tail shape mismatch for {run_id}')
        return assignments
    venv_python = command[11]
    if not venv_python.startswith('/') or not venv_python.endswith('/.venv/bin/python'):
        problems.append(f'run command venv interpreter is not the lexical .venv/bin/python absolute path for {run_id}')
    if is_contained(venv_python, artifact_root_abs):
        problems.append(f'run command venv interpreter inside the artifact root for {run_id}')
    input_abs = command[17]
    # Exact normalized equality, never prefix/suffix shape: the recorded
    # --code-file must be exactly `<artifact-root>/<pinned-input-dir>` after
    # lexical normalization. Prefix/suffix matching admits both evil-prefix
    # paths (`<root>/evil/<input-dir>`) and dot-dot traversal that normalizes
    # outside the artifact root.
    expected_input = posixpath.normpath(artifact_root_abs + '/' + input_dir)
    if posixpath.normpath(input_abs) != expected_input:
        problems.append(f'run command --code-file is not exactly the artifact input directory for {run_id}')
    if command[23] != artifact_root_abs + '/' + row['audit_json']:
        problems.append(f'run command --output does not bind the exact audit artifact path for {run_id}')
    if command[25] != artifact_root_abs + '/' + row['sarif_json']:
        problems.append(f'run command --sarif-output does not bind the exact sarif artifact path for {run_id}')
    for token in command:
        for flag in FORBIDDEN_FLAGS:
            if flag in token:
                problems.append(f'forbidden flag in audit argv for {run_id}')
                return assignments
        if token in ('>', '>>', '2>', '2>>', '|') or token.startswith('sh -c'):
            problems.append(f'shell redirect/pipe token present in audit argv for {run_id}')
    return assignments


def validate_harness_provenance(hp, manifest, artifact_root_abs, pinned_values, freshness, problems):
    if not isinstance(hp, dict) or set(hp) != HARNESS_PROVENANCE_KEYS:
        problems.append('harness provenance keys are not the exact closed 36-key enumeration')
        return
    toolchain = manifest.get('toolchain') if isinstance(manifest, dict) else None
    tc_python = toolchain.get('python_version') if isinstance(toolchain, dict) else None
    tc_uv = toolchain.get('uv_version') if isinstance(toolchain, dict) else None
    boolean_keys = [key for key in HARNESS_PROVENANCE_KEYS if key not in {
        'base_interpreter', 'environment_construction_command', 'environment_construction_cwd',
        'environment_construction_env_keyset', 'environment_construction_env_values',
        'environment_construction_exit_code', 'mumei_agent_ignored_files', 'mumei_agent_untracked_files',
        'python_executable', 'uv_binary_path', 'uv_version', 'venv_probe_argv', 'venv_probe_cwd',
        'venv_probe_env_keyset', 'venv_probe_runs',
    }]
    for key in boolean_keys:
        if hp.get(key) is not True:
            problems.append(f'harness provenance {key} is not exactly true')
    if not isinstance(hp['mumei_agent_ignored_files'], list) or not isinstance(hp['mumei_agent_untracked_files'], list):
        problems.append('harness provenance checkout untracked/ignored listings are not arrays')
    if hp['environment_construction_exit_code'] != 0:
        problems.append('environment construction exit code is not integer zero')
    command = hp['environment_construction_command']
    if not isinstance(command, list) or len(command) != 13 or any(not isinstance(t, str) for t in command):
        problems.append('environment construction command is not the exact 13-token uv argv')
    else:
        if command[1:9] != ['--no-config', 'sync', '--locked', '--no-install-project', '--no-managed-python', '--no-python-downloads', '--no-cache', '--no-build']:
            problems.append('environment construction uv fixed flags mismatch')
        if command[9] != '--python' or command[11] != '--project':
            problems.append('environment construction uv python/project flag positions mismatch')

        for token in command:
            for flag in FORBIDDEN_FLAGS:
                if flag in token:
                    problems.append('forbidden flag in construction argv')
    cwd = hp['environment_construction_cwd']
    if not isinstance(cwd, str) or not cwd.startswith('/'):
        problems.append('construction cwd is not an absolute path')
    elif is_contained(cwd, artifact_root_abs):
        problems.append('construction cwd inside the artifact root')

    # Cross-field equality closure (fail-closed): the build root is derived
    # consistently from recorded values, and every independent recording of
    # it must agree — construction cwd, probe cwd, the `--project` token, and
    # the venv interpreter path all pin the same build root. The uv argv0
    # must equal the recorded uv_binary_path and the `--python` token must
    # equal the recorded base interpreter path. These are cross-recordings of
    # one measurement event; divergence is evidence tampering or incoherent
    # assembly, never a valid shape.
    command = hp['environment_construction_command']
    if isinstance(command, list) and len(command) == 13 and all(isinstance(t, str) for t in command):
        if command[0] != hp.get('uv_binary_path'):
            problems.append('construction argv0 does not equal the recorded uv_binary_path')
        base = hp.get('base_interpreter')
        if isinstance(base, dict) and isinstance(base.get('path'), str) and command[10] != base['path']:
            problems.append('construction --python token does not equal the recorded base interpreter path')
        project_token = command[12]
        cwd = hp['environment_construction_cwd']
        if isinstance(cwd, str) and cwd.startswith('/') and project_token != cwd:
            problems.append('construction --project token does not equal the construction cwd')
        if isinstance(hp.get('venv_probe_cwd'), str) and hp['venv_probe_cwd'] != cwd:
            problems.append('venv probe cwd does not equal the construction cwd build root')
        pyexe = hp.get('python_executable')
        if isinstance(pyexe, str) and isinstance(cwd, str) and cwd.startswith('/'):
            expected_venv = cwd + '/.venv/bin/python'
            if pyexe != expected_venv:
                problems.append('python_executable is not exactly the build-root .venv interpreter')
    if hp['environment_construction_env_keyset'] != ['HOME', 'PATH', 'TMPDIR']:
        problems.append('construction env keyset is not exactly HOME/PATH/TMPDIR')
    values = hp['environment_construction_env_values']
    if not isinstance(values, dict) or set(values) != {'HOME', 'PATH', 'TMPDIR'}:
        problems.append('construction env values keyset mismatch')
    else:
        if values.get('PATH') != '/usr/bin:/bin':
            problems.append('construction PATH is not the fixed assignment')
        for key in ('HOME', 'TMPDIR'):
            if not isinstance(values.get(key), str) or not values[key].startswith('/'):
                problems.append(f'construction env {key} is not an absolute path')
            freshness.append((f'construction {key}', values.get(key, '')))
    base = hp['base_interpreter']
    if not isinstance(base, dict) or set(base) != BASE_INTERPRETER_KEYS:
        problems.append('base_interpreter keys mismatch')
        base = None
    else:
        for key in BASE_INTERPRETER_KEYS:
            if not isinstance(base[key], str) or not base[key].startswith('/'):
                problems.append(f'base_interpreter {key} is not an absolute path')
        if isinstance(base['realpath'], str) and base['realpath'].startswith('/'):
            derived_root = posixpath.dirname(posixpath.dirname(base['realpath']))
            if base['installation_root'] != derived_root:
                problems.append('base_interpreter installation_root is not dirname(dirname(realpath))')
        if hp.get('python_executable') == base['path']:
            problems.append('python_executable must not equal the base interpreter path (base/venv conflation)')
    if not isinstance(hp['python_executable'], str) or not hp['python_executable'].endswith('/.venv/bin/python'):
        problems.append('python_executable is not the lexical venv python path')
    if not isinstance(hp['uv_binary_path'], str) or not hp['uv_binary_path'].startswith('/'):
        problems.append('uv binary path is not absolute')
    if not isinstance(hp['uv_version'], str) or not hp['uv_version']:
        problems.append('uv version missing')
    elif isinstance(tc_uv, str) and hp['uv_version'] != tc_uv:
        problems.append('harness provenance uv_version does not equal the pinned toolchain uv_version')
    argv = hp['venv_probe_argv']
    if not isinstance(argv, list) or len(argv) != 4 or any(not isinstance(t, str) for t in argv):
        problems.append('venv probe argv is not the exact [venv-python, -B, -c, code] shape')
    else:
        if argv[1] != '-B' or argv[2] != '-c':
            problems.append('venv probe argv -B/-c positions mismatch')
        if argv[0] != hp['python_executable']:
            problems.append('venv probe argv interpreter is not the recorded lexical python_executable')
        if argv[3] != PROBE_CODE:
            problems.append('venv probe argv code is not the exact frozen probe source string')
    if hp['venv_probe_env_keyset'] != ENV_KEYSET:
        problems.append('venv probe env keyset is not the exact sorted closed allowlist')
    if not isinstance(hp['venv_probe_cwd'], str) or not hp['venv_probe_cwd'].startswith('/'):
        problems.append('venv probe cwd is not absolute')
    recorded_checkouts = set()
    rows = hp['venv_probe_runs']
    if not isinstance(rows, list) or len(rows) != 3:
        problems.append('venv_probe_runs is not exactly three rows')
        return
    if [row.get('phase') for row in rows if isinstance(row, dict)] != PROBE_PHASES:
        problems.append('venv_probe_runs phases are not the fixed order after_construction/vulnerable/patched')
    for row in rows:
        if not isinstance(row, dict):
            problems.append('venv probe row is not an object')
            continue
        phase = row.get('phase', '<unknown>')
        if set(row) != PROBE_ROW_KEYS:
            problems.append(f'venv probe row keys mismatch for {phase}')
            continue
        if row['exit_code'] != 0:
            problems.append(f'venv probe exit code is not integer zero for {phase}')
        if row['stderr'] != '':
            problems.append(f'venv probe stderr is not exactly empty for {phase}')
        stdout_json = row['stdout_json']
        if not isinstance(stdout_json, dict) or set(stdout_json) != PROBE_STDOUT_JSON_KEYS:
            problems.append(f'venv probe stdout_json keys mismatch for {phase}')
            continue
        if row['stdout'] != canonical_probe_stdout(stdout_json):
            problems.append(f'venv probe stdout is not canonical compact JSON plus exactly one newline for {phase}')
        env = row['env']
        if not isinstance(env, dict) or sorted(env) != ENV_KEYSET:
            problems.append(f'venv probe env keys mismatch for {phase}')
        else:
            for key, expected in STATIC_ENV_ASSIGNMENTS.items():
                if env.get(key) != expected:
                    problems.append(f'venv probe env {key} is not the exact fixed assignment for {phase}')
            for key in ('HOME', 'TMPDIR', 'MUMEI_BIN', 'PYTHONPATH'):
                if not isinstance(env.get(key), str) or not env[key].startswith('/'):
                    problems.append(f'venv probe env {key} is not an absolute pinned path for {phase}')
                else:
                    if key in ('MUMEI_BIN', 'PYTHONPATH'):
                        pinned_values[key].add(env[key])
                        if key == 'PYTHONPATH':
                            recorded_checkouts.add(env[key])
            freshness.append((f'probe {phase} HOME', env.get('HOME', '')))
            freshness.append((f'probe {phase} TMPDIR', env.get('TMPDIR', '')))
        out = stdout_json
        if out['executable'] != hp['python_executable']:
            problems.append(f'venv probe sys.executable does not equal the lexical venv invocation path for {phase}')
        venv_prefix = hp['python_executable'][:-len('/bin/python')] if hp['python_executable'].endswith('/bin/python') else ''
        if out['prefix'] != venv_prefix:
            problems.append(f"venv probe sys.prefix is not exactly '<build-root>/.venv' for {phase}")
        if base is not None:
            if out['real_executable'] != base['realpath']:
                problems.append(f'venv probe real_executable does not equal the recorded base realpath for {phase}')
            if out['base_executable_realpath'] != base['realpath']:
                problems.append(f'venv probe base_executable_realpath does not equal the recorded base realpath for {phase}')
            if out['base_prefix'] != base['installation_root']:
                problems.append(f'venv probe base_prefix does not equal the recorded base installation root for {phase}')
        if not isinstance(out['version'], str) or not out['version']:
            problems.append(f'venv probe version is not the pinned python version string for {phase}')
        elif isinstance(tc_python, str) and out['version'] != tc_python:
            problems.append(f'venv probe version does not equal the pinned toolchain python_version for {phase}')
    cwd = hp['environment_construction_cwd']
    pyexe = hp.get('python_executable')
    for recorded_checkout in sorted(recorded_checkouts):
        if isinstance(cwd, str) and cwd.startswith('/') and is_contained(cwd, recorded_checkout):
            problems.append('construction build root is inside the pinned checkout')
        if isinstance(pyexe, str) and pyexe.startswith('/') and is_contained(pyexe, recorded_checkout):
            problems.append('python_executable is inside the pinned checkout')


def validate_freshness_values(freshness, artifact_root_abs, checkout, problems):
    """Cross-role union distinctness: every HOME/TMPDIR value across ALL
    processes (construction, probes, audits) must be pairwise distinct in the
    union — construction-HOME == audit-TMPDIR reuse is contamination, not
    only same-role reuse. Validator mechanically verifies absoluteness,
    outside-ness and distinctness from recorded values only; fresh empty
    creation and never-reused are runner procedural guarantees, not
    post-hoc machine-verifiable properties."""
    values = [value for _label, value in freshness if value]
    if len(values) != len(set(values)):
        problems.append('HOME/TMPDIR union values are not pairwise distinct across all processes')
    for label, value in freshness:
        if not value.startswith('/'):
            problems.append(f'{label} is not an absolute path')
        if is_contained(value, artifact_root_abs):
            problems.append(f'{label} is inside the artifact root')
        if checkout and is_contained(value, checkout):
            problems.append(f'{label} is inside the pinned checkout')


def validate_audit_output(audit, name, run_id, artifact_root_abs, input_dir, problems):
    if not isinstance(audit, dict):
        problems.append(f'audit json root is not an object for {run_id}')
        return None
    if audit.get('language') != 'python':
        problems.append(f'audit language is not python for {run_id}')
    if not zero_llm_usage(audit.get('llm_usage')):
        problems.append(f'audit llm_usage is not absent/null/calls-0 for {run_id}')
    if audit.get('success') is not True and type(audit.get('exit_code')) is int:
        pass  # success boolean is operational; nonzero semantics handled by detection recomputation
    rows = audit.get('file_results')
    if not isinstance(rows, list) or len(rows) != 2:
        problems.append(f'audit file_results is not exactly two rows for {run_id}')
        rows = rows if isinstance(rows, list) else []
    expected_files = sorted([
        f'{artifact_root_abs}/{input_dir}/formparser.py',
        f'{artifact_root_abs}/{input_dir}/sansio/multipart.py',
    ])
    actual_files = sorted(row.get('source_file', '') for row in rows if isinstance(row, dict))
    if actual_files != expected_files:
        problems.append(f'audit source coverage does not exactly cover the two nested werkzeug input files for {run_id}')
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get('extraction_status') not in {'full', 'partial', 'failed'}:
            problems.append(f'file extraction status is not recognized for {run_id}')
        if row.get('spec_extraction_llm') is not False:
            problems.append(f'spec_extraction_llm is not exactly false for {run_id}')
    extraction = audit.get('extraction_summary')
    if not isinstance(extraction, dict):
        problems.append(f'extraction summary missing for {run_id}')
    else:
        expected_summary = extraction_totals([row for row in rows if isinstance(row, dict)])
        for key, expected in expected_summary.items():
            if extraction.get(key) != expected:
                problems.append(f'extraction summary {key} mismatch for {run_id}')
    if not verification_surface_valid(audit):
        problems.append(f'verification surface vocabulary is not recognized for {run_id}')
    hidden = hidden_operational_errors(audit)
    if hidden:
        problems.append(f'hidden operational errors are not surfaced as findings for {run_id}')
    findings = audit.get('findings')
    if not isinstance(findings, list):
        problems.append(f'audit findings is not an array for {run_id}')
    else:
        for finding in findings:
            if not isinstance(finding, dict):
                problems.append(f'finding is not an object for {run_id}')
                continue
            if finding.get('evidence_tier') == 'llm_hypothesis':
                problems.append(f'llm_hypothesis evidence tier for {run_id}')
    return audit


ARTIFACT_COUNT = 17


def validate_semantics(root, repo, problems):
    raw = root / 'raw'
    if not raw.is_dir():
        problems.append('raw artifact directory missing')
        return {}, [], {}
    target_path = raw / 'target_manifest.json'
    if not target_path.is_file() or target_path.is_symlink():
        problems.append('missing target manifest artifact')
        return {}, [], {}
    target_bytes = target_path.read_bytes()
    add(problems, sha256(target_bytes) == TARGET_SHA256, 'target manifest does not match the merged pre-registration digest')
    try:
        manifest = strict_object(target_path)
    except (ValueError, TypeError):
        problems.append('target manifest strict json unreadable')
        return {}, [], {}
    add(problems, manifest.get('schema') == 'mumei-demo.oss-positive-control-target-manifest/v1', 'target manifest schema is not v1')
    add(problems, manifest.get('cohort_id') == 'werkzeug-multipart-limit-positive-control-2026-12-12', 'target manifest cohort id mismatch')
    add(problems, manifest.get('registration_status') == 'pre_registered', 'target manifest registration status mismatch')
    artifact_policy = manifest.get('artifact_policy')
    if not isinstance(artifact_policy, dict):
        problems.append('artifact_policy missing or not object')
        return {}, [], {}
    add(problems, artifact_policy.get('root') == ARTIFACT_ROOT_SUFFIX, 'artifact policy root suffix mismatch')
    exact_files = artifact_policy.get('exact_execution_files')
    add(problems, isinstance(exact_files, list) and len(exact_files) == ARTIFACT_COUNT and set(exact_files) == RAW_FILES, 'artifact_policy exact_execution_files is not the frozen exact 17-file set')
    policy_runs = artifact_policy.get('runs', [])
    policy_input_dirs = {row.get('run_id'): row.get('input_dir') for row in policy_runs if isinstance(row, dict)}
    targets = manifest.get('targets', [])
    if not isinstance(targets, list) or any(not isinstance(t, dict) for t in targets):
        problems.append('targets is not an array of objects')
        targets = []
    add(problems, [t.get('run_id') for t in targets] == RUN_IDS, 'target run order is not the pre-registered vulnerable-then-patched order')
    target_by_run = {t.get('run_id'): t for t in targets}
    positive = manifest.get('positive_control', {})
    terms = positive.get('candidate_match_terms', []) if isinstance(positive, dict) else []
    add(problems, positive.get('confirmation_requires_independent_human') is True, 'positive control does not require independent human confirmation')
    advisory = positive.get('advisory', {}) if isinstance(positive, dict) else {}
    add(problems, advisory.get('cve') == 'CVE-2024-49767' and advisory.get('ghsa') == 'GHSA-q34m-jh98-gwm2', 'positive control advisory pins mismatch')

    # Input snapshot
    input_manifest_path = raw / 'input_snapshot_manifest.json'
    if input_manifest_path.is_file():
        try:
            input_manifest = strict_object(input_manifest_path)
        except (ValueError, TypeError):
            input_manifest = None
        if input_manifest is not None:
            add(problems, set(input_manifest) == INPUT_MANIFEST_KEYS, 'input_snapshot_manifest top-level keys mismatch')
            add(problems, input_manifest.get('target_manifest_sha256') == sha256(target_bytes), 'input snapshot target manifest sha256 mismatch')
            add(problems, input_manifest.get('extraction_method') == 'git-show-read-only', 'input extraction method mismatch')
            rows = input_manifest.get('files')
            if not isinstance(rows, list):
                problems.append('input snapshot files is not an array')
                rows = []
            expected_input_rows = []
            for target in targets:
                input_dir = policy_input_dirs.get(target.get('run_id'), '')
                for pin in target.get('files', []) if isinstance(target.get('files'), list) else []:
                    if not isinstance(pin, dict):
                        continue
                    if not str(pin.get('path', '')).startswith('werkzeug/'):
                        problems.append(f"pin path is not package-relative: {pin.get('path')}")
                        continue
                    artifact_path = f"{input_dir}/{pin['path'][len('werkzeug/'):]}"
                    expected_input_rows.append((target['run_id'], artifact_path, pin))
            add(problems, len(rows) == len(expected_input_rows), 'input snapshot row count mismatch')
            for row, expected in zip(rows, expected_input_rows):
                run_id, artifact_path, pin = expected
                if not isinstance(row, dict) or set(row) != INPUT_ROW_KEYS:
                    problems.append(f'input snapshot row keys mismatch for {artifact_path}')
                    continue
                expected_row = {
                    'run_id': run_id,
                    'artifact_path': artifact_path,
                    'source_path': 'src/' + pin['path'],
                    'source_commit': target_by_run[run_id]['commit_sha'],
                    'upstream_git_blob_sha1': pin['git_blob_sha1'],
                    'bytes': pin['bytes'],
                    'sha256': pin['sha256'],
                }
                add(problems, row == expected_row, f'input snapshot row mismatch for {artifact_path}')

    # Run manifest
    run_rows = []
    audit_outputs = {}
    run_manifest_path = raw / 'run_manifest.json'
    artifact_root_abs = str(raw.resolve())
    # NOTE: artifact_root_abs here is a lexical reconstruction for semantic
    # shape validation (workdir-outsiderness, argv tails). The producer-side
    # measurement ran against the producer artifact root; the consumer copy
    # lives at a different absolute path, so absolute-path binding inside the
    # frozen argv refers to the producer measurement root. The validator
    # validates argv structure and internal consistency only — never that
    # producer paths exist on the consumer host.
    producer_root = None
    run_manifest = None
    if run_manifest_path.is_file():
        try:
            run_manifest = strict_object(run_manifest_path)
        except (ValueError, TypeError):
            problems.append('run manifest strict json unreadable')
    if run_manifest is not None:
        add(problems, set(run_manifest) == RUN_MANIFEST_KEYS, 'run_manifest top-level keys mismatch')
        add(problems, run_manifest.get('target_manifest_sha256') == sha256(target_bytes), 'run manifest target manifest sha256 mismatch')
        add(problems, run_manifest.get('toolchain') == manifest.get('toolchain'), 'run manifest toolchain does not echo target manifest exactly')
        env_checks = run_manifest.get('environment_checks')
        add(problems, isinstance(env_checks, dict) and set(env_checks) == ENVIRONMENT_CHECK_KEYS and all(v is True for v in env_checks.values()), 'environment checks are not exactly the required true boolean set')
        add(problems, run_manifest.get('process_env_keys') == ENV_KEYSET, 'process_env_keys is not the exact sorted closed allowlist')
        add(problems, run_manifest.get('preregistration_merge_commit') == PREREGISTRATION_MERGE_COMMIT, 'run manifest merge commit does not equal the hardcoded pre-registration merge commit')
        add(problems, run_manifest.get('preregistration_doc_sha256') == PREREGISTRATION_DOC_SHA256, 'run manifest pre-registration document digest mismatch')
        add(problems, isinstance(run_manifest.get('mumei_demo_commit'), str) and re.fullmatch(r'[0-9a-f]{40}', run_manifest.get('mumei_demo_commit', '')) is not None, 'mumei_demo_commit is not a full lowercase commit sha')
        add(problems, run_manifest.get('mumei_demo_commit') == EXECUTION_COMMIT, 'mumei_demo_commit does not equal the machinery execution commit')

        rows = run_manifest.get('runs')
        if not isinstance(rows, list):
            problems.append('run_manifest runs is not an array')
            rows = []
        object_rows = [row for row in rows if isinstance(row, dict)]
        add(problems, [row.get('run_id') for row in object_rows] == RUN_IDS and [row.get('order') for row in object_rows] == [1, 2], 'run rows are not exactly vulnerable order 1 then patched order 2')
        starts = {}
        freshness = []
        pinned_values = {'MUMEI_BIN': set(), 'PYTHONPATH': set()}
        # Derive the producer measurement artifact root from the first valid
        # argv --output token; all argv path bindings are checked against it
        # for internal consistency (never against consumer-local existence).
        for row in object_rows:
            command = row.get('command')
            if isinstance(command, list) and len(command) == 28 and producer_root is None:
                output_token = command[23]
                audit_name = row.get('audit_json', '')
                if isinstance(output_token, str) and audit_name and output_token.endswith('/' + audit_name):
                    producer_root = output_token[:-len('/' + audit_name)]
        for row in rows:
            if not isinstance(row, dict):
                problems.append('run rows contain a non-object row')
                continue
            run_id = row.get('run_id', '<unknown>')
            if set(row) != RUN_ROW_KEYS:
                problems.append(f'run row keys mismatch for {run_id}')
                continue
            run_rows.append(row)
            expected_input_dir = policy_input_dirs.get(run_id)
            add(problems, isinstance(expected_input_dir, str) and row['input_dir'] == expected_input_dir, f'run input_dir is not the artifact-relative pinned input directory for {run_id}')
            for filename_key, suffix in (('audit_json', '.audit.json'), ('sarif_json', '.sarif.json'), ('stdout', '.stdout.txt'), ('stderr', '.stderr.txt')):
                add(problems, row[filename_key] == f'{run_id}{suffix}', f'run row {filename_key} is not the exact artifact filename for {run_id}')
            add(problems, type(row['external_timeout_seconds']) is int and row['external_timeout_seconds'] == 600, f'external timeout is not exactly integer 600 for {run_id}')
            # Nonzero audit exit is valid-but-degraded operational evidence:
            # per the merged pre-registration it degrades detection to
            # inconclusive_environment_or_extraction rather than invalidating
            # the artifact. Only the integer type is fail-closed here; the
            # detection-state recomputation below accounts for nonzero exits.
            add(problems, type(row['exit_code']) is int, f'run row exit code is not an integer for {run_id}')
            duration = row['duration_seconds']
            if type(duration) not in {int, float} or isinstance(duration, bool) or not math.isfinite(duration):
                problems.append(f'run row duration is not a finite number for {run_id}')
            elif duration < 0 or duration > row['external_timeout_seconds']:
                problems.append(f'run duration negative or exceeding the external timeout for {run_id}')
            start_epoch = parse_epoch(row['started_at_utc'])
            if start_epoch is None:
                problems.append(f'run row started_at_utc is malformed or non-UTC for {run_id}')
            else:
                starts[run_id] = start_epoch
                if start_epoch <= PREREGISTRATION_MERGE_EPOCH:
                    problems.append(f'audit process did not start strictly after the pre-registration merge timestamp for {run_id}')
            workdir = row['workdir']
            if not isinstance(workdir, str) or not workdir.startswith('/'):
                problems.append(f'run workdir is not an absolute path for {run_id}')
            elif producer_root:
                if is_contained(workdir, producer_root):
                    problems.append(f'run workdir inside the artifact root for {run_id}')
                if is_contained(workdir, producer_root + '/' + row['input_dir']):
                    problems.append(f'run workdir inside the input root for {run_id}')
            root_for_argv = producer_root or artifact_root_abs
            assignments = validate_command_array(row, run_id, root_for_argv, row['input_dir'], problems)
            if assignments is not None:
                freshness.append((f'audit {run_id} HOME', assignments.get('HOME', '')))
                freshness.append((f'audit {run_id} TMPDIR', assignments.get('TMPDIR', '')))
                if assignments.get('MUMEI_BIN'):
                    pinned_values['MUMEI_BIN'].add(assignments['MUMEI_BIN'])
                if assignments.get('PYTHONPATH'):
                    pinned_values['PYTHONPATH'].add(assignments['PYTHONPATH'])
                if is_contained(assignments.get('MUMEI_BIN', '/'), producer_root or artifact_root_abs):
                    problems.append(f'MUMEI_BIN inside the artifact root for {run_id}')
        if len(starts) == 2 and starts.get(RUN_IDS[0], 0) >= starts.get(RUN_IDS[1], 1):
            problems.append('vulnerable audit did not start before the patched audit')
        if len({row.get('workdir') for row in run_rows}) != len(run_rows):
            problems.append('run workdirs are not distinct across runs')

        validate_harness_provenance(run_manifest.get('harness_provenance'), manifest, producer_root or artifact_root_abs, pinned_values, freshness, problems)
        hp_obj = run_manifest.get('harness_provenance')
        if isinstance(hp_obj, dict) and isinstance(hp_obj.get('python_executable'), str):
            for row in run_rows:
                command = row.get('command')
                if isinstance(command, list) and len(command) == 28 and command[11] != hp_obj['python_executable']:
                    problems.append(f"run command venv interpreter does not equal harness provenance python_executable for {row.get('run_id', '<unknown>')}")
        for key, values in pinned_values.items():
            if len(values) > 1:
                problems.append(f'pinned dynamic value {key} is not byte-identical across probe and audit records')
        checkout = next(iter(pinned_values['PYTHONPATH']), '')
        validate_freshness_values(freshness, producer_root or artifact_root_abs, checkout, problems)

        # Audit outputs: strict json, artifact byte binding through pinning,
        # no-LLM lane, coverage, verification vocabulary.
        for row in run_rows:
            audit_path = raw / row['audit_json']
            sarif_path = raw / row['sarif_json']
            if audit_path.is_file() and not audit_path.is_symlink():
                try:
                    audit = strict_object(audit_path)
                except (ValueError, TypeError):
                    audit = None
                    problems.append(f'audit json strict unreadable for {row["run_id"]}')
                if audit is not None:
                    audit_outputs[row['run_id']] = audit
            if sarif_path.is_file() and not sarif_path.is_symlink():
                try:
                    strict_json(sarif_path)
                except ValueError:
                    problems.append(f'sarif strict json unreadable for {row["run_id"]}')
            if row['run_id'] in audit_outputs:
                validate_audit_output(audit_outputs[row['run_id']], row['audit_json'], row['run_id'], producer_root or artifact_root_abs, row['input_dir'], problems)

    # Triage recomputation
    triage = None
    counts = {}
    triage_path = raw / 'triage_verdicts.json'
    if triage_path.is_file() and audit_outputs:
        try:
            triage = strict_object(triage_path)
        except (ValueError, TypeError):
            problems.append('triage strict json unreadable')
            triage = None
        if triage is not None:
            add(problems, set(triage) == TRIAGE_KEYS, 'triage_verdicts top-level keys mismatch')
            add(problems, triage.get('target_manifest_sha256') == sha256(target_bytes), 'triage target manifest sha256 mismatch')
            add(problems, triage.get('adjudication_state') in ADJUDICATION_STATES, 'triage adjudication state is not recognized')
            add(problems, triage.get('adjudication_state') == 'pending_independent_human', 'triage adjudication state is not pending_independent_human')
            add(problems, triage.get('positive_control_detection_state') in DETECTION_STATES, 'triage detection state is not recognized')
            triage_rows = triage.get('rows')
            if not isinstance(triage_rows, list):
                problems.append('triage rows is not an array')
                triage_rows = []
            expected_rows = []
            for target in targets:
                run_id = target['run_id']
                audit = audit_outputs.get(run_id)
                if audit is None:
                    continue
                findings = audit.get('findings', [])
                if not isinstance(findings, list):
                    continue
                for index, finding in enumerate(findings):
                    if not isinstance(finding, dict):
                        continue
                    matched = bool(target['role'] == 'vulnerable_positive_control' and candidate_match(finding, terms))
                    expected_rows.append({
                        'run_id': run_id,
                        'file': finding.get('source_file'),
                        'finding_index': index,
                        'fingerprint': finding.get('fingerprint'),
                        'bucket': pre_adjudication_bucket(finding, matched),
                        'candidate_match': matched,
                        'adjudicator': None,
                        'source_lines': [],
                    })
            add(problems, len(triage_rows) == len(expected_rows), 'triage row count does not match machine finding count')
            for row in triage_rows:
                if not isinstance(row, dict) or set(row) != TRIAGE_ROW_KEYS:
                    problems.append('triage row keys mismatch')
                    continue
                if row['bucket'] in PRE_ADJUDICATION_FORBIDDEN_BUCKETS:
                    problems.append('triage fabricates a final adjudication bucket before independent human review')
                if row['adjudicator'] is not None:
                    problems.append('triage adjudicator is not null before independent human adjudication')
                if row['source_lines'] != []:
                    problems.append('triage source_lines is not empty before independent human adjudication')
                rationale = row.get('rationale')
                if not isinstance(rationale, str) or not rationale or 'pending' not in rationale.casefold():
                    problems.append('triage rationale does not state independent human adjudication is pending')
            for row, expected in zip(triage_rows, expected_rows):
                if not isinstance(row, dict) or set(row) != TRIAGE_ROW_KEYS:
                    continue
                for key in ('run_id', 'file', 'finding_index', 'fingerprint', 'bucket', 'candidate_match'):
                    if row.get(key) != expected[key]:
                        problems.append(f'triage row does not match deterministic recomputation: {key} for finding {expected["finding_index"]} of {expected["run_id"]}')
                        break

            vulnerable_run = RUN_IDS[0]
            vulnerable_candidates = any(r['run_id'] == vulnerable_run and r['candidate_match'] for r in expected_rows)
            vulnerable_failure_rows = any(
                r['run_id'] == vulnerable_run and r['bucket'] in {'environment_or_budget_failure', 'unsupported_or_inconclusive'}
                for r in expected_rows
            )
            vulnerable_audit = audit_outputs.get(vulnerable_run, {})
            extraction = vulnerable_audit.get('extraction_summary') if isinstance(vulnerable_audit.get('extraction_summary'), dict) else {}
            incomplete = (
                extraction.get('status') != 'full_success'
                or bool(vulnerable_audit.get('errors'))
                or bool(vulnerable_audit.get('skipped_rate_limited_files'))
            )
            process_failure = any(
                row.get('run_id') == vulnerable_run and row.get('exit_code') != 0 for row in run_rows
            )
            verification_incomplete = not verification_conclusive_for_miss(vulnerable_audit)
            if vulnerable_candidates:
                expected_state = 'candidate_unadjudicated'
            elif vulnerable_failure_rows or incomplete or process_failure or verification_incomplete:
                expected_state = 'inconclusive_environment_or_extraction'
            else:
                expected_state = 'missed_no_machine_candidate'
            add(problems, triage.get('positive_control_detection_state') == expected_state, 'positive control detection state does not match deterministic recomputation')
            for run_id in RUN_IDS:
                counts[run_id] = bucket_counts(triage_rows, run_id)

    # Execution report boundary lines and the exact patched incomplete
    # surface count line are recomputation-linked: the count in the doc must
    # equal the independent machine finding recount.
    report_path = root / 'docs/2026-12-12-werkzeug-positive-control-execution.md'
    if report_path.is_file() and not report_path.is_symlink():
        report = report_path.read_text(encoding='utf-8')
        patched_total = sum(counts.get(RUN_IDS[1], {}).values()) if counts else None
        expected_line = f'- patched-run machine findings before human adjudication: {patched_total} (incomplete operational surface; not a complete noise-surface count)'
        add(problems, 'machine-surface measurement complete; independent human adjudication pending' in report, 'execution report status boundary wording missing')
        if patched_total is not None:
            add(problems, expected_line in report, 'execution report patched incomplete-surface line does not match recomputed machine finding count')
        add(problems, 'not a detection' in report and 'not a machine-surface miss' in report, 'execution report detection-state boundary wording missing')
        add(problems, 'pending_independent_human' in report or 'independent human adjudication is pending' in report.lower() or 'independent human adjudication pending' in report, 'execution report human adjudication pending wording missing')

    return manifest, run_rows, counts


def validate(repo, artifact=None):
    problems = []
    root, _source, problems = validate_pinning(repo, problems)
    contamination_stop = root is None or any('containment violation' in p or 'non-regular-file contamination' in p for p in problems)
    metrics = {}
    counts = {}
    verification_counts = {}
    detection = 'inconclusive_environment_or_extraction'
    if not contamination_stop:
        try:
            _manifest, _rows, counts = validate_semantics(root, repo, problems)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            problems.append('semantic validation unreadable: ' + type(exc).__name__)
            counts = {}
        if counts:
            for run_id in RUN_IDS:
                audit_path = root / 'raw' / f'{run_id}.audit.json'
                if audit_path.is_file() and not audit_path.is_symlink():
                    try:
                        audit = strict_object(audit_path)
                    except (ValueError, TypeError):
                        audit = None
                    if audit is not None:
                        per_file = {}
                        for row in audit.get('file_results', []) if isinstance(audit.get('file_results'), list) else []:
                            if isinstance(row, dict):
                                short = row.get('source_file', '').split('/')[-1]
                                statuses = row.get('function_verification')
                                if isinstance(statuses, dict):
                                    tally = {}
                                    for status in statuses.values():
                                        tally[status] = tally.get(status, 0) + 1
                                    per_file[short] = tally
                        verification_counts[run_id] = per_file
            metrics = {
                'raw_measurement_files': ARTIFACT_COUNT,
                'vendored_evidence_files': len(PINS) + 1,
                'pinlist_entries': len(PINS),
                'source_commit': SOURCE_COMMIT,
                'target_manifest_sha256': TARGET_SHA256,
                'machine_findings_total': sum(sum(c.values()) for c in counts.values()),
                'positive_control_detection_state': detection,
                'adjudication_state': 'pending_independent_human',
                'independent_human_adjudication': 'pending_not_established',
                'vulnerable_operational_surface': 'incomplete',
                'patched_operational_surface': 'incomplete',
                'vulnerable_pre_registered_candidates': 0,
                'per_function_verification_counts': verification_counts,
            }
            for run_id in RUN_IDS:
                role = 'vulnerable' if 'vulnerable' in run_id else 'patched'
                metrics[f'{role}_bucket_counts'] = counts[run_id]
                metrics[f'{role}_machine_findings'] = sum(counts[run_id].values())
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
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--artifact', type=Path, default=None)
    args = parser.parse_args()
    result = validate(Path('.'), args.artifact)
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        for problem in result['problems']:
            print(f'problem: {problem}')
        print(f"outcome: {result['outcome']}")
    return 0 if result['outcome'] == 'verified' else 1


if __name__ == '__main__':
    raise SystemExit(main())
