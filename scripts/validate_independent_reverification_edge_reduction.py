#!/usr/bin/env python3
"""Validate the independent-reverification edge-reduction evidence lane."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

try:
    from scripts import recompute_domain_lint_baseline as baseline
    from scripts import (
        validate_lane_c_schema_v2_provenance_live as schema_v2_live,
    )
    from scripts import (
        validate_llm_provenance_capture_static as capture_static,
    )
    from scripts import (
        validate_openrouter_preflight_forward_capture as forward_preflight,
    )
    from scripts.evidence_containment import bundle_entry_gate
except ModuleNotFoundError:
    import recompute_domain_lint_baseline as baseline
    import validate_lane_c_schema_v2_provenance_live as schema_v2_live
    import validate_llm_provenance_capture_static as capture_static
    import validate_openrouter_preflight_forward_capture as forward_preflight
    from evidence_containment import bundle_entry_gate

S = 'mumei-audit-consumer-pilot.independent-reverification-edge-reduction/v0'
VS = 'mumei-audit-consumer-pilot.independent-reverification-edge-reduction-validation/v0'

EXACT_PINS = {
    'SUMMARY.json': ('cc2e2aaaccc7b04dedf0c4a5684e118386ba9b0910d15f44ac75145f00407c4a', 812),
    'round4.json': ('7e4d33f76a679e164772b7873aa31280be982c4fe8767bd72b1bb18030581bd3', 26820),
    'round5.json': ('a1f419ec1a28f4464663872ba4fabc5beabf3eb9ed3dc2980ba0a7018dd1c340', 24588),
    'round6.json': ('dbc6141f164d6fa02a35bc9fa939c3317c8e41f656fc771b32b31bdd42bc4817', 24584),
    'round7-naturalistic.json': ('d3b40cb9680e519957e8b14331c48fdcf09e1227b52a1d174f1ebac272cc639f', 46179),
    'round7-protection.json': ('e034408965d611fe3caef8ed39ebbc69199e731bad04e3cbbe1262ff4f25986b', 23099),
}
VACUITY_PINS = {
    'raw/round1-armA.json': ('5112f0aad237fcea834406f60b0c8c6981b1e872d4fe1cf1cbb2da6a55c9b0fb', 32804),
    'raw/round1-armB.json': ('0e8f19a8ae5d433a35d10811cb3e707302c1517def8beeab475de290e4c522a9', 27054),
    'raw/round2-armA.json': ('5dc86ddb0ba4b274506570a6a16f213bc1868d1bc4e4d7314fe74001c4072516', 33527),
    'raw/round2-armB.json': ('c34fb7448517baab544df0c4d9e23889ccaf352ba07472838ffbd1ec9f897a3b', 25613),
    'raw/round3-armA.json': ('a3754c2c448c0e3c539f158147b03f87a679e5f673d0f5dd1fe7c1a25bb3352f', 27445),
    'raw/round3-armB.json': ('9e23ccda54414474512b963d3844fa198002b8860437ff58b3f7d62850132173', 22248),
    'raw/round4-armA.json': ('3d068b89688f5e9bbaa804b052cbd31cc4966fa2d2da74f7bcf37a1e5bc8ac7c', 31497),
    'raw/round4-armB.json': ('de07049947a07c3ab1bf5665e75ae48455c6edb0001af20177222f803606bc16', 26185),
    'raw/round5-armA.json': ('a6dd3f9214fd9916ab63ba30954e5a1da525e7abdab9eec10d3d71cf17d8e28c', 32220),
    'raw/round5-armB.json': ('022e4b2cad596e1005c7c786ee2834b62e94c88261f7dd6b3fdec3e3eece998a', 26973),
    'determinism-control-round3-armB-replication.json': ('0e53436a1fd3c09dfb3861efed2e7e69602d67fac3de3135cefcec3c007c0231', 29279),
    'replay-environment.json': ('e77ce73031f9127a301cd21ce32c27d5168f98509e4b7e0f57361dce7498db57', 2330),
}
BENCHMARK_PINS = {
    'round1-armA': '3aa246285314a23e57b103796b013ca67b183aa0cad78bda1523493ec274acb3',
    'round1-armB': 'beee643d5ee1e9f6c0680632fff145df5c46596610deeaa8ea6aa76296e1781c',
    'round2-armA': '2d96f729fe00eb1f8ca93c2ca6c4d0e792a1260c3b3cdbb6ec732f1499c4b924',
    'round2-armB': '741e1ef9801b3fb3a51fdae957945f3f8d2ec95d7393649da8df50868ce34a9c',
    'round3-armA': '8659cf67c74e3fe33bcbc852867d087c937f184d8ef428cbb5e3e8e135afc257',
    'round3-armB': 'ee1d12d81e02c2d7332edb54cd46395a972f4356ab598359f0d264c1c0decde5',
    'round4-armA': '874e951ff9bc30d53aae8df1bb7eb7872510114e93503bce82f1b51b10d998cf',
    'round4-armB': '905b70f4dc1b1c32214a559de0e92819755a57d74588e755b0368431b4a716cc',
    'round5-armA': '8ca9fb67953f20bea93e0294010ffb6859df95e1ff03dc80f55e2332f93a6aa8',
    'round5-armB': '8e78a84ce7a9077a195d405be4bb599796a4d8b5106edaf558a27099d27aafdf',
}
PREFLIGHT_PINS = {
    'org-key-2026-12-10/metadata.json': ('57e49e600e0b507b7ec777218cc3cd42862a9a2f8bdcdfa2cb198f35e1643e9b', 2334),
    'org-key-2026-12-10/request-body.json': ('62ba8b66f943565f6c25c0a027b1da60bb835b4c7e023e988489b0eebc7199e2', 111),
    'org-key-2026-12-10/response-body.bin': ('974194a4844daee103f1eb9c501cd130978252ca65ea74742abd314142b8563a', 167),
    'valid-openrouter-key-2026-12-11/metadata.json': ('f70dad585427928b233824d99b1c5422e2c2fe9c2ac72fad8e34c5c89393dd61', 2325),
    'valid-openrouter-key-2026-12-11/request-body.json': ('62ba8b66f943565f6c25c0a027b1da60bb835b4c7e023e988489b0eebc7199e2', 111),
    'valid-openrouter-key-2026-12-11/response-body.bin': ('1f95719b281c2c026b7915443ec7c1d8b6f6d3c8bc489acb7a849b2497ba4c3c', 3540),
    'producer-capture-openrouter-preflight.py': ('876c3a9f5a956917bb49d0d07a2ab966c504e0f011d2b0f2d13fe51a6851eb03', 7715),
    'producer-shape-2026-12-12/metadata.json': ('e8001face087727304e5221b0bdc780e36f1ffb004ce7d534c0560434bb7be88', 2756),
    'producer-shape-2026-12-12/request-body.json': ('ac81db4f02badd614df8edd70d93e176684163ede22b51ab15474887a91b5ce5', 233),
    'producer-shape-2026-12-12/response-body.bin': ('3a61b9b1666cd4fbe4a30a4b8da373be7d0480a318363175ee73c9e57f852e6b', 3760),
}
PINLIST_PINS = {
    'exact-environment': ('2cdf5b468be431bc7b97a78c4e255d44fcf397e69f24d66f91e9c6720ab84e80', 521),
    'prompt-round2-vacuity': ('a98acd907f9f9e89b49793c58fdb0099756526babd0f48c4cf735bb23e31704b', 1134),
    'openrouter-preflight': ('c99276498cd042944cf9be2709463a54bc352d9beb27dc39acedb861da688ecc', 1118),
    'domain-lint-baseline': ('168b0d060c87fff2ec93a0de538846e7266cf59d5204e4c93f2cc384071466e9', 445),
}

PREFLIGHT_METADATA_KEYS = {
    'schema', 'captured_at', 'endpoint', 'method', 'model', 'temperature', 'key_env', 'key_present',
    'request_body_sha256', 'request_body_bytes', 'http_status', 'http_reason', 'response_headers',
    'response_body_sha256', 'response_body_bytes', 'boundary',
}
PRODUCER_SHAPE_METADATA_KEYS = PREFLIGHT_METADATA_KEYS | {'request_shape', 'producer_script_sha256', 'producer_script_source'}
PRODUCER_SHAPE_BODY_KEYS = [
    'choices', 'created', 'id', 'model', 'object', 'provider', 'service_tier', 'system_fingerprint', 'usage',
]
PRODUCER_SHAPE_BOUNDARY = 'new exact-producer-shape raw-response-body capture only; credential-like headers are omitted; one probe does not establish universal provider behavior, historical preflights, audit SDK behavior, per-call wire completeness, or network authenticity'
PREFLIGHT_SENSITIVE_HEADERS = {'authorization', 'proxy-authorization', 'set-cookie', 'cookie', 'payment-receipt', 'payment-response', 'x-api-key'}
PREFLIGHT_REQUEST_ID_HEADERS = {'request-id', 'x-request-id'}
REPORTED_VACUITY = {
    1: {'A': [2, 18], 'B': [3, 13]},
    2: {'A': [4, 17], 'B': [2, 9]},
    3: {'A': [2, 8], 'B': [2, 12]},
    4: {'A': [5, 15], 'B': [3, 10]},
    5: {'A': [2, 12], 'B': [4, 9]},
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


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def sha_file(path):
    return sha_bytes(Path(path).read_bytes())


def producer_script_static_shape_checks(script_text):
    try:
        tree = ast.parse(script_text)
    except SyntaxError:
        return {'parseable': False}
    function = next((node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == '_request_body'), None)
    if function is None:
        return {'parseable': True, 'function_present': False}
    body_assign = next((node for node in function.body if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == 'body' and isinstance(node.value, ast.Dict)), None)
    usage_if = next((node for node in function.body if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == 'openrouter'), None)
    return_node = next((node for node in function.body if isinstance(node, ast.Return)), None)
    checks = {'parseable': True, 'function_present': True, 'body_assign_present': body_assign is not None}
    if body_assign is not None:
        keys = [key.value if isinstance(key, ast.Constant) and isinstance(key.value, str) else None for key in body_assign.value.keys]
        values = dict(zip(keys, body_assign.value.values, strict=True))
        def literal(node):
            try:
                return ast.literal_eval(node)
            except (ValueError, TypeError):
                return None
        checks.update({
            'top_level_key_order_exact': keys == ['model', 'messages', 'temperature', 'seed', 'max_tokens', 'response_format'],
            'model_is_parameter': isinstance(values.get('model'), ast.Name) and values['model'].id == 'model',
            'message_shape_exact': literal(values.get('messages')) == [{'role': 'user', 'content': 'Reply with JSON only: {"ok": true}.'}],
            'temperature_zero_exact': literal(values.get('temperature')) == 0,
            'seed_zero_exact': literal(values.get('seed')) == 0,
            'max_tokens_32_exact': literal(values.get('max_tokens')) == 32,
            'response_format_exact': literal(values.get('response_format')) == {'type': 'json_object'},
        })
    if usage_if is not None and len(usage_if.body) == 1 and isinstance(usage_if.body[0], ast.Assign):
        assign = usage_if.body[0]
        target = assign.targets[0] if len(assign.targets) == 1 else None
        try:
            usage_value = ast.literal_eval(assign.value)
        except (ValueError, TypeError):
            usage_value = None
        checks['openrouter_usage_insertion_exact'] = (
            isinstance(target, ast.Subscript)
            and isinstance(target.value, ast.Name)
            and target.value.id == 'body'
            and isinstance(target.slice, ast.Constant)
            and target.slice.value == 'usage'
            and usage_value == {'include': True}
        )
    else:
        checks['openrouter_usage_insertion_exact'] = False
    checks['returns_body'] = isinstance(return_node, ast.Return) and isinstance(return_node.value, ast.Name) and return_node.value.id == 'body'
    checks['json_dumps_body_encode_exact'] = 'data=json.dumps(body).encode()' in script_text
    return checks


def expected_producer_shape_request_bytes():
    # Independent reconstruction of mumei-demo capture_openrouter_preflight's
    # initial one-attempt OpenRouter request body.
    request_obj = {
        'model': 'openai/gpt-6-luna',
        'messages': [{'role': 'user', 'content': 'Reply with JSON only: {"ok": true}.'}],
        'temperature': 0,
        'seed': 0,
        'max_tokens': 32,
        'response_format': {'type': 'json_object'},
        'usage': {'include': True},
    }
    return json.dumps(request_obj).encode()


def exact(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(exact(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return a == b


def empty_pinset(expected):
    return {
        rel: {'sha256': None, 'bytes': None, 'pin_match': False, 'pinlist_match': False}
        for rel in expected
    }


def check_pinset(root, expected, label, problems):
    # Contamination closure is not re-implemented here: compute() runs the
    # canonical bundle_entry_gate over every evidence tree as a zero-byte
    # hard-stop before any evidence read, so no symlink/non-regular carrier
    # can reach this pinlist composition. What remains is ordinary pinlist
    # evidence semantics.
    root = Path(root)
    pinlist = root / 'CONSUMER_PINLIST.sha256'
    if not pinlist.is_file():
        problems.append(label + ': pinlist absent')
        return empty_pinset(expected)
    pinlist_raw = pinlist.read_bytes()
    pinlist_pin = PINLIST_PINS.get(label)
    if pinlist_pin is None:
        problems.append(label + ': pinlist byte pin not registered')
    elif (sha_bytes(pinlist_raw), len(pinlist_raw)) != pinlist_pin:
        problems.append(label + ': pinlist byte identity mismatch')
    try:
        pinlist_text = pinlist_raw.decode('utf-8')
    except UnicodeDecodeError:
        problems.append(label + ': pinlist is not utf-8')
        return empty_pinset(expected)
    pins = {}
    for line_number, line in enumerate(pinlist_text.splitlines(), 1):
        parts = line.split(maxsplit=2)
        if len(parts) != 3:
            problems.append(label + ': malformed pinlist row ' + str(line_number))
            continue
        digest, size_text, rel = parts
        try:
            size = int(size_text)
        except ValueError:
            problems.append(label + ': malformed pinlist size row ' + str(line_number))
            continue
        if len(digest) != 64 or any(ch not in '0123456789abcdef' for ch in digest) or size < 0:
            problems.append(label + ': malformed pinlist row ' + str(line_number))
            continue
        if rel in pins:
            problems.append(label + ': duplicate pinlist entry ' + rel)
        pins[rel] = (digest, size)
    actual = {
        str(p.relative_to(root))
        for p in root.rglob('*')
        if p.is_file() and not p.is_symlink() and str(p.relative_to(root)) != 'CONSUMER_PINLIST.sha256'
    }
    if set(pins) != actual:
        problems.append(label + ': pinlist file set mismatch')
    if set(pins) != set(expected):
        problems.append(label + ': expected artifact set mismatch')
    out = {}
    for rel, want in expected.items():
        path = root / rel
        got = (sha_file(path), len(path.read_bytes())) if path.is_file() else (None, None)
        out[rel] = {'sha256': got[0], 'bytes': got[1], 'pin_match': got == want, 'pinlist_match': pins.get(rel) == got}
        if got != want or pins.get(rel) != got:
            problems.append(label + ': pin mismatch ' + rel)
    return out


def vacuity_counts(artifact):
    counts = {'killed': 0, 'survived': 0, 'invalid': 0}
    for case in artifact['cases']:
        per = (case.get('per_operator') or {}).get('antecedent-vacuity')
        if per:
            for key in counts:
                counts[key] += per.get(key, 0)
    return counts


EVIDENCE_TREES = [
    ('evidence/openrouter-preflight-forward-capture', 'openrouter-preflight-forward-capture'),
    ('evidence/mumei-agent-llm-provenance-capture', 'llm-provenance-capture'),
    ('evidence/lane-c-schema-v2-provenance-live', 'schema-v2-provenance-live'),
    ('evidence/iteration2-exact-environment-replay', 'exact-environment'),
    ('evidence/prompt-round2-antecedent-vacuity-recheck', 'prompt-round2-vacuity'),
    ('evidence/openrouter-preflight-capture', 'openrouter-preflight'),
    ('evidence/domain-lint-baseline-recheck', 'domain-lint-baseline'),
]


def compute(repo):
    repo = Path(repo)
    problems = []
    # Zero-byte hard-stop composition: every vendored evidence tree — the
    # three downstream scan trees whose bytes this validator reads directly
    # (capture metadata, pinlist bytes) plus the four manual pinset trees —
    # is gated before ANY evidence byte is read anywhere. Contamination in
    # any tree means no exact/vacuity/preflight/capture byte is read at all;
    # detection is never read-and-judge. Each gate scopes strictly to its
    # own tree root, so unrelated sibling trees are never over-gated.
    gate_problems = []
    for tree_rel, tree_label in EVIDENCE_TREES:
        bundle_entry_gate(repo / tree_rel, tree_label, gate_problems)
    if gate_problems:
        raise ValueError('evidence tree contamination — zero bytes read: ' + '; '.join(gate_problems[:3]))

    exact_root = repo / 'evidence/iteration2-exact-environment-replay'
    exact_pins = check_pinset(exact_root, EXACT_PINS, 'exact-environment', problems)
    lanes = {}
    total_rows = total_verified = 0
    envs = []
    for name in ['round4', 'round5', 'round6', 'round7-naturalistic', 'round7-protection']:
        artifact = strict(exact_root / f'{name}.json')
        rows_valid = artifact['rows'] == len(artifact['row_results'])
        comparisons_valid = all(
            row['verified'] and not row['problems'] and all(
                cmp['source_pin_match'] and cmp['rendered_pin_match'] and cmp['transcript_match'] and cmp['z3_version'] == '4.14.1.0'
                for cmp in row['comparisons'].values()
            )
            for row in artifact['row_results'].values()
        )
        lanes[name] = {
            'rows': artifact['rows'],
            'verified': artifact['verified'],
            'problems': len(artifact['problems']),
            'rows_valid': rows_valid,
            'all_row_comparisons_verified': comparisons_valid,
        }
        total_rows += artifact['rows']
        total_verified += artifact['verified']
        envs.append(artifact['environment'])
        if artifact['problems'] or artifact['rows'] != artifact['verified'] or not rows_valid or not comparisons_valid:
            problems.append('exact-environment: lane not verified ' + name)
    env_consistent = all(env == envs[0] for env in envs)
    env = envs[0]
    environment_checks = {
        'consistent_across_lanes': env_consistent,
        'z3_pin_match': env['z3_pin_match'] and env['z3_lib_sha256'] == 'a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4',
        'executor_source_commit_match': env['executor_source_commit'] == 'edc25008959581e34374a82fdf92a053106488ad',
        'executor_sha256': env['executor_sha256'],
        'executor_byte_identity_to_original_false': env['executor_byte_identity_to_original'] is False,
        'original_executor_bytes_unavailable': env['original_executor_bytes_available'] is False,
        'demo_repo_head': env['demo_repo']['head_commit'],
        'script_sha256': env['consumer_replay_script_sha256'],
    }
    if not all(v for k, v in environment_checks.items() if k in {'consistent_across_lanes', 'z3_pin_match', 'executor_source_commit_match', 'executor_byte_identity_to_original_false', 'original_executor_bytes_unavailable'}):
        problems.append('exact-environment: environment contract mismatch')

    vac_root = repo / 'evidence/prompt-round2-antecedent-vacuity-recheck'
    vac_pins = check_pinset(vac_root, VACUITY_PINS, 'prompt-round2-vacuity', problems)
    vac_rounds = {}
    totals = {'A': {'killed': 0, 'survived': 0, 'invalid': 0}, 'B': {'killed': 0, 'survived': 0, 'invalid': 0}}
    mismatches = []
    for round_no in range(1, 6):
        vac_rounds[str(round_no)] = {}
        for arm in 'AB':
            name = f'round{round_no}-arm{arm}'
            artifact = strict(vac_root / 'raw' / f'{name}.json')
            counts = vacuity_counts(artifact)
            for key in totals[arm]:
                totals[arm][key] += counts[key]
            binding = {
                'benchmark_digest_match': artifact.get('benchmark_digest') == BENCHMARK_PINS[name],
                'schema_match': artifact.get('schema') == 'mumei-demo.negative-domain-mutation-sensitivity/v0',
                'status_measured': artifact.get('status') == 'measured',
                'report_only': artifact.get('report_only') is True,
                'limits_match': artifact.get('limits') == {'max_mutants_per_case': 24, 'verify_timeout_seconds': 30, 'parallel_workers': 8},
            }
            reported = REPORTED_VACUITY[round_no][arm]
            replay_pair = [counts['survived'], counts['killed']]
            matches_reported = replay_pair == reported
            if not matches_reported:
                mismatches.append({'round': round_no, 'arm': arm, 'reported_survived_killed': reported, 'replay_survived_killed': replay_pair})
            vac_rounds[str(round_no)][arm] = {
                'artifact': name + '.json',
                'cases': len(artifact['cases']),
                'survived': counts['survived'],
                'killed': counts['killed'],
                'invalid': counts['invalid'],
                'reported_survived': reported[0],
                'reported_killed': reported[1],
                'matches_producer_report': matches_reported,
                'binding': binding,
            }
            if not all(binding.values()):
                problems.append('prompt-round2-vacuity: artifact binding mismatch ' + name)
    replay_env = strict(vac_root / 'replay-environment.json')
    replay_env_checks = {
        'executor_source_commit_match': replay_env['executor']['source_commit'] == 'edc25008959581e34374a82fdf92a053106488ad',
        'executor_sha256_match': replay_env['executor']['sha256'] == '152eff866d129c284bd147221274702a4c7cb5e476768298d11e9f0774d5ffe0',
        'executor_not_original_bytes': replay_env['executor']['byte_identity_to_original'] is False,
        'z3_pin_match': replay_env['z3_runtime']['libz3_so_4_sha256'] == 'a39c876972b15a059ebe005885e7cc419951cf17ce41a615585ce097cc2c1aa4',
        'mutation_script_sha256_match': replay_env['mutation_machinery']['script_sha256'] == 'abe686e76780524907275f500ec89aa2199153645d929eb26300e99254774296',
        'benchmark_inputs_complete': replay_env['benchmark_input_sha256'] == BENCHMARK_PINS,
        'operator_correctness_not_established': replay_env['operator_correctness'] == 'not_established',
        'mutation_completeness_not_established': replay_env['mutation_completeness'] == 'not_established',
    }
    if not all(replay_env_checks.values()):
        problems.append('prompt-round2-vacuity: replay environment mismatch')
    control = strict(vac_root / 'determinism-control-round3-armB-replication.json')
    control_counts = vacuity_counts(control)
    determinism_control = {
        'sha256': sha_file(vac_root / 'determinism-control-round3-armB-replication.json'),
        'matches_historical_replication_pin': sha_file(vac_root / 'determinism-control-round3-armB-replication.json') == '0e53436a1fd3c09dfb3861efed2e7e69602d67fac3de3135cefcec3c007c0231',
        'benchmark_digest': control.get('benchmark_digest'),
        'antecedent_vacuity': control_counts,
    }
    if not determinism_control['matches_historical_replication_pin']:
        problems.append('prompt-round2-vacuity: determinism control mismatch')

    pre_root = repo / 'evidence/openrouter-preflight-capture'
    pre_pins = check_pinset(pre_root, PREFLIGHT_PINS, 'openrouter-preflight', problems)
    metadata = strict(pre_root / 'org-key-2026-12-10/metadata.json')
    body = (pre_root / 'org-key-2026-12-10/response-body.bin').read_bytes()
    body_json = strict_bytes(body)
    fresh_metadata = strict(pre_root / 'valid-openrouter-key-2026-12-11/metadata.json')
    fresh_body = (pre_root / 'valid-openrouter-key-2026-12-11/response-body.bin').read_bytes()
    fresh_body_json = strict_bytes(fresh_body)
    fresh_request_body = (pre_root / 'valid-openrouter-key-2026-12-11/request-body.json').read_bytes()
    fresh_header_map = {str(k).lower(): v for k, v in fresh_metadata.get('response_headers', [])}
    fresh_header_names = set(fresh_header_map)
    fresh_exposed_header_tokens = {x.strip().lower() for x in str(fresh_header_map.get('access-control-expose-headers', '')).split(',')}
    fresh_body_keys = sorted(fresh_body_json)
    fresh_body_request_id_key_present = any(str(key).lower() in forward_preflight.REQUEST_ID_BODY_KEYS for key in fresh_body_json)
    fresh_request_id_header_present = bool(fresh_header_names & PREFLIGHT_REQUEST_ID_HEADERS)
    fresh_credential_headers_omitted = not (fresh_header_names & PREFLIGHT_SENSITIVE_HEADERS)
    fresh_checks = {
        'metadata_schema_match': fresh_metadata.get('schema') == 'mumei-audit-consumer-pilot.openrouter-preflight-capture/v0',
        'metadata_exact_keys': set(fresh_metadata) == PREFLIGHT_METADATA_KEYS,
        'http_200_ok': fresh_metadata.get('http_status') == 200 and fresh_metadata.get('http_reason') == 'OK',
        'endpoint_method_model_match': fresh_metadata.get('endpoint') == 'https://openrouter.ai/api/v1/chat/completions' and fresh_metadata.get('method') == 'POST' and fresh_metadata.get('model') == 'openai/gpt-6-luna' and fresh_metadata.get('temperature') == 0,
        'key_env_shape_match': fresh_metadata.get('key_env') == 'OPENROUTER_API_KEY' and fresh_metadata.get('key_present') is True,
        'request_body_digest_match': fresh_metadata.get('request_body_sha256') == sha_bytes(fresh_request_body) and fresh_metadata.get('request_body_bytes') == len(fresh_request_body),
        'response_body_digest_match': fresh_metadata.get('response_body_sha256') == sha_bytes(fresh_body) and fresh_metadata.get('response_body_bytes') == len(fresh_body),
        'body_shape_match': fresh_body_json.get('object') == 'chat.completion' and fresh_body_json.get('model') == 'openai/gpt-6-luna' and isinstance(fresh_body_json.get('choices'), list) and len(fresh_body_json.get('choices')) == 1,
        'x_generation_id_matches_body_id': isinstance(fresh_header_map.get('x-generation-id'), str) and isinstance(fresh_body_json.get('id'), str) and fresh_header_map.get('x-generation-id') == fresh_body_json.get('id'),
        'request_id_absent_from_body_keys': not fresh_body_request_id_key_present,
        'request_id_absent_from_captured_headers': not fresh_request_id_header_present,
        'request_id_expose_token_not_misread_as_emission': 'request-id' in fresh_exposed_header_tokens and not fresh_request_id_header_present,
        'credential_like_headers_omitted': fresh_credential_headers_omitted,
        'boundary_match': fresh_metadata.get('boundary') == 'new raw-response-body capture only; credential-like headers are omitted; not evidence about historical preflights whose response bytes were never recorded',
    }
    if not all(fresh_checks.values()):
        problems.append('openrouter-preflight: fresh valid-key capture content mismatch')

    shape_metadata = strict(pre_root / 'producer-shape-2026-12-12/metadata.json')
    shape_body = (pre_root / 'producer-shape-2026-12-12/response-body.bin').read_bytes()
    shape_body_json = strict_bytes(shape_body)
    shape_request_body = (pre_root / 'producer-shape-2026-12-12/request-body.json').read_bytes()
    shape_script = (pre_root / 'producer-capture-openrouter-preflight.py').read_bytes()
    shape_script_text = shape_script.decode('utf-8')
    shape_header_map = {str(k).lower(): v for k, v in shape_metadata.get('response_headers', [])}
    shape_header_names = set(shape_header_map)
    shape_exposed_header_tokens = {x.strip().lower() for x in str(shape_header_map.get('access-control-expose-headers', '')).split(',')}
    shape_body_keys = sorted(shape_body_json)
    shape_body_request_id_key_present = any(str(key).lower() in forward_preflight.REQUEST_ID_BODY_KEYS for key in shape_body_json)
    shape_request_id_header_present = bool(shape_header_names & PREFLIGHT_REQUEST_ID_HEADERS)
    shape_credential_headers_omitted = not (shape_header_names & PREFLIGHT_SENSITIVE_HEADERS)
    forward_shape_inputs = []
    for capture_id in ['lane-c-round5-2026-12-10', 'prompt-round3-2026-12-10', 'lane-c-provenance-live-2026-12-11']:
        forward_metadata = strict(repo / 'evidence/openrouter-preflight-forward-capture' / capture_id / 'metadata.json')
        forward_shape_inputs.append(
            forward_metadata.get('attempts') == 1
            and forward_metadata.get('compatibility_dropped') == []
            and forward_metadata.get('base_url_host') == 'openrouter.ai'
            and forward_metadata.get('model') == 'openai/gpt-6-luna'
        )
    shape_checks = {
        'metadata_schema_match': shape_metadata.get('schema') == 'mumei-audit-consumer-pilot.openrouter-producer-shape-preflight-capture/v0',
        'metadata_exact_keys': set(shape_metadata) == PRODUCER_SHAPE_METADATA_KEYS,
        'http_200_ok': shape_metadata.get('http_status') == 200 and shape_metadata.get('http_reason') == 'OK',
        'endpoint_method_model_match': shape_metadata.get('endpoint') == 'https://openrouter.ai/api/v1/chat/completions' and shape_metadata.get('method') == 'POST' and shape_metadata.get('model') == 'openai/gpt-6-luna' and shape_metadata.get('temperature') == 0,
        'key_env_shape_match': shape_metadata.get('key_env') == 'OPENROUTER_API_KEY' and shape_metadata.get('key_present') is True,
        'request_shape_match': shape_metadata.get('request_shape') == 'producer-preflight-v0',
        'request_body_exact_producer_reconstruction': shape_request_body == expected_producer_shape_request_bytes(),
        'request_body_digest_match': shape_metadata.get('request_body_sha256') == sha_bytes(shape_request_body) and shape_metadata.get('request_body_bytes') == len(shape_request_body),
        'response_body_digest_match': shape_metadata.get('response_body_sha256') == sha_bytes(shape_body) and shape_metadata.get('response_body_bytes') == len(shape_body),
        'body_shape_match': shape_body_json.get('object') == 'chat.completion' and shape_body_json.get('model') == 'openai/gpt-6-luna' and isinstance(shape_body_json.get('choices'), list) and len(shape_body_json.get('choices')) == 1,
        'body_top_level_keys_exact': shape_body_keys == PRODUCER_SHAPE_BODY_KEYS,
        'x_generation_id_matches_body_id': isinstance(shape_header_map.get('x-generation-id'), str) and isinstance(shape_body_json.get('id'), str) and shape_header_map.get('x-generation-id') == shape_body_json.get('id'),
        'request_id_absent_from_body_keys': not shape_body_request_id_key_present,
        'request_id_absent_from_captured_headers': not shape_request_id_header_present,
        'request_id_expose_token_not_misread_as_emission': 'request-id' in shape_exposed_header_tokens and not shape_request_id_header_present,
        'credential_like_headers_omitted': shape_credential_headers_omitted,
        'boundary_match': shape_metadata.get('boundary') == PRODUCER_SHAPE_BOUNDARY,
        'producer_script_pin_match': sha_bytes(shape_script) == '876c3a9f5a956917bb49d0d07a2ab966c504e0f011d2b0f2d13fe51a6851eb03' and len(shape_script) == 7715,
        'producer_script_metadata_match': shape_metadata.get('producer_script_sha256') == sha_bytes(shape_script) and shape_metadata.get('producer_script_source') == {
            'repo': 'mumei-lang/mumei-demo',
            'commit': '9de2528ba8c35f75c58ce8b61b364975ffda7ca8',
            'path': 'scripts/capture_openrouter_preflight.py',
        },
        'producer_script_static_shape_exact': all(producer_script_static_shape_checks(shape_script_text).values()),
        'forward_captures_single_attempt_no_compatibility': all(forward_shape_inputs),
    }
    if not all(shape_checks.values()):
        problems.append('openrouter-preflight: producer-shape capture content mismatch')

    preflight = {
        'artifact_pins': pre_pins,
        'http_status': metadata.get('http_status'),
        'model': metadata.get('model'),
        'temperature': metadata.get('temperature'),
        'endpoint': metadata.get('endpoint'),
        'response_body_sha256': sha_bytes(body),
        'response_body_error': body_json.get('error', {}).get('message'),
        'raw_response_body_established_for_new_probe': True,
        'fresh_probe_http200_established': fresh_metadata.get('http_status') == 200,
        'failed_probe_http_status': metadata.get('http_status'),
        'fresh_probe_http_status': fresh_metadata.get('http_status'),
        'fresh_probe': {
            'capture_id': 'valid-openrouter-key-2026-12-11',
            'artifact_pins': {rel: pre_pins[rel] for rel in PREFLIGHT_PINS if rel.startswith('valid-openrouter-key-2026-12-11/')},
            'http_status': fresh_metadata.get('http_status'),
            'http_reason': fresh_metadata.get('http_reason'),
            'response_body_sha256': sha_bytes(fresh_body),
            'response_body_bytes': len(fresh_body),
            'body_top_level_keys': fresh_body_keys,
            'body_request_id_key_present': fresh_body_request_id_key_present,
            'captured_noncredential_header_names': sorted(fresh_header_names),
            'request_id_header_present': fresh_request_id_header_present,
            'expose_headers_request_id_token_present': 'request-id' in fresh_exposed_header_tokens,
            'x_generation_id_matches_body_id': fresh_checks['x_generation_id_matches_body_id'],
            'credential_like_headers_omitted': fresh_credential_headers_omitted,
            'checks': fresh_checks,
            'established': 'one fresh consumer-controlled direct-HTTP OpenRouter probe returned HTTP 200; neither the response-body top-level keys nor the captured non-credential response headers contain an emitted request-id/x-request-id header; request-id appears only as an Access-Control-Expose-Headers token',
            'not_established': 'single direct-HTTP probe with the pinned consumer request shape only; this consumer-minimal probe does not itself reproduce the producer request shape, and universal provider behavior, audit SDK exposure behavior, per-audit-call wire completeness, historical preflights, and cryptographic network authenticity remain unresolved',
        },
        'producer_shape_probe': {
            'capture_id': 'producer-shape-2026-12-12',
            'artifact_pins': {rel: pre_pins[rel] for rel in PREFLIGHT_PINS if rel.startswith('producer-shape-2026-12-12/') or rel == 'producer-capture-openrouter-preflight.py'},
            'http_status': shape_metadata.get('http_status'),
            'http_reason': shape_metadata.get('http_reason'),
            'request_body_sha256': sha_bytes(shape_request_body),
            'request_body_bytes': len(shape_request_body),
            'response_body_sha256': sha_bytes(shape_body),
            'response_body_bytes': len(shape_body),
            'body_top_level_keys': shape_body_keys,
            'body_request_id_key_present': shape_body_request_id_key_present,
            'captured_noncredential_header_names': sorted(shape_header_names),
            'request_id_header_present': shape_request_id_header_present,
            'expose_headers_request_id_token_present': 'request-id' in shape_exposed_header_tokens,
            'x_generation_id_matches_body_id': shape_checks['x_generation_id_matches_body_id'],
            'credential_like_headers_omitted': shape_credential_headers_omitted,
            'producer_script': {
                'path': 'producer-capture-openrouter-preflight.py',
                'static_shape_checks': producer_script_static_shape_checks(shape_script_text),
                'sha256': sha_bytes(shape_script),
                'bytes': len(shape_script),
                'source': shape_metadata.get('producer_script_source'),
            },
            'checks': shape_checks,
            'established': 'one fresh consumer-controlled direct-HTTP OpenRouter probe used the byte-pinned reconstructed producer preflight request shape and returned HTTP 200; neither the response-body top-level keys nor the captured non-credential response headers contain an emitted request-id/x-request-id header',
            'not_established': 'single direct-HTTP probe only; universal provider behavior, historical preflight network truth, audit SDK exposure behavior, per-audit-call wire completeness, and cryptographic network authenticity remain unresolved, so this narrows but does not close the request-ID absence cause',
        },
        'historical_lane_c_round4_http200': 'producer_reported_not_independently_byte_established',
        'historical_prompt_round2_http200': 'producer_reported_not_independently_byte_established',
        'credential_like_headers_omitted': not any(k.lower() in {'set-cookie', 'authorization', 'proxy-authorization', 'cookie', 'payment-receipt', 'payment-response', 'x-api-key'} for k, _v in metadata.get('response_headers', [])),
    }
    if metadata.get('http_status') != 401 or body_json.get('error', {}).get('message') != 'API key expired.' or not preflight['credential_like_headers_omitted']:
        problems.append('openrouter-preflight: capture content mismatch')

    forward_metric_path = repo / 'metrics/openrouter-preflight-forward-capture/v0.json'
    forward_metric = strict(forward_metric_path)
    forward_validation = forward_preflight.validate(repo, forward_metric_path)
    forward_pinlist = repo / 'evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256'
    forward_checks = {
        'validator_verified': forward_validation.get('outcome') == 'verified' and forward_validation.get('problems') == [],
        'metric_pin_match': (sha_file(forward_metric_path), len(forward_metric_path.read_bytes())) == ('0ebbe5ba7c3885dfde726c54064e97d80bfe8d161604268d264862087ff19362', 10995),
        'pinlist_pin_match': (sha_file(forward_pinlist), len(forward_pinlist.read_bytes())) == ('ce01a9c74db40c1e9c206f01da4256a85782c4e24edec24bb87c30f531528e77', 770),
        'capture_order_match': forward_metric.get('capture_order') == ['lane-c-round5-2026-12-10', 'prompt-round3-2026-12-10', 'lane-c-provenance-live-2026-12-11'],
        'capture_count_three': forward_metric.get('capture_count') == 3,
        'all_status_200': all(forward_metric['captures'][cid]['facts']['status'] == 200 for cid in forward_metric['capture_order']),
        'aggregate_consistency': all(forward_metric['aggregate'].values()),
        'historical_boundaries_preserved': forward_metric.get('historical_preflights') == {
            'lane_c_round4_http200': 'never_recorded_unrecoverable_producer_reported',
            'prompt_round2_http200': 'never_recorded_unrecoverable_producer_reported',
        },
        'request_id_unresolved': forward_metric.get('request_id_reading') == 'unresolved_provider_or_capture',
        'body_channel_partial_resolution': forward_metric.get('request_id_body_channel', {}).get('request_id_key_present') == [False, False, False] and forward_metric.get('request_id_body_channel', {}).get('id_is_response_id') == [True, True, True],
    }
    if not all(forward_checks.values()):
        problems.append('openrouter-preflight: forward capture integration mismatch')
    preflight['forward_capture'] = {
        'artifact': 'metrics/openrouter-preflight-forward-capture/v0.json',
        'sha256': sha_file(forward_metric_path),
        'bytes': len(forward_metric_path.read_bytes()),
        'pinlist_sha256': sha_file(forward_pinlist),
        'pinlist_bytes': len(forward_pinlist.read_bytes()),
        'checks': forward_checks,
        'capture_order': forward_metric['capture_order'],
        'capture_count': forward_metric['capture_count'],
        'http_statuses': [forward_metric['captures'][cid]['facts']['status'] for cid in forward_metric['capture_order']],
        'response_id_present': [forward_metric['captures'][cid]['facts']['response_id_present'] for cid in forward_metric['capture_order']],
        'request_id_present': [forward_metric['captures'][cid]['facts']['request_id_present'] for cid in forward_metric['capture_order']],
        'established': forward_metric['established'],
        'historical_preflights': forward_metric['historical_preflights'],
        'request_id_reading': forward_metric['request_id_reading'],
        'request_id_body_channel': forward_metric['request_id_body_channel'],
        'not_established': forward_metric['not_established'],
        'boundary': forward_metric['boundary'],
    }

    capture_metric_path = repo / 'metrics/llm-provenance-capture-static/v0.json'
    capture_metric = strict(capture_metric_path)
    capture_validation = capture_static.validate(repo, capture_metric_path)
    capture_pinlist = repo / 'evidence/mumei-agent-llm-provenance-capture/CONSUMER_PINLIST.sha256'
    capture_static_sections = capture_metric.get('static_analysis', {})
    capture_check_values = []
    for section in ['agent_config', 'llm_provenance', 'upstream_report']:
        capture_check_values.extend((capture_static_sections.get(section) or {}).values())
    capture_check_values.append(capture_static_sections.get('no_secret_shape_literals'))
    capture_checks = {
        'validator_verified': capture_validation.get('outcome') == 'verified' and capture_validation.get('problems') == [],
        'metric_pin_match': (sha_file(capture_metric_path), len(capture_metric_path.read_bytes())) == ('33f43d4207f6e271d901b8ba42b42e7f70153316b99270977e18c187bd1ae7e5', 4472),
        'pinlist_pin_match': (sha_file(capture_pinlist), len(capture_pinlist.read_bytes())) == ('f25989e2db12ee477bfa5561418071aab1449f2477e53052c9c3b482bb16ffb8', 412),
        'source_commit_match': capture_metric.get('source', {}).get('commit') == 'b0cd42a6d65469e655913cb3bcdac06797dd3d0c',
        'source_repo_match': capture_metric.get('source', {}).get('repo') == 'mumei-lang/mumei-agent',
        'request_id_header_names_match': capture_validation.get('inventory', {}).get('request_id_header_names') == ['x-request-id', 'request-id'],
        'static_checks_true': all(value is True for value in capture_check_values),
        'boundary_explicit': 'not live network evidence' in capture_metric.get('boundary', '') and 'not execution correctness proof' in capture_metric.get('boundary', ''),
    }
    if not all(capture_checks.values()):
        problems.append('llm provenance capture static integration mismatch')
    audit_llm_capture_path = {
        'artifact': 'metrics/llm-provenance-capture-static/v0.json',
        'sha256': sha_file(capture_metric_path),
        'bytes': len(capture_metric_path.read_bytes()),
        'pinlist_sha256': sha_file(capture_pinlist),
        'pinlist_bytes': len(capture_pinlist.read_bytes()),
        'checks': capture_checks,
        'source': capture_metric['source'],
        'established': capture_metric['established'],
        'not_established': capture_metric['not_established'],
        'boundary': capture_metric['boundary'],
    }

    schema_v2_metric_path = repo / 'metrics/lane-c-schema-v2-provenance-live/v0.json'
    schema_v2_metric = strict(schema_v2_metric_path)
    schema_v2_validation = schema_v2_live.validate(repo, schema_v2_metric_path)
    schema_v2_pinlist = repo / 'evidence/lane-c-schema-v2-provenance-live/CONSUMER_PINLIST.sha256'
    schema_v2_check_values = []
    for section in ['run_protocol', 'cache_policy', 'preflight', 'coverage_binding', 'audit', 'invocation', 'report']:
        schema_v2_check_values.extend((schema_v2_metric.get(section, {}).get('checks') or {}).values())
    for sidecar in schema_v2_metric.get('sidecars', {}).values():
        schema_v2_check_values.extend((sidecar.get('shape_checks') or {}).values())
        schema_v2_check_values.extend((sidecar.get('semantic_checks') or {}).values())
    schema_v2_checks = {
        'validator_verified': schema_v2_validation.get('outcome') == 'verified' and schema_v2_validation.get('problems') == [],
        'metric_pin_match': (sha_file(schema_v2_metric_path), len(schema_v2_metric_path.read_bytes())) == ('eceff2a49a0e5573ce1bcd2d0aa1ba6e7c293c0e04ba252013a9f83658b3a629', 14472),
        'pinlist_pin_match': (sha_file(schema_v2_pinlist), len(schema_v2_pinlist.read_bytes())) == ('4cd32b2149b102e5d4538988f90cb3550cbf5f4350ad1b6dd3e3d5bcbe2d3527', 1802),
        'source_commit_match': schema_v2_metric.get('source', {}).get('commit') == '20812652fd13adf93c67c148e5b20d92a00e12cd',
        'source_repo_match': schema_v2_metric.get('source', {}).get('repo') == 'mumei-lang/mumei-demo',
        'capture_state_summary_exact': schema_v2_metric.get('capture_state_summary') == {
            'observed_success_events_across_two_sidecars': 4,
            'per_sidecar_success_events': 2,
            'response_id_captured_across_two_sidecars': 4,
            'request_id_null_across_two_sidecars': 4,
            'state_counts': {'absent': 4, 'unobserved': 0, 'unambiguous': 0, 'conflict': 0, 'invalid': 0},
            'source_counts': {'none': 4, 'response_header': 0, 'sdk_fallback': 0},
            'header_name_rows': {'[]': 4, '[x-request-id]': 0, '[request-id]': 0, '[x-request-id,request-id]': 0},
            'null_only_capture_state_reading': 'all_null_absent',
        },
        'all_checks_true': all(value is True for value in schema_v2_check_values),
        'boundary_explicit': 'capture-path facts' in schema_v2_metric.get('boundary', '') and 'never wire truth' in schema_v2_metric.get('boundary', ''),
    }
    if not all(schema_v2_checks.values()):
        problems.append('schema v2 live provenance integration mismatch')
    schema_v2_live_provenance = {
        'artifact': 'metrics/lane-c-schema-v2-provenance-live/v0.json',
        'sha256': sha_file(schema_v2_metric_path),
        'bytes': len(schema_v2_metric_path.read_bytes()),
        'pinlist_sha256': sha_file(schema_v2_pinlist),
        'pinlist_bytes': len(schema_v2_pinlist.read_bytes()),
        'checks': schema_v2_checks,
        'source': schema_v2_metric['source'],
        'capture_state_summary': schema_v2_metric['capture_state_summary'],
        'established': schema_v2_metric['established'],
        'not_established': schema_v2_metric['not_established'],
        'boundary': schema_v2_metric['boundary'],
    }

    base_artifact = repo / 'evidence/domain-lint-baseline-recheck/llm-contract-openai__gpt-6-luna.measurement-input.json'
    base_pins = check_pinset(repo / 'evidence/domain-lint-baseline-recheck', {
        'llm-contract-openai__gpt-6-luna.measurement-input.json': ('4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50', 417201),
        'producer-correction-log.md': ('dd7191f657dbfed19ecaf61e3896e65dab41ee007ead09fac5b36f3587c4ef99', 4511),
        'producer-domain-lint-remeasurement.md': ('eb78fbb76ac034aa2c579dad0b1fab6bd97d75d7a3047863aecf86ec26828ab6', 2414),
        'producer-domain-shrinking-evidence-lint.md': ('e791e0319f2a2d38749ba7a9faac2fc0c143e8e505a5fc13d5bbe8273212d074', 3993),
    }, 'domain-lint-baseline', problems)
    recomputed = baseline.recompute(base_artifact)
    rule_doc = (repo / 'evidence/domain-lint-baseline-recheck/producer-domain-shrinking-evidence-lint.md').read_text()
    report_doc = (repo / 'evidence/domain-lint-baseline-recheck/producer-domain-lint-remeasurement.md').read_text()
    correction_doc = (repo / 'evidence/domain-lint-baseline-recheck/producer-correction-log.md').read_text()
    producer_doc_checks = {
        'pinned_rule_doc_present': 'count of buggy-proven rows\nflagged by domain evidence' in rule_doc,
        'raw_input_digest_doc_present': '4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50' in rule_doc,
        'reported_baseline_doc_present': 'Mean evidence-surviving: 0.67/71' in report_doc,
        'correction_not_established_doc_present': 'marked\n**not_established**' in correction_doc,
    }
    if not all(producer_doc_checks.values()):
        problems.append('domain-lint-baseline: producer document binding mismatch')
    domain_baseline = {
        'input_artifact_pin': base_pins['llm-contract-openai__gpt-6-luna.measurement-input.json'],
        'git_recovery': recomputed['input_artifact']['git_recovery'],
        'rounds': [
            {
                'round': row['round'],
                'raw_false_acceptance_ids': row['raw_false_acceptance_ids'],
                'raw_false_acceptance_count': row['raw_false_acceptance_count'],
                'rows_with_any_domain_evidence': row['rows_with_any_domain_evidence'],
                'presence_based_evidence_surviving_count': row['presence_based_evidence_surviving_count'],
            }
            for row in recomputed['rounds']
        ],
        'raw_false_acceptance_mean_per_71': recomputed['raw_false_acceptance_mean_per_71'],
        'presence_based_evidence_surviving_mean_per_71': recomputed['presence_based_evidence_surviving_mean_per_71'],
        'producer_reported_evidence_surviving_mean_per_71': recomputed['producer_reported_baseline']['evidence_surviving_mean_per_71'],
        'pinned_rule_evidence_surviving_mean_per_71': recomputed['pinned_rule_evidence_surviving_mean_per_71'],
        'pinned_presence_rule_established': True,
        'producer_report_rule_established': False,
        'baseline_0_67_byte_established': False,
        'corrected_presence_rule_baseline_0_byte_established': True,
        'producer_doc_checks': producer_doc_checks,
        'boundary_change': 'input bytes, raw rows and the pinned presence-rule baseline 0/71 are now byte-established; producer-reported 0.67/71 remains not_established because it uses an undocumented narrower relevance judgment and reported survivors have visible lint rows',
    }
    if [r['raw_false_acceptance_count'] for r in domain_baseline['rounds']] != [4, 4, 3] or [r['rows_with_any_domain_evidence'] for r in domain_baseline['rounds']] != [4, 4, 3]:
        problems.append('domain-lint-baseline: recomputation mismatch')

    result = {
        'schema': S,
        'exact_environment_replay': {
            'artifact_pins': exact_pins,
            'lanes': lanes,
            'total_rows': total_rows,
            'total_verified': total_verified,
            'environment': environment_checks,
            'established': 'behavioral normalized-transcript replay for 185/185 measured rows under the pinned source-rebuild executor and pinned z3 runtime',
            'not_established': {
                'original_executor_byte_authenticity': 'original executor bytes unavailable; rebuilt executor sha256 differs from the original pin',
                'original_full_stdout_bytes': 'row evidence stores normalized transcripts, not complete raw stdout bytes',
                'correctness_or_adequacy': 'never established by transcript replay',
            },
        },
        'prompt_round2_antecedent_vacuity': {
            'artifact_pins': vac_pins,
            'rounds': vac_rounds,
            'totals': totals,
            'producer_reported_totals': {'A': {'survived': 15, 'killed': 70}, 'B': {'survived': 14, 'killed': 53}},
            'producer_report_reproduced': not mismatches,
            'mismatches': mismatches,
            'determinism_control': determinism_control,
            'replay_environment': replay_env_checks,
            'established': 'new offline replay raw bytes are vendored and digest-pinned for all ten prompt-round2 benchmark artifacts',
            'not_established': 'original prompt-round2 mutation output bytes remain unrecoverable; operator implementation correctness and mutation completeness remain outside the boundary',
        },
        'openrouter_preflight': preflight,
        'audit_llm_capture_path': audit_llm_capture_path,
        'schema_v2_live_provenance': schema_v2_live_provenance,
        'domain_lint_baseline': domain_baseline,
        'remaining_not_established': [
            'historical Lane C round4 preflight HTTP 200 response bytes',
            'historical prompt round2 preflight HTTP 200 response bytes',
            'network authenticity / producer chain-of-custody for vendored forward preflight bytes',
            'per-audit-call wire completeness for audit LLM interactions',
            'request_id absence cause for pre-change audit captures (pinned post-change capture-path source statically reads both x-request-id and request-id prospectively; historical sidecars predate the change, and live provider emission plus per-audit-call wire completeness remain unresolved)',
            'wire-level request_id absence cause for schema-v2 measured audit calls (capture-path absent/none/empty-header rows are vendored for the measured success events, but provider non-emission and complete wire visibility remain unresolved)',
            'original prompt-round2 antecedent-vacuity mutation output bytes and producer table derivation',
            'producer-reported evidence-surviving baseline 0.67/71 as a byte-derived metric',
            'original iteration2 executor byte authenticity',
            'complete original verifier stdout bytes for iteration2 rows',
            'llm_request_id generation-to-measurement execution-log chain',
        ],
        'boundary': 'independent byte pinning, behavioral replay, offline mutation replay and syntactic recomputation only; never measurement truth, implementation correctness, semantic equivalence, adequacy, approval, productivity, or outcome-quality evidence',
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
            'exact_rows': [expected['exact_environment_replay']['total_verified'], expected['exact_environment_replay']['total_rows']],
            'vacuity_totals': expected['prompt_round2_antecedent_vacuity']['totals'],
            'preflight_status': expected['openrouter_preflight']['http_status'],
            'fresh_preflight_status': expected['openrouter_preflight']['fresh_probe_http_status'],
            'baseline_raw_fa': [row['raw_false_acceptance_count'] for row in expected['domain_lint_baseline']['rounds']],
            'schema_v2_null_only_reading': expected['schema_v2_live_provenance']['capture_state_summary']['null_only_capture_state_reading'],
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
