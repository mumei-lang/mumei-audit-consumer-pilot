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


def test_nonfinite_json_fails(tmp_path):
    path = tmp_path / 'x.json'
    path.write_text('{"schema": NaN}')
    assert v.validate(ROOT, path)['outcome'] == 'not_established'


def test_inventory():
    inventory = v.validate(ROOT, ART)['inventory']
    assert inventory['exact_rows'] == [185, 185]
    assert inventory['vacuity_totals']['A'] == {'killed': 79, 'survived': 18, 'invalid': 34}
    assert inventory['vacuity_totals']['B'] == {'killed': 61, 'survived': 16, 'invalid': 22}
    assert inventory['preflight_status'] == 401
    assert inventory['fresh_preflight_status'] == 200
    assert inventory['baseline_raw_fa'] == [4, 4, 3]
    assert inventory['schema_v2_null_only_reading'] == 'all_null_absent'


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
    assert data['fresh_probe_http200_established'] is True
    assert data['failed_probe_http_status'] == 401
    assert data['fresh_probe_http_status'] == 200
    assert data['historical_lane_c_round4_http200'] == 'producer_reported_not_independently_byte_established'
    assert data['historical_prompt_round2_http200'] == 'producer_reported_not_independently_byte_established'
    assert data['credential_like_headers_omitted'] is True


def test_fresh_probe_exact():
    data = metric()['openrouter_preflight']['fresh_probe']
    assert data['capture_id'] == 'valid-openrouter-key-2026-12-11'
    assert data['http_status'] == 200
    assert data['http_reason'] == 'OK'
    assert data['response_body_sha256'] == '1f95719b281c2c026b7915443ec7c1d8b6f6d3c8bc489acb7a849b2497ba4c3c'
    assert data['response_body_bytes'] == 3540
    assert data['body_top_level_keys'] == [
        'choices',
        'created',
        'id',
        'model',
        'object',
        'provider',
        'service_tier',
        'system_fingerprint',
        'usage',
    ]
    assert data['body_request_id_key_present'] is False
    assert data['request_id_header_present'] is False
    assert data['expose_headers_request_id_token_present'] is True
    assert data['x_generation_id_matches_body_id'] is True
    assert data['credential_like_headers_omitted'] is True
    assert len(data['captured_noncredential_header_names']) == 16
    assert 'request-id' not in data['captured_noncredential_header_names']
    assert 'x-request-id' not in data['captured_noncredential_header_names']
    assert all(data['checks'].values())
    assert data['checks']['request_id_expose_token_not_misread_as_emission'] is True
    assert 'single direct-HTTP probe with the pinned consumer request shape only' in data['not_established']
    assert 'does not itself reproduce the producer request shape' in data['not_established']
    assert 'per-audit-call wire completeness' in data['not_established']


