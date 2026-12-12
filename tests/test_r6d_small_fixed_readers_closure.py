"""R6d small fixed-evidence readers containment closure tests.

Regression suite for the canonical pre-read closure migration of the three
small fixed-evidence readers: validate_digest_pin_recheck_744 (fixed digest
report + producer artifact reads), validate_suppression_provenance_coverage
(fixed t7 execution raw suppression-governance reads) and
validate_suppression_provenance (user-selected fixture root, two fixed JSON
reads). Pre-migration every read followed symlinks blindly: an independent
repro read an outside victim through a symlinked t7-second
suppression-governance.json exactly once and the coverage validator still
returned verified. Post-migration each validator computes the canonical
closure (evidence_components symlink scan + pin_read_problems per fixed
read) before ANY evidence byte is read: symlink/non-regular contamination
hard-stops with zero bytes read. Absence stays ordinary evidence semantics.

No network, no LLM, no target execution.
"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scripts.validate_digest_pin_recheck_744 as d744
import scripts.validate_suppression_provenance as prov
import scripts.validate_suppression_provenance_coverage as cov

REPO = Path(__file__).resolve().parents[1]

BYTE_EXACT = {
    'digest-pin-recheck-744': ('ac612afb7c6fc2304cd43956772774219ba180f697dbdb914edbf7c518ecd761', 1659),
    'suppression-provenance-coverage': ('ac055d955e3adcc15b9b58d0020a766f4c2ee9b7a0d14ce379b4473d41e8ef01', 377),
    'suppression-provenance': ('b0c0499b75ec6628a78297a486798fbfdd4db3af08b7eb821a2510ef6d97d951', 389),
}
H = 'a' * 64
BOUNDARY = 'suppression provenance only; never correctness, adequacy, approval, justification, defect truth, detection, resolution, semantic equivalence, or outcome-quality evidence'


class ReadCounter:
    def __init__(self, monkeypatch):
        self.records = []
        orig_bytes = Path.read_bytes
        orig_text = Path.read_text

        def wrapped_bytes(p, *a, **k):
            self.records.append(Path(p))
            return orig_bytes(p, *a, **k)

        def wrapped_text(p, *a, **k):
            self.records.append(Path(p))
            return orig_text(p, *a, **k)

        monkeypatch.setattr(Path, 'read_bytes', wrapped_bytes)
        monkeypatch.setattr(Path, 'read_text', wrapped_text)

    def of(self, victim):
        victim_real = victim.resolve()
        hits = 0
        for p in self.records:
            try:
                if p.resolve() == victim_real or p == victim:
                    hits += 1
            except OSError:
                if p == victim:
                    hits += 1
        return hits

    def under(self, root):
        root_real = str(root.resolve())
        count = 0
        for p in self.records:
            try:
                count += 1 if str(p.resolve()).startswith(root_real) else 0
            except OSError:
                pass
        return count


def copy_744(tmp_path):
    work = tmp_path / 'repo'
    shutil.copytree(REPO / 'evidence/digest-pin-recheck-744', work / 'evidence/digest-pin-recheck-744')
    shutil.copytree(REPO / 'evidence/benchmark-remeasurement/2026-12-06-llm-contract', work / 'evidence/benchmark-remeasurement/2026-12-06-llm-contract')
    return work


def validate_744_at(work, monkeypatch):
    monkeypatch.chdir(work)
    return d744.validate()


def copy_coverage(tmp_path):
    work = tmp_path / 'repo'
    for execution in ['first', 'second', 'third', 'fourth', 'fifth']:
        shutil.copytree(REPO / f'evidence/t7-{execution}-execution', work / f'evidence/t7-{execution}-execution')
    covdir = work / 'evidence/suppression-provenance-coverage'
    covdir.mkdir(parents=True)
    shutil.copy2(REPO / 'evidence/suppression-provenance-coverage/v0.json', covdir / 'v0.json')
    artifact = covdir / 'v0.json'
    assert cov.validate(artifact)['outcome'] == 'verified', 'clean fixture must verify — nonvacuity of the setup itself'
    return work, artifact


def provenance_fixture(tmp_path):
    root = tmp_path / 'fixture'
    root.mkdir()
    journal = {'schema': 'mumei-audit-consumer-pilot.suppression-decision-journal/v0', 'decisions': [{'decision_id': 'd1', 'finding_id': 'f1', 'source_artifact_sha256': H, 'rule_id': 'baseline-1', 'rule_version': 'v0', 'baseline_policy_sha256': H, 'decision_type': 'baseline_match', 'actor_type': 'automation', 'created_at': '2026-12-05T00:00:00Z', 'rationale': {'state': 'digest_pinned', 'artifact_sha256': H, 'byte_count': 10, 'summary': 'pinned rationale'}, 'scope': {'scope_type': 'report', 'targets': ['r1'], 'expires_at': None, 'review_at': '2026-12-12T00:00:00Z'}, 'report_effects': [{'report_id': 'r1', 'effect': 'baseline_matched'}], 'supersedes': None, 'boundary': BOUNDARY}], 'boundary': BOUNDARY}
    sidecar = {'schema': 'mumei-audit-consumer-pilot.report-suppression-sidecar/v0', 'report_id': 'r1', 'report_sha256': H, 'decision_ids': ['d1'], 'counts': {'suppressed_with_provenance': 1, 'suppressed_missing_provenance': 0, 'unsuppressed': 2}, 'boundary': BOUNDARY}
    (root / 'suppression-journal.json').write_text(json.dumps(journal))
    (root / 'report-suppression-sidecar.json').write_text(json.dumps(sidecar))
    assert prov.validate(root)['outcome'] == 'verified', 'clean fixture must verify — nonvacuity of the setup itself'
    return root


def symlink_at(target, victim):
    victim.write_bytes(target.read_bytes())
    original = victim.read_bytes()
    target.unlink()
    target.symlink_to(victim)
    return original


# ---------- digest-pin-recheck-744 ----------

@pytest.mark.parametrize('rel', [
    'evidence/digest-pin-recheck-744/2026-12-06-llm-contract-arm-remeasurement.md',
    'evidence/digest-pin-recheck-744/defect-directed-sensitivity.json',
    'evidence/digest-pin-recheck-744/llm-contract-survival.json',
    'evidence/benchmark-remeasurement/2026-12-06-llm-contract/producer-results/mumei.json',
    'evidence/benchmark-remeasurement/2026-12-06-llm-contract/producer-results/llm-contract-openai__gpt-6-luna.json',
    'evidence/benchmark-remeasurement/2026-12-06-llm-contract/producer-results/mumei-llm-openai__gpt-6-luna.json',
])
def test_744_fixed_read_symlink_zero_read(tmp_path, monkeypatch, rel):
    work = copy_744(tmp_path)
    victim = tmp_path / ('victim-' + rel.replace('/', '_'))
    original = symlink_at(work / rel, victim)
    counter = ReadCounter(monkeypatch)
    result = validate_744_at(work, monkeypatch)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError']
    assert counter.of(victim) == 0, 'victim bytes must never be read through the symlink'
    assert victim.read_bytes() == original


def test_744_fifo_no_hang(tmp_path, monkeypatch):
    work = copy_744(tmp_path)
    target = work / 'evidence/digest-pin-recheck-744/defect-directed-sensitivity.json'
    target.unlink()
    os.mkfifo(target)
    result = validate_744_at(work, monkeypatch)  # would hang forever if read
    assert result['outcome'] == 'not_established'
    assert result['problems'] == ['vendored evidence unreadable: ValueError']


def test_744_tree_root_symlink_hard_stop(tmp_path, monkeypatch):
    work = copy_744(tmp_path)
    root = work / 'evidence/digest-pin-recheck-744'
    outside = tmp_path / 'outside-744'
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = validate_744_at(work, monkeypatch)
    assert result['problems'] == ['vendored evidence unreadable: ValueError']


def test_744_evidence_ancestor_symlink_hard_stop(tmp_path, monkeypatch):
    work = copy_744(tmp_path)
    evidence = work / 'evidence'
    outside = tmp_path / 'evidence-outside'
    shutil.copytree(evidence, outside)
    shutil.rmtree(evidence)
    evidence.symlink_to(outside, target_is_directory=True)
    result = validate_744_at(work, monkeypatch)
    assert result['problems'] == ['vendored evidence unreadable: ValueError']


def test_744_absent_producer_artifact_ordinary_semantics(tmp_path, monkeypatch):
    """Absent fixed evidence is not contamination: it degrades through the
    ordinary digest-mismatch/missing path, never the hard-stop surface."""
    work = copy_744(tmp_path)
    (work / 'evidence/benchmark-remeasurement/2026-12-06-llm-contract/producer-results/mumei.json').unlink()
    result = validate_744_at(work, monkeypatch)
    assert result['outcome'] == 'not_established'
    assert result['problems'] != ['vendored evidence unreadable: ValueError']
    assert any('digest mismatch' in problem for problem in result['problems'])


def test_744_sibling_unrelated_contamination_isolation(tmp_path, monkeypatch):
    work = copy_744(tmp_path)
    sibling = work / 'evidence/unrelated-sibling'
    sibling.mkdir(parents=True)
    victim = tmp_path / 'sibling-victim'
    victim.write_bytes(b'sibling')
    (sibling / 'link').symlink_to(victim)
    result = validate_744_at(work, monkeypatch)
    assert result['outcome'] == 'verified', result['problems']


def test_744_clean_nonvacuity_real_reads(tmp_path, monkeypatch):
    work = copy_744(tmp_path)
    counter = ReadCounter(monkeypatch)
    result = validate_744_at(work, monkeypatch)
    assert result['outcome'] == 'verified', result['problems']
    assert counter.under(work / 'evidence/digest-pin-recheck-744') > 0
    assert counter.under(work / 'evidence/benchmark-remeasurement') > 0


def test_744_byte_exact_regression_pin():
    """validate() canonical serialization on the real vendored evidence is
    byte-identical to the pre-migration baseline — the migration changes
    closure composition, never verdict semantics. The canonical invocation
    is relative-paths-from-repo-root, so the serialization embeds no
    machine-dependent paths."""
    out = d744.validate()
    blob = json.dumps(out, sort_keys=True).encode()
    assert (hashlib.sha256(blob).hexdigest(), len(blob)) == BYTE_EXACT['digest-pin-recheck-744']
    assert out['outcome'] == 'verified', 'clean vendored evidence must verify — nonvacuity of the byte-exact pin'


# ---------- suppression-provenance-coverage ----------

@pytest.mark.parametrize('execution', ['second', 'third', 'fourth', 'fifth'])
def test_coverage_fixed_read_symlink_zero_read(tmp_path, monkeypatch, execution):
    """Independent repro regression: pre-migration the coverage validator
    read an outside victim through a symlinked suppression-governance.json
    exactly once and still returned verified."""
    work, artifact = copy_coverage(tmp_path)
    victim = tmp_path / 'victim-gov'
    original = symlink_at(work / f'evidence/t7-{execution}-execution/raw/suppression-governance.json', victim)
    counter = ReadCounter(monkeypatch)
    result = cov.validate(artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'][0].startswith('fixed evidence read closure — zero bytes read')
    assert counter.of(victim) == 0
    assert victim.read_bytes() == original


def test_coverage_fifo_no_hang(tmp_path):
    work, artifact = copy_coverage(tmp_path)
    target = work / 'evidence/t7-second-execution/raw/suppression-governance.json'
    target.unlink()
    os.mkfifo(target)
    result = cov.validate(artifact)  # would hang forever if read
    assert result['problems'][0].startswith('fixed evidence read closure — zero bytes read')


def test_coverage_raw_parent_symlink_hard_stop(tmp_path):
    work, artifact = copy_coverage(tmp_path)
    raw = work / 'evidence/t7-second-execution/raw'
    outside = tmp_path / 'outside-raw'
    shutil.copytree(raw, outside)
    shutil.rmtree(raw)
    raw.symlink_to(outside, target_is_directory=True)
    result = cov.validate(artifact)
    assert result['problems'][0].startswith('fixed evidence read closure — zero bytes read')


def test_coverage_execution_root_symlink_hard_stop(tmp_path):
    work, artifact = copy_coverage(tmp_path)
    root = work / 'evidence/t7-third-execution'
    outside = tmp_path / 'outside-third'
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = cov.validate(artifact)
    assert result['problems'][0].startswith('fixed evidence read closure — zero bytes read')


def test_coverage_absent_input_ordinary_semantics(tmp_path):
    """t7-first has no suppression-governance.json even in clean vendored
    evidence — absence is ordinary input-presence inventory semantics, never
    contamination. Deleting another execution's input must behave the same."""
    work, artifact = copy_coverage(tmp_path)
    (work / 'evidence/t7-second-execution/raw/suppression-governance.json').unlink()
    result = cov.validate(artifact)
    assert result['outcome'] == 'not_established'
    assert not result['problems'][0].startswith('fixed evidence read closure')
    assert any('input presence inventory mismatch' in problem for problem in result['problems'])


