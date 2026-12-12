#!/usr/bin/env python3
"""Independent consumer re-check of pack-integrated decision packet edges (#93).

mumei-demo#546/#547 integrated open-row human decision packets into each
real-migration lane's evidence pack as digest-pinned ``decision_packet_<rowid>``
edges. This lane re-checks that integrated evidence-pack surface from untrusted
vendored bytes — never importing or executing producer code:

- open rows are independently re-derived from vendored ``requirements.json`` and
  the edge coverage must be exact-once: one edge per open row, no stale or
  closed-row edges, no duplicates;
- packet sha256 is independently recomputed and compared to the edge digest;
- edge classification must stay honest: content identity, exactly
  ``review_preparation``, the exact pinned ``not_evidence_for`` negation list,
  and no approval-shaped vocabulary in the classification surface;
- packet bytes are re-validated as review preparation only — pending state,
  canonical alternatives, no decision-shaped machine key anywhere in the object
  tree (token-inclusion scan shared consumer-side with the decision-packets
  lane), never fabricated decision content;
- the circular-digest resolution is validated one-way: packets must never
  digest-pin ``evidence/pack.json`` while the pack pins the packets;
- absence of evidence is ``not_established``/missing, never zero, never success.

What this lane never establishes: approval, adequacy, correctness, resolution,
requirement-status evidence, semantic equivalence, or any human decision — the
packets are preparation for decisions that have not happened.
"""

from __future__ import annotations

import argparse
import json
import sys
import sys as _sxsys2
from pathlib import Path

_sxsys2.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_containment
import semantic_export as sx

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recheck_decision_packets as rdp

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "decision-packets"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.pack-decision-edges-recheck/v0"
PACKET_SCHEMA = "mumei-demo.human-decision-packet/v0"
OPEN_STATUSES = {"needs_review", "unformalized"}
EDGE_PREFIX = "decision_packet_"
REVIEW_PREPARATION_ROLE = "review_preparation"
NOT_EVIDENCE_FOR = ["approval", "adequacy", "correctness", "resolution", "requirement_status"]
CANONICAL_ALTERNATIVES = ["accept", "reject", "narrow_domain", "defer", "reformulate"]
APPROVAL_SHAPED_VOCABULARY = (
    "approved", "approval", "adequate", "adequacy", "correct", "correctness",
    "resolved", "resolution", "accepted", "rejected", "endorsed", "requirement_status_evidence",
)

LANES = ("real_migration_easter3", "real_migration_ymd2ord", "real_migration_payment_ledger")


