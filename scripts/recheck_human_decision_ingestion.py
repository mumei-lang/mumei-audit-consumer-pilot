"""Independently check the single Easter3 R2 retrieval-recorded ingestion."""

import argparse
import json
from pathlib import Path

from validate_decision_evidence import COMMAND_SCHEMA, validate_vendored
from validate_layout_spec_handoff import digest, exact, read, require, strict_json


BUNDLE = "evidence/human-decision-ingestion-recheck"
ARTIFACT = f"{BUNDLE}/easter3-r2.json"
PIN = f"{BUNDLE}/PINNED_SOURCE.json"
PIN_SCHEMA = "mumei-audit-consumer-pilot.human-decision-ingestion-pin/v0"
PIN_SHA256 = "09aa186a199ea3ec7332f9aa763a36a7bfe6256c6b003b4f9e234f2bb1b936e7"
PRODUCER_COMMIT = "f0c93e71f60071c5065fe3b8e5a3521a550a0fcf"
INPUT_BUNDLE = "evidence/decision-application-easter3-r2"
INPUT_PIN_SHA256 = "c6ce08eda1bd9f58ee2ec8a24d3441bac562dcdcfb4b56e5989811c32b8e64cc"
INPUTS = {
    "event": "app_external-event.retrieval-recorded.json",
    "policy": "policy_authorized_decision_actors.json",
    "packet": "app_decision-packet.consumed.json",
    "requirements": "requirements.before.json",
}
LANE, ROW = "real_migration_easter3", "R2"
SCHEMA = "mumei-demo.human-decision-ingestion/v0"
REPORT_SCHEMA = "mumei-audit-consumer-pilot.human-decision-ingestion-recheck/v0"
PRODUCER_BOUNDARY = (
    "a validated human decision is a business/domain decision record only — never approval, correctness, "
    "production or business adequacy, or semantic-equivalence evidence"
)
PRODUCER_CLASSIFICATION = (
    "the pinned event record is producer-declared/fixture evidence about an external event — offline "
    "validation verifies internal consistency and authorization policy, never the event's existence; "
    "retrieval metadata is recorded, not trusted"
)
PACKET_DERIVATION = "machinery-derived-at-ingestion — bound to the lane packet bytes supplied at validation time"
BOUNDARY = (
    "Offline consistency of one ingestion of producer-declared event evidence only. "
    "No independent authentication of GitHub, the actor or the retrieval, human review of the ingestion, "
    "decision application, verifier replay, correctness, semantic equivalence or production acceptance."
)


def read_inputs(repo):
    pin_path = f"{INPUT_BUNDLE}/PINNED_SOURCE.json"
    raw = read(repo, pin_path)
    require(digest(raw) == INPUT_PIN_SHA256, "existing decision application source pin mismatch")
    pins = {entry["vendored"]: entry["sha256"] for entry in strict_json(raw, pin_path)["files"]}
    files = {}
    for label, name in INPUTS.items():
        data = read(repo, f"{INPUT_BUNDLE}/{name}")
        require(digest(data) == pins[name], f"{label}: existing source digest mismatch")
        files[label] = data
    return files


