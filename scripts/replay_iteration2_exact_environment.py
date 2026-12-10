#!/usr/bin/env python3
"""Consumer-owned iteration2 exact-environment transcript replay.

Re-executes measured rows with a caller-supplied executor built from the pinned
mumei source revision and a caller-supplied pinned Z3 runtime.  The comparison is
the normalized verifier transcript stored in row evidence: outcome, status and
error diagnostics after the producer's recorded truncation.  It is behavioral
replay evidence only, never correctness/adequacy/approval evidence.
"""
import argparse
import concurrent.futures
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

SCHEMA = 'mumei-audit-consumer-pilot.iteration2-exact-environment-replay/v0'
REPORTS = ('training', 'confirmatory', 'held_out', 'auxiliary')
Z3_SHA256 = 'a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4'
ORIGINAL_EXECUTOR_SHA256 = 'b2bc9b01808087994dac7b1642237d6a32d21aa291e4bfaabb4ce01c9f5bfe7f'
SOURCE_COMMIT = 'edc25008959581e34374a82fdf92a053106488ad'
REFUTATION = re.compile(r'^Verification Error: (Postcondition|Call to \S+: precondition|Potential |(Loop )?[Ii]nvariant|[Tt]ermination|[Dd]ecreases)')


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    return sha_bytes(Path(path).read_bytes())


def load_json(path):
    return json.loads(Path(path).read_text())


def substitute(text, atom, req, ens):
    match = re.search(rf'^(?:trusted\s+)?atom\s+{re.escape(atom)}\s*\(', text, re.M)
    if not match:
        return None
    body = text.find('body:', match.start())
    header = text[match.start():body]
    rm = re.search(r'^([ \t]*requires:[ \t]*)([\s\S]*?);[ \t]*(?=\n)', header, re.M)
    em = re.search(r'^([ \t]*ensures:[ \t]*)([\s\S]*?);[ \t]*(?=\n)', header, re.M)
    if body < 0 or not rm or not em or rm.end(2) > em.start(2):
        return None
    new_header = header[:rm.start(2)] + req + header[rm.end(2):em.start(2)] + ens + header[em.end(2):]
    return text[:match.start()] + new_header + text[body:]


def classify(doc, returncode, timeout=120):
    if doc is None:
        return {
            'outcome': 'inconclusive',
            'status': f'no-json (exit {returncode})',
            'failure_kind': 'environment_failure',
            'diagnostics': [],
            'budget_seconds': timeout,
        }
    status = str(doc.get('status', ''))
    diagnostics = [
        {
            'atom': item.get('atom', ''),
            'code': item.get('code', ''),
            'message': str(item.get('message', ''))[:300],
        }
        for item in doc.get('diagnostics', [])
        if item.get('severity', 'error') == 'error'
    ]
    if status == 'success' and returncode == 0:
        outcome = 'proven'
    elif status == 'failed' and int(doc.get('unverifiable', 0) or 0) == 0 and int(doc.get('infra_errors', 0) or 0) == 0:
        outcome = 'refuted' if diagnostics and all(REFUTATION.search(item['message']) for item in diagnostics) else 'inconclusive'
    else:
        outcome = 'inconclusive'
    out = {
        'outcome': outcome,
        'status': status,
        'diagnostics': diagnostics,
        'budget_seconds': timeout,
    }
    if outcome == 'inconclusive':
        if int(doc.get('infra_errors', 0) or 0):
            kind = 'environment_failure'
        elif (int(doc.get('unverifiable', 0) or 0) or status == 'input_error'
              or any(item.get('code') == 'input_error' or 'Unknown function' in item.get('message', '') for item in diagnostics)):
            kind = 'unsupported'
        else:
            kind = 'inconclusive'
        out['failure_kind'] = kind
    return out


def diff_class(expected, got):
    keys = sorted(set(expected) | set(got))
    diff = [key for key in keys if expected.get(key) != got.get(key)]
    if not diff:
        return {'class': 'equal', 'differing_keys': []}
    semantic = {'outcome', 'failure_kind'}
    if any(key in semantic for key in diff):
        cls = 'semantic-outcome-difference'
    elif set(diff) <= {'status', 'diagnostics'}:
        cls = 'transcript-payload-difference'
    else:
        cls = 'envelope-or-budget-difference'
    return {
        'class': cls,
        'differing_keys': diff,
        'expected': {key: expected.get(key) for key in diff},
        'got': {key: got.get(key) for key in diff},
    }


