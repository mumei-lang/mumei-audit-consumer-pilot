"""Shared structural validation of spec-validation artifacts (consumer-pilot#61/#63).

Single canonical owner of the structural-consistency rules so the easter3 and
payment-ledger re-check harnesses do not duplicate them. This is structural
consistency only — never independent solver evidence, and never executed
producer logic.
"""
from __future__ import annotations

VALIDATION_ATOM_STATUSES = {"valid", "invalid", "warning", "unknown", "not_checkable"}
VALIDATION_CHECK_BASES = {"deterministic", "solver"}
STATUS_SEVERITY = {"valid": 0, "warning": 1, "unknown": 1, "not_checkable": 1, "invalid": 2}

SCHEMA = "mumei-agent.spec-validation/v1"

# Requirement roll-up vocabulary (consumer-pilot#67). Single canonical owner —
# lane re-check harnesses import from here rather than redefining.
REQUIREMENT_STATUSES_VOCABULARY = {"formalized", "unformalized", "rejected", "assumed", "needs_review"}
APPROVAL_STATES_VOCABULARY = {"unreviewed", "approved", "rejected"}
# Roll-up values the producer can emit. not_checkable never appears here: the
# producer maps it to unknown before aggregating, so a not_checkable roll-up is
# a malformed artifact. not_established is only legal with zero linked atoms.
ROLLUP_STATUSES = {"valid", "warning", "unknown", "invalid", "not_established"}
# Producer worst-status aggregation rank (higher is worse). Mirrors
# mumei-agent spec_validation._apply_traceability exactly — consumer-side
# recomputation is deterministic structural consistency, never solver work.
ROLLUP_RANK = {"valid": 1, "unknown": 2, "warning": 3, "invalid": 4}


def validate_requirement_rollup(doc: dict) -> list[str]:
    """Structural consistency problems for the requirement roll-up blocks.

    Absent blocks are backward-compatible no-ops (pre-roll-up artifacts carry
    none). Present blocks are validated fail-closed:

    - requirements/requirements_summary must appear together, well-formed
    - requirement ids unique and non-empty
    - summary total and per-status counts consistent with the entries
    - linked atoms must exist in the artifact's atoms — a dangling linked atom
      is never satisfied, it is an evidence-chain inconsistency
    - empty linked atoms force not_established; non-empty links must not be
      not_established (absent links never silently pass)
    - declared validation_rollup never cleaner than the recomputed worst
      status of its linked atoms (not_checkable maps to unknown, mirroring
      the producer); a declared-invalid stricter than recomputation is the
      conservative direction and accepted — laundering only flows upward
    - approval_state, when present, must be inside the approval vocabulary.
      It is producer-declared traceability metadata only — never
      consumer-established approval, business adequacy, or correctness.
    """
    requirements = doc.get("requirements")
    req_summary = doc.get("requirements_summary")
    if requirements is None and req_summary is None:
        return []
    problems: list[str] = []
    if requirements is None or req_summary is None:
        return ["requirement roll-up partial — requirements and requirements_summary must appear together"]
    if not isinstance(requirements, list):
        return ["requirement roll-up malformed — requirements must be a list"]
    if not isinstance(req_summary, dict):
        return ["requirement roll-up malformed — requirements_summary must be a dict"]

    atom_statuses = {}
    for atom in doc.get("atoms", []) if isinstance(doc.get("atoms"), list) else []:
        if isinstance(atom, dict):
            atom_statuses[atom.get("atom")] = atom.get("status")

    seen_ids: set = set()
    counts: dict[str, int] = {}
    for index, entry in enumerate(requirements):
        if not isinstance(entry, dict):
            problems.append(f"requirement[{index}]: entry malformed — must be an object")
            continue
        req_id = entry.get("requirement_id")
        label = req_id if isinstance(req_id, str) and req_id else f"requirement[{index}]"
        if not isinstance(req_id, str) or not req_id:
            problems.append(f"requirement[{index}]: missing or empty requirement_id")
        elif req_id in seen_ids:
            problems.append(f"{label}: duplicate requirement id — roll-up aggregation ambiguity")
        else:
            seen_ids.add(req_id)

        rollup = entry.get("validation_rollup")
        if rollup not in ROLLUP_STATUSES:
            problems.append(f"{label}: validation_rollup outside vocabulary: {rollup!r} — unknown/not_checkable must never be collapsed or invented")
        else:
            counts[rollup] = counts.get(rollup, 0) + 1

        linked = entry.get("linked_atoms")
        if not isinstance(linked, list):
            problems.append(f"{label}: linked_atoms missing or not a list")
            linked = []
        dangling = [name for name in linked if name not in atom_statuses]
        if dangling:
            problems.append(
                f"{label}: linked atoms absent from the artifact's atoms {dangling!r} — "
                "evidence chain inconsistent; dangling links must never read as satisfied"
            )
        if not linked and rollup != "not_established":
            problems.append(f"{label}: no linked clauses but roll-up is {rollup!r} — absent links must be not_established, never silently pass")
        if linked and rollup == "not_established":
            problems.append(f"{label}: linked atoms present but roll-up not_established — established evidence must not be hidden")

        # recomputed worst status across linked atoms (producer semantics:
        # not_checkable degrades to unknown before ranking)
        worst = "valid"
        for name in linked:
            status = atom_statuses.get(name)
            if status not in VALIDATION_ATOM_STATUSES:
                continue  # dangling/unknown atoms already reported above
            if status == "not_checkable":
                status = "unknown"
            if ROLLUP_RANK.get(status, 2) > ROLLUP_RANK.get(worst, 1):
                worst = status
        if rollup in ROLLUP_RANK and linked and ROLLUP_RANK[rollup] < ROLLUP_RANK[worst]:
            problems.append(
                f"{label}: validation_rollup {rollup!r} is cleaner than recomputed worst {worst!r} "
                "— requirement satisfaction must never be laundered upward"
            )

        approval_state = entry.get("approval_state")
        if approval_state is not None and approval_state not in APPROVAL_STATES_VOCABULARY:
            problems.append(
                f"{label}: approval_state outside vocabulary: {approval_state!r} — "
                "approval_state is producer-declared metadata only, never consumer-established approval"
            )
        traceability_status = entry.get("traceability_status")
        if traceability_status is not None and traceability_status not in REQUIREMENT_STATUSES_VOCABULARY:
            problems.append(f"{label}: traceability_status outside vocabulary: {traceability_status!r}")

    if req_summary.get("total") != len(requirements):
        problems.append(f"requirements_summary total inconsistent: {len(requirements)} entries but total {req_summary.get('total')!r}")
    for status_key, count in counts.items():
        if req_summary.get(status_key) != count:
            problems.append(f"requirements_summary inconsistency: {status_key} counted {count} but summary says {req_summary.get(status_key)!r}")
    counted_total = sum(v for k, v in req_summary.items() if k != "total" and isinstance(v, int))
    if counted_total != len(requirements):
        problems.append(f"requirements_summary status counts sum to {counted_total} but there are {len(requirements)} entries")
    return problems