def sha256(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def load_untrusted(path: Path, label: str, problems: list[str]):
    """Parse untrusted JSON bytes fail-closed: malformed input is a problem,
    never a traceback."""
    if not path.exists():
        problems.append(f"{label} missing: {path.name} — absence of evidence is never success")
        return None
    try:
        data = json.loads(path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        problems.append(f"{label} malformed JSON — untrusted bytes fail closed: {str(exc)[:80]}")
        return None
    if not isinstance(data, dict):
        problems.append(f"{label} is valid JSON but not an object — malformed evidence never fails open")
        return None
    return data


def validate_edge(edge: object, lane: str, problems: list[str]) -> None:
    eid = edge.get("id", "<noname>") if isinstance(edge, dict) else "<nonobject>"
    prefix = f"{lane}/{eid}"
    if not isinstance(edge, dict):
        problems.append(f"{lane}: packet edge is not an object — malformed edge never counts as coverage")
        return
    if edge.get("edge_class") != "content_identity":
        problems.append(f"{prefix}: edge_class must be exactly content_identity — a stronger class is status laundering")
    if edge.get("producer_classification") != "content_identity":
        problems.append(f"{prefix}: producer_classification must be exactly content_identity")
    if edge.get("evidence_role") != REVIEW_PREPARATION_ROLE:
        problems.append(f"{prefix}: evidence_role must be exactly review_preparation — anything stronger is approval laundering")
    if edge.get("not_evidence_for") != NOT_EVIDENCE_FOR:
        problems.append(f"{prefix}: not_evidence_for must be exactly the pinned negation list — a weakened negation is structural failure")
    surface = json.dumps({k: v for k, v in edge.items() if k in ("evidence_role", "edge_class", "producer_classification")}).lower()
    for word in APPROVAL_SHAPED_VOCABULARY:
        # 'resolution' is legitimately inside the negation list values; scan only
        # the positive classification keys, not the negation list
        if word in surface:
            problems.append(f"{prefix}: approval-shaped vocabulary {word!r} in edge classification surface")


def validate_packet_content(packet: object, lane: str, rid: str, problems: list[str]) -> None:
    prefix = f"{lane}/decision_packets/{rid}.json"
    if not isinstance(packet, dict):
        problems.append(f"{prefix}: packet is not an object")
        return
    if packet.get("schema") != PACKET_SCHEMA:
        problems.append(f"{prefix}: schema must be exactly {PACKET_SCHEMA}")
    if packet.get("requirement_id") != rid or not isinstance(packet.get("requirement_id"), str):
        problems.append(f"{prefix}: requirement_id must be exactly {rid!r} — a packet copied from another row/lane never counts as coverage for this edge")
    if packet.get("lane") != lane or not isinstance(packet.get("lane"), str):
        problems.append(f"{prefix}: lane must be exactly {lane!r} — cross-lane packet copies never count as coverage")
    if packet.get("state") != "pending_human_decision":
        problems.append(f"{prefix}: state must be exactly pending_human_decision — anything else is a fabricated decision")
    for where in rdp.approval_shaped_keys_anywhere(packet):
        problems.append(f"{prefix}: decision/approval-shaped key '{where}' present — a packet carrying decision content is fabricated approval, never review preparation")
    alts = packet.get("alternatives")
    if (
        not isinstance(alts, list)
        or len(alts) != len(CANONICAL_ALTERNATIVES)
        or any(not isinstance(a, dict) for a in alts)
        or [a.get("alternative") for a in alts] != CANONICAL_ALTERNATIVES
    ):
        problems.append(f"{prefix}: alternatives must be exactly the canonical five objects in order — extra or malformed items never pass")
    # circular-digest resolution is one-way: the pack pins packets, so a packet
    # digest-pinning the pack would be an unsatisfiable cycle — and its absence
    # here is structural, never incidental
    for ref in packet.get("digest_bound_references") or []:
        if isinstance(ref, dict) and "pack.json" in str(ref.get("path", "")):
            problems.append(f"{prefix}: packet digest-pins evidence/pack.json — circular digest reference, the integration must be one-way")


def recheck_lane(bundle: Path, lane: str) -> list[str]:
    problems: list[str] = []
    lane_dir = bundle / "scenarios" / lane

    reqs = load_untrusted(lane_dir / "requirements.json", f"{lane}/requirements.json", problems)
    open_rows: list[str] = []
    if reqs is not None:
        rows = reqs.get("requirements")
        if not isinstance(rows, list):
            problems.append(f"{lane}/requirements.json: requirements is not a list — malformed trusted input fails closed")
        else:
            open_rows = sorted(
                r["id"] for r in rows
                if isinstance(r, dict) and isinstance(r.get("id"), str) and r.get("status") in OPEN_STATUSES
            )

    pack = load_untrusted(lane_dir / "evidence" / "pack.json", f"{lane}/evidence/pack.json", problems)
    if pack is None:
        return problems
    artifacts = pack.get("artifacts")
    if not isinstance(artifacts, list):
        problems.append(f"{lane}/evidence/pack.json: artifacts is not a list")
        return problems

    packet_edges = [a for a in artifacts if isinstance(a, dict) and str(a.get("id", "")).startswith(EDGE_PREFIX)]
    non_object_edges = [a for a in artifacts if not isinstance(a, dict)]
    if non_object_edges:
        problems.append(f"{lane}/evidence/pack.json: {len(non_object_edges)} non-object artifact entries — malformed registration never counts")

    edge_rows = sorted(str(e["id"])[len(EDGE_PREFIX):] for e in packet_edges)
    ids = [str(e.get("id")) for e in packet_edges]
    for eid in set(ids):
        if ids.count(eid) != 1:
            problems.append(f"{lane}: duplicate packet edge {eid} — exactly-once coverage is mandatory")

    for rid in open_rows:
        if rid not in edge_rows:
            problems.append(f"{lane}: open row {rid} packet edge omitted from pack — omitted edge, evidence absence is never zero")
    for rid in edge_rows:
        if rid not in open_rows:
            problems.append(f"{lane}: packet edge {rid} covers a closed or absent row — fabricated closed-row inclusion or stale edge")

    for edge in packet_edges:
        validate_edge(edge, lane, problems)
        rid = str(edge.get("id", ""))[len(EDGE_PREFIX):]
        expected_path = f"scenarios/{lane}/decision_packets/{rid}.json"
        edge_path = edge.get("path")
        if edge_path != expected_path:
            problems.append(
                f"{lane}/decision_packet_{rid}: edge path must be exactly {expected_path} — "
                f"got {edge_path!r}; a wrong or traversal-prone path never counts as pinning the canonical packet file"
            )
        elif ".." in str(edge_path).split("/") or str(edge_path).startswith("/"):
            problems.append(f"{lane}/decision_packet_{rid}: edge path must be lane-relative without traversal")
        packet_path = lane_dir / "decision_packets" / f"{rid}.json"
        if not packet_path.exists():
            problems.append(f"{lane}: edge {edge.get('id')} points at missing packet file — pinned absence is not evidence")
            continue
        try:
            packet_bytes = packet_path.read_bytes()
        except OSError:
            problems.append(f"{lane}: packet {rid} unreadable")
            continue
        if sha256(packet_bytes) != edge.get("sha256"):
            problems.append(f"{lane}/decision_packet_{rid}: digest mismatch — edge does not pin the committed packet bytes")
        try:
            packet = json.loads(packet_bytes)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            problems.append(f"{lane}/decision_packets/{rid}.json: malformed JSON — untrusted bytes fail closed: {str(exc)[:80]}")
            continue
        validate_packet_content(packet, lane, rid, problems)
    return problems


def recheck(bundle: Path = BUNDLE) -> dict:
    report = {
        "schema": REPORT_SCHEMA,
        "overall": "not_established",
        "problems": [],
        "lanes": {},
        "boundary": (
            "this re-check establishes internal consistency and honest labeling of the pack-integrated "
            "decision packet edges only — never approval, adequacy, correctness, resolution, "
            "requirement-status evidence, semantic equivalence, or any human decision; evidence "
            "absence is not_established, never zero"
        ),
    }
    if evidence_containment.bundle_entry_gate(bundle, "bundle", report["problems"]):
        # a contaminated bundle is never read further — lane reads and
        # re-derivation are skipped entirely: detection means no-read
        return report
    pinlist_problems = evidence_containment.pinlist_read_closure(bundle)
    if pinlist_problems:
        report["problems"].extend(pinlist_problems)
        return report
    pin_path = bundle / "PINNED_SOURCE.json"
    if not pin_path.exists():
        report["problems"].append("PINNED_SOURCE.json missing — vendored evidence has no integrity record")
        return report
    try:
        pin = json.loads(pin_path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError):
        report["problems"].append("PINNED_SOURCE.json malformed")
        return report
    # shared consumer-internal fail-closed pin validator: exact schema, entry
    # shape, digest recomputation, stray unpinned file detection — the pin is
    # untrusted vendored bytes and never crashes the verifier
    report["problems"].extend(rdp.validate_pin_integrity(pin, bundle))

    pin_ok = not any("pin" in p.lower() or "unpinned" in p for p in report["problems"])
    for lane in LANES:
        lane_problems = recheck_lane(bundle, lane)
        lane_edges = [
            sx.digest_edge("pinned_bytes_digest_verification", pin_ok),
            sx.semantic_edge("edge_classification_validation", "finite_observation", not lane_problems),
            sx.semantic_edge("packet_content_validation", "finite_observation", not lane_problems),
        ]
        lane_gaps = [
            sx.gap("human_decision", "unsupported"),
            sx.gap("approval", "unsupported"),
            sx.gap("semantic_equality", "semantic_equality"),
        ]
        report["lanes"][lane] = {
            "status": "verified" if not lane_problems else "failed",
            "problems": lane_problems,
            # additive export: edge classification and packet shape validation
            # are finite structural observations — never a decision
            "semantic": sx.make_export(lane_edges, lane_gaps),
        }
        report["problems"].extend(lane_problems)

    report["semantic"] = sx.merge_row_exports(
        {lane: entry.get("semantic") for lane, entry in report["lanes"].items()}
    )
    if not report["problems"]:
        report["overall"] = "verified"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()
    result = recheck()
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered)
    else:
        print(rendered, end="")
    if result["overall"] != "verified":
        print("pack-decision-edges recheck FAILED", file=sys.stderr)
        return 1
    print("pack-decision-edges recheck clean", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
