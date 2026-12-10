import json
import shutil
from pathlib import Path

import scripts.recompute_domain_lint_baseline as baseline
import scripts.validate_independent_reverification_edge_reduction as v

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'metrics/independent-reverification-edge-reduction/v0.json'


def metric():
    return json.loads(ART.read_text())


def write(tmp, data):
    path = tmp / 'x.json'
    path.write_text(json.dumps(data, sort_keys=True))
    return path


def mismatch(tmp, mutate):
    data = metric()
    mutate(data)
    result = v.validate(ROOT, write(tmp, data))
    return result['outcome'] == 'not_established' and 'independent recomputation mismatch' in result['problems']


def test_valid():
    result = v.validate(ROOT, ART)
    assert result['outcome'] == 'verified', result['problems']


def test_inventory():
    inventory = v.validate(ROOT, ART)['inventory']
    assert inventory['exact_rows'] == [185, 185]
    assert inventory['vacuity_totals']['A'] == {'killed': 79, 'survived': 18, 'invalid': 34}
    assert inventory['vacuity_totals']['B'] == {'killed': 61, 'survived': 16, 'invalid': 22}
    assert inventory['preflight_status'] == 401
    assert inventory['baseline_raw_fa'] == [4, 4, 3]


def test_exact_environment_counts():
    data = metric()['exact_environment_replay']
    assert [(data['lanes'][name]['rows'], data['lanes'][name]['verified']) for name in ['round4', 'round5', 'round6', 'round7-naturalistic', 'round7-protection']] == [(34, 34), (31, 31), (31, 31), (60, 60), (29, 29)]
    assert data['total_rows'] == data['total_verified'] == 185
    assert all(row['pin_match'] and row['pinlist_match'] for row in data['artifact_pins'].values())


def test_exact_environment_boundary():
    env = metric()['exact_environment_replay']['environment']
    assert env['z3_pin_match'] is True
    assert env['executor_source_commit_match'] is True
    assert env['executor_byte_identity_to_original_false'] is True
    assert env['original_executor_bytes_unavailable'] is True
    assert env['executor_sha256'] == '152eff866d129c284bd147221274702a4c7cb5e476768298d11e9f0774d5ffe0'
    assert 'original executor bytes unavailable' in metric()['exact_environment_replay']['not_established']['original_executor_byte_authenticity']


def test_vacuity_report_mismatch_precise():
    data = metric()['prompt_round2_antecedent_vacuity']
    assert data['producer_report_reproduced'] is False
    assert data['producer_reported_totals'] == {'A': {'survived': 15, 'killed': 70}, 'B': {'survived': 14, 'killed': 53}}
    assert data['totals']['A']['survived'] == 18 and data['totals']['A']['killed'] == 79
    assert data['totals']['B']['survived'] == 16 and data['totals']['B']['killed'] == 61
    assert len(data['mismatches']) == 7
    assert data['determinism_control']['matches_historical_replication_pin'] is True


def test_vacuity_bindings():
    data = metric()['prompt_round2_antecedent_vacuity']
    for round_data in data['rounds'].values():
        for arm_data in round_data.values():
            assert all(arm_data['binding'].values())
    assert all(row['pin_match'] and row['pinlist_match'] for row in data['artifact_pins'].values())
    assert all(data['replay_environment'].values())


def test_domain_baseline_metrics_file_exactly_matches_recompute(monkeypatch):
    monkeypatch.chdir(ROOT)
    artifact = Path('evidence/domain-lint-baseline-recheck/llm-contract-openai__gpt-6-luna.measurement-input.json')
    recomputed = baseline.recompute(artifact)
    committed = json.loads((ROOT / 'metrics/domain-lint-baseline-recheck/v0.json').read_text())
    assert committed == recomputed


def test_preflight_boundary():
    data = metric()['openrouter_preflight']
    assert data['http_status'] == 401
    assert data['response_body_error'] == 'API key expired.'
    assert data['fresh_probe_http200_established'] is False
    assert data['historical_lane_c_round4_http200'] == 'producer_reported_not_independently_byte_established'
    assert data['historical_prompt_round2_http200'] == 'producer_reported_not_independently_byte_established'
    assert data['credential_like_headers_omitted'] is True


