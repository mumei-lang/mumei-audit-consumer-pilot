#!/usr/bin/env python3
"""Independent consumer re-check machinery v1 for defer decision applications.

This validates the defer no-op evidence shape without importing or executing
producer code. The committed bundle uses the mumei-demo#585 P6 rehearsal
fixture and lane bytes, plus an explicitly synthetic application-structure
fixture; it is machinery validation, never a real P6 decision record.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import evidence_containment

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "defer-decision-application-payment-p6-rehearsal"
REPORT_SCHEMA = "mumei-audit-consumer-pilot.defer-decision-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.defer-decision-application-pin/v0"
DESC_SCHEMA = "mumei-audit-consumer-pilot.defer-decision-lane-descriptor/v0"
COMMAND_KEYS = {"schema", "lane", "requirement_id", "decision", "affected_rows", "rationale"}
FORBIDDEN_DISPOSITIONS = {"consume", "consumed", "retire", "retired", "supersede", "superseded"}
CANONICAL_DEFER_SEMANTICS = "decision to postpone — business/domain decision record only, never approval, correctness, adequacy, or semantic-equivalence evidence"


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob_oid(b: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def strict_json(blob: bytes):
    def no_dupes(pairs):
        keys=[k for k,_ in pairs]
        if len(keys)!=len(set(keys)): raise ValueError("duplicate key")
        return dict(pairs)
    try: return json.loads(blob.decode(), object_pairs_hook=no_dupes), None
    except (ValueError, UnicodeDecodeError) as e: return None, str(e)


def mutate_diff(before: dict, after: dict) -> dict:
    return {
        "files_changed": sorted(k for k in before if before.get(k) != after.get(k)),
        "copy_additions": sorted(k for k in after if k not in before),
    }


def recheck(bundle: Path | None = None):
    bundle = bundle or BUNDLE
    checks=[]; problems=[]
    def check(name, ok, detail):
        checks.append({"check":name,"ok":bool(ok),"detail":detail})
        if not ok: problems.append(f"{name}: {detail}")
    def report(outcome, code):
        return {"schema":REPORT_SCHEMA,"outcome":outcome,"checks":checks,"problems":problems}, code

    contamination=[]
    if evidence_containment.bundle_entry_gate(bundle,"bundle",contamination):
        return {"schema":REPORT_SCHEMA,"outcome":"not_established","detail":"bundle contamination — vendored evidence is never read: "+"; ".join(contamination[:5])},2
    pinlist_problems=evidence_containment.pinlist_read_closure(bundle)
    if pinlist_problems:
        return {"schema":REPORT_SCHEMA,"outcome":"not_established","detail":"PINNED_SOURCE.json unreadable fail-closed: "+"; ".join(pinlist_problems)},2
    pin_path=bundle/"PINNED_SOURCE.json"
    if not pin_path.exists(): return {"schema":REPORT_SCHEMA,"outcome":"missing_evidence","detail":"PINNED_SOURCE.json absent"},2
    pin,err=strict_json(pin_path.read_bytes())
    if err or not isinstance(pin,dict) or pin.get("schema")!=PIN_SCHEMA:
        return {"schema":REPORT_SCHEMA,"outcome":"not_established","detail":f"pin invalid: {err or 'schema drift'}"},1
    desc=pin.get("lane_descriptor")
    if not isinstance(desc,dict) or desc.get("schema")!=DESC_SCHEMA:
        return {"schema":REPORT_SCHEMA,"outcome":"not_established","detail":"lane descriptor missing, malformed, or unsupported"},1
    names=desc.get("artifact_names") or {}
    schemas=desc.get("schemas") or {}
    need={"event","application","packet","policy","requirements_before","requirements_after","spec"}
    if set(names)!=need or set(schemas)!={"event","command","application","packet","policy"}:
        return {"schema":REPORT_SCHEMA,"outcome":"not_established","detail":"descriptor artifact/schema surface drift"},1
    lane=desc.get("lane"); row=desc.get("requirement_id"); lane_root=desc.get("lane_root")

    blobs={}; pin_ok=True; git_ok=True
    entries=pin.get("files")
    if not isinstance(entries,list) or not entries: pin_ok=False
    for e in entries if isinstance(entries,list) else []:
        p=bundle/e.get("vendored","")
        entry_read=evidence_containment.pin_read_problems(bundle,e.get("vendored",""))
        if entry_read:
            pin_ok=False
            problems.extend(entry_read)
            continue
        if not p.exists(): pin_ok=False; problems.append(f"missing vendored file {e.get('vendored')}"); continue
        b=p.read_bytes(); blobs[e["vendored"]]=b
        if sha256(b)!=e.get("sha256"): pin_ok=False; problems.append(f"sha256 mismatch {e['vendored']}")
        oid=e.get("git_blob_oid")
        if oid is not None and git_blob_oid(b)!=oid:
            git_ok=False; problems.append(f"git blob object mismatch {e['vendored']}")
    check("pin_sha256_integrity",pin_ok,"all vendored bytes match pinned sha256")
    check("git_blob_object_binding",git_ok,"producer-sourced vendored bytes recompute to pinned git blob object ids")
    if not pin_ok: return report("failed",1)

    parsed={}; strict_ok=True
    for n,b in blobs.items():
        if not n.endswith(".json"): continue
        obj,e=strict_json(b)
        if e: strict_ok=False; problems.append(f"{n}: strict JSON failed: {e}")
        else: parsed[n]=obj
    check("strict_json_no_duplicate_keys",strict_ok,"all vendored JSON parses strictly with duplicate keys rejected")
    def art(role): return parsed.get(names[role])

    event=art("event"); app=art("application"); packet=art("packet"); policy=art("policy")
    command=None; actor=None
    ev_ok=isinstance(event,dict) and event.get("schema")==schemas["event"]
    check("event_schema_exact",ev_ok,"event schema exact")
    if ev_ok:
        prov=event.get("record_provenance") or {}
        check("event_synthetic_rehearsal_classification",prov.get("kind")=="test-fixture" and prov.get("explicitly_synthetic") is True,"event is explicitly synthetic rehearsal evidence, never a real occurrence claim")
        ev=event.get("event") or {}; body=ev.get("body"); actor=ev.get("actor")
        expected=desc.get("expected_event") or {}
        exact=(ev.get("url")==expected.get("url") and ev.get("body_sha256")==expected.get("body_sha256") and actor==expected.get("actor"))
        check("target_event_exact_binding",exact,"event URL/body sha256/actor exactly match consumer-pinned rehearsal event")
        digest=isinstance(body,str) and sha256(body.encode())==ev.get("body_sha256")
        check("event_body_digest",digest,"event body digest recomputes exactly")
        if isinstance(body,str): command,_=strict_json(body.encode())
        cmd_ok=(isinstance(command,dict) and set(command)==COMMAND_KEYS and command.get("schema")==schemas["command"] and command.get("lane")==lane and command.get("requirement_id")==row and command.get("decision")=="defer" and command.get("affected_rows")==[] and isinstance(command.get("rationale"),str) and command["rationale"].strip())
        check("defer_command_exact",bool(cmd_ok),"command is exact v0 defer for target lane/row with affected_rows empty")
    else: cmd_ok=False

    pol_ok=isinstance(policy,dict) and policy.get("schema")==schemas["policy"] and actor in (policy.get("authorized_actors") or [])
    check("actor_policy_binding",pol_ok,"actor policy schema exact and event actor authorized")
    packet_ok=isinstance(packet,dict) and packet.get("schema")==schemas["packet"] and packet.get("lane")==lane and packet.get("requirement_id")==row and packet.get("state")=="pending_human_decision"
    check("packet_live_target_binding",packet_ok,"packet targets lane/row and remains pending_human_decision")
    if packet_ok:
        refs=packet.get("digest_bound_references") or []
        reqref=next((r for r in refs if r.get("label")=="requirement_artifact"),{})
        check("packet_requirements_digest_binding",reqref.get("sha256")==sha256(blobs[names["requirements_before"]]),"packet requirement digest matches independent before bytes")

    app_ok=isinstance(app,dict) and app.get("schema")==schemas["application"] and app.get("lane")==lane and app.get("row")==row and app.get("decision")=="defer"
    check("application_defer_binding",app_ok,"application schema/lane/row/decision exact")
    if app_ok:
        ids=app.get("input_identities") or {}
        check("application_event_policy_digest_binding",ids.get("event_record_sha256")==sha256(blobs[names["event"]]) and ids.get("actor_policy_sha256")==sha256(blobs[names["policy"]]),"application binds exact vendored event/policy digests")
        check("application_report_only_copy",app.get("status")=="applied_to_copy" and app.get("report_only") is True and app.get("real_lane_untouched") is True,"application is copied-lane report-only and real lane untouched")
        prov=app.get("event_record_provenance") or {}
        check("application_event_fixture_provenance",prov.get("kind")=="test-fixture" and prov.get("explicitly_synthetic") is True,"application preserves explicit test-fixture provenance for rehearsal evidence")
        classification=app.get("external_event_chain_classification","")
        check("event_chain_not_real_occurrence_claim","explicitly synthetic fixture evidence" in classification and "never the event existence" in classification,"event chain classification remains non-real-occurrence and explicitly synthetic")
        defer=app.get("defer") or {}
        disp=defer.get("packet_disposition")
        disposition_ok=disp=="retained_open" and disp not in FORBIDDEN_DISPOSITIONS and not any(tok in disp for tok in FORBIDDEN_DISPOSITIONS)
        check("packet_disposition_retained_open",disposition_ok,"packet disposition is exactly retained_open, never consume/retire/supersede")
        semantics=defer.get("semantics","")
        check("defer_boundary_record_only",semantics == CANONICAL_DEFER_SEMANTICS,"defer semantics exactly match canonical business/domain-record boundary — appended overclaims fail closed")
        rev=app.get("revalidation") or {}
        measured=rev.get("status")=="measured" and rev.get("verifier_status")=="success"
        spec_sha=sha256(blobs[names["spec"]])
        per=rev.get("per_file") or []
        rev_ok=(measured and rev.get("spec_sha256")==spec_sha and rev.get("spec_unchanged") is True and len(per)==1 and per[0].get("spec_file")=="payment_ledger.mm" and per[0].get("verifier_status")=="success" and per[0].get("spec_sha256")==spec_sha)
        check("revalidation_measured_success_binding",rev_ok,"revalidation is measured+success and binds the independent spec bytes")
        check("defer_establishment_gate",defer.get("established") is True if measured else defer.get("established") is False,"defer established flag follows measured+success gate")
        check("empty_change_enumerations",app.get("row_field_changes")==[] and app.get("document_field_changes")==[] and app.get("cross_row_effects")==[],"defer enumerates zero row/document/cross-row changes")

    before=blobs[names["requirements_before"]]; after=blobs[names["requirements_after"]]
    check("defer_requirements_byte_identity",before==after,"defer requirements before/after bytes are identical — no hidden mutation")
    bd,bde=strict_json(before); ad,ade=strict_json(after)
    rows_ok=not bde and not ade and isinstance(bd,dict) and isinstance(ad,dict)
    if rows_ok:
        br={r.get("id"):r for r in bd.get("requirements",[]) if isinstance(r,dict)}; ar={r.get("id"):r for r in ad.get("requirements",[]) if isinstance(r,dict)}
        target_open=row in br and row in ar and br[row].get("status")==ar[row].get("status")
        check("target_row_status_non_transition",target_open,"target row status does not transition under defer")
        opens=sorted(k for k,v in ar.items() if v.get("status") in {"needs_review","unformalized"})
        diff=app.get("readiness_diff") or {} if isinstance(app,dict) else {}
        rok=(diff.get("before_open_rows")==diff.get("after_open_rows")==opens==desc.get("expected_open_rows") and row in diff.get("after_open_rows",[]) and (diff.get("row_status_change") or {}).get("before")==(diff.get("row_status_change") or {}).get("after"))
        check("readiness_open_rows_unchanged",rok,"readiness before/after open rows are unchanged and include the deferred row")

    if isinstance(app,dict):
        proof=app.get("copy_mutation_proof")
        proof_ok=isinstance(proof,dict)
        if proof_ok:
            im=proof.get("input_manifest"); am=proof.get("after_manifest")
            recomputed=mutate_diff(im if isinstance(im,dict) else {},am if isinstance(am,dict) else {})
            proof_ok=(isinstance(im,dict) and isinstance(am,dict) and recomputed.get("files_changed")==proof.get("files_changed") and recomputed.get("copy_additions")==proof.get("copy_additions") and proof.get("files_changed")==[] and proof.get("copy_additions")==[] and "producer-local pipeline self-check" in proof.get("nature","") and "never independent consumer verification" in proof.get("nature",""))
            vendored_lane={}
            for e in entries:
                pp=e.get("producer_path","")
                if pp.startswith(lane_root+"/") and e.get("vendored") in blobs:
                    vendored_lane[pp[len(lane_root)+1:]]=sha256(blobs[e["vendored"]])
            proof_ok=proof_ok and im==vendored_lane and am==vendored_lane and proof.get("requirements_input_sha256")==sha256(before) and proof.get("requirements_after_sha256")==sha256(after) and im.get("requirements.json")==sha256(before) and am.get("requirements.json")==sha256(after)
        check("copy_mutation_manifest_independent_diff",proof_ok,"consumer recomputes full input/after manifest diff; files_changed/copy_additions match and manifests equal vendored lane bytes")

    outcome="verified" if not problems else "not_established"
    return report(outcome,0 if outcome=="verified" else 1)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("bundle",nargs="?",type=Path)
    ns=ap.parse_args()
    rep,code=recheck(ns.bundle)
    print(json.dumps(rep,indent=2,ensure_ascii=False))
    return code

if __name__=="__main__":
    raise SystemExit(main())
