#!/usr/bin/env python3
"""Independent consumer re-check of decision-application evidence chains
(consumer-pilot#100; generalized data-driven slice).

The easter3 R2 artifacts (mumei-demo#567 merged surface, schema family
``mumei-demo.*``) are vendored byte-for-byte under
``evidence/decision-application-easter3-r2/`` at the producer revisions recorded
in ``PINNED_SOURCE.json``. Lane identity, row targeting, artifact names, schema
versions, and the expected before/after transition are NOT hard-coded: they come
from the ``lane_descriptor`` object embedded in the bundle pin
(``mumei-audit-consumer-pilot.decision-application-lane-descriptor/v0``), so a
future lane (e.g. payment_ledger P1) is pinned by data, not by editing this
harness. Missing, malformed, or unsupported-version descriptors fail closed. This harness treats them as
untrusted bytes and independently verifies, fail-closed, without importing or
executing any producer code:

- vendored bytes match the sha256 pins (integrity boundary)
- strict JSON with no duplicate keys in every vendored artifact
- the external-event record is internally consistent: URL shape, actor present,
  body digest recomputed, the body itself parses as a decision command of the
  pinned schema targeting this lane/row with a canonical decision
- retrieval-recorded evidence is classified as producer-declared acquisition
  evidence only — never proof that GitHub, the API, or the human produced the
  content; the report keeps this chain-binding basis explicit and separate from
  fixture-capped evidence
- actor policy binding: the policy digest in the application artifact matches
  the vendored policy bytes and the event actor is in the authorized set
- the application artifact's event-record digest matches the vendored event bytes
- the consumed packet targets the same lane/row in ``pending_human_decision``
- the before/after requirements diff touches exactly the R2 status transition
  the application claims — hidden cross-row effects fail closed; the before
  bytes are independently vendored from the pre-decision base revision, never
  from producer text inside the application artifact
- the post-decision lane requirements bytes are byte-identical to the
  application after-state — the application landed verbatim
- R2 is formalized in the post-decision requirements and the traceability
  mirror agrees, with approval never upgraded beyond unreviewed
- the digest cascade across traceability / reqlinked validation / refinement
  candidates / readiness report / evidence pack recomputes exactly: every
  content-identity edge in the pack matches the vendored bytes, and the
  readiness input digests match the vendored bytes
- revalidation spec identity: the application's spec sha256 matches the
  vendored contract bytes pinned in the pack
- no approval/correctness/adequacy/semantic-equivalence upgrade vocabulary in
  machine status surfaces; decision remains a business/domain decision record

What this establishes: internal consistency and digest integrity of the
producer-published evidence chain under independent consumer re-computation.
What it never establishes: that the external event actually happened as
recorded (retrieval-recorded evidence is producer-declared acquisition
evidence), approval, correctness, adequacy, business suitability, or semantic
equivalence of anything.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_containment
import narrow_domain_independent as ndi
import recheck_migration_trust_report as mtr
import reformulate_independent as rfi

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "decision-application-easter3-r2"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.decision-application-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.decision-application-pin/v0"
DESCRIPTOR_SCHEMA = "mumei-audit-consumer-pilot.decision-application-lane-descriptor/v0"
DESCRIPTOR_REQUIRED_KEYS = {
    "lane", "requirement_id", "traceability_requirement_id", "expected_transition",
    "before_open_rows", "after_open_rows", "artifact_names", "schemas",
}
ARTIFACT_NAME_KEYS = {
    "event", "application", "packet", "policy", "requirements", "requirements_before",
    "requirements_after", "traceability", "pack", "readiness", "contract",
}
SCHEMA_KEYS = {"event", "command", "application", "packet", "policy", "pack"}
EVENT_SCHEMA = "mumei-demo.external-decision-event/v0"
COMMAND_SCHEMA = "mumei-demo.human-decision-command/v0"
APPLICATION_SCHEMA = "mumei-demo.human-decision-application/v0"
PACKET_SCHEMA = "mumei-demo.human-decision-packet/v0"
POLICY_SCHEMA = "mumei-demo.decision-actor-policy/v0"
PACK_SCHEMA = "mumei-demo.easter3-evidence-pack/v0"

CANONICAL_DECISIONS = {"accept", "reject", "narrow_domain", "defer", "reformulate"}

# upgrade-claim vocabulary that must never appear in machine status surfaces —
# a decision record is business/domain only
PROHIBITED_UPGRADE_TOKENS = (
    "correctness", "correct", "adequacy", "adequate", "approved",
    "semantic_equivalence", "semantically_equivalent", "production_ready",
)
# boundary/negated contexts where these tokens legitimately appear — the scan
# only flags tokens in value positions of machine status keys
STATUS_KEYS = {"status", "state", "decision", "outcome", "verdict", "readiness", "classification"}


def contained_producer_relpath(value) -> str | None:
    """Return a validated POSIX relative producer path, or None when unsafe.

    Canonical implementation lives in ``evidence_containment`` (F2/F3
    migration): producer-controlled pin entries feed a reconstruction write
    inside a temporary directory, and a ``startswith`` filter alone does not
    stop traversal — ``scenarios/../../evil`` passes it and escapes the root.
    """
    return evidence_containment.strict_relpath_prefixed(value, ("scenarios/", "scripts/"))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strict_json_loads(blob: bytes) -> tuple[object, str | None]:
    """Strict JSON parse rejecting duplicate keys — duplicates are ambiguous
    evidence and fail closed."""

    def no_dupes(pairs):
        keys = [k for k, _ in pairs]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate key")
        return dict(pairs)

    try:
        return json.loads(blob.decode("utf-8"), object_pairs_hook=no_dupes), None
    except (ValueError, UnicodeDecodeError) as exc:
        return None, f"strict JSON parse failed (malformed or duplicate keys): {exc}"


def _walk_key_values(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield path + (key,), value
            yield from _walk_key_values(value, path + (key,))
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _walk_key_values(item, path + (str(index),))


def scan_status_surfaces(artifact: object, label: str, problems: list) -> None:
    """Machine status surfaces never carry upgrade vocabulary — a positive
    correctness/adequacy/approval claim in a status-shaped value is laundering.
    Negated and boundary uses (`unreviewed`, `not_established`, readiness
    vocabulary) are legitimate and exactly why only positive claim tokens
    flag."""
    for path, value in _walk_key_values(artifact):
        if not isinstance(value, str):
            continue
        key = path[-1] if path else ""
        if key not in STATUS_KEYS:
            continue
        low = value.lower().replace("-", "_").replace(" ", "_")
        for token in PROHIBITED_UPGRADE_TOKENS:
            # negated/boundary forms are honest labeling, never upgrades
            if token in low and not any(neg in low for neg in ("unreviewed", "not_established", "never", "no_", "not_", "none")):
                # readiness vocabulary that is explicitly packaging-scoped is legitimate
                if low in ("ready_for_human_review", "unreviewed", "validated", "applied_to_copy", "formalized", "needs_review", "measured", "success"):
                    continue
                problems.append(f"{label}: status surface {'.'.join(path)} carries upgrade-shaped value {value!r} — laundering fails closed")


def recheck(bundle: Path | None = None) -> tuple[dict, int]:
    """Run the independent re-check against a bundle directory (default: the
    committed vendored bundle). Returns (report, exit_code) — exit 0 only when
    the outcome is verified."""
    bundle = bundle or BUNDLE
    problems: list[str] = []
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            problems.append(f"{name}: {detail}")

    if not bundle.is_dir():
        return {
            "schema": REPORT_SCHEMA,
            "outcome": "missing_evidence",
            "detail": "evidence bundle absent — absence is never success",
        }, 2

    contamination: list[str] = []
    if evidence_containment.bundle_entry_gate(bundle, "bundle", contamination):
        # a contaminated bundle is never read further — not even the pinlist:
        # detection means no-read, never read-and-judge-invalid
        return {
            "schema": REPORT_SCHEMA,
            "outcome": "not_established",
            "detail": "bundle contamination — vendored evidence is never read: " + "; ".join(contamination[:5]),
        }, 2
    pinlist_problems = evidence_containment.pinlist_read_closure(bundle)
    if pinlist_problems:
        return {
            "schema": REPORT_SCHEMA,
            "outcome": "not_established",
            "detail": "PINNED_SOURCE.json unreadable fail-closed: " + "; ".join(pinlist_problems),
        }, 2
    pin_bytes = (bundle / "PINNED_SOURCE.json").read_bytes() if (bundle / "PINNED_SOURCE.json").exists() else None
    if pin_bytes is None:
        return {"schema": REPORT_SCHEMA, "outcome": "missing_evidence", "detail": "PINNED_SOURCE.json absent"}, 2
    pin, pin_err = strict_json_loads(pin_bytes)
    if pin_err or not isinstance(pin, dict) or pin.get("schema") != PIN_SCHEMA:
        return {"schema": REPORT_SCHEMA, "outcome": "not_established", "detail": f"pin file invalid: {pin_err or 'schema drift'}"}, 1

    # --- lane descriptor: data-driven lane identity, fail closed ---------------
    desc = pin.get("lane_descriptor")
    desc_problems = []
    if not isinstance(desc, dict):
        desc_problems.append("lane descriptor absent or not an object")
    else:
        if desc.get("schema") != DESCRIPTOR_SCHEMA:
            desc_problems.append(f"lane descriptor schema {desc.get('schema')!r} unsupported — exact {DESCRIPTOR_SCHEMA} required, drift fails closed")
        missing = sorted(DESCRIPTOR_REQUIRED_KEYS - set(desc))
        if missing:
            desc_problems.append(f"lane descriptor missing keys: {missing}")
        else:
            if not isinstance(desc.get("lane"), str) or not desc["lane"].strip():
                desc_problems.append("descriptor lane missing or empty")
            if not isinstance(desc.get("requirement_id"), str) or not desc["requirement_id"].strip():
                desc_problems.append("descriptor requirement_id missing or empty")
            transition = desc.get("expected_transition")
            if not isinstance(transition, dict) or not all(isinstance(transition.get(k), str) for k in ("before_status", "after_status")):
                desc_problems.append("descriptor expected_transition malformed")
            if not isinstance(desc.get("before_open_rows"), list) or not isinstance(desc.get("after_open_rows"), list):
                desc_problems.append("descriptor open-row surfaces malformed")
            names = desc.get("artifact_names")
            if not isinstance(names, dict) or sorted(ARTIFACT_NAME_KEYS - set(names)) or not all(isinstance(v, str) for v in names.values()):
                desc_problems.append("descriptor artifact_names incomplete or malformed")
            schemas = desc.get("schemas")
            if not isinstance(schemas, dict) or sorted(SCHEMA_KEYS - set(schemas)) or not all(isinstance(v, str) for v in schemas.values()):
                desc_problems.append("descriptor schemas incomplete or malformed")
            if "expected_event" in desc:
                expected = desc.get("expected_event")
                if not isinstance(expected, dict) or not all(isinstance(expected.get(k), str) and expected.get(k) for k in ("url", "body_sha256", "actor")):
                    desc_problems.append("descriptor expected_event malformed — omission is allowed for legacy lanes, malformed pinning is not")
            if "accept_transformation_variant" in desc and desc.get("accept_transformation_variant") not in {"decision_field_and_scope_boundary", "business_decision_only"}:
                desc_problems.append("descriptor accept_transformation_variant unknown or malformed — fail closed")
    if desc_problems:
        return {
            "schema": REPORT_SCHEMA,
            "outcome": "not_established",
            "detail": "lane descriptor invalid — " + "; ".join(desc_problems),
            "descriptor_problems": desc_problems,
        }, 1

    LANE = desc["lane"]
    ROW = desc["requirement_id"]
    TRACE_ROW = desc["traceability_requirement_id"]
    BEFORE_STATUS = desc["expected_transition"]["before_status"]
    AFTER_STATUS = desc["expected_transition"]["after_status"]
    BEFORE_OPEN = desc["before_open_rows"]
    AFTER_OPEN = desc["after_open_rows"]
    NAMES = desc["artifact_names"]
    SCHEMAS = desc["schemas"]

    # --- pin integrity: vendored bytes match their pins --------------------
    blobs: dict[str, bytes] = {}
    pin_ok = True
    for entry in pin["files"]:
        path = bundle / entry["vendored"]
        entry_read = evidence_containment.pin_read_problems(bundle, entry["vendored"])
        if entry_read:
            pin_ok = False
            problems.extend(f"pin integrity: {rp}" for rp in entry_read)
            continue
        if not path.exists():
            pin_ok = False
            problems.append(f"pin integrity: vendored file missing: {entry['vendored']}")
            continue
        blob = path.read_bytes()
        blobs[entry["vendored"]] = blob
        if sha256(blob) != entry["sha256"]:
            pin_ok = False
            problems.append(f"pin integrity: digest mismatch on {entry['vendored']} — vendored bytes tampered or stale")
    check("pin_integrity", pin_ok, "all vendored bytes match PINNED_SOURCE.json sha256 pins")
    if not pin_ok:
        return {"schema": REPORT_SCHEMA, "outcome": "failed", "checks": checks, "problems": problems}, 1

    # --- strict JSON everywhere ---------------------------------------------
    parsed: dict[str, object] = {}
    strict_ok = True
    for name, blob in blobs.items():
        if not name.endswith(".json"):
            continue
        obj, err = strict_json_loads(blob)
        if err:
            strict_ok = False
            problems.append(f"strict JSON: {name}: {err}")
        else:
            parsed[name] = obj
    check("strict_json_no_duplicate_keys", strict_ok, "every vendored JSON artifact parses strictly with no duplicate keys")

    def artifact(name):
        return parsed.get(name)

    # --- event record internal consistency ----------------------------------
    event = artifact(NAMES["event"])
    ev_ok = isinstance(event, dict) and event.get("schema") == SCHEMAS["event"]
    check("event_schema", ev_ok, "event record schema exact v0 — stale or migrated schema rejected")
    if ev_ok:
        prov = event.get("record_provenance") or {}
        check(
            "event_retrieval_recorded_classification",
            prov.get("kind") == "retrieval-recorded",
            "event is retrieval-recorded — producer-declared acquisition evidence, never external truth",
        )
        ev = event.get("event") or {}
        url = ev.get("url") or ""
        url_ok = bool(re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/issues/\d+#issuecomment-\d+", url))
        check("event_url_shape", url_ok, "provenance URL shape is a well-formed github issue-comment URL" if url_ok else f"malformed provenance URL: {url!r}")
        body = ev.get("body")
        digest_ok = isinstance(body, str) and sha256(body.encode("utf-8")) == ev.get("body_sha256")
        check("event_body_digest", digest_ok, "body sha256 recomputed from vendored text matches the record" if digest_ok else "body digest mismatch — edited body fails closed")
        actor = ev.get("actor")
        check("event_actor_present", isinstance(actor, str) and bool(actor.strip()), "event actor present")
        command = None
        if isinstance(body, str):
            command, _cmd_err = strict_json_loads(body.encode("utf-8"))
            cmd_ok = (
                isinstance(command, dict)
                and command.get("schema") == SCHEMAS["command"]
                and command.get("lane") == LANE
                and command.get("requirement_id") == ROW
                and command.get("decision") in CANONICAL_DECISIONS
            )
            check(
                "event_command_binding",
                cmd_ok,
                f"body parses strict as pinned decision command targeting lane {LANE} row {ROW} with canonical decision",
            )
        expected_event = desc.get("expected_event")
        if isinstance(expected_event, dict):
            exact_ok = (
                ev.get("url") == expected_event.get("url")
                and ev.get("body_sha256") == expected_event.get("body_sha256")
                and ev.get("actor") == expected_event.get("actor")
            )
            check(
                "target_event_exact_binding",
                exact_ok,
                "event URL, body sha256, and actor exactly match the consumer-pinned target event — a different well-formed event never substitutes",
            )
        retr = event.get("retrieval") or {}
        check(
            "retrieval_metadata_acquisition_only",
            isinstance(retr.get("response_sha256"), str) and isinstance(retr.get("retrieved_at"), str),
            "retrieval metadata present — evidence of acquisition process only, never of external truth",
        )
    else:
        command = None
        actor = None

    narrow_active = isinstance(command, dict) and command.get("decision") == "narrow_domain"
    reformulate_active = isinstance(command, dict) and command.get("decision") == "reformulate"
    canonical_accept_active = (
        isinstance(command, dict)
        and command.get("decision") == "accept"
        and isinstance(desc.get("expected_event"), dict)
    )
    narrow_indeterminate = False
    reformulate_indeterminate = False

    def spec_pairs() -> list[dict]:
        """Normalize descriptor spec surfaces to [{spec_file, before, after}].
        Explicit spec_pairs win; spec_before/spec_after artifact roles are the
        single-file sugar. Missing surfaces yield an empty list."""
        pairs = desc.get("spec_pairs")
        if isinstance(pairs, list) and pairs and all(isinstance(p, dict) for p in pairs):
            return pairs
        sb, sa = NAMES.get("spec_before"), NAMES.get("spec_after")
        if sb and sa:
            return [{"spec_file": sa, "before": sb, "after": sa}]
        return []

    if canonical_accept_active:
        command_shape_problems = []
        if not isinstance(command, dict):
            command_shape_problems.append("accept command is not an object")
        else:
            if set(command) != ndi.COMMAND_V0_KEYS:
                command_shape_problems.append(f"accept command keys must be exactly {sorted(ndi.COMMAND_V0_KEYS)} — extra/missing keys fail closed")
            if command.get("affected_rows") != []:
                command_shape_problems.append("accept canonical transformation supports exactly zero declared affected cross-rows")
            if not isinstance(command.get("rationale"), str) or not command.get("rationale").strip():
                command_shape_problems.append("accept command rationale missing or empty")
        check(
            "accept_v0_command_shape",
            not command_shape_problems,
            "v0 accept command exact key/shape surface verified — no hidden command fields or declared cross-row effects" if not command_shape_problems else "; ".join(command_shape_problems),
        )

    # --- application artifact -------------------------------------------------
    app = artifact(NAMES["application"])
    app_ok = isinstance(app, dict) and app.get("schema") == SCHEMAS["application"]
    check("application_schema", app_ok, "application artifact schema exact v0")
    if app_ok:
        check("application_lane_row", app.get("lane") == LANE and app.get("row") == ROW, f"application targets lane {LANE} row {ROW}")
        check("application_decision_is_record", app.get("decision") in CANONICAL_DECISIONS, "decision value is canonical alternative — a business/domain record")
        identities = app.get("input_identities") or {}
        ev_digest_ok = identities.get("event_record_sha256") == sha256(blobs[NAMES["event"]])
        check(
            "application_event_digest_binding",
            ev_digest_ok,
            "application event-record digest recomputed from vendored bytes matches" if ev_digest_ok else "event-record digest mismatch — swapped event evidence fails closed",
        )
        policy = artifact(NAMES["policy"])
        pol_ok = isinstance(policy, dict) and policy.get("schema") == SCHEMAS["policy"]
        check("policy_schema", pol_ok, "actor policy schema exact v0")
        if pol_ok:
            pol_digest_ok = identities.get("actor_policy_sha256") == sha256(blobs[NAMES["policy"]])
            check("application_policy_digest_binding", pol_digest_ok, "actor policy digest binding recomputed")
            actor_ok = actor in (policy.get("authorized_actors") or [])
            check("actor_authorized", actor_ok, f"event actor {actor!r} is in the authorized policy set" if actor_ok else f"actor {actor!r} NOT in authorized set — forged or unauthorized actor fails closed")
        reval = app.get("revalidation") or {}
        spec_digest = sha256(blobs[NAMES["contract"]])
        if narrow_active:
            after_bytes = blobs.get(NAMES.get("spec_after", ""), b"")
            before_bytes = blobs.get(NAMES.get("spec_before", ""), b"")
            spec_ok = (
                reval.get("spec_sha256") == sha256(after_bytes)
                and reval.get("spec_unchanged") == (before_bytes == after_bytes)
                and bool(after_bytes)
            )
            check(
                "revalidation_spec_identity",
                spec_ok,
                "revalidation spec sha256 recomputes to the vendored after-spec bytes and spec_unchanged matches the before/after byte comparison — finite verifier output never correctness evidence",
            )
        elif reformulate_active:
            pairs = spec_pairs()
            reval_problems = []
            if len(pairs) == 1:
                after_b = blobs.get(pairs[0]["after"], b"")
                before_b = blobs.get(pairs[0]["before"], b"")
                if reval.get("spec_sha256") != sha256(after_b) or not after_b:
                    reval_problems.append("single-file top-level spec_sha256 does not recompute to the vendored after-spec bytes")
                if reval.get("spec_unchanged") != (before_b == after_b):
                    reval_problems.append("spec_unchanged diverges from the before/after byte comparison")
            elif len(pairs) > 1:
                per_file = reval.get("per_file")
                if not isinstance(per_file, list) or not per_file:
                    reval_problems.append("multi-file reformulation must carry per_file digest bindings — aggregated fabrication never accepted")
                else:
                    pf_by_name = {f.get("spec_file"): f for f in per_file if isinstance(f, dict)}
                    for pair in pairs:
                        entry = pf_by_name.get(pair["spec_file"])
                        after_b = blobs.get(pair["after"], b"")
                        if entry is None:
                            reval_problems.append(f"per_file entry missing for edited spec {pair['spec_file']}")
                        elif entry.get("spec_sha256") != sha256(after_b) or not after_b:
                            reval_problems.append(f"per_file spec_sha256 for {pair['spec_file']} does not recompute to the vendored after bytes")
            check(
                "revalidation_spec_identity",
                not reval_problems,
                "revalidation digest bindings recompute to vendored after-spec bytes (single-file top-level / multi-file per_file) — finite verifier output never correctness evidence" if not reval_problems else "; ".join(reval_problems),
            )
        else:
            spec_ok = reval.get("spec_sha256") == spec_digest and reval.get("spec_unchanged") is True
            check(
                "revalidation_spec_identity",
                spec_ok,
                "revalidation spec sha256 recomputes to the vendored contract bytes — spec unchanged claim digest-verified, finite verifier output never correctness evidence",
            )
        if narrow_active or canonical_accept_active:
            per_file = reval.get("per_file")
            expected_spec_digest = sha256(after_bytes) if narrow_active else spec_digest
            contract_entries = [entry for entry in pin["files"] if entry.get("vendored") == NAMES["contract"]]
            expected_spec_file = Path(contract_entries[0].get("producer_path", "")).name if contract_entries else ""
            if isinstance(desc.get("expected_event"), dict):
                per_file_ok = isinstance(per_file, list) and len(per_file) == 1 and all(
                    isinstance(item, dict)
                    and item.get("verifier_status") == "success"
                    and item.get("spec_sha256") == expected_spec_digest
                    and item.get("spec_file") == expected_spec_file
                    for item in per_file
                )
            else:
                per_file_ok = per_file is None or (
                    isinstance(per_file, list) and all(isinstance(item, dict) and item.get("verifier_status") == "success" for item in per_file)
                )
            measured_ok = reval.get("status") == "measured" and reval.get("verifier_status") == "success" and per_file_ok
            check(
                "revalidation_measured_success",
                measured_ok,
                "decision formalization evidence requires measured revalidation with verifier success — absence is never success",
            )
        diff = app.get("readiness_diff") or {}
        rc = diff.get("row_status_change") or {}
        diff_ok = (
            diff.get("before_open_rows") == BEFORE_OPEN
            and diff.get("after_open_rows") == AFTER_OPEN
            and rc.get("row") == ROW
            and rc.get("before") == BEFORE_STATUS
            and rc.get("after") == AFTER_STATUS
        )
        check("readiness_diff_shape", diff_ok, f"readiness diff claims exactly the {ROW} {BEFORE_STATUS}→{AFTER_STATUS} transition")
        check("no_declared_cross_row_effects", app.get("cross_row_effects") == [], "no declared cross-row effects")

    # --- independent before/after cross-row verification ----------------------
    before = artifact(NAMES["requirements_before"])
    after = artifact(NAMES["requirements_after"])
    lane_req = artifact(NAMES["requirements"])
    if all(isinstance(x, dict) for x in (before, after, lane_req)):
        # byte-identity: the lane file IS the after-state — application landed verbatim
        landed = blobs[NAMES["requirements"]] == blobs[NAMES["requirements_after"]]
        check("application_landed_verbatim", landed, "post-decision lane requirements byte-identical to application after-state")
        brows = {r.get("id"): r for r in before.get("requirements") or [] if isinstance(r, dict)}
        arows = {r.get("id"): r for r in after.get("requirements") or [] if isinstance(r, dict)}
        if canonical_accept_active:
            # Accept decisions have a canonical byte-level transformation, not
            # merely a producer-declared field list: exactly the target row's
            # status/decision/business_decision fields and the scoped document
            # evidence_boundary may change. Reconstructing the after bytes from
            # the before bytes proves every other byte — including every other
            # row, every undeclared target-row field, and every other top-level
            # document field — invariant.
            before_rows_list = [r for r in before.get("requirements") or [] if isinstance(r, dict)]
            target_rows = [r for r in before_rows_list if r.get("id") == ROW]
            event_url = (event.get("event") or {}).get("url") if isinstance(event, dict) else None
            decision_text = (
                f"human decision accept per {event_url} — business/domain decision record only; "
                "never correctness, adequacy, approval, or semantic-equivalence evidence"
            )
            business_text = "DECIDED — human decision accept recorded; business/domain decision record only, adequacy never established"
            boundary_before_fragment = "no recorded human decision exists"
            boundary_after_fragment = "no recorded human decision exists for the rows still recorded open/pending"
            variant = desc.get("accept_transformation_variant")
            variant_ok = variant in {"decision_field_and_scope_boundary", "business_decision_only"}
            check(
                "accept_transformation_variant",
                variant_ok,
                "consumer-pinned accept transformation variant is explicit and exactly recognized — unknown variants fail closed",
            )
            include_decision_change = variant == "decision_field_and_scope_boundary"
            scope_boundary_change = variant == "decision_field_and_scope_boundary"
            wording_problems = []
            if len(target_rows) != 1:
                wording_problems.append(f"target row {ROW} occurs {len(target_rows)} times in before requirements — canonical transformation ambiguous")
                target_row = None
            else:
                target_row = target_rows[0]
            before_boundary = before.get("evidence_boundary")
            if not isinstance(before_boundary, str):
                wording_problems.append("before evidence_boundary missing or not a string")
                after_boundary = None
            elif scope_boundary_change:
                if before_boundary.count(boundary_before_fragment) != 1:
                    wording_problems.append("before evidence_boundary does not contain exactly one canonical unscoped human-decision fragment")
                    after_boundary = None
                else:
                    after_boundary = before_boundary.replace(boundary_before_fragment, boundary_after_fragment, 1)
            else:
                after_boundary = before_boundary
            if variant == "business_decision_only" and isinstance(target_row, dict) and "decision" in target_row:
                wording_problems.append("before target row unexpectedly carries decision field under business_decision_only variant")
            after_rows = [r for r in after.get("requirements") or [] if isinstance(r, dict) and r.get("id") == ROW]
            after_target = after_rows[0] if len(after_rows) == 1 else None
            if not isinstance(event_url, str) or not event_url:
                wording_problems.append("event URL absent — canonical decision wording cannot be derived")
            if after_target is None:
                wording_problems.append(f"target row {ROW} does not occur exactly once in after requirements")
            else:
                if include_decision_change:
                    if after_target.get("decision") != decision_text:
                        wording_problems.append("target row decision is not the exact canonical accept decision record wording")
                elif "decision" in after_target:
                    wording_problems.append("target row decision field was added or present under business_decision_only variant — forbidden")
                if after_target.get("business_decision") != business_text:
                    wording_problems.append("target row business_decision is not the exact canonical DECIDED wording")
                if after_target.get("status") != AFTER_STATUS:
                    wording_problems.append(f"target row status is not {AFTER_STATUS}")
            if after.get("evidence_boundary") != after_boundary:
                wording_problems.append("document evidence_boundary is not exactly the canonical scoped-boundary transformation")
            check(
                "accept_canonical_wording",
                not wording_problems,
                "decision/business_decision/evidence_boundary match the consumer-derived canonical accept transformation exactly" if not wording_problems else "; ".join(wording_problems),
            )

            declaration_problems = []
            canonical_reason = "pre-decision OPEN/pending content would contradict the decided status — canonical honest rewording, never approval/adequacy vocabulary"
            if isinstance(target_row, dict) and isinstance(after_boundary, str):
                expected_row_changes = [
                    {"row": ROW, "field": "status", "before": BEFORE_STATUS, "after": AFTER_STATUS, "reason": "decision transition"},
                ]
                if include_decision_change:
                    expected_row_changes.append({"row": ROW, "field": "decision", "before": target_row.get("decision"), "after": decision_text, "reason": canonical_reason})
                expected_row_changes.append({"row": ROW, "field": "business_decision", "before": target_row.get("business_decision"), "after": business_text, "reason": canonical_reason})
                expected_document_changes = [
                    {
                        "field": "evidence_boundary",
                        "before": boundary_before_fragment,
                        "after": boundary_after_fragment,
                        "reason": "post-decision the unscoped claim is overbroad — scoped to remaining open rows",
                    }
                ] if scope_boundary_change else []
                if app.get("row_field_changes") != expected_row_changes:
                    declaration_problems.append("application row_field_changes do not exactly equal the consumer-derived canonical row transformation")
                if app.get("document_field_changes") != expected_document_changes:
                    declaration_problems.append("application document_field_changes do not exactly equal the consumer-derived canonical document transformation")
            else:
                declaration_problems.append("canonical declarations cannot be derived because the target row or boundary is malformed")
            check(
                "accept_declared_change_surfaces",
                not declaration_problems,
                "declared row/document field changes exactly match independent canonical reconstruction — declarations are checked, never trusted" if not declaration_problems else "; ".join(declaration_problems),
            )

            byte_problems = []
            reconstructed = None
            if isinstance(target_row, dict) and isinstance(after_boundary, str) and isinstance(event_url, str):
                expected_row = copy.deepcopy(target_row)
                expected_row["status"] = AFTER_STATUS
                if include_decision_change:
                    expected_row["decision"] = decision_text
                expected_row["business_decision"] = business_text
                before_text = blobs[NAMES["requirements_before"]].decode("utf-8")
                row_before_text = json.dumps(target_row, ensure_ascii=False)
                row_after_text = json.dumps(expected_row, ensure_ascii=False)
                boundary_before_text = json.dumps(before_boundary, ensure_ascii=False)
                boundary_after_text = json.dumps(after_boundary, ensure_ascii=False)
                if before_text.count(row_before_text) != 1:
                    byte_problems.append("canonical target-row byte surface does not occur exactly once in before requirements")
                if scope_boundary_change and before_text.count(boundary_before_text) != 1:
                    byte_problems.append("canonical evidence_boundary byte surface does not occur exactly once in before requirements")
                if not byte_problems:
                    reconstructed = before_text
                    if scope_boundary_change:
                        reconstructed = reconstructed.replace(boundary_before_text, boundary_after_text, 1)
                    reconstructed = reconstructed.replace(row_before_text, row_after_text, 1)
                    if reconstructed.encode("utf-8") != blobs[NAMES["requirements_after"]]:
                        byte_problems.append(
                            "canonical byte reconstruction does not equal requirements.after — hidden non-target row, undeclared target-row, or top-level document edit fails closed"
                        )
            else:
                byte_problems.append("canonical byte reconstruction impossible because required canonical surfaces are malformed")
            check(
                "accept_canonical_byte_reconstruction",
                not byte_problems,
                "before requirements plus exactly the canonical accept byte substitutions reconstruct requirements.after byte-for-byte — all other rows and top-level document bytes invariant" if not byte_problems else "; ".join(byte_problems),
            )
            anchor_name = NAMES.get("sequential_before_anchor")
            if anchor_name in blobs:
                chain_problems = []
                if blobs[NAMES["requirements_before"]] != blobs[anchor_name]:
                    chain_problems.append("before requirements bytes do not equal the pinned previous-application after bytes — sequential chain broken")
                if reconstructed is not None and reconstructed.encode("utf-8") == blobs[NAMES["requirements_after"]]:
                    reversed_text = blobs[NAMES["requirements_after"]].decode("utf-8").replace(row_after_text, row_before_text, 1)
                    if reversed_text.encode("utf-8") != blobs[anchor_name]:
                        chain_problems.append("reversing the canonical target-row transformation does not reconstruct the pinned previous-application after bytes")
                else:
                    chain_problems.append("sequential reversal cannot be checked because canonical byte reconstruction failed")
                check(
                    "accept_sequential_chain_reversal",
                    not chain_problems,
                    "before state equals the pinned previous-application after bytes, and reversing this application reconstructs that state byte-for-byte" if not chain_problems else "; ".join(chain_problems),
                )
        else:
            hidden = []
            if set(brows) != set(arows):
                hidden.append(f"row set changed: {sorted(set(brows) ^ set(arows))}")
            for rid in sorted(set(brows) & set(arows)):
                b, a = dict(brows[rid]), dict(arows[rid])
                bs, as_ = b.pop("status", None), a.pop("status", None)
                if b != a:
                    hidden.append(f"row {rid}: non-status content changed")
                if rid == ROW:
                    if not (bs == BEFORE_STATUS and as_ == AFTER_STATUS):
                        hidden.append(f"row {ROW}: status transition {bs}→{as_} is not the claimed {BEFORE_STATUS}→{AFTER_STATUS}")
                elif bs != as_:
                    hidden.append(f"row {rid}: status changed {bs}→{as_} — hidden cross-row effect")
            check(
                "independent_cross_row_diff",
                not hidden,
                f"independent before/after diff touches exactly {ROW} status — no hidden cross-row effects" if not hidden else "; ".join(hidden),
            )
        r2 = arows.get(ROW) or {}
        check("r2_formalized_in_requirements", r2.get("status") == AFTER_STATUS, f"{ROW} status {AFTER_STATUS} in post-decision requirements")
    else:
        problems.append("requirements artifacts missing or malformed — cross-row verification impossible")

    # --- traceability mirror ----------------------------------------------------
    trace = artifact(NAMES["traceability"])
    if isinstance(trace, dict):
        rows = [r for r in trace.get("requirements") or [] if isinstance(r, dict) and r.get("requirement_id") == TRACE_ROW]
        if rows:
            mirror = rows[0]
            m_ok = mirror.get("status") == AFTER_STATUS
            check("traceability_mirror_formalized", m_ok, f"traceability mirror {TRACE_ROW} {AFTER_STATUS}")
            approval = mirror.get("approval") or {}
            check(
                "approval_never_upgraded",
                approval.get("state") == "unreviewed",
                "approval mirror stays unreviewed — the decision record never upgrades to approval",
            )
        else:
            problems.append(f"traceability mirror: {TRACE_ROW} row absent")
    else:
        problems.append("traceability artifact malformed")

    # --- accept-lane canonical traceability/validation divergence ---------------
    if canonical_accept_active and isinstance(trace, dict):
        before_trace = artifact(NAMES.get("traceability_before_decision"))
        if isinstance(before_trace, dict):
            expected_trace = copy.deepcopy(before_trace)
            provenance = expected_trace.setdefault("provenance", {})
            if isinstance(provenance, dict):
                provenance["requirements_sha256"] = sha256(blobs[NAMES["requirements"]])
            expected_rows = [r for r in expected_trace.get("requirements") or [] if isinstance(r, dict) and r.get("requirement_id") == TRACE_ROW]
            if expected_rows:
                expected_rows[0]["status"] = AFTER_STATUS
            trace_exact_ok = expected_trace == trace
            check(
                "accept_traceability_divergence_exact",
                trace_exact_ok,
                f"traceability content divergence is exactly {TRACE_ROW} status plus requirements digest re-pin — no hidden linked-clause or metadata edit",
            )
        before_validation = artifact(NAMES.get("validation_before_decision"))
        live_validation = artifact(NAMES.get("validation_reqlinked"))
        if isinstance(before_validation, dict) and isinstance(live_validation, dict):
            expected_validation = copy.deepcopy(before_validation)
            validation_rows = [r for r in expected_validation.get("requirements") or [] if isinstance(r, dict) and r.get("requirement_id") == TRACE_ROW]
            if validation_rows:
                validation_rows[0]["traceability_status"] = AFTER_STATUS
            inputs = ((expected_validation.get("validation_provenance") or {}).get("inputs") or {})
            trace_input = inputs.get("traceability")
            if isinstance(trace_input, dict):
                trace_input["sha256"] = sha256(blobs[NAMES["traceability"]])
            validation_exact_ok = expected_validation == live_validation
            check(
                "accept_reqlinked_validation_divergence_exact",
                validation_exact_ok,
                f"reqlinked validation content divergence is exactly {TRACE_ROW} traceability status plus traceability digest re-pin — no hidden validation or metadata edit",
            )

    # --- digest cascade: pack + readiness ---------------------------------------
    pack = artifact(NAMES["pack"])
    if isinstance(pack, dict) and pack.get("schema") == SCHEMAS["pack"]:
        vendored_by_producer_path = {}
        for entry in pin["files"]:
            if "revision" not in entry:  # before-state is a different revision — not pack-covered
                vendored_by_producer_path[entry["producer_path"]] = entry["vendored"]
        cascade_failures = []
        for art in pack.get("artifacts") or []:
            path = art.get("path")
            vendored = vendored_by_producer_path.get(path)
            if vendored is None:
                cascade_failures.append(f"pack artifact {art.get('id')}: producer path not vendored — cascade incomplete")
                continue
            if art.get("edge_class") == "content_identity" and sha256(blobs[vendored]) != art.get("sha256"):
                cascade_failures.append(f"pack artifact {art.get('id')}: content-identity digest mismatch")
        check(
            "pack_content_identity_cascade",
            not cascade_failures,
            "every content-identity edge in the evidence pack recomputes to the vendored bytes" if not cascade_failures else "; ".join(cascade_failures),
        )
        req_entry = next((a for a in pack.get("artifacts") or [] if a.get("id") == "requirements_artifact"), {})
        check(
            "pack_requirements_pin",
            req_entry.get("sha256") == sha256(blobs[NAMES["requirements"]]),
            "pack requirements pin matches the post-decision requirements bytes",
        )
    else:
        problems.append("evidence pack malformed or schema drift")

    readiness = artifact(NAMES["readiness"])
    if isinstance(readiness, dict):
        inputs = readiness.get("inputs") or {}
        input_failures = []
        for key, ref in inputs.items():
            if not isinstance(ref, dict) or not ref.get("resolved"):
                input_failures.append(f"readiness input {key}: unresolved")
                continue
            vendored = None
            for entry in pin["files"]:
                if entry["producer_path"] == ref.get("path") and "revision" not in entry:
                    vendored = entry["vendored"]
            if vendored is None:
                input_failures.append(f"readiness input {key}: path not vendored")
            elif sha256(blobs[vendored]) != ref.get("sha256"):
                input_failures.append(f"readiness input {key}: digest mismatch")
        check(
            "readiness_input_digest_cascade",
            not input_failures,
            "readiness report input digests recompute to vendored bytes" if not input_failures else "; ".join(input_failures),
        )
        check(
            "readiness_packaging_only",
            readiness.get("readiness") == "ready_for_human_review",
            "readiness is packaging readiness only — never approval or correctness",
        )
    else:
        problems.append("readiness report malformed")

    # --- consumed packet consistency ---------------------------------------------
    packet = artifact(NAMES["packet"])
    if isinstance(packet, dict) and packet.get("schema") == SCHEMAS["packet"]:
        pkt_ok = (
            packet.get("lane") == LANE
            and packet.get("requirement_id") == ROW
            and packet.get("state") == "pending_human_decision"
        )
        check(
            "consumed_packet_targeting",
            pkt_ok,
            f"consumed packet targeted lane {LANE} row {ROW} in pending_human_decision — the exact pre-decision open row",
        )
        reference_roles = {
            "validation_evidence": "validation_before_decision",
            "requirement_artifact": "requirements_before",
            "traceability_artifact": "traceability_before_decision",
            "source_scenario_documentation": "readme_before_decision" if NAMES.get("readme_before_decision") in blobs else "readme",
            "scenario_definition": "scenario_before_decision" if NAMES.get("scenario_before_decision") in blobs else "scenario",
        }
        if all(NAMES.get(role) in blobs for role in reference_roles.values()):
            reference_failures = []
            refs = packet.get("digest_bound_references")
            ref_labels = [r.get("label") for r in refs if isinstance(r, dict)] if isinstance(refs, list) else []
            if (
                not isinstance(refs, list)
                or len(refs) != len(reference_roles)
                or len(ref_labels) != len(refs)
                or set(ref_labels) != set(reference_roles)
            ):
                reference_failures.append("digest_bound_references do not exactly cover the canonical acquisition/evidence references")
            else:
                for ref in refs:
                    role = reference_roles.get(ref.get("label"))
                    vendored = NAMES.get(role)
                    entries = [entry for entry in pin["files"] if entry.get("vendored") == vendored]
                    expected_path = entries[0].get("producer_path") if entries else None
                    if (
                        ref.get("present") is not True
                        or ref.get("path") != expected_path
                        or ref.get("sha256") != sha256(blobs[vendored])
                    ):
                        reference_failures.append(f"packet reference {ref.get('label')}: digest/path/presence mismatch")
            check(
                "packet_digest_reference_binding",
                not reference_failures,
                "consumed packet digest-bound references recompute exactly against independently vendored pre-decision bytes" if not reference_failures else "; ".join(reference_failures),
            )
        tree_name = NAMES.get("producer_tree")
        retired_paths = desc.get("retired_producer_paths")
        if tree_name in blobs and isinstance(retired_paths, list):
            tree_lines = blobs[tree_name].decode("utf-8", errors="replace").splitlines()
            still_present = [path for path in retired_paths if path in tree_lines]
            vendored_retired = [
                entry["producer_path"]
                for entry in pin["files"]
                if entry.get("producer_path") in retired_paths and entry.get("vendored") != NAMES["packet"]
            ]
            retirement_ok = not still_present and not vendored_retired
            detail = "consumed packet paths are absent from the independently vendored merge-tree listing — acquisition-derived absence evidence, never external authenticity proof"
            if still_present or vendored_retired:
                detail = f"consumed packet is not retired in the merge tree or bundle: present={still_present}, vendored={vendored_retired}"
            check("consumed_packet_retirement", retirement_ok, detail)
        else:
            check(
                "packet_retirement_note",
                True,
                "packet bytes vendored as consumed/retired — re-application fails closed producer-side; consumer verifies targeting only, retirement enforcement is producer machinery (noted, not verified)",
            )
    else:
        problems.append("consumed packet malformed or schema drift")

    # --- frozen post-epoch traceability and consumer trust cascade ----------------
    frozen_name = NAMES.get("frozen_traceability")
    before_trace_name = NAMES.get("traceability_before_decision")
    if frozen_name in blobs and before_trace_name in blobs:
        frozen_pin_ok = blobs[frozen_name] == blobs[before_trace_name]
        check(
            "frozen_traceability_pre_decision_pin",
            frozen_pin_ok,
            "frozen post-epoch traceability bytes are byte-identical to the independently vendored pre-decision traceability — encoding/key drift fails closed",
        )
        frozen = artifact(frozen_name)
        if isinstance(trace, dict) and isinstance(frozen, dict):
            adjusted = copy.deepcopy(trace)
            adjusted_rows = [r for r in adjusted.get("requirements") or [] if isinstance(r, dict) and r.get("requirement_id") == TRACE_ROW]
            if adjusted_rows:
                adjusted_rows[0]["status"] = BEFORE_STATUS
            provenance = adjusted.setdefault("provenance", {})
            if isinstance(provenance, dict):
                provenance["requirements_sha256"] = sha256(blobs[NAMES["requirements_before"]])
            divergence_ok = adjusted == frozen
            check(
                "frozen_traceability_divergence_exact",
                divergence_ok,
                f"frozen→live traceability divergence is exactly {TRACE_ROW} status plus requirements digest re-pin — no hidden linked-clause or metadata edit",
            )

    trust_roles = (
        "traceability_before_decision",
        "validation_before_decision",
        "readme",
        "scenario",
        "producer_tree",
    )
    trust_ready = isinstance(command, dict) and command.get("decision") in {"accept", "narrow_domain"} and all(NAMES.get(role) in blobs for role in trust_roles)
    if trust_ready:
        traversal_violations = []
        with tempfile.TemporaryDirectory() as tmp:
            trust_root = Path(tmp)
            # Phase 1 — validation only: nothing is written until every
            # reconstructable entry is proven safe, so a violation in a later
            # entry can never leave partial writes inside the root.
            pending: list[tuple[str, str]] = []
            seen: set[str] = set()
            for entry in pin["files"]:
                producer_path = entry.get("producer_path", "")
                if "revision" in entry or entry.get("vendored") == NAMES.get("spec_after"):
                    continue
                if not producer_path.startswith(("scenarios/", "scripts/")):
                    continue
                safe_rel = contained_producer_relpath(producer_path)
                if safe_rel is None or safe_rel in seen:
                    traversal_violations.append(producer_path)
                    continue
                seen.add(safe_rel)
                pending.append((safe_rel, entry["vendored"]))
            # File-vs-directory prefix conflicts are order-dependent crashes
            # (writing `scenarios/a` then `mkdir` for `scenarios/a/b` raises
            # FileExistsError); reject any pair where one path is a proper
            # ancestor directory of another before any write happens.
            for safe_rel, _vendored in pending:
                parts = safe_rel.split("/")
                for depth in range(1, len(parts)):
                    ancestor = "/".join(parts[:depth])
                    if ancestor in seen:
                        traversal_violations.append(safe_rel)
                        break
            if not traversal_violations:
                for safe_rel, vendored in pending:
                    # Belt and braces: even after component validation, the
                    # canonical safe-write re-confirms containment, refuses
                    # overwrite/symlink targets, and writes atomically.
                    write_error = evidence_containment.safe_write_bytes(trust_root, safe_rel, blobs[vendored])
                    if write_error is not None:
                        traversal_violations.append(safe_rel)
                        break
            if traversal_violations:
                trust = {"digest_edges_failed": [], "taxonomy_problems": []}
            else:
                trust = mtr.rederive_lane_report(trust_root / "scenarios", LANE)
        trust_failures = list(trust.get("digest_edges_failed") or []) + list(trust.get("taxonomy_problems") or [])
        check(
            "trust_report_reconstruction_containment",
            not traversal_violations,
            "producer paths in the pinned reconstruction set are strict contained POSIX relpaths — no traversal, duplication or pre-existing-path overwrite"
            if not traversal_violations
            else "unsafe producer_path entries rejected fail-closed: " + "; ".join(sorted(set(traversal_violations))[:5]),
        )
        check(
            "trust_report_digest_cascade",
            not trust_failures,
            "consumer-rederived migration trust-report digest cascade has no failed digest edge or unclassified artifact — report-only semantic classes never upgrade evidence" if not trust_failures else "; ".join(map(str, trust_failures)),
        )

    # --- laundering scan -----------------------------------------------------------
    before_count = len(problems)
    for name in (NAMES["application"], NAMES["event"], NAMES["readiness"], NAMES["traceability"], NAMES["requirements"]):
        obj = artifact(name)
        if obj is not None:
            scan_status_surfaces(obj, name, problems)
    check("no_upgrade_laundering", len(problems) == before_count, "no approval/correctness/adequacy upgrade vocabulary in machine status surfaces")

    # --- narrow_domain independent recomputation (v1 command lanes) -------------
    if isinstance(command, dict) and command.get("decision") == "narrow_domain":
        v1_problems = ndi.validate_v1_command_shape(command)
        schema_ok = command.get("schema") == ndi.COMMAND_V1_SCHEMA and command.get("schema") == SCHEMAS["command"]
        if v1_problems or not schema_ok:
            v1_detail = "; ".join(v1_problems + ([] if schema_ok else ["command schema diverges from descriptor-pinned version"]))
        else:
            v1_detail = "v1 command is exactly v0 keys + domain_restriction carrying narrow_domain"
        check("narrow_v1_command_shape", not v1_problems and schema_ok, v1_detail)
        restriction = command.get("domain_restriction")
        shape_problems = ndi.validate_domain_restriction(restriction)
        check(
            "narrow_restriction_shape",
            not shape_problems,
            "domain_restriction exact shape valid — atom/clause_type/parameter/added_constraint, requires-only, parameter token consistent" if not shape_problems else "; ".join(shape_problems),
        )
        spec_before_name = NAMES.get("spec_before")
        spec_after_name = NAMES.get("spec_after")
        if not spec_before_name or not spec_after_name or spec_before_name not in blobs or spec_after_name not in blobs:
            check(
                "narrow_spec_evidence_present",
                False,
                "narrow_domain command but spec_before/spec_after artifact roles absent from descriptor or bundle — narrowing can never be verified without both byte surfaces, fail closed",
            )
        elif not shape_problems:
            before_text = blobs[spec_before_name].decode("utf-8", errors="replace")
            recomp = ndi.recompute_narrowing(before_text, atom=restriction["atom"], added_constraint=restriction["added_constraint"])
            after_bytes = blobs[spec_after_name]
            if recomp["status"] == "not_established":
                # consumer cannot recompute — if the application claims a narrowing
                # mode, that contradiction fails closed; otherwise not established
                app_edit = (app.get("spec_edit") or {}) if isinstance(app, dict) else {}
                claimed_mode = app_edit.get("mode")
                if claimed_mode in ("strengthened", "confirmatory"):
                    check(
                        "narrow_independent_recomputation",
                        False,
                        f"application claims spec_edit mode {claimed_mode!r} but the atom/clause is not unambiguously locatable in the vendored before bytes — contradiction fails closed: {'; '.join(recomp['problems'])}",
                    )
                else:
                    checks.append({
                        "check": "narrow_independent_recomputation",
                        "ok": False,
                        "detail": f"independent recomputation impossible — {'; '.join(recomp['problems'])}; verdict not established",
                    })
                    narrow_indeterminate = True
            else:
                expected_after = recomp["spec_text"].encode("utf-8")
                bytes_ok = expected_after == after_bytes
                check(
                    "narrow_independent_recomputation",
                    bytes_ok,
                    f"vendored after-spec bytes are exactly the independent recomputation ({recomp['status']}) — everything outside the target requires clause byte-invariant by construction" if bytes_ok else "vendored after-spec bytes diverge from the independent mechanical recomputation — tampered or misapplied narrowing fails closed",
                )
                app_edit = (app.get("spec_edit") or {}) if isinstance(app, dict) else {}
                claimed_mode = app_edit.get("mode")
                mode_ok = claimed_mode == recomp["status"]
                check(
                    "narrow_mode_agreement",
                    mode_ok,
                    f"application spec_edit mode {claimed_mode!r} matches independent recomputation" if mode_ok else f"application spec_edit mode {claimed_mode!r} contradicts independent recomputation {recomp['status']!r} — failed",
                )
                atom_ok = app_edit.get("atom") == restriction["atom"]
                check(
                    "narrow_atom_agreement",
                    atom_ok,
                    "application spec_edit atom matches the command restriction atom" if atom_ok else "application spec_edit atom diverges from the command restriction — cross-artifact contradiction fails closed",
                )
    # --- reformulate independent recomputation (v2 command lanes) ----------------
    if isinstance(command, dict) and command.get("decision") == "reformulate":
        v2_problems = rfi.validate_v2_command_shape(command)
        v2_schema_ok = command.get("schema") == rfi.COMMAND_V2_SCHEMA and command.get("schema") == SCHEMAS["command"]
        if v2_problems or not v2_schema_ok:
            v2_detail = "; ".join(v2_problems + ([] if v2_schema_ok else ["command schema diverges from descriptor-pinned version"]))
        else:
            v2_detail = "v2 command is exactly v0 keys + revised_clauses carrying reformulate"
        check("reformulate_v2_command_shape", not v2_problems and v2_schema_ok, v2_detail)
        revised = command.get("revised_clauses")
        shape_problems = rfi.validate_revised_clauses(revised)
        check(
            "reformulate_revised_clauses_shape",
            not shape_problems,
            "revised_clauses exact shape valid — requires/ensures only, no duplicates, no structural corruption" if not shape_problems else "; ".join(shape_problems),
        )
        pairs = spec_pairs()
        if not pairs:
            check(
                "reformulate_spec_evidence_present",
                False,
                "reformulate command but spec pair surfaces absent from descriptor or bundle — replacement can never be verified without before/after bytes, fail closed",
            )
        elif not shape_problems:
            missing_bytes = [p for p in pairs if p.get("before") not in blobs or p.get("after") not in blobs]
            if missing_bytes:
                check(
                    "reformulate_spec_evidence_present",
                    False,
                    f"spec pair byte surfaces missing from bundle: {[p.get('spec_file') for p in missing_bytes]} — fail closed",
                )
            else:
                before_texts = {p["spec_file"]: blobs[p["before"]].decode("utf-8", errors="replace") for p in pairs}
                # group replacements by unambiguous file ownership
                by_file: dict[str, list] = {}
                ownership_problems = []
                for item in revised:
                    atom = item["atom"]
                    owners = [sf for sf, text in before_texts.items() if f"atom {atom}(" in text]
                    if len(owners) != 1:
                        ownership_problems.append(f"atom {atom!r} locatable in {len(owners)} before files — never guessed")
                    else:
                        by_file.setdefault(owners[0], []).append(item)
                if ownership_problems:
                    app_edit = (app.get("spec_edit") or {}) if isinstance(app, dict) else {}
                    if app_edit.get("mode") == "reformulated":
                        check(
                            "reformulate_independent_recomputation",
                            False,
                            f"application claims reformulated but targets are not unambiguously locatable in vendored before bytes — contradiction fails closed: {'; '.join(ownership_problems)}",
                        )
                    else:
                        checks.append({
                            "check": "reformulate_independent_recomputation",
                            "ok": False,
                            "detail": f"independent recomputation impossible — {'; '.join(ownership_problems)}; verdict not established",
                        })
                        reformulate_indeterminate = True
                else:
                    all_recomputed_diffs: list[dict] = []
                    file_failures = []
                    byte_problems = []
                    for spec_file, items in by_file.items():
                        pair = next(p for p in pairs if p["spec_file"] == spec_file)
                        recomp = rfi.recompute_reformulation(before_texts[spec_file], items)
                        if recomp["status"] != "reformulated":
                            file_failures.extend(recomp.get("problems", []))
                            continue
                        for d in recomp["clause_diffs"]:
                            d = dict(d, spec_file=spec_file)
                            all_recomputed_diffs.append(d)
                        expected_after = recomp["spec_text"].encode("utf-8")
                        if expected_after != blobs[pair["after"]]:
                            byte_problems.append(f"{spec_file}: vendored after bytes diverge from independent recomputation — tampered or misapplied replacement fails closed")
                    untouched_problems = []
                    for p in pairs:
                        sf = p["spec_file"]
                        if sf in by_file:
                            continue
                        if blobs[p["before"]] != blobs[p["after"]]:
                            untouched_problems.append(f"{sf}: spec_pairs file carries no replacement targets but before/after bytes differ — hidden non-target edit fails closed")
                    check(
                        "reformulate_untouched_files_invariant",
                        not untouched_problems,
                        "spec_pairs files without replacement targets are byte-identical before/after — nothing outside the disclosed reformulation changed" if not untouched_problems else "; ".join(untouched_problems),
                    )
                    if file_failures:
                        app_edit = (app.get("spec_edit") or {}) if isinstance(app, dict) else {}
                        if app_edit.get("mode") == "reformulated":
                            check(
                                "reformulate_independent_recomputation",
                                False,
                                f"application claims reformulated but recomputation impossible — contradiction fails closed: {'; '.join(file_failures)}",
                            )
                        else:
                            checks.append({
                                "check": "reformulate_independent_recomputation",
                                "ok": False,
                                "detail": f"independent recomputation impossible — {'; '.join(file_failures)}; verdict not established",
                            })
                            reformulate_indeterminate = True
                    else:
                        check(
                            "reformulate_independent_recomputation",
                            not byte_problems,
                            "vendored after-spec bytes are exactly the independent recomputation — everything outside replaced clause regions byte-invariant by construction" if not byte_problems else "; ".join(byte_problems),
                        )
                        if not byte_problems:
                            app_edit = (app.get("spec_edit") or {}) if isinstance(app, dict) else {}
                            mode_ok = app_edit.get("mode") == "reformulated"
                            check(
                                "reformulate_mode_agreement",
                                mode_ok,
                                "application spec_edit mode reformulated matches independent recomputation" if mode_ok else f"application spec_edit mode {app_edit.get('mode')!r} contradicts independent recomputation — failed",
                            )
                            disclosure_problems = rfi.disclosures_match_exactly(app_edit.get("clause_diffs"), all_recomputed_diffs)
                            check(
                                "reformulate_disclosure_exactness",
                                not disclosure_problems,
                                "clause_diffs disclosure exact and complete — before/after values match vendored bytes, no omissions or extras" if not disclosure_problems else "; ".join(disclosure_problems),
                            )
                            edited_files = sorted(by_file)
                            claimed_files = app_edit.get("spec_files")
                            claimed_sorted = sorted(claimed_files) if isinstance(claimed_files, list) else None
                            files_ok = claimed_sorted == edited_files
                            check(
                                "reformulate_spec_files_agreement",
                                files_ok,
                                "application spec_edit spec_files exactly matches the independently recomputed edited file set" if files_ok else f"application spec_edit spec_files {claimed_files!r} diverges from the independently recomputed edited file set {edited_files!r} — omission or extra file claim is a cross-artifact contradiction, failed",
                            )

    # --- outcome -------------------------------------------------------------------
    indeterminate = narrow_indeterminate or reformulate_indeterminate
    if not problems and not indeterminate:
        outcome = "verified"
    elif not problems and indeterminate:
        outcome = "not_established"
    else:
        outcome = "failed"
    report = {
        "schema": REPORT_SCHEMA,
        "outcome": outcome,
        "lane": LANE,
        "row": ROW,
        "producer_revision": pin["producer_revision"],
        "producer_revision_note": pin.get("producer_revision_note"),
        "packet_binding_source": "digest-bound vendored bytes — recomputed independently; never producer text",
        "chain_binding_basis": (
            "retrieval-recorded evidence is producer-declared acquisition evidence only — internal and digest "
            "consistency verified; whether GitHub, the API, or the human actually produced the content is "
            "not established without live external retrieval or stronger transparency evidence"
        ),
        "fixture_cap_distinction": "this lane examines a retrieval-recorded chain pinned at a public PR head — distinct from fixture-capped rehearsal evidence, but equally not external-truth evidence",
        "checks": checks,
        "problems": problems,
        "boundary": (
            "independent consumer re-check establishes internal consistency and digest integrity of the "
            "producer-published evidence chain only — never approval, correctness, adequacy, business "
            "suitability, detection, or semantic equivalence; the decision remains a business/domain "
            "decision record"
        ),
    }
    return report, (0 if outcome == "verified" else 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report, code = recheck()
    blob = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(blob)
    else:
        print(blob, end="")
    return code


if __name__ == "__main__":
    sys.exit(main())
