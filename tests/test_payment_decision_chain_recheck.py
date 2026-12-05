import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "evidence" / "payment-decision-chain"
SCRIPT = ROOT / "scripts" / "recheck_payment_decision_chain.py"


def copy_bundle(tmp_path):
    dst = tmp_path / "bundle"
    shutil.copytree(SRC, dst)
    return dst


def refresh_pin(bundle, name):
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    import hashlib
    for entry in pin["files"]:
        if entry["path"] == name:
            entry["sha256"] = hashlib.sha256((bundle / name).read_bytes()).hexdigest()
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


def write_json(bundle, name, obj):
    (bundle / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    refresh_pin(bundle, name)


def run(bundle):
    return subprocess.run([sys.executable, str(SCRIPT), str(bundle)], check=False, capture_output=True, text=True)


def report(proc):
    return json.loads(proc.stdout)


def test_payment_decision_chain_positive_verified(tmp_path):
    bundle = copy_bundle(tmp_path)
    proc = run(bundle)
    assert proc.returncode == 0
    result = report(proc)
    assert result["outcome"] == "verified"
    assert result["problems"] == []
    assert len(result["checks"]) >= 20
    assert "never external truth" in result["boundary"]
    assert "approval" in result["boundary"]


def test_chain_lane_p1_l2_producer_bytes_match_existing_consumer_lanes():
    chain = SRC
    for lane in ("p1", "l2"):
        legacy = ROOT / "evidence" / f"decision-application-payment-{lane}"
        assert (chain / f"{lane}_application.json").read_bytes() == (legacy / "app_application.json").read_bytes()
        assert (chain / f"{lane}_event.json").read_bytes() == (legacy / "app_external-event.retrieval-recorded.json").read_bytes()
        assert (chain / f"{lane}_requirements_after.json").read_bytes() == (legacy / "app_requirements.after.json").read_bytes()
        assert (chain / f"{lane}_packet_consumed.json").read_bytes() == (legacy / "app_decision-packet.consumed.json").read_bytes()


def test_pin_digest_mismatch_fails_closed(tmp_path):
    bundle = copy_bundle(tmp_path)
    path = bundle / "current_requirements.json"
    path.write_bytes(path.read_bytes() + b" ")
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("pin digest mismatch" in p for p in report(proc)["problems"])


def test_retrieval_event_body_digest_mismatch_fails(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "p7_event.json"
    event = json.loads((bundle / name).read_text())
    event["event"]["body"] = event["event"]["body"].replace("accept", "reject")
    write_json(bundle, name, event)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("P7_event" in c["check"] and not c["ok"] for c in report(proc)["checks"])


def test_unauthorized_event_actor_fails(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "l6_event.json"
    event = json.loads((bundle / name).read_text())
    event["event"]["actor"] = "devin[bot]"
    write_json(bundle, name, event)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("L6_event" in c["check"] and not c["ok"] for c in report(proc)["checks"])


def test_l6_enumerated_change_mismatch_breaks_reverse_chain(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "l6_application.json"
    app = json.loads((bundle / name).read_text())
    app["row_field_changes"][1]["before"] = "tampered prior wording"
    write_json(bundle, name, app)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("reverse_chain" in p or "l6:" in p for p in report(proc)["problems"])


def test_current_lane_bytes_tamper_breaks_reverse_chain(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "current_requirements.json"
    req = json.loads((bundle / name).read_text())
    row = next(r for r in req["requirements"] if r["id"] == "L6")
    row["status"] = "needs_review"
    write_json(bundle, name, req)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("reverse_chain" in p or "current lane requirements" in p for p in report(proc)["problems"])


def test_p6_nonzero_row_changes_fail(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "p6_application.json"
    app = json.loads((bundle / name).read_text())
    app["row_field_changes"] = [{"row": "P6", "field": "status", "before": "needs_review", "after": "formalized"}]
    write_json(bundle, name, app)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("p6_defer" in p for p in report(proc)["problems"])


def test_p6_open_packet_requirement_digest_mismatch_fails(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "current_open_packet_P6.json"
    packet = json.loads((bundle / name).read_text())
    ref = next(r for r in packet["digest_bound_references"] if r["label"] == "requirement_artifact")
    ref["sha256"] = "0" * 64
    write_json(bundle, name, packet)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("open_packet_digest_bound_reference_rebind" in p for p in report(proc)["problems"])


def test_p7_packet_not_retired_fails(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "producer_tree_payment.txt"
    (bundle / name).write_text((bundle / name).read_text() + "scenarios/real_migration_payment_ledger/decision_packets/P7.json\n")
    refresh_pin(bundle, name)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("packet_retirement" in p for p in report(proc)["problems"])


def test_p6_packet_missing_from_open_tree_fails(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "producer_tree_payment.txt"
    lines = [x for x in (bundle / name).read_text().splitlines() if not x.endswith("decision_packets/P6.json")]
    (bundle / name).write_text("\n".join(lines) + "\n")
    refresh_pin(bundle, name)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("packet_retirement" in p for p in report(proc)["problems"])


def test_readiness_open_row_mismatch_fails(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "current_readiness_report.json"
    readiness = json.loads((bundle / name).read_text())
    readiness["open_business_decisions"].append({"requirement_id": "L6"})
    write_json(bundle, name, readiness)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("readiness_open_rows" in p for p in report(proc)["problems"])


def test_evidence_pack_digest_mismatch_fails(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "current_evidence_pack.json"
    pack = json.loads((bundle / name).read_text())
    artifact = next(a for a in pack["artifacts"] if a.get("path") == "scenarios/real_migration_payment_ledger/requirements.json")
    artifact["sha256"] = "0" * 64
    write_json(bundle, name, pack)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("evidence_pack" in p for p in report(proc)["problems"])


def test_command_extra_key_fails_shape_exactness(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "p1_event.json"
    event = json.loads((bundle / name).read_text())
    cmd = json.loads(event["event"]["body"])
    cmd["approval"] = True
    import hashlib
    event["event"]["body"] = json.dumps(cmd, indent=2, ensure_ascii=False)
    event["event"]["body_sha256"] = hashlib.sha256(event["event"]["body"].encode()).hexdigest()
    write_json(bundle, name, event)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("P1_event" in c["check"] and not c["ok"] for c in report(proc)["checks"])


def test_duplicate_json_key_fails_strict_parse(tmp_path):
    bundle = copy_bundle(tmp_path)
    name = "p1_event.json"
    raw = (bundle / name).read_text()
    marker = '"schema": "mumei-demo.external-decision-event/v0",'
    raw = raw.replace(marker, marker + '\n  "schema": "mumei-demo.external-decision-event/v0",', 1)
    (bundle / name).write_text(raw)
    refresh_pin(bundle, name)
    proc = run(bundle)
    assert proc.returncode != 0
    assert any("strict JSON" in p for p in report(proc)["problems"])
