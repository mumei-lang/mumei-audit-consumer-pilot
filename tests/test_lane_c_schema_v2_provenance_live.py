import hashlib
import json
import shutil
from pathlib import Path

import scripts.validate_lane_c_schema_v2_provenance_live as v

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'metrics/lane-c-schema-v2-provenance-live/v0.json'
EVIDENCE = ROOT / 'evidence/lane-c-schema-v2-provenance-live'
SIDECAR = EVIDENCE / 'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl'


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
    assert inventory == {
        'file_count': 15,
        'observed_success_events_across_two_sidecars': 4,
        'per_sidecar_success_events': 2,
        'null_only_capture_state_reading': 'all_null_absent',
        'source_commit': '20812652fd13adf93c67c148e5b20d92a00e12cd',
    }


def test_artifact_pins_exact():
    pins = metric()['artifact_pins']
    assert len(pins) == 15
    assert set(pins) == {
        'docs/2026-12-11-lane-c-schema-v2-provenance-validation-preregistration.md',
        'docs/2026-12-11-lane-c-schema-v2-provenance-validation.md',
        'raw/artifacts/specimens/python/py-05-intutils/audit.json',
        'raw/artifacts/specimens/python/py-05-intutils/audit.md',
        'raw/artifacts/specimens/python/py-05-intutils/coverage.json',
        'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl',
        'raw/artifacts/specimens/python/py-05-intutils/llm-provenance.markdown.jsonl',
        'raw/cache-policy.json',
        'raw/invocations/specimens/python/py-05-intutils/attempt-01.stderr',
        'raw/invocations/specimens/python/py-05-intutils/attempt-01.stdout',
        'raw/invocations/specimens/python/py-05-intutils/attempts.jsonl',
        'raw/preflight/metadata.json',
        'raw/preflight/response-body.bin',
        'raw/run.json',
        'source-manifest.json',
    }
    assert all(row['pin_match'] and row['pinlist_match'] for row in pins.values())
    assert all(row['git_blob_match'] is True for rel, row in pins.items() if rel != 'source-manifest.json')
    assert pins['source-manifest.json']['git_blob_match'] is None


def test_source_provenance_exact():
    source = metric()['source']
    assert source['repo'] == 'mumei-lang/mumei-demo'
    assert source['commit'] == '20812652fd13adf93c67c148e5b20d92a00e12cd'
    assert source['pull_requests'] == [842, 843, 844]
    assert all(source['manifest'].values())


def test_sidecar_capture_facts_exact():
    sidecars = metric()['sidecars']
    assert set(sidecars) == {'audit.json', 'audit.md'}
    expected = {
        'audit.json': ('04d72105ea1d4c9988f333e5769a6fc3', ['gen-1796971463-P85gXEaS7MBh1eIzQ8RA', 'gen-1796971467-yASRXRWpnDyE3eUE7Dld']),
        'audit.md': ('8f50dd44978f442c9f70824724d61f4b', ['gen-1796971477-6p32Y0v6dS0Iqaht9Nn1', 'gen-1796971480-wJKcwJ44w0urRRFbfgg7']),
    }
    for output, (run_id, response_ids) in expected.items():
        data = sidecars[output]
        assert data['run_id'] == run_id
        assert data['facts']['response_ids'] == response_ids
        assert data['facts']['request_ids'] == [None, None]
        assert data['facts']['capture_states'] == ['absent', 'absent']
        assert data['facts']['capture_sources'] == ['none', 'none']
        assert data['facts']['header_name_rows'] == [[], []]
        assert data['facts']['success_count'] == 2
        assert data['facts']['error_count'] == 0
        assert data['null_only_capture_state_reading'] == 'all_null_absent'
        assert all(data['shape_checks'].values())
        assert all(data['semantic_checks'].values())


def test_capture_state_summary_exact():
    summary = metric()['capture_state_summary']
    assert summary['observed_success_events_across_two_sidecars'] == 4
    assert summary['per_sidecar_success_events'] == 2
    assert summary['response_id_captured_across_two_sidecars'] == 4
    assert summary['request_id_null_across_two_sidecars'] == 4
    assert summary['state_counts'] == {'absent': 4, 'unobserved': 0, 'unambiguous': 0, 'conflict': 0, 'invalid': 0}
    assert summary['source_counts'] == {'none': 4, 'response_header': 0, 'sdk_fallback': 0}
    assert summary['header_name_rows']['[]'] == 4
    assert summary['null_only_capture_state_reading'] == 'all_null_absent'


def test_coverage_binding_exact():
    binding = metric()['coverage_binding']
    assert all(binding['checks'].values())
    rows = binding['artifacts']
    assert rows['audit.json']['row']['sha256'] == '7bf54b00890168af93dac09e7b1ac7497da3155f875ab9fc006e7b66b0a7829e'
    assert rows['audit.md']['row']['sha256'] == 'ccc1bff6994fb6bec24ef707b5f76c9aabfcc01fb73455890508c35d9885e9b9'
    assert rows['audit.json']['row']['run_id'] == '04d72105ea1d4c9988f333e5769a6fc3'
    assert rows['audit.md']['row']['run_id'] == '8f50dd44978f442c9f70824724d61f4b'
    assert all(all(row['checks'].values()) for row in rows.values())


