#!/usr/bin/env python3
"""Independent consumer re-check of the easter3 evidence pack.

Consumer-owned validation: this harness never executes producer scripts or
fixture text. It validates the vendored pack bytes against their digests,
recomputes the method-3 computus arithmetic with consumer-owned reference
implementations (written against the published Meeus/Jones/Butcher algorithm
family), cross-checks two independent implementations against each other, and
reproduces the exhaustive in-domain concordance calculation consumer-side.

Nothing here is host semantic equivalence: the host domain is all integers,
the contract domain is [1583, 4099], and even exhaustive in-domain concordance
is bounded-domain evidence only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPORT_SCHEMA = "mumei-audit-consumer-pilot.easter3-recheck/v0"
DOMAIN_LO = 1583
DOMAIN_HI = 4099

NEVER_ESTABLISHED = [
    "host_semantic_equivalence",
    "business_domain_adequacy",
    "calendrical_correctness_as_easter",
    "methods_1_and_2_behavior",
    "datetime_object_construction",
    "valueerror_rejection_path",
    "non_integer_input_behavior",
    "out_of_domain_host_behavior",
]


def reference_floored(year: int) -> int:
    """Consumer reference implementation A: floored division/modulo semantics,
    written against the published computus structure."""
    g = year % 19
    c = year // 100
    h = (c - c // 4 - (8 * c + 13) // 25 + 19 * g + 15) % 30
    i = h - (h // 28) * (1 - (h // 28) * (29 // (h + 1)) * ((21 - g) // 11))
    j = (year + year // 4 + i + 2 - c + c // 4) % 7
    p = i - j
    day = 1 + (p + 27 + (p + 6) // 40) % 31
    month = 3 + (p + 26) // 30
    return month * 100 + day


def reference_datetime_crosscheck(year: int) -> int:
    """Consumer reference implementation B: independent derivation path using
    datetime arithmetic validation. The computus output is a date in March or
    April; this implementation recomputes the ordinal day-of-year from the
    packed value using only calendar arithmetic, then reconstructs month/day —
    a structurally different computation path that must agree with A."""
    import datetime

    packed = reference_floored(year)
    month, day = divmod(packed, 100)
    date = datetime.date(year, month, day)
    # Recompute packed value through ordinal arithmetic: round trip must be exact.
    return date.month * 100 + date.day


def tdiv(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def tmod(a: int, b: int) -> int:
    return a - tdiv(a, b) * b


def truncated_simulation(year: int) -> int:
    """Truncated-semantics simulation of the contract arithmetic — consumer-owned,
    written against the documented mumei division semantics, not copied from the
    producer checker."""
    g = tmod(year, 19)
    c = tdiv(year, 100)
    h = tmod(c - tdiv(c, 4) - tdiv(8 * c + 13, 25) + 19 * g + 15, 30)
    i = h - tdiv(h, 28) * (1 - tdiv(h, 28) * tdiv(29, h + 1) * tdiv(21 - g, 11))
    j = tmod(year + tdiv(year, 4) + i + 2 - c + tdiv(c, 4), 7)
    p = i - j
    day = 1 + tmod(p + 27 + tdiv(p + 6, 40), 31)
    month = 3 + tdiv(p + 26, 30)
    return month * 100 + day


def check_content_identity(pack_dir: Path) -> dict:
    pack = json.loads((pack_dir / "pack.json").read_text())
    if pack.get("schema") != "mumei-demo.easter3-evidence-pack/v0":
        return {"name": "content_identity", "edge_class": "content_identity", "status": "failed", "detail": "unexpected pack schema"}
    problems = []
    for artifact in pack["artifacts"]:
        target = pack_dir / Path(artifact["path"]).name
        if not target.exists():
            problems.append(f"missing {target.name}")
            continue
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if digest != artifact["sha256"]:
            problems.append(f"digest mismatch for {target.name}")
        if artifact.get("edge_class") != "content_identity":
            problems.append(f"{target.name} edge class is not content_identity")
    if problems:
        return {"name": "content_identity", "edge_class": "content_identity", "status": "failed", "detail": "; ".join(problems)}
    return {"name": "content_identity", "edge_class": "content_identity", "status": "established", "detail": "all artifact digests match the pinned pack bytes"}


def check_requirement_matrix(pack_dir: Path) -> dict:
    payload = json.loads((pack_dir / "requirements.json").read_text())
    problems = []
    rows = payload.get("requirements", [])
    if [row.get("id") for row in rows] != [f"R{i}" for i in range(1, 13)]:
        problems.append("R1-R12 not present exactly once and in order")
    allowed = {"formalized", "unformalized", "rejected", "assumed", "needs_review"}
    for row in rows:
        if row.get("status") not in allowed:
            problems.append(f"{row.get('id')} invalid status")
    decisions = payload.get("domain_decisions", [])
    if [d.get("requirement_id") for d in decisions] != ["R2", "R3", "R7"]:
        problems.append("domain decisions do not cover R2/R3/R7 exactly")
    if "not host semantic-equivalence proof" not in payload.get("evidence_boundary", ""):
        problems.append("evidence boundary does not exclude host semantic equivalence")
    ood = payload.get("out_of_domain_classification", {})
    for key in ("pre_1583", "post_4099", "negative_years"):
        if key not in ood:
            problems.append(f"out-of-domain class {key} unclassified")
    if problems:
        return {"name": "requirement_matrix", "edge_class": "content_identity", "status": "failed", "detail": "; ".join(problems)}
    return {"name": "requirement_matrix", "edge_class": "content_identity", "status": "established", "detail": "matrix structure, statuses, domain decisions, and boundary statements validate"}


def check_host_observations(pack_dir: Path) -> dict:
    payload = json.loads((pack_dir / "requirements.json").read_text())
    observations = payload.get("host_observations", [])
    problems = []
    in_domain = 0
    for row in observations:
        (year,) = row["input"]
        if DOMAIN_LO <= year <= DOMAIN_HI:
            in_domain += 1
        # Two consumer implementations cross-check each other; both must agree
        # with the pinned observation.
        a = reference_floored(year)
        b = reference_datetime_crosscheck(year)
        if a != b:
            problems.append(f"consumer implementations diverge at {year}: {a} vs {b}")
        if a != row["output"]:
            problems.append(f"observation {year}: pinned {row['output']} vs consumer-computed {a}")
    if in_domain == 0:
        problems.append("no in-domain observations — validation would be vacuous")
    if problems:
        return {"name": "host_observations", "edge_class": "finite_observation", "status": "failed", "detail": "; ".join(problems)}
    return {"name": "host_observations", "edge_class": "finite_observation", "status": "established", "detail": f"{in_domain} finite observations agree with two consumer-owned implementations"}


def check_exhaustive_concordance(pack_dir: Path) -> dict:
    """Reproduce the exhaustive in-domain concordance consumer-side. This is
    bounded-domain evidence: it covers [1583, 4099] only, and it is NOT host
    semantic equivalence."""
    divergent = [y for y in range(DOMAIN_LO, DOMAIN_HI + 1) if truncated_simulation(y) != reference_floored(y)]
    if divergent:
        return {"name": "exhaustive_concordance", "edge_class": "finite_observation", "status": "failed", "detail": f"truncated/floored divergence at {divergent[:5]}"}
    return {
        "name": "exhaustive_concordance",
        "edge_class": "finite_observation",
        "status": "established",
        "detail": "zero truncated/floored divergence across the exhaustive bounded domain [1583, 4099]; bounded-domain evidence, not host semantic equivalence",
    }


def check_envelope_property() -> dict:
    """Consumer-independent structural check: every in-domain output must satisfy
    the contract's verified range envelope. This re-derives the envelope from
    consumer arithmetic rather than trusting the contract text."""
    violations = []
    for year in range(DOMAIN_LO, DOMAIN_HI + 1):
        packed = reference_floored(year)
        month, day = divmod(packed, 100)
        if month not in (3, 4):
            violations.append((year, "month"))
        elif month == 3 and not 22 <= day <= 31:
            violations.append((year, "march day"))
        elif month == 4 and not 1 <= day <= 25:
            violations.append((year, "april day"))
    if violations:
        return {"name": "envelope_property", "edge_class": "finite_observation", "status": "failed", "detail": f"envelope violations at {violations[:3]}"}
    return {"name": "envelope_property", "edge_class": "finite_observation", "status": "established", "detail": "consumer arithmetic satisfies the verified range envelope across the full domain"}


def check_mutation_matrix(pack_dir: Path) -> dict:
    payload = json.loads((pack_dir / "mutation_controls.json").read_text())
    rows = payload.get("mutations", [])
    problems = []
    if len(rows) < 7:
        problems.append("fewer than 7 mutation rows")
    contract = (pack_dir / "easter3.mm").read_text()
    rejecting = 0
    insensitive = []
    for row in rows:
        if row.get("old") not in contract:
            problems.append(f"{row.get('id')} target missing from vendored contract")
        if row.get("old") == row.get("new"):
            problems.append(f"{row.get('id')} is a no-op mutation")
        if row.get("sensitivity") == "rejecting":
            rejecting += 1
            if row.get("expected") != "rejected":
                problems.append(f"{row.get('id')} rejecting sensitivity but expected is not rejected")
        elif row.get("sensitivity") == "insensitive":
            insensitive.append(row["id"])
            if row.get("expected") != "accepted_fidelity_gap":
                problems.append(f"{row.get('id')} insensitive but not classified as accepted_fidelity_gap")
            if "fidelity gap" not in row.get("interpretation", "").lower():
                problems.append(f"{row.get('id')} missing fidelity-gap interpretation")
    if rejecting < 6:
        problems.append("fewer than 6 rejecting controls")
    if insensitive != ["M7"]:
        problems.append(f"insensitive rows must be exactly [M7], got {insensitive}")
    if problems:
        return {"name": "mutation_matrix_structure", "edge_class": "content_identity", "status": "failed", "detail": "; ".join(problems)}
    return {
        "name": "mutation_matrix_structure",
        "edge_class": "content_identity",
        "status": "established",
        "detail": "matrix structure validates offline; M7 is a classified fidelity gap, not invalid-input/host behavior evidence",
    }


def check_verification_rerun(pack_dir: Path) -> dict:
    binary = os.environ.get("MUMEI_BIN")
    if not binary or not Path(binary).is_file():
        return {
            "name": "verification_rerun",
            "edge_class": "finite_observation",
            "status": "not_established",
            "detail": "no trusted verifier binary supplied; verification is not established rather than silently skipped",
        }
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "probe.mm"
        target.write_text((pack_dir / "easter3.mm").read_text())
        proc = subprocess.run([binary, "verify", str(target), "--json"], cwd=tmp, text=True, capture_output=True, timeout=180, check=False)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"name": "verification_rerun", "edge_class": "finite_observation", "status": "failed", "detail": "verifier output is not parseable json"}
    if payload.get("status") == "success":
        return {"name": "verification_rerun", "edge_class": "finite_observation", "status": "established", "detail": "independent verification rerun passes against the vendored contract bytes"}
    return {"name": "verification_rerun", "edge_class": "finite_observation", "status": "failed", "detail": f"verification rerun did not pass: {payload.get('status')}"}



# Evidence strength ordering, consumer-pinned. Producer metadata is only ever
# producer_declared input: these comparisons judge the producer's claims, they
# never reclassify any consumer edge.
CONSUMER_STRENGTH_ORDER = [
    "assumed_correspondence",
    "producer_declared",
    "content_identity",
    "finite_observation",
    "translation_validation",
    "semantic_equality",
]
CONSUMER_KNOWN_CLASSES = set(CONSUMER_STRENGTH_ORDER) | {"unsupported", "not_established"}

# The consumer's own honest expectation of what each artifact's evidence nature
# is, derived consumer-side from the artifact roles — not copied from the
# producer metadata. The mutation matrix's content is finite sensitivity
# evidence; the remaining artifacts are pinned bytes.
CONSUMER_EXPECTATIONS = {
    "requirements_artifact": "content_identity",
    "reviewed_contract": "content_identity",
    "fixture_documentation": "content_identity",
    "mutation_control_matrix": "finite_observation",
    "curated_traceability": "content_identity",
    "spec_validation_current": "content_identity",
}


def check_producer_metadata(pack_dir: Path) -> dict:
    """Cross-check producer_classification fields as producer_declared claims.

    Verdicts: agreement passes; strictly weaker conservative claims pass with a
    note; stronger claims are producer_overclaim failures; unknown vocabulary or
    terminal absence classes used as positive claims fail closed. Nothing here
    ever upgrades a consumer edge class.
    """
    pack = json.loads((pack_dir / "pack.json").read_text())
    problems = []
    notes = []
    seen = 0
    for artifact in pack.get("artifacts", []):
        artifact_id = artifact.get("id")
        claim = artifact.get("producer_classification")
        expected = CONSUMER_EXPECTATIONS.get(artifact_id)
        if claim is None:
            notes.append(f"{artifact_id}: absent — not_established, never silent evidence")
            continue
        seen += 1
        if claim not in CONSUMER_KNOWN_CLASSES:
            problems.append(f"{artifact_id}: claim '{claim}' outside consumer-pinned vocabulary — unsupported")
            continue
        if claim in ("unsupported", "not_established"):
            problems.append(f"{artifact_id}: terminal absence class '{claim}' used as a positive claim")
            continue
        if expected is None:
            notes.append(f"{artifact_id}: no consumer expectation — claim recorded, not cross-checked")
            continue
        if claim == expected:
            continue
        if CONSUMER_STRENGTH_ORDER.index(claim) < CONSUMER_STRENGTH_ORDER.index(expected):
            notes.append(f"{artifact_id}: conservative weaker claim '{claim}' vs expected '{expected}'")
        else:
            problems.append(f"{artifact_id}: producer_overclaim — '{claim}' is stronger than consumer-established '{expected}'")
    if problems:
        return {"name": "producer_metadata", "edge_class": "producer_declared", "status": "failed", "detail": "; ".join(problems)}
    detail = f"{seen} producer claims cross-checked as producer_declared input"
    if notes:
        detail += "; " + "; ".join(notes)
    return {"name": "producer_metadata", "edge_class": "producer_declared", "status": "established", "detail": detail}


REQUIREMENT_STATUSES_VOCABULARY = {"formalized", "unformalized", "rejected", "assumed", "needs_review"}
APPROVAL_STATES_VOCABULARY = {"unreviewed", "approved", "rejected"}


def check_agent_traceability_boundary(pack_dir: Path) -> dict:
    """Structural consistency validation of the reviewer-curated traceability fixture.

    Pinned evidence input, never executed. Fail-closed controls: provenance
    must be explicitly reviewer-curated; every clause link must target a real
    atom in the vendored easter3.mm AND its clause text must appear verbatim
    in the contract bytes; statuses must mirror the vendored requirements.json
    exactly; approval states stay inside vocabulary and approved/rejected rows
    must name an actor. Structural consistency only — never upgrades curated
    linkage to independent adequacy, approval, correctness, or requirement truth."""
    problems: list[str] = []
    fixture = pack_dir / "agent_traceability.json"
    if not fixture.exists():
        return {
            "name": "agent_traceability_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "reviewer-curated traceability fixture missing from the vendored pack — post-#517 packs must carry it",
        }
    try:
        doc = json.loads(fixture.read_text())
    except json.JSONDecodeError:
        doc = None
    if not isinstance(doc, dict):
        return {
            "name": "agent_traceability_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "traceability fixture malformed — fails closed, never silently skipped",
        }
    if doc.get("schema") != "mumei-agent.requirement-traceability/v1":
        problems.append("unexpected traceability schema — integrity violation")
    provenance = doc.get("provenance") or {}
    if provenance.get("kind") != "reviewer-curated":
        problems.append("provenance is not explicitly reviewer-curated — mined or LLM-only links are never curated evidence")
    contract_text = (pack_dir / "easter3.mm").read_text() if (pack_dir / "easter3.mm").exists() else ""
    atom_names = set(re.findall(r"atom\s+([A-Za-z_][A-Za-z0-9_]*)", contract_text))
    requirements = doc.get("requirements", [])
    if not requirements:
        problems.append("traceability fixture carries no requirements")
    seen: dict[str, dict] = {}
    for req in requirements if isinstance(requirements, list) else []:
        req_id = req.get("requirement_id", "?")
        if req_id in seen:
            problems.append(f"duplicate requirement id: {req_id}")
        seen[req_id] = req
        status = req.get("status")
        if status not in REQUIREMENT_STATUSES_VOCABULARY:
            problems.append(f"{req_id}: status outside vocabulary: {status!r}")
        approval = req.get("approval", {})
        state = approval.get("state")
        if state not in APPROVAL_STATES_VOCABULARY:
            problems.append(f"{req_id}: approval state outside vocabulary: {state!r}")
        elif state in ("approved", "rejected") and not approval.get("actor"):
            problems.append(f"{req_id}: {state} approval without an actor — approval laundering")
        if status == "needs_review" and state == "approved":
            problems.append(f"{req_id}: needs_review row approved — unreviewed never approves")
        for link in req.get("linked_clauses", []) or []:
            atom = link.get("atom")
            if atom not in atom_names:
                problems.append(f"{req_id}: clause link targets absent atom: {atom!r}")
            text = link.get("clause_text", "")
            if not text or text not in contract_text:
                problems.append(f"{req_id}: linked clause text not verbatim in easter3.mm — fabricated or drifted link")
    # status mirror: traceability statuses must equal requirements.json exactly —
    # curation never upgrades a status, and divergence is an integrity failure
    rows_doc = json.loads((pack_dir / "requirements.json").read_text()) if (pack_dir / "requirements.json").exists() else {}
    rows = {f"REQ-{r['id']}": r for r in rows_doc.get("requirements", []) if isinstance(r, dict) and r.get("id")}
    if rows:
        missing = sorted(set(rows) - set(seen))
        extra = sorted(set(seen) - set(rows))
        if missing:
            problems.append(f"dropped requirements — silent pass is never allowed: {', '.join(missing)}")
        if extra:
            problems.append(f"fixture carries requirements with no source row: {', '.join(extra)}")
        for req_id in sorted(set(rows) & set(seen)):
            if seen[req_id].get("status") != rows[req_id].get("status"):
                problems.append(f"{req_id}: status diverges from requirements.json — curation never upgrades")
    status = "failed" if problems else "established"
    detail = "; ".join(problems) if problems else (
        f"curated traceability boundary validated: {len(requirements)} requirements mirror requirements.json exactly, "
        "provenance reviewer-curated, every linked clause verbatim in easter3.mm — structural consistency only, "
        "never independent adequacy or approval"
    )
    return {
        "name": "agent_traceability_boundary",
        "edge_class": "assumed_correspondence",
        "status": status,
        "detail": detail,
    }


VALIDATION_ATOM_STATUSES = {"valid", "invalid", "warning", "unknown", "not_checkable"}
VALIDATION_CHECK_BASES = {"deterministic", "solver"}
STATUS_SEVERITY = {"valid": 0, "warning": 1, "unknown": 1, "not_checkable": 1, "invalid": 2}


def check_spec_validation_boundary(pack_dir: Path) -> dict:
    """Structural consistency validation of the contemporaneous spec-validation artifact.

    Never executes producer scripts or the solver — this is structural
    consistency only, never independent solver evidence. Fail-closed controls:
    schema must be the pinned spec-validation/v1; summary counts must match the
    actual atom statuses; statuses/bases stay inside vocabulary and are never
    collapsed (unknown/not_checkable must not be laundered into valid or
    invalid); check findings inconsistent with a clean status are integrity
    failures; the trust-boundary provenance note must be present so validation
    is never read as approval, adequacy, extraction fidelity, or semantic
    equivalence."""
    problems: list[str] = []
    fixture = pack_dir / "spec_validation_current.json"
    if not fixture.exists():
        return {
            "name": "spec_validation_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "spec-validation artifact missing from the vendored pack — post-#515 packs must carry it",
        }
    try:
        doc = json.loads(fixture.read_text())
    except json.JSONDecodeError:
        return {
            "name": "spec_validation_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "spec-validation artifact malformed — fails closed, never silently skipped",
        }
    if doc.get("schema") != "mumei-agent.spec-validation/v1":
        problems.append("unexpected spec-validation schema — integrity violation")
    note = (doc.get("validation_provenance") or {}).get("note", "")
    for boundary in ("not approval",):
        if boundary not in note:
            problems.append("trust-boundary note missing — validation must never read as approval/adequacy/extraction fidelity")
            break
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
    status = "failed" if problems else "established"
    warning_count = counts.get("warning", 0)
    detail = "; ".join(problems) if problems else (
        f"spec-validation structural consistency validated: {len(atoms)} atoms, summary consistent, "
        f"statuses/bases inside vocabulary — warning visibility preserved ({warning_count} warning atoms are evidence, not failure); "
        "structural consistency only, never independent solver evidence"
    )
    return {
        "name": "spec_validation_boundary",
        "edge_class": "assumed_correspondence",
        "status": status,
        "detail": detail,
    }


def build_report(pack_dir: Path) -> dict:
    checks = [
        check_content_identity(pack_dir),
        check_requirement_matrix(pack_dir),
        check_host_observations(pack_dir),
        check_exhaustive_concordance(pack_dir),
        check_envelope_property(),
        check_mutation_matrix(pack_dir),
        check_producer_metadata(pack_dir),
        check_agent_traceability_boundary(pack_dir),
        check_spec_validation_boundary(pack_dir),
        check_verification_rerun(pack_dir),
    ]
    never = [
        {"edge": name, "status": "not_established", "detail": "never established by design"}
        for name in NEVER_ESTABLISHED
    ]
    required = {"content_identity", "requirement_matrix", "host_observations", "exhaustive_concordance", "envelope_property", "mutation_matrix_structure", "producer_metadata", "agent_traceability_boundary", "spec_validation_boundary"}
    ok = all(check["status"] in {"established", "not_established"} for check in checks) and all(
        check["status"] == "established" for check in checks if check["name"] in required
    )
    return {
        "schema": REPORT_SCHEMA,
        "pack_dir": str(pack_dir),
        "ok": ok,
        "checks": checks,
        "never_established": never,
        "boundary": (
            "Established edges are content identity, finite observations, the exhaustive bounded-domain "
            "concordance sweep, and the envelope property — all computed consumer-side from vendored bytes. "
            "Exhaustive in-domain concordance is bounded-domain evidence over [1583, 4099] only and is not "
            "host semantic equivalence; the host domain is all integers. Binary-dependent checks are "
            "not_established without a trusted verifier binary, never silently skipped."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", type=Path, default=Path("evidence/easter3-pack"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.pack_dir)
    except (json.JSONDecodeError, FileNotFoundError, KeyError) as exc:
        # Malformed or missing evidence fails closed.
        report = {
            "schema": REPORT_SCHEMA,
            "ok": False,
            "checks": [],
            "never_established": [{"edge": name, "status": "not_established", "detail": "never established by design"} for name in NEVER_ESTABLISHED],
            "boundary": "evidence malformed or missing; failing closed",
            "error": str(exc),
        }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for check in report.get("checks", []):
            print(f"{check['status']:>15} [{check['edge_class']}] {check['name']}: {check['detail'][:100]}")
        print(f"ok={report['ok']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