def test_coverage_unread_tree_entries_not_over_gated(tmp_path):
    """The execution trees carry many files this validator never reads
    (friction-log, verification records). Contamination outside the narrow
    fixed read surface must not hard-stop this lane."""
    work, artifact = copy_coverage(tmp_path)
    victim = tmp_path / 'friction-victim'
    target = work / 'evidence/t7-second-execution/raw/friction-log.json'
    symlink_at(target, victim)
    result = cov.validate(artifact)
    assert result['outcome'] == 'verified', 'unread tree entries are outside this validators read surface — no over-gating'


def test_coverage_sibling_unrelated_contamination_isolation(tmp_path):
    work, artifact = copy_coverage(tmp_path)
    sibling = work / 'evidence/unrelated-sibling'
    sibling.mkdir(parents=True)
    victim = tmp_path / 'sibling-victim'
    victim.write_bytes(b'sibling')
    (sibling / 'link').symlink_to(victim)
    result = cov.validate(artifact)
    assert result['outcome'] == 'verified', result['problems']


def test_coverage_clean_nonvacuity_real_reads(tmp_path, monkeypatch):
    work, artifact = copy_coverage(tmp_path)
    counter = ReadCounter(monkeypatch)
    result = cov.validate(artifact)
    assert result['outcome'] == 'verified', result['problems']
    assert counter.under(work / 'evidence/t7-second-execution') > 0


