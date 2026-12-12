#!/usr/bin/env python3
"""Independent consumer re-check of human decision packets (consumer-pilot#82).

The packets (mumei-demo#543, schema ``mumei-demo.human-decision-packet/v0``)
are vendored byte-for-byte under ``evidence/decision-packets/`` at the producer
commit recorded in ``PINNED_SOURCE.json``. They are producer-side review
preparation — never human decisions. This harness treats them as untrusted
bytes and independently verifies, fail-closed:

- vendored bytes match the sha256 pins in PINNED_SOURCE.json (integrity boundary)
- packet schema is exactly the pinned v0 schema (stale/migrated schema rejected)
- every digest-bound reference resolves inside the bundle and its sha256
  matches the vendored bytes — never trusted from producer text
- coverage: exactly one packet per open (needs_review/unformalized) row of the
  vendored requirements artifacts; no packet exists for any closed row
- state is exactly ``pending_human_decision`` and no approval-shaped key or
  approval/adequacy/correctness vocabulary exists in the machine status surface
- alternatives are exactly the canonical five with non-empty consequences
- absent references carry explicit absence reasons — evidence absence is
  never zero and never strength

This harness is an independent reimplementation: it does not import or execute
producer validation code. What it establishes is internal consistency and
honest labeling of the producer packaging — review readiness only, never human
approval, correctness, adequacy, business suitability, or semantic equivalence.
Deeper semantic verification of the referenced validation artifacts is
``not_established`` here: it is covered (for the lanes where it exists) by the
independent reqlinked-validation recheck lane, and absence of that coverage is
reported, never silently treated as verification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import sys as _sxsys
from pathlib import Path

_sxsys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_containment
import semantic_export as sx

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "decision-packets"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.decision-packets-recheck/v0"
PACKET_SCHEMA = "mumei-demo.human-decision-packet/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.decision-packets-pin/v0"

LANES = ["real_migration_easter3", "real_migration_ymd2ord", "real_migration_payment_ledger"]
OPEN_STATUSES = {"needs_review", "unformalized"}

CANONICAL_ALTERNATIVES = ["accept", "reject", "narrow_domain", "defer", "reformulate"]

FABRICATED_DECISION_KEYS = {
    "decision_record", "approval", "human_decision", "signoff", "sign_off",
    # #91: approval-shaped machine decision surfaces. Canonical alternative
    # *labels* accept/reject are legitimate review options nested under
    # alternatives[].alternative — these are packet KEYS, never alternative values,
    # so no false positive is possible.
    "approved", "accepted", "rejected", "decided", "adopted",
    "approval_status", "human_approval",
}
STATUS_SURFACE_KEYS = {"state", "decision", "outcome", "verdict", "resolution", "status_override"}
PROHIBITED_STATUS_VOCABULARY = [
    "approved", "approval", "adequate", "adequacy", "correct", "correctness",
    "business_suitable", "semantically_equivalent", "semantic_equivalence",
    "resolved", "accepted", "rejected", "endorsed",
]

REQUIRED_REFERENCE_LABELS = {"requirement_artifact", "traceability_artifact", "validation_evidence", "source_scenario_documentation"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# decision/approval-shaped tokens (#91 round 2): exact-list matching is
# launderable — `approved_by`, camelCase `approvalStatus`, and nested
# `meta.decision` all escape it. Keys are normalized (camelCase→snake,
# lowercase, separator split) and any segment CONTAINING a token fails closed —
# negated forms like `unapproved` fail closed too, since a review-preparation
# packet is never decision evidence in either direction.
DECISION_SURFACE_TOKENS = (
    "approval", "approved", "accepted", "rejected", "decided", "adopted",
    "decision", "outcome", "verdict", "resolution", "signoff",
)

# canonical packet-schema key that legitimately contains a decision token —
# `decision_question` is the question being prepared for a human, never a
# decision surface. The exception is exactly the top-level, case-sensitive key
# and nothing else: a nested `meta.decision_question` or a case variant like
# `Decision_Question` is not the schema key and fails closed (#91 round 3).
CANONICAL_TOP_LEVEL_EXCEPTION = "decision_question"


def _key_segments(key: str) -> list[str]:
    import re as _re
    snake = _re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).lower()
    return [seg for seg in _re.split(r"[^a-z0-9]+", snake) if seg]


def key_is_decision_shaped(key: str, *, top_level_exact_canonical: bool = False) -> bool:
    if top_level_exact_canonical and key == CANONICAL_TOP_LEVEL_EXCEPTION:
        return False
    segments = _key_segments(key)
    return any(token in seg for seg in segments for token in DECISION_SURFACE_TOKENS)


def approval_shaped_keys_anywhere(node: object, path: str = "") -> list[str]:
    """Every key in the packet object tree matching the decision/approval-shaped
    token vocabulary after normalization, with its location. Nesting, camelCase,
    separator variation, and affixes never launder an approval surface. The
    canonical `decision_question` exception applies only at the exact top-level
    case-sensitive position. Values are not scanned here: canonical alternative
    labels (accept/reject) are values, and legitimate review vocabulary must not
    false-positive."""
    hits: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            where = f"{path}.{key}" if path else str(key)
            top_level = not path
            if isinstance(key, str) and key_is_decision_shaped(key, top_level_exact_canonical=top_level):
                hits.append(where)
            hits.extend(approval_shaped_keys_anywhere(value, where))
    elif isinstance(node, list):
        for i, item in enumerate(node):
            hits.extend(approval_shaped_keys_anywhere(item, f"{path}[{i}]"))
    return hits


def validate_pin_integrity(pin: object, bundle: Path) -> list[str]:
    """Shared fail-closed pin validation for consumer lanes.

    The pin is untrusted vendored bytes: schema must be exact, every files
    entry must be an object with string path/sha256, digests must match, and
    stray unpinned files are undeclared bytes, never evidence. Never raises.
    """
    problems: list[str] = []
    if not isinstance(pin, dict):
        return ["PINNED_SOURCE.json is not an object"]
    if pin.get("schema") != PIN_SCHEMA:
        problems.append(f"pin schema must be exactly {PIN_SCHEMA}")
    entries = pin.get("files")
    if not isinstance(entries, list):
        problems.append("pin files must be a list")
        return problems
    pinned: dict[str, str] = {}
    malformed_paths: set[str] = set()
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            problems.append(f"pin files entry {i} is not an object — malformed registration fails closed")
            continue
        rel = entry.get("path")
        digest = entry.get("sha256")
        if not isinstance(rel, str) or not isinstance(digest, str):
            problems.append(f"pin files entry {i} missing string path/sha256")
            continue
        # pin paths are POSIX relative normalized paths confined to the
        # bundle: absolute paths, drive prefixes, empty paths, dot segments,
        # backslashes and parent traversal never name vendored evidence — a
        # pin entry pointing outside the bundle binds nothing the consumer
        # verified. Canonical validation lives in evidence_containment (F2/F3).
        if evidence_containment.strict_relpath(rel) is None:
            problems.append(f"pin files entry {i} path is not a confined POSIX relative normalized path: {rel!r} — out-of-bundle pins bind nothing")
            malformed_paths.add(rel)
            continue
        if rel in pinned:
            problems.append(f"pin files entry duplicates path: {rel} — duplicate registrations are ambiguous, never trusted")
            continue
        pinned[rel] = digest
    for rel, digest in sorted(pinned.items()):
        target = bundle / rel
        # canonical read closure: symlink target/parent, escape and
        # non-regular carriers are never opened — a planted carrier is a
        # fail-closed problem, never a read-then-judge
        entry_read = evidence_containment.pin_read_problems(bundle, rel)
        if entry_read:
            problems.extend(entry_read)
            continue
        if not target.exists():
            problems.append(f"pinned file missing: {rel}")
        elif target.is_dir():
            problems.append(f"pinned path is a directory, never a file digest: {rel}")
        else:
            try:
                if sha256(target.read_bytes()) != digest:
                    problems.append(f"pinned file digest mismatch (tampered or stale): {rel}")
            except OSError:
                problems.append(f"pinned file unreadable: {rel} — unreadable bytes fail closed")
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink():
            problems.append(f"symlink present in bundle: {path.relative_to(bundle)} — vendored evidence is plain bytes, never indirection")
            continue
        if path.is_file() and path.name != "PINNED_SOURCE.json":
            rel = str(path.relative_to(bundle))
            if rel not in pinned and rel not in malformed_paths:
                problems.append(f"unpinned file present in bundle: {rel} — undeclared bytes are not evidence")
    return problems


def recheck(bundle: Path = BUNDLE) -> dict:
    report = {
        "schema": REPORT_SCHEMA,
        "overall": "not_established",
        "problems": [],
        "lanes": {},
        "coverage": {},
        "limitations": [],
        "boundary": (
            "consumer re-check of producer review-preparation packets only — packet validity "
            "is review readiness, never human approval, correctness, adequacy, business "
            "suitability, or semantic equivalence; absence of evidence is never zero and "
            "never strength"
        ),
    }
    problems = report["problems"]

    if evidence_containment.bundle_entry_gate(bundle, "bundle", problems):
        # a contaminated bundle is never read further: detection means
        # no-read, never read-and-judge-invalid
        return report
    pinlist_problems = evidence_containment.pinlist_read_closure(bundle)
    if pinlist_problems:
        problems.extend(pinlist_problems)
        return report
    pin_path = bundle / "PINNED_SOURCE.json"
    if not pin_path.exists():
        problems.append("PINNED_SOURCE.json missing — provenance boundary absent")
        return report
    try:
        pin = json.loads(pin_path.read_text())
    except json.JSONDecodeError as exc:
        problems.append(f"PINNED_SOURCE.json is malformed JSON — untrusted bytes must never crash the verifier: {exc}")
        return report
    if not isinstance(pin, dict):
        problems.append("PINNED_SOURCE.json is not an object")
        return report
    if pin.get("schema") != PIN_SCHEMA:
        problems.append(f"pin schema must be {PIN_SCHEMA}")

    # 1. vendored bytes match pins — duplicate registrations are ambiguous,
    # never trusted, and every controlled read is closed before it happens:
    # a symlink or non-regular carrier is a fail-closed problem, never bytes
    pinned = {}
    seen_pin_paths: set[str] = set()
    for entry in pin.get("files", []):
        ep = entry.get("path") if isinstance(entry, dict) else None
        if ep in seen_pin_paths:
            problems.append(f"pin files entry duplicates path: {ep} — duplicate registrations are ambiguous, never trusted")
        if isinstance(ep, str):
            seen_pin_paths.add(ep)
            pinned[ep] = entry.get("sha256")
    for rel, digest in sorted(pinned.items()):
        path = bundle / rel
        entry_read = evidence_containment.pin_read_problems(bundle, rel)
        if entry_read:
            problems.extend(entry_read)
            continue
        if not path.exists():
            problems.append(f"pinned file missing: {rel}")
        elif sha256(path.read_bytes()) != digest:
            problems.append(f"pinned file digest mismatch (tampered or stale): {rel}")
    stray = []
    for path in sorted(bundle.rglob("*")):
        if path.is_file() and path.name != "PINNED_SOURCE.json":
            rel = str(path.relative_to(bundle))
            if rel not in pinned:
                stray.append(rel)
    for rel in stray:
        problems.append(f"unpinned file present in bundle: {rel} — undeclared bytes are not evidence")

    # 2. per-lane packet verification
    total_open = 0
    total_packets = 0
    for lane in LANES:
        lane_dir = bundle / "scenarios" / lane
        lane_problems = []
        req_path = lane_dir / "requirements.json"
        if not req_path.exists():
            lane_problems.append("requirements artifact missing — coverage cannot be established")
            report["lanes"][lane] = {"status": "not_established", "problems": lane_problems}
            continue
        try:
            requirements = json.loads(req_path.read_text())["requirements"]
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            lane_problems.append(f"requirements artifact malformed — coverage not_established, never assumed: {exc}")
            report["lanes"][lane] = {"status": "not_established", "problems": lane_problems}
            problems.extend(lane_problems)
            continue
        open_rows = sorted(r["id"] for r in requirements if r.get("status") in OPEN_STATUSES)
        closed_rows = sorted(r["id"] for r in requirements if r.get("status") not in OPEN_STATUSES)
        total_open += len(open_rows)

        packet_dir = lane_dir / "decision_packets"
        packet_files = sorted(packet_dir.glob("*.json")) if packet_dir.exists() else []
        packet_ids = sorted(p.stem for p in packet_files)
        total_packets += len(packet_ids)

        for rid in open_rows:
            if rid not in packet_ids:
                lane_problems.append(f"open row {rid} has no packet — omitted open row")
        for pid in packet_ids:
            if pid not in open_rows:
                lane_problems.append(f"packet {pid} exists for a row that is not open — fabricated or stale packet")
            if packet_ids.count(pid) != 1:
                lane_problems.append(f"packet {pid} duplicated")
        for rid in closed_rows:
            if rid in packet_ids:
                lane_problems.append(f"closed row {rid} has a packet — fabricated approval surface")

        for pf in packet_files:
            try:
                packet = json.loads(pf.read_text())
            except json.JSONDecodeError as exc:
                lane_problems.append(f"{pf.name}: malformed JSON: {exc}")
                continue
            prefix = f"{lane}/{pf.name}"
            if packet.get("schema") != PACKET_SCHEMA:
                lane_problems.append(f"{prefix}: schema must be exactly {PACKET_SCHEMA} — stale or migrated schema rejected")
            if packet.get("state") != "pending_human_decision":
                lane_problems.append(f"{prefix}: state must be exactly pending_human_decision — anything else is a fabricated decision")
            for where in approval_shaped_keys_anywhere(packet):
                lane_problems.append(f"{prefix}: decision/approval-shaped key '{where}' present — nesting, casing, or affixes never launder an approval surface")
            for key in STATUS_SURFACE_KEYS:
                # presence at any value type is a decision surface — a non-string
                # value (object/null/bool) is not an escape hatch
                if key != "state" and key in packet:
                    lane_problems.append(f"{prefix}: decision-surface key '{key}' must not exist in a review packet")
            surface = json.dumps({k: v for k, v in packet.items() if k in STATUS_SURFACE_KEYS or k == "state"}).lower()
            for word in PROHIBITED_STATUS_VOCABULARY:
                if word in surface:
                    lane_problems.append(f"{prefix}: approval-shaped vocabulary '{word}' in machine status surface")
            alts = packet.get("alternatives")
            if not isinstance(alts, list) or [a.get("alternative") for a in alts] != CANONICAL_ALTERNATIVES:
                lane_problems.append(f"{prefix}: alternatives must be exactly the canonical five in order")
            elif any(not a.get("consequences") for a in alts):
                lane_problems.append(f"{prefix}: alternative without consequences")
            if packet.get("current_status") not in OPEN_STATUSES:
                lane_problems.append(f"{prefix}: current_status is not an open status")
            refs = packet.get("digest_bound_references")
            if not isinstance(refs, list) or not refs:
                lane_problems.append(f"{prefix}: digest_bound_references missing")
                continue
            labels = [r.get("label") for r in refs]
            missing_labels = REQUIRED_REFERENCE_LABELS - set(labels)
            if missing_labels:
                lane_problems.append(f"{prefix}: missing required reference labels {sorted(missing_labels)}")
            if labels.count("validation_evidence") > 1:
                lane_problems.append(f"{prefix}: duplicate validation_evidence labels are ambiguous")
            for ref in refs:
                if ref.get("present"):
                    target = bundle / ref.get("path", "")
                    if evidence_containment.strict_relpath(ref.get("path", "")) is None:
                        lane_problems.append(f"{prefix}: referenced artifact path is not a confined POSIX relative normalized path: {ref.get('path')!r} — out-of-bundle references bind nothing")
                        continue
                    ref_read = evidence_containment.pin_read_problems(bundle, ref.get("path", ""))
                    if ref_read:
                        lane_problems.extend(f"{prefix}: {rp}" for rp in ref_read)
                        continue
                    if not target.exists():
                        lane_problems.append(f"{prefix}: referenced artifact missing from bundle: {ref.get('path')}")
                    elif sha256(target.read_bytes()) != ref.get("sha256"):
                        lane_problems.append(f"{prefix}: digest mismatch for {ref.get('path')} — reference does not bind the vendored bytes")
                else:
                    if ref.get("label") in REQUIRED_REFERENCE_LABELS:
                        lane_problems.append(f"{prefix}: required reference {ref.get('label')} absent — absence of mandatory evidence fails closed")
                    if not ref.get("absence_reason"):
                        lane_problems.append(f"{prefix}: absent reference {ref.get('label')} without explicit absence_reason — absence must never read as zero")

        lane_edges = [
            sx.digest_edge("pinned_bytes_digest_verification", not any("digest mismatch" in x or "pinned file missing" in x for x in problems)),
            sx.digest_edge("packet_reference_digest_bindings", not any("digest mismatch for" in x or "referenced artifact missing" in x for x in lane_problems)),
            sx.semantic_edge("packet_shape_validation", "finite_observation", True),
            sx.semantic_edge("decision_content", "producer_declared", bool(packet_ids)),
        ]
        lane_gaps = [
            sx.gap("human_decision", "unsupported"),
            sx.gap("approval", "unsupported"),
            sx.gap("semantic_verification_of_references", "semantic_equality"),
        ]
        report["lanes"][lane] = {
            "status": "verified" if not lane_problems else "failed",
            "open_rows": len(open_rows),
            "packets": len(packet_ids),
            "problems": lane_problems,
            # additive edge-level export for the unified semantic rollup —
            # decision content stays producer-declared, never verified
            "semantic": sx.make_export(lane_edges, lane_gaps),
        }
        problems.extend(lane_problems)

    report["coverage"] = {
        "open_rows_total": total_open,
        "packets_total": total_packets,
        "coverage_exact": total_open == total_packets and not problems,
    }
    report["limitations"] = [
        "not_established: semantic verification of the referenced validation artifacts is not re-performed here — it is covered, for lanes where it exists, by the independent reqlinked-validation recheck lane; this lane verifies digest binding and structural honesty only",
        "not_established: no human decision exists or is implied — the packets are preparation for a decision that has not happened",
        "packet markdown files are vendored for inspection but only the machine-readable packets are verified",
    ]
    report["semantic"] = sx.merge_row_exports(
        {lane: entry.get("semantic") for lane, entry in report["lanes"].items()}
    )
    if not problems:
        report["overall"] = "verified"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()
    report = recheck()
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered)
    else:
        print(rendered, end="")
    if report["overall"] != "verified":
        print("decision-packets recheck FAILED", file=sys.stderr)
        return 1
    print("decision-packets recheck clean", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
