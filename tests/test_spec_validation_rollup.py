"""Synthetic-fixture tests for requirement roll-up structural validation
(consumer-pilot#67) — generic shared-module semantics, no vendored artifacts,
no producer script execution, no solver execution."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from spec_validation_boundary import (  # noqa: E402
    APPROVAL_STATES_VOCABULARY,
    REQUIREMENT_STATUSES_VOCABULARY,
    ROLLUP_STATUSES,
    validate_requirement_rollup,
    validate_spec_validation_doc,
)


def atom(name, status):
    return {"atom": name, "status": status}


def base_doc(atoms=None):
    atoms = atoms if atoms is not None else [atom("alpha", "valid"), atom("beta", "valid")]
    counts = {}
    for a in atoms:
        counts[a["status"]] = counts.get(a["status"], 0) + 1
    return {
        "schema": "mumei-agent.spec-validation/v1",
        "validation_provenance": {"kind": "contemporaneous", "note": "internal-consistency evidence only, not approval"},
        "atoms": atoms,
        "summary": counts | {"atoms": len(atoms)},
    }


def req(req_id, rollup, linked, approval=None, status=None):
    entry = {"requirement_id": req_id, "validation_rollup": rollup, "linked_atoms": linked}
    if approval is not None:
        entry["approval_state"] = approval
    if status is not None:
        entry["traceability_status"] = status
    return entry


def with_rollup(doc, entries):
    doc["requirements"] = entries
    counts = {}
    for e in entries:
        counts[e["validation_rollup"]] = counts.get(e["validation_rollup"], 0) + 1
    doc["requirements_summary"] = counts | {"total": len(entries)}
    return doc


def rollup_problems(doc):
    return validate_spec_validation_doc(doc)[0]


def test_valid_rollup_passes():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha", "beta"], approval="approved", status="formalized")])
    assert rollup_problems(doc) == []


def test_absent_rollup_backward_compatible():
    assert rollup_problems(base_doc()) == [], "pre-roll-up artifacts must stay valid"


def test_partial_rollup_requirements_only_fails():
    doc = base_doc()
    doc["requirements"] = [req("R1", "valid", ["alpha"])]
    assert any("must appear together" in p for p in rollup_problems(doc))


def test_partial_rollup_summary_only_fails():
    doc = base_doc()
    doc["requirements_summary"] = {"total": 0}
    assert any("must appear together" in p for p in rollup_problems(doc))


def test_malformed_requirements_not_list_fails():
    doc = base_doc()
    doc["requirements"] = {"R1": {}}
    doc["requirements_summary"] = {"total": 1}
    assert any("must be a list" in p for p in rollup_problems(doc))


def test_malformed_summary_not_dict_fails():
    doc = base_doc()
    doc["requirements"] = []
    doc["requirements_summary"] = []
    assert any("must be a dict" in p for p in rollup_problems(doc))


def test_duplicate_requirement_id_fails():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha"]), req("R1", "valid", ["beta"])])
    assert any("duplicate requirement id" in p for p in rollup_problems(doc))


def test_empty_requirement_id_fails():
    doc = with_rollup(base_doc(), [req("", "valid", ["alpha"])])
    assert any("missing or empty requirement_id" in p for p in rollup_problems(doc))


def test_summary_total_mismatch_fails():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha"])])
    doc["requirements_summary"]["total"] = 5
    assert any("total inconsistent" in p for p in rollup_problems(doc))


def test_summary_status_count_mismatch_fails():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha"])])
    doc["requirements_summary"]["valid"] = 0
    assert any("requirements_summary inconsistency" in p for p in rollup_problems(doc))


def test_dangling_linked_atom_fails():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha", "ghost"])])
    problems = rollup_problems(doc)
    assert any("dangling" in p or "absent from the artifact's atoms" in p for p in problems)
    assert any("never read as satisfied" in p for p in problems)


def test_empty_links_must_be_not_established():
    doc = with_rollup(base_doc(), [req("R1", "valid", [])])
    assert any("never silently pass" in p for p in rollup_problems(doc))


def test_empty_links_not_established_passes():
    doc = with_rollup(base_doc(), [req("R1", "not_established", [], approval="unreviewed")])
    assert rollup_problems(doc) == []


def test_nonempty_links_must_not_be_not_established():
    doc = with_rollup(base_doc(), [req("R1", "not_established", ["alpha"])])
    assert any("must not be hidden" in p for p in rollup_problems(doc))


def test_rollup_laundering_upward_fails():
    atoms = [atom("alpha", "invalid"), atom("beta", "valid")]
    doc = with_rollup(base_doc(atoms), [req("R1", "valid", ["alpha", "beta"])])
    assert any("laundered upward" in p for p in rollup_problems(doc))


def test_rollup_warning_not_laundered_to_valid():
    atoms = [atom("alpha", "warning")]
    doc = with_rollup(base_doc(atoms), [req("R1", "valid", ["alpha"])])
    assert any("laundered upward" in p for p in rollup_problems(doc))


def test_warning_rollup_matches_warning_atom():
    atoms = [atom("alpha", "warning")]
    doc = with_rollup(base_doc(atoms), [req("R1", "warning", ["alpha"])])
    assert rollup_problems(doc) == [], "warning visibility must be preserved, not flattened"


def test_not_checkable_degrades_to_unknown_in_recompute():
    atoms = [atom("alpha", "not_checkable")]
    doc = with_rollup(base_doc(atoms), [req("R1", "unknown", ["alpha"])])
    assert rollup_problems(doc) == [], "producer maps not_checkable to unknown — matching roll-up is consistent"
    doc2 = with_rollup(base_doc(atoms), [req("R1", "valid", ["alpha"])])
    assert any("laundered upward" in p for p in rollup_problems(doc2)), "not_checkable must never collapse into valid"


def test_unknown_preserved_not_collapsed():
    atoms = [atom("alpha", "unknown")]
    doc = with_rollup(base_doc(atoms), [req("R1", "unknown", ["alpha"])])
    assert rollup_problems(doc) == []


def test_rollup_vocabulary_outside_fails():
    doc = with_rollup(base_doc(), [req("R1", "not_checkable", ["alpha"])])
    assert any("outside vocabulary" in p for p in rollup_problems(doc)), "not_checkable is never a legal roll-up value"


def test_rollup_unknown_status_string_fails():
    doc = with_rollup(base_doc(), [req("R1", "satisfied", ["alpha"])])
    assert any("outside vocabulary" in p for p in rollup_problems(doc))


def test_invalid_rollup_conservative_direction_accepted():
    atoms = [atom("alpha", "valid")]
    doc = with_rollup(base_doc(atoms), [req("R1", "invalid", ["alpha"])])
    assert not any("laundered" in p for p in rollup_problems(doc)), \
        "declared-invalid stricter than recomputation is the conservative direction — never a laundering problem"


def test_approval_state_vocabulary_enforced():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha"], approval="lgtm")])
    assert any("approval_state outside vocabulary" in p for p in rollup_problems(doc))
    assert any("producer-declared metadata only" in p for p in rollup_problems(doc))


def test_approval_states_vocabulary_complete():
    for state in ("approved", "unreviewed", "rejected"):
        doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha"], approval=state)])
        assert not any("approval_state" in p for p in rollup_problems(doc))


def test_approved_never_substitutes_for_evidence():
    # approval_state approved must not rescue an empty link set from not_established
    doc = with_rollup(base_doc(), [req("R1", "valid", [], approval="approved")])
    assert any("never silently pass" in p for p in rollup_problems(doc)), \
        "approval is producer-declared metadata — it can never substitute for validation evidence"


def test_traceability_status_vocabulary_enforced():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha"], status="bogus")])
    assert any("traceability_status outside vocabulary" in p for p in rollup_problems(doc))


def test_non_dict_requirement_entry_fails():
    doc = base_doc()
    doc["requirements"] = ["R1"]
    doc["requirements_summary"] = {"total": 1}
    assert any("entry malformed" in p for p in rollup_problems(doc))


def test_linked_atoms_not_list_fails():
    doc = with_rollup(base_doc(), [{"requirement_id": "R1", "validation_rollup": "valid", "linked_atoms": "alpha"}])
    assert any("linked_atoms missing or not a list" in p for p in rollup_problems(doc))


def test_multiple_requirements_mixed_statuses():
    atoms = [atom("alpha", "valid"), atom("beta", "warning"), atom("gamma", "invalid")]
    doc = with_rollup(base_doc(atoms), [
        req("R1", "valid", ["alpha"]),
        req("R2", "warning", ["beta"]),
        req("R3", "invalid", ["gamma"]),
        req("R4", "not_established", []),
    ])
    assert rollup_problems(doc) == []


def test_summary_counts_sum_mismatch_fails():
    doc = with_rollup(base_doc(), [req("R1", "valid", ["alpha"])])
    doc["requirements_summary"]["invalid"] = 3  # spurious extra count
    assert any("sum" in p for p in rollup_problems(doc))


def test_vocabularies_single_owner():
    import recheck_easter3_pack
    assert recheck_easter3_pack.APPROVAL_STATES_VOCABULARY is APPROVAL_STATES_VOCABULARY
    assert recheck_easter3_pack.REQUIREMENT_STATUSES_VOCABULARY is REQUIREMENT_STATUSES_VOCABULARY


def test_rollup_status_vocabulary_documented():
    assert "not_checkable" not in ROLLUP_STATUSES
    assert ROLLUP_STATUSES == {"valid", "warning", "unknown", "invalid", "not_established"}


def test_validate_requirement_rollup_direct_no_atoms():
    # function must not crash on minimal shapes
    assert validate_requirement_rollup({}) == []
    assert validate_requirement_rollup({"requirements": None, "requirements_summary": None}) == []