def test_producer_shape_probe_exact():
    data = metric()['openrouter_preflight']['producer_shape_probe']
    assert data['capture_id'] == 'producer-shape-2026-12-12'
    assert data['http_status'] == 200
    assert data['http_reason'] == 'OK'
    assert data['request_body_sha256'] == 'ac81db4f02badd614df8edd70d93e176684163ede22b51ab15474887a91b5ce5'
    assert data['request_body_bytes'] == 233
    assert data['response_body_sha256'] == '3a61b9b1666cd4fbe4a30a4b8da373be7d0480a318363175ee73c9e57f852e6b'
    assert data['response_body_bytes'] == 3760
    assert data['body_top_level_keys'] == [
        'choices',
        'created',
        'id',
        'model',
        'object',
        'provider',
        'service_tier',
        'system_fingerprint',
        'usage',
    ]
    assert data['body_request_id_key_present'] is False
    assert data['request_id_header_present'] is False
    assert data['expose_headers_request_id_token_present'] is True
    assert data['x_generation_id_matches_body_id'] is True
    assert data['credential_like_headers_omitted'] is True
    assert len(data['captured_noncredential_header_names']) == 16
    assert 'request-id' not in data['captured_noncredential_header_names']
    assert 'x-request-id' not in data['captured_noncredential_header_names']
    assert data['producer_script']['path'] == 'producer-capture-openrouter-preflight.py'
    assert data['producer_script']['sha256'] == '876c3a9f5a956917bb49d0d07a2ab966c504e0f011d2b0f2d13fe51a6851eb03'
    assert data['producer_script']['bytes'] == 7715
    assert data['producer_script']['source'] == {
        'repo': 'mumei-lang/mumei-demo',
        'commit': '9de2528ba8c35f75c58ce8b61b364975ffda7ca8',
        'path': 'scripts/capture_openrouter_preflight.py',
    }
    assert set(data['producer_script']) == {'path', 'sha256', 'bytes', 'source', 'static_shape_checks'}
    assert len(data['checks']) == 21
    assert all(data['checks'].values())
    assert all(data['producer_script']['static_shape_checks'].values())
    assert data['producer_script']['static_shape_checks']['top_level_key_order_exact'] is True
    assert data['checks']['request_body_exact_producer_reconstruction'] is True
    assert data['checks']['forward_captures_single_attempt_no_compatibility'] is True
    assert 'byte-pinned reconstructed producer preflight request shape' in data['established']
    assert 'narrows but does not close the request-ID absence cause' in data['not_established']


def test_forward_preflight_integration():
    data = metric()['openrouter_preflight']['forward_capture']
    assert data['sha256'] == '0ebbe5ba7c3885dfde726c54064e97d80bfe8d161604268d264862087ff19362'
    assert data['bytes'] == 10995
    assert data['pinlist_sha256'] == 'ce01a9c74db40c1e9c206f01da4256a85782c4e24edec24bb87c30f531528e77'
    assert data['pinlist_bytes'] == 770
    assert all(data['checks'].values())
    assert data['capture_order'] == ['lane-c-round5-2026-12-10', 'prompt-round3-2026-12-10', 'lane-c-provenance-live-2026-12-11']
    assert data['capture_count'] == 3
    assert data['http_statuses'] == [200, 200, 200]
    assert data['response_id_present'] == [True, True, True]
    assert data['request_id_present'] == [False, False, False]
    assert data['request_id_reading'] == 'unresolved_provider_or_capture'
    assert data['request_id_body_channel']['request_id_key_present'] == [False, False, False]
    assert data['request_id_body_channel']['id_is_response_id'] == [True, True, True]
    assert data['request_id_body_channel']['body_top_level_keys'][0] == [
        'choices',
        'created',
        'id',
        'model',
        'object',
        'provider',
        'service_tier',
        'system_fingerprint',
        'usage',
    ]
    assert 'universal provider behavior' in data['request_id_body_channel']['not_established']
    assert data['checks']['body_channel_partial_resolution'] is True
    assert data['historical_preflights']['lane_c_round4_http200'] == 'never_recorded_unrecoverable_producer_reported'
    assert 'producer chain-of-custody remains a boundary' in data['boundary']
    assert 'not cryptographically prove' in data['not_established']['network_authenticity']


def test_audit_llm_capture_path_integration():
    data = metric()['audit_llm_capture_path']
    assert data['artifact'] == 'metrics/llm-provenance-capture-static/v0.json'
    assert data['sha256'] == '33f43d4207f6e271d901b8ba42b42e7f70153316b99270977e18c187bd1ae7e5'
    assert data['bytes'] == 4472
    assert data['pinlist_sha256'] == 'f25989e2db12ee477bfa5561418071aab1449f2477e53052c9c3b482bb16ffb8'
    assert data['pinlist_bytes'] == 412
    assert all(data['checks'].values())
    assert data['source']['repo'] == 'mumei-lang/mumei-agent'
    assert data['source']['commit'] == 'b0cd42a6d65469e655913cb3bcdac06797dd3d0c'
    assert 'x-request-id and request-id' in data['established']
    assert 'statically contains' in data['established']
    assert 'live provider emission of request-id or x-request-id in audit calls' in data['not_established']
    assert 'not live network evidence' in data['boundary']
    assert 'not execution correctness proof' in data['boundary']


