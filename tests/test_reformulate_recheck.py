"""reformulate independent recomputation tests — consumer preparation machinery
for future reformulate application lanes (mumei-demo#573 surface). Synthetic
fixtures only — no real lane exists and none is touched."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_decision_application as rda
import reformulate_independent as rfi

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "evidence" / "decision-application-easter3-r2"


@pytest.fixture()
def bundle_copy(tmp_path):
    target = tmp_path / "bundle"
    shutil.copytree(BUNDLE, target)
    return target


def hl(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def repin(bundle):
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    for entry in pin["files"]:
        path = bundle / entry["vendored"]
        if path.exists():
            entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


def run(bundle):
    report, _code = rda.recheck(bundle)
    return report


def make_reformulate_lane(bundle, revised, *, multi_file=False, second_spec=None):
    """Transform the vendored accept lane into a coherent synthetic reformulate
    lane. Returns (recomputed_after_by_file, expected_diffs)."""
    def load(name):
        return json.loads((bundle / name).read_text())
    def save(name, obj):
        (bundle / name).write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")

    spec_before = (bundle / "mumei__easter3.mm").read_bytes()
    (bundle / "spec_before.mm").write_bytes(spec_before)

    pairs = [{"spec_file": "mumei__easter3.mm", "before": "spec_before.mm", "after": "mumei__easter3.mm"}]
    before_texts = {"mumei__easter3.mm": spec_before.decode()}
    if multi_file:
        spec2_before = second_spec.encode()
        (bundle / "spec2_before.mm").write_bytes(spec2_before)
        (bundle / "mumei__second.mm").write_bytes(spec2_before)  # placeholder, recomputed below
        pairs.append({"spec_file": "mumei__second.mm", "before": "spec2_before.mm", "after": "mumei__second.mm"})
        before_texts["mumei__second.mm"] = second_spec

    # group + recompute
    by_file: dict[str, list] = {}
    for item in revised:
        owners = [sf for sf, t in before_texts.items() if f"atom {item['atom']}(" in t]
        assert len(owners) == 1, f"test fixture atom {item['atom']} not unambiguous"
        by_file.setdefault(owners[0], []).append(item)
    all_diffs = []
    for spec_file, items in by_file.items():
        recomp = rfi.recompute_reformulation(before_texts[spec_file], items)
        assert recomp["status"] == "reformulated", recomp
        pair = next(p for p in pairs if p["spec_file"] == spec_file)
        (bundle / pair["after"]).write_bytes(recomp["spec_text"].encode())
        for d in recomp["clause_diffs"]:
            all_diffs.append(dict(d, spec_file=spec_file))

    event = load("app_external-event.retrieval-recorded.json")
    command = json.loads(event["event"]["body"])
    command["schema"] = "mumei-demo.human-decision-command/v2"
    command["decision"] = "reformulate"
    command["revised_clauses"] = revised
    body = json.dumps(command, sort_keys=True)
    event["event"]["body"] = body
    event["event"]["body_sha256"] = hl(body.encode())
    save("app_external-event.retrieval-recorded.json", event)

    app = load("app_application.json")
    app["decision"] = "reformulate"
    app["spec_edit"] = {
        "mode": "reformulated",
        "spec_files": sorted({d["spec_file"] for d in all_diffs}),
        "clause_diffs": all_diffs,
        "detail": "synthetic",
    }
    app["input_identities"]["event_record_sha256"] = hl((bundle / "app_external-event.retrieval-recorded.json").read_bytes())
    if len(by_file) == 1:
        pair = next(p for p in pairs if p["spec_file"] in by_file)
        after_b = (bundle / pair["after"]).read_bytes()
        before_b = (bundle / pair["before"]).read_bytes()
        app["revalidation"]["spec_sha256"] = hl(after_b)
        app["revalidation"]["spec_unchanged"] = after_b == before_b
        app["revalidation"]["per_file"] = [{"spec_file": pair["spec_file"], "verifier_status": "success", "spec_sha256": hl(after_b)}]
    else:
        app["revalidation"].pop("spec_sha256", None)
        app["revalidation"].pop("spec_unchanged", None)
        app["revalidation"]["per_file"] = [
            {"spec_file": p["spec_file"], "verifier_status": "success", "spec_sha256": hl((bundle / p["after"]).read_bytes())}
            for p in pairs if p["spec_file"] in by_file
        ]
    save("app_application.json", app)

    pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
    pin["lane_descriptor"]["schemas"]["command"] = "mumei-demo.human-decision-command/v2"
    pin["lane_descriptor"]["spec_pairs"] = pairs
    pin["lane_descriptor"]["artifact_names"]["spec_before"] = "spec_before.mm"
    pin["lane_descriptor"]["artifact_names"]["spec_after"] = "mumei__easter3.mm"
    pin["files"].append({"producer_path": "scenarios/real_migration_easter3/mumei/spec_before.snapshot.mm", "sha256": hl(spec_before), "vendored": "spec_before.mm"})
    if multi_file:
        pin["files"].append({"producer_path": "scenarios/real_migration_easter3/mumei/spec2_before.snapshot.mm", "sha256": hl(spec2_before), "vendored": "spec2_before.mm"})
        pin["files"].append({"producer_path": "scenarios/real_migration_easter3/mumei/second.mm", "sha256": hl((bundle / "mumei__second.mm").read_bytes()), "vendored": "mumei__second.mm"})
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
    return all_diffs


def mutate_event_command(bundle, fn):
    path = bundle / "app_external-event.retrieval-recorded.json"
    obj = json.loads(path.read_text())
    command = json.loads(obj["event"]["body"])
    fn(command)
    body = json.dumps(command, sort_keys=True)
    obj["event"]["body"] = body
    obj["event"]["body_sha256"] = hl(body.encode())
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    app_path = bundle / "app_application.json"
    app = json.loads(app_path.read_text())
    app["input_identities"]["event_record_sha256"] = hl(path.read_bytes())
    app_path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle)


REQUIRES_REVISED = [{"atom": "easter3_month_day", "clause_type": "requires", "clause_text": "year >= 1583 && year <= 3000"}]
ENSURES_REVISED = [{"atom": "easter3_month_day", "clause_type": "ensures", "clause_text": "result > 0"}]


# ---------- positive paths ----------

def test_synthetic_reformulate_requires_verifies(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    report = run(bundle_copy)
    assert report["outcome"] == "verified", report["problems"][:3]
    names = [c["check"] for c in report["checks"]]
    for expected in ("reformulate_v2_command_shape", "reformulate_revised_clauses_shape", "reformulate_independent_recomputation", "reformulate_mode_agreement", "reformulate_disclosure_exactness"):
        assert expected in names


def test_synthetic_reformulate_ensures_verifies(bundle_copy):
    make_reformulate_lane(bundle_copy, ENSURES_REVISED)
    report = run(bundle_copy)
    assert report["outcome"] == "verified", report["problems"][:3]


def test_multi_file_reformulate_verifies(bundle_copy):
    second = "atom other_fn(x: i64) -> i64\n  requires: x > 0;\n  ensures: result >= x;\n  body: {\n    x\n  }\n"
    revised = REQUIRES_REVISED + [{"atom": "other_fn", "clause_type": "requires", "clause_text": "x > 0 && x < 100"}]
    make_reformulate_lane(bundle_copy, revised, multi_file=True, second_spec=second)
    report = run(bundle_copy)
    assert report["outcome"] == "verified", report["problems"][:3]


# ---------- v2 shape negatives ----------

def test_v2_with_non_reformulate_decision_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    mutate_event_command(bundle_copy, lambda c: c.update({"decision": "accept"}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_reformulate_under_v1_schema_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    mutate_event_command(bundle_copy, lambda c: c.update({"schema": "mumei-demo.human-decision-command/v1"}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_extra_command_key_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    mutate_event_command(bundle_copy, lambda c: c.update({"domain_restriction": {"x": 1}}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- revised_clauses shape negatives ----------

def test_empty_revised_clauses_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": []}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_duplicate_targets_fail(bundle_copy):
    dup = REQUIRES_REVISED + [dict(REQUIRES_REVISED[0])]
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": dup}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_body_clause_type_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    bad = [{"atom": "easter3_month_day", "clause_type": "body", "clause_text": "x"}]
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": bad}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("body" in p for p in report["problems"])


def test_semicolon_injection_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    bad = [{"atom": "easter3_month_day", "clause_type": "requires", "clause_text": "year >= 1; ensures: true"}]
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": bad}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_structure_keyword_injection_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    bad = [{"atom": "easter3_month_day", "clause_type": "requires", "clause_text": "year >= 1\natom evil(x: i64) -> i64"}]
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": bad}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_padded_clause_text_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    bad = [{"atom": "easter3_month_day", "clause_type": "requires", "clause_text": " year >= 1 "}]
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": bad}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_extra_key_in_clause_item_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    bad = [dict(REQUIRES_REVISED[0], extra="x")]
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": bad}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- recomputation negatives ----------

def test_tampered_after_spec_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    spec = bundle_copy / "mumei__easter3.mm"
    spec.write_bytes(spec.read_bytes() + b"\n-- hidden edit\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_hidden_non_target_edit_fails(bundle_copy):
    """Edit outside the replaced clause region — even inside the spec — fails."""
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    spec = bundle_copy / "mumei__easter3.mm"
    text = spec.read_text()
    spec.write_text(text.replace("let y = year;", "let y = year + 0;"))  # body edit
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_unknown_atom_claimed_reformulation_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    bad = [{"atom": "nonexistent", "clause_type": "requires", "clause_text": "x > 0"}]
    mutate_event_command(bundle_copy, lambda c: c.update({"revised_clauses": bad}))
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_mode_mismatch_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["spec_edit"]["mode"] = "strengthened"
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- disclosure negatives ----------

def test_disclosure_omission_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["spec_edit"]["clause_diffs"] = []  # omission
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("omission" in p or "disclosure" in p for p in report["problems"])


def test_disclosure_wrong_before_exact_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["spec_edit"]["clause_diffs"][0]["before_exact"] = " fabricated"
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_disclosure_extra_entry_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["spec_edit"]["clause_diffs"].append({"spec_file": "mumei__easter3.mm", "atom": "ghost", "clause_type": "requires", "before_exact": " x", "after_exact": " y"})
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


# ---------- revalidation binding negatives ----------

def test_revalidation_after_digest_mismatch_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["revalidation"]["spec_sha256"] = "0" * 64
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_multi_file_per_file_digest_mismatch_fails(bundle_copy):
    second = "atom other_fn(x: i64) -> i64\n  requires: x > 0;\n  ensures: result >= x;\n  body: {\n    x\n  }\n"
    revised = REQUIRES_REVISED + [{"atom": "other_fn", "clause_type": "requires", "clause_text": "x > 0 && x < 100"}]
    make_reformulate_lane(bundle_copy, revised, multi_file=True, second_spec=second)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["revalidation"]["per_file"][0]["spec_sha256"] = "0" * 64
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"


def test_hidden_edit_in_untargeted_spec_pair_file_fails(bundle_copy):
    """A spec_pairs file with no replacement targets must stay byte-identical;
    a hidden edit there fails closed even though recomputation never runs on it."""
    second = "atom other_fn(x: i64) -> i64\n  requires: x > 0;\n  ensures: result >= x;\n  body: {\n    x\n  }\n"
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED, multi_file=True, second_spec=second)
    # hidden edit in the untargeted second file's after bytes
    spec2 = bundle_copy / "mumei__second.mm"
    spec2.write_bytes(spec2.read_bytes().replace(b"result >= x", b"result > x"))
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("hidden non-target edit" in p for p in report["problems"])


def test_spec_files_omission_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["spec_edit"]["spec_files"] = []  # omission — recomputed set is non-empty
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("spec_files" in p for p in report["problems"])


def test_spec_files_extra_file_claim_fails(bundle_copy):
    make_reformulate_lane(bundle_copy, REQUIRES_REVISED)
    path = bundle_copy / "app_application.json"
    app = json.loads(path.read_text())
    app["spec_edit"]["spec_files"] = app["spec_edit"]["spec_files"] + ["mumei__ghost.mm"]
    path.write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")
    repin(bundle_copy)
    report = run(bundle_copy)
    assert report["outcome"] == "failed"
    assert any("spec_files" in p for p in report["problems"])


# ---------- module unit tests ----------

def test_locate_clause_never_in_body():
    spec = "atom f(x: i64) -> i64\n  requires: x > 0;\n  body: {\n    let requires = 1;\n    x\n  }\n"
    region = rfi.locate_clause_region(spec, "f", "requires")
    assert region is not None
    start, end = region
    assert spec[start:end].strip() == "x > 0"


def test_replacement_splice_exact():
    spec = "atom f(x: i64) -> i64\n  requires: x > 0;\n  ensures: result > 0;\n"
    out = rfi.recompute_reformulation(spec, [{"atom": "f", "clause_type": "requires", "clause_text": "x >= 1"}])
    assert out["status"] == "reformulated"
    assert "requires: x >= 1;" in out["spec_text"]
    assert "ensures: result > 0;" in out["spec_text"]
    assert out["clause_diffs"][0]["before_exact"] == " x > 0"
    assert out["clause_diffs"][0]["after_exact"] == " x >= 1"


def test_sequential_replacements_in_order():
    spec = "atom f(x: i64) -> i64\n  requires: x > 0;\n  ensures: result > 0;\n"
    out = rfi.recompute_reformulation(spec, [
        {"atom": "f", "clause_type": "requires", "clause_text": "x >= 1"},
        {"atom": "f", "clause_type": "ensures", "clause_text": "result >= 1"},
    ])
    assert "requires: x >= 1;" in out["spec_text"]
    assert "ensures: result >= 1;" in out["spec_text"]
    assert len(out["clause_diffs"]) == 2


def test_unlocatable_clause_not_established():
    out = rfi.recompute_reformulation("atom f(x: i64) -> i64\n  requires: x > 0;\n", [{"atom": "f", "clause_type": "ensures", "clause_text": "r"}])
    assert out["status"] == "not_established"
