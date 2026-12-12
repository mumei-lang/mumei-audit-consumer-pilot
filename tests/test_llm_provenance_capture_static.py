import json
import shutil
from pathlib import Path

import scripts.validate_llm_provenance_capture_static as v

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'metrics/llm-provenance-capture-static/v0.json'
EVIDENCE = ROOT / 'evidence/mumei-agent-llm-provenance-capture'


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
    assert inventory['file_count'] == 4
    assert inventory['request_id_header_names'] == ['x-request-id', 'request-id']
    assert inventory['source_commit'] == 'b0cd42a6d65469e655913cb3bcdac06797dd3d0c'


def test_artifact_pins_exact():
    pins = metric()['artifact_pins']
    assert set(pins) == {
        'agent/config.py',
        'agent/llm_provenance.py',
        'docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md',
        'source-manifest.json',
    }
    assert all(row['pin_match'] and row['pinlist_match'] and row['git_blob_match'] for row in pins.values())


def test_source_provenance_exact():
    source = metric()['source']
    assert source['repo'] == 'mumei-lang/mumei-agent'
    assert source['commit'] == 'b0cd42a6d65469e655913cb3bcdac06797dd3d0c'
    assert source['pull_request'] == 1730
    assert source['files']['agent/config.py'] == 'agent/config.py'
    assert all(metric()['source_manifest'].values())


def test_static_analysis_checks_nonvacuous():
    static = metric()['static_analysis']
    assert len(static['agent_config']) >= 10
    assert len(static['llm_provenance']) >= 10
    assert all(static['agent_config'].values())
    assert all(static['llm_provenance'].values())
    assert all(static['upstream_report'].values())
    assert static['no_secret_shape_literals'] is True


def test_static_analysis_specific_capture_facts():
    config = metric()['static_analysis']['agent_config']
    provenance = metric()['static_analysis']['llm_provenance']
    assert config['raw_response_control_header_detected'] is True
    assert config['raw_accessor_excluded_from_capture_path'] is True
    assert config['capture_wrapper_does_not_add_raw_response_control_header'] is True
    assert provenance['request_id_header_names_exact'] is True
    assert provenance['conflicting_distinct_values_fail_closed'] is True
    assert provenance['malformed_values_fail_closed'] is True
    assert provenance['success_conflict_invalid_precedes_sdk_fallback'] is True
    assert provenance['error_conflict_invalid_precedes_sdk_fallback'] is True


def test_boundary_exact():
    data = metric()
    assert 'static byte-pinned implementation-shape evidence only' in data['boundary']
    assert 'not live network evidence' in data['boundary']
    assert 'not execution correctness proof' in data['boundary']
    assert 'not measurement truth' in data['boundary']
    assert 'live provider emission of request-id or x-request-id in audit calls' in data['not_established']
    assert 'historical audit-call request IDs or wire completeness for pre-change captures' in data['not_established']
    assert 'production acceptance' in data['not_established'][-1]


def test_established_wording_is_static_and_prospective():
    text = metric()['established']
    assert 'pinned post-change implementation source statically contains' in text
    assert 'x-request-id and request-id' in text
    assert 'matching values across the two distinct header names' in text
    assert 'fails conflicting or malformed values closed to null' in text
    assert 'without adding a raw-response control header' in text
    assert 'live provider' not in text


def test_static_check_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['static_analysis']['llm_provenance'].__setitem__('conflicting_distinct_values_fail_closed', False))


def test_source_commit_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x['source'].__setitem__('commit', '0' * 40))


def test_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__('boundary', 'runtime correctness proof'))


def test_established_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__('established', 'live provider emission established'))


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
    shutil.copytree(EVIDENCE, work / 'evidence/mumei-agent-llm-provenance-capture')
    target = work / 'metrics/llm-provenance-capture-static'
    target.mkdir(parents=True)
    artifact = target / 'v0.json'
    artifact.write_text(json.dumps(metric(), indent=2, sort_keys=True) + '\n')
    assert v.validate(work, artifact)['outcome'] == 'verified'
    return work, artifact


def test_evidence_file_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/mumei-agent-llm-provenance-capture/agent/config.py'
    outside = tmp_path / 'outside-config.py'
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_evidence_root_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    root = work / 'evidence/mumei-agent-llm-provenance-capture'
    outside = tmp_path / 'outside-evidence-root'
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError'], 'contamination is a zero-byte hard-stop, never read-and-judge'


def test_pinlist_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / 'evidence/mumei-agent-llm-provenance-capture/CONSUMER_PINLIST.sha256'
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


