"""Synthetic-fixture tests for refinement-candidates structural validation
(consumer-pilot#69) — pinned ahead of any vendored producer artifact.
No producer script execution, no solver execution, structural consistency only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from refinement_candidates_boundary import (  # noqa: E402
    CANDIDATE_KINDS,
    SCHEMA,
    validate_refinement_candidates_doc,
)

DIGEST = "a" * 64
BOUNDARY = (
    "refinement candidates are reviewable proposals only — never automatic rewrites, "
    "never approval, never evidence of implementation correctness or business adequacy"
)


def ref(kind="spec_validation_evidence"):
    return {"kind": kind, "path": "out/spec_validation.json", "sha256": DIGEST}


def candidate(kind="resolve_vacuity", clause="ensures", proposed=None, approval_state="unreviewed"):
    entry = {
        "atom": "alpha",
        "kind": kind,
        "clause": clause,
        "rationale": "solver-backed validation found vacuity evidence — human decision required",
        "proposed_clause_text": proposed,
        "expected_impact": "strengthens ensures toward intended behavior — never weakening",
        "approval": {"state": approval_state},
        "evidence_refs": [ref()],
    }
    return entry


def doc(candidates=None, **overrides):
    artifact = {
        "schema": SCHEMA,
        "created_at": "2026-12-03T00:00:00Z",
        "inputs": {"validation": {"path": "out/spec_validation.json", "sha256": DIGEST}},
        "candidates": candidates if candidates is not None else [candidate()],
        "generation_status": "complete",
        "generation_note": "candidates derived deterministically from evidence — review before any use",
        "boundary": BOUNDARY,
    }
    artifact.update(overrides)
    return artifact


def test_valid_synthetic_artifact_passes():
    assert validate_refinement_candidates_doc(doc()) == []


def test_all_kinds_valid_shapes():
    shapes = [
        candidate("strengthen_postcondition", "ensures", proposed="ensures result >= 0"),
        candidate("add_missing_precondition", "requires", proposed="requires x > 0"),
        candidate("resolve_vacuity", "ensures"),
        candidate("resolve_contradiction", "requires"),
        candidate("human_decision_required", None),
        candidate("solver_limitation_no_candidate", None),
    ]
    assert validate_refinement_candidates_doc(doc(shapes)) == []


def test_empty_candidates_list_valid():
    assert validate_refinement_candidates_doc(doc(candidates=[])) == []


def test_schema_drift_fails():
    assert any("schema" in p for p in validate_refinement_candidates_doc(doc(schema="other/v2")))


def test_not_dict_fails():
    assert validate_refinement_candidates_doc([]) == ["artifact is not an object"]


def test_kind_outside_vocabulary_fails():
    c = candidate()
    c["kind"] = "auto_fix"
    assert any("outside pinned vocabulary" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_kind_vocabulary_pinned():
    assert CANDIDATE_KINDS == frozenset({
        "strengthen_postcondition", "add_missing_precondition", "resolve_vacuity",
        "resolve_contradiction", "human_decision_required", "solver_limitation_no_candidate",
    })


def test_approval_must_be_exactly_unreviewed():
    for state in ("approved", "reviewed", "needs_review", "adopted"):
        c = candidate(approval_state=state)
        problems = validate_refinement_candidates_doc(doc([c]))
        assert any("exactly unreviewed" in p for p in problems), f"approval state {state!r} must fail closed"


def test_approval_missing_fails():
    c = candidate()
    del c["approval"]
    assert any("exactly unreviewed" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_approval_actor_smuggling_fails():
    c = candidate()
    c["approval"]["actor"] = "reviewer-bot"
    problems = validate_refinement_candidates_doc(doc([c]))
    assert any("approval.actor" in p for p in problems)


def test_nested_approval_smuggling_fails():
    c = candidate()
    c["metadata"] = {"approvalState": "approved"}
    assert any("approvalState" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_snake_case_smuggling_fails():
    c = candidate()
    c["approved_by"] = "someone"
    assert any("approved_by" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_deeply_nested_smuggling_fails():
    c = candidate()
    c["evidence_refs"][0]["verification"] = {"humanApproval": True}
    assert any("humanApproval" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_top_level_approval_field_fails():
    assert any("top-level approval-adjacent" in p for p in validate_refinement_candidates_doc(doc(approval={"state": "approved"})))


def test_top_level_adoption_adjacent_field_fails():
    assert any("top-level approval-adjacent" in p for p in validate_refinement_candidates_doc(doc(approved_count=3)))


def test_missing_rationale_fails():
    c = candidate()
    c["rationale"] = "  "
    assert any("missing rationale" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_missing_evidence_refs_fails():
    c = candidate()
    c["evidence_refs"] = []
    assert any("never free-text claims alone" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_vacuity_fabricated_clause_text_fails():
    c = candidate("resolve_vacuity", "ensures", proposed="ensures result == 42")
    problems = validate_refinement_candidates_doc(doc([c]))
    assert any("must not fabricate proposed clause text" in p for p in problems)


def test_contradiction_fabricated_clause_text_fails():
    c = candidate("resolve_contradiction", "requires", proposed="requires x != 0")
    assert any("must not fabricate" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_solver_limitation_edit_proposal_fails():
    c = candidate("solver_limitation_no_candidate", None, proposed="requires true")
    problems = validate_refinement_candidates_doc(doc([c]))
    assert any("solver limitation must never propose spec edits" in p for p in problems)


def test_solver_limitation_clause_named_acceptable_but_no_text():
    # solver limitation names no clause and proposes nothing — the honest shape
    c = candidate("solver_limitation_no_candidate", None)
    assert validate_refinement_candidates_doc(doc([c])) == []


def test_human_decision_automatic_resolution_fails():
    c = candidate("human_decision_required", None, proposed="ensures result > 0")
    problems = validate_refinement_candidates_doc(doc([c]))
    assert any("human decision" in p for p in problems)


def test_strengthen_postcondition_text_allowed_when_concrete():
    c = candidate("strengthen_postcondition", "ensures", proposed="ensures result >= 0")
    assert validate_refinement_candidates_doc(doc([c])) == []


def test_empty_proposed_text_fails():
    c = candidate("strengthen_postcondition", "ensures", proposed="  ")
    assert any("concrete text or be absent" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_clause_naming_required_for_resolve_kinds():
    c = candidate("resolve_vacuity", None)
    assert any("must name the affected clause" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_clause_outside_vocabulary_fails():
    c = candidate("resolve_vacuity", "invariant")
    assert any("must name the affected clause" in p for p in validate_refinement_candidates_doc(doc([c])))


def test_malformed_input_ref_fails():
    artifact = doc()
    artifact["inputs"]["validation"] = "out/spec_validation.json"
    assert any("digest-bound structures" in p for p in validate_refinement_candidates_doc(artifact))


def test_input_ref_bad_digest_fails():
    artifact = doc()
    artifact["inputs"]["validation"]["sha256"] = "not-a-digest"
    assert any("must pin exact bytes" in p for p in validate_refinement_candidates_doc(artifact))


def test_input_ref_missing_path_fails():
    artifact = doc()
    del artifact["inputs"]["validation"]["path"]
    assert any("must name their source" in p for p in validate_refinement_candidates_doc(artifact))


def test_malformed_evidence_ref_fails():
    c = candidate()
    c["evidence_refs"] = [{"kind": "spec_validation_evidence"}]
    problems = validate_refinement_candidates_doc(doc([c]))
    assert any("must pin exact bytes" in p for p in problems)
    assert any("must name their source" in p for p in problems)


def test_evidence_ref_uppercase_digest_fails():
    c = candidate()
    c["evidence_refs"][0]["sha256"] = "A" * 64
    assert any("must pin exact bytes" in p for p in validate_refinement_candidates_doc(doc([c]))), "canonical lowercase hex only"


def test_trust_boundary_removal_fails():
    artifact = doc(boundary=None)
    assert any("trust boundary missing" in p for p in validate_refinement_candidates_doc(artifact))


def test_trust_boundary_weakened_fails():
    artifact = doc(boundary="candidates are proposals for your consideration")
    assert any("trust boundary weakened" in p for p in validate_refinement_candidates_doc(artifact))


def test_generation_status_vocabulary():
    assert validate_refinement_candidates_doc(doc(generation_status="not_established", candidates=[])) == []
    assert any("generation_status outside vocabulary" in p for p in validate_refinement_candidates_doc(doc(generation_status="auto_applied")))


def test_candidates_not_list_fails():
    assert any("not a list" in p for p in validate_refinement_candidates_doc(doc(candidates={})))


def test_candidate_not_object_fails():
    assert any("is not an object" in p for p in validate_refinement_candidates_doc(doc(candidates=["x"])))


def test_no_overclaim_in_valid_boundary():
    # the honest boundary negates correctness/adequacy claims — present in the fixture
    assert validate_refinement_candidates_doc(doc()) == []


def test_absent_optional_inputs_key_backward_compatible():
    artifact = doc()
    del artifact["inputs"]
    assert validate_refinement_candidates_doc(artifact) == [], "inputs optional when candidates carry their own refs"
