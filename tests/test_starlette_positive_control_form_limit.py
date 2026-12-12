import json
import shutil
from pathlib import Path

import pytest

import scripts.validate_starlette_positive_control_form_limit as v

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence/starlette-positive-control-form-limit'
ART = ROOT / 'metrics/starlette-positive-control-form-limit/v0.json'


def metric():
    return json.loads(ART.read_text())


def write_json(tmp, data):
    path = tmp / 'candidate.json'
    path.write_text(json.dumps(data, sort_keys=True))
    return path


def artifact_mismatch(tmp, mutate):
    data = metric()
    mutate(data)
    result = v.validate(ROOT, write_json(tmp, data))
    return result['outcome'] == 'not_established' and 'candidate artifact independent recomputation mismatch' in result['problems']


def copy_repo(tmp):
    work = tmp / 'repo'
    shutil.copytree(EVIDENCE, work / 'evidence/starlette-positive-control-form-limit')
    (work / 'metrics/starlette-positive-control-form-limit').mkdir(parents=True)
    artifact = work / 'metrics/starlette-positive-control-form-limit/v0.json'
    shutil.copy2(ART, artifact)
    assert v.validate(work, artifact)['outcome'] == 'verified'
    return work, artifact


def test_valid_committed_artifact():
    result = v.validate(ROOT, ART)
    assert result['outcome'] == 'verified', result['problems']
    assert result == metric()


def test_direct_recomputation_equals_committed_metrics():
    assert v.validate(ROOT) == metric()


def test_metrics_exact_machine_surface():
    metrics = metric()['metrics']
    assert metrics['pinlist_entries'] == 20
    assert metrics['vendored_evidence_files'] == 21
    assert metrics['raw_measurement_files'] == 17
    assert metrics['machine_findings_total'] == 37
    assert metrics['vulnerable_machine_findings'] == 18
    assert metrics['patched_machine_findings'] == 19
    assert metrics['vulnerable_pre_registered_candidates'] == 0
    assert metrics['positive_control_detection_state'] == 'inconclusive_environment_or_extraction'
    assert metrics['adjudication_state'] == 'pending_independent_human'
    assert metrics['vulnerable_operational_surface'] == 'incomplete'
    assert metrics['patched_operational_surface'] == 'incomplete'
    assert metrics['independent_human_adjudication'] == 'pending_not_established'


def test_bucket_counts_exact():
    metrics = metric()['metrics']
    assert metrics['vulnerable_bucket_counts'] == {
        'positive_control_candidate_unconfirmed': 0,
        'unadjudicated_machine_finding': 2,
        'unsupported_or_inconclusive': 16,
        'environment_or_budget_failure': 0,
    }
    assert metrics['patched_bucket_counts'] == {
        'positive_control_candidate_unconfirmed': 0,
        'unadjudicated_machine_finding': 2,
        'unsupported_or_inconclusive': 17,
        'environment_or_budget_failure': 0,
    }


def test_per_function_verification_counts_exact():
    counts = metric()['metrics']['per_function_verification_counts']
    for run_id in ['starlette_form_vulnerable', 'starlette_form_patched']:
        assert counts[run_id]['formparsers.py'] == {'verified': 15}
        assert counts[run_id]['requests.py'] == {'refuted': 1, 'unverifiable': 29}


def test_source_and_target_binding_exact():
    metrics = metric()['metrics']
    assert metrics['source_commit'] == '9de2528ba8c35f75c58ce8b61b364975ffda7ca8'
    assert metrics['target_manifest_sha256'] == '346c4d5e6ed5da701a49ef198eb0ff11d9ea49298538cc620782b13ea200664f'


def test_boundary_exact():
    boundary = metric()['boundary']
    assert 'consumer byte pinning and structural recomputation only' in boundary
    assert 'never measurement truth' in boundary
    assert 'finding truth' in boundary
    assert 'exploitability' in boundary
    assert 'patch correctness' in boundary
    assert 'production acceptance' in boundary