def test_coverage_byte_exact_regression_pin():
    out = cov.validate(REPO / 'evidence/suppression-provenance-coverage/v0.json')
    blob = json.dumps(out, sort_keys=True).encode()
    assert (hashlib.sha256(blob).hexdigest(), len(blob)) == BYTE_EXACT['suppression-provenance-coverage']
    assert out['outcome'] == 'verified', 'clean vendored evidence must verify — nonvacuity of the byte-exact pin'


# ---------- suppression-provenance ----------

@pytest.mark.parametrize('rel', ['suppression-journal.json', 'report-suppression-sidecar.json'])
def test_provenance_fixed_read_symlink_zero_read(tmp_path, monkeypatch, rel):
    root = provenance_fixture(tmp_path)
    victim = tmp_path / ('victim-' + rel)
    original = symlink_at(root / rel, victim)
    counter = ReadCounter(monkeypatch)
    result = prov.validate(root)
    assert result['outcome'] == 'not_established'
    assert result['problems'][0].startswith('fixed evidence read closure — zero bytes read')
    assert counter.of(victim) == 0
    assert victim.read_bytes() == original


def test_provenance_fifo_no_hang(tmp_path):
    root = provenance_fixture(tmp_path)
    target = root / 'suppression-journal.json'
    target.unlink()
    os.mkfifo(target)
    result = prov.validate(root)  # would hang forever if read
    assert result['problems'][0].startswith('fixed evidence read closure — zero bytes read')


