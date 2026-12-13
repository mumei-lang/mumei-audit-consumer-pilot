"""Consumer-side independent boundary validator for ``mumei.spec-refinement-decision/v0`` (Slice C).

Independent structural and trust-boundary validation written against the schema
contract in ``mumei/docs/analysis/2026-12-08-spec-refinement-automation-human-boundary.md``.
No producer scripts are executed and no solver is run.

Core consumer guarantees (fail-closed):
- ``auto_provisional`` records default to ``needs_human_review`` and are NEVER
  promotable to production acceptance or ``human_attested`` adequacy.
- Only the boolean ``allow_auto_provisional=True`` enables
  ``accepted_provisional_only``, still with
  ``requires_human_review=True`` and ``promotable_to_production_acceptance=False``.
- A record in ``auto_provisional`` decision mode cannot claim a human decision,
  a reviewer, or an external reference, regardless of its approval mode.
- Any tampered ``auto_provisional`` record claiming promotion, weakening,
  policy tradeoff, solver limitation, implementation bug, unverified vacuity,
  or ``decision_mode != "auto_provisional"`` fails closed as
  ``rejected_malformed``.
- ``human_approved`` requires ``decision_mode="human_required"``, a non-empty
  reviewer, a URI-shaped external reference, distinct before/after sha256
  digests, verified non-vacuity,
  satisfiable contract, ``adequacy_status == "human_attested"``, and
  ``promotable_to_production_acceptance == True``.
"""

from __future__ import annotations

import re
from typing import Any

SCHEMA = "mumei.spec-refinement-decision/v0"

DECISION_MODES = ("human_required", "auto_provisional")
APPROVAL_MODES = (
    "human_approved",
    "auto_provisional",
    "pending_human",
    "blocked_needs_human",
    "rejected",
)
ADEQUACY_STATUSES = ("not_established", "human_attested")
FAILURE_CLASSIFICATIONS = (
    "implementation_bug",
    "spec_error",
    "missing_assumption",
    "vacuous_or_weak_spec",
    "solver_limitation",
)
STRENGTH_RELATIONS = (
    "monotone_strengthening",
    "domain_narrowing_with_guard",
    "equivalent",
    "weakening",
    "incomparable",
    "policy_tradeoff",
    "not_checkable",
)
AUTO_PROVISIONAL_ALLOWED_RELATIONS = frozenset({
    "monotone_strengthening",
    "domain_narrowing_with_guard",
})
AUTO_PROVISIONAL_BLOCKED_CLASSIFICATIONS = frozenset({
    "implementation_bug",
    "solver_limitation",
})
REQUIRED_KEYS = frozenset({
    "schema",
    "atom",
    "before_spec_sha256",
    "after_spec_sha256",
    "failure_classification",
    "strength_relation",
    "vacuity_checked",
    "vacuous",
    "contract_satisfiable",
    "decision_mode",
    "approval_mode",
    "human_reviewer",
    "external_reference",
    "rationale",
    "block_reasons",
    "adequacy_status",
    "promotable_to_production_acceptance",
})

_SHA256_RE = re.compile(r"\A[0-9a-f]{64}\Z")
_URI_SCHEME_RE = re.compile(r"\A[a-zA-Z][a-zA-Z0-9+.-]*\Z")


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and bool(_SHA256_RE.fullmatch(value))


