import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_defer_decision_application as rd

SRC = Path(__file__).resolve().parents[1] / "evidence" / "defer-decision-application-payment-p6-rehearsal"

def clone(tmp_path):
    dst = tmp_path / "bundle"
    shutil.copytree(SRC, dst)
    return dst

def load(bundle, name): return json.loads((bundle / name).read_text())
def save(bundle, name, obj): (bundle / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
def repin(bundle):
    pin = load(bundle, "PINNED_SOURCE.json")
    for e in pin["files"]:
        b = (bundle / e["vendored"]).read_bytes()
        e["sha256"] = hashlib.sha256(b).hexdigest()
        if e.get("git_blob_oid") is not None:
            e["git_blob_oid"] = hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
    save(bundle, "PINNED_SOURCE.json", pin)

def run(bundle): return rd.recheck(bundle)
def app(bundle): return load(bundle, "application.synthetic.json")

def test_positive_bundle_verified():
    report, code = run(SRC)
    assert code == 0
    assert report["outcome"] == "verified"
    assert len(report["checks"]) >= 20

def test_missing_bundle_fails_closed(tmp_path):
    report, code = run(tmp_path / "absent")
    assert code == 2 and report["outcome"] == "missing_evidence"

def test_pin_digest_tamper_fails(tmp_path):
    b = clone(tmp_path)
    p = b / "lane__requirements.json"
    p.write_bytes(p.read_bytes() + b" ")
    report, code = run(b)
    assert code == 1 and any("pin_sha256" in p for p in report["problems"])

def test_git_blob_oid_tamper_fails(tmp_path):
    b = clone(tmp_path)
    pin = load(b, "PINNED_SOURCE.json")
    entry = next(e for e in pin["files"] if e["git_blob_oid"])
    entry["git_blob_oid"] = "0" * 40
    save(b, "PINNED_SOURCE.json", pin)
    report, code = run(b)
    assert code == 1 and any("git_blob_object_binding" in p for p in report["problems"])

def test_duplicate_json_key_fails(tmp_path):
    b = clone(tmp_path)
    p = b / "application.synthetic.json"
    txt = p.read_text()
    txt = txt.replace('{', '{"duplicate": 1, "duplicate": 2,', 1)
    p.write_text(txt)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("strict_json" in p for p in report["problems"])

def mutate_event_command(b, mutate):
    event = load(b, "rehearsal_external-event.fixture.json")
    cmd = json.loads(event["event"]["body"])
    mutate(cmd)
    event["event"]["body"] = json.dumps(cmd)
    event["event"]["body_sha256"] = hashlib.sha256(event["event"]["body"].encode()).hexdigest()
    save(b, "rehearsal_external-event.fixture.json", event)
    a = app(b)
    a["input_identities"]["event_record_sha256"] = hashlib.sha256((b / "rehearsal_external-event.fixture.json").read_bytes()).hexdigest()
    save(b, "application.synthetic.json", a)
    repin(b)

def test_non_defer_command_fails(tmp_path):
    b = clone(tmp_path)
    mutate_event_command(b, lambda c: c.__setitem__("decision", "accept"))
    report, code = run(b)
    assert code == 1 and any("defer_command_exact" in p for p in report["problems"])

def test_nonempty_affected_rows_fails(tmp_path):
    b = clone(tmp_path)
    mutate_event_command(b, lambda c: c.__setitem__("affected_rows", ["P7"]))
    report, code = run(b)
    assert code == 1 and any("defer_command_exact" in p for p in report["problems"])

def test_extra_command_key_fails(tmp_path):
    b = clone(tmp_path)
    mutate_event_command(b, lambda c: c.__setitem__("hidden", True))
    report, code = run(b)
    assert code == 1 and any("defer_command_exact" in p for p in report["problems"])

def test_wrong_actor_fails(tmp_path):
    b = clone(tmp_path)
    event = load(b, "rehearsal_external-event.fixture.json")
    event["event"]["actor"] = "untrusted"
    save(b, "rehearsal_external-event.fixture.json", event)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("target_event_exact_binding" in p or "actor_policy_binding" in p for p in report["problems"])

def test_hidden_requirements_mutation_fails(tmp_path):
    b = clone(tmp_path)
    req = load(b, "requirements.after.json")
    row = next(r for r in req["requirements"] if r["id"] == "P7")
    row["status"] = "formalized"
    save(b, "requirements.after.json", req)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("defer_requirements_byte_identity" in p for p in report["problems"])

def test_target_status_transition_claim_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["readiness_diff"]["row_status_change"]["after"] = "formalized"
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("readiness_open_rows_unchanged" in p for p in report["problems"])

def test_readiness_open_rows_changed_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["readiness_diff"]["after_open_rows"] = [r for r in a["readiness_diff"]["after_open_rows"] if r != "P6"]
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("readiness_open_rows_unchanged" in p for p in report["problems"])

def test_manifest_diff_mismatch_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["copy_mutation_proof"]["files_changed"] = []
    a["copy_mutation_proof"]["after_manifest"]["README.md"] = "0" * 64
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("copy_mutation_manifest_independent_diff" in p for p in report["problems"])

def test_producer_self_check_overclaim_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["copy_mutation_proof"]["nature"] = "independent consumer verification"
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("copy_mutation_manifest_independent_diff" in p for p in report["problems"])

def test_consumed_packet_disposition_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["defer"]["packet_disposition"] = "consumed"
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("packet_disposition_retained_open" in p for p in report["problems"])

def test_revalidation_digest_tamper_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["revalidation"]["spec_sha256"] = "0" * 64
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("revalidation_measured_success_binding" in p for p in report["problems"])

def test_unmeasured_revalidation_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["revalidation"]["status"] = "not_established"
    a["revalidation"]["verifier_status"] = "not_run"
    a["defer"]["established"] = False
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("revalidation_measured_success_binding" in p for p in report["problems"])

def test_packet_retired_fails(tmp_path):
    b = clone(tmp_path)
    packet = load(b, "lane__decision_packets__P6.json")
    packet["state"] = "consumed"
    save(b, "lane__decision_packets__P6.json", packet)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("packet_live_target_binding" in p for p in report["problems"])

def test_boundary_appended_overclaim_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["defer"]["semantics"] += " and correctness evidence"
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("defer_boundary_record_only" in p for p in report["problems"])

def test_application_provenance_real_event_style_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["event_record_provenance"] = {"kind": "retrieval-recorded", "note": "real event"}
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("application_event_fixture_provenance" in p for p in report["problems"])

def test_event_chain_real_occurrence_claim_fails(tmp_path):
    b = clone(tmp_path)
    a = app(b)
    a["external_event_chain_classification"] = "real external occurrence evidence"
    save(b, "application.synthetic.json", a)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("event_chain_not_real_occurrence_claim" in p for p in report["problems"])

def test_before_state_detached_from_vendored_lane_fails(tmp_path):
    b = clone(tmp_path)
    req = load(b, "requirements.before.json")
    row = next(r for r in req["requirements"] if r["id"] == "P7")
    row["business_decision"] = row["business_decision"] + " hidden"
    save(b, "requirements.before.json", req)
    save(b, "requirements.after.json", req)
    repin(b)
    report, code = run(b)
    assert code == 1 and any("packet_requirements_digest_binding" in p or "copy_mutation_manifest_independent_diff" in p for p in report["problems"])

def test_existing_recheck_regressions_still_pass():
    import recheck_decision_application as base
    for bundle in ["decision-application-easter3-r2", "decision-application-ymd2ord-r11", "decision-application-payment-p1", "decision-application-payment-l2"]:
        report, code = base.recheck(Path(__file__).resolve().parents[1] / "evidence" / bundle)
        assert code == 0, (bundle, report.get("problems"))