def test_provenance_root_symlink_hard_stop(tmp_path):
    root = provenance_fixture(tmp_path)
    outside = tmp_path / 'outside-fixture'
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = prov.validate(root)
    assert result['problems'][0].startswith('fixed evidence read closure — zero bytes read')


def test_provenance_absent_file_ordinary_semantics(tmp_path):
    """A missing fixed JSON is ordinary unreadable-json semantics, never
    contamination — no over-gating into the hard-stop surface."""
    root = provenance_fixture(tmp_path)
    (root / 'suppression-journal.json').unlink()
    result = prov.validate(root)
    assert result['outcome'] == 'not_established'
    assert not result['problems'][0].startswith('fixed evidence read closure')
    assert any('unreadable' in problem for problem in result['problems'])


def test_provenance_clean_nonvacuity_real_reads(tmp_path, monkeypatch):
    root = provenance_fixture(tmp_path)
    counter = ReadCounter(monkeypatch)
    result = prov.validate(root)
    assert result['outcome'] == 'verified', result['problems']
    assert counter.under(root) >= 2, 'clean validation must read both fixed JSON evidence files'


def test_provenance_byte_exact_regression_pin(tmp_path):
    root = provenance_fixture(tmp_path)
    out = prov.validate(root)
    blob = json.dumps(out, sort_keys=True).encode()
    assert (hashlib.sha256(blob).hexdigest(), len(blob)) == BYTE_EXACT['suppression-provenance']
    assert out['outcome'] == 'verified', 'clean fixture must verify — nonvacuity of the byte-exact pin'


# ---------- live machinery drift tracker narrow transparent re-pin regression ----------


def test_v074_drift_tracker_suppression_script_repins():
    """Narrow transparent re-pin governance: the live machinery drift tracker
    (profiles/v074-readiness-inventory-drift) and the v074 tag decision
    evidence index pin exact current bytes of the two migrated suppression
    validators — digest/byte_count only, no raw measurement evidence touched.
    The digest-pin-recheck-744 script is not pinned in either machinery
    artifact (zero hit), so no re-pin was needed for it."""
    expected = {
        'scripts/validate_suppression_provenance.py': ('34276417ec9d066ae14025bd8a72d5f02e9d92991dfc71dadea6fdc70303e94c', 8543),
        'scripts/validate_suppression_provenance_coverage.py': ('01f46f007aab798a10b134e0e62c71d43da1143eff070157d745b0a9a1938e03', 5699),
    }
    for machinery in ['profiles/v074-readiness-inventory-drift/v0.json', 'metrics/v074-tag-decision-evidence-index/v0.json']:
        text = (REPO / machinery).read_text()
        for rel, (digest, size) in expected.items():
            raw = (REPO / rel).read_bytes()
            assert (hashlib.sha256(raw).hexdigest(), len(raw)) == (digest, size), f'{rel} current bytes must match the re-pinned triple'
            assert f'"sha256": "{digest}"' in text, f'{machinery} must carry the exact re-pinned digest for {rel}'
        assert 'validate_digest_pin_recheck_744' not in text, 'digest-pin-recheck-744 must stay unpinned in live machinery — zero hit confirmed'