def test_schema_v2_live_provenance_integration():
    data = metric()['schema_v2_live_provenance']
    assert data['artifact'] == 'metrics/lane-c-schema-v2-provenance-live/v0.json'
    assert data['sha256'] == 'eceff2a49a0e5573ce1bcd2d0aa1ba6e7c293c0e04ba252013a9f83658b3a629'
    assert data['bytes'] == 14472
    assert data['pinlist_sha256'] == '4cd32b2149b102e5d4538988f90cb3550cbf5f4350ad1b6dd3e3d5bcbe2d3527'
    assert data['pinlist_bytes'] == 1802
    assert all(data['checks'].values())
    assert data['source']['repo'] == 'mumei-lang/mumei-demo'
    assert data['source']['commit'] == '20812652fd13adf93c67c148e5b20d92a00e12cd'
    assert data['capture_state_summary']['state_counts'] == {'absent': 4, 'unobserved': 0, 'unambiguous': 0, 'conflict': 0, 'invalid': 0}
    assert data['capture_state_summary']['source_counts'] == {'none': 4, 'response_header': 0, 'sdk_fallback': 0}
    assert data['capture_state_summary']['null_only_capture_state_reading'] == 'all_null_absent'
    assert 'all four observed successful audit events' in data['established']
    assert 'capture state absent' in data['established']
    assert any('provider non-emission or any other wire-level cause' in item for item in data['not_established'])
    assert any('pre-change audit-call capture behavior' in item for item in data['not_established'])
    assert 'capture-path facts' in data['boundary']
    assert 'never wire truth' in data['boundary']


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
    assert not any('consumer-controlled OpenRouter HTTP 200 probe' in item for item in items)
    assert any('network authenticity / producer chain-of-custody' in item for item in items)
    assert any('per-audit-call wire completeness' in item for item in items)
    assert any('request_id absence cause for pre-change audit captures' in item and 'historical sidecars predate the change' in item for item in items)
    assert any('wire-level request_id absence cause for schema-v2 measured audit calls' in item and 'complete wire visibility remain unresolved' in item for item in items)


def test_exact_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['exact_environment_replay'].__setitem__('total_verified', 184))


def test_vacuity_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['prompt_round2_antecedent_vacuity']['totals']['A'].__setitem__('survived', 15))


def test_preflight_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight'].__setitem__('http_status', 200))


def test_forward_capture_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['forward_capture'].__setitem__('capture_count', 2))


def test_fresh_probe_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['fresh_probe'].__setitem__('request_id_header_present', True))


def test_fresh_probe_expose_token_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['fresh_probe'].__setitem__('expose_headers_request_id_token_present', False))


def test_fresh_probe_body_key_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['fresh_probe'].__setitem__('body_request_id_key_present', True))


def test_fresh_probe_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['fresh_probe'].__setitem__('not_established', 'provider behavior universally established'))


def test_producer_shape_request_id_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['producer_shape_probe'].__setitem__('request_id_header_present', True))


def test_producer_shape_reconstruction_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['producer_shape_probe']['checks'].__setitem__('request_body_exact_producer_reconstruction', False))


def test_producer_shape_static_check_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['producer_shape_probe']['producer_script']['static_shape_checks'].__setitem__('top_level_key_order_exact', False))


def test_producer_shape_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['producer_shape_probe'].__setitem__('not_established', 'request-ID absence cause closed'))


def test_forward_capture_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['forward_capture']['not_established'].__setitem__('network_authenticity', 'established'))


def test_forward_capture_body_channel_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['forward_capture']['request_id_body_channel'].__setitem__('request_id_key_present', [True, False, False]))


