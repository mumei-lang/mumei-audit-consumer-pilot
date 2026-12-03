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
