"""R5a capture pinlist composition closure tests.

Regression suite for the canonical composition migration of the three capture
validators: validate_openrouter_preflight_forward_capture,
validate_llm_provenance_capture_static and
validate_lane_c_schema_v2_provenance_live. Pre-migration, check_pinset
detected symlink contamination yet compute() continued into source/capture/
vendored byte reads — an independent repro read an outside victim through a
symlinked source-manifest.json exactly once. Post-migration the canonical
bundle_entry_gate runs as a zero-byte hard-stop before ANY evidence byte
read: symlink and non-regular contamination raise before compute() proceeds,
surfacing as not_established through the existing fail-closed exception path.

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

import scripts.validate_lane_c_schema_v2_provenance_live as lane_c
import scripts.validate_llm_provenance_capture_static as llm_prov
import scripts.validate_openrouter_preflight_forward_capture as openrouter

REPO = Path(__file__).resolve().parents[1]

MODULES = [
    (openrouter, 'evidence/openrouter-preflight-forward-capture', 'metrics/openrouter-preflight-forward-capture/v0.json'),
    (llm_prov, 'evidence/mumei-agent-llm-provenance-capture', 'metrics/llm-provenance-capture-static/v0.json'),
    (lane_c, 'evidence/lane-c-schema-v2-provenance-live', 'metrics/lane-c-schema-v2-provenance-live/v0.json'),
]
NESTED_VICTIM = {
    'evidence/openrouter-preflight-forward-capture': 'lane-c-round5-2026-12-10/metadata.json',
    'evidence/mumei-agent-llm-provenance-capture': 'agent/config.py',
    'evidence/lane-c-schema-v2-provenance-live': 'raw/run.json',
}
BYTE_EXACT = {
    'evidence/openrouter-preflight-forward-capture': ('f17aa08074a6287f6c3858b2dcf9ddc116def10c562a9e0b8cde70ba4e16177f', 8846),
    'evidence/mumei-agent-llm-provenance-capture': ('928c6518549286cd63b1d2d9764dbcd989042f2677e807ea446134b0a780cf07', 3995),
    'evidence/lane-c-schema-v2-provenance-live': ('b05a0fea05986a3e890b5557962be2709ca775b0310ad1b6fca3c723b005a362', 11539),
}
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


def copy_tree(module, evidence_rel, artifact_rel, tmp_path):
    work = tmp_path / 'repo'
    shutil.copytree(REPO / evidence_rel, work / evidence_rel)
    artifact = work / artifact_rel
    artifact.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / artifact_rel, artifact)
    assert module.validate(work, artifact)['outcome'] == 'verified', 'clean fixture must verify — nonvacuity of the setup itself'
    return work, artifact


def symlink_victim(work, evidence_rel, rel, tmp_path):
    target = work / evidence_rel / rel
    victim = tmp_path / ('victim-' + rel.replace('/', '_'))
    victim.write_bytes(target.read_bytes())
    original = victim.read_bytes()
    target.unlink()
    target.symlink_to(victim)
    return victim, original


# ---------- attached repro regression: symlink victim zero-read ----------


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_repro_source_manifest_symlink_zero_read(module, evidence_rel, artifact_rel, tmp_path, monkeypatch):
    """Attached repro regression: source-manifest.json symlinked to an outside
    victim. Pre-migration the victim was read once despite detected
    contamination; post-migration zero reads, victim unchanged, never verified."""
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    victim, original = symlink_victim(work, evidence_rel, 'source-manifest.json', tmp_path)
    counter = ReadCounter(monkeypatch)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['outcome'] != 'verified'
    assert result['problems'] == HARD_STOP
    assert counter.of(victim) == 0, 'victim bytes must never be read through the symlink'
    assert victim.read_bytes() == original


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_nested_pinned_file_symlink_zero_read(module, evidence_rel, artifact_rel, tmp_path, monkeypatch):
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    victim, original = symlink_victim(work, evidence_rel, NESTED_VICTIM[evidence_rel], tmp_path)
    counter = ReadCounter(monkeypatch)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == HARD_STOP
    assert counter.of(victim) == 0
    assert victim.read_bytes() == original


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_stray_symlink_hard_stop(module, evidence_rel, artifact_rel, tmp_path, monkeypatch):
    """A stray symlink even at an unpinned path is contamination: hard-stop,
    zero reads — never read-and-judge."""
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    victim = tmp_path / 'stray-victim'
    victim.write_bytes(b'byte-identical-or-different-victim')
    (work / evidence_rel / 'stray-extra').symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == HARD_STOP
    assert counter.of(victim) == 0


# ---------- FIFO / nonregular hard-stop ----------


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_pinned_file_fifo_no_hang_hard_stop(module, evidence_rel, artifact_rel, tmp_path):
    """A FIFO replacing a pinned file must hard-stop without blocking: the
    gate detects nonregular entries via lstat and no byte is ever read."""
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    target = work / evidence_rel / NESTED_VICTIM[evidence_rel]
    target.unlink()
    os.mkfifo(target)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == HARD_STOP


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_stray_fifo_hard_stop(module, evidence_rel, artifact_rel, tmp_path):
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    os.mkfifo(work / evidence_rel / 'stray-fifo')
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == HARD_STOP


# ---------- root / ancestor symlink closure ----------


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_root_symlink_hard_stop(module, evidence_rel, artifact_rel, tmp_path, monkeypatch):
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    root = work / evidence_rel
    outside = tmp_path / 'outside-root'
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    victim = outside / 'source-manifest.json'
    counter = ReadCounter(monkeypatch)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == HARD_STOP
    assert counter.under(outside) == 0, 'no byte may be read through the symlinked root'
    assert counter.of(victim) == 0


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_ancestor_evidence_symlink_hard_stop(module, evidence_rel, artifact_rel, tmp_path):
    """A symlinked 'evidence' ancestor component is contamination closure —
    never silently followed."""
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    evidence = work / 'evidence'
    outside = tmp_path / 'evidence-outside'
    shutil.copytree(evidence, outside)
    shutil.rmtree(evidence)
    evidence.symlink_to(outside, target_is_directory=True)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] == HARD_STOP


# ---------- ordinary semantics preserved: no over-gating ----------


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_stray_regular_file_is_ordinary_problem_not_hard_stop(module, evidence_rel, artifact_rel, tmp_path):
    """A stray regular file is not contamination: the legacy file-set mismatch
    semantics degrade the outcome through ordinary problems — evidence bytes
    are still read and judged, never hard-stopped."""
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    (work / evidence_rel / 'stray-regular.txt').write_bytes(b'ordinary extra file')
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] != HARD_STOP, 'ordinary drift must keep legacy read-and-judge semantics'
    assert any('file set mismatch' in problem for problem in result['problems'])


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_pin_mismatch_is_ordinary_problem_not_hard_stop(module, evidence_rel, artifact_rel, tmp_path):
    """Byte drift in a pinned regular file is ordinary evidence mismatch —
    read-and-judge semantics preserved, never a contamination hard-stop."""
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    target = work / evidence_rel / NESTED_VICTIM[evidence_rel]
    target.write_bytes(target.read_bytes() + b' ')
    result = module.validate(work, artifact)
    assert result['outcome'] == 'not_established'
    assert result['problems'] != HARD_STOP


# ---------- tree isolation ----------


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_sibling_tree_contamination_no_effect(module, evidence_rel, artifact_rel, tmp_path):
    """Independent tree isolation: symlink contamination in an unrelated
    sibling evidence tree must not over-gate this validator's tree."""
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    sibling = work / 'evidence' / 'unrelated-sibling'
    sibling.mkdir(parents=True)
    victim = tmp_path / 'sibling-victim'
    victim.write_bytes(b'sibling victim bytes')
    (sibling / 'bad').symlink_to(victim)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'verified', result['problems']