def _valid_external_reference(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    if any(ch.isspace() for ch in value) or ":" not in value:
        return False
    scheme, rest = value.split(":", 1)
    if not _URI_SCHEME_RE.match(scheme):
        return False
    if scheme.lower() in ("http", "https"):
        if not rest.startswith("//"):
            return False
        netloc = rest[2:].split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        return bool(netloc)
    return bool(rest.strip("/"))


def validate_decision_record(record: object) -> list[str]:
    """Fail-closed consumer validator for ``mumei.spec-refinement-decision/v0``."""
    problems: list[str] = []
    if not isinstance(record, dict):
        return ["decision record must be a JSON object"]

    for extra in sorted(set(record) - REQUIRED_KEYS, key=str):
        problems.append(f"unknown key {extra!r} — exact-key schema, fail closed")
    for missing in sorted(REQUIRED_KEYS - set(record), key=str):
        problems.append(f"missing required key {missing!r}")

    if record.get("schema") != SCHEMA:
        problems.append(f"schema must be {SCHEMA!r}")
    if not _is_nonempty_str(record.get("atom")):
        problems.append("atom must be a non-empty string")
    if not _is_sha256(record.get("before_spec_sha256")):
        problems.append("before_spec_sha256 must be a 64-hex sha256 digest")
    if not _is_sha256(record.get("after_spec_sha256")):
        problems.append("after_spec_sha256 must be a 64-hex sha256 digest")

    failure_classification = record.get("failure_classification")
    if not isinstance(failure_classification, str) or failure_classification not in FAILURE_CLASSIFICATIONS:
        problems.append(f"invalid failure_classification {failure_classification!r}")

    strength_relation = record.get("strength_relation")
    if not isinstance(strength_relation, str) or strength_relation not in STRENGTH_RELATIONS:
        problems.append(f"invalid strength_relation {strength_relation!r}")

    decision_mode = record.get("decision_mode")
    if not isinstance(decision_mode, str) or decision_mode not in DECISION_MODES:
        problems.append(f"invalid decision_mode {decision_mode!r}")

    approval_mode = record.get("approval_mode")
    if not isinstance(approval_mode, str) or approval_mode not in APPROVAL_MODES:
        problems.append(f"invalid approval_mode {approval_mode!r}")

    adequacy_status = record.get("adequacy_status")
    if not isinstance(adequacy_status, str) or adequacy_status not in ADEQUACY_STATUSES:
        problems.append(f"invalid adequacy_status {adequacy_status!r}")

    promotable = record.get("promotable_to_production_acceptance")
    if not isinstance(promotable, bool):
        problems.append("promotable_to_production_acceptance must be a boolean")

    if not isinstance(record.get("vacuity_checked"), bool):
        problems.append("vacuity_checked must be a boolean")
    if record.get("vacuous") is not None and not isinstance(record.get("vacuous"), bool):
        problems.append("vacuous must be a boolean or null")
    if record.get("contract_satisfiable") is not None and not isinstance(
        record.get("contract_satisfiable"), bool
    ):
        problems.append("contract_satisfiable must be a boolean or null")
    if not _is_nonempty_str(record.get("rationale")):
        problems.append("rationale must be a non-empty string")
    if not isinstance(record.get("block_reasons"), list) or not all(
        isinstance(item, str) for item in record.get("block_reasons", [])
    ):
        problems.append("block_reasons must be a list of strings")

    if record.get("human_reviewer") is not None and not _is_nonempty_str(record.get("human_reviewer")):
        problems.append("human_reviewer must be a non-empty string or null")
    if record.get("external_reference") is not None and not _valid_external_reference(
        record.get("external_reference")
    ):
        problems.append("external_reference must be a valid URI string or null")

    # mumei#1713 §2: provisional evidence cannot carry a human decision.
    if decision_mode == "auto_provisional":
        if approval_mode in ("human_approved", "rejected"):
            problems.append("human approval or rejection requires decision_mode='human_required'")
        if record.get("human_reviewer") is not None:
            problems.append("auto_provisional MUST NOT claim a human_reviewer")
        if record.get("external_reference") is not None:
            problems.append("auto_provisional MUST NOT claim an external_reference")

    if approval_mode == "auto_provisional":
        if decision_mode != "auto_provisional":
            problems.append("auto_provisional requires decision_mode='auto_provisional'")
        if record.get("before_spec_sha256") == record.get("after_spec_sha256"):
            problems.append("auto_provisional requires distinct before and after digests")
        if record.get("block_reasons") != []:
            problems.append("auto_provisional MUST NOT carry non-empty block_reasons")
        if promotable is not False:
            problems.append("auto_provisional MUST NOT set promotable_to_production_acceptance=True")
        if adequacy_status != "not_established":
            problems.append("auto_provisional MUST keep adequacy_status='not_established'")
        if not isinstance(strength_relation, str) or strength_relation not in AUTO_PROVISIONAL_ALLOWED_RELATIONS:
            problems.append(f"auto_provisional cannot carry strength_relation={strength_relation!r}")
        if (
            not isinstance(failure_classification, str)
            or failure_classification in AUTO_PROVISIONAL_BLOCKED_CLASSIFICATIONS
        ):
            problems.append(
                f"auto_provisional cannot carry failure_classification={failure_classification!r}"
            )
        if record.get("vacuity_checked") is not True or record.get("vacuous") is not False:
            problems.append("auto_provisional requires vacuity_checked=True and vacuous=False")
        if record.get("contract_satisfiable") is not True:
            problems.append("auto_provisional requires contract_satisfiable=True")
    elif approval_mode == "human_approved":
        if record.get("before_spec_sha256") == record.get("after_spec_sha256"):
            problems.append("human_approved requires distinct before and after digests")
        if record.get("block_reasons") != []:
            problems.append("human_approved MUST NOT carry non-empty block_reasons")
        if not _is_nonempty_str(record.get("human_reviewer")):
            problems.append("human_approved requires non-empty human_reviewer")
        if not _valid_external_reference(record.get("external_reference")):
            problems.append("human_approved requires valid URI external_reference")
        if record.get("vacuity_checked") is not True or record.get("vacuous") is not False:
            problems.append("human_approved requires vacuity_checked=True and vacuous=False")
        if record.get("contract_satisfiable") is not True:
            problems.append("human_approved requires contract_satisfiable=True")
        if adequacy_status != "human_attested":
            problems.append("human_approved requires adequacy_status='human_attested'")
        if promotable is not True:
            problems.append("human_approved requires promotable_to_production_acceptance=True")
    elif approval_mode in ("pending_human", "blocked_needs_human", "rejected"):
        if promotable is True:
            problems.append(f"{approval_mode} MUST NOT set promotable_to_production_acceptance=True")
        if adequacy_status != "not_established":
            problems.append(f"{approval_mode} MUST keep adequacy_status='not_established'")

    return problems


def recheck_decision_record(
    record: object,
    *,
    allow_auto_provisional: bool = False,
) -> dict[str, Any]:
    """Independent consumer acceptance verdict for a refinement decision record."""
    problems = validate_decision_record(record)
    if problems:
        return {
            "status": "rejected_malformed",
            "requires_human_review": True,
            "promotable_to_production_acceptance": False,
            "adequacy_status": "not_established",
            "problems": problems,
        }

    assert isinstance(record, dict)
    approval_mode = record["approval_mode"]
    if approval_mode == "human_approved":
        return {
            "status": "accepted_human_approved",
            "requires_human_review": False,
            "promotable_to_production_acceptance": True,
            "adequacy_status": "human_attested",
            "problems": [],
        }
    if approval_mode == "auto_provisional":
        return {
            "status": "accepted_provisional_only" if allow_auto_provisional is True else "needs_human_review",
            "requires_human_review": True,
            "promotable_to_production_acceptance": False,
            "adequacy_status": "not_established",
            "problems": [],
        }
    if approval_mode == "rejected":
        return {
            "status": "rejected",
            "requires_human_review": True,
            "promotable_to_production_acceptance": False,
            "adequacy_status": "not_established",
            "problems": [],
        }
    return {
        "status": "not_established",
        "requires_human_review": True,
        "promotable_to_production_acceptance": False,
        "adequacy_status": "not_established",
        "problems": [],
    }