def test_forward_preflight_integration():
    data = metric()['openrouter_preflight']['forward_capture']
    assert data['sha256'] == 'c1c23ab5231f83e3e512e7d891a943ddffd6fae86870c578e8b51ede4b3c5555'
    assert data['bytes'] == 8523
    assert data['pinlist_sha256'] == 'ce01a9c74db40c1e9c206f01da4256a85782c4e24edec24bb87c30f531528e77'
    assert data['pinlist_bytes'] == 770
    assert all(data['checks'].values())
    assert data['capture_order'] == ['lane-c-round5-2026-12-10', 'prompt-round3-2026-12-10', 'lane-c-provenance-live-2026-12-11']
    assert data['capture_count'] == 3
    assert data['http_statuses'] == [200, 200, 200]
    assert data['response_id_present'] == [True, True, True]
    assert data['request_id_present'] == [False, False, False]
    assert data['request_id_reading'] == 'unresolved_provider_or_capture'
    assert data['historical_preflights']['lane_c_round4_http200'] == 'never_recorded_unrecoverable_producer_reported'
    assert 'producer chain-of-custody remains a boundary' in data['boundary']
    assert 'not cryptographically prove' in data['not_established']['network_authenticity']


def test_domain_baseline_boundary():
    data = metric()['domain_lint_baseline']
    assert [row['raw_false_acceptance_count'] for row in data['rounds']] == [4, 4, 3]
    assert [row['rows_with_any_domain_evidence'] for row in data['rounds']] == [4, 4, 3]
    assert data['presence_based_evidence_surviving_mean_per_71'] == 0
    assert data['producer_reported_evidence_surviving_mean_per_71'] == 2 / 3
    assert data['baseline_0_67_byte_established'] is False
    assert data['pinned_presence_rule_established'] is True
    assert data['producer_report_rule_established'] is False
    assert data['corrected_presence_rule_baseline_0_byte_established'] is True
    assert data['pinned_rule_evidence_surviving_mean_per_71'] == 0
    assert all(data['producer_doc_checks'].values())
    assert data['git_recovery']['git_blob_sha1'] == '452c3793f40c09b6eca7a7d3b5c580cea188dbb6'


def test_remaining_not_established_exact():
    items = metric()['remaining_not_established']
    assert len(items) == 11
    assert any('llm_request_id' in item for item in items)
    assert any('0.67/71' in item for item in items)
    assert any('consumer-controlled OpenRouter HTTP 200 probe' in item and 'HTTP 401' in item for item in items)
    assert any('network authenticity / producer chain-of-custody' in item for item in items)
    assert any('per-audit-call wire completeness' in item for item in items)
    assert any('request_id absence cause' in item for item in items)


def test_exact_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['exact_environment_replay'].__setitem__('total_verified', 184))


def test_vacuity_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['prompt_round2_antecedent_vacuity']['totals']['A'].__setitem__('survived', 15))


def test_preflight_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight'].__setitem__('http_status', 200))


def test_forward_capture_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['forward_capture'].__setitem__('capture_count', 2))


def test_forward_capture_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['forward_capture']['not_established'].__setitem__('network_authenticity', 'established'))


def test_baseline_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['domain_lint_baseline'].__setitem__('baseline_0_67_byte_established', True))


def test_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__('boundary', 'correctness evidence'))


def test_duplicate_key_rejected(tmp_path):
    path = tmp_path / 'dup.json'
    path.write_text('{"schema":1,"schema":2}')
    assert v.validate(ROOT, path)['outcome'] == 'not_established'


def test_invalid_json_not_established(tmp_path):
    path = tmp_path / 'bad.json'
    path.write_text('{bad')
    assert v.validate(ROOT, path)['outcome'] == 'not_established'


def copy_evidence(tmp):
    work = tmp / 'repo'
    for rel in [
        'evidence/iteration2-exact-environment-replay',
        'evidence/prompt-round2-antecedent-vacuity-recheck',
        'evidence/openrouter-preflight-capture',
        'evidence/openrouter-preflight-forward-capture',
        'evidence/domain-lint-baseline-recheck',
    ]:
        shutil.copytree(ROOT / rel, work / rel)
    for rel in ['metrics/independent-reverification-edge-reduction', 'metrics/openrouter-preflight-forward-capture']:
        target = work / rel
        target.mkdir(parents=True)
    (work / 'metrics/independent-reverification-edge-reduction/v0.json').write_text(json.dumps(metric(), sort_keys=True))
    shutil.copy2(ROOT / 'metrics/openrouter-preflight-forward-capture/v0.json', work / 'metrics/openrouter-preflight-forward-capture/v0.json')
    artifact = work / 'metrics/independent-reverification-edge-reduction/v0.json'
    assert v.validate(work, artifact)['outcome'] == 'verified'
    return work, artifact


def test_exact_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/iteration2-exact-environment-replay/round4.json'
    path.write_bytes(path.read_bytes() + b' ')
    assert v.validate(work, artifact)['problems']


def test_vacuity_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/prompt-round2-antecedent-vacuity-recheck/raw/round1-armA.json'
    path.write_bytes(path.read_bytes() + b' ')
    assert v.validate(work, artifact)['problems']


