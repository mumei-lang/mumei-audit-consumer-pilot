"""Independently recheck the pinned Easter3 R2 producer rehearsal."""

import argparse
import json
from pathlib import Path

import evidence_containment as ec
from validate_layout_spec_handoff import digest, exact, read, require, strict_json


BUNDLE = "evidence/decision-refinement-rehearsal-recheck"
PIN = "PINNED_SOURCE.json"
COMMIT = "53cdf523aafdd1ffbf8de01b55ed4799d5f93e1f"
PIN_SHA256 = "63dbfba76018e4ba81b38bef962dbfe3225ca31e06f01a6a5d107bab02b7a397"
LANE = "real_migration_easter3"
ROW = "R2"
AUTHORITY = "agent-authored-rehearsal"
REPORT_SCHEMA = "mumei-demo.decision-refinement-rehearsal/v0"
SCENARIO = f"scenarios/{LANE}"
PROOF = "proofs/decision-rehearsal/easter3-r2"
SOURCES = {
    "easter3.mm": f"{SCENARIO}/mumei/easter3.mm",
    "packet.json": f"{SCENARIO}/decision_packets/{ROW}.json",
    "rehearsal.json": f"{PROOF}/rehearsal.json",
    "requirements.after.json": f"{PROOF}/requirements.after.json",
    "requirements.before.json": f"{SCENARIO}/requirements.json",
    "synthetic-decision.json": "rehearsal/easter3-r2/synthetic-decision.json",
}
BOUNDARY = (
    "Machine consistency of a pinned producer rehearsal with a synthetic decision only. "
    "No human decision, human_approved, production acceptance, verifier replay, correctness, "
    "or real-lane immutability is established; auto_provisional is never promoted."
)
OPEN = {"needs_review", "unformalized"}


def read_bundle(root):
    problems = []
    ec.bundle_entry_gate(root, "decision rehearsal", problems)
    require(not problems, "; ".join(problems))
    problems = ec.root_shape_problems(root, {*SOURCES, PIN}, set(), "decision rehearsal")
    require(not problems, "; ".join(problems))
    raw = read(root, PIN)
    require(digest(raw) == PIN_SHA256, "source pin differs from consumer reference")
    pin = strict_json(raw, PIN)
    exact(pin, "schema producer_repository producer_commit files", PIN)
    require(pin["schema"] == "mumei-audit-consumer-pilot.decision-refinement-rehearsal-pin/v0"
            and pin["producer_repository"] == "mumei-lang/mumei-demo"
            and pin["producer_commit"] == COMMIT, "source pin identity mismatch")
    rows = pin["files"]
    require(isinstance(rows, list) and len(rows) == len(SOURCES), "source file inventory mismatch")
    files = {}
    for (name, producer_path), row in zip(SOURCES.items(), rows):
        exact(row, "path producer_path sha256 bytes", "source file pin")
        require((row["path"], row["producer_path"]) == (name, producer_path), "source file path mismatch")
        data = read(root, name)
        require(type(row["bytes"]) is int and (row["bytes"], row["sha256"]) == (len(data), digest(data)),
                f"{name}: source blob digest or size mismatch")
        files[name] = data
    return files


def rows(doc):
    require(isinstance(doc, dict) and isinstance(doc.get("requirements"), list), "requirements missing")
    by_id = {}
    for row in doc["requirements"]:
        require(isinstance(row, dict) and isinstance(row.get("id"), str)
                and isinstance(row.get("status"), str), "invalid requirement row")
        require(row["id"] not in by_id, "duplicate requirement ID")
        by_id[row["id"]] = row
    return by_id