def check_ingestion(raw, files):
    report = strict_json(raw, "ingestion")
    exact(report, "schema status report_only external_event_chain_classification decision_record boundary", "ingestion")
    require(report["schema"] == SCHEMA and report["status"] == "validated" and report["report_only"] is True,
            "ingestion identity or report-only flag mismatch")
    require(report["boundary"] == PRODUCER_BOUNDARY
            and report["external_event_chain_classification"] == PRODUCER_CLASSIFICATION,
            "ingestion claim boundary mismatch")

    event = strict_json(files["event"], "external event")
    exact(event, "schema record_provenance event retrieval", "external event")
    exact(event["record_provenance"], "kind note", "event provenance")
    require(event["record_provenance"]["kind"] == "retrieval-recorded", "event is not retrieval-recorded")
    ev = event["event"]
    exact(ev, "kind url actor body body_sha256", "event payload")
    require(ev["kind"] == "github_issue_comment" and isinstance(ev["body"], str), "event kind or body mismatch")
    command = strict_json(ev["body"].encode("utf-8"), "event command")
    exact(command, "schema lane requirement_id decision rationale affected_rows", "event command")
    require(command["schema"] == COMMAND_SCHEMA and (command["lane"], command["requirement_id"]) == (LANE, ROW)
            and command["decision"] == "accept" and command["affected_rows"] == [],
            "event command target, decision or affected rows mismatch")

    packet = strict_json(files["packet"], "decision packet")
    requirements = strict_json(files["requirements"], "pre-decision requirements")
    require(isinstance(requirements, dict)
            and requirements.get("schema") == "mumei-demo.requirement-traceability-slice/v0"
            and isinstance(requirements.get("requirements"), list),
            "pre-decision requirements missing")
    rows = [row for row in requirements["requirements"] if isinstance(row, dict) and row.get("id") == ROW]
    require(len(rows) == 1 and rows[0].get("status") in ("needs_review", "unformalized"),
            "target is not a unique pre-decision open row")
    require(isinstance(packet, dict)
            and (packet.get("lane"), packet.get("requirement_id")) == (LANE, ROW)
            and packet.get("state") == "pending_human_decision"
            and packet.get("current_status") == rows[0]["status"], "packet target or status mismatch")

    strict_json(files["policy"], "actor policy")
    evidence = validate_vendored(event_bytes=files["event"], policy_bytes=files["policy"], packet_bytes=files["packet"])
    require(evidence["status"] == "verified" and evidence["packet_binding_source"] == "consumer_derived",
            "event body, actor policy or packet evidence inconsistent")

    record = report["decision_record"]
    exact(record, "schema lane row decision rationale affected_rows authority packet_binding", "decision record")
    require((record["schema"], record["lane"], record["row"], record["decision"])
            == ("mumei-demo.migration-decision-record/v0", command["lane"], command["requirement_id"], command["decision"])
            and record["rationale"] == command["rationale"] and record["affected_rows"] == command["affected_rows"],
            "decision record differs from the event command")
    require(record["authority"] == {
        "class": "human-external",
        "provenance": {
            "kind": ev["kind"],
            "url": ev["url"],
            "actor": ev["actor"],
            "decision_text": ev["body"],
            "decision_text_sha256": digest(ev["body"].encode("utf-8")),
        },
    }, "decision record authority differs from the pinned event")
    require(record["packet_binding"] == {
        "packet_sha256": digest(files["packet"]),
        "derivation": PACKET_DERIVATION,
    }, "ingestion packet binding differs from the pinned packet")


def recheck(repo):
    try:
        pin_bytes = read(repo, PIN)
        require(digest(pin_bytes) == PIN_SHA256, "ingestion source pin differs from consumer reference")
        pin = strict_json(pin_bytes, "ingestion source pin")
        exact(pin, "artifact bytes producer_commit producer_repository schema sha256", "ingestion source pin")
        require((pin["schema"], pin["producer_repository"], pin["producer_commit"], pin["artifact"])
                == (PIN_SCHEMA, "mumei-lang/mumei-demo", PRODUCER_COMMIT, "easter3-r2.json"),
                "ingestion source pin identity mismatch")
        raw = read(repo, ARTIFACT)
        require(type(pin["bytes"]) is int and (len(raw), digest(raw)) == (pin["bytes"], pin["sha256"]),
                "ingestion artifact digest or byte count mismatch")
        check_ingestion(raw, read_inputs(repo))
    except (ValueError, OSError) as exc:
        return {"schema": REPORT_SCHEMA, "outcome": "not_established", "problem": str(exc), "boundary": BOUNDARY}
    return {"schema": REPORT_SCHEMA, "outcome": "verified", "boundary": BOUNDARY}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    result = recheck(parser.parse_args().repo)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["outcome"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
