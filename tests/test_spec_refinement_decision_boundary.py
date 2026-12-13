"""Consumer boundary tests for mumei.spec-refinement-decision/v0 (Slice C)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spec_refinement_decision_boundary import (  # noqa: E402
    SCHEMA,
    recheck_decision_record,
    validate_decision_record,
)

_BEFORE = "1" * 64
_AFTER = "2" * 64


def _base_auto_provisional() -> dict:
    return {
        "schema": SCHEMA,
        "atom": "split_cents",
        "before_spec_sha256": _BEFORE,
        "after_spec_sha256": _AFTER,
        "failure_classification": "missing_assumption",
        "strength_relation": "domain_narrowing_with_guard",
        "vacuity_checked": True,
        "vacuous": False,
        "contract_satisfiable": True,
        "decision_mode": "auto_provisional",
        "approval_mode": "auto_provisional",
        "human_reviewer": None,
        "external_reference": None,
        "rationale": "Explicit non-zero divisor guard from counterexample",
        "block_reasons": [],
        "adequacy_status": "not_established",
        "promotable_to_production_acceptance": False,
    }


def _base_human_approved() -> dict:
    return {
        "schema": SCHEMA,
        "atom": "split_cents",
        "before_spec_sha256": _BEFORE,
        "after_spec_sha256": _AFTER,
        "failure_classification": "spec_error",
        "strength_relation": "policy_tradeoff",
        "vacuity_checked": True,
        "vacuous": False,
        "contract_satisfiable": True,
        "decision_mode": "human_required",
        "approval_mode": "human_approved",
        "human_reviewer": "AkiraTamai",
        "external_reference": "https://github.com/mumei-lang/mumei-demo/issues/582#issuecomment-1",
        "rationale": "Domain owner selected floor rounding",
        "block_reasons": [],
        "adequacy_status": "human_attested",
        "promotable_to_production_acceptance": True,
    }


def test_auto_provisional_defaults_to_needs_human_review() -> None:
    record = _base_auto_provisional()
    assert validate_decision_record(record) == []

    default_verdict = recheck_decision_record(record)
    assert default_verdict["status"] == "needs_human_review"
    assert default_verdict["requires_human_review"] is True
    assert default_verdict["promotable_to_production_acceptance"] is False
    assert default_verdict["adequacy_status"] == "not_established"

    opt_in_verdict = recheck_decision_record(record, allow_auto_provisional=True)
    assert opt_in_verdict["status"] == "accepted_provisional_only"
    assert opt_in_verdict["requires_human_review"] is True
    assert opt_in_verdict["promotable_to_production_acceptance"] is False


@pytest.mark.parametrize("opt_in", ["false", "true", 1, {"enabled": True}])
def test_provisional_iteration_requires_boolean_opt_in(opt_in: object) -> None:
    verdict = recheck_decision_record(_base_auto_provisional(), allow_auto_provisional=opt_in)
    assert verdict["status"] == "needs_human_review"
    assert verdict["requires_human_review"] is True
    assert verdict["promotable_to_production_acceptance"] is False


@pytest.mark.parametrize("relation", ["policy_tradeoff", "weakening"])
def test_human_approved_is_accepted_independently(relation: str) -> None:
    record = _base_human_approved()
    record["strength_relation"] = relation
    assert validate_decision_record(record) == []

    verdict = recheck_decision_record(record)
    assert verdict["status"] == "accepted_human_approved"
    assert verdict["requires_human_review"] is False
    assert verdict["promotable_to_production_acceptance"] is True
    assert verdict["adequacy_status"] == "human_attested"


@pytest.mark.parametrize("allow_auto_provisional", [False, True])
@pytest.mark.parametrize("relation", ["domain_narrowing_with_guard", "weakening"])
def test_mixed_auto_and_human_approval_is_rejected(
    allow_auto_provisional: bool, relation: str,
) -> None:
    record = dict(_base_human_approved(), decision_mode="auto_provisional", strength_relation=relation)
    assert "human approval or rejection requires decision_mode='human_required'" in validate_decision_record(record)

    verdict = recheck_decision_record(record, allow_auto_provisional=allow_auto_provisional)
    assert verdict["status"] == "rejected_malformed"
    assert verdict["requires_human_review"] is True
    assert verdict["promotable_to_production_acceptance"] is False
    assert verdict["adequacy_status"] == "not_established"


@pytest.mark.parametrize(
    "claims",
    [
        {"approval_mode": "rejected"},
        {"approval_mode": "pending_human", "human_reviewer": "example-reviewer"},
        {"approval_mode": "blocked_needs_human", "external_reference": "https://example.invalid/review"},
        {"human_decision": "approved"},
        {"approval_mode": "blocked_needs_human", "adequacy_status": "human_attested"},
        {"approval_mode": "pending_human", "promotable_to_production_acceptance": True},
        {"HumanApproval": True},
        {"human-approval": True},
        {"approval_mode": "HUMAN_APPROVED"},
        {"decision_mode": "AUTO_PROVISIONAL"},
        {"decision_mode": {}},
        {"approval_mode": {"human_approved": True}},
        {"block_reasons": [{"review": [{"HumanApproved": True}]}]},
    ],
    ids=[
        "rejected", "reviewer", "reference", "unknown-key", "adequacy", "production",
        "camel-case-key", "hyphenated-key", "upper-case-approval", "upper-case-mode",
        "object-mode", "object-approval", "nested-approval",
    ],
)
def test_alternate_approval_claims_in_auto_mode_are_rejected(claims: dict) -> None:
    record = dict(_base_auto_provisional(), **claims)

    verdict = recheck_decision_record(record, allow_auto_provisional=True)
    assert verdict["status"] == "rejected_malformed"
    assert verdict["requires_human_review"] is True
    assert verdict["promotable_to_production_acceptance"] is False
    assert verdict["adequacy_status"] == "not_established"


def test_auto_weakening_record_can_report_a_block_but_cannot_be_accepted() -> None:
    record = dict(
        _base_auto_provisional(),
        approval_mode="blocked_needs_human",
        strength_relation="weakening",
        block_reasons=["spec weakening is forbidden in auto_provisional mode"],
    )
    assert validate_decision_record(record) == []
    verdict = recheck_decision_record(record, allow_auto_provisional=True)
    assert verdict["status"] == "not_established"
    assert verdict["requires_human_review"] is True
    assert verdict["promotable_to_production_acceptance"] is False


def test_tampered_auto_provisional_promotions_fail_closed() -> None:
    base = _base_auto_provisional()
    for mutation in (
        {"promotable_to_production_acceptance": True},
        {"adequacy_status": "human_attested"},
        {"strength_relation": "weakening"},
        {"strength_relation": "policy_tradeoff"},
        {"failure_classification": "solver_limitation"},
        {"failure_classification": "implementation_bug"},
        {"decision_mode": "human_required"},
        {"human_reviewer": "spoofed"},
        {"external_reference": "https://example.com/pr/1"},
        {"vacuous": True},
        {"vacuity_checked": False},
        {"after_spec_sha256": _BEFORE},
    ):
        tampered = {**base, **mutation}
        verdict = recheck_decision_record(tampered, allow_auto_provisional=True)
        assert verdict["status"] == "rejected_malformed", f"mutation {mutation!r} was not rejected"
        assert verdict["promotable_to_production_acceptance"] is False


def test_tampered_human_approved_and_unhashable_fields_fail_closed() -> None:
    base = _base_human_approved()
    for mutation in (
        {"human_reviewer": None},
        {"external_reference": "not-a-uri"},
        {"promotable_to_production_acceptance": False},
        {"adequacy_status": "not_established"},
        {"strength_relation": ["monotone_strengthening"]},
        {"failure_classification": {"nested": True}},
        {"after_spec_sha256": _BEFORE + "\n"},
        {"block_reasons": ["unresolved blocker"]},
    ):
        tampered = {**base, **mutation}
        verdict = recheck_decision_record(tampered)
        assert verdict["status"] == "rejected_malformed", f"mutation {mutation!r} was not rejected"

    pending = {
        **_base_auto_provisional(),
        "decision_mode": "human_required",
        "approval_mode": "pending_human",
        "human_reviewer": {"approved": True},
        "external_reference": {"url": "https://example.com"},
    }
    assert recheck_decision_record(pending)["status"] == "rejected_malformed"
    assert recheck_decision_record({**_base_auto_provisional(), "block_reasons": ["blocked"]}, allow_auto_provisional=True)["status"] == "rejected_malformed"
    assert recheck_decision_record({**_base_auto_provisional(), "after_spec_sha256": _BEFORE + "\n"}, allow_auto_provisional=True)["status"] == "rejected_malformed"
