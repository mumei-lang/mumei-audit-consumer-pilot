#!/usr/bin/env python3
"""Independent consumer re-check of the payment_ledger P1/L2/P6/P7/L6 decision chain."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import evidence_containment

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "payment-decision-chain"
PIN_SCHEMA = "mumei-audit-consumer-pilot.payment-decision-chain-pin/v0"
RESULT_SCHEMA = "mumei-audit-consumer-pilot.payment-decision-chain-recheck/v0"
EVENT_SCHEMA = "mumei-demo.external-decision-event/v0"
COMMAND_SCHEMA = "mumei-demo.human-decision-command/v0"
APPLICATION_SCHEMA = "mumei-demo.human-decision-application/v0"
PACKET_SCHEMA = "mumei-demo.human-decision-packet/v0"
POLICY_SCHEMA = "mumei-demo.decision-actor-policy/v0"
LANE = "real_migration_payment_ledger"
ROWS = {"p1": "P1", "l2": "L2", "p6": "P6", "p7": "P7", "l6": "L6"}
DECISIONS = {"p1": "accept", "l2": "accept", "p6": "defer", "p7": "accept", "l6": "accept"}
FINAL_OPEN = ["L3", "L5", "P6"]
FINAL_FORMALIZED = {"P1", "L2", "P7", "L6"}
BOUNDARY = "consumer verified means byte/schema/declaration internal consistency only — retrieval-recorded events are producer-declared acquisition records, never external truth, approval, correctness, adequacy, resolution, or semantic-equivalence evidence"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def strict(data: bytes):
    def pairs(xs):
        out = {}
        for k, v in xs:
            if k in out:
                raise ValueError(f"duplicate key {k}")
            out[k] = v
        return out
    try:
        return json.loads(data.decode(), object_pairs_hook=pairs), None
    except (ValueError, UnicodeDecodeError) as e:
        return None, str(e)


def reverse_application(after_bytes: bytes, app: dict) -> tuple[bytes | None, str | None]:
    """Reverse exactly the enumerated row_field_changes in the byte surface."""
    doc, err = strict(after_bytes)
    if err or not isinstance(doc, dict):
        return None, "after requirements strict parse failed"
    rowid = app.get("row")
    rows = [r for r in doc.get("requirements", []) if isinstance(r, dict) and r.get("id") == rowid]
    if len(rows) != 1:
        return None, "target row absent or duplicated"
    after_row = rows[0]
    before_row = dict(after_row)
    changes = app.get("row_field_changes")
    if not isinstance(changes, list):
        return None, "row_field_changes malformed"
    seen = set()
    for ch in changes:
        if not isinstance(ch, dict) or ch.get("row") != rowid or not isinstance(ch.get("field"), str):
            return None, "row_field_changes entry malformed or cross-row"
        field = ch["field"]
        if field in seen:
            return None, "duplicate field change"
        seen.add(field)
        if after_row.get(field) != ch.get("after"):
            return None, f"declared after value for {field} does not match after-state row"
        before_row[field] = ch.get("before")
    text = after_bytes.decode()
    after_surface = json.dumps(after_row, ensure_ascii=False)
    before_surface = json.dumps(before_row, ensure_ascii=False)
    if text.count(after_surface) != 1:
        return None, "target row byte surface does not occur exactly once"
    return text.replace(after_surface, before_surface, 1).encode(), None


def recheck(bundle: Path | None = None):
    bundle = bundle or BUNDLE
    checks = []
    problems = []

    def check(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            problems.append(f"{name}: {detail}")

    contamination = []
    if evidence_containment.bundle_entry_gate(bundle, "bundle", contamination):
        return {"schema": RESULT_SCHEMA, "outcome": "not_established", "problems": ["bundle contamination — vendored evidence is never read: " + "; ".join(contamination[:5])]}, 2
    pinlist_problems = evidence_containment.pinlist_read_closure(bundle)
    if pinlist_problems:
        return {"schema": RESULT_SCHEMA, "outcome": "not_established", "problems": pinlist_problems}, 2
    pin_path = bundle / "PINNED_SOURCE.json"
    if not pin_path.exists():
        return {"schema": RESULT_SCHEMA, "outcome": "missing_evidence", "problems": ["PINNED_SOURCE absent"]}, 2
    pin, err = strict(pin_path.read_bytes())
    if err or not isinstance(pin, dict) or pin.get("schema") != PIN_SCHEMA:
        return {"schema": RESULT_SCHEMA, "outcome": "not_established", "problems": ["pin invalid or schema drift"]}, 1
    blobs = {}
    pin_ok = True
    for entry in pin.get("files", []):
        path = bundle / entry.get("path", "")
        entry_read = evidence_containment.pin_read_problems(bundle, entry.get("path", ""))
        if entry_read:
            pin_ok = False
            problems.extend(entry_read)
            continue
        if not path.is_file():
            pin_ok = False
            problems.append(f"missing vendored bytes {entry.get('path')}")
            continue
        data = path.read_bytes()
        blobs[entry["path"]] = data
        if sha(data) != entry.get("sha256"):
            pin_ok = False
            problems.append(f"pin digest mismatch {entry['path']}")
    check("pin_digest_integrity", pin_ok, "all vendored producer/current bytes recompute to pinned digests")
    parsed = {}
    strict_ok = True
    for name, data in blobs.items():
        if name.endswith(".json"):
            obj, perr = strict(data)
            if perr:
                strict_ok = False
                problems.append(f"{name}: strict JSON failed: {perr}")
            else:
                parsed[name] = obj
    check("strict_json_no_duplicate_keys", strict_ok, "all JSON artifacts parse strictly with duplicate keys rejected")

    def obj(name):
        return parsed.get(name)

    policy = obj("policy_authorized_decision_actors.json")
    policy_ok = isinstance(policy, dict) and policy.get("schema") == POLICY_SCHEMA and "AkiraTamai" in (policy.get("authorized_actors") or [])
    check("actor_policy_shape", policy_ok, "offline actor policy schema exact and expected human actor authorized")

    events_ok = True
    apps = {}
    commands = {}
    for lane, row in ROWS.items():
        event = obj(f"{lane}_event.json")
        app = obj(f"{lane}_application.json")
        apps[lane] = app
        good = isinstance(event, dict) and event.get("schema") == EVENT_SCHEMA
        if good:
            prov = event.get("record_provenance") or {}
            retrieval = event.get("retrieval") or {}
            good = (
                set(event) == {"schema", "record_provenance", "event", "retrieval"}
                and prov.get("kind") == "retrieval-recorded"
                and set(retrieval) == {"api_endpoint", "response_sha256", "retrieved_at", "transport"}
                and retrieval.get("transport") == "github-api-read-only"
                and isinstance(retrieval.get("response_sha256"), str) and len(retrieval.get("response_sha256")) == 64
            )
            ev = event.get("event") or {}
            good = good and set(ev) == {"kind", "url", "actor", "body", "body_sha256"} and ev.get("kind") == "github_issue_comment"
            body = ev.get("body")
            digest_ok = isinstance(body, str) and sha(body.encode()) == ev.get("body_sha256")
            good = good and digest_ok
            cmd = None
            if isinstance(body, str):
                cmd, _ = strict(body.encode())
            commands[lane] = cmd
            good = good and isinstance(cmd, dict) and set(cmd) == {"schema", "lane", "requirement_id", "decision", "affected_rows", "rationale"} and cmd.get("schema") == COMMAND_SCHEMA and cmd.get("lane") == LANE and cmd.get("requirement_id") == row and cmd.get("decision") == DECISIONS[lane] and cmd.get("affected_rows") == [] and isinstance(cmd.get("rationale"), str)
            actor = ev.get("actor")
            good = good and isinstance(actor, str) and actor in (policy.get("authorized_actors") or []) if isinstance(policy, dict) else False
            check(f"{row}_event_retrieval_shape_digest_actor", good, "retrieval-recorded event schema/body digest/actor/body command shape recompute; external truth not claimed")
        else:
            check(f"{row}_event_retrieval_shape_digest_actor", False, "event artifact malformed or schema drift")
        app_good = isinstance(app, dict) and app.get("schema") == APPLICATION_SCHEMA and app.get("lane") == LANE and app.get("row") == row and app.get("decision") == DECISIONS[lane]
        if app_good:
            ids = app.get("input_identities") or {}
            app_good = ids.get("event_record_sha256") == sha(blobs[f"{lane}_event.json"]) and ids.get("actor_policy_sha256") == sha(blobs["policy_authorized_decision_actors.json"])
        check(f"{row}_application_identity_binding", app_good, "application binds exact vendored event/policy bytes and target lane/row/decision")
        events_ok = events_ok and good and app_good
    check("all_event_and_application_identities", events_ok, "P1/L2/P6/P7/L6 retrieval records and application identity bindings are internally consistent")

    spec_sha = sha(blobs.get("current_payment_ledger.mm", b""))
    reval_ok = True
    for lane, row in ROWS.items():
        app = apps.get(lane)
        rev = (app or {}).get("revalidation") or {}
        if not (rev.get("status") == "measured" and rev.get("verifier_status") == "success" and rev.get("spec_sha256") == spec_sha and rev.get("spec_unchanged") is True):
            reval_ok = False
    check("revalidation_spec_digest_binding", reval_ok, "every application measured successful revalidation against the same vendored spec bytes; verifier outcome truth is not promoted")

    current = blobs.get("current_requirements.json", b"")
    chain = {}
    chain_ok = True
    chain_details = []
    expected_current = blobs.get("l6_requirements_after.json")
    if current != expected_current:
        chain_ok = False
        chain_details.append("current lane requirements bytes do not equal L6 application after-state")
    state = current
    for lane, prior in (("l6", "p7_requirements_after.json"), ("p7", "p6_requirements_after.json"), ("l2", "p1_requirements_after.json")):
        app = apps.get(lane)
        if not isinstance(app, dict):
            chain_ok = False
            chain_details.append(f"{lane} application missing")
            continue
        reversed_bytes, reason = reverse_application(state, app)
        if reason:
            chain_ok = False
            chain_details.append(f"{lane}: {reason}")
        elif reversed_bytes != blobs.get(prior):
            chain_ok = False
            chain_details.append(f"{lane}: reversing enumerated row_field_changes does not reach {prior} byte-exactly")
        else:
            state = blobs[prior]
            chain[lane] = "reversed byte-exactly"
    if state != blobs.get("p1_requirements_after.json"):
        chain_ok = False
        chain_details.append("final reversed state is not P1 after-state")
    check("reverse_chain_reaches_p1_after_byte_exact", chain_ok, "current lane bytes reverse through L6/P7 and L2 enumerated changes to the exact P1 after-state" if chain_ok else "; ".join(chain_details))

    p6 = apps.get("p6") or {}
    defer = p6.get("defer") or {}
    p6_ok = (
        p6.get("row_field_changes") == [] and p6.get("document_field_changes") == [] and p6.get("cross_row_effects") == []
        and defer.get("established") is True and defer.get("packet_disposition") == "retained_open"
        and "never approval, correctness, adequacy, or semantic-equivalence evidence" in str(defer.get("semantics"))
        and blobs.get("p6_requirements_after.json") == blobs.get("l2_requirements_after.json")
    )
    p6_packet = obj("current_open_packet_P6.json")
    p6_ok = p6_ok and isinstance(p6_packet, dict) and p6_packet.get("schema") == PACKET_SCHEMA and p6_packet.get("lane") == LANE and p6_packet.get("requirement_id") == "P6" and p6_packet.get("state") == "pending_human_decision"
    check("p6_defer_zero_change_retained_open", p6_ok, "P6 defer enumerates zero changes, preserves L2 after bytes, and a pending P6 packet remains open in current lane bytes")

    ref_target = {
        "scenarios/real_migration_payment_ledger/spec_validation_current_reqlinked.json": "current_spec_validation_reqlinked.json",
        "scenarios/real_migration_payment_ledger/requirements.json": "current_requirements.json",
        "scenarios/real_migration_payment_ledger/agent_traceability.json": "current_agent_traceability.json",
        "scenarios/real_migration_payment_ledger/README.md": "current_README.md",
        "scenarios/real_migration_payment_ledger/scenario.json": "current_scenario.json",
    }
    expected_ref_labels = {"validation_evidence", "requirement_artifact", "traceability_artifact", "source_scenario_documentation", "scenario_definition"}
    open_ref_ok = True
    open_ref_details = []
    for row in ("L3", "L5", "P6"):
        pkt = obj(f"current_open_packet_{row}.json")
        refs = pkt.get("digest_bound_references") if isinstance(pkt, dict) else None
        if not isinstance(refs, list):
            open_ref_ok = False
            open_ref_details.append(f"{row}: digest_bound_references malformed")
            continue
        labels = {r.get("label") for r in refs if isinstance(r, dict)}
        if labels != expected_ref_labels:
            open_ref_ok = False
            open_ref_details.append(f"{row}: reference labels differ from complete vendored set")
        for ref in refs:
            if not isinstance(ref, dict):
                open_ref_ok = False
                continue
            vendored = ref_target.get(ref.get("path"))
            if vendored is None:
                open_ref_ok = False
                open_ref_details.append(f"{row}:{ref.get('label')} producer_declared_not_consumer_verified")
            elif ref.get("present") is not True or ref.get("sha256") != sha(blobs.get(vendored, b"")):
                open_ref_ok = False
                open_ref_details.append(f"{row}:{ref.get('label')} digest does not match vendored current bytes")
    check("open_packet_digest_bound_reference_rebind", open_ref_ok, "retained_open is not a freeze of defer-time packet bytes: each pending open packet is rebound to current lane state, and every digest_bound_reference recomputes against vendored current artifact bytes" if open_ref_ok else "; ".join(open_ref_details))

    tree = blobs.get("producer_tree_payment.txt", b"").decode(errors="replace").splitlines()
    retired_ok = True
    packet_ok = True
    packet_details = []
    for lane, row, prior in (("p1", "P1", None), ("l2", "L2", None), ("p7", "P7", "p6_requirements_after.json"), ("l6", "L6", "p7_requirements_after.json")):
        for ext in ("json", "md"):
            if f"scenarios/real_migration_payment_ledger/decision_packets/{row}.{ext}" in tree:
                retired_ok = False
        pkt = obj(f"{lane}_packet_consumed.json")
        good = isinstance(pkt, dict) and pkt.get("schema") == PACKET_SCHEMA and pkt.get("lane") == LANE and pkt.get("requirement_id") == row and pkt.get("state") == "pending_human_decision"
        if good and prior:
            refs = pkt.get("digest_bound_references") or []
            reqref = next((r for r in refs if isinstance(r, dict) and r.get("label") == "requirement_artifact"), {})
            good = reqref.get("sha256") == sha(blobs[prior])
            if not good:
                packet_details.append(f"{row} consumed packet requirement digest does not match immediate prior chain state")
        packet_ok = packet_ok and good
    open_expected = {
        "scenarios/real_migration_payment_ledger/decision_packets/L3.json",
        "scenarios/real_migration_payment_ledger/decision_packets/L3.md",
        "scenarios/real_migration_payment_ledger/decision_packets/L5.json",
        "scenarios/real_migration_payment_ledger/decision_packets/L5.md",
        "scenarios/real_migration_payment_ledger/decision_packets/P6.json",
        "scenarios/real_migration_payment_ledger/decision_packets/P6.md",
    }
    packet_paths = sorted(p for p in tree if p.startswith("scenarios/real_migration_payment_ledger/decision_packets/"))
    open_tree_ok = set(packet_paths) == open_expected
    check("packet_retirement_and_retention_tree", retired_ok and open_tree_ok and packet_ok, "P1/L2/P7/L6 consumed packets are retired from current tree while P6/L3/L5 remain open; consumed packet bytes target their rows and bind prior state" if retired_ok and open_tree_ok and packet_ok else "packet tree or consumed packet binding mismatch: " + "; ".join(packet_details))

    reqdoc = obj("current_requirements.json")
    formal_ok = True
    open_rows = []
    if isinstance(reqdoc, dict):
        statuses = {r.get("id"): r.get("status") for r in reqdoc.get("requirements", []) if isinstance(r, dict)}
        open_rows = sorted(k for k, v in statuses.items() if v in {"needs_review", "unformalized"})
        formal_ok = all(statuses.get(row) == "formalized" for row in FINAL_FORMALIZED) and open_rows == FINAL_OPEN
    else:
        formal_ok = False
    check("final_open_rows_and_formalized_states", formal_ok, "current requirements have exactly L3/L5/P6 open and P1/L2/P7/L6 formalized")

    readiness = obj("current_readiness_report.json")
    robj = readiness.get("open_business_decisions") if isinstance(readiness, dict) else None
    readiness_open = sorted(x.get("requirement_id") for x in robj if isinstance(x, dict)) if isinstance(robj, list) else []
    readiness_ok = readiness_open == ["P6"] and readiness.get("readiness") == "ready_for_human_review"
    inputs = readiness.get("inputs") or {} if isinstance(readiness, dict) else {}
    for key, artifact in (("requirements", "current_requirements.json"), ("traceability", "current_agent_traceability.json"), ("validation_reqlinked", "current_spec_validation_reqlinked.json")):
        ref = inputs.get(key) or {}
        readiness_ok = readiness_ok and ref.get("sha256") == sha(blobs.get(artifact, b""))
    check("readiness_open_rows_and_input_digests", readiness_ok, "readiness open rows/formalized state and input digest cascade align with vendored current lane bytes")

    pack = obj("current_evidence_pack.json")
    pack_ok = isinstance(pack, dict)
    if pack_ok:
        for artifact in pack.get("artifacts") or []:
            if artifact.get("edge_class") != "content_identity":
                continue
            path = artifact.get("path")
            vendored = {
                "scenarios/real_migration_payment_ledger/requirements.json": "current_requirements.json",
                "scenarios/real_migration_payment_ledger/mumei/payment_ledger.mm": "current_payment_ledger.mm",
                "scenarios/real_migration_payment_ledger/agent_traceability.json": "current_agent_traceability.json",
                "scenarios/real_migration_payment_ledger/spec_validation_current_reqlinked.json": "current_spec_validation_reqlinked.json",
                "scenarios/real_migration_payment_ledger/readiness_report.json": "current_readiness_report.json",
                "scenarios/real_migration_payment_ledger/decision_packets/L3.json": "current_open_packet_L3.json",
                "scenarios/real_migration_payment_ledger/decision_packets/L5.json": "current_open_packet_L5.json",
                "scenarios/real_migration_payment_ledger/decision_packets/P6.json": "current_open_packet_P6.json",
            }.get(path)
            if vendored and artifact.get("sha256") != sha(blobs[vendored]):
                pack_ok = False
    if pack_ok:
        packet_artifacts = sorted(a.get("id") for a in pack.get("artifacts") or [] if str(a.get("id", "")).startswith("decision_packet_"))
        pack_ok = packet_artifacts == ["decision_packet_L3", "decision_packet_L5", "decision_packet_P6"]
    check("evidence_pack_content_identity_cascade", pack_ok, "current pack content-identity edges and open-decision-packet coverage recompute against vendored bytes")

    trace = obj("current_agent_traceability.json")
    trace_ok = isinstance(trace, dict)
    if trace_ok:
        tstatus = {r.get("requirement_id"): r.get("status") for r in trace.get("requirements", []) if isinstance(r, dict)}
        trace_ok = all(tstatus.get("REQ-" + row) == "formalized" for row in FINAL_FORMALIZED) and tstatus.get("REQ-P6") == "needs_review"
    check("traceability_formalized_mirror", trace_ok, "traceability mirror agrees with final formalized/open state without upgrading approval")

    boundary_ok = True
    for lane in ROWS:
        app = apps.get(lane) or {}
        boundary = str(app.get("boundary"))
        for forbidden in ("approval", "correctness", "adequacy", "semantic-equivalence"):
            boundary_ok = boundary_ok and forbidden in boundary and "never" in boundary
    check("application_boundary_non_promotion", boundary_ok, "application boundaries retain explicit non-promotion of approval/correctness/adequacy/semantic-equivalence")

    outcome = "verified" if not problems else "not_established"
    return {
        "schema": RESULT_SCHEMA,
        "outcome": outcome,
        "lane": LANE,
        "rows": sorted(ROWS.values()),
        "boundary": BOUNDARY,
        "checks": checks,
        "problems": problems,
    }, 0 if outcome == "verified" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", nargs="?", type=Path)
    args = parser.parse_args()
    report, code = recheck(args.bundle)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
