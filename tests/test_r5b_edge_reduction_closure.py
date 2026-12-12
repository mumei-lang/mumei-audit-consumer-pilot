"""R5b independent-reverification edge-reduction composition closure tests.

Regression suite for the canonical composition migration of
validate_independent_reverification_edge_reduction. Pre-migration, compute()
appended symlink-contamination problems for the downstream scan trees and the
manual pinset composition detected contamination inside check_pinset — yet
compute() continued unconditionally into exact/vacuity/preflight/capture byte
reads. An independent repro read an outside victim through a symlinked
iteration2-exact-environment-replay/round4.json exactly once even though the
contamination had already been detected. Post-migration, compute() runs the
canonical bundle_entry_gate over all seven vendored evidence trees as a
zero-byte hard-stop before ANY evidence byte is read anywhere: contamination
raises before compute() proceeds, surfacing as not_established through the
existing fail-closed exception path.

Fixtures are read-only copies of the vendored evidence trees; no network, no
LLM, no target execution.
"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scripts.validate_independent_reverification_edge_reduction as edge

REPO = Path(__file__).resolve().parents[1]

EVIDENCE_RELS = [
    'evidence/iteration2-exact-environment-replay',
    'evidence/prompt-round2-antecedent-vacuity-recheck',
    'evidence/openrouter-preflight-capture',
    'evidence/openrouter-preflight-forward-capture',
    'evidence/domain-lint-baseline-recheck',
    'evidence/mumei-agent-llm-provenance-capture',
    'evidence/lane-c-schema-v2-provenance-live',
]
METRIC_RELS = [
    'metrics/openrouter-preflight-forward-capture/v0.json',
    'metrics/llm-provenance-capture-static/v0.json',
    'metrics/lane-c-schema-v2-provenance-live/v0.json',
]
# One representative deep victim per vendored tree: downstream scan trees
# whose bytes compute() reads directly plus the four manual pinset trees.
TREE_VICTIM = {
    'evidence/iteration2-exact-environment-replay': 'round4.json',
    'evidence/prompt-round2-antecedent-vacuity-recheck': 'raw/round1-armA.json',
    'evidence/openrouter-preflight-capture': 'producer-shape-2026-12-12/request-body.json',
    'evidence/openrouter-preflight-forward-capture': 'lane-c-round5-2026-12-10/metadata.json',
    'evidence/domain-lint-baseline-recheck': 'llm-contract-openai__gpt-6-luna.measurement-input.json',
    'evidence/mumei-agent-llm-provenance-capture': 'agent/config.py',
    'evidence/lane-c-schema-v2-provenance-live': 'raw/run.json',
}
BYTE_EXACT = ('15949556fd27872e3644a1f507edfe02ba385f6e2ff15bc65242283a77ee985f', 30048)
HARD_STOP = ['vendored evidence unreadable: ValueError']


class ReadCounter:
    def __init__(self, monkeypatch):
        self.records = []
        orig = Path.read_bytes

        def wrapped(p, *a, **k):
            self.records.append(Path(p))
            return orig(p, *a, **k)

        monkeypatch.setattr(Path, 'read_bytes', wrapped)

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
        root_real = root.resolve()
        count = 0
        for p in self.records:
            try:
                count += 1 if str(p.resolve()).startswith(str(root_real)) else 0
            except OSError:
                pass
        return count


def copy_evidence(tmp_path):
    work = tmp_path / 'repo'
    for rel in EVIDENCE_RELS:
        shutil.copytree(REPO / rel, work / rel)
    for rel in METRIC_RELS:
        target = work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, target)
    artifact = work / 'metrics/independent-reverification-edge-reduction/v0.json'
    artifact.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / 'metrics/independent-reverification-edge-reduction/v0.json', artifact)
    assert edge.validate(work, artifact)['outcome'] == 'verified', 'clean fixture must verify — nonvacuity of the setup itself'
    return work, artifact


def symlink_victim(work, tree_rel, rel, tmp_path):
    target = work / tree_rel / rel
    victim = tmp_path / ('victim-' + tree_rel.split('/')[-1] + '-' + rel.replace('/', '_'))
    victim.write_bytes(target.read_bytes())
    original = victim.read_bytes()
    target.unlink()
    target.symlink_to(victim)
    return victim, original


@pytest.mark.parametrize('tree_rel', sorted(TREE_VICTIM))
def test_repro_pinned_file_symlink_zero_read(tmp_path, monkeypatch, tree_rel):
    """Independent repro regression: a symlinked deep evidence file must not
    have its victim bytes read even once — pre-migration compute() proceeded
    into the tree reads despite detected contamination."""
    work, artifact = copy_evidence(tmp_path)
    victim, original = symlink_victim(work, tree_rel, TREE_VICTIM[tree_rel], tmp_path)
    counter = ReadCounter(monkeypatch)
    result = edge.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == HARD_STOP
    assert counter.of(victim) == 0, 'victim bytes must never be read through the symlink'
    assert victim.read_bytes() == original, 'victim bytes unchanged'


@pytest.mark.parametrize('tree_rel', sorted(TREE_VICTIM))
def test_stray_symlink_hard_stop(tmp_path, monkeypatch, tree_rel):
    work, artifact = copy_evidence(tmp_path)
    victim = tmp_path / 'stray-victim'
    victim.write_bytes(b'stray')
    stray = work / tree_rel / 'stray-link'
    stray.symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    result = edge.validate(work, artifact)
    assert result['problems'] == HARD_STOP
    assert counter.of(victim) == 0
    stray.unlink()
    victim.unlink()


@pytest.mark.parametrize('tree_rel', sorted(TREE_VICTIM))
def test_pinned_fifo_no_hang(tmp_path, tree_rel):
    """A FIFO at the pinned file position must hard-stop without blocking —
    pre-gate byte reads would hang on the blocking carrier."""
    work, artifact = copy_evidence(tmp_path)
    target = work / tree_rel / TREE_VICTIM[tree_rel]
    target.unlink()
    os.mkfifo(target)
    result = edge.validate(work, artifact)  # would hang forever if read
    assert result['problems'] == HARD_STOP


@pytest.mark.parametrize('tree_rel', sorted(TREE_VICTIM))
def test_stray_fifo_no_hang(tmp_path, tree_rel):
    work, artifact = copy_evidence(tmp_path)
    os.mkfifo(work / tree_rel / 'stray-fifo')
    result = edge.validate(work, artifact)
    assert result['problems'] == HARD_STOP


@pytest.mark.parametrize('tree_rel', sorted(TREE_VICTIM))
def test_tree_root_symlink_hard_stop(tmp_path, tree_rel):
    work, artifact = copy_evidence(tmp_path)
    root = work / tree_rel
    outside = tmp_path / ('outside-' + tree_rel.split('/')[-1])
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = edge.validate(work, artifact)
    assert result['problems'] == HARD_STOP


def test_evidence_ancestor_symlink_hard_stop(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    evidence = work / 'evidence'
    outside = tmp_path / 'evidence-outside'
    shutil.copytree(evidence, outside)
    shutil.rmtree(evidence)
    evidence.symlink_to(outside, target_is_directory=True)
    result = edge.validate(work, artifact)
    assert result['problems'] == HARD_STOP


def test_stray_regular_file_ordinary_semantics(tmp_path):
    """A stray regular file is not contamination: the gate passes and the
    pinlist file-set comparison degrades through ordinary read-and-judge
    problems — no over-gating into the hard-stop surface."""
    work, artifact = copy_evidence(tmp_path)
    (work / 'evidence/iteration2-exact-environment-replay/stray-regular.txt').write_bytes(b'stray')
    result = edge.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] != HARD_STOP, 'ordinary evidence problems must not be rewritten into the hard-stop surface'
    assert any('file set mismatch' in problem for problem in result['problems'])


def test_pin_mismatch_ordinary_semantics(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / 'evidence/iteration2-exact-environment-replay/round4.json'
    path.write_bytes(path.read_bytes() + b' ')
    result = edge.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] != HARD_STOP
    assert any('pin mismatch' in problem for problem in result['problems'])


def test_pinlist_absent_ordinary_semantics(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    (work / 'evidence/prompt-round2-antecedent-vacuity-recheck/CONSUMER_PINLIST.sha256').unlink()
    result = edge.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] != HARD_STOP
    assert any('pinlist absent' in problem for problem in result['problems'])


def test_sibling_unrelated_contamination_isolation(tmp_path):
    """Contamination in a directory outside every gated evidence tree must
    not gate this validator — each gate scopes strictly to its own tree."""
    work, artifact = copy_evidence(tmp_path)
    sibling = work / 'evidence/unrelated-sibling'
    sibling.mkdir(parents=True)
    victim = tmp_path / 'sibling-victim'
    victim.write_bytes(b'sibling')
    (sibling / 'link').symlink_to(victim)
    result = edge.validate(work, artifact)
    assert result['outcome'] == 'verified', result['problems']


def test_clean_nonvacuity_real_reads(tmp_path, monkeypatch):
    work, artifact = copy_evidence(tmp_path)
    counter = ReadCounter(monkeypatch)
    result = edge.validate(work, artifact)
    assert result['outcome'] == 'verified', result['problems']
    for tree_rel in EVIDENCE_RELS:
        assert counter.under((work / tree_rel).resolve()) > 0, 'clean validation must read real evidence bytes in ' + tree_rel


def test_byte_exact_regression_pin():
    """compute() canonical serialization against the real vendored evidence
    is byte-identical to the pre-migration baseline: same problems, same
    result bytes — the migration changes closure composition, never verdict
    semantics. Pin verified baseline-vs-branch during R5b development."""
    problems, result = edge.compute(REPO)
    blob = json.dumps({'problems': problems, 'result': result}, sort_keys=True).encode()
    assert (hashlib.sha256(blob).hexdigest(), len(blob)) == BYTE_EXACT
    assert problems == [], 'clean vendored evidence must produce zero problems — nonvacuity of the byte-exact pin'


def test_validate_verified_on_real_evidence():
    result = edge.validate(REPO, REPO / 'metrics/independent-reverification-edge-reduction/v0.json')
    assert result['outcome'] == 'verified', result['problems']


# ---------- docs pin governance: transparent addendum triple regression ----------


def test_shape_probe_doc_r5b_addendum_triple():
    """Narrow transparent re-pin governance: the historical rolling row for
    the edge-reduction validator in the shape-probe doc is byte-immutable
    (still present verbatim), and the R5b addendum triple parses as the
    exact current validator bytes."""
    doc = (REPO / 'docs/analysis/2026-12-12-openrouter-exact-producer-shape-probe.md').read_text()
    historical_triple = ('e6f65f4ea6c062e842b5e8c55ccbc3ca364256a60314bfc4d9a23e65f69b00f4', 53864)
    rel = 'scripts/validate_independent_reverification_edge_reduction.py'
    assert f'| `{rel}` | `{historical_triple[0]}` | {historical_triple[1]} |' in doc, 'historical rolling row is byte-immutable'
    assert 'R5b containment migration transparent supersession addendum' in doc
    addendum = doc.split('R5b containment migration transparent supersession addendum', 1)[1]
    import re
    triples = {}
    for match in re.finditer(r'\| `(scripts/[^`]+)` \| `([0-9a-f]{64})` \| (\d+) \|', addendum):
        triples[match.group(1)] = (match.group(2), int(match.group(3)))
    assert len(triples) == 1, 'exactly one R5b addendum triple row, for the migrated validator'
    assert rel in triples
    raw = (REPO / rel).read_bytes()
    assert (hashlib.sha256(raw).hexdigest(), len(raw)) == triples[rel], 'addendum triple must match current bytes'
    assert triples[rel] != historical_triple, 'migration must change validator bytes — nonvacuity of the supersession'
