"""Containment-migration regression tests for the validator batch.

Covers validate_golden_path_crosscheck, validate_clean_journey_longitudinal_matrix
and validate_schema_registry_crosscheck_tracking after their migration onto the
canonical evidence_containment.strict_relpath: every traversal carrier the old
inline helpers missed (backslash, drive prefix, tilde, dot components,
non-normalized paths) must now fail closed, and the validation outcome on the
committed valid evidence must be unchanged.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import validate_clean_journey_longitudinal_matrix as matrix  # noqa: E402
from scripts import validate_golden_path_crosscheck as golden  # noqa: E402
from scripts import validate_schema_registry_crosscheck_tracking as tracking  # noqa: E402

R = Path(__file__).resolve().parents[1]
GOLDEN_ARTIFACT = R / "fixtures/t7-golden-path-crosscheck/v0.json"
MATRIX_ARTIFACT = R / "fixtures/t7-clean-journey-longitudinal/v0.json"
TRACKING_ARTIFACT = R / "metrics/schema-registry-crosscheck-tracking/v0.json"

TRAVERSAL_CARRIERS = [
    "../escape",
    "a/../../escape",
    "/absolute/path",
    "c:/windows-drive",
    "a\\backslash",
    "..\\windows-traversal",
    "~/tilde",
    "./dot-prefixed",
    "a/./dot-component",
    "a//empty-component",
    "a/b/../non-normalized",
    "a\x00nul",
]


def _mutate(artifact, tmp_path, fn):
    doc = json.loads(artifact.read_text())
    fn(doc)
    probe = tmp_path / "mutated.json"
    probe.write_text(json.dumps(doc))
    return probe


# ---------------------------------------------------------------------------
# golden path crosscheck
# ---------------------------------------------------------------------------


def test_golden_valid_evidence_outcome_unchanged():
    result = golden.validate(R, GOLDEN_ARTIFACT)
    assert result["outcome"] == "verified", result
    assert result["inventory"]["criteria_checked"] == 7


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_golden_reference_carriers_fail_closed(tmp_path, evil):
    probe = _mutate(GOLDEN_ARTIFACT, tmp_path, lambda d: d.update(evidence_root=evil))
    result = golden.validate(R, probe)
    assert result["outcome"] == "not_established"
    assert any("unsafe reference path" in p for p in result["problems"])


def test_golden_required_records_traversal_rejected_directly(tmp_path):
    """Direct proof: a traversal entry in required_records is a structured
    problem and is never read."""
    doc = json.loads(GOLDEN_ARTIFACT.read_text())
    fixture_path = R / doc["source_fixture"]
    fixture = json.loads(fixture_path.read_text())
    # build a self-contained copy tree so pinned evidence stays untouched
    import shutil
    tree = tmp_path / "tree"
    tree.mkdir()
    shutil.copytree(R / doc["evidence_root"], tree / "evidence")
    evil = "../../../etc/passwd"
    fixture["required_records"] = fixture.get("required_records", []) + [evil]
    (tree / "fixture.json").write_text(json.dumps(fixture))
    doc["evidence_root"] = str((tree / "evidence").relative_to(R)) if str(tree).startswith(str(R)) else None
    # the copy tree lives outside the repo, so point via a repo-internal symlink-free copy instead
    inside = R / "fixtures/.tmp-crosscheck-probe"
    shutil.copytree(tree, inside, dirs_exist_ok=True)
    try:
        doc["evidence_root"] = "fixtures/.tmp-crosscheck-probe/evidence"
        doc["source_fixture"] = "fixtures/.tmp-crosscheck-probe/fixture.json"
        probe = tmp_path / "doc.json"
        probe.write_text(json.dumps(doc))
        result = golden.validate(R, probe)
        assert result["outcome"] == "not_established"
        assert any("strict contained POSIX relpath" in p for p in result["problems"]), result["problems"]
    finally:
        shutil.rmtree(inside)


# ---------------------------------------------------------------------------
# clean-journey longitudinal matrix
# ---------------------------------------------------------------------------


def test_matrix_valid_evidence_outcome_unchanged():
    result = matrix.validate(R, MATRIX_ARTIFACT)
    assert result["outcome"] == "verified", result


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_matrix_record_path_carriers_fail_closed(tmp_path, evil):
    def mutate(d):
        entry = d["entries"][0]
        record = dict(entry["key_records"][0])
        record["path"] = evil
        entry["key_records"] = [record] + entry["key_records"][1:]
    probe = _mutate(MATRIX_ARTIFACT, tmp_path, mutate)
    result = matrix.validate(R, probe)
    assert result["outcome"] == "not_established"
    assert any("unsafe record path" in p for p in result["problems"]), result["problems"]


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_matrix_evidence_root_carriers_fail_closed(tmp_path, evil):
    def mutate(d):
        d["entries"][0]["evidence_root"] = evil
    probe = _mutate(MATRIX_ARTIFACT, tmp_path, mutate)
    result = matrix.validate(R, probe)
    assert result["outcome"] == "not_established"


# ---------------------------------------------------------------------------
# schema-registry crosscheck tracking
# ---------------------------------------------------------------------------


def test_tracking_valid_evidence_outcome_unchanged():
    result = tracking.validate(R, TRACKING_ARTIFACT)
    assert result["outcome"] == "verified", result


@pytest.mark.parametrize("evil", TRAVERSAL_CARRIERS)
def test_tracking_profile_path_carriers_fail_closed(tmp_path, evil):
    probe = _mutate(TRACKING_ARTIFACT, tmp_path, lambda d: d.update(crosscheck_profile=evil))
    result = tracking.validate(R, probe)
    assert result["outcome"] == "not_established"
    assert any("unsafe crosscheck profile path" in p for p in result["problems"])


# ---------------------------------------------------------------------------
# canonical wiring + mutation regression for the weakened inline helpers
# ---------------------------------------------------------------------------


def test_batch_validators_use_canonical_strict_relpath():
    for script in (
        "validate_golden_path_crosscheck.py",
        "validate_clean_journey_longitudinal_matrix.py",
        "validate_schema_registry_crosscheck_tracking.py",
    ):
        source = (R / "scripts" / script).read_text()
        assert "evidence_containment" in source, script
        assert "_strict_relpath" in source, script
        # the inline weakened helper shape must be gone
        assert "is_absolute() and '..' not in" not in source, script


def test_mutation_regression_inline_safe_accepts_what_strict_rejects():
    """Non-vacuity: the old inline safe() really accepted drive-prefixed and
    non-normalized paths that the canonical strict_relpath rejects — proof
    the migration closes a live gap rather than renaming one."""
    def old_safe(x):
        return isinstance(x, str) and x and not Path(x).is_absolute() and ".." not in Path(x).parts

    gap_carriers = ["c:/windows-drive", "a//empty", "./dot", "a\\backslash"]
    for carrier in gap_carriers:
        assert old_safe(carrier), f"old inline helper should accept {carrier!r}"
        from scripts.evidence_containment import strict_relpath
        assert strict_relpath(carrier) is None, f"canonical must reject {carrier!r}"
