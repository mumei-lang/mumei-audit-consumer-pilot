#!/usr/bin/env python3
"""Live consumer validation of the easter3/ymd2ord migration readiness packaging (consumer-pilot#95).

The deterministic readiness reports (mumei-demo#548/#551) are vendored
byte-for-byte under ``evidence/migration-readiness/`` at the producer commit
recorded in ``PINNED_SOURCE.json``. This harness re-validates them consumer-side —
never executing producer scripts, never importing producer code, no network:
artifacts are parsed as untrusted data only.

- byte-identical vendoring and PINNED_SOURCE integrity, fail-closed
- exact producer schema and readiness vocabulary; absence/malformed fail closed
- digest-bound inputs resolved against vendored bytes; the
  requirements→traceability→validation→refinement-candidates chain pins
  independently recomputed, never trusted
- requirement classification independently re-derived from the vendored
  requirements rows: every atomic requirement (assumed included) classified
  exactly once; open decisions, unformalized limitations and assumed premises
  visible exactly once, never hidden or duplicated
- mutation sensitivity independently recounted — separation-power observations
  only, insensitive controls carry caution, never correctness evidence
- finite host observations bounded; semantic equivalence stays not_established
- approval-shaped keys scanned recursively with camelCase/snake/separator
  normalization — anything approval-shaped fails closed on presence; the honest
  canonical unreviewed surfaces are preserved, never flagged
- pack cross-pin for the readiness artifact recomputed byte-exact
- ready_for_human_review is reviewer-ready packaging only — never approval,
  correctness, production/business adequacy, or semantic equivalence

What this establishes: internal consistency of the producer packaging only.
Nothing here is approval, correctness, production or business adequacy, or
host semantic equivalence — those remain unestablished by construction.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_containment
import readiness_decision_sources as decisions
import semantic_export as sx

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "migration-readiness"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.migration-readiness-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.migration-readiness-pin/v0"
PRODUCER_SCHEMA = "mumei-demo.migration-readiness/v0"

LANES = {
    "real_migration_easter3": {
        "validation": "spec_validation_current_reqlinked.json",
        "mutation_schema": "mumei-demo.easter3-mutation-controls/v0",
    },
    "real_migration_ymd2ord": {
        "validation": "spec_validation_after_epoch_refinement_reqlinked.json",
        "mutation_schema": "mumei-demo.ymd2ord-mutation-controls/v0",
    },
}

INPUT_SCHEMAS = {
    "requirements": "mumei-demo.requirement-traceability-slice/v0",
    "validation_reqlinked": "mumei-agent.spec-validation/v1",
    "refinement_candidates": "mumei-agent.spec-refinement-candidates/v1",
    "traceability": "mumei-agent.requirement-traceability/v1",
}

READINESS_VOCABULARY = {"ready_for_human_review", "not_ready", "not_established"}
VALID_CLASSIFICATIONS = {"formalized", "needs_review", "unformalized", "rejected", "assumed"}

# approval/decision-shaped key tokens — substring-in-segment after
# camelCase→snake lowercase separator normalization. mirroring the producer-side
# discipline: approvalState, humanApproval, approved_by never launder through
APPROVAL_SHAPED_TOKENS = (
    "approval", "approved", "accepted", "rejected", "decided", "adopted",
    "decision", "outcome", "verdict", "resolution", "signoff", "endorsed",
)
# canonical keys that legitimately carry a token segment inside these artifacts:
# approval_state / approval are the validated unreviewed surfaces themselves;
# open_business_decisions / domain_decisions / decision_question-name keys carry
# decision DOMAIN metadata — they encode no approval state. values inside
# decision text are never scanned (keys only).
SCAN_ALLOWLIST = {
    "approval", "approval_state", "domain_decisions", "decision_question",
}
# positionally canonical keys: legitimate ONLY inside the named structure —
# mutation controls and classification counts share vocabulary with approval
# tokens by design, so the position is what makes them honest. a bare `rejected`
# or `accepted` key anywhere else still fails closed.
# values are exact parent paths — substring matching would let a universal
# prefix like "report" allow the key anywhere in the tree. canonical positions
# only; the same key anywhere else fails closed.
SCAN_POSITIONAL_ALLOWLIST = {
    "accepted_control_caution": ("report.mutation_evidence",),
    "accepted_control_ids": ("report.mutation_evidence",),
    "inconsistent_control_ids": ("report.mutation_evidence",),
    "rejected": ("report.traceability_coverage.coverage_by_status",),
    "open_business_decisions": ("report",),
    "decision_classification_coverage": ("report",),
    "unformalized_modeling_limitations": ("report",),
    "assumed_modeling_premises": ("report",),
    "spec_refinement_open_decisions": ("report.evidence_separation",),
    "open_decision_count": ("report.evidence_separation.spec_refinement_open_decisions",),
}
# decision-text keys live directly on visibility rows — parent path is the
# row itself, e.g. report.open_business_decisions[0]
_ROW_POSITION_PATTERN = re.compile(
    r"^report\.(open_business_decisions|unformalized_modeling_limitations|assumed_modeling_premises)\[\d+\]$"
)

NEVER_ESTABLISHED = [
    "approval",
    "correctness",
    "production_adequacy",
    "business_adequacy",
    "semantic_equivalence",
    "traceability_coverage_as_approval",
    "mutation_acceptance_as_correctness",
]


def _is_hex40(value) -> bool:
    return isinstance(value, str) and len(value) == 40 and all(c in "0123456789abcdef" for c in value)


def _is_hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _is_stable_relative_path(value) -> bool:
    # canonical lexical closure first — traversal, backslash, drive, tilde,
    # dot/empty components and non-normalized carriers are all rejected there
    if evidence_containment.strict_relpath(value) is None:
        return False
    # lane-specific defense-in-depth blocklist, deliberately NOT absorbed into
    # the canonical helper (parent policy decision): these first components are
    # never legitimate vendored-evidence roots in this lane even when lexically
    # valid relpaths, and weakening them is out of scope
    return value.split("/")[0] not in {"tmp", "var", "run", "home", "Users"}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def key_segments(key: str) -> list[str]:
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).lower()
    return [s for s in re.split(r"[^a-z0-9]+", snake) if s]


def scan_approval_keys(node: object, path: str, problems: list[str]) -> None:
    """Recursive normalized key scan over the report bytes: any non-allowlisted
    key whose segments contain an approval-shaped token fails closed on presence
    alone. Canonical approval_state surfaces must carry exactly 'unreviewed';
    approval objects must carry state 'unreviewed'; malformed approval surfaces
    (non-object or stateless) fail closed as shape confusion."""
    if isinstance(node, dict):
        for key, value in node.items():
            if not isinstance(key, str):
                scan_approval_keys(value, path, problems)
                continue
            where = f"{path}.{key}" if path else key
            if key == "approval_state":
                if value != "unreviewed":
                    problems.append(f"approval_state at {where} is {value!r} — only exactly 'unreviewed' is honest without a recorded human review event")
            elif key == "approval":
                if isinstance(value, dict):
                    state = value.get("state")
                    # canonical approval objects are honest exactly when state is
                    # 'unreviewed' — a missing/null/non-string state is a malformed
                    # approval surface, and shape confusion never launders content
                    if state != "unreviewed":
                        problems.append(f"approval.state at {where} is {state!r} — only exactly 'unreviewed' is honest; missing, null, or approval-shaped states never survive consumer re-check")
                elif isinstance(value, str):
                    low = value.lower()
                    negated = low.startswith("none") or "unreviewed" in low
                    # a negation diluted by approval-shaped wording is laundering:
                    # "none — approved for production" still asserts an approval
                    smuggled = any(w in low for w in ("approved", "accepted", "adopted", "endorsed", "signoff", "sign-off", "verdict"))
                    if not negated or smuggled:
                        problems.append(f"approval at {where} is not the pinned honest-absence vocabulary — negations diluted with approval wording never pass")
                else:
                    # a canonical approval key carrying a list, number, boolean or
                    # null is a malformed approval surface — shape confusion never
                    # launders content, fail closed
                    problems.append(f"approval at {where} is a malformed approval surface ({type(value).__name__}) — only an unreviewed-state object or the honest-absence string is well-formed")
            elif key not in SCAN_ALLOWLIST:
                canonical_positions = SCAN_POSITIONAL_ALLOWLIST.get(key) or ()
                in_position = path in canonical_positions
                if not in_position and key in ("business_decision", "decision"):
                    in_position = bool(_ROW_POSITION_PATTERN.match(path))
                if not in_position:
                    segments = key_segments(key)
                    # separator-stripped compact form too: sign_off/signOff both
                    # compact to signoff — hiding the token across a separator
                    # boundary never launders it. over-matching fails closed,
                    # which is the safe direction for an evidence scan
                    compact = key.lower().replace("_", "").replace("-", "").replace(" ", "")
                    if (any(token in seg for seg in segments for token in APPROVAL_SHAPED_TOKENS)
                            or any(token in compact for token in APPROVAL_SHAPED_TOKENS)):
                        problems.append(f"approval/decision-shaped key {key!r} at {where} — casing, nesting, separators or affixes never launder approval content into readiness packaging")
            scan_approval_keys(value, where, problems)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            scan_approval_keys(item, f"{path}[{index}]", problems)


def validate_pinned_source(pin: object, bundle_root: Path) -> list[str]:
    problems: list[str] = []
    if not isinstance(pin, dict):
        return ["PINNED_SOURCE is not a JSON object — vendoring record malformed"]
    if pin.get("schema") != PIN_SCHEMA:
        problems.append("PINNED_SOURCE schema missing or unexpected — vendoring record must declare its shape")
    if pin.get("producer_repo") != "mumei-lang/mumei-demo":
        problems.append("PINNED_SOURCE producer_repo is not mumei-lang/mumei-demo — fixed-lane validation fails closed on any other repo identity")
    if not _is_hex40(pin.get("producer_commit")):
        problems.append("PINNED_SOURCE producer_commit missing or not 40 lowercase hex")
    if not isinstance(pin.get("vendored_at"), str) or not pin.get("vendored_at"):
        problems.append("PINNED_SOURCE vendored_at missing")
    files = pin.get("files")
    if not isinstance(files, list) or not files:
        problems.append("PINNED_SOURCE files missing or not a non-empty list — nothing is pinned")
        return problems
    seen: set[str] = set()
    recorded: set[str] = set()
    for index, entry in enumerate(files):
        if not isinstance(entry, dict):
            problems.append(f"PINNED_SOURCE files[{index}] is not an object")
            continue
        path = entry.get("path")
        if not _is_stable_relative_path(path):
            problems.append(f"PINNED_SOURCE files[{index}].path {path!r} is not a stable repo-relative reference")
            continue
        if path in seen:
            problems.append(f"PINNED_SOURCE duplicate path entry: {path!r}")
        seen.add(path)
        recorded.add(path)
        digest = entry.get("sha256")
        if not _is_hex64(digest):
            problems.append(f"PINNED_SOURCE {path}: sha256 missing or not 64 lowercase hex")
        size = entry.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            problems.append(f"PINNED_SOURCE {path}: bytes missing or not a non-negative integer")
        read_problems = evidence_containment.pin_read_problems(bundle_root, path)
        if read_problems:
            problems.extend(f"PINNED_SOURCE {path}: {rp}" for rp in read_problems)
            continue
        fpath = bundle_root / path
        if not fpath.is_file():
            problems.append(f"PINNED_SOURCE file missing: {path}")
            continue
        actual = fpath.read_bytes()
        if _is_hex64(digest) and hashlib.sha256(actual).hexdigest() != digest:
            problems.append(f"PINNED_SOURCE digest mismatch: {path} — vendored bytes diverge from the vendoring record")
        if isinstance(size, int) and not isinstance(size, bool) and size >= 0 and len(actual) != size:
            problems.append(f"PINNED_SOURCE size mismatch: {path}")
    # required coverage: every lane artifact pinned
    for lane, cfg in LANES.items():
        base = f"scenarios/{lane}"
        required = [
            f"{base}/readiness_report.json",
            f"{base}/requirements.json",
            f"{base}/{cfg['validation']}",
            f"{base}/spec_refinement_candidates.json",
            f"{base}/mutation_controls.json",
            f"{base}/agent_traceability.json",
            f"{base}/evidence/pack.json",
        ]
        if pin.get("producer_commit") == decisions.PRODUCER_COMMIT:
            required.extend(decisions.required_paths(lane))
        for rel in required:
            if rel not in recorded:
                problems.append(f"PINNED_SOURCE required entry omitted: {rel}")
    # stray unpinned files fail closed — evidence outside the pin record is
    # unaccounted bytes, whatever the file type: an approval-note.md smuggles
    # exactly the content the scan exists to reject, so JSON-only inspection
    # would be a laundering hole
    for f in sorted(bundle_root.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(bundle_root).as_posix()
        if rel == "PINNED_SOURCE.json":
            continue
        if rel not in recorded:
            problems.append(f"stray unpinned file in bundle: {rel} — unpinned evidence is never consumed")
    return problems


PRODUCER_CREATED_AT = "2026-12-04"
PRODUCER_BOUNDARY = (
    "readiness packaging only — ready_for_human_review means required evidence inputs resolve and every "
    "unresolved item is explicitly classified; it is never approval, correctness, production adequacy, "
    "business adequacy, or semantic equivalence. Open business decisions remain open and reviewer-visible. "
    "Finite host observations are bounded evidence, never host semantic equivalence."
)
PRODUCER_APPROVAL_TEXT = "none — no human review recorded; every approval_state is unreviewed mirrored metadata"
PRODUCER_SEMANTIC_EQUIVALENCE = "not_established — finite observations never upgrade to semantic equivalence"
VALID_CLASSIFICATIONS = {"formalized", "needs_review", "unformalized", "rejected", "assumed"}
EVOLUTION_PROFILE_PATH = ROOT / "profiles" / "migration-readiness-evolution" / "v0.json"


def load_evolution_profile():
    profile = json.loads(EVOLUTION_PROFILE_PATH.read_text(encoding="utf-8"))
    if profile.get("schema") != "mumei-audit-consumer-pilot.migration-readiness-evolution-profile/v0":
        raise ValueError("migration readiness evolution profile schema mismatch")
    if profile.get("producer_schema") != PRODUCER_SCHEMA:
        raise ValueError("migration readiness evolution profile producer schema mismatch")
    return profile


def additive_lane_inputs(bundle_root: Path, lane: str) -> dict:
    base = Path("scenarios") / lane
    lane_root = bundle_root / base
    packet_dir = lane_root / "decision_packets"
    packet_ids = sorted(p.stem for p in packet_dir.glob("*.json")) if packet_dir.is_dir() else []
    cert_paths = sorted((lane_root / "mumei").glob("*.proof.json")) if (lane_root / "mumei").is_dir() else []
    certs = [
        {"path": str(base / "mumei" / p.name), "sha256": _sha256(p)}
        for p in cert_paths
    ]
    vacuity_path = lane_root / "vacuity_witnesses.json"
    vacuity = None
    if vacuity_path.is_file():
        vacuity = {"path": str(base / "vacuity_witnesses.json"), "sha256": _sha256(vacuity_path)}
    return {
        "decision_packet_ids": packet_ids,
        "proof_certificate_artifacts": certs,
        "vacuity_witness_artifact": vacuity,
        "profile": load_evolution_profile(),
    }


def rederive_success_report(lane, input_refs, requirements_doc, validation, candidates_doc, mutation, traceability_doc, additive_inputs=None):
    """Independent consumer-side re-derivation of the entire success-form
    readiness report from the vendored input bytes. NOT a port of producer
    code — the semantics are re-implemented from the schema v0 contract: the
    report is a deterministic function of the inputs, so any report content
    that diverges from re-derivation is fabricated or tampered, no matter
    which field the edit touches. Field-by-field patching never scales; the
    whole object is compared."""
    lane_requirements = []
    unclassified = []
    open_rows = []
    unf_rows = []
    assumed_rows = []
    for req in requirements_doc.get("requirements") or []:
        status = req.get("status")
        entry = {
            "requirement_id": req.get("id"),
            "classification": status,
            "requirement": req.get("requirement"),
            "approval_state": "unreviewed",
            "provenance": "producer-declared requirements.json — mirrored, never consumer-established",
        }
        lane_requirements.append(entry)
        if status not in VALID_CLASSIFICATIONS:
            unclassified.append(req.get("id"))
        if status == "needs_review":
            open_rows.append({
                "requirement_id": req.get("id"), "classification": status,
                "requirement": req.get("requirement"), "decision": req.get("decision"),
                "business_decision": req.get("business_decision"), "rationale": req.get("rationale"),
                "note": "OPEN business decision — reviewer-visible, never approval or adequacy evidence",
            })
        if status == "unformalized":
            unf_rows.append({
                "requirement_id": req.get("id"), "classification": status,
                "requirement": req.get("requirement"), "decision": req.get("decision"),
                "business_decision": req.get("business_decision"), "rationale": req.get("rationale"),
                "note": "unformalized modeling limitation — bounded-domain restriction, not a business decision; never approval or adequacy evidence",
            })
        if status == "assumed":
            assumed_rows.append({
                "requirement_id": req.get("id"), "classification": status,
                "requirement": req.get("requirement"), "rationale": req.get("rationale"),
                "note": "assumed modeling premise — backed at most by finite observation, never by proof; reviewer-visible, never correctness evidence",
            })

    atoms = validation.get("atoms") or []
    atom_statuses: dict[str, int] = {}
    for atom in atoms:
        atom_statuses[atom.get("status", "?")] = atom_statuses.get(atom.get("status", "?"), 0) + 1
    req_rollups: dict[str, int] = {}
    for r in validation.get("requirements") or []:
        roll = r.get("validation_rollup", "?")
        req_rollups[roll] = req_rollups.get(roll, 0) + 1

    observations = requirements_doc.get("host_observations")
    finite_observation = {
        "status": "present" if observations else "not_established",
        "note": (
            "finite host observations are bounded input-output evidence over enumerated cases — "
            "never host semantic equivalence, which remains unestablished"
        ),
    }

    mutations = mutation.get("mutations") or []
    sensitivity: dict[str, int] = {}
    accepted_controls: list[str] = []
    inconsistent_controls: list[str] = []
    for row in mutations:
        sens = row.get("sensitivity") or "unclassified"
        sensitivity[sens] = sensitivity.get(sens, 0) + 1
        consistent_accepted = row.get("expected") == "accepted" and sens == "insensitive"
        consistent_rejected = row.get("expected") == "rejected" and sens == "rejecting"
        if consistent_accepted:
            accepted_controls.append(row.get("id"))
        if not (consistent_accepted or consistent_rejected):
            inconsistent_controls.append(row.get("id"))
    mutation_evidence = {
        "status": "present" if mutations else "not_established",
        "total_controls": len(mutations),
        "rejecting_controls": sensitivity.get("rejecting", 0),
        "insensitive_controls": sensitivity.get("insensitive", 0),
        "unclassified_controls": sensitivity.get("unclassified", 0),
        "accepted_control_ids": accepted_controls,
        "inconsistent_control_ids": inconsistent_controls,
        "inconsistent_control_note": (
            "no inconsistent rows" if not inconsistent_controls else
            f"rows with expected/sensitivity mismatch ({', '.join(inconsistent_controls)}) — surfacing as inconsistent, never silently reclassified"
        ),
        "accepted_control_caution": (
            f"{len(accepted_controls)} control(s) ({', '.join(accepted_controls) or 'none'}) are INSENSITIVE — "
            "mutations the contract does not reject; an accepted control is a recorded observation about "
            "contract separation power, never correctness evidence, and reviewer attention is required"
        ),
        "note": "mutation controls are weak/strong contract separation evidence over the fixture — not proof of correctness",
    }

    candidates = candidates_doc.get("candidates") or []
    refinement_evidence = {
        "status": "present" if isinstance(candidates, list) else "not_established",
        "candidate_count": len(candidates),
        "note": "empty candidate list is explicit absence of evidence-backed signals, not proof no issues exist; candidates are unreviewed review prompts",
    }

    trace_rows = traceability_doc.get("requirements") or []
    coverage_per_requirement = []
    coverage_by_status: dict[str, dict] = {}
    unlinked_open_or_unformalized: list[str] = []
    for tr in trace_rows:
        clauses = tr.get("linked_clauses") or []
        entry = {
            "requirement_id": tr.get("requirement_id"),
            "status": tr.get("status"),
            "linked_clause_count": len(clauses),
            "linked_clause_refs": [
                {"atom": c.get("atom"), "clause_type": c.get("clause_type")} for c in clauses
            ],
            "approval_state": (tr.get("approval") or {}).get("state"),
        }
        if additive_inputs is not None and not clauses:
            profile = additive_inputs["profile"]
            entry["unlink_classification"] = profile["unlink_classification_by_status"].get(
                tr.get("status") or "", profile["unknown_unlink_classification"]
            )
        coverage_per_requirement.append(entry)
        bucket = coverage_by_status.setdefault(tr.get("status") or "unknown", {"count": 0, "linked": 0, "unlinked": 0})
        bucket["count"] += 1
        if clauses:
            bucket["linked"] += 1
        else:
            bucket["unlinked"] += 1
            if tr.get("status") in {"needs_review", "unformalized"}:
                unlinked_open_or_unformalized.append(tr.get("requirement_id"))
    traceability_coverage = {
        "per_requirement": coverage_per_requirement,
        "coverage_by_status": coverage_by_status,
        "unlinked_open_or_unformalized": unlinked_open_or_unformalized,
        "unlinked_open_or_unformalized_count": len(unlinked_open_or_unformalized),
        "note": (
            "linked-clause coverage is a structural fact about the curated traceability mirror — "
            "zero linked clauses on an open or unformalized row means there is no clause-level evidence "
            "for that requirement; this is never approval, correctness, or adequacy evidence"
        ),
    }
    if additive_inputs is not None:
        traceability_coverage["unlink_classification_note"] = additive_inputs["profile"]["unlink_classification_note"]

    separation = {
        "verified": {
            "valid_atoms": atom_statuses.get("valid", 0),
            "valid_requirement_rollups": req_rollups.get("valid", 0),
            "note": "internally validated arithmetic/specification evidence — internal consistency, never correctness",
        },
        "refuted": {
            "invalid_atoms": atom_statuses.get("invalid", 0),
            "note": "no refuted evidence present" if not atom_statuses.get("invalid") else "refuted evidence present — inspect",
        },
        "unverifiable_not_established": {
            "unknown_atoms": atom_statuses.get("unknown", 0) + atom_statuses.get("not_checkable", 0),
            "not_established_requirement_rollups": req_rollups.get("not_established", 0),
            "warning_atoms": atom_statuses.get("warning", 0),
        },
        "assumed_finite_observation": finite_observation,
        "spec_refinement_open_decisions": {
            "open_decision_count": len(open_rows),
            "unformalized_modeling_limitation_count": len(unf_rows),
            "assumed_modeling_premise_count": len(assumed_rows),
            "refinement_candidates": refinement_evidence,
        },
    }

    ready = not unclassified
    readiness = "ready_for_human_review" if ready else "not_ready"
    readiness_note = (
        "all required evidence inputs resolve digest-exact and every atomic requirement carries an explicit "
        "classification — the bundle is complete enough for a human reviewer to inspect the open decisions "
        "and trust boundaries. This is reviewer-ready packaging only, never approval."
        if ready else
        f"unclassified requirements present: {unclassified} — the bundle is not reviewer-ready"
    )

    additive_report_keys = {}
    if additive_inputs is not None:
        profile = additive_inputs["profile"]
        packet_ids = set(additive_inputs["decision_packet_ids"])
        packet_governed = []
        status_classified = []
        uncovered = []
        for req in requirements_doc.get("requirements") or []:
            rid = req.get("id")
            status = req.get("status")
            if status in {"needs_review", "unformalized"} and rid in packet_ids:
                packet_governed.append(rid)
            elif status in VALID_CLASSIFICATIONS:
                status_classified.append(rid)
            else:
                uncovered.append(rid)
        decision_classification_coverage = {
            "requirements_total": len(requirements_doc.get("requirements") or []),
            "packet_governed_open_rows": sorted(packet_governed),
            "closed_vocabulary_classified_rows": sorted(status_classified),
            "uncovered_rows": sorted(uncovered),
            "note": profile["decision_classification_note"],
        }
        cert_artifacts = additive_inputs["proof_certificate_artifacts"]
        if cert_artifacts:
            proof_slice = {
                "status": "present",
                "artifacts": cert_artifacts,
                "note": profile["slice_evidence_notes"]["proof_certificate_present"],
            }
        else:
            proof_slice = {
                "status": "not_established",
                "note": profile["slice_evidence_notes"]["proof_certificate_absent"],
            }
        vacuity_artifact = additive_inputs["vacuity_witness_artifact"]
        if vacuity_artifact is not None:
            vacuity_slice = {
                "status": "present",
                "artifacts": [vacuity_artifact],
                "note": profile["slice_evidence_notes"]["vacuity_witnesses_present"],
            }
        else:
            vacuity_slice = {
                "status": "not_established",
                "note": profile["slice_evidence_notes"]["vacuity_witnesses_absent"],
            }
        additive_report_keys = {
            "decision_classification_coverage": decision_classification_coverage,
            "slice_evidence": {
                "proof_certificate": proof_slice,
                "vacuity_witnesses": vacuity_slice,
            },
        }

    return {
        "schema": PRODUCER_SCHEMA,
        "created_at": PRODUCER_CREATED_AT,
        "lane": lane,
        "readiness": readiness,
        "readiness_note": readiness_note,
        "inputs": input_refs,
        "requirements": lane_requirements,
        "open_business_decisions": open_rows,
        "unformalized_modeling_limitations": unf_rows,
        "assumed_modeling_premises": assumed_rows,
        "evidence_separation": separation,
        "mutation_evidence": mutation_evidence,
        "traceability_coverage": traceability_coverage,
        **additive_report_keys,
        "semantic_equivalence": PRODUCER_SEMANTIC_EQUIVALENCE,
        "approval": PRODUCER_APPROVAL_TEXT,
        "boundary": PRODUCER_BOUNDARY,
    }


def _inputs_shape_valid(requirements, validation, candidates, mutation, traceability) -> bool:
    """Minimal shape floor the re-derivation needs: if all of this holds, a
    derivation crash is a checker gap, not malformed input."""
    if not all(isinstance(d, dict) for d in (requirements, validation, candidates, mutation, traceability)):
        return False
    rows = requirements.get("requirements")
    if not isinstance(rows, list) or not rows or any(not isinstance(r, dict) for r in rows):
        return False
    atoms = validation.get("atoms")
    if not isinstance(atoms, list) or any(not isinstance(a, dict) for a in atoms):
        return False
    vreqs = validation.get("requirements")
    if not isinstance(vreqs, list) or any(not isinstance(r, dict) for r in vreqs):
        return False
    cands = candidates.get("candidates")
    if not isinstance(cands, list):
        return False
    muts = mutation.get("mutations")
    if not isinstance(muts, list) or any(not isinstance(r, dict) for r in muts):
        return False
    treqs = traceability.get("requirements")
    if not isinstance(treqs, list) or any(not isinstance(r, dict) for r in treqs):
        return False
    for tr in treqs:
        clauses = tr.get("linked_clauses")
        if clauses is not None and (not isinstance(clauses, list) or any(not isinstance(c, dict) for c in clauses)):
            return False
    return True


def check_lane(bundle_root: Path, lane: str, cfg: dict, *, post_decision: bool = False) -> dict:
    problems: list[str] = []
    recomputed: dict[str, object] = {}
    base = f"scenarios/{lane}"
    report_rel = f"{base}/readiness_report.json"
    reqs_rel = f"{base}/requirements.json"
    val_rel = f"{base}/{cfg['validation']}"
    cand_rel = f"{base}/spec_refinement_candidates.json"
    mut_rel = f"{base}/mutation_controls.json"
    tr_rel = f"{base}/agent_traceability.json"
    pack_rel = f"{base}/evidence/pack.json"

    report_path = bundle_root / report_rel
    if not report_path.is_file():
        return {"status": "fail", "problems": [f"vendored artifact missing: {report_rel}"], "independent_recomputations": {}}
    try:
        report = _load_json(report_path)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"status": "fail", "problems": [f"vendored readiness report not parseable: {exc} — fail closed"], "independent_recomputations": {}}
    if not isinstance(report, dict):
        return {"status": "fail", "problems": ["readiness report top level is not an object — valid-JSON malformed shape fails closed"], "independent_recomputations": {}}

    # --- schema and vocabulary exactness
    if report.get("schema") != PRODUCER_SCHEMA:
        problems.append(f"report schema {report.get('schema')!r} — must be exactly {PRODUCER_SCHEMA!r}; a stale or migrated schema is never the evidence being re-checked")
    readiness = report.get("readiness")
    if readiness not in READINESS_VOCABULARY:
        problems.append(f"readiness {readiness!r} outside the pinned vocabulary — new readiness claims are never silently accepted")

    # --- input artifacts: shape, schema, digests — valid-JSON malformed shapes fail closed, never traceback
    try:
        requirements = _load_json(bundle_root / reqs_rel)
        validation = _load_json(bundle_root / val_rel)
        candidates = _load_json(bundle_root / cand_rel)
        mutation = _load_json(bundle_root / mut_rel)
        traceability = _load_json(bundle_root / tr_rel)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"status": "fail", "problems": problems + [f"vendored chain input not parseable: {exc}"], "independent_recomputations": recomputed}
    except OSError as exc:
        # missing/unreadable input bytes are evidence absence — a lane-level
        # fail-closed problem, never a traceback and never a top-level pin issue
        return {"status": "fail", "problems": problems + [f"vendored chain input missing or unreadable: {exc.filename or exc} — absent evidence fails closed"], "independent_recomputations": recomputed}
    docs = {
        "requirements": (requirements, INPUT_SCHEMAS["requirements"]),
        "validation_reqlinked": (validation, INPUT_SCHEMAS["validation_reqlinked"]),
        "refinement_candidates": (candidates, INPUT_SCHEMAS["refinement_candidates"]),
        "traceability": (traceability, INPUT_SCHEMAS["traceability"]),
    }
    for key, (doc, expected) in docs.items():
        if not isinstance(doc, dict):
            problems.append(f"input {key} top level is not an object — malformed evidence fails closed")
            continue
        if doc.get("schema") != expected:
            problems.append(f"input {key} schema {doc.get('schema')!r} — must be exactly {expected!r}")
    if isinstance(mutation, dict) and mutation.get("schema") != cfg["mutation_schema"]:
        problems.append(f"input mutation_controls schema {mutation.get('schema')!r} — must be exactly {cfg['mutation_schema']!r} for this lane")
    if not isinstance(mutation, dict):
        problems.append("input mutation_controls top level is not an object — malformed evidence fails closed")

    # --- digest binding: report inputs resolve byte-exact against vendored bytes
    input_refs = report.get("inputs")
    if not isinstance(input_refs, dict):
        problems.append("report inputs is not an object — digest binding must be explicit")
        input_refs = {}
    rel_map = {
        "requirements": reqs_rel,
        "validation_reqlinked": val_rel,
        "refinement_candidates": cand_rel,
        "mutation_controls": mut_rel,
        "traceability": tr_rel,
    }
    for key, rel in rel_map.items():
        ref = input_refs.get(key)
        if not isinstance(ref, dict):
            problems.append(f"inputs.{key} missing or not an object — absence never reads as zero evidence")
            continue
        if ref.get("path") != rel:
            problems.append(f"inputs.{key} path {ref.get('path')!r} — must be exactly {rel!r}; wrong paths fail closed")
        digest = ref.get("sha256")
        if not _is_hex64(digest):
            problems.append(f"inputs.{key} sha256 missing or malformed")
            continue
        target = bundle_root / rel
        if target.is_file() and _sha256(target) != digest:
            problems.append(f"inputs.{key} digest mismatch — pinned input bytes diverge from vendored bytes")

    # --- chain pins independently recomputed from vendored bytes
    if all(isinstance(d, dict) for d in (requirements, validation, candidates, traceability)):
        req_digest = _sha256(bundle_root / reqs_rel)
        val_digest = _sha256(bundle_root / val_rel)
        tr_digest = _sha256(bundle_root / tr_rel)
        chain_ok = True
        prov = validation.get("validation_provenance")
        if not isinstance(prov, dict) or not isinstance(prov.get("inputs"), dict):
            problems.append("validation chain provenance malformed — binding never verifies against non-object provenance")
            chain_ok = False
        elif ((prov.get("inputs") or {}).get("traceability") or {}).get("sha256") != tr_digest:
            problems.append("chain: validation pins a traceability digest inconsistent with vendored traceability bytes")
            chain_ok = False
        cand_inputs = candidates.get("inputs")
        if not isinstance(cand_inputs, dict):
            problems.append("refinement candidates inputs malformed — chain binding never verifies")
            chain_ok = False
        elif ((cand_inputs.get("validation")) or {}).get("sha256") != val_digest:
            problems.append("chain: refinement candidates pin a validation digest inconsistent with vendored validation bytes")
            chain_ok = False
        tr_prov = traceability.get("provenance")
        if not isinstance(tr_prov, dict):
            problems.append("traceability provenance malformed — root chain link never verifies")
            chain_ok = False
        elif tr_prov.get("requirements_sha256") != req_digest:
            problems.append("chain: traceability requirements_sha256 pin inconsistent with vendored requirements bytes — root link broken")
            chain_ok = False
        recomputed["chain_digests_match"] = chain_ok

    # --- boundary: readiness is packaging only; overclaims fail closed
    boundary = str(report.get("boundary") or "")
    for negation in ("never approval", "correctness", "adequacy", "semantic equivalence"):
        if negation not in boundary:
            problems.append(f"boundary missing required negation {negation!r} — weakening-to-pass language fails closed")
    note = str(report.get("readiness_note") or "")
    if readiness == "ready_for_human_review" and "never approval" not in note:
        problems.append("readiness_note does not pin never-approval — ready_for_human_review must never read as approval")
    approval_text = str(report.get("approval") or "")
    if "unreviewed" not in approval_text and "none" not in approval_text.lower():
        problems.append("approval field does not record the absence of review — approval smuggling fails closed")
    sem = str(report.get("semantic_equivalence") or "")
    if "not_established" not in sem:
        problems.append("semantic_equivalence is not not_established — finite observations never upgrade to semantic equivalence")
    # overclaim scan: correctness/adequacy claims must not appear as affirmative readiness content
    for field in ("correctness", "production_adequacy", "business_adequacy"):
        if field in report:
            problems.append(f"report carries a {field} field — readiness packaging never carries adequacy or correctness claims")

    # --- normalized recursive approval scan over report bytes
    scan_approval_keys(report, "report", problems)

    # --- classification independently re-derived from vendored requirements rows
    if isinstance(requirements, dict):
        rows = requirements.get("requirements")
        if not isinstance(rows, list) or not rows:
            problems.append("requirements rows missing or empty — absence never reads as zero classified requirements")
            rows = []
        elif any(not isinstance(r, dict) for r in rows):
            problems.append("requirements rows must all be objects — malformed rows never classify")
        src = {}
        dupes = []
        for r in rows:
            if not isinstance(r, dict):
                continue
            rid = r.get("id")
            if not isinstance(rid, str) or not rid:
                problems.append("requirements row missing a string id — unidentifiable rows never classify")
                continue
            if rid in src:
                dupes.append(rid)
            src[rid] = r
        if dupes:
            problems.append(f"duplicate requirement ids {sorted(set(dupes))} — exactly-once identity is mandatory")
        accepted = {}
        if post_decision and isinstance(traceability, dict) and isinstance(traceability.get("requirements"), list):
            accepted = decisions.check_sources(bundle_root, lane, src, traceability, problems)
        for rid, row in src.items():
            if row.get("decision") is not None and rid not in accepted:
                problems.append(f"requirement {rid} carries non-null decision without a pinned decision source")
        # report requirement classification mirror
        rep_reqs = report.get("requirements")
        if not isinstance(rep_reqs, list):
            problems.append("report requirements section missing or not a list — classification mirror absent")
            classified = []
        else:
            classified = rep_reqs
            by_id: dict[str, list[dict]] = {}
            for row in classified:
                if isinstance(row, dict) and isinstance(row.get("requirement_id"), str):
                    by_id.setdefault(row["requirement_id"], []).append(row)
            rederived_mismatch = []
            hidden = []
            duplicated = []
            for rid, srow in src.items():
                status = srow.get("status")
                entries = by_id.get(rid, [])
                if not entries:
                    hidden.append(rid)
                    continue
                if len(entries) != 1:
                    duplicated.append(rid)
                    continue
                if entries[0].get("classification") != status:
                    rederived_mismatch.append(f"{rid}: report {entries[0].get('classification')!r} != independently re-derived {status!r}")
                if not isinstance(status, str) or status not in VALID_CLASSIFICATIONS:
                    rederived_mismatch.append(f"{rid}: vendored status {status!r} outside the canonical classification vocabulary")
            # reverse direction: every report row must be a source identity —
            # fabricated rows launder non-existent requirements into the
            # packaging as if they were classified evidence
            fabricated = sorted(rid for rid in by_id if rid not in src)
            if fabricated:
                problems.append(f"report classification carries identities absent from vendored requirements: {fabricated} — fabricated rows never count as classified evidence")
            if hidden:
                problems.append(f"requirements hidden from report classification: {sorted(hidden)} — absence never reads as zero")
            if duplicated:
                problems.append(f"requirements duplicated in report classification: {sorted(duplicated)} — exactly-once visibility is mandatory")
            if rederived_mismatch:
                problems.append("classification diverges from independent re-derivation: " + "; ".join(rederived_mismatch))
            recomputed["classification_rederived_mismatches"] = len(rederived_mismatch)
            # open decisions / unformalized / assumed exactly-once visible
            open_ids_src = sorted(rid for rid, r in src.items() if r.get("status") == "needs_review")
            unf_ids_src = sorted(rid for rid, r in src.items() if r.get("status") == "unformalized")
            assumed_ids_src = sorted(rid for rid, r in src.items() if r.get("status") == "assumed")
            open_entries = report.get("open_business_decisions")
            if not isinstance(open_entries, list):
                problems.append("open_business_decisions missing or not a list — open decisions must stay visible")
                open_entries = []
            open_ids_rep = sorted(e.get("requirement_id") for e in open_entries if isinstance(e, dict))
            if open_ids_rep != open_ids_src:
                problems.append(f"open business decisions diverge from independent re-derivation — report {open_ids_rep} vs source {open_ids_src}; hiding or fabricating openness fails closed")
            # content-exact mirroring: visibility rows restate the source
            # requirement/rationale text — human-readable mirror fields are
            # evidence content, so tampered or fabricated text fails closed
            # even under full digest repair
            MIRROR_FIELDS = ("requirement", "rationale")
            FABRICATED_IF_NONNULL = ("decision", "business_decision", "decision_question")
            def check_mirror(entries, coll):
                for e in entries:
                    if not isinstance(e, dict):
                        continue
                    rid = e.get("requirement_id")
                    srow = src.get(rid)
                    if srow is None:
                        continue  # fabricated identity already reported by the exact-set check
                    for field in MIRROR_FIELDS:
                        mirrored = e.get(field)
                        if srow.get(field) is not None and mirrored is None:
                            # hollow mirroring is hiding: a source-carried field
                            # absent on the report side erases evidence content
                            problems.append(f"{coll} row {rid} {field} missing — source-carried mirror fields are required non-null, absence hides evidence content")
                        elif mirrored is not None and mirrored != srow.get(field):
                            problems.append(f"{coll} row {rid} {field} diverges from the vendored source row — mirrored evidence text must be content-exact, never tampered")
                    for field in FABRICATED_IF_NONNULL:
                        if field == "decision" and rid in accepted and coll == "unformalized_modeling_limitations":
                            if e.get(field) != accepted[rid]:
                                problems.append(f"{coll} row {rid} decision does not match pinned decision source")
                            continue
                        if e.get(field) is not None:
                            problems.append(f"{coll} row {rid} carries non-null {field} — the vendored source has no such field, so any content here is fabricated text, never evidence")
            check_mirror(open_entries, "open_business_decisions")
            for e in open_entries:
                if isinstance(e, dict) and not (e.get("decision_question") or e.get("business_decision") or e.get("decision") or e.get("rationale")):
                    problems.append(f"open decision {e.get('requirement_id')} carries no decision text — hiding undecided-ness is fabrication")
            unf_entries = report.get("unformalized_modeling_limitations")
            if not isinstance(unf_entries, list):
                problems.append("unformalized_modeling_limitations missing or not a list — limitations must stay visible in their own class")
                unf_entries = []
            unf_ids_rep = sorted(e.get("requirement_id") for e in unf_entries if isinstance(e, dict))
            if unf_ids_rep != unf_ids_src:
                problems.append(f"unformalized limitations diverge from independent re-derivation — report {unf_ids_rep} vs source {unf_ids_src}")
            for uid in unf_ids_src:
                if uid in open_ids_rep:
                    problems.append(f"unformalized limitation {uid} misclassified as a business decision — classifications never conflate")
            assumed_entries = report.get("assumed_modeling_premises")
            if not isinstance(assumed_entries, list):
                problems.append("assumed_modeling_premises missing or not a list — assumed rows must stay visible in their own class")
                assumed_entries = []
            assumed_ids_rep = sorted(e.get("requirement_id") for e in assumed_entries if isinstance(e, dict))
            if assumed_ids_rep != assumed_ids_src:
                problems.append(f"assumed premises diverge from independent re-derivation — report {assumed_ids_rep} vs source {assumed_ids_src}")
            check_mirror(unf_entries, "unformalized_modeling_limitations")
            check_mirror(assumed_entries, "assumed_modeling_premises")
            # the classification mirror rows restate requirement text too —
            # required non-null content-exact, never hollow
            for row in classified:
                if not isinstance(row, dict):
                    continue
                rid = row.get("requirement_id")
                srow = src.get(rid)
                if srow is not None:
                    if row.get("requirement") is None:
                        problems.append(f"classification row {rid} requirement text missing — source-carried mirror fields are required non-null, absence hides evidence content")
                    elif row.get("requirement") != srow.get("requirement"):
                        problems.append(f"classification row {rid} requirement text diverges from the vendored source row — mirrored evidence must be content-exact")

    # --- traceability coverage independently recounted
    cov = report.get("traceability_coverage")
    if not isinstance(cov, dict):
        problems.append("traceability_coverage missing or not an object — coverage mirror absent")
    elif isinstance(traceability, dict):
        per = {e.get("requirement_id"): e for e in (cov.get("per_requirement") or []) if isinstance(e, dict)}
        src_rows = {t.get("requirement_id"): t for t in (traceability.get("requirements") or []) if isinstance(t, dict)}
        mismatches = []
        for rid, srow in src_rows.items():
            clauses = srow.get("linked_clauses")
            if not isinstance(clauses, list):
                problems.append(f"traceability row {rid} linked_clauses malformed — malformed coverage never recounts")
                continue
            reported = per.get(rid, {}).get("linked_clause_count") if isinstance(per.get(rid), dict) else None
            if reported != len(clauses):
                mismatches.append(f"{rid}: report {reported} != independent recount {len(clauses)}")
        if mismatches:
            problems.append("traceability coverage diverges from independent recount: " + "; ".join(mismatches))
        recomputed["coverage_recount_mismatches"] = len(mismatches)
        cov_note = str(cov.get("note") or "")
        if "never" not in cov_note or "approval" not in cov_note:
            problems.append("traceability coverage note does not pin never-approval — coverage never reads as approval or correctness")
        # approval-state honesty inside the vendored traceability mirror
        for t in (traceability.get("requirements") or []):
            if not isinstance(t, dict):
                continue
            ap = t.get("approval")
            state = ap.get("state") if isinstance(ap, dict) else None
            if state != "unreviewed":
                problems.append(f"traceability row {t.get('requirement_id', '?')} approval state {state!r} — only exactly 'unreviewed' is honest; approval-shaped mirror states fail closed")

    # --- mutation sensitivity independently recounted — separation observations only
    ev = report.get("mutation_evidence")
    if not isinstance(ev, dict):
        problems.append("mutation_evidence missing or not an object — separation observations must stay visible")
    elif isinstance(mutation, dict):
        mrows = mutation.get("mutations")
        if not isinstance(mrows, list):
            problems.append("mutation rows missing or not a list — absence never reads as zero controls")
            mrows = []
        total = len(mrows)
        rejecting = sum(1 for r in mrows if isinstance(r, dict) and r.get("sensitivity") == "rejecting")
        insensitive = sum(1 for r in mrows if isinstance(r, dict) and r.get("sensitivity") == "insensitive")
        recomputed["mutation_recount"] = {"total": total, "rejecting": rejecting, "insensitive": insensitive}
        if ev.get("total_controls") != total or ev.get("rejecting_controls") != rejecting or ev.get("insensitive_controls") != insensitive:
            problems.append("mutation sensitivity counts diverge from independent recount — finite observations must not be miscounted")
        caution = str(ev.get("accepted_control_caution") or ev.get("insensitive_caution") or "")
        if ev.get("insensitive_controls") and "never" not in caution:
            problems.append("insensitive-control caution does not pin never-correctness — mutation acceptance never reads as correctness evidence")
        # mutation evidence must never claim correctness anywhere in its text fields
        for key, value in ev.items():
            if isinstance(value, str) and "correctness" in value and not any(neg in value for neg in ("never", "not proof", "not correctness", "no correctness")):
                problems.append(f"mutation_evidence.{key} mentions correctness without negation — overclaim fails closed")

    # --- finite host observations bounded
    sep = report.get("evidence_separation")
    if isinstance(sep, dict):
        finite = sep.get("assumed_finite_observation")
        if isinstance(finite, dict):
            fnote = str(finite.get("note") or "")
            if "never" not in fnote:
                problems.append("finite observation note does not bound the evidence — bounded observations never read as unbounded")

    # --- wholesale independent re-derivation: the success-form report is a
    # deterministic function of the vendored inputs, so ANY divergence —
    # readiness flips, miscounted aggregates, tampered notes, fabricated or
    # reordered rows, stray or missing keys — fails closed here no matter
    # which field the edit touches. field-by-field patching never scales.
    if all(isinstance(d, dict) for d in (requirements, validation, candidates, mutation, traceability)):
        try:
            independent_refs = {}
            for key, rel in rel_map.items():
                target = bundle_root / rel
                if target.is_file():
                    independent_refs[key] = {"path": rel, "sha256": _sha256(target), "resolved": True}
                else:
                    independent_refs[key] = {"path": rel, "sha256": None, "resolved": False}
            additive_inputs = additive_lane_inputs(bundle_root, lane)
            expected = rederive_success_report(lane, independent_refs, requirements, validation, candidates, mutation, traceability, additive_inputs)
            expected_keys = set(expected)
            report_keys = set(report)
            if report_keys != expected_keys:
                extra = sorted(report_keys - expected_keys)
                missing = sorted(expected_keys - report_keys)
                problems.append(f"report top-level key set diverges from independent re-derivation — extra {extra}, missing {missing}: the success form is exact, never open-extensible")
            for key in sorted(expected_keys & report_keys):
                if key == "inputs":
                    # inputs are digest-verified upstream; compare as part of the object too
                    pass
                if report.get(key) != expected.get(key):
                    problems.append(f"report field {key!r} diverges from independent re-derivation of the vendored inputs — tampered, fabricated, or stale content never survives wholesale recomputation")
            recomputed["wholesale_rederivation"] = "compared" if report == expected else "divergent"
        except (AttributeError, TypeError, KeyError, IndexError) as exc:
            # a skipped re-derivation is only honest when the inputs are
            # shape-malformed — those already fail closed upstream. when the
            # inputs ARE shape-valid, a skip means the strictest check
            # silently did not apply, and silent non-application never passes
            recomputed["wholesale_rederivation"] = f"skipped: {type(exc).__name__}"
            if _inputs_shape_valid(requirements, validation, candidates, mutation, traceability):
                problems.append(f"wholesale re-derivation skipped ({type(exc).__name__}) on shape-valid inputs — the strictest check silently did not apply, fail closed")

    # --- pack cross-pin recomputed byte-exact
    pack_pin = {"status": "not_checked", "detail": "pack.json not vendored"}
    pack_path = bundle_root / pack_rel
    if pack_path.is_file():
        try:
            pack = _load_json(pack_path)
            if not isinstance(pack, dict) or not isinstance(pack.get("artifacts"), list):
                problems.append("vendored pack.json malformed — cross-pin impossible")
            else:
                entries = [e for e in pack["artifacts"] if isinstance(e, dict) and e.get("id") == "readiness_report"]
                report_digest = _sha256(report_path)
                if len(entries) == 1:
                    if entries[0].get("sha256") == report_digest:
                        pack_pin = {"status": "consistent", "detail": "artifact digest matches producer pack entry"}
                    else:
                        pack_pin = {"status": "inconsistent", "detail": "digest mismatch"}
                        problems.append("pack cross-pin mismatch for readiness_report — evidence chain inconsistent")
                    expected_pack_path = report_rel
                    if entries[0].get("path") != expected_pack_path:
                        problems.append(f"pack readiness_report path {entries[0].get('path')!r} — must be exactly {expected_pack_path!r}; wrong paths fail closed")
                elif not entries:
                    problems.append("no pack entry for readiness_report — the artifact must be digest-pinned")
                else:
                    problems.append("multiple pack entries for readiness_report — pinning must be unambiguous")
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems.append("vendored pack.json is not parseable — cross-pin impossible")

    edges = [
        sx.digest_edge("chain_input_digests", bool(recomputed.get("chain_digests_match"))),
        sx.digest_edge(
            "wholesale_rederivation_object_equality",
            recomputed.get("wholesale_rederivation") == "compared",
        ),
        sx.digest_edge("pack_cross_pin_readiness_report", pack_pin.get("status") == "consistent"),
        sx.semantic_edge("approval_surface_scan", "finite_observation", True),
        sx.semantic_edge("readiness_verdict", "producer_declared", readiness is not None),
    ]
    gaps = sx.gaps_from_never_established(NEVER_ESTABLISHED)
    return {
        "status": "fail" if problems else "pass",
        "problems": problems,
        "readiness_observed": readiness,
        "pack_cross_pin": pack_pin,
        "independent_recomputations": recomputed,
        # additive edge-level export for the unified semantic rollup
        # (consumer-pilot#104) — digest edges are byte/content identity of
        # vendored bytes; the readiness verdict stays producer-declared
        "semantic": sx.make_export(edges, gaps),
    }


def run(bundle_root: Path) -> dict:
    pin_path = bundle_root / "PINNED_SOURCE.json"
    problems_top: list[str] = []
    producer_commit = None
    contamination: list[str] = []
    contaminated = evidence_containment.reject_symlink_contamination(bundle_root, "bundle", contamination)
    nr_hits: list[str] = []
    if evidence_containment.reject_non_regular_contamination(bundle_root, "bundle", nr_hits):
        contamination.extend(nr_hits)
        contaminated = True
    if contaminated:
        problems_top.extend(contamination)
    pin_read = evidence_containment.pin_read_problems(bundle_root, "PINNED_SOURCE.json")
    if pin_read:
        problems_top.extend(f"PINNED_SOURCE.json: {rp}" for rp in pin_read)
        pin = None
    elif pin_path.is_file():
        try:
            pin = json.loads(pin_path.read_text(encoding="utf-8"))
            problems_top.extend(validate_pinned_source(pin, bundle_root))
            if isinstance(pin, dict) and _is_hex40(pin.get("producer_commit")):
                producer_commit = pin["producer_commit"]
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems_top.append("PINNED_SOURCE.json is not parseable as UTF-8 JSON — vendoring evidence broken")
    else:
        problems_top.append("PINNED_SOURCE.json missing — no evidence of which producer bytes were consumed")

    lanes = {}
    if not contaminated:
        # a contaminated bundle is never read further: lane validation would
        # follow the very symlinks the scan detected, so fail-closed means
        # no lane reads at all rather than reads judged invalid afterwards
        for lane, cfg in LANES.items():
            lanes[lane] = check_lane(bundle_root, lane, cfg, post_decision=producer_commit == decisions.PRODUCER_COMMIT)
    any_fail = any(l["status"] != "pass" for l in lanes.values())
    return {
        "schema": REPORT_SCHEMA,
        "producer_commit_consumed": producer_commit,
        # additive lane-level semantic export (consumer-pilot#104): merged
        # per-row edges, namespaced by row — never invented coverage
        "semantic": sx.merge_row_exports(
            {lane: result.get("semantic") for lane, result in lanes.items()}
        ),
        "lanes": lanes,
        "status": "fail" if (any_fail or problems_top) else "pass",
        "top_level_problems": problems_top,
        "boundary": (
            "internal consistency of the vendored readiness packaging only. ready_for_human_review is "
            "reviewer-ready packaging — never approval, correctness, production or business adequacy, or "
            "semantic equivalence. Mutation sensitivity is finite separation-power observation, never "
            "correctness. Finite host observations never upgrade to semantic equivalence. Open business "
            "decisions, unformalized limitations and assumed premises remain open and visible."
        ),
        "never_established": NEVER_ESTABLISHED,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit the full JSON report")
    parser.add_argument("--bundle", type=Path, default=BUNDLE, help="vendored bundle root (testing override)")
    args = parser.parse_args()

    report = run(args.bundle)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"migration-readiness live validation: {report['status']} (producer commit {report['producer_commit_consumed']})")
        for lane, result in report["lanes"].items():
            print(f"  {lane}: {result['status']} — readiness observed {result.get('readiness_observed')}, pack cross-pin {result.get('pack_cross_pin', {}).get('status')}")
            for p in result.get("problems") or []:
                print(f"    problem: {p}")
        for p in report["top_level_problems"]:
            print(f"  problem: {p}")
        print(f"  boundary: {report['boundary']}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