def test_candidate_matching_positive_and_negative():
    terms = ['max_fields', 'resource limit']
    positive = {'source_file': '/x/inputs/vulnerable/starlette/formparsers.py', 'message': 'missing max_fields propagation'}
    negative_file = {'source_file': '/x/inputs/patched/starlette/formparsers.py', 'message': 'missing max_fields propagation'}
    negative_text = {'source_file': '/x/inputs/vulnerable/starlette/formparsers.py', 'message': 'unrelated'}
    assert v.candidate_match(positive, terms) is True
    assert v.candidate_match(negative_file, terms) is False
    assert v.candidate_match(negative_text, terms) is False


def test_bucket_mapping_solver_and_unsupported():
    assert v.pre_adjudication_bucket({'message': 'mumei verify failed: status=unknown'}, False) == 'unsupported_or_inconclusive'
    assert v.pre_adjudication_bucket({'message': 'z3 solver timeout'}, False) == 'environment_or_budget_failure'
    assert v.pre_adjudication_bucket({'evidence_tier': 'unsupported_extraction', 'message': 'x'}, False) == 'unsupported_or_inconclusive'
    assert v.pre_adjudication_bucket({'evidence_tier': 'environment', 'message': 'x'}, False) == 'environment_or_budget_failure'
    assert v.pre_adjudication_bucket({'evidence_tier': 'verified_defect_evidence', 'message': 'x'}, False) == 'unadjudicated_machine_finding'
    assert v.pre_adjudication_bucket({'message': 'max_fields'}, True) == 'positive_control_candidate_unconfirmed'


def audit_surface(statuses):
    return {
        'verification_status': 'refuted',
        'function_verification': {'requests.py': dict(statuses)},
        'file_results': [{'verification_status': 'refuted', 'function_verification': dict(statuses)}],
    }


def test_verification_surface_requires_conclusive_projection():
    assert v.verification_conclusive_for_miss(audit_surface({'f': 'verified'})) is True
    assert v.verification_conclusive_for_miss(audit_surface({'f': 'unverifiable'})) is False
    assert v.verification_conclusive_for_miss(audit_surface({'f': 'blocked'})) is False
    bare_refuted = {'verification_status': 'refuted', 'function_verification': {}, 'file_results': [{'verification_status': 'refuted', 'function_verification': {}}]}
    assert v.verification_conclusive_for_miss(bare_refuted) is False


def test_raw_audit_mutation_detected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    path = work / 'evidence/starlette-positive-control-form-limit/raw/starlette_form_vulnerable.audit.json'
    path.write_bytes(path.read_bytes() + b' ')
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_raw_input_mutation_detected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    path = work / 'evidence/starlette-positive-control-form-limit/raw/inputs/vulnerable/starlette/requests.py'
    path.write_bytes(path.read_bytes() + b'\n')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems']


def test_report_label_mutation_detected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    path = work / 'evidence/starlette-positive-control-form-limit/docs/2026-12-11-starlette-positive-control-execution.md'
    path.write_text(path.read_text().replace('incomplete operational surface; not a complete noise-surface count', 'complete noise surface'))
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_source_manifest_mutation_detected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    path = work / 'evidence/starlette-positive-control-form-limit/source-manifest.json'
    data = json.loads(path.read_text())
    data['source_commit'] = '0' * 40
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_missing_pinlist_detected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    (work / 'evidence/starlette-positive-control-form-limit/CONSUMER_PINLIST.sha256').unlink()
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_non_utf8_pinlist_fails_closed(tmp_path):
    work, artifact = copy_repo(tmp_path)
    (work / 'evidence/starlette-positive-control-form-limit/CONSUMER_PINLIST.sha256').write_bytes(b'\xff')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert 'pinlist is not utf-8' in result['problems']


def test_extra_evidence_file_detected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    (work / 'evidence/starlette-positive-control-form-limit/extra.txt').write_text('extra')
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_missing_evidence_file_detected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    (work / 'evidence/starlette-positive-control-form-limit/raw/triage_verdicts.json').unlink()
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_artifact_metric_mutation_fails(tmp_path):
    assert artifact_mismatch(tmp_path, lambda x: x['metrics'].__setitem__('machine_findings_total', 36))


def test_artifact_numeric_type_mutation_fails(tmp_path):
    assert artifact_mismatch(tmp_path, lambda x: x['metrics'].__setitem__('machine_findings_total', 37.0))