def test_forward_capture_body_channel_check_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['openrouter_preflight']['forward_capture']['checks'].__setitem__('body_channel_partial_resolution', False))


def test_capture_path_integration_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['audit_llm_capture_path']['checks'].__setitem__('static_checks_true', False))


def test_capture_path_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['audit_llm_capture_path'].__setitem__('boundary', 'live network evidence'))


def test_schema_v2_capture_summary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['schema_v2_live_provenance']['capture_state_summary']['state_counts'].__setitem__('absent', 3))


def test_schema_v2_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['schema_v2_live_provenance'].__setitem__('boundary', 'wire truth evidence'))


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
        'evidence/mumei-agent-llm-provenance-capture',
        'evidence/lane-c-schema-v2-provenance-live',
    ]:
        shutil.copytree(ROOT / rel, work / rel)
    for rel in ['metrics/independent-reverification-edge-reduction', 'metrics/openrouter-preflight-forward-capture', 'metrics/llm-provenance-capture-static', 'metrics/lane-c-schema-v2-provenance-live']:
        target = work / rel
        target.mkdir(parents=True)
    (work / 'metrics/independent-reverification-edge-reduction/v0.json').write_text(json.dumps(metric(), sort_keys=True))
    shutil.copy2(ROOT / 'metrics/openrouter-preflight-forward-capture/v0.json', work / 'metrics/openrouter-preflight-forward-capture/v0.json')
    shutil.copy2(ROOT / 'metrics/llm-provenance-capture-static/v0.json', work / 'metrics/llm-provenance-capture-static/v0.json')
    shutil.copy2(ROOT / 'metrics/lane-c-schema-v2-provenance-live/v0.json', work / 'metrics/lane-c-schema-v2-provenance-live/v0.json')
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


def test_producer_shape_request_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/openrouter-preflight-capture/producer-shape-2026-12-12/request-body.json'
    path.write_bytes(path.read_bytes() + b' ')
    assert v.validate(work, artifact)['problems']


def test_producer_shape_producer_script_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/openrouter-preflight-capture/producer-capture-openrouter-preflight.py'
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


def test_preflight_evidence_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/openrouter-preflight-capture/producer-shape-2026-12-12/request-body.json'
    outside = tmp_path / 'outside-request-body.json'
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_preflight_evidence_root_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    root = work / 'evidence/openrouter-preflight-capture'
    outside = tmp_path / 'outside-preflight-root'
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_preflight_pinlist_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / 'evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256'
    outside = tmp_path / 'outside-pinlist.sha256'
    outside.write_bytes(pinlist.read_bytes())
    pinlist.unlink()
    pinlist.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_preflight_pinlist_row_order_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / 'evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256'
    lines = pinlist.read_text().splitlines()
    pinlist.write_text('\n'.join(reversed(lines)) + '\n')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert any('pinlist byte identity mismatch' in problem for problem in result['problems'])


