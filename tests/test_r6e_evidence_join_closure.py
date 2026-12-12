"""R6e evidence_join validate/artifact containment closure tests.

Regression suite for the canonical pin-read closure migration of
scripts/evidence_join.py. Pre-migration, validate() ran
`(root / a["path"]).resolve()` — erasing symlink identity — and then read
digest bytes directly: an outside victim behind a symlinked artifact target
was read exactly once and the join still validated verified (read-and-pass).
Builder mode artifact() read the same vendored bytes with no closure at
all. Post-migration both modes compute the canonical artifact_read_closure
(strict lexical relpath + pin_read_problems carrier closure) before any
byte read: symlinked/non-regular carriers, escape, absolute/traversal/
backslash/dot/non-string paths are never opened. Validator mode keeps the
legacy ordinary problem surface per entry (per-entry isolation, no
over-gating of unrelated entries); builder mode hard-stops with zero bytes
read. `.resolve()` no longer erases symlink identity anywhere.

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

import scripts.evidence_join as ej

REPO = Path(__file__).resolve().parents[1]
JOIN_DOC = 'evidence/evidence-join/native-object-acceptance-v0.json'
CERT_REL = 'evidence/native-object-acceptance/bundle/proof-cert.json'
BYTE_EXACT = ('1a457e02534af34055ca38fb0911f140ddfe336d84ebb2e1a44f05db5f325507', 5761)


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
        root_real = str(root.resolve())
        count = 0
        for p in self.records:
            try:
                count += 1 if str(p.resolve()).startswith(root_real) else 0
            except OSError:
                pass
        return count


def copy_native_tree(tmp_path):
    work = tmp_path / 'repo'
    shutil.copytree(REPO / 'evidence/native-object-acceptance', work / 'evidence/native-object-acceptance')
    return work


def join_doc():
    return json.loads((REPO / JOIN_DOC).read_text())


def symlink_at(target, victim):
    victim.write_bytes(target.read_bytes())
    original = victim.read_bytes()
    target.unlink()
    target.symlink_to(victim)
    return original


# ---------- validator mode ----------

def test_validate_symlinked_artifact_zero_read(tmp_path, monkeypatch):
    """Independent repro regression: byte-identical victim behind the
    symlinked artifact target — pre-migration resolve()+read followed it
    exactly once and still verified. Post-migration the entry is never
    opened and the lexical identity is never erased."""
    work = copy_native_tree(tmp_path)
    victim = tmp_path / 'victim-cert.json'
    original = symlink_at(work / CERT_REL, victim)
    counter = ReadCounter(monkeypatch)
    result = ej.validate(join_doc(), work)
    assert result['outcome'] == 'not_established'
    assert any('missing or unsafe path' in problem for problem in result['problems'])
    assert counter.of(victim) == 0, 'victim bytes must never be read through the symlink'
    assert victim.read_bytes() == original


def test_validate_fifo_no_hang(tmp_path):
    work = copy_native_tree(tmp_path)
    target = work / CERT_REL
    target.unlink()
    os.mkfifo(target)
    result = ej.validate(join_doc(), work)  # would hang forever if read
    assert result['outcome'] == 'not_established'
    assert any('missing or unsafe path' in problem for problem in result['problems'])


def test_validate_parent_component_symlink_closure(tmp_path, monkeypatch):
    work = copy_native_tree(tmp_path)
    bundle = work / 'evidence/native-object-acceptance/bundle'
    outside = tmp_path / 'outside-bundle'
    shutil.copytree(bundle, outside)
    shutil.rmtree(bundle)
    bundle.symlink_to(outside, target_is_directory=True)
    victim_read = ReadCounter(monkeypatch)
    result = ej.validate(join_doc(), work)
    assert result['outcome'] == 'not_established'
    assert victim_read.under(outside) == 0, 'no bytes may be read through the symlinked parent'


@pytest.mark.parametrize('bad_path', [
    '/etc/passwd',
    '../outside.json',
    'evidence/../etc/passwd',
    'evidence\\..\\escape',
    './proof-cert.json',
    'a/./b',
])
def test_validate_lexical_closure_no_read(tmp_path, monkeypatch, bad_path):
    """Document-controlled lexical violations are ordinary validation
    problems — the entry is never opened, no byte is read, and the
    validator never crashes."""
    work = copy_native_tree(tmp_path)
    doc = join_doc()
    doc['artifacts'][0]['path'] = bad_path
    counter = ReadCounter(monkeypatch)
    result = ej.validate(doc, work)
    assert result['outcome'] == 'not_established'
    assert any('missing or unsafe path' in problem for problem in result['problems'])
    assert not any(bad_path in str(record) for record in counter.records), 'lexically invalid paths must never reach the filesystem'


@pytest.mark.parametrize('bad_path', [None, 7, ['evidence/x'], {'p': 'x'}])
def test_validate_non_string_path_fail_closed(tmp_path, bad_path):
    """Non-string paths previously crashed inside Path(); they are now
    fail-closed ordinary validation problems."""
    work = copy_native_tree(tmp_path)
    doc = join_doc()
    doc['artifacts'][0]['path'] = bad_path
    result = ej.validate(doc, work)
    assert result['outcome'] == 'not_established'
    assert any('missing or unsafe path' in problem for problem in result['problems'])


def test_validate_missing_file_legacy_semantics(tmp_path):
    work = copy_native_tree(tmp_path)
    (work / CERT_REL).unlink()
    result = ej.validate(join_doc(), work)
    assert result['outcome'] == 'not_established'
    assert any('missing or unsafe path' in problem for problem in result['problems'])


def test_validate_dotdot_legacy_semantics():
    doc = join_doc()
    doc['artifacts'][0]['path'] = '../proof-cert.json'
    result = ej.validate(doc, REPO)
    assert result['outcome'] == 'not_established'
    assert any('missing or unsafe path' in problem for problem in result['problems'])


def test_validate_digest_mismatch_ordinary_semantics():
    doc = join_doc()
    doc['artifacts'][0]['sha256'] = '0' * 64
    result = ej.validate(doc, REPO)
    assert result['outcome'] == 'not_established'
    assert any('digest or byte count mismatch' in problem for problem in result['problems'])


def test_validate_per_entry_isolation(tmp_path, monkeypatch):
    """One contaminated entry must not over-gate independent entries: the
    sibling artifact in the same document is still genuinely read and its
    digest verified."""
    work = copy_native_tree(tmp_path)
    victim = tmp_path / 'victim-cert'
    symlink_at(work / CERT_REL, victim)
    counter = ReadCounter(monkeypatch)
    result = ej.validate(join_doc(), work)
    assert result['outcome'] == 'not_established'
    bundle_reads = counter.under(work / 'evidence/native-object-acceptance/bundle')
    assert bundle_reads > 0, 'uncontaminated sibling entries are still read — per-entry isolation, no over-gating'


def test_validate_sibling_unrelated_contamination_isolation(tmp_path):
    work = copy_native_tree(tmp_path)
    sibling = work / 'evidence/unrelated-sibling'
    sibling.mkdir(parents=True)
    victim = tmp_path / 'sibling-victim'
    victim.write_bytes(b'sibling')
    (sibling / 'link').symlink_to(victim)
    result = ej.validate(join_doc(), work)
    assert result['outcome'] == 'verified', result['problems']


def test_validate_clean_nonvacuity_real_reads(tmp_path, monkeypatch):
    work = copy_native_tree(tmp_path)
    counter = ReadCounter(monkeypatch)
    result = ej.validate(join_doc(), work)
    assert result['outcome'] == 'verified', result['problems']
    assert counter.under(work / 'evidence/native-object-acceptance') >= 2


def test_validate_byte_exact_regression_pin():
    """validate() canonical serialization over all committed join artifacts
    is byte-identical to the pre-migration baseline — closure composition
    changed, verdict semantics never did."""
    outs = {}
    for f in sorted((REPO / 'evidence/evidence-join').glob('*.json')):
        outs[f.name] = ej.validate(json.loads(f.read_text()), REPO)
    blob = json.dumps(outs, sort_keys=True).encode()
    assert (hashlib.sha256(blob).hexdigest(), len(blob)) == BYTE_EXACT
    assert sum(1 for o in outs.values() if o['outcome'] == 'verified') == 11, 'clean verified count pins the nonvacuous baseline'


# ---------- builder mode ----------

def test_builder_symlinked_artifact_hard_stop(tmp_path, monkeypatch):
    work = tmp_path / 'repo'
    shutil.copytree(REPO / 'evidence/native-object-acceptance', work / 'evidence/native-object-acceptance')
    victim = tmp_path / 'victim-cert'
    symlink_at(work / CERT_REL, victim)
    monkeypatch.chdir(work)
    counter = ReadCounter(monkeypatch)
    with pytest.raises(ValueError):
        ej.build_examples()
    assert counter.of(victim) == 0, 'builder must hard-stop before reading victim bytes'


def test_builder_fifo_no_hang(tmp_path, monkeypatch):
    work = tmp_path / 'repo'
    shutil.copytree(REPO / 'evidence/native-object-acceptance', work / 'evidence/native-object-acceptance')
    target = work / CERT_REL
    target.unlink()
    os.mkfifo(target)
    monkeypatch.chdir(work)
    with pytest.raises(ValueError):  # would hang forever if read
        ej.build_examples()


def test_builder_clean_output_byte_exact(tmp_path, monkeypatch):
    """Builder mode on clean vendored evidence produces byte-identical
    artifacts — the closure never fires on regular files."""
    monkeypatch.chdir(REPO)
    built = ej.build_examples()
    assert len(built) == 2
    assert all(j['artifacts'] for j in built), 'builder output nonvacuity — artifacts pinned'
    committed = json.loads((REPO / JOIN_DOC).read_text())
    assert built[0]['artifacts'] == committed['artifacts'], 'builder artifact pins byte-identical to the committed join artifact'

# --- builder optional artifact closure regression (PR #417 blocking review) ---
# A present-but-contaminated optional fixed candidate (FIFO / dangling or
# victim symlink / non-regular) is never ordinary absence: pre-fix the
# .is_file() inclusion test silently downgraded the evidence composition
# (13 -> 12 artifacts); post-fix the build hard-stops with zero bytes read.

def copy_rounds(tmp_path, rounds):
    import shutil
    work = tmp_path / 'repo'
    for rnd in rounds:
        shutil.copytree(Path(f'evidence/iteration2-real-bundles/{rnd}'), work / f'evidence/iteration2-real-bundles/{rnd}')
    return work

@pytest.fixture
def chdir():
    import os
    cwd = os.getcwd()
    def go(path):
        os.chdir(path)
    yield go
    os.chdir(cwd)

def test_builder_round7_report_fifo_hard_stop(tmp_path, chdir):
    work = copy_rounds(tmp_path, ['round7'])
    target = work / 'evidence/iteration2-real-bundles/round7/protection/report.training.json'
    target.unlink()
    os.mkfifo(target)
    chdir(work)
    with pytest.raises(ValueError, match='zero silent downgrade'):
        ej.build_round7_real()

def test_builder_round7_report_dangling_symlink_hard_stop(tmp_path, chdir):
    work = copy_rounds(tmp_path, ['round7'])
    target = work / 'evidence/iteration2-real-bundles/round7/protection/report.training.json'
    target.unlink()
    target.symlink_to(tmp_path / 'nonexistent-victim')
    chdir(work)
    with pytest.raises(ValueError, match='zero silent downgrade'):
        ej.build_round7_real()

def test_builder_round7_report_valid_symlink_victim_zero_read(tmp_path, chdir, monkeypatch):
    work = copy_rounds(tmp_path, ['round7'])
    victim = tmp_path / 'victim-outside'
    victim.write_bytes(b'victim-bytes')
    target = work / 'evidence/iteration2-real-bundles/round7/protection/report.training.json'
    target.unlink()
    target.symlink_to(victim)
    counter = ReadCounter(monkeypatch)
    chdir(work)
    with pytest.raises(ValueError):
        ej.build_round7_real()
    assert not any('victim-outside' in str(r) for r in counter.records)

def test_builder_rounds456_stage_fifo_hard_stop(tmp_path, chdir):
    work = copy_rounds(tmp_path, ['round4', 'round5', 'round6'])
    target = work / 'evidence/iteration2-real-bundles/round4/consumer_verification/exact-executor-replay-result.json'
    target.unlink()
    os.mkfifo(target)
    chdir(work)
    with pytest.raises(ValueError, match='zero silent downgrade'):
        ej.build_rounds456_real()

def test_builder_rounds456_report_dangling_symlink_hard_stop(tmp_path, chdir):
    work = copy_rounds(tmp_path, ['round4', 'round5', 'round6'])
    target = work / 'evidence/iteration2-real-bundles/round4/report.training.json'
    target.unlink()
    target.symlink_to(tmp_path / 'nonexistent-victim')
    chdir(work)
    with pytest.raises(ValueError, match='zero silent downgrade'):
        ej.build_rounds456_real()

def test_builder_rounds456_stage_dangling_symlink_hard_stop(tmp_path, chdir):
    work = copy_rounds(tmp_path, ['round4', 'round5', 'round6'])
    target = work / 'evidence/iteration2-real-bundles/round5/consumer_verification/measurement-replay-stage1-result.json'
    if not target.exists():
        pytest.skip('round5 candidate absent in vendored evidence')
    target.unlink()
    target.symlink_to(tmp_path / 'nonexistent-victim')
    chdir(work)
    with pytest.raises(ValueError, match='zero silent downgrade'):
        ej.build_rounds456_real()

def test_builder_optional_ordinary_absent_still_skips(tmp_path, chdir):
    work = copy_rounds(tmp_path, ['round7'])
    (work / 'evidence/iteration2-real-bundles/round7/protection/report.training.json').unlink()
    chdir(work)
    joins = ej.build_round7_real()
    counts = [len(j['artifacts']) for j in joins]
    assert counts[0] == 12  # ordinary skip: composition shrinks by design, no hard-stop

def test_builder_clean_outputs_byte_exact_after_closure_fix(chdir, tmp_path):
    import hashlib
    work = copy_rounds(tmp_path, ['round4', 'round5', 'round6', 'round7'])
    chdir(work)
    blob = json.dumps(ej.build_round7_real() + ej.build_rounds456_real(), sort_keys=True).encode()
    assert hashlib.sha256(blob).hexdigest() == '77eeb9a5a97244f4bdd2d696f8e2a1a96acbb264adb8fabc69e8e60548132ed7'
    assert len(blob) == 45836
