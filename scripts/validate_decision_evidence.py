"""Independent consumer validation of migration human-decision evidence
(mumei-audit-consumer-pilot#100 — offline fixture-only slice).

Consumer-owned, never executing or importing producer scripts: every digest
is recomputed from vendored bytes, every shape check is re-implemented here.
The boundary this validator keeps, machine-enforced:

- fixture/test records NEVER read as real externally verified human
  authority — `record_provenance.kind` other than retrieval-recorded caps
  the outcome at fixture_only_validated, and even retrieval-recorded only
  evidences acquisition process, never that GitHub or the human actually
  produced the content;
- absence of a qualifying real decision is explicit not_established or
  missing_evidence — never success;
- laundering vocabulary (approval/correctness/adequacy/semantic-equivalence
  claims in decision-bearing content) fails closed;
- no live retrieval in this slice: vendored bytes only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "mumei-audit-consumer-pilot.decision-evidence-validation/v0"
EVENT_SCHEMA = "mumei-demo.external-decision-event/v0"
POLICY_SCHEMA = "mumei-demo.decision-actor-policy/v0"
PACKET_SCHEMA = "mumei-demo.human-decision-packet/v0"
COMMAND_SCHEMA = "mumei-demo.human-decision-command/v0"
DECISION_VOCABULARY = {"accept", "reject", "narrow_domain", "defer", "reformulate"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")

LAUNDERING_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bapproved\b", r"\bcorrectness\b", r"\bcorrect implementation\b",
        r"\badequate\b", r"\badequacy\b", r"\bsemantic equivalence\b",
        r"\bproduction.?ready\b", r"\bdefect.?free\b",
    )
]

URL_PATTERNS = (
    re.compile(r"^https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/issues/\d+#issuecomment-\d+$"),
    re.compile(r"^https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/pull/\d+#pullrequestreview-\d+$"),
)


def strict_loads(raw: bytes) -> tuple[object | None, str | None]:
    """Strict JSON: no duplicate keys, no trailing content — consumer-owned."""
    def no_dupes(pairs):
        seen = {}
        for key, value in pairs:
            if key in seen:
                raise ValueError(f"duplicate key {key!r}")
            seen[key] = value
        return seen
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, f"not utf-8: {exc}"
    try:
        return json.loads(text, object_pairs_hook=no_dupes), None
    except ValueError as exc:
        return None, f"malformed or ambiguous JSON: {exc}"


def validate_vendored(
    *,
    event_bytes: bytes | None,
    policy_bytes: bytes | None,
    packet_bytes: bytes | None,
    open_rows: set[str] | None = None,
    all_rows: set[str] | None = None,
) -> dict:
    problems: list[str] = []
    out: dict = {"schema": SCHEMA, "problems": problems}

    if event_bytes is None:
        out["status"] = "missing_evidence"
        out["reason"] = "no vendored external-event record — absence of evidence, never success"
        return out
    if policy_bytes is None or packet_bytes is None:
        out["status"] = "missing_evidence"
        out["reason"] = "actor policy or decision packet bytes missing — bindings cannot be recomputed, never success"
        return out

    event, err = strict_loads(event_bytes)
    if err:
        problems.append(f"event record: {err}")
        out["status"] = "failed"
        return out
    policy, err = strict_loads(policy_bytes)
    if err:
        problems.append(f"actor policy: {err}")
        out["status"] = "failed"
        return out
    packet, err = strict_loads(packet_bytes)
    if err:
        problems.append(f"decision packet: {err}")
        out["status"] = "failed"
        return out

    # schema shape
    if not isinstance(event, dict) or event.get("schema") != EVENT_SCHEMA:
        problems.append(f"event schema is not {EVENT_SCHEMA}")
    if not isinstance(policy, dict) or policy.get("schema") != POLICY_SCHEMA:
        problems.append(f"policy schema is not {POLICY_SCHEMA}")
    if not isinstance(packet, dict) or packet.get("schema") != PACKET_SCHEMA:
        problems.append(f"packet schema is not {PACKET_SCHEMA}")
    if problems:
        out["status"] = "failed"
        return out

    # fixture vs retrieval-recorded distinction — never laundered
    provenance = event.get("record_provenance") or {}
    prov_kind = provenance.get("kind")
    if prov_kind not in {"test-fixture", "retrieval-recorded"}:
        problems.append(f"record provenance kind {prov_kind!r} outside the closed vocabulary — unknown provenance never validates")

    # event shape: url, actor, body digest recomputed
    ev = event.get("event")
    if not isinstance(ev, dict):
        problems.append("event payload missing or not an object")
        out["status"] = "failed"
        return out
    url = ev.get("url", "")
    if not any(p.match(url) for p in URL_PATTERNS):
        problems.append("event url is not a canonical issue-comment or PR-review permalink")
    actor = ev.get("actor")
    if not isinstance(actor, str) or not actor:
        problems.append("event actorless — actorless events never carry decision authority")
    body = ev.get("body")
    declared = ev.get("body_sha256")
    if not isinstance(body, str) or not HEX64.fullmatch(declared or ""):
        problems.append("event body or body digest missing/malformed")
    elif hashlib.sha256(body.encode("utf-8")).hexdigest() != declared:
        problems.append("body digest mismatch — edited body or stripped provenance, fail closed")

    # actor policy binding — consumer recomputes against the pinned policy
    if isinstance(policy, dict):
        authorized = policy.get("authorized_actors")
        never_patterns = policy.get("never_authorized_patterns") or []
        if isinstance(actor, str) and isinstance(authorized, list):
            import fnmatch
            if any(fnmatch.fnmatchcase(actor, pat) for pat in never_patterns):
                problems.append(f"actor {actor!r} matches a never-authorized pattern — bot/agent actors never carry authority regardless of allowlist")
            elif actor not in authorized:
                problems.append(f"actor {actor!r} not in the authorized actor policy")

    # decision command inside body — strict, vocabulary-closed, targeted
    command = None
    if isinstance(body, str):
        command, cerr = strict_loads(body.encode("utf-8"))
        if cerr:
            problems.append(f"decision command body is not strict JSON: {cerr} — natural-language-only bodies carry no decision")
        elif not isinstance(command, dict) or command.get("schema") != COMMAND_SCHEMA:
            problems.append("decision command schema missing or wrong — no structured decision present")
    if isinstance(command, dict) and command.get("schema") == COMMAND_SCHEMA:
        if command.get("decision") not in DECISION_VOCABULARY:
            problems.append(f"decision value outside the closed vocabulary {sorted(DECISION_VOCABULARY)}")
        if command.get("lane") != packet.get("lane") or command.get("requirement_id") != packet.get("requirement_id"):
            problems.append("command lane/requirement does not match the packet targeting — wrong-row or wrong-lane decisions never apply")
        affected = command.get("affected_rows")
        if isinstance(affected, list) and all_rows is not None:
            for row in affected:
                if row not in all_rows:
                    problems.append(f"affected row {row!r} does not exist — hidden cross-row effects fail closed")
        rationale = command.get("rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            problems.append("decision rationale absent — a decision without recorded reasoning is not reviewable evidence")
        # laundering vocabulary scan over decision-bearing content
        scan_text = json.dumps(command)
        for pattern in LAUNDERING_PATTERNS:
            if pattern.search(scan_text):
                problems.append(f"laundering vocabulary {pattern.pattern!r} in decision content — decisions are never approval/correctness/adequacy/equivalence claims")
                break

    # packet binding — two honest sources, never laundered upward:
    # producer_embedded: event carries packet_binding — exact match required
    # consumer_derived: retrieval-recorded events from the live retrieval
    # machinery never embed binding (retrieval is retrieval-only); the
    # consumer independently derives the digest from vendored packet bytes —
    # the same machinery-derived-at-ingestion semantics the producer applies.
    # derivation is consumer-independent recomputation, never a producer claim.
    binding = event.get("packet_binding") or {}
    packet_sha = hashlib.sha256(packet_bytes).hexdigest()
    binding_source = None
    if binding:
        if binding.get("packet_sha256") != packet_sha:
            problems.append("packet binding digest does not match the vendored packet bytes — stale or wrong packet, fail closed")
        else:
            binding_source = "producer_embedded"
    elif prov_kind == "retrieval-recorded":
        # consumer-independent derivation — row/lane targeting, actor, body
        # digest, URL shape, laundering and packet state are all re-validated
        # above regardless of source
        binding_source = "consumer_derived"
    else:
        problems.append("packet binding absent on a non-retrieval record — fixture/test records must embed exact packet binding, fail closed")
    out["packet_binding_source"] = binding_source
    if packet.get("state") not in {"pending_human_decision", "decided"}:
        problems.append(f"packet state {packet.get('state')!r} unexpected — stale packet shapes fail closed")

    if problems:
        out["status"] = "failed"
        return out

    if prov_kind == "retrieval-recorded":
        out["status"] = "verified"
        out["verification_ceiling"] = (
            "internally and digest-wise consistent retrieval-recorded decision evidence — "
            "this establishes the vendored chain's internal consistency only. Retrieval metadata "
            "evidences the acquisition process, never that GitHub or the human actually produced "
            "the content; the decision itself is a business/domain decision record, never approval, "
            "correctness, adequacy, or semantic equivalence"
        )
    else:
        out["status"] = "fixture_only_validated"
        out["verification_ceiling"] = (
            "fixture/test record internally consistent — this is machinery evidence only, "
            "NEVER real externally verified human authority. No real migration row may close "
            "on fixture evidence"
        )
    out["digest_bindings_recomputed"] = {
        "event_record_sha256": hashlib.sha256(event_bytes).hexdigest(),
        "actor_policy_sha256": hashlib.sha256(policy_bytes).hexdigest(),
        "packet_sha256": packet_sha,
    }
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", type=Path)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    def read(p):
        if p is None:
            return None
        try:
            return p.read_bytes()
        except OSError:
            return None

    result = validate_vendored(
        event_bytes=read(args.event),
        policy_bytes=read(args.policy),
        packet_bytes=read(args.packet),
    )
    blob = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(blob + "\n")
    print(blob)
    return 0 if result["status"] in {"verified", "fixture_only_validated"} else 1


if __name__ == "__main__":
    sys.exit(main())