def test_artifact_detection_mutation_fails(tmp_path):
    assert artifact_mismatch(tmp_path, lambda x: x.__setitem__('positive_control_detection_state', 'missed_no_machine_candidate'))


def test_artifact_bucket_mutation_fails(tmp_path):
    assert artifact_mismatch(tmp_path, lambda x: x['metrics']['vulnerable_bucket_counts'].__setitem__('unsupported_or_inconclusive', 15))


def test_artifact_source_commit_mutation_fails(tmp_path):
    assert artifact_mismatch(tmp_path, lambda x: x['metrics'].__setitem__('source_commit', '0' * 40))


def test_artifact_boundary_mutation_fails(tmp_path):
    assert artifact_mismatch(tmp_path, lambda x: x.__setitem__('boundary', 'measurement truth evidence'))


def test_artifact_nonfinite_json_fails(tmp_path):
    path = tmp_path / 'bad.json'
    path.write_text('{"schema": NaN}')
    result = v.validate(ROOT, path)
    assert result['outcome'] == 'not_established'
    assert 'candidate artifact strict json unreadable' in result['problems']


def test_artifact_duplicate_key_fails(tmp_path):
    path = tmp_path / 'dup.json'
    path.write_text('{"schema":1,"schema":2}')
    assert v.validate(ROOT, path)['outcome'] == 'not_established'


def test_artifact_invalid_json_fails(tmp_path):
    path = tmp_path / 'bad.json'
    path.write_text('{bad')
    assert v.validate(ROOT, path)['outcome'] == 'not_established'


def test_analysis_doc_digest_pins():
    import hashlib

    doc = (ROOT / 'docs/analysis/2026-12-12-starlette-positive-control-consumer-integration.md').read_text()
    exact_pins = {
        'evidence/starlette-positive-control-form-limit/CONSUMER_PINLIST.sha256': ('98e6f9ac6436eb788a1f5077fee59ba464212199a519b4a4d050023c1960f900', 2160),
        'evidence/starlette-positive-control-form-limit/source-manifest.json': ('888f0f51b9f3ced51d980cd99ba8a6afcafacf94135cfecba46b2c36a18184e3', 7210),
        'metrics/starlette-positive-control-form-limit/v0.json': ('beaa06890c3dd2823269ef2997d3c70864d4eb52e4e95775957d560d13d84409', 1708),
    }
    # The historical pin table is byte-immutable: the pre-migration script pin row
    # must remain verbatim even though current script bytes have since changed.
    assert '| `scripts/validate_starlette_positive_control_form_limit.py` | `4996f595a820d8aecae6c98645cdbee4412676c79bd140d1fa08e8a99ed193fa` | 43393 |' in doc
    # The acceptance audit is a rolling shared scan artifact; its current bytes are
    # validated in its own lane, while this report pin is historical context.
    acceptance_historical_pin = '| `metrics/acceptance-vocabulary-audit/v0.json` | `58398c07834eda6bbfa45846fb93b2c01a3bafbb45fc53ba316558cee8f19653` | 88952 |'
    assert acceptance_historical_pin in doc
    for rel, (digest, size) in exact_pins.items():
        assert f'| `{rel}` | `{digest}` | {size} |' in doc
        data = (ROOT / rel).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digest
        assert len(data) == size
    for row in [
        '| `profiles/schema-registry-crosscheck/v0.json` | `4dcdd0f25e540d9af366fa60d53615c9b5b1ec5272d59aa59f9642712780baa9` | 1380 |',
        '| `evidence/schema-registry/mumei-demo-registry-9de2528ba8c35f75c58ce8b61b364975ffda7ca8.json` | `29f93e10c1af4b18e51d5b35bac0a57bd8531cd721e6f2275f71aede48f1a364` | 53030 |',
    ]:
        assert row in doc
    for digest in [
        '346c4d5e6ed5da701a49ef198eb0ff11d9ea49298538cc620782b13ea200664f',
        '5792491dec32dbacb7f37c74aeeccfcf9d22ea2a52185875855133979b1b1e16',
        'cf0c34c23bf2476c450bef77933acfa72033829cfd96e6c195c577074f097a24',
        '59c534c5e4ecd08656a034af72eba622786ebce788ae788343e00c77520fd391',
    ]:
        assert digest in doc


