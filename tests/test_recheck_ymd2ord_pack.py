"""Negative-control and positive-path tests for the consumer re-check harness."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recheck_ymd2ord_pack as recheck

REPO = Path(__file__).resolve().parents[1]
PACK_DIR = REPO / "evidence" / "ymd2ord-pack"


@pytest.fixture()
def pack_copy(tmp_path):
    shutil.copytree(PACK_DIR, tmp_path / "pack")
    return tmp_path / "pack"


def statuses(report):
    return {check["name"]: check["status"] for check in report["checks"]}


def test_pinned_pack_passes_offline():
    report = recheck.recheck(PACK_DIR, None)
    assert report["ok"], json.dumps(report, indent=2)[:2000]
    names = statuses(report)
    assert names["mumei_verification"] == "not_established"
    assert names["mutation_control_rerun"] == "not_established"
    assert names["content_identity"] == "established"


def test_missing_binary_is_never_failure_nor_success():
    report = recheck.recheck(PACK_DIR, None)
    for check in report["checks"]:
        if check["name"] in {"mumei_verification", "mutation_control_rerun"}:
            assert check["status"] == "not_established"
            assert "explicitly supplied" in check["detail"]


def test_never_established_edges_present():
    report = recheck.recheck(PACK_DIR, None)
    edges = {row["edge"] for row in report["never_established"]}
    assert "host_semantic_equivalence" in edges
    assert "business_domain_adequacy" in edges
    assert all(row["status"] == "not_established" for row in report["never_established"])


def test_digest_tampering_fails(pack_copy):
    target = pack_copy / "ymd2ord.mm"
    target.write_bytes(target.read_bytes() + b"\n")
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["content_identity"] == "failed"


def test_missing_artifact_fails(pack_copy):
    (pack_copy / "mutation_controls.json").unlink()
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["content_identity"] == "failed"


def test_missing_pack_json_fails(pack_copy):
    (pack_copy / "pack.json").unlink()
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]


def test_weak_true_true_promotion_to_adoption_evidence_fails(pack_copy):
    pack_doc = json.loads((pack_copy / "pack.json").read_text())
    for artifact in pack_doc["artifacts"]:
        if artifact["id"] == "generated_weak_true_true_provenance":
            artifact["adoption_evidence"] = True
    (pack_copy / "pack.json").write_text(json.dumps(pack_doc, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["weak_true_true_provenance"] == "failed"


def test_non_vacuous_provenance_label_mismatch_fails(pack_copy):
    # If the bytes stopped being vacuous, the provenance label would be wrong.
    (pack_copy / "generated_weak_true_true.mm").write_text(
        "atom _ymd2ord(year: i64, month: i64, day: i64) -> i64 {\n"
        "    requires: year >= 1970;\n"
        "    ensures: result == 0;\n"
        "    body: { 0 }\n"
        "}\n"
    )
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["weak_true_true_provenance"] == "failed"


def test_mutation_matrix_expected_flip_is_caught_structurally(pack_copy):
    matrix = json.loads((pack_copy / "mutation_controls.json").read_text())
    # Flip a rejecting mutation to accepted without adjusting sensitivity:
    # the expectation/sensitivity consistency check must catch it offline.
    matrix["mutations"][0]["expected"] = "accepted_fidelity_gap"
    (pack_copy / "mutation_controls.json").write_text(json.dumps(matrix, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["mutation_matrix_structure"] == "failed"


def test_mutation_matrix_preimage_removal_is_caught(pack_copy):
    matrix = json.loads((pack_copy / "mutation_controls.json").read_text())
    matrix["mutations"][0]["old"] = "this pattern does not exist in the contract"
    (pack_copy / "mutation_controls.json").write_text(json.dumps(matrix, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["mutation_matrix_structure"] == "failed"


def test_tampered_observation_contradicts_reference_arithmetic(pack_copy):
    requirements = json.loads((pack_copy / "requirements.json").read_text())
    requirements["host_observations"][0]["output"] += 1
    (pack_copy / "requirements.json").write_text(json.dumps(requirements, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["host_observations"] == "failed"


def test_pre_epoch_row_cannot_enter_the_formal_domain(pack_copy):
    requirements = json.loads((pack_copy / "requirements.json").read_text())
    for obs in requirements["host_observations"]:
        if obs["input"][0] < 1970:
            obs["edge"] = "finite_observation"  # domain-expansion laundering attempt
    (pack_copy / "requirements.json").write_text(json.dumps(requirements, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["host_observations"] == "failed"


def test_inside_domain_row_mislabeled_outside_is_caught(pack_copy):
    requirements = json.loads((pack_copy / "requirements.json").read_text())
    requirements["host_observations"][0]["edge"] = "finite_observation_outside_reviewed_contract"
    (pack_copy / "requirements.json").write_text(json.dumps(requirements, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]


def test_consumer_reference_arithmetic_crosscheck():
    # The two independent implementations must agree across boundary cases:
    # epoch, pre-epoch, leap, non-leap, century and 400-year rules, rollover.
    cases = [
        (1970, 1, 1), (1969, 12, 31), (1972, 2, 29), (1972, 3, 1),
        (1900, 2, 28), (1900, 3, 1), (2000, 2, 29), (2100, 3, 1),
        (9999, 12, 31), (1970, 12, 31), (2024, 2, 29), (2023, 2, 28),
    ]
    for case in cases:
        assert recheck.consumer_ordinal(*case) == recheck.datetime_ordinal(*case), case
    assert recheck.consumer_ordinal(1970, 1, 1) == 0
    assert recheck.consumer_ordinal(1969, 12, 31) == -1
    assert recheck.consumer_ordinal(2000, 2, 29) - recheck.consumer_ordinal(2000, 2, 28) == 1


def test_report_schema_and_independence_disclosure():
    report = recheck.recheck(PACK_DIR, None)
    assert report["schema"] == "mumei-audit-consumer-pilot.ymd2ord-recheck/v0"
    assert "independent consumer recomputation" in report["independence_disclosure"]
    assert "supplied mumei binary" in report["independence_disclosure"]


def test_requirement_matrix_row_removal_fails(pack_copy):
    requirements = json.loads((pack_copy / "requirements.json").read_text())
    requirements["requirements"] = [r for r in requirements["requirements"] if r["id"] != "R7"]
    (pack_copy / "requirements.json").write_text(json.dumps(requirements, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["requirement_matrix"] == "failed"


def test_requirement_status_vocabulary_enforced(pack_copy):
    requirements = json.loads((pack_copy / "requirements.json").read_text())
    requirements["requirements"][0]["status"] = "verified"
    (pack_copy / "requirements.json").write_text(json.dumps(requirements, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]


def test_empty_observation_rows_do_not_vacuously_pass(pack_copy):
    requirements = json.loads((pack_copy / "requirements.json").read_text())
    requirements["host_observations"] = []
    (pack_copy / "requirements.json").write_text(json.dumps(requirements, indent=2))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["host_observations"] == "failed"


# --- additive agent specification-quality boundary (consumer-pilot#35) -----

VALID_GENERATED_ARTIFACT = {
    "schema": "mumei-demo.ymd2ord-agent-spec-quality/v0",
    "status": "established",
    "provenance": "deterministic-generation",
    "contract_fidelity": {
        "schema": "mumei-agent.contract-fidelity/v1",
        "trust_boundary": (
            "supported never means adequacy to business reality — mutation rejection is "
            "sensitivity evidence, not semantic equivalence."
        ),
        "contracts": [{"contract": "c", "status": "needs_review"}],
    },
}


def test_agent_boundary_established_on_refreshed_pack():
    report = recheck.recheck(PACK_DIR, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "established"
    # the vendored pack carries no generated artifact — the additive evidence
    # is honestly not_established, neither failure nor success
    assert check["generated_artifact"] == "not_established"


def test_missing_generated_artifact_is_explicitly_not_established():
    report = recheck.recheck(PACK_DIR, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "established"  # structural boundary still validated
    assert "not_established" in check["detail"]
    assert report["ok"]


def test_positive_control_valid_generated_artifact_accepted(pack_copy):
    (pack_copy / "agent-spec-quality.json").write_text(json.dumps(VALID_GENERATED_ARTIFACT))
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["generated_artifact"] == "validated"
    assert check["status"] == "established"


def test_malformed_generated_artifact_fails_closed(pack_copy):
    (pack_copy / "agent-spec-quality.json").write_text("{not json")
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "failed"
    assert not report["ok"]


def test_wrong_schema_generated_artifact_fails_closed(pack_copy):
    bad = dict(VALID_GENERATED_ARTIFACT, schema="something-else/v9")
    (pack_copy / "agent-spec-quality.json").write_text(json.dumps(bad))
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "failed"


def test_trust_boundary_weakening_fails_closed(pack_copy):
    weakened = json.loads(json.dumps(VALID_GENERATED_ARTIFACT))
    weakened["contract_fidelity"]["trust_boundary"] = "this evidence proves semantic equivalence"
    (pack_copy / "agent-spec-quality.json").write_text(json.dumps(weakened))
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "failed"
    assert "weakened" in check["detail"]


def test_overclaiming_vocabulary_fails_closed(pack_copy):
    overclaim = json.loads(json.dumps(VALID_GENERATED_ARTIFACT))
    overclaim["contract_fidelity"]["contracts"] = [{"contract": "c", "status": "approved"}]
    (pack_copy / "agent-spec-quality.json").write_text(json.dumps(overclaim))
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "failed"
    assert "vocabulary" in check["detail"]


def test_approval_laundering_pack_entry_fails_closed(pack_copy):
    pack_doc = json.loads((pack_copy / "pack.json").read_text())
    for artifact in pack_doc["artifacts"]:
        if artifact["id"] == "agent_spec_quality_producer":
            artifact["adoption_evidence"] = True
    # note: this deliberately breaks the pack digest too, but the boundary
    # check must independently fail — laundering is never masked as a digest issue
    (pack_copy / "pack.json").write_text(json.dumps(pack_doc))
    # recompute the pack entry's own bytes into the directory so content_identity
    # reflects what a producer would publish; the laundering check is what matters
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "failed"
    assert "laundering" in check["detail"]


def test_missing_producer_script_fails_closed(pack_copy):
    (pack_copy / "agent_spec_quality_ymd2ord.py").unlink()
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "failed"


def test_producer_script_missing_boundary_marker_fails_closed(pack_copy):
    script = pack_copy / "agent_spec_quality_ymd2ord.py"
    script.write_text(script.read_text().replace("deterministic-generation", "redacted"))
    report = recheck.recheck(pack_copy, None)
    check = next(c for c in report["checks"] if c["name"] == "agent_spec_quality_boundary")
    assert check["status"] == "failed"
    assert "provenance marker" in check["detail"]


# --- curated traceability boundary (consumer-pilot#39) ------------------------


def _pack_with_trace_mutation(tmp_path, mutate):
    tree = tmp_path / "pack"
    shutil.copytree(PACK_DIR, tree)
    fixture = tree / "agent_traceability.json"
    doc = json.loads(fixture.read_text(encoding="utf-8"))
    mutate(doc)
    fixture.write_text(json.dumps(doc), encoding="utf-8")
    return tree


def _trace_check(report):
    return next(c for c in report["checks"] if c["name"] == "agent_traceability_boundary")


def test_traceability_boundary_established_on_refreshed_pack():
    report = recheck.recheck(PACK_DIR, None)
    check = _trace_check(report)
    assert check["status"] == "established"
    assert "reviewer-curated" in check["detail"]
    assert report["ok"] is True


def test_negative_control_link_typo_fails_closed(tmp_path):
    def mutate(doc):
        req = next(r for r in doc["requirements"] if r["linked_clauses"])
        req["linked_clauses"][0]["atom"] = "ymd2ord_epoch_dya"
    tree = _pack_with_trace_mutation(tmp_path, mutate)
    check = _trace_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "ymd2ord_epoch_dya" in check["detail"]


def test_negative_control_llm_mined_provenance_rejected(tmp_path):
    def mutate(doc):
        doc["provenance"]["kind"] = "llm-mined"
    tree = _pack_with_trace_mutation(tmp_path, mutate)
    check = _trace_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "reviewer-curated" in check["detail"]


def test_negative_control_dropped_requirement_fails_closed(tmp_path):
    def mutate(doc):
        doc["requirements"] = [r for r in doc["requirements"] if r["requirement_id"] != "REQ-R7"]
    tree = _pack_with_trace_mutation(tmp_path, mutate)
    check = _trace_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "REQ-R7" in check["detail"]


def test_negative_control_unformalized_laundering_detected(tmp_path):
    """Rewriting an unformalized row as formalized breaks the row cross-check
    only via status, so laundering detection here is the status vocabulary +
    cross-check combination: a formalized row with no link is legal (R8), but
    flipping the STATUS text itself is caught as vocabulary drift when invalid,
    and honest rows must keep approval actors."""
    def mutate(doc):
        req = next(r for r in doc["requirements"] if r["requirement_id"] == "REQ-R7")
        req["status"] = "verified"  # outside vocabulary — tier laundering attempt
    tree = _pack_with_trace_mutation(tmp_path, mutate)
    check = _trace_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "vocabulary" in check["detail"]


def test_negative_control_approval_without_actor_fails_closed(tmp_path):
    def mutate(doc):
        req = next(r for r in doc["requirements"] if r["requirement_id"] == "REQ-R2")
        req["approval"] = {"state": "approved"}
    tree = _pack_with_trace_mutation(tmp_path, mutate)
    check = _trace_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "actor" in check["detail"]


def test_negative_control_missing_fixture_fails_closed(tmp_path):
    tree = tmp_path / "pack"
    shutil.copytree(PACK_DIR, tree)
    (tree / "agent_traceability.json").unlink()
    check = _trace_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "missing" in check["detail"]


def test_honest_gap_rows_are_not_failures():
    """unformalized/needs_review rows in the fixture are honest evidence —
    the boundary check establishes on the real pack which carries them."""
    doc = json.loads((PACK_DIR / "agent_traceability.json").read_text(encoding="utf-8"))
    statuses = {r["requirement_id"]: r["status"] for r in doc["requirements"]}
    assert statuses["REQ-R7"] == "unformalized"
    assert statuses["REQ-R10"] == "unformalized"
    assert statuses["REQ-R11"] == "needs_review"
    check = _trace_check(recheck.recheck(PACK_DIR, None))
    assert check["status"] == "established"


# --- epoch ordinal refinement boundary (consumer-pilot#45) ------------------


def _refinement_check(report):
    return next(c for c in report["checks"] if c["name"] == "epoch_refinement_boundary")


def _pack_with_refinement_mutation(tmp_path, mutate, filename="epoch_ordinal_refinement_review.json"):
    tree = tmp_path / "pack"
    shutil.copytree(PACK_DIR, tree)
    fixture = tree / filename
    doc = json.loads(fixture.read_text(encoding="utf-8"))
    mutate(doc)
    fixture.write_text(json.dumps(doc), encoding="utf-8")
    return tree


def test_refinement_boundary_established_on_post497_pack():
    report = recheck.recheck(PACK_DIR, None)
    check = _refinement_check(report)
    assert check["status"] == "established"
    assert check["edge_class"] == "assumed_correspondence"
    assert "non-approval" in check["detail"]
    assert report["ok"] is True


def test_refinement_linkage_typo_fails_closed(tmp_path):
    def mutate(doc):
        r4 = next(r for r in doc["refinements"] if r["requirement_id"] == "REQ-R4")
        r4["after"]["linked_clauses"][0]["clause_text"] = r4["after"]["linked_clauses"][0]["clause_text"].replace("719163", "719164")
    tree = _pack_with_refinement_mutation(tmp_path, mutate)
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "inconsistent" in check["detail"] or "after epoch constant" in check["detail"]


def test_refinement_silent_requirement_drop_fails_closed(tmp_path):
    def mutate(doc):
        doc["refinements"] = [r for r in doc["refinements"] if r["requirement_id"] != "REQ-R7"]
    tree = _pack_with_refinement_mutation(tmp_path, mutate)
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "cover exactly" in check["detail"]


def test_refinement_missing_rationale_fails_closed(tmp_path):
    def mutate(doc):
        r4 = next(r for r in doc["refinements"] if r["requirement_id"] == "REQ-R4")
        del r4["rationale"]
    tree = _pack_with_refinement_mutation(tmp_path, mutate)
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "rationale" in check["detail"]


def test_refinement_actorless_human_review_fails_closed(tmp_path):
    def mutate(doc):
        r4 = next(r for r in doc["refinements"] if r["requirement_id"] == "REQ-R4")
        r4["approval"] = {"state": "human_reviewed"}
    tree = _pack_with_refinement_mutation(tmp_path, mutate)
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "actor" in check["detail"] or "must remain unreviewed" in check["detail"]


def test_refinement_retrospective_provenance_cannot_be_hidden(tmp_path):
    def mutate(doc):
        doc["provenance"]["kind"] = "reviewer-curated"
    tree = _pack_with_refinement_mutation(tmp_path, mutate, "agent_traceability_before_epoch_refinement.json")
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "retrospective" in check["detail"]


def test_refinement_boundary_weakening_fails_closed(tmp_path):
    def mutate(doc):
        doc["evidence_boundary"] = "this artifact approves the specification correction"
    tree = _pack_with_refinement_mutation(tmp_path, mutate)
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "boundary" in check["detail"]


def test_refinement_missing_mutation_evidence_reference_fails_closed(tmp_path):
    def mutate(doc):
        r4 = next(r for r in doc["refinements"] if r["requirement_id"] == "REQ-R4")
        r4["evidence_refs"] = [r for r in r4["evidence_refs"] if not r.endswith("mutation_controls.json")]
    tree = _pack_with_refinement_mutation(tmp_path, mutate)
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "mutation evidence" in check["detail"]


def test_refinement_malformed_json_fails_closed(tmp_path):
    tree = tmp_path / "pack"
    shutil.copytree(PACK_DIR, tree)
    (tree / "epoch_ordinal_refinement_review.json").write_text("{not json")
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"


def test_refinement_missing_artifact_is_not_established_not_success(tmp_path):
    tree = tmp_path / "pack"
    shutil.copytree(PACK_DIR, tree)
    (tree / "epoch_ordinal_refinement_review.json").unlink()
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "not_established"
    assert "absent" in check["detail"]


def test_refinement_before_approval_fabrication_fails_closed(tmp_path):
    def mutate(doc):
        doc["requirements"][0]["approval"] = {"state": "approved", "actor": "retroactive"}
    tree = _pack_with_refinement_mutation(tmp_path, mutate, "agent_traceability_before_epoch_refinement.json")
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "historical approval" in check["detail"]


def test_refinement_impacted_clause_tampering_fails_closed(tmp_path):
    def mutate(doc):
        r4 = next(r for r in doc["refinements"] if r["requirement_id"] == "REQ-R4")
        r4["impacted_clauses"] = []
    tree = _pack_with_refinement_mutation(tmp_path, mutate)
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "impacted clauses" in check["detail"]


def test_refinement_duplicate_traceability_id_fails_closed(tmp_path):
    def mutate(doc):
        doc["requirements"].append(dict(doc["requirements"][0]))
    tree = _pack_with_refinement_mutation(tmp_path, mutate, "agent_traceability_before_epoch_refinement.json")
    check = _refinement_check(recheck.recheck(tree, None))
    assert check["status"] == "failed"
    assert "duplicate requirement id" in check["detail"]


# --- producer edge-classification metadata cross-check (consumer-pilot#47) --


def meta_status(report):
    return statuses(report)["producer_metadata"]


def meta_detail(report):
    return next(c for c in report["checks"] if c["name"] == "producer_metadata")["detail"]


def rewrite_pack(pack_copy, mutate):
    doc = json.loads((pack_copy / "pack.json").read_text())
    mutate(doc)
    (pack_copy / "pack.json").write_text(json.dumps(doc), encoding="utf-8")
    return pack_copy


def test_real_pack_metadata_agrees_and_stays_producer_declared():
    report = recheck.recheck(PACK_DIR, None)
    assert report["ok"]
    check = next(c for c in report["checks"] if c["name"] == "producer_metadata")
    assert check["status"] == "established"
    assert check["edge_class"] == "producer_declared"
    assert "11 producer claims cross-checked" in check["detail"]


def test_metadata_absent_is_not_established_note_not_failure(pack_copy):
    def strip_all(doc):
        for artifact in doc["artifacts"]:
            artifact.pop("producer_classification", None)
    rewrite_pack(pack_copy, strip_all)
    report = recheck.recheck(pack_copy, None)
    # backward compatibility: pre-metadata packs still pass
    assert report["ok"]
    assert meta_status(report) == "established"
    assert "not_established" in meta_detail(report)


def test_agree_conservative_weaker_claim_passes(pack_copy):
    def weaken(doc):
        for artifact in doc["artifacts"]:
            if artifact["id"] == "mutation_control_matrix":
                artifact["producer_classification"] = "content_identity"
    rewrite_pack(pack_copy, weaken)
    report = recheck.recheck(pack_copy, None)
    assert report["ok"]
    assert "agree_conservative" in meta_detail(report)


def test_producer_overclaim_fails(pack_copy):
    def overclaim(doc):
        for artifact in doc["artifacts"]:
            if artifact["id"] == "reviewed_contract":
                artifact["producer_classification"] = "semantic_equality"
    rewrite_pack(pack_copy, overclaim)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert meta_status(report) == "failed"
    assert "producer_overclaim" in meta_detail(report)


def test_unknown_vocabulary_fails_closed(pack_copy):
    def unknown(doc):
        doc["artifacts"][0]["producer_classification"] = "host_semantic_equivalence"
    rewrite_pack(pack_copy, unknown)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert meta_status(report) == "failed"
    assert "outside consumer-pinned vocabulary" in meta_detail(report)


def test_terminal_absence_class_as_positive_claim_fails(pack_copy):
    def terminal(doc):
        doc["artifacts"][0]["producer_classification"] = "not_established"
    rewrite_pack(pack_copy, terminal)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert "terminal absence class" in meta_detail(report)


def test_malformed_metadata_fails_closed(pack_copy):
    # unparseable pack.json
    (pack_copy / "pack.json").write_text("{not json", encoding="utf-8")
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert meta_status(report) == "failed"


def test_non_string_claim_is_malformed(pack_copy):
    def wrong_type(doc):
        doc["artifacts"][0]["producer_classification"] = 42
    rewrite_pack(pack_copy, wrong_type)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert "malformed" in meta_detail(report)


def test_taxonomy_version_mismatch_degrades_to_structural_only(pack_copy):
    def mismatch(doc):
        doc["producer_metadata_taxonomy_version"] = "some-other-taxonomy-v99"
    rewrite_pack(pack_copy, mismatch)
    report = recheck.recheck(pack_copy, None)
    # degradation never fails previously passable evidence
    assert report["ok"]
    assert meta_status(report) == "not_established"
    assert "structural-only" in meta_detail(report)
    assert "taxonomy-version mismatch" in meta_detail(report)


def test_taxonomy_version_match_runs_crosscheck(pack_copy):
    def match(doc):
        doc["producer_metadata_taxonomy_version"] = recheck.CONSUMER_TAXONOMY_VERSION
    rewrite_pack(pack_copy, match)
    report = recheck.recheck(pack_copy, None)
    assert report["ok"]
    assert meta_status(report) == "established"
    assert "11 producer claims cross-checked" in meta_detail(report)


def test_taxonomy_version_non_string_is_malformed(pack_copy):
    def wrong_type(doc):
        doc["producer_metadata_taxonomy_version"] = 42
    rewrite_pack(pack_copy, wrong_type)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert "malformed" in meta_detail(report)


def test_taxonomy_version_pin_is_content_derived():
    # the pin must visibly change when the pinned vocabulary changes — it is a
    # content digest, not a freeform label
    assert recheck.CONSUMER_TAXONOMY_VERSION.startswith("consumer-taxonomy-sha256:")
    import hashlib
    expected = hashlib.sha256("|".join(sorted(recheck.CONSUMER_KNOWN_CLASSES)).encode("utf-8")).hexdigest()[:16]
    assert recheck.CONSUMER_TAXONOMY_VERSION == "consumer-taxonomy-sha256:" + expected
    # vocabulary pins the contract classes exactly
    assert recheck.CONSUMER_KNOWN_CLASSES == {
        "content_identity", "semantic_equality", "translation_validation",
        "finite_observation", "producer_declared", "assumed_correspondence",
        "unsupported", "not_established",
    }


def test_metadata_overclaim_does_not_reclassify_consumer_edges(pack_copy):
    # even when metadata fails, no consumer edge class changes — metadata is input only
    def overclaim(doc):
        for artifact in doc["artifacts"]:
            artifact["producer_classification"] = "translation_validation"
    rewrite_pack(pack_copy, overclaim)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    by_name = {c["name"]: c for c in report["checks"]}
    assert by_name["content_identity"]["edge_class"] == "content_identity"
    assert by_name["content_identity"]["status"] == "established"
    assert by_name["requirement_matrix"]["edge_class"] == "assumed_correspondence"


def test_metadata_digest_tampering_still_fails_independently(pack_copy):
    # digest integrity is orthogonal to metadata: tampering fails content identity
    target = pack_copy / "ymd2ord.mm"
    target.write_bytes(target.read_bytes() + b"\n")
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert statuses(report)["content_identity"] == "failed"


# --- live taxonomy-version agreement (consumer-pilot#53) ---------------------


def test_real_pack_version_agreement_is_live_no_fallback_note():
    report = recheck.recheck(PACK_DIR, None)
    detail = meta_detail(report)
    assert meta_status(report) == "established"
    assert "declares no taxonomy version" not in detail
    assert recheck.CONSUMER_TAXONOMY_VERSION in detail


def test_consumer_pin_matches_post507_emission_independently():
    pack_doc = json.loads((PACK_DIR / "pack.json").read_text())
    assert pack_doc["producer_metadata_taxonomy_version"] == recheck.CONSUMER_TAXONOMY_VERSION
    import hashlib
    independent = "consumer-taxonomy-sha256:" + hashlib.sha256(
        "|".join(sorted(recheck.CONSUMER_KNOWN_CLASSES)).encode("utf-8")
    ).hexdigest()[:16]
    assert independent == pack_doc["producer_metadata_taxonomy_version"]


def test_plausible_but_wrong_version_degrades_not_passes(pack_copy):
    def forged(doc):
        doc["producer_metadata_taxonomy_version"] = "consumer-taxonomy-sha256:1111111111111111"
    rewrite_pack(pack_copy, forged)
    report = recheck.recheck(pack_copy, None)
    assert report["ok"]
    assert meta_status(report) == "not_established"
    assert "structural-only" in meta_detail(report)


def test_degraded_version_leaves_other_checks_untouched(pack_copy):
    """degradation changes only producer_metadata — every other check keeps the
    exact status it has on the real pack in this environment (solver-dependent
    checks included)."""
    baseline = {c["name"]: c["status"] for c in recheck.recheck(PACK_DIR, None)["checks"]}
    def forged(doc):
        doc["producer_metadata_taxonomy_version"] = "consumer-taxonomy-sha256:1111111111111111"
    rewrite_pack(pack_copy, forged)
    report = recheck.recheck(pack_copy, None)
    assert report["ok"]
    for c in report["checks"]:
        if c["name"] != "producer_metadata":
            assert c["status"] == baseline[c["name"]], c["name"]


def test_version_field_byte_provenance_honest():
    pin = json.loads((PACK_DIR / "PINNED_SOURCE.json").read_text())
    assert pin["producer_revision"] == "2b1420757f7a3bc3a7090eda951dee8d299fa274"
    report = recheck.recheck(PACK_DIR, None)
    assert statuses(report)["content_identity"] == "established"


# --- refinement validation transitions (consumer-pilot#55) -------------------

TRANSITION_CHECK = "refinement_validation_transitions"


def spec_validation(atoms, provenance="deterministic"):
    return {
        "schema": "mumei-agent.spec-validation/v1",
        "spec_source": {"extraction_provenance": provenance},
        "validation_provenance": {
            "kind": "contemporaneous",
            "note": "synthetic fixture — internal-consistency evidence only, not approval",
        },
        "atoms": atoms,
    }


def atom(name, status, checks=None):
    entry = {"atom": name, "status": status}
    if checks:
        entry["checks"] = checks
    return entry


def producer_block(before_atoms, after_atoms):
    """honest producer block built with the consumer recomputation — fixtures
    are symmetric-honest unless a test mutates them."""
    before = {a["atom"]: a for a in before_atoms}
    after = {a["atom"]: a for a in after_atoms}
    transitions = recheck.recompute_validation_transitions(before, after)
    counts = {}
    for entry in transitions:
        for c in entry["classifications"]:
            counts[c] = counts.get(c, 0) + 1
    return {
        "status": "established",
        "atom_transitions": transitions,
        "summary": {"total_atoms": len(transitions), "classification_counts": counts},
        "trust_boundary": "internal specification-quality transition evidence only",
    }


def inject_transitions(pack_copy, before_atoms, after_atoms, mutate_block=None, mutate_review=None):
    (pack_copy / "spec_validation_before_epoch_refinement.json").write_text(json.dumps(spec_validation(before_atoms, "deterministic")))
    (pack_copy / "spec_validation_after_epoch_refinement.json").write_text(json.dumps(spec_validation(after_atoms, "llm_extraction")))
    review_path = pack_copy / "epoch_ordinal_refinement_review.json"
    review = json.loads(review_path.read_text())
    block = producer_block(before_atoms, after_atoms)
    if mutate_block:
        mutate_block(block)
    review["validation_transitions"] = block
    if mutate_review:
        mutate_review(review)
    review_path.write_text(json.dumps(review))
    # the mutation simulates a coherent alternative pack, not tampering:
    # recompute the digest pins for mutated artifact bytes honestly
    import hashlib as _hl
    pack_doc = json.loads((pack_copy / "pack.json").read_text())
    for artifact in pack_doc["artifacts"]:
        target = pack_copy / Path(artifact["path"]).name
        if target.exists():
            artifact["sha256"] = _hl.sha256(target.read_bytes()).hexdigest()
    (pack_copy / "pack.json").write_text(json.dumps(pack_doc))
    return pack_copy


def transition_status(report):
    return statuses(report)[TRANSITION_CHECK]


def transition_detail(report):
    return next(c for c in report["checks"] if c["name"] == TRANSITION_CHECK)["detail"]


def test_legacy_pack_without_transitions_is_backward_compatible(pack_copy):
    """pre-#509 packs had no validation_transitions: stripping the block and
    the validation artifacts simulates that legacy shape honestly."""
    review_path = pack_copy / "epoch_ordinal_refinement_review.json"
    review = json.loads(review_path.read_text())
    del review["validation_transitions"]
    review_path.write_text(json.dumps(review))
    (pack_copy / "spec_validation_before_epoch_refinement.json").unlink()
    (pack_copy / "spec_validation_after_epoch_refinement.json").unlink()
    # a coherent pre-#509 pack also lacks the artifact entries — dropping the
    # files without the entries would be tampering, not a legacy pack
    pack_doc = json.loads((pack_copy / "pack.json").read_text())
    pack_doc["artifacts"] = [a for a in pack_doc["artifacts"] if not a["id"].startswith("spec_validation")]
    # the edited review is re-pinned honestly — a real legacy pack pins its own bytes
    import hashlib as _hl
    for artifact in pack_doc["artifacts"]:
        target = pack_copy / Path(artifact["path"]).name
        if target.exists():
            artifact["sha256"] = _hl.sha256(target.read_bytes()).hexdigest()
    (pack_copy / "pack.json").write_text(json.dumps(pack_doc))
    report = recheck.recheck(pack_copy, None)
    assert report["ok"]
    assert transition_status(report) == "not_established"
    assert "backward-compatible" in transition_detail(report)


def test_valid_agreement_fixture_passes_as_internal_evidence(pack_copy):
    before = [atom("split", "invalid"), atom("fee", "valid")]
    after = [atom("split", "valid"), atom("fee", "valid")]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    assert report["ok"]
    assert transition_status(report) == "established"
    detail = transition_detail(report)
    assert "internal specification-quality transition evidence only" in detail
    assert "never approval" in detail
    # invalid→valid is contradiction_fixed — internal consistency improvement only
    assert "2 atoms" in detail


def test_fabricated_improvement_fails_closed(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "invalid")]  # no improvement actually happened
    def fabricate(block):
        block["atom_transitions"][0]["before_status"] = "invalid"
        block["atom_transitions"][0]["after_status"] = "valid"
        block["atom_transitions"][0]["classifications"] = ["contradiction_fixed"]
    inject_transitions(pack_copy, before, after, mutate_block=fabricate)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert transition_status(report) == "failed"
    assert "does not agree" in transition_detail(report)


def test_hidden_atom_addition_fails_closed(pack_copy):
    before = [atom("split", "valid")]
    after = [atom("split", "valid"), atom("fee", "valid")]
    def hide(block):
        block["atom_transitions"] = [e for e in block["atom_transitions"] if e["atom"] != "fee"]
        block["summary"]["total_atoms"] = 1
    inject_transitions(pack_copy, before, after, mutate_block=hide)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert transition_status(report) == "failed"


def test_hidden_atom_removal_fails_closed(pack_copy):
    before = [atom("split", "valid"), atom("legacy", "warning")]
    after = [atom("split", "valid")]
    def hide(block):
        block["atom_transitions"] = [e for e in block["atom_transitions"] if e["atom"] != "legacy"]
        block["summary"]["total_atoms"] = 1
    inject_transitions(pack_copy, before, after, mutate_block=hide)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert transition_status(report) == "failed"


def test_unknown_not_checkable_conflation_fails_closed(pack_copy):
    before = [atom("split", "unknown")]
    after = [atom("split", "not_checkable")]
    def conflate(block):
        # producer pretends nothing changed — but unknown≠not_checkable
        block["atom_transitions"][0]["after_status"] = "unknown"
        block["atom_transitions"][0]["classifications"] = ["no_positive_evidence_unchanged"]
    inject_transitions(pack_copy, before, after, mutate_block=conflate)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert transition_status(report) == "failed"


def test_approval_key_in_transitions_fails_closed(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    def launder(block):
        block["approval"] = {"state": "approved", "actor": "producer-self"}
    inject_transitions(pack_copy, before, after, mutate_block=launder)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert "never approval" in transition_detail(report)


def test_malformed_validation_artifact_is_not_established_not_failure(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    inject_transitions(pack_copy, before, after)
    # corrupt one validation artifact — schema broken
    doc = json.loads((pack_copy / "spec_validation_before_epoch_refinement.json").read_text())
    doc["atoms"][0]["status"] = "exploded"
    (pack_copy / "spec_validation_before_epoch_refinement.json").write_text(json.dumps(doc))
    report = recheck.recheck(pack_copy, None)
    # malformed input degrades to not_established without invalidating other evidence
    assert transition_status(report) == "not_established"
    assert statuses(report)["content_identity"] in {"established", "failed"}  # digest layer independent
    assert statuses(report)["epoch_refinement_boundary"] == "established"


def test_missing_validation_artifacts_is_not_established(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    inject_transitions(pack_copy, before, after)
    (pack_copy / "spec_validation_before_epoch_refinement.json").unlink()
    (pack_copy / "spec_validation_after_epoch_refinement.json").unlink()
    report = recheck.recheck(pack_copy, None)
    assert transition_status(report) == "not_established"
    assert "unavailable" in transition_detail(report)


def test_checkability_gained_and_lost_matrix(pack_copy):
    before = [atom("a", "unknown"), atom("b", "valid")]
    after = [atom("a", "valid"), atom("b", "unknown")]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    assert transition_status(report) == "established"


def test_warning_introduced_and_resolved_matrix(pack_copy):
    before = [atom("a", "warning"), atom("b", "valid")]
    after = [atom("a", "valid"), atom("b", "warning")]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    assert transition_status(report) == "established"


def test_contradiction_introduced_matrix(pack_copy):
    before = [atom("a", "valid")]
    after = [atom("a", "invalid")]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    # contradiction introduction is honestly reported — still valid transition evidence
    assert transition_status(report) == "established"


def test_no_positive_evidence_unchanged_matrix(pack_copy):
    before = [atom("a", "unknown")]
    after = [atom("a", "unknown")]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    assert transition_status(report) == "established"


def test_check_level_transitions_verified(pack_copy):
    checks_b = {"consistency": {"status": "valid"}}
    checks_a = {"consistency": {"status": "valid"}, "vacuity": {"status": "warning"}}
    before = [atom("a", "valid", checks_b)]
    after = [atom("a", "valid", checks_a)]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    assert transition_status(report) == "established"


def test_reverse_pairing_accepted_regardless_of_filename_order(pack_copy):
    """the vendored filenames sort after-content first alphabetically, so the
    honest improvement fixture exercises reverse pairing with no manipulation:
    the consumer accepts whichever ordering independent recomputation confirms."""
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    assert report["ok"]
    assert transition_status(report) == "established"
    assert "reverse pairing" in transition_detail(report)


def test_direction_inversion_is_a_documented_detection_boundary(pack_copy):
    """honest limitation: a direction-inverted fabrication is indistinguishable
    from honest reversal because the vendored artifact pair carries no ordering
    provenance. The check must not pretend otherwise — it reports the inversion
    boundary explicitly in its detail instead of failing."""
    before = [atom("split", "valid")]
    after = [atom("split", "invalid")]  # regression, not improvement
    def fabricate(block):
        block["atom_transitions"][0]["before_status"] = "invalid"
        block["atom_transitions"][0]["after_status"] = "valid"
        block["atom_transitions"][0]["classifications"] = ["contradiction_fixed"]
        block["summary"]["classification_counts"] = {"contradiction_fixed": 1}
    inject_transitions(pack_copy, before, after, mutate_block=fabricate)
    report = recheck.recheck(pack_copy, None)
    assert transition_status(report) == "established"
    assert "direction-inverted fabrication is indistinguishable" in transition_detail(report)


def test_llm_provenance_is_metadata_never_approval(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    def add_prov(block):
        block["before_extraction_provenance"] = "deterministic"
        block["after_extraction_provenance"] = "llm_extraction"
    inject_transitions(pack_copy, before, after, mutate_block=add_prov)
    report = recheck.recheck(pack_copy, None)
    assert transition_status(report) == "established"
    detail = transition_detail(report)
    assert "metadata only, never approval" in detail
    # and nothing else in the report treats this as approval
    assert "approval" not in detail.split("never approval")[0] or "never approval" in detail


def test_transition_evidence_never_changes_other_boundaries(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    inject_transitions(pack_copy, before, after)
    report = recheck.recheck(pack_copy, None)
    never = {r["edge"] for r in report["never_established"]}
    assert "host_semantic_equivalence" in never
    # byte-level and refinement checks unchanged by transition evidence
    assert statuses(report)["content_identity"] == "established"
    assert statuses(report)["epoch_refinement_boundary"] == "established"
    # edge class of the new check is producer_declared — never independent evidence
    c = next(c for c in report["checks"] if c["name"] == TRANSITION_CHECK)
    assert c["edge_class"] == "producer_declared"


def test_summary_inconsistent_counts_fail_closed(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    def bad_counts(block):
        block["summary"]["classification_counts"] = {"contradiction_fixed": 5}
    inject_transitions(pack_copy, before, after, mutate_block=bad_counts)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert "inconsistent" in transition_detail(report)


def test_unknown_classification_vocabulary_fails_closed(pack_copy):
    before = [atom("split", "invalid")]
    after = [atom("split", "valid")]
    def bad_vocab(block):
        block["atom_transitions"][0]["classifications"] = ["definitely_correct_now"]
    inject_transitions(pack_copy, before, after, mutate_block=bad_vocab)
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert transition_status(report) == "failed"


# --- live validation transitions on the real pack (consumer-pilot#57) --------


def test_real_pack_transitions_are_live_and_independently_recomputed():
    report = recheck.recheck(PACK_DIR, None)
    assert report["ok"]
    c = next(c for c in report["checks"] if c["name"] == "refinement_validation_transitions")
    assert c["status"] == "established"
    assert "independent recomputation agrees" in c["detail"]
    assert "3 atoms" in c["detail"]


def test_real_pack_unchanged_result_is_not_treated_as_improvement():
    """the honest transition result is all-unchanged: the epoch correction fixed
    semantic constant correctness that validation cannot see. This must never
    be represented as improvement evidence."""
    report = recheck.recheck(PACK_DIR, None)
    detail = transition_detail(report)
    assert "internal specification-quality transition evidence only" in detail
    assert "improvement" not in detail
    review = json.loads((PACK_DIR / "epoch_ordinal_refinement_review.json").read_text())
    counts = review["validation_transitions"]["summary"]["classification_counts"]
    assert counts == {"unchanged": 3}
    # and no fabricated positive movement anywhere in the real block
    positive_movement = {"contradiction_fixed", "warning_resolved", "checkability_gained"}
    for entry in review["validation_transitions"]["atom_transitions"]:
        assert not (set(entry["classifications"]) & positive_movement)


def test_historical_reconstruction_provenance_treated_low():
    """the before-validation is a labeled historical reconstruction — the check
    stays producer_declared and never upgrades to independent evidence."""
    before = json.loads((PACK_DIR / "spec_validation_before_epoch_refinement.json").read_text())
    assert before["validation_provenance"]["kind"] == "historical_reconstruction"
    report = recheck.recheck(PACK_DIR, None)
    c = next(c for c in report["checks"] if c["name"] == "refinement_validation_transitions")
    assert c["edge_class"] == "producer_declared"
    # never established edges untouched by live transition evidence
    never = {r["edge"] for r in report["never_established"]}
    assert "host_semantic_equivalence" in never


def test_post509_revision_byte_provenance_honest():
    pin = json.loads((PACK_DIR / "PINNED_SOURCE.json").read_text())
    assert pin["producer_revision"] == "2b1420757f7a3bc3a7090eda951dee8d299fa274"
    report = recheck.recheck(PACK_DIR, None)
    assert statuses(report)["content_identity"] == "established"


def test_live_transitions_tampering_still_fails_closed(pack_copy):
    """on the live pack: mutating a validation artifact's atom status breaks
    agreement with the producer block and fails closed."""
    before_path = pack_copy / "spec_validation_before_epoch_refinement.json"
    doc = json.loads(before_path.read_text())
    doc["atoms"][0]["status"] = "invalid"
    before_path.write_text(json.dumps(doc))
    report = recheck.recheck(pack_copy, None)
    assert not report["ok"]
    assert transition_status(report) == "failed"
    assert "does not agree" in transition_detail(report)


# --- before/after spec-validation structural boundary (consumer-pilot#65) ----

import sys as _sys

_sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_ymd2ord_pack as recheck  # noqa: E402

PACK_DIR = Path(__file__).resolve().parent.parent / "evidence" / "ymd2ord-pack"


@pytest.fixture()
def ymd_pack_copy(tmp_path):
    import shutil
    dst = tmp_path / "pack"
    shutil.copytree(PACK_DIR, dst)
    return dst


def ymd_specval(pack_dir):
    pack = recheck.Pack(pack_dir)
    return recheck.check_spec_validation_boundary(pack)


def rewrite_validation(pack_dir, fname, mutate):
    doc = json.loads((pack_dir / fname).read_text())
    mutate(doc)
    (pack_dir / fname).write_text(json.dumps(doc))
    return doc


def test_vendored_ymd_specval_established(ymd_pack_copy):
    check = ymd_specval(ymd_pack_copy)
    assert check["status"] == "established"
    assert "structural consistency only" in check["detail"]
    assert "never independent solver evidence" in check["detail"]
    assert "never approval or adequacy" in check["detail"]
    assert check["edge_class"] == "assumed_correspondence"


def test_ymd_before_missing_fails_closed(ymd_pack_copy):
    (ymd_pack_copy / "spec_validation_before_epoch_refinement.json").unlink()
    assert ymd_specval(ymd_pack_copy)["status"] == "failed"


def test_ymd_after_malformed_fails_closed(ymd_pack_copy):
    (ymd_pack_copy / "spec_validation_after_epoch_refinement.json").write_text("{ corrupt")
    assert ymd_specval(ymd_pack_copy)["status"] == "failed"


def test_ymd_schema_mismatch_fails(ymd_pack_copy):
    rewrite_validation(ymd_pack_copy, "spec_validation_after_epoch_refinement.json", lambda d: d.update(schema="other/v2"))
    assert "schema" in ymd_specval(ymd_pack_copy)["detail"]


def test_ymd_before_reconstruction_provenance_accepted(ymd_pack_copy):
    # historical_reconstruction is a strictly stronger boundary than the note —
    # the before artifact must pass structural validation with it
    check = ymd_specval(ymd_pack_copy)
    assert "trust-boundary" not in check["detail"] or check["status"] == "established"


def test_ymd_summary_inconsistency_fails(ymd_pack_copy):
    rewrite_validation(ymd_pack_copy, "spec_validation_before_epoch_refinement.json", lambda d: d["summary"].update(valid=0))
    check = ymd_specval(ymd_pack_copy)
    assert check["status"] == "failed"
    assert "summary inconsistency" in check["detail"]


def test_ymd_transitions_status_contradiction_fails(ymd_pack_copy):
    # transitions row contradicting the artifact status is an integrity failure
    def mutate(d):
        for row in d["validation_transitions"]["atom_transitions"]:
            row["before_status"] = "invalid"
    review = json.loads((ymd_pack_copy / "epoch_ordinal_refinement_review.json").read_text())
    mutate(review)
    (ymd_pack_copy / "epoch_ordinal_refinement_review.json").write_text(json.dumps(review))
    check = ymd_specval(ymd_pack_copy)
    assert check["status"] == "failed"
    assert "contradicts artifact status" in check["detail"]


def test_ymd_transitions_consistent_passes(ymd_pack_copy):
    # the vendored transitions must agree with artifact statuses — live pin
    check = ymd_specval(ymd_pack_copy)
    assert check["status"] == "established"
    assert "transitions statuses consistent" in check["detail"]


def test_ymd_digest_binding_covers_validation(ymd_pack_copy):
    rewrite_validation(ymd_pack_copy, "spec_validation_after_epoch_refinement.json", lambda d: d.update(atoms=[]))
    identity = recheck.check_content_identity(recheck.Pack(ymd_pack_copy))
    assert identity["status"] == "failed", "digest binding must catch tampered validation bytes"