def validate_spec_validation_doc(doc: dict) -> tuple[list[str], int, int]:
    """Structural consistency problems for a parsed spec-validation artifact.

    Returns (problems, atom_count, warning_count). Fail-closed controls:
    schema pinned; trust-boundary provenance present; statuses/bases inside
    vocabulary and never collapsed; findings inconsistent with a clean status;
    atom status cleaner than its worst check; summary consistent with content.

    Trust boundary: either the provenance note carries the explicit
    "not approval" boundary, or the provenance kind is historical_reconstruction
    — a strictly stronger downgrade label, since reconstruction evidence can
    never be read as approval either. Anything else fails closed.
    """
    problems: list[str] = []
    if doc.get("schema") != SCHEMA:
        problems.append("unexpected spec-validation schema — integrity violation")
    provenance = doc.get("validation_provenance") or {}
    note = provenance.get("note", "")
    if "not approval" not in note and provenance.get("kind") != "historical_reconstruction":
        problems.append("trust-boundary note missing — validation must never read as approval/adequacy/extraction fidelity")
    atoms = doc.get("atoms", [])
    if not atoms:
        problems.append("spec-validation artifact carries no atoms")
    counts: dict[str, int] = {}
    for atom in atoms if isinstance(atoms, list) else []:
        name = atom.get("atom", "?")
        status = atom.get("status")
        if status not in VALIDATION_ATOM_STATUSES:
            problems.append(f"{name}: atom status outside vocabulary: {status!r}")
        else:
            counts[status] = counts.get(status, 0) + 1
        checks = atom.get("checks", {})
        worst = "valid"
        for check_name, check in (checks.items() if isinstance(checks, dict) else []):
            cstatus = check.get("status")
            basis = check.get("basis")
            if cstatus not in VALIDATION_ATOM_STATUSES:
                problems.append(f"{name}.{check_name}: check status outside vocabulary: {cstatus!r}")
            elif STATUS_SEVERITY.get(cstatus, 0) > STATUS_SEVERITY.get(worst, 0):
                worst = cstatus
            if basis not in VALIDATION_CHECK_BASES:
                problems.append(f"{name}.{check_name}: basis outside vocabulary: {basis!r} — solver/deterministic distinction must not be collapsed")
            findings = check.get("findings", [])
            if findings and cstatus == "valid":
                problems.append(f"{name}.{check_name}: findings present but status valid — laundering evidence into clean")
        if status in VALIDATION_ATOM_STATUSES and STATUS_SEVERITY.get(worst, 0) > STATUS_SEVERITY.get(status, 0):
            problems.append(f"{name}: atom status {status!r} is cleaner than its worst check {worst!r} — warning/error must not be laundered upward")
    summary = doc.get("summary", {})
    if isinstance(summary, dict) and summary:
        for status_key, count in counts.items():
            if summary.get(status_key) != count:
                problems.append(f"summary inconsistency: {status_key} atoms counted {count} but summary says {summary.get(status_key)!r}")
        if summary.get("atoms") != len(atoms):
            problems.append("summary atom count inconsistent with artifact content")
    problems.extend(validate_requirement_rollup(doc))
    warning_count = counts.get("warning", 0)
    return problems, len(atoms) if isinstance(atoms, list) else 0, warning_count


def structural_detail(problems: list[str], atom_count: int, warning_count: int) -> str:
    if problems:
        return "; ".join(problems)
    return (
        f"spec-validation structural consistency validated: {atom_count} atoms, summary consistent, "
        f"statuses/bases inside vocabulary — warning visibility preserved ({warning_count} warning atoms are evidence, not failure); "
        "structural consistency only, never independent solver evidence"
    )