def exact_json(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def check_rehearsal(files):
    def load(name):
        return strict_json(files[name], name)

    report = load("rehearsal.json")
    exact(report, "schema status report_only rehearsal_only lane row decision authority_class authority_boundary "
          "real_lane_untouched packet_binding refinement_actions cross_row_effects revalidation readiness_diff "
          "decision_record", "rehearsal")
    require((report["schema"], report["status"], report["lane"], report["row"], report["decision"],
             report["authority_class"]) == (REPORT_SCHEMA, "rehearsed", LANE, ROW, "accept", AUTHORITY)
            and all(report[key] is True for key in ("report_only", "rehearsal_only", "real_lane_untouched"))
            and isinstance(report["authority_boundary"], str)
            and report["authority_boundary"].startswith("REHEARSAL ONLY"),
            "rehearsal identity or authority boundary mismatch")
    record = load("synthetic-decision.json")
    exact(record, "schema lane row decision rationale affected_rows authority packet_binding boundary", "decision input")
    exact(record["authority"], "class note", "decision authority")
    require(record["authority"]["class"] == AUTHORITY and record["lane"] == LANE and record["row"] == ROW
            and record["decision"] == "accept"
            and record["schema"] == "mumei-demo.migration-decision-record/v0"
            and exact_json(report["decision_record"], record), "synthetic decision mismatch")
    packet_binding = {"packet_path": SOURCES["packet.json"], "packet_sha256": digest(files["packet.json"])}
    require(report["packet_binding"] == record["packet_binding"] == packet_binding, "packet binding mismatch")

    before, after = load("requirements.before.json"), load("requirements.after.json")
    before_rows, after_rows = rows(before), rows(after)
    require(ROW in before_rows and ROW in after_rows and before_rows[ROW]["status"] in OPEN,
            "rehearsal target is not an open requirement")
    before_status = before_rows[ROW]["status"]
    packet = load("packet.json")
    require(isinstance(packet, dict) and
            (packet.get("schema"), packet.get("lane"), packet.get("requirement_id"),
             packet.get("current_status"), packet.get("state")) ==
            ("mumei-demo.human-decision-packet/v0", LANE, ROW, before_status, "pending_human_decision"),
            "packet does not target the pinned open requirement")
    affected = record["affected_rows"]
    require(isinstance(affected, list) and all(isinstance(item, str) and item in before_rows and item != ROW
                                             for item in affected)
            and len(set(affected)) == len(affected), "invalid affected rows")
    expected_effects = [
        {"row": key, "status": item["status"],
         "effect": "enumerated by the decision record — no silent reclassification applied"}
        for key, item in before_rows.items() if key in affected
    ]
    expected_diff = {
        "before_open_rows": sorted(key for key, item in before_rows.items() if item["status"] in OPEN),
        "after_open_rows": sorted(key for key, item in after_rows.items() if item["status"] in OPEN),
        "row_status_change": {"row": ROW, "before": before_status, "after": after_rows[ROW]["status"]},
    }
    before_rows[ROW].update(
        status="formalized", decision_provenance="REHEARSAL ONLY — synthetic agent-authored decision, never human approval",
    )
    require(exact_json(before, after), "copied requirements diverge from the single rehearsal update")
    require(report["readiness_diff"] == expected_diff and report["cross_row_effects"] == expected_effects
            and report["refinement_actions"] == [f"{ROW}: status {before_status} -> formalized (rehearsal)"],
            "reported rehearsal effects differ from independent recomputation")

    revalidation = report["revalidation"]
    exact(revalidation, "status verifier_status spec_sha256 spec_unchanged note", "revalidation")
    require(revalidation["status"] == "measured" and isinstance(revalidation["verifier_status"], str)
            and revalidation["spec_sha256"] == digest(files["easter3.mm"])
            and revalidation["spec_unchanged"] is True and isinstance(revalidation["note"], str),
            "reported revalidation spec binding mismatch")


def validate(repo):
    result = {
        "schema": "mumei-audit-consumer-pilot.decision-refinement-rehearsal-recheck/v0",
        "producer_commit": COMMIT,
        "outcome": "not_established",
        "problems": [],
        "boundary": BOUNDARY,
    }
    try:
        check_rehearsal(read_bundle(repo / BUNDLE))
    except (OSError, ValueError) as exc:
        result["problems"].append(str(exc))
    else:
        result["outcome"] = "verified"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    args = parser.parse_args()
    result = validate(args.repo)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["outcome"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