def normalized_verify(binary, z3_lib, text, timeout=120):
    with tempfile.TemporaryDirectory(prefix='it2-exact-env-') as td:
        case = Path(td) / 'case.mm'
        case.write_text(text)
        env = {'PATH': '/usr/bin:/bin', 'LD_LIBRARY_PATH': str(Path(z3_lib).parent)}
        try:
            proc = subprocess.run(
                [str(binary), 'verify', '--json', 'case.mm'],
                cwd=td,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {
                'outcome': 'inconclusive',
                'status': 'timeout',
                'failure_kind': 'budget_exhausted',
                'diagnostics': [],
                'budget_seconds': timeout,
            }, None
        except OSError as exc:
            return {
                'outcome': 'inconclusive',
                'status': f'verifier startup failed ({type(exc).__name__})',
                'failure_kind': 'environment_failure',
                'diagnostics': [],
                'budget_seconds': timeout,
            }, None
        try:
            doc = json.loads(proc.stdout[proc.stdout.index('{'):]) if '{' in proc.stdout else None
        except json.JSONDecodeError:
            doc = None
        return classify(doc, proc.returncode, timeout), (doc or {}).get('z3_version') if isinstance(doc, dict) else None


def report_rows(bundle):
    rows = []
    for report in sorted(Path(bundle).glob('report.*.json')):
        rows.extend(load_json(report)['rows'])
    return rows


def port_directory(round_name, lane, manifests, demo_repo, case_id):
    if round_name in {'round4', 'round5', 'round6'}:
        entries = manifests[round_name]['ports']
        for key, entry in entries.items():
            if entry['defect_id'] == case_id:
                return demo_repo / entry['port_path_in_producer_repo'], entry
        raise KeyError(f'{round_name}: no sidecar port entry for {case_id}')
    input_case = lane['_input_cases'][case_id]
    return demo_repo / 'proofs' / input_case['language'] / input_case['specimen'] / case_id, None


def prepare_lane(repo, demo_repo, round_name, lane_name=None):
    bundle = repo / 'evidence' / 'iteration2-real-bundles' / round_name
    if lane_name:
        bundle = bundle / lane_name
    lane = {'bundle': bundle, 'rows': report_rows(bundle), '_input_cases': {}}
    if round_name.startswith('round7'):
        bench = load_json(bundle / 'inputs' / 'benchmark.json')
        lane['_input_cases'] = {case['id']: case for case in bench['cases']}
    return lane


def row_job(args):
    (row, lane_bundle, port_dir, binary, z3_lib) = args
    case_id = row['cohort_key']['id']
    run = row['cohort_key']['run']
    key = f'{case_id}/run{run}'
    candidate = load_json(lane_bundle / 'candidates' / case_id / f'run{run}.json')
    evidence = load_json(lane_bundle / 'iteration2' / 'row-evidence' / case_id / f'run{run}')
    row_problems = []
    comparisons = {}
    for variant in ('buggy', 'fixed'):
        port_path = port_dir / f'{variant}.mm'
        port_bytes = port_path.read_bytes()
        source_pin_match = sha_bytes(port_bytes) == evidence[f'source_{variant}_mm_sha256']
        rendered = substitute(port_bytes.decode(), candidate['atom'], candidate['requires'], candidate['ensures'])
        if rendered is None:
            row_problems.append(f'{key}/{variant}: substitution failed')
            comparisons[variant] = {'source_pin_match': source_pin_match, 'substitution': 'failed'}
            continue
        rendered_pin_match = sha_bytes(rendered.encode()) == evidence[f'rendered_{variant}_sha256']
        got, z3_version = normalized_verify(binary, z3_lib, rendered)
        expected = evidence[f'{variant}_verify_raw']
        transcript_match = got == expected
        diff = diff_class(expected, got)
        comparisons[variant] = {
            'source_pin_match': source_pin_match,
            'rendered_pin_match': rendered_pin_match,
            'z3_version': z3_version,
            'transcript_match': transcript_match,
            'transcript_diff': diff,
        }
        if not source_pin_match:
            row_problems.append(f'{key}/{variant}: source port digest mismatch')
        if not rendered_pin_match:
            row_problems.append(f'{key}/{variant}: rendered digest mismatch')
        if z3_version != '4.14.1.0':
            row_problems.append(f'{key}/{variant}: z3 version mismatch')
        if not transcript_match:
            row_problems.append(f"{key}/{variant}: normalized transcript mismatch ({diff['class']}: {','.join(diff['differing_keys'])})")
    return key, {
        'cohort_key': row['cohort_key'],
        'verified': not row_problems,
        'problems': row_problems,
        'comparisons': comparisons,
    }


def replay_lane(repo, demo_repo, manifests, binary, z3_lib, round_name, lane_name=None, workers=8):
    lane = prepare_lane(repo, demo_repo, round_name, lane_name)
    jobs = []
    for row in lane['rows']:
        case_id = row['cohort_key']['id']
        port_dir, _entry = port_directory(round_name, lane, manifests, demo_repo, case_id)
        jobs.append((row, lane['bundle'], port_dir, binary, z3_lib))
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for key, result in pool.map(row_job, jobs):
            results[key] = result
    ordered = {key: results[key] for key in sorted(results)}
    problems = [problem for row in ordered.values() for problem in row['problems']]
    verified = sum(1 for row in ordered.values() if row['verified'])
    return {
        'schema': SCHEMA,
        'boundary': 'behavioral normalized-transcript replay only; never original executor byte authenticity, verifier correctness, detection, adequacy, approval, productivity, or semantic-equivalence evidence',
        'round': round_name,
        'lane': lane_name or 'default',
        'rows': len(ordered),
        'verified': verified,
        'problems': problems,
        'row_results': ordered,
    }


def git_output(repo, *args):
    try:
        return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def path_bytes(path):
    return len(Path(path).read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--demo-repo', type=Path, required=True)
    parser.add_argument('--executor', type=Path, required=True)
    parser.add_argument('--z3-lib', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=8)
    args = parser.parse_args()

    z3_sha = sha_file(args.z3_lib)
    executor_sha = sha_file(args.executor)
    manifests = {
        round_name: load_json(args.repo / 'evidence' / 'replay-sidecar-recheck' / 'manifests' / f'{round_name}.json')
        for round_name in ('round4', 'round5', 'round6')
    }
    lanes = [
        ('round4', None),
        ('round5', None),
        ('round6', None),
        ('round7', 'naturalistic'),
        ('round7', 'protection'),
    ]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for round_name, lane_name in lanes:
        result = replay_lane(args.repo, args.demo_repo, manifests, args.executor, args.z3_lib, round_name, lane_name, args.workers)
        name = round_name if lane_name is None else f'{round_name}-{lane_name}'
        result['environment'] = {
            'executor_sha256': executor_sha,
            'executor_bytes': path_bytes(args.executor),
            'executor_source_commit': SOURCE_COMMIT,
            'original_executor_pin_sha256': ORIGINAL_EXECUTOR_SHA256,
            'original_executor_bytes_available': False,
            'executor_byte_identity_to_original': False,
            'z3_lib_sha256': z3_sha,
            'z3_lib_bytes': path_bytes(args.z3_lib),
            'z3_pin_match': z3_sha == Z3_SHA256,
            'demo_repo': {
                'head_commit': git_output(args.demo_repo, 'rev-parse', 'HEAD'),
                'worktree_clean_at_capture': git_output(args.demo_repo, 'status', '--porcelain') == '',
            },
            'consumer_replay_script_sha256': sha_file(Path(__file__).resolve()),
            'invocation': {
                'argv': ['<executor>', 'verify', '--json', 'case.mm'],
                'cwd': 'fresh temporary directory',
                'environment': {'PATH': '/usr/bin:/bin', 'LD_LIBRARY_PATH': '<z3-lib-directory>'},
                'timeout_seconds': 120,
            },
        }
        path = args.output_dir / f'{name}.json'
        path.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
        outputs[name] = {'path': path.name, 'rows': result['rows'], 'verified': result['verified'], 'problems': len(result['problems'])}
    summary = {
        'schema': 'mumei-audit-consumer-pilot.iteration2-exact-environment-replay-summary/v0',
        'boundary': 'inventory of replay result artifacts only; no correctness or adequacy verdict',
        'lanes': outputs,
    }
    (args.output_dir / 'SUMMARY.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    print(json.dumps(outputs, sort_keys=True))


if __name__ == '__main__':
    main()
