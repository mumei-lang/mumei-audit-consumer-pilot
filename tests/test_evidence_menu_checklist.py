import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_evidence_menu_checklist as v


def write(root, mut=None, valid_pin=True):
    bundle = root / "bundle"
    bundle.mkdir(parents=True)
    (bundle / "PINNED_SOURCE.json").write_text("{}")
    digest = hashlib.sha256((bundle / "PINNED_SOURCE.json").read_bytes()).hexdigest() if valid_pin else "0" * 64
    doc = {
        "schema": v.SCHEMA,
        "subject": {"bundle_path": "bundle", "bundle_pin_sha256": digest, "plan_digest": "1" * 64},
        "checks": [{"id": "digest", "evidence_class": "digest_integrity", "status": "verified", "evidence_reference": "x", "notes": ""}],
        "boundary": v.BOUNDARY,
    }
    if mut:
        mut(doc)
    (root / "EVIDENCE_MENU_CHECKLIST.json").write_text(json.dumps(doc, sort_keys=True))


def validate(tmp_path):
    return v.validate(tmp_path)


def test_valid(tmp_path):
    write(tmp_path)
    result, code = validate(tmp_path)
    assert code == 0 and result["outcome"] == "verified", result["problems"]


def test_missing(tmp_path):
    _result, code = validate(tmp_path)
    assert code == 1


def assert_problem(tmp_path, problem, mut=None, valid_pin=True):
    write(tmp_path, mut, valid_pin)
    result, code = validate(tmp_path)
    assert code == 1 and problem in result["problems"]


def test_pin_mismatch(tmp_path):
    assert_problem(tmp_path, "subject.bundle_pin_sha256: mismatch", valid_pin=False)


def test_unknown_class(tmp_path):
    assert_problem(tmp_path, "checks[0].evidence_class: unknown", lambda x: x["checks"][0].update(evidence_class="semantic_correctness"))


def test_unknown_status(tmp_path):
    assert_problem(tmp_path, "checks[0].status: unknown", lambda x: x["checks"][0].update(status="approved"))


def test_duplicate_id(tmp_path):
    assert_problem(tmp_path, "checks[1].id: duplicate", lambda x: x["checks"].append(dict(x["checks"][0])))


def test_boundary_mutation(tmp_path):
    assert_problem(tmp_path, "checklist.boundary: exact mismatch", lambda x: x.update(boundary="x"))


def test_escape_subject(tmp_path):
    write(tmp_path, lambda x: x["subject"].update(bundle_path="../outside"))
    _result, code = validate(tmp_path)
    assert code == 1


def test_round3_rehearsal_checklist_validates_and_references_existing_bundle_files():
    root = Path(__file__).resolve().parents[1] / "evidence" / "adoption-rehearsals" / "iteration2-round3"
    result, code = v.validate(root)
    assert code == 0 and result["outcome"] == "verified"
    doc = json.loads((root / "EVIDENCE_MENU_CHECKLIST.json").read_text())
    assert {c["evidence_class"] for c in doc["checks"]} == v.CLASSES
    statuses = {c["id"]: c["status"] for c in doc["checks"]}
    assert statuses["stage2-vacuity-control-closure"] == "not_established"
    assert statuses["stage4-broad-executor-rerun"] == "not_applicable"
    for check in doc["checks"]:
        reference = check["evidence_reference"]
        if reference.startswith("bundle/"):
            assert (root / reference).is_file(), reference


def test_round4_rehearsal_checklist_validates_and_marks_new_closure_honestly():
    root = Path(__file__).resolve().parents[1] / "evidence" / "adoption-rehearsals" / "iteration2-round4"
    result, code = v.validate(root)
    assert code == 0 and result["outcome"] == "verified"
    doc = json.loads((root / "EVIDENCE_MENU_CHECKLIST.json").read_text())
    assert {c["evidence_class"] for c in doc["checks"]} == v.CLASSES
    statuses = {c["id"]: c["status"] for c in doc["checks"]}
    assert statuses["stage2-vacuity-control-closure"] == "verified"
    assert statuses["sidecar-exact-transcript-replay"] == "not_established"
    assert statuses["stage5-composed-report-consistency"] == "not_established"
    assert statuses["executor-environment-negative-control"] == "verified"
    for check in doc["checks"]:
        reference = check["evidence_reference"]
        if reference.startswith("bundle/") and reference != "bundle/consumer_verification/measurement-replay-stage5-result.json":
            assert (root / reference).is_file(), reference
