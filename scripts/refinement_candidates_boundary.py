"""Consumer-side structural validation of spec-refinement-candidates artifacts
(consumer-pilot#69).

Independent structural semantics for ``mumei-agent.spec-refinement-candidates/v1``
artifacts, pinned ahead of any vendored producer emission — synthetic fixtures
only. This is structural consistency only: no producer scripts are executed,
no solver is run, and nothing here is independent solver evidence, approval,
business adequacy, extraction fidelity, or semantic equivalence.

The consumer rules mirror the producer artifact's documented contract but are
written independently against the schema, so a producer artifact that drifts
from its own contract fails closed here instead of passing as unexamined
self-report.
"""
from __future__ import annotations

import re

SCHEMA = "mumei-agent.spec-refinement-candidates/v1"

CANDIDATE_KINDS = frozenset({
    "strengthen_postcondition",
    "add_missing_precondition",
    "resolve_vacuity",
    "resolve_contradiction",
    "human_decision_required",
    "solver_limitation_no_candidate",
})

GENERATION_STATUSES = {"complete", "not_established"}

# Kinds that must never carry proposed clause text. Vacuity/contradiction
# resolution is a human decision about which clause is wrong — fabricating
# text would be an automatic rewrite in disguise. Solver limitations are
# checkability absence, never specification defects, so they never propose
# spec edits. Counterexample-derived human-decision entries likewise must
# not auto-resolve.
KINDS_NEVER_PROPOSING_TEXT = {
    "resolve_vacuity",
    "resolve_contradiction",
    "solver_limitation_no_candidate",
    "human_decision_required",
}

# Kinds that locate a clause. Human-decision entries may name one optionally;
# solver-limitation entries name none (there is no spec defect to locate).
CLAUSE_NAMING_KINDS = {
    "resolve_contradiction",
    "resolve_vacuity",
    "add_missing_precondition",
    "strengthen_postcondition",
}

CLAUSE_VOCABULARY = {"requires", "ensures"}

# Overclaim vocabulary that must never appear as an affirmative claim in the
# trust boundary. The boundary text is allowed to *negate* these; a boundary
# that drops the negations, or asserts any of them, fails closed.
BOUNDARY_REQUIRED_NEGATIONS = ("never automatic", "never approval")

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _approval_smuggling_paths(node: object, prefix: str = "") -> list[str]:
    """Approval-adjacent keys anywhere inside a candidate entry.

    A key is approval-adjacent when its lowercase form contains ``approv`` —
    covering camelCase, snake_case, and nested spellings regardless of case
    or separators. The canonical ``approval`` object is the single exception,
    but inside it only ``state`` is permitted: deeper keys are smuggling.
    """
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            location = f"{prefix}.{key}" if prefix else str(key)
            if key == "approval" and not prefix:
                if isinstance(value, dict):
                    for inner in value:
                        if inner != "state":
                            found.append(f"approval.{inner}")
                continue
            if "approv" in str(key).lower():
                found.append(location)
            found.extend(_approval_smuggling_paths(value, location))
    elif isinstance(node, list):
        for position, inner in enumerate(node):
            found.extend(_approval_smuggling_paths(inner, f"{prefix}[{position}]"))
    return found


def _ref_problems(ref: object, label: str) -> list[str]:
    """Digest-bound reference shape: path string plus lowercase sha256 hex."""
    problems: list[str] = []
    if not isinstance(ref, dict):
        return [f"{label} is not an object — evidence references must be digest-bound structures"]
    path = ref.get("path")
    digest = ref.get("sha256")
    if not isinstance(path, str) or not path:
        problems.append(f"{label} missing path — evidence references must name their source")
    if not isinstance(digest, str) or not SHA256_RE.match(digest):
        problems.append(f"{label} sha256 malformed — evidence references must pin exact bytes")
    return problems


def validate_refinement_candidates_doc(doc: object) -> list[str]:
    """Structural fail-closed validation of a refinement-candidates artifact.

    Approval fabrication, kind/schema drift, fabricated clause text,
    solver-limitation edit proposals, malformed digest references, and
    trust-boundary removal are all structural failures.
    """
    if not isinstance(doc, dict):
        return ["artifact is not an object"]
    problems: list[str] = []

    if doc.get("schema") != SCHEMA:
        problems.append("unexpected refinement-candidates schema — integrity violation")

    for key in doc:
        if key != "candidates" and "approv" in str(key).lower():
            problems.append(f"top-level approval-adjacent field {key!r} forbidden — candidates are never approval or adoption")

    boundary = doc.get("boundary")
    if not isinstance(boundary, str) or not boundary.strip():
        problems.append("trust boundary missing — candidates must never read as automatic rewrite or approval")
    else:
        lowered = boundary.lower()
        for negation in BOUNDARY_REQUIRED_NEGATIONS:
            if negation not in lowered:
                problems.append(f"trust boundary weakened — required negation {negation!r} absent")

    generation_status = doc.get("generation_status")
    if generation_status is not None and generation_status not in GENERATION_STATUSES:
        problems.append(f"generation_status outside vocabulary: {generation_status!r}")

    inputs = doc.get("inputs")
    if inputs is not None:
        if not isinstance(inputs, dict):
            problems.append("inputs malformed — input references must be a digest-bound object map")
        else:
            for input_name, ref in inputs.items():
                problems.extend(_ref_problems(ref, f"inputs.{input_name}"))

    candidates = doc.get("candidates")
    if not isinstance(candidates, list):
        problems.append("candidates missing or not a list")
        return problems

    for index, entry in enumerate(candidates):
        label = f"candidates[{index}]"
        if not isinstance(entry, dict):
            problems.append(f"{label} is not an object")
            continue
        kind = entry.get("kind")
        if kind not in CANDIDATE_KINDS:
            problems.append(f"{label} kind {kind!r} outside pinned vocabulary")

        approval = entry.get("approval")
        if not isinstance(approval, dict) or approval.get("state") != "unreviewed":
            problems.append(f"{label} approval must be exactly unreviewed — fabricated or adopted review is forbidden")
        for smuggled in _approval_smuggling_paths(entry):
            problems.append(f"{label} approval-adjacent field {smuggled!r} forbidden — approval/adoption smuggling fails closed")

        rationale = entry.get("rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            problems.append(f"{label} missing rationale — reviewable proposals must carry their reasoning")

        refs = entry.get("evidence_refs")
        if not isinstance(refs, list) or not refs:
            problems.append(f"{label} requires evidence references — never free-text claims alone")
        elif isinstance(refs, list):
            for position, ref in enumerate(refs):
                problems.extend(_ref_problems(ref, f"{label}.evidence_refs[{position}]"))

        clause = entry.get("clause")
        if kind in CLAUSE_NAMING_KINDS and clause not in CLAUSE_VOCABULARY:
            problems.append(f"{label} kind {kind!r} must name the affected clause (requires/ensures)")

        proposed = entry.get("proposed_clause_text")
        if kind in KINDS_NEVER_PROPOSING_TEXT and proposed is not None:
            if kind == "solver_limitation_no_candidate":
                problems.append(f"{label} solver limitation must never propose spec edits — checkability absence is not a specification defect")
            elif kind == "human_decision_required":
                problems.append(f"{label} counterexample-derived entries require human decision — automatic resolution text forbidden")
            else:
                problems.append(f"{label} kind {kind!r} must not fabricate proposed clause text — resolution is a human decision")
        if proposed is not None and (not isinstance(proposed, str) or not proposed.strip()):
            problems.append(f"{label} proposed_clause_text present but empty — a proposal must carry concrete text or be absent")

    return problems