# ---------- clean nonvacuity ----------


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_clean_nonvacuity_real_reads_and_verified(module, evidence_rel, artifact_rel, tmp_path, monkeypatch):
    work, artifact = copy_tree(module, evidence_rel, artifact_rel, tmp_path)
    counter = ReadCounter(monkeypatch)
    result = module.validate(work, artifact)
    assert result['outcome'] == 'verified', result['problems']
    assert counter.under(work / evidence_rel) > 3, 'the counter must observe real evidence byte reads — nonvacuity'


# ---------- byte-exact regression pin ----------


@pytest.mark.parametrize('module,evidence_rel,artifact_rel', MODULES)
def test_byte_exact_regression_pin(module, evidence_rel, artifact_rel):
    """compute() over the real vendored evidence is byte-identical to the
    pre-migration baseline (independently captured before the migration):
    sha256/bytes of the canonical {problems, result} serialization."""
    problems, result = module.compute(REPO)
    assert problems == []
    blob = json.dumps({'problems': problems, 'result': result}, sort_keys=True).encode()
    want_sha, want_bytes = BYTE_EXACT[evidence_rel]
    assert hashlib.sha256(blob).hexdigest() == want_sha
    assert len(blob) == want_bytes


# ---------- docs pin governance: transparent addendum triple regression ----------


def test_shape_probe_doc_addendum_triples():
    """Narrow transparent re-pin governance: historical rolling rows in the
    shape-probe doc are byte-immutable (still present verbatim), and the R5a
    addendum triples parse as exact current validator bytes — one row per
    migrated script, script name/sha256/byte_count as a triple."""
    doc = (REPO / 'docs/analysis/2026-12-12-openrouter-exact-producer-shape-probe.md').read_text()
    historical = {
        'scripts/validate_openrouter_preflight_forward_capture.py': ('f578769612779b7e544b6a130f1402d5977cd680ff47c75f8f6d35944dab8209', 18332),
        'scripts/validate_lane_c_schema_v2_provenance_live.py': ('e5ff7e23a886647e3a5ee94bcfc7291bc67ed5e9538a5b7e440c9d93cff6a289', 34309),
        'scripts/validate_llm_provenance_capture_static.py': ('88fc32a0bc93d56a408ca790a70cc89dbdabe8b1e0d8e5b0c4410d8f4066ca7d', 17293),
    }
    for rel, (digest, size) in historical.items():
        assert f'| `{rel}` | `{digest}` | {size} |' in doc, 'historical rolling rows are byte-immutable'
    assert 'R5a containment migration transparent supersession addendum' in doc
    addendum_section = doc.split('R5a containment migration transparent supersession addendum', 1)[1]
    addendum = addendum_section.split('\n### ', 1)[0]  # scope parse to the R5a section only
    triples = {}
    import re
    for match in re.finditer(r'\| `(scripts/[^`]+)` \| `([0-9a-f]{64})` \| (\d+) \|', addendum):
        triples[match.group(1)] = (match.group(2), int(match.group(3)))
    assert len(triples) == 3, 'exactly three addendum triple rows, one per migrated validator'
    for rel, historical_triple in historical.items():
        assert rel in triples, f'addendum triple missing for {rel}'
        raw = (REPO / rel).read_bytes()
        assert (hashlib.sha256(raw).hexdigest(), len(raw)) == triples[rel], f'addendum triple must match current bytes for {rel}'
        assert triples[rel] != historical_triple, 'migration must change validator bytes — nonvacuity of the supersession'
