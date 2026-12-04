"""narrow_domain independent recomputation tests — consumer-pilot machinery
preparation for future narrow_domain application lanes (mumei-demo#571 surface).
Synthetic fixtures only — no real lane exists and none is touched."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import narrow_domain_independent as ndi
import recheck_decision_application as rda

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "evidence" / "decision-application-easter3-r2"


@pytest.fixture()
def bundle_copy(tmp_path):
    target = tmp_path / "bundle"
    shutil.copytree(BUNDLE, target)
    return target


def repin(bundle):
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    for entry in pin["files"]:
        path = bundle / entry["vendored"]
        if path.exists():
            entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


def hl(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_narrow_lane(bundle, constraint="year >= 1583 && year <= 2500", param="year", atom="easter3_month_day"):
    """Transform the vendored accept lane into a coherent synthetic narrow_domain
    lane: v1 command, spec_before/spec_after roles, strengthened after bytes,
    cascades recomputed. Returns the bundle with everything consistent."""
    def load(name):
        return json.loads((bundle / name).read_text())
    def save(name, obj):
        (bundle / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")

    spec_before = (bundle / "mumei__easter3.mm").read_bytes()
    before_text = spec_before.decode()
    recomp = ndi.recompute_narrowing(before_text, atom=atom, added_constraint=constraint)
    assert recomp["status"] == "strengthened"
    spec_after = recomp["spec_text"].encode()

    (bundle / "spec_before.mm").write_bytes(spec_before)
    (bundle / "mumei__easter3.mm").write_bytes(spec_after)

    restriction = {"atom": atom, "clause_type": "requires", "parameter": param, "added_constraint": constraint}

    event = load("app_external-event.retrieval-recorded.json")
    command = json.loads(event["event"]["body"])
    command["schema"] = "mumei-demo.human-decision-command/v1"
    command["decision"] = "narrow_domain"
    command["domain_restriction"] = restriction
    body = json.dumps(command, sort_keys=True)
    event["event"]["body"] = body
    event["event"]["body_sha256"] = hl(body.encode())
    save("app_external-event.retrieval-recorded.json", event)

    app = load("app_application.json")
    app["decision"] = "narrow_domain"
    app["spec_edit"] = {"mode": "strengthened", "spec_file": "mumei__easter3.mm", "atom": atom, "detail": "synthetic"}
    app["input_identities"]["event_record_sha256"] = hl((bundle / "app_external-event.retrieval-recorded.json").read_bytes())
    app["revalidation"]["spec_sha256"] = hl(spec_after)
    app["revalidation"]["spec_unchanged"] = False
    save("app_application.json", app)

    # cascade digests: pack + readiness inputs reference artifact bytes
    pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
    pin["lane_descriptor"]["schemas"]["command"] = "mumei-demo.human-decision-command/v1"
    pin["lane_descriptor"]["artifact_names"]["spec_before"] = "spec_before.mm"
    pin["lane_descriptor"]["artifact_names"]["spec_after"] = "mumei__easter3.mm"
    pin["files"].append({"producer_path": "scenarios/real_migration_easter3/mumei/spec_before.snapshot.mm", "sha256": hl(spec_before), "vendored": "spec_before.mm"})
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    by_producer = {e["producer_path"]: e["vendored"] for e in pin["files"] if "revision" not in e}

    readiness = load("readiness_report.json")
    for ref in (readiness.get("inputs") or {}).values():
        if isinstance(ref, dict) and ref.get("path") in by_producer:
            ref["sha256"] = hl((bundle / by_producer[ref["path"]]).read_bytes())
    save("readiness_report.json", readiness)

    pack = load("evidence__pack.json")
    for art in pack.get("artifacts") or []:
        vendored = by_producer.get(art.get("path"))
        if vendored and art.get("edge_class") == "content_identity":
            art["sha256"] = hl((bundle / vendored).read_bytes())
    save("evidence__pack.json", pack)

    repin(bundle)
    return restriction


def run(bundle):
    report, _code = rda.recheck(bundle)
    return report


# ---------- positive paths ----------

def test_synthetic_narrow_lane_strengthened_verifies(bundle_copy):
    make_narrow_lane(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "verified", report["problems"][:3]
    names = [c["check"] for c in report["checks"]]
    assert "narrow_v1_command_shape" in names
    assert "narrow_restriction_shape" in names
    assert "narrow_independent_recomputation" in names
    assert "narrow_mode_agreement" in names


def test_confirmatory_narrow_verifies(bundle_copy):
    # constraint already an exact top-level conjunct of the before spec
    make_narrow_lane_confirmatory(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "verified", report["problems"][:3]
    recomp_check = next(c for c in report["checks"] if c["check"] == "narrow_independent_recomputation")
    assert "confirmatory" in recomp_check["detail"]


def make_narrow_lane_confirmatory(bundle):
    """confirmatory: constraint already present in before spec — after == before."""
    constraint = "year >= 1583"  # already a top-level conjunct of the before spec
    def load(name):
        return json.loads((bundle / name).read_text())
    def save(name, obj):
        (bundle / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    spec_before = (bundle / "mumei__easter3.mm").read_bytes()
    recomp = ndi.recompute_narrowing(spec_before.decode(), atom="easter3_month_day", added_constraint=constraint)
    assert recomp["status"] == "confirmatory"
    (bundle / "spec_before.mm").write_bytes(spec_before)
    # after == before byte-identical
    restriction = {"atom": "easter3_month_day", "clause_type": "requires", "parameter": "year", "added_constraint": constraint}
    event = load("app_external-event.retrieval-recorded.json")
    command = json.loads(event["event"]["body"])
    command["schema"] = "mumei-demo.human-decision-command/v1"
    command["decision"] = "narrow_domain"
    command["domain_restriction"] = restriction
    body = json.dumps(command, sort_keys=True)
    event["event"]["body"] = body
    event["event"]["body_sha256"] = hl(body.encode())
    save("app_external-event.retrieval-recorded.json", event)
    app = load("app_application.json")
    app["decision"] = "narrow_domain"
    app["spec_edit"] = {"mode": "confirmatory", "spec_file": "mumei__easter3.mm", "atom": "easter3_month_day", "detail": "synthetic"}
    app["input_identities"]["event_record_sha256"] = hl((bundle / "app_external-event.retrieval-recorded.json").read_bytes())
    app["revalidation"]["spec_sha256"] = hl(spec_before)
    app["revalidation"]["spec_unchanged"] = True
    save("app_application.json", app)
    pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
    pin["lane_descriptor"]["schemas"]["command"] = "mumei-demo.human-decision-command/v1"
    pin["lane_descriptor"]["artifact_names"]["spec_before"] = "spec_before.mm"
    pin["lane_descriptor"]["artifact_names"]["spec_after"] = "mumei__easter3.mm"
    pin["files"].append({"producer_path": "scenarios/real_migration_easter3/mumei/spec_before.snapshot.mm", "sha256": hl(spec_before), "vendored": "spec_before.mm"})
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    repin(bundle)


# ---------- negative paths ----------

def test_v1_with_non_narrow_decision_fails(bundle_copy):
    make_narrow_lane(bundle_copy)
    def mut(obj):
        command = json.loads(obj["event"]["body"])
        command["decision"] = "accept"  # v1 carrying accept is a schema/decision mismatch
        body = json.dumps(command, sort_keys=True)
        obj["event"]["body"] = body
        obj["event"]["body_sha256"] = hl(body.encode())
    path = bundle_copy / "app_external-event.retrieval-recorded.json"
    obj = json.loads(path.read_text())
    mut(obj)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    # keep application binding coherent so the failure isolates on command shape
    app_path = bundle_copy / "app_application.json"
    app = json.loads(app_path.read_text())
    app["input_identities"]["event_record_sha256"] = hl(path.read_bytes())
    app_path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_extra_key_in_restriction_fails(bundle_copy):
    make_narrow_lane(bundle_copy)
    path = bundle_copy / "app_external-event.retrieval-recorded.json"
    obj = json.loads(path.read_text())
    command = json.loads(obj["event"]["body"])
    command["domain_restriction"]["scope"] = "evil-extra"
    body = json.dumps(command, sort_keys=True)
    obj["event"]["body"] = body
    obj["event"]["body_sha256"] = hl(body.encode())
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    app_path = bundle_copy / "app_application.json"
    app = json.loads(app_path.read_text())
    app["input_identities"]["event_record_sha256"] = hl(path.read_bytes())
    app_path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_parameter_token_contradiction_fails(bundle_copy):
    # parameter never appears in the constraint — cross-field contradiction
    make_narrow_lane(bundle_copy, constraint="zzz >= 1", param="year")
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("token" in p for p in report["problems"])


def test_clause_type_ensures_fails(bundle_copy):
    make_narrow_lane(bundle_copy)
    path = bundle_copy / "app_external-event.retrieval-recorded.json"
    obj = json.loads(path.read_text())
    command = json.loads(obj["event"]["body"])
    command["domain_restriction"]["clause_type"] = "ensures"
    body = json.dumps(command, sort_keys=True)
    obj["event"]["body"] = body
    obj["event"]["body_sha256"] = hl(body.encode())
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    app_path = bundle_copy / "app_application.json"
    app = json.loads(app_path.read_text())
    app["input_identities"]["event_record_sha256"] = hl(path.read_bytes())
    app_path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_tampered_after_spec_fails(bundle_copy):
    make_narrow_lane(bundle_copy)
    spec = bundle_copy / "mumei__easter3.mm"
    spec.write_bytes(spec.read_bytes() + b"\n-- tampered\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("recomputation" in p or "spec" in p.lower() for p in report["problems"])


def test_mode_mismatch_fails(bundle_copy):
    make_narrow_lane(bundle_copy)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["spec_edit"]["mode"] = "confirmatory"  # recomputation says strengthened
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("mode" in p for p in report["problems"])


def test_unknown_atom_claimed_narrowing_fails(bundle_copy):
    # constraint targets an atom absent from the before spec — application claims
    # success, contradicting independent recomputation
    make_narrow_lane(bundle_copy)
    path = bundle_copy / "app_external-event.retrieval-recorded.json"
    obj = json.loads(path.read_text())
    command = json.loads(obj["event"]["body"])
    command["domain_restriction"]["atom"] = "nonexistent_atom"
    command["domain_restriction"]["parameter"] = "year"
    body = json.dumps(command, sort_keys=True)
    obj["event"]["body"] = body
    obj["event"]["body_sha256"] = hl(body.encode())
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    app_path = bundle_copy / "app_application.json"
    app = json.loads(app_path.read_text())
    app["input_identities"]["event_record_sha256"] = hl(path.read_bytes())
    app_path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_missing_spec_roles_fail_closed(bundle_copy):
    make_narrow_lane(bundle_copy)
    pin_path = bundle_copy / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    del pin["lane_descriptor"]["artifact_names"]["spec_before"]
    del pin["lane_descriptor"]["artifact_names"]["spec_after"]
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("spec_before" in p or "spec" in p for p in report["problems"])


def test_narrow_under_v0_schema_fails(bundle_copy):
    make_narrow_lane(bundle_copy)
    path = bundle_copy / "app_external-event.retrieval-recorded.json"
    obj = json.loads(path.read_text())
    command = json.loads(obj["event"]["body"])
    command["schema"] = "mumei-demo.human-decision-command/v0"
    body = json.dumps(command, sort_keys=True)
    obj["event"]["body"] = body
    obj["event"]["body_sha256"] = hl(body.encode())
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    app_path = bundle_copy / "app_application.json"
    app = json.loads(app_path.read_text())
    app["input_identities"]["event_record_sha256"] = hl(path.read_bytes())
    app_path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- independent module unit tests ----------

def test_split_depth_aware():
    parts = ndi.split_top_level_conjuncts("a && (b && c) && d")
    assert [p.strip() for p in parts] == ["a", "(b && c)", "d"]


def test_normalized_strips_outer_parens():
    assert ndi.normalized("( x > 0 )") == "x>0"
    assert ndi.normalized("x  >  0") == "x>0"


def test_confirmatory_whitespace_insensitive():
    assert ndi.is_confirmatory("year >= 1583 && year <= 4099", " year  >=  1583 ")
    assert not ndi.is_confirmatory("year >= 1583 && year <= 4099", "year >= 1584")


def test_distinct_similar_constraint_not_confirmatory():
    assert not ndi.is_confirmatory("year >= 1583", "year >= 15830")


def test_strengthened_splice_exact():
    spec = "atom f(x: i64) -> i64\n  requires: x > 0;\n  ensures: result > 0;\n"
    out = ndi.recompute_narrowing(spec, atom="f", added_constraint="x < 10")
    assert out["status"] == "strengthened"
    assert "requires: x > 0 && (x < 10);" in out["spec_text"]
    assert "ensures: result > 0;" in out["spec_text"]


def test_unknown_atom_not_established():
    out = ndi.recompute_narrowing("atom f(x: i64) -> i64\n  requires: x > 0;\n", atom="zz", added_constraint="x < 1")
    assert out["status"] == "not_established"


def test_ensures_never_targeted():
    # atom whose requires comes after ensures must not be locatable
    spec = "atom f(x: i64) -> i64\n  ensures: result > 0;\n  requires: x > 0;\n"
    out = ndi.recompute_narrowing(spec, atom="f", added_constraint="x < 5")
    assert out["status"] == "not_established"