def test_preflight_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/openrouter-preflight-capture/org-key-2026-12-10/response-body.bin'
    path.write_bytes(path.read_bytes() + b' ')
    assert v.validate(work, artifact)['problems']


def test_baseline_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/domain-lint-baseline-recheck/llm-contract-openai__gpt-6-luna.measurement-input.json'
    path.write_bytes(path.read_bytes() + b' ')
    assert v.validate(work, artifact)['problems']


def test_missing_pinlist_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    (work / 'evidence/prompt-round2-antecedent-vacuity-recheck/CONSUMER_PINLIST.sha256').unlink()
    assert v.validate(work, artifact)['problems']


def test_forward_capture_raw_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/response-body.bin'
    path.write_bytes(path.read_bytes() + b' ')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_nested_pinlist_name_is_not_escape_hole(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    nested = work / 'evidence/prompt-round2-antecedent-vacuity-recheck/nested'
    nested.mkdir()
    (nested / 'CONSUMER_PINLIST.sha256').write_text('junk')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert any('pinlist file set mismatch' in problem for problem in result['problems'])


def test_evidence_has_no_secret_or_cookie_material():
    for root in ['evidence/openrouter-preflight-capture']:
        for path in (ROOT / root).rglob('*'):
            if path.is_file():
                data = path.read_bytes()
                assert b'sk-' not in data
                assert b'__cf_bm' not in data
                assert b'set-cookie' not in data.lower()
    metadata = json.loads((ROOT / 'evidence/openrouter-preflight-capture/org-key-2026-12-10/metadata.json').read_text())
    header_names = {k.lower() for k, _v in metadata['response_headers']}
    assert not {'authorization', 'proxy-authorization', 'set-cookie', 'cookie', 'payment-receipt', 'payment-response', 'x-api-key'} & header_names


def test_analysis_doc_pins_and_commands():
    text = (ROOT / 'docs/analysis/2026-12-10-independent-reverification-edge-reduction.md').read_text()
    for digest in [
        '7e4d33f76a679e164772b7873aa31280be982c4fe8767bd72b1bb18030581bd3',
        '5112f0aad237fcea834406f60b0c8c6981b1e872d4fe1cf1cbb2da6a55c9b0fb',
        '974194a4844daee103f1eb9c501cd130978252ca65ea74742abd314142b8563a',
        '4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50',
    ]:
        assert digest in text
    assert 'python3 scripts/replay_iteration2_exact_environment.py' in text
    assert 'python3 scripts/measure_negative_domain_mutation.py' in text
    assert 'python3 scripts/recompute_domain_lint_baseline.py' in text
    assert 'Exact remaining `not_established` list' in text




def test_final_integration_addendum_digest_pins():
    import hashlib
    doc = (ROOT / 'docs/analysis/2026-12-11-independent-reverification-edge-final-integration.md').read_text()
    for rel in [
        'metrics/independent-reverification-edge-reduction/v0.json',
        'metrics/consumer-trust-report/v1.json',
        'metrics/openrouter-preflight-forward-capture/v0.json',
        'evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256',
        'scripts/validate_independent_reverification_edge_reduction.py',
        'scripts/build_consumer_trust_report_v1.py',
        'docs/analysis/2026-12-11-openrouter-preflight-forward-capture-final-state.md',
    ]:
        data = (ROOT / rel).read_bytes()
        assert hashlib.sha256(data).hexdigest() in doc
        assert str(len(data)) in doc


def test_final_integration_addendum_boundary():
    text = ' '.join((ROOT / 'docs/analysis/2026-12-11-independent-reverification-edge-final-integration.md').read_text().split())
    for phrase in [
        'edge **reduction**, not complete erasure',
        'producer-captured** bytes',
        'do not cryptographically establish network authenticity',
        'not per-audit-call wire evidence',
        'never recorded and remain unrecoverable',
        '`fully_closed_without_residual_boundary` remains zero',
        'does not establish measurement truth',
    ]:
        assert phrase in text
    assert 'current fresh consumer-controlled OpenRouter HTTP 200 probe' in text


def test_workflow_coverage():
    text = (ROOT / '.github/workflows/consumer-semantics.yml').read_text()
    assert 'scripts/validate_independent_reverification_edge_reduction.py' in text
    assert 'tests/test_independent_reverification_edge_reduction.py' in text
    assert 'metrics/independent-reverification-edge-reduction/**' in text
    assert 'docs/analysis/2026-12-10-independent-reverification-edge-reduction.md' in text
    assert 'docs/analysis/2026-12-11-independent-reverification-edge-final-integration.md' in text