def test_protocol_cache_preflight_audit_invocation_checks():
    data = metric()
    assert data['run_protocol']['measurement_input_commit'] == 'a6b10a8d5369f830b2e61e3be2fe7392ce031d4d'
    assert data['run_protocol']['mumei_agent_commit'] == '4bd93e39687621f74a34ffe72ec00b2a803249f3'
    assert data['run_protocol']['llm_provenance_schema_version'] == 2
    assert all(data['run_protocol']['checks'].values())
    assert all(data['cache_policy']['checks'].values())
    assert data['preflight']['status'] == 200
    assert data['preflight']['response_id_present'] is True
    assert data['preflight']['request_id_present'] is False
    assert all(data['preflight']['checks'].values())
    assert data['audit']['llm_usage'] == {'calls': 2, 'prompt_tokens': 3946, 'completion_tokens': 1745, 'total_tokens': 5691}
    assert all(data['audit']['checks'].values())
    assert data['invocation']['attempt_count'] == 1
    assert all(data['invocation']['checks'].values())
    assert all(data['report']['checks'].values())


def test_boundary_exact():
    data = metric()
    assert 'all four observed successful audit events' in data['established']
    assert 'byte-consistent' in data['established']
    assert any('provider non-emission' in item for item in data['not_established'])
    assert any('complete wire visibility' in item for item in data['not_established'])
    assert any('pre-change audit-call capture behavior' in item for item in data['not_established'])
    assert any('production acceptance' in item for item in data['not_established'])
    assert 'capture-path facts' in data['boundary']
    assert 'never wire truth' in data['boundary']
    assert 'implementation correctness proof' in data['boundary']
    assert 'provider-behavior proof' in data['boundary']
    assert 'production-acceptance evidence' in data['boundary']


def test_capture_state_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['capture_state_summary']['state_counts'].__setitem__('absent', 3))


def test_sidecar_response_id_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['sidecars']['audit.json']['facts']['response_ids'].__setitem__(0, None))


def test_binding_digest_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['coverage_binding']['artifacts']['audit.json']['row'].__setitem__('sha256', '0' * 64))


def test_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__('boundary', 'wire truth evidence'))


def test_established_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__('established', 'provider non-emission established'))


def test_source_commit_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['source'].__setitem__('commit', '0' * 40))


def test_nonfinite_json_fails(tmp_path):
    path = tmp_path / 'x.json'
    path.write_text('{"schema": NaN}')
    assert v.validate(ROOT, path)['outcome'] == 'not_established'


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
    shutil.copytree(EVIDENCE, work / 'evidence/lane-c-schema-v2-provenance-live')
    (work / 'metrics/lane-c-schema-v2-provenance-live').mkdir(parents=True)
    artifact = work / 'metrics/lane-c-schema-v2-provenance-live/v0.json'
    shutil.copy2(ART, artifact)
    assert v.validate(work, artifact)['outcome'] == 'verified'
    return work, artifact


def test_evidence_file_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/lane-c-schema-v2-provenance-live/raw/preflight/response-body.bin'
    outside = tmp_path / 'outside-response.bin'
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_evidence_root_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    root = work / 'evidence/lane-c-schema-v2-provenance-live'
    outside = tmp_path / 'outside-evidence-root'
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_pinlist_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / 'evidence/lane-c-schema-v2-provenance-live/CONSUMER_PINLIST.sha256'
    outside = tmp_path / 'outside-pinlist.sha256'
    outside.write_bytes(pinlist.read_bytes())
    pinlist.unlink()
    pinlist.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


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


def test_raw_sidecar_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/lane-c-schema-v2-provenance-live/raw/artifacts/specimens/python/py-05-intutils/llm-provenance.jsonl'
    path.write_bytes(path.read_bytes() + b' ')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_raw_report_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/lane-c-schema-v2-provenance-live/docs/2026-12-11-lane-c-schema-v2-provenance-validation.md'
    path.write_text(path.read_text() + ' ')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_source_manifest_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/lane-c-schema-v2-provenance-live/source-manifest.json'
    data = json.loads(path.read_text())
    data['source_commit'] = '0' * 40
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + '\n')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_missing_pinlist_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    (work / 'evidence/lane-c-schema-v2-provenance-live/CONSUMER_PINLIST.sha256').unlink()
    assert v.validate(work, artifact)['problems']