def test_preflight_pinlist_malformed_row_fails_closed(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / 'evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256'
    pinlist.write_text('not-a-valid-pinlist-row\n')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert any('malformed pinlist row' in problem for problem in result['problems'])


def test_preflight_pinlist_whitespace_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / 'evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256'
    pinlist.write_text(pinlist.read_text() + '\n')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert any('pinlist byte identity mismatch' in problem for problem in result['problems'])


def test_parent_evidence_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    evidence = work / 'evidence'
    outside = tmp_path / 'evidence-outside'
    shutil.copytree(evidence, outside)
    shutil.rmtree(evidence)
    evidence.symlink_to(outside, target_is_directory=True)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_forward_capture_evidence_symlink_rejected_by_edge(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/metadata.json'
    outside = tmp_path / 'outside-forward-metadata.json'
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_forward_capture_pinlist_symlink_rejected_by_edge(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / 'evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256'
    outside = tmp_path / 'outside-forward-pinlist.sha256'
    outside.write_bytes(pinlist.read_bytes())
    pinlist.unlink()
    pinlist.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_schema_v2_evidence_symlink_rejected_by_edge(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/lane-c-schema-v2-provenance-live/raw/preflight/response-body.bin'
    outside = tmp_path / 'outside-schema-response.bin'
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_llm_capture_evidence_symlink_rejected_by_edge(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/mumei-agent-llm-provenance-capture/agent/config.py'
    outside = tmp_path / 'outside-config.py'
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_forward_capture_raw_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/response-body.bin'
    path.write_bytes(path.read_bytes() + b' ')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_capture_static_raw_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/mumei-agent-llm-provenance-capture/agent/config.py'
    path.write_bytes(path.read_bytes() + b' ')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_schema_v2_raw_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/lane-c-schema-v2-provenance-live/raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl'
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
    sensitive = {'authorization', 'proxy-authorization', 'set-cookie', 'cookie', 'payment-receipt', 'payment-response', 'x-api-key'}
    for capture in ['org-key-2026-12-10', 'valid-openrouter-key-2026-12-11', 'producer-shape-2026-12-12']:
        metadata = json.loads((ROOT / 'evidence/openrouter-preflight-capture' / capture / 'metadata.json').read_text())
        header_names = {k.lower() for k, _v in metadata['response_headers']}
        assert not sensitive & header_names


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
    doc = (ROOT / 'docs/analysis/2026-12-11-independent-reverification-edge-final-integration.md').read_text()
    exact_pins = {
        'metrics/independent-reverification-edge-reduction/v0.json': ('f686d9212a1abb8d19f6d48d7b593739cafd414538a5ff8495b30e60191b3b8c', 21704),
        'metrics/consumer-trust-report/v1.json': ('f2ba4f648894577b8c27d765713b6a48afb75016b5ec0a72e60eeb006b44f107', 34686),
        'metrics/openrouter-preflight-forward-capture/v0.json': ('c1c23ab5231f83e3e512e7d891a943ddffd6fae86870c578e8b51ede4b3c5555', 8523),
        'evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256': ('ce01a9c74db40c1e9c206f01da4256a85782c4e24edec24bb87c30f531528e77', 770),
        'scripts/validate_independent_reverification_edge_reduction.py': ('a752d104acf982d761c93dc39cd1c78ef677c25eb5a079f405b37183ed8f2a2b', 25849),
        'scripts/build_consumer_trust_report_v1.py': ('83245e511e5d05c33bdea8cfcbcc8cc8ff45c5bf0c8e48404f241d358d283e10', 9319),
        'docs/analysis/2026-12-11-openrouter-preflight-forward-capture-final-state.md': ('9ffe7ec97cd944f4016ed4737d5fe42261acd914c5bc5359b8d89ef7aa7395fe', 5390),
    }
    for rel, (digest, size) in exact_pins.items():
        assert f'| `{rel}` | `{digest}` | {size} |' in doc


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


def test_exact_producer_shape_doc_digest_pins():
    doc = (ROOT / 'docs/analysis/2026-12-12-openrouter-exact-producer-shape-probe.md').read_text()
    immutable_pins = {
        'evidence/openrouter-preflight-capture/producer-capture-openrouter-preflight.py': ('876c3a9f5a956917bb49d0d07a2ab966c504e0f011d2b0f2d13fe51a6851eb03', 7715),
        'evidence/openrouter-preflight-capture/producer-shape-2026-12-12/metadata.json': ('e8001face087727304e5221b0bdc780e36f1ffb004ce7d534c0560434bb7be88', 2756),
        'evidence/openrouter-preflight-capture/producer-shape-2026-12-12/request-body.json': ('ac81db4f02badd614df8edd70d93e176684163ede22b51ab15474887a91b5ce5', 233),
        'evidence/openrouter-preflight-capture/producer-shape-2026-12-12/response-body.bin': ('3a61b9b1666cd4fbe4a30a4b8da373be7d0480a318363175ee73c9e57f852e6b', 3760),
    }
    rolling_pins = {
        'evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256': ('c99276498cd042944cf9be2709463a54bc352d9beb27dc39acedb861da688ecc', 1118),
        'metrics/independent-reverification-edge-reduction/v0.json': ('348777794d833c41aa1d72f3939b4404e78e01364385baf3182b39f1bad88ccc', 38409),
        'metrics/consumer-trust-report/v1.json': ('965a9a9c6d8dd6585252010c065ee8dedcadde28d0a4b2902d1b54660db745e3', 34686),
        'metrics/acceptance-vocabulary-audit/v0.json': ('46f36e5f046b3234adc53a8d1e9f93f34275c7040ae667e1b9b197c819b8564f', 88952),
        'scripts/capture_openrouter_preflight.py': ('fa9e03246dd6d70f9112acf24c547a12f6d947993a9dbf4bd4c619c1d4edeb3d', 6489),
        'scripts/validate_independent_reverification_edge_reduction.py': ('e6f65f4ea6c062e842b5e8c55ccbc3ca364256a60314bfc4d9a23e65f69b00f4', 53864),
        'scripts/evidence_containment.py': ('d6036048918650506baf7a4df5088b2c0816921c0fabab37e3309c9a9f4b40cd', 2248),
        'scripts/validate_openrouter_preflight_forward_capture.py': ('f578769612779b7e544b6a130f1402d5977cd680ff47c75f8f6d35944dab8209', 18332),
        'scripts/validate_lane_c_schema_v2_provenance_live.py': ('e5ff7e23a886647e3a5ee94bcfc7291bc67ed5e9538a5b7e440c9d93cff6a289', 34309),
        'scripts/validate_llm_provenance_capture_static.py': ('88fc32a0bc93d56a408ca790a70cc89dbdabe8b1e0d8e5b0c4410d8f4066ca7d', 17293),
    }
    import hashlib
    for rel, (digest, size) in immutable_pins.items():
        assert f'| `{rel}` | `{digest}` | {size} |' in doc
        raw = (ROOT / rel).read_bytes()
        assert (hashlib.sha256(raw).hexdigest(), len(raw)) == (digest, size)
    for rel, (digest, size) in rolling_pins.items():
        assert f'| `{rel}` | `{digest}` | {size} |' in doc
        assert (ROOT / rel).is_file()
    assert 'historical context for this report, not a requirement that future rolling' in doc
    assert 'hard-pins the current byte identity of its direct evidence pinlists' in doc


def test_exact_producer_shape_doc_boundary():
    text = ' '.join((ROOT / 'docs/analysis/2026-12-12-openrouter-exact-producer-shape-probe.md').read_text().split())
    for phrase in [
        'exactly one newly captured consumer-controlled',
        'not an audit-quality measurement',
        'does not prove that any historical network peer actually received',
        'no request ID appeared in either the response-body top-level keys or the captured non-credential response headers',
        'not cryptographic proof of network truth',
        'does not close the pre-change audit-capture or schema-v2 audit-call request-ID residual items',
        'never correctness, approval, production-acceptance, or universal provider-behavior claims',
    ]:
        assert phrase in text


def test_workflow_coverage():
    text = (ROOT / '.github/workflows/consumer-semantics.yml').read_text()
    assert 'scripts/validate_independent_reverification_edge_reduction.py' in text
    assert 'scripts/evidence_containment.py' in text
    assert 'tests/test_independent_reverification_edge_reduction.py' in text
    assert 'metrics/independent-reverification-edge-reduction/**' in text
    assert 'docs/analysis/2026-12-10-independent-reverification-edge-reduction.md' in text
    assert 'docs/analysis/2026-12-11-independent-reverification-edge-final-integration.md' in text
    assert 'docs/analysis/2026-12-12-openrouter-exact-producer-shape-probe.md' in text
    assert 'tests/test_capture_openrouter_preflight.py' in text