def test_source_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/mumei-agent-llm-provenance-capture/agent/llm_provenance.py'
    path.write_bytes(path.read_bytes() + b' ')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_report_artifact_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/mumei-agent-llm-provenance-capture/docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md'
    path.write_bytes(path.read_bytes() + b' ')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_missing_pinlist_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    (work / 'evidence/mumei-agent-llm-provenance-capture/CONSUMER_PINLIST.sha256').unlink()
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_nested_pinlist_name_is_not_escape_hole(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    nested = work / 'evidence/mumei-agent-llm-provenance-capture/nested'
    nested.mkdir()
    (nested / 'CONSUMER_PINLIST.sha256').write_text('junk')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert any('pinlist file set mismatch' in problem for problem in result['problems'])


def test_manifest_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/mumei-agent-llm-provenance-capture/source-manifest.json'
    data = json.loads(path.read_text())
    data['source_commit'] = '0' * 40
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_secret_shape_injection_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/mumei-agent-llm-provenance-capture/agent/config.py'
    path.write_bytes(path.read_bytes() + b'\n# sk-test-secret-shape\n')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_vendored_evidence_has_no_secret_or_local_path_literals():
    for path in EVIDENCE.rglob('*'):
        if path.is_file():
            data = path.read_bytes()
            assert b'sk-' not in data
            assert b'Bearer ' not in data
            assert b'OPENROUTER_API_KEY=' not in data
            assert b'/home/ubuntu/' not in data


def test_edge_integration_addendum_digest_pins():
    text = (ROOT / 'docs/analysis/2026-12-11-llm-provenance-capture-static-edge-integration.md').read_text()
    exact_pins = {
        'evidence/mumei-agent-llm-provenance-capture/agent/config.py': ('fa34ffe2cf15aae663b2be2e91155a90b3c3398d53b52835bc21b4d0561a00ce', 17285),
        'evidence/mumei-agent-llm-provenance-capture/agent/llm_provenance.py': ('f0ef11fb761a3dcf9a314d21c5d75a5a267e55f55577294ab0469bed4ea4b0de', 18486),
        'evidence/mumei-agent-llm-provenance-capture/docs/analysis/2026-12-11-llm-provenance-request-id-header-capture.md': ('760985e5a2c919352219adaf9b222b9c197479fb21856eae394165312fce9038', 4934),
        'evidence/mumei-agent-llm-provenance-capture/source-manifest.json': ('13faccf0f2297a32d92eaf63f4130536b10fc1258b7fe9615ba1bbcc5285d24c', 1230),
        'evidence/mumei-agent-llm-provenance-capture/CONSUMER_PINLIST.sha256': ('f25989e2db12ee477bfa5561418071aab1449f2477e53052c9c3b482bb16ffb8', 412),
        'metrics/llm-provenance-capture-static/v0.json': ('33f43d4207f6e271d901b8ba42b42e7f70153316b99270977e18c187bd1ae7e5', 4472),
        'metrics/openrouter-preflight-forward-capture/v0.json': ('0ebbe5ba7c3885dfde726c54064e97d80bfe8d161604268d264862087ff19362', 10995),
        'metrics/independent-reverification-edge-reduction/v0.json': ('490caff834cec691b52f5ae987df0fbf6dd5dc6842023ffad1ed846ec2f2e63e', 29546),
        'metrics/consumer-trust-report/v1.json': ('44dd0fa1f72d5fd1fc39635372cd0a1d5dc3d280bb0347727eb632eacb3c7081', 34686),
        'metrics/acceptance-vocabulary-audit/v0.json': ('b9bdb578a03879c58bd225f997096b209fd7c66aaf97c7de9baf18a95d19c313', 88671),
        'scripts/validate_llm_provenance_capture_static.py': ('77e778f8b27f6f1bb528a71fd151d12ea621fbc985b92c155053b4f68b720377', 16609),
        'scripts/validate_openrouter_preflight_forward_capture.py': ('e7b5f00f3d2d3376127a44589cb55b41d63b6ede1b54a0a15543f0876107e3bd', 17668),
        'scripts/validate_independent_reverification_edge_reduction.py': ('983db82d00e849603bb9d3450be50240b72ad78906f7861db3088564cb3527ec', 35163),
        'scripts/build_consumer_trust_report_v1.py': ('83245e511e5d05c33bdea8cfcbcc8cc8ff45c5bf0c8e48404f241d358d283e10', 9319),
        'scripts/validate_consumer_trust_report_v1.py': ('0cc2287bde62e61371a1b4c91b58fc4c6328afdd7833b22afc4e0234bfe3fe02', 3285),
        'scripts/validate_acceptance_vocabulary_audit.py': ('4a5ff83aae7acdc6583aeadc1a0ae121c582e3d16c9d4fea1f873d3359613bbe', 14813),
    }
    for rel, (digest, size) in exact_pins.items():
        assert f'| `{rel}` | `{digest}` | {size} |' in text


def test_edge_integration_addendum_boundary():
    text = ' '.join((ROOT / 'docs/analysis/2026-12-11-llm-provenance-capture-static-edge-integration.md').read_text().split())
    for phrase in [
        'static byte-pinned implementation-shape level',
        'not a live provider measurement',
        'not a rerun of the upstream test suite',
        'not proof of runtime correctness',
        'does not execute the upstream implementation',
        'item is **not removed**',
        'historical sidecars predate the change',
        'fully_closed_without_residual_boundary` remains zero',
        'original_links_not_established` remains ten',
        'scan population is now 2215 files',
        'per-audit-call wire completeness',
        'production acceptance',
    ]:
        assert phrase in text


def test_edge_integration_workflow_coverage():
    text = (ROOT / '.github/workflows/consumer-semantics.yml').read_text()
    assert 'scripts/validate_llm_provenance_capture_static.py' in text
    assert 'tests/test_llm_provenance_capture_static.py' in text
    assert 'evidence/mumei-agent-llm-provenance-capture/**' in text
    assert 'metrics/llm-provenance-capture-static/**' in text
    assert 'docs/analysis/2026-12-11-llm-provenance-capture-static-edge-integration.md' in text