def test_pinlist_whitespace_mutation_detected(tmp_path):
    work = tmp_path / 'repo'
    shutil.copytree(ROOT / 'evidence/lane-c-schema-v2-provenance-live', work / 'evidence/lane-c-schema-v2-provenance-live')
    (work / 'metrics/lane-c-schema-v2-provenance-live').mkdir(parents=True)
    artifact = work / 'metrics/lane-c-schema-v2-provenance-live/v0.json'
    shutil.copy2(ART, artifact)
    pinlist = work / 'evidence/lane-c-schema-v2-provenance-live/CONSUMER_PINLIST.sha256'
    pinlist.write_text(pinlist.read_text() + '\n')
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_evidence_has_no_secret_or_local_paths():
    for path in EVIDENCE.rglob('*'):
        if path.is_file():
            data = path.read_bytes()
            assert b'sk-or-' not in data
            assert b'OPENROUTER_API_KEY=' not in data
            assert b'Bearer ' not in data
            assert b'/home/ubuntu' not in data


def test_analysis_doc_digest_pins():
    doc = (ROOT / 'docs/analysis/2026-12-11-schema-v2-provenance-live-consumer-integration.md').read_text()
    exact_pins = {
        'metrics/lane-c-schema-v2-provenance-live/v0.json': ('eceff2a49a0e5573ce1bcd2d0aa1ba6e7c293c0e04ba252013a9f83658b3a629', 14472),
        'evidence/lane-c-schema-v2-provenance-live/CONSUMER_PINLIST.sha256': ('4cd32b2149b102e5d4538988f90cb3550cbf5f4350ad1b6dd3e3d5bcbe2d3527', 1802),
    }
    # Rolling shared scan/registry/edge-trust artifacts are validated in their own lanes;
    # these report pins are historical context rather than current-byte requirements.
    historical_shared_pins = [
        '| `metrics/acceptance-vocabulary-audit/v0.json` | `29351d6d89dadcb8d6014479cd5f43d86ae6893580e65b386a17f0819e71726e` | 88671 |',
        '| `profiles/schema-registry-crosscheck/v0.json` | `25716bd4816cde9bd42726a905a3e4042f715156cc6db6244aaf772e382e5f78` | 1380 |',
        '| `evidence/schema-registry/mumei-demo-registry-03119518d3f73078de9e60499018443c9217bc5d.json` | `0d20170288db4421e76b4a6d70c81ff8a7d6ae597e12b6ff226f9093cd68105e` | 52447 |',
        '| `metrics/independent-reverification-edge-reduction/v0.json` | `dc3d3fd82cc5a8f725c0959780d4f7c5a43ae57a8fb7dcbbce6afb2c191d9dd9` | 32557 |',
        '| `metrics/consumer-trust-report/v1.json` | `9d73b8b0f715eabacb1873b1393bc3b7adc2e65c054bc25dc0b6708b040947ce` | 34686 |',
        '| `scripts/validate_independent_reverification_edge_reduction.py` | `a902fd32b5f3da23c086684c21add251bed92e30e2f63ad79467f9bc2683f5e8` | 39062 |',
        '| `scripts/validate_lane_c_schema_v2_provenance_live.py` | `a0ed51d04c6c6fed37245258b68aa72da768371e658d0b1659d6083b6af28cd9` | 33622 |',
    ]
    for historical_pin in historical_shared_pins:
        assert historical_pin in doc
    for rel, (digest, size) in exact_pins.items():
        assert f'| `{rel}` | `{digest}` | {size} |' in doc
        data = (ROOT / rel).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest
        assert len(data) == size
    for digest in [
        '7bf54b00890168af93dac09e7b1ac7497da3155f875ab9fc006e7b66b0a7829e',
        'ccc1bff6994fb6bec24ef707b5f76c9aabfcc01fb73455890508c35d9885e9b9',
        'b704d1dad3792e36ca73b2204db8d5efb1232a1892132f3e13a60146de43dd1e',
    ]:
        assert digest in doc


def test_analysis_doc_boundary():
    text = ' '.join((ROOT / 'docs/analysis/2026-12-11-schema-v2-provenance-live-consumer-integration.md').read_text().split())
    for phrase in [
        'capture-path facts',
        'do **not** establish provider non-emission',
        'complete wire visibility',
        'pre-change residual',
        'edge **reduction and precision**, not complete erasure',
        'fully_closed_without_residual_boundary` remains zero',
        'not live network validation',
        'production acceptance remain unestablished',
    ]:
        assert phrase in text
    assert 'provider non-emission established' not in text
    assert 'wire truth established' not in text


def test_workflow_coverage():
    text = (ROOT / '.github/workflows/consumer-semantics.yml').read_text()
    assert 'scripts/validate_lane_c_schema_v2_provenance_live.py' in text
    assert 'tests/test_lane_c_schema_v2_provenance_live.py' in text
    assert 'evidence/lane-c-schema-v2-provenance-live/**' in text
    assert 'metrics/lane-c-schema-v2-provenance-live/**' in text
    assert 'docs/analysis/2026-12-11-schema-v2-provenance-live-consumer-integration.md' in text
