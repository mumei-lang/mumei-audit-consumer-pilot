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