def test_analysis_doc_addendum_current_script_pin():
    import hashlib
    import re

    doc = (ROOT / 'docs/analysis/2026-12-12-starlette-positive-control-consumer-integration.md').read_text()
    addendum = doc.split('## Addendum 2026-12-12: validator containment migration re-pin', 1)[1]
    rows = re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \| (\d+) \|$", addendum, re.M)
    assert rows, 'addendum pin table rows missing'
    matched = [r for r in rows if r[0] == 'scripts/validate_starlette_positive_control_form_limit.py']
    assert len(matched) == 1
    _rel, digest, size = matched[0]
    data = (ROOT / 'scripts/validate_starlette_positive_control_form_limit.py').read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    assert len(data) == int(size)
    # unrelated pins in the historical table remain intact
    assert '| `metrics/starlette-positive-control-form-limit/v0.json` | `beaa06890c3dd2823269ef2997d3c70864d4eb52e4e95775957d560d13d84409` | 1708 |' in doc


def test_analysis_doc_boundary():
    text = ' '.join((ROOT / 'docs/analysis/2026-12-12-starlette-positive-control-consumer-integration.md').read_text().split())
    for phrase in [
        'positive-control detection remains inconclusive',
        'independent human adjudication remains pending',
        'does not re-run the pinned Mumei audit',
        'not a complete noise-surface count',
        'does **not** establish',
        'confirmed detection of the Starlette form-limit defect',
        'a confirmed machine-surface miss',
        'defect truth or defect absence',
        'production acceptance',
        'scan population is now 2234 files',
    ]:
        assert phrase in text


def test_vendored_evidence_has_no_secret_literals():
    for path in EVIDENCE.rglob('*'):
        if path.is_file():
            data = path.read_bytes()
            assert b'sk-or-' not in data
            assert b'Bearer ' not in data
            assert b'OPENROUTER_API_KEY=' not in data
            assert b'OPENAI_API_KEY=' not in data
            assert b'LLM_API_KEY=' not in data


def semantic_problems(tmp_path, rel, mutate):
    root = tmp_path / 'evidence'
    shutil.copytree(EVIDENCE, root)
    path = root / rel
    data = json.loads(path.read_text())
    mutate(data)
    path.write_text(json.dumps(data))
    problems = []
    v.validate_semantics(root, problems)
    return problems


def test_zero_llm_usage_requires_exact_integer_zero():
    assert v.zero_llm_usage(None)
    assert v.zero_llm_usage({'calls': 0})
    for value in [{'calls': False}, {'calls': 0.0}, {'calls': '0'}, {'calls': 1}, {}, []]:
        assert not v.zero_llm_usage(value)


def test_function_verification_mapping_shape_is_strict():
    assert v.function_verification_mapping_valid(None)
    assert v.function_verification_mapping_valid({'f': 'verified'})
    assert not v.function_verification_mapping_valid({'f': {'nested': 'verified'}})
    assert not v.function_verification_mapping_valid({'f': 'unknown'})
    assert not v.function_verification_mapping_valid({1: 'verified'})
    assert not v.function_verification_mapping_valid([])


def test_verification_surface_shape_is_strict():
    valid = {
        'verification_status': 'unverifiable',
        'file_results': [{'verification_status': 'verified', 'function_verification': {'f': 'verified'}}],
        'function_verification': {'formparsers.py': {'f': 'verified'}},
    }
    assert v.verification_surface_valid(valid)
    flat_directory = dict(valid, function_verification={'formparsers.py': 'verified'})
    assert not v.verification_surface_valid(flat_directory)
    nested_file = dict(valid, file_results=[{'verification_status': 'verified', 'function_verification': {'f': {'nested': 'verified'}}}])
    assert not v.verification_surface_valid(nested_file)


def test_extraction_totals_include_exact_file_lists():
    rows = [
        {'source_file': 'b.py', 'extraction_status': 'partial'},
        {'source_file': 'a.py', 'extraction_status': 'full'},
    ]
    assert v.extraction_totals(rows) == {
        'status': 'partial',
        'total_files': 2,
        'full_count': 1,
        'partial_count': 1,
        'failed_count': 0,
        'full_files': ['a.py'],
        'partial_files': ['b.py'],
        'failed_files': [],
    }


