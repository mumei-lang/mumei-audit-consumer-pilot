"""Offline decision bindings for the post-#930 readiness snapshot."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evidence_containment import pin_read_problems
from recheck_decision_application import strict_json_loads

PRODUCER_COMMIT = "f57ec938d42251623946a6d909f61e08ba0eedb2"
PAYMENT = "real_migration_payment_ledger"
YMD2ORD = "real_migration_ymd2ord"
SOURCES = {
    PAYMENT: {
        "P6": ("payment-ledger", "reject", "44944a76c2f463dea5a3c2db91e271de220e00034ce40d332fcfc7230a74200c"),
        "L3": ("payment-ledger", "reject", "b64ea02ad9469f561b5244fcdfc8563fcd6c6ee47e2d7662c89ff1f0f5119233"),
        "L5": ("payment-ledger", "accept", "972e9d70d5e52f92c3f1616e9a314687c2f68b91b56b1e29c785aea5f3304aad"),
    },
    YMD2ORD: {
        "R7": ("ymd2ord", "accept", "e0293fb937b17e06681395cc2e0ca46919d3a16bc85151f8cba8ca02091d05fc"),
        "R10": ("ymd2ord", "accept", "fbc9501bef43130f4d4d8b948bd90d8944b1bb955f2455d2874545d7bd77fc2c"),
    },
}


def event_path(prefix: str, row: str) -> str:
    return f"proofs/human-decision-application/{prefix}-{row.lower()}-decided/external-event.retrieval-recorded.json"


def required_paths(lane: str) -> list[str]:
    return [event_path(prefix, row) for row, (prefix, _, _) in SOURCES.get(lane, {}).items()]


def check_sources(
    root: Path, lane: str, rows: dict, traceability: dict, problems: list[str]
) -> dict[str, str]:
    accepted = {}
    for row, (prefix, decision, digest) in SOURCES.get(lane, {}).items():
        path = event_path(prefix, row)
        try:
            if pin_read_problems(root, path):
                raise ValueError("unsafe decision source path")
            data = (root / path).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("decision source digest mismatch")
            # The independent digest pins actor, provenance, URL and exact command bytes.
            record = json.loads(data)
            event = record["event"]
            command, error = strict_json_loads(event["body"].encode())
            if (
                error or not isinstance(command, dict)
                or hashlib.sha256(event["body"].encode()).hexdigest() != event["body_sha256"]
                or command.get("schema") != "mumei-demo.human-decision-command/v0"
                or (command.get("lane"), command.get("requirement_id"), command.get("decision")) != (lane, row, decision)
            ):
                raise ValueError("decision command binding mismatch")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            problems.append(f"{row}: pinned decision source unavailable or invalid: {exc}")
            continue
        source = rows.get(row, {})
        expected_status = "unformalized" if decision == "accept" else "rejected"
        if source.get("status") != expected_status:
            problems.append(f"{row}: pinned {decision} requires status {expected_status}")
        if decision == "reject":
            if source.get("decision") is not None:
                problems.append(f"{row}: rejected row carries unexpected decision text")
            continue
        text = (
            f"human decision accept per {event['url']} — business/domain decision record only; "
            "never correctness, adequacy, approval, or semantic-equivalence evidence"
        )
        if source.get("decision") != text:
            problems.append(f"{row}: requirement decision does not match pinned decision source")
        trace = [
            item for item in traceability.get("requirements", [])
            if isinstance(item, dict) and item.get("requirement_id") == f"REQ-{row}"
        ]
        if (
            len(trace) != 1 or trace[0].get("status") != expected_status
            or trace[0].get("linked_clauses") != []
            or trace[0].get("approval") != {"state": "unreviewed"}
        ):
            problems.append(f"{row}: pinned accept requires unformalized, unreviewed traceability with no links")
        accepted[row] = text
    return accepted