def test_hidden_operational_errors_must_be_surfaced():
    audit = {'errors': ['top failure'], 'file_results': [{'errors': ['file failure']}], 'findings': []}
    assert v.hidden_operational_errors(audit) == ['top failure', 'file failure']
    audit['findings'] = [{'evidence_tier': 'environment', 'message': 'top failure'}, {'triage_bucket': 'operational', 'message': 'file failure'}]
    assert v.hidden_operational_errors(audit) == []


def test_bool_llm_usage_is_semantically_invalid(tmp_path):
    problems = semantic_problems(tmp_path, 'raw/starlette_form_vulnerable.audit.json', lambda x: x.__setitem__('llm_usage', {'calls': False}))
    assert any('nonzero llm usage' in x for x in problems)


def test_nested_per_file_mapping_is_semantically_invalid(tmp_path):
    def mutate(x):
        x['file_results'][0]['function_verification'] = {'f': {'nested': 'verified'}}
    problems = semantic_problems(tmp_path, 'raw/starlette_form_vulnerable.audit.json', mutate)
    assert any('verification surface malformed' in x for x in problems)


def test_extraction_file_list_mutation_is_semantically_invalid(tmp_path):
    def mutate(x):
        x['extraction_summary']['full_files'] = []
    problems = semantic_problems(tmp_path, 'raw/starlette_form_vulnerable.audit.json', mutate)
    assert any('extraction summary full_files mismatch' in x for x in problems)


def test_finding_outside_pinned_input_is_semantically_invalid(tmp_path):
    def mutate(x):
        x['findings'][0]['source_file'] = '/tmp/outside.py'
    problems = semantic_problems(tmp_path, 'raw/starlette_form_vulnerable.audit.json', mutate)
    assert any('finding source escapes pinned input directory' in x for x in problems)


def test_hidden_error_not_surfaced_is_semantically_invalid(tmp_path):
    def mutate(x):
        x['errors'] = ['hidden operational failure']
    problems = semantic_problems(tmp_path, 'raw/starlette_form_vulnerable.audit.json', mutate)
    assert any('operational errors not surfaced' in x for x in problems)


def test_run_shell_control_is_semantically_invalid(tmp_path):
    def mutate(x):
        x['runs'][0]['command'] += '; echo extra'
    problems = semantic_problems(tmp_path, 'raw/run_manifest.json', mutate)
    assert any('unexpected shell control syntax' in x for x in problems)


def test_run_artifact_filename_mutation_is_semantically_invalid(tmp_path):
    def mutate(x):
        x['runs'][0]['stdout'] = 'other.txt'
    problems = semantic_problems(tmp_path, 'raw/run_manifest.json', mutate)
    assert any('artifact filename mismatch' in x for x in problems)


def test_top_level_extra_key_is_semantically_invalid(tmp_path):
    problems = semantic_problems(tmp_path, 'raw/triage_verdicts.json', lambda x: x.__setitem__('extra', 1))
    assert 'triage top-level keys mismatch' in problems


def test_evidence_symlink_rejected(tmp_path):
    work, artifact = copy_repo(tmp_path)
    target = work / 'evidence/starlette-positive-control-form-limit/raw/run_manifest.json'
    target.unlink()
    outside = tmp_path / 'outside.txt'
    outside.write_text('outside')
    target.symlink_to(outside)
    assert v.validate(work, artifact)['outcome'] == 'not_established'


def test_validate_non_object_core_json_is_not_established(tmp_path):
    work, artifact = copy_repo(tmp_path)
    path = work / 'evidence/starlette-positive-control-form-limit/raw/target_manifest.json'
    data = path.read_bytes()
    path.write_text('[]')
    result = v.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    path.write_bytes(data)

def test_validate_semantics_non_object_core_json_raises_valueerror(tmp_path):
    root = tmp_path / 'evidence'
    shutil.copytree(EVIDENCE, root)
    (root / 'raw/target_manifest.json').write_text('[]')
    with pytest.raises(TypeError, match='root not object'):
        v.validate_semantics(root, [])

