from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "recheck_easter3_pack.py"
PACK = ROOT / "evidence" / "easter3-pack"


def run_recheck(pack_dir: Path, env_extra: dict | None = None) -> tuple[int, dict]:
    env = dict(os.environ)
    env.pop("MUMEI_BIN", None)
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--pack-dir", str(pack_dir), "--json"],
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )
    return proc.returncode, json.loads(proc.stdout)


def copy_pack(tmp_path: Path) -> Path:
    target = tmp_path / "pack"
    shutil.copytree(PACK, target)
    return target


def test_vendored_pack_passes(tmp_path):
    rc, report = run_recheck(copy_pack(tmp_path))
    assert rc == 0
    assert report["ok"] is True
    assert report["schema"] == "mumei-audit-consumer-pilot.easter3-recheck/v0"
    by_name = {check["name"]: check for check in report["checks"]}
    for required in ("content_identity", "requirement_matrix", "host_observations", "exhaustive_concordance", "envelope_property", "mutation_matrix_structure"):
        assert by_name[required]["status"] == "established", required
    assert by_name["verification_rerun"]["status"] == "not_established"
    never = {entry["edge"] for entry in report["never_established"]}
    assert "host_semantic_equivalence" in never
    assert "business_domain_adequacy" in never
    assert "methods_1_and_2_behavior" in never
    assert "datetime_object_construction" in never
    assert "valueerror_rejection_path" in never
    assert "non_integer_input_behavior" in never
    assert "out_of_domain_host_behavior" in never
    assert "calendrical_correctness_as_easter" in never
    assert all(entry["status"] == "not_established" for entry in report["never_established"])


def test_concordance_is_explicitly_bounded_not_equivalence(tmp_path):
    _, report = run_recheck(copy_pack(tmp_path))
    concordance = next(c for c in report["checks"] if c["name"] == "exhaustive_concordance")
    assert "not host semantic equivalence" in concordance["detail"]
    assert "[1583, 4099]" in concordance["detail"] or "bounded" in concordance["detail"]
    assert "not host semantic equivalence" in report["boundary"]


def test_negative_control_tampered_contract_bytes_fail_closed(tmp_path):
    pack = copy_pack(tmp_path)
    contract = pack / "easter3.mm"
    contract.write_text(contract.read_text().replace("19 * g + 15", "19 * g + 16", 1))
    rc, report = run_recheck(pack)
    assert rc == 1
    assert report["ok"] is False
    identity = next(c for c in report["checks"] if c["name"] == "content_identity")
    assert identity["status"] == "failed"


def test_negative_control_missing_file_fails_closed(tmp_path):
    pack = copy_pack(tmp_path)
    (pack / "requirements.json").unlink()
    rc, report = run_recheck(pack)
    assert rc == 1
    assert report["ok"] is False


def test_negative_control_malformed_json_fails_closed(tmp_path):
    pack = copy_pack(tmp_path)
    (pack / "pack.json").write_text("{not json")
    rc, report = run_recheck(pack)
    assert rc == 1
    assert report["ok"] is False
    assert report["checks"] == []


def test_negative_control_missing_pack_dir_fails_closed(tmp_path):
    rc, report = run_recheck(tmp_path / "nonexistent")
    assert rc == 1
    assert report["ok"] is False


def test_negative_control_tampered_observation_fails(tmp_path):
    pack = copy_pack(tmp_path)
    req_path = pack / "requirements.json"
    payload = json.loads(req_path.read_text())
    payload["host_observations"][0]["output"] += 1
    req_path.write_text(json.dumps(payload, indent=2))
    # also re-pin the digest so content identity passes — testing the observation check itself
    import hashlib

    pack_json_path = pack / "pack.json"
    pack_payload = json.loads(pack_json_path.read_text())
    for artifact in pack_payload["artifacts"]:
        if artifact["id"] == "requirements_artifact":
            artifact["sha256"] = hashlib.sha256(req_path.read_bytes()).hexdigest()
    pack_json_path.write_text(json.dumps(pack_payload, indent=2))
    rc, report = run_recheck(pack)
    assert rc == 1
    obs = next(c for c in report["checks"] if c["name"] == "host_observations")
    assert obs["status"] == "failed"


def test_negative_control_vacuous_observations_fail(tmp_path):
    pack = copy_pack(tmp_path)
    req_path = pack / "requirements.json"
    payload = json.loads(req_path.read_text())
    payload["host_observations"] = []
    req_path.write_text(json.dumps(payload, indent=2))
    import hashlib

    pack_json_path = pack / "pack.json"
    pack_payload = json.loads(pack_json_path.read_text())
    for artifact in pack_payload["artifacts"]:
        if artifact["id"] == "requirements_artifact":
            artifact["sha256"] = hashlib.sha256(req_path.read_bytes()).hexdigest()
    pack_json_path.write_text(json.dumps(pack_payload, indent=2))
    rc, report = run_recheck(pack)
    assert rc == 1


def test_negative_control_boundary_laundering_fails(tmp_path):
    # An out-of-domain observation row must not launder the out-of-domain
    # classification away: removing the classification fails the matrix check.
    pack = copy_pack(tmp_path)
    req_path = pack / "requirements.json"
    payload = json.loads(req_path.read_text())
    del payload["out_of_domain_classification"]["negative_years"]
    req_path.write_text(json.dumps(payload, indent=2))
    import hashlib

    pack_json_path = pack / "pack.json"
    pack_payload = json.loads(pack_json_path.read_text())
    for artifact in pack_payload["artifacts"]:
        if artifact["id"] == "requirements_artifact":
            artifact["sha256"] = hashlib.sha256(req_path.read_bytes()).hexdigest()
    pack_json_path.write_text(json.dumps(pack_payload, indent=2))
    rc, report = run_recheck(pack)
    assert rc == 1
    matrix = next((c for c in report.get("checks", []) if c["name"] == "requirement_matrix"), None)
    if matrix is not None:
        assert matrix["status"] == "failed"


def test_negative_control_noop_mutation_detected(tmp_path):
    pack = copy_pack(tmp_path)
    mut_path = pack / "mutation_controls.json"
    payload = json.loads(mut_path.read_text())
    payload["mutations"][0]["new"] = payload["mutations"][0]["old"]
    mut_path.write_text(json.dumps(payload, indent=2))
    import hashlib

    pack_json_path = pack / "pack.json"
    pack_payload = json.loads(pack_json_path.read_text())
    for artifact in pack_payload["artifacts"]:
        if artifact["id"] == "mutation_control_matrix":
            artifact["sha256"] = hashlib.sha256(mut_path.read_bytes()).hexdigest()
    pack_json_path.write_text(json.dumps(pack_payload, indent=2))
    rc, report = run_recheck(pack)
    assert rc == 1
    matrix = next(c for c in report["checks"] if c["name"] == "mutation_matrix_structure")
    assert matrix["status"] == "failed"


def test_negative_control_fidelity_gap_misclassification_detected(tmp_path):
    # M7 must stay an accepted fidelity gap; reclassifying it as rejecting
    # (which would treat it as host behavior evidence) fails the matrix check.
    pack = copy_pack(tmp_path)
    mut_path = pack / "mutation_controls.json"
    payload = json.loads(mut_path.read_text())
    row = next(r for r in payload["mutations"] if r["id"] == "M7")
    row["sensitivity"] = "rejecting"
    mut_path.write_text(json.dumps(payload, indent=2))
    import hashlib

    pack_json_path = pack / "pack.json"
    pack_payload = json.loads(pack_json_path.read_text())
    for artifact in pack_payload["artifacts"]:
        if artifact["id"] == "mutation_control_matrix":
            artifact["sha256"] = hashlib.sha256(mut_path.read_bytes()).hexdigest()
    pack_json_path.write_text(json.dumps(pack_payload, indent=2))
    rc, report = run_recheck(pack)
    assert rc == 1


def test_negative_control_weak_contract_passed_as_reviewed_fails(tmp_path):
    # A weak true/true contract substituted for the reviewed contract must fail:
    # mutation targets disappear from the vendored bytes.
    pack = copy_pack(tmp_path)
    (pack / "easter3.mm").write_text("atom easter3_month_day(year: i64) -> i64\n  requires: true;\n  ensures: true;\n  body: { 0 }\n")
    rc, report = run_recheck(pack)
    assert rc == 1


@pytest.mark.skipif(not os.environ.get("MUMEI_BIN"), reason="no verifier binary supplied")
def test_binary_rerun_establishes_verification(tmp_path):
    rc, report = run_recheck(copy_pack(tmp_path), env_extra={"MUMEI_BIN": os.environ["MUMEI_BIN"]})
    assert rc == 0
    rerun = next(c for c in report["checks"] if c["name"] == "verification_rerun")
    assert rerun["status"] == "established"


def mutate_pack_claim(tmp_path, artifact_id, new_claim):
    """Copy the pack, rewrite one producer_classification, re-pin digests so
    content identity passes — isolating the metadata cross-check itself."""
    import hashlib

    pack = copy_pack(tmp_path)
    pack_json_path = pack / "pack.json"
    payload = json.loads(pack_json_path.read_text())
    for artifact in payload["artifacts"]:
        if artifact["id"] == artifact_id:
            if new_claim is None:
                artifact.pop("producer_classification", None)
            else:
                artifact["producer_classification"] = new_claim
    pack_json_path.write_text(json.dumps(payload, indent=2))
    for artifact in payload["artifacts"]:
        target = pack / Path(artifact["path"]).name
        if target.name == "pack.json":
            artifact["sha256"] = hashlib.sha256(pack_json_path.read_bytes()).hexdigest()
    # self-digest of pack.json is not part of the artifact list; nothing else needed
    return pack


def metadata_check(report):
    return next((c for c in report.get("checks", []) if c["name"] == "producer_metadata"), None)


def test_producer_metadata_baseline_established(tmp_path):
    rc, report = run_recheck(copy_pack(tmp_path))
    assert rc == 0
    check = metadata_check(report)
    assert check["status"] == "established"
    assert check["edge_class"] == "producer_declared"


def test_negative_control_producer_overclaim_fails(tmp_path):
    pack = mutate_pack_claim(tmp_path, "reviewed_contract", "semantic_equality")
    rc, report = run_recheck(pack)
    assert rc == 1
    check = metadata_check(report)
    assert check["status"] == "failed"
    assert "producer_overclaim" in check["detail"]


def test_negative_control_translation_validation_overclaim_fails(tmp_path):
    pack = mutate_pack_claim(tmp_path, "fixture_documentation", "translation_validation")
    rc, report = run_recheck(pack)
    assert rc == 1
    assert metadata_check(report)["status"] == "failed"


def test_negative_control_unknown_vocabulary_fails_closed(tmp_path):
    pack = mutate_pack_claim(tmp_path, "reviewed_contract", "total_correctness")
    rc, report = run_recheck(pack)
    assert rc == 1
    check = metadata_check(report)
    assert check["status"] == "failed"
    assert "unsupported" in check["detail"]


def test_negative_control_terminal_absence_class_as_positive_claim_fails(tmp_path):
    pack = mutate_pack_claim(tmp_path, "reviewed_contract", "not_established")
    rc, report = run_recheck(pack)
    assert rc == 1
    assert "terminal absence class" in metadata_check(report)["detail"]


def test_conservative_weaker_claim_passes_with_note(tmp_path):
    pack = mutate_pack_claim(tmp_path, "mutation_control_matrix", "content_identity")
    rc, report = run_recheck(pack)
    assert rc == 0
    check = metadata_check(report)
    assert check["status"] == "established"
    assert "conservative weaker claim" in check["detail"]


def test_absent_claim_is_not_established_not_failure(tmp_path):
    pack = mutate_pack_claim(tmp_path, "reviewed_contract", None)
    rc, report = run_recheck(pack)
    assert rc == 0
    assert "not_established" in metadata_check(report)["detail"]


def test_consumer_edges_never_upgraded_by_producer_claims(tmp_path):
    # Even when the producer claims strong evidence classes, the consumer-facing
    # edge classes of the independent checks must be unchanged.
    pack = mutate_pack_claim(tmp_path, "mutation_control_matrix", "semantic_equality")
    _, report = run_recheck(pack)
    by_name = {c["name"]: c for c in report["checks"]}
    assert by_name["content_identity"]["edge_class"] == "content_identity"
    assert by_name["host_observations"]["edge_class"] == "finite_observation"
    assert by_name["mutation_matrix_structure"]["edge_class"] == "content_identity"
    # and the overclaim still failed
    assert by_name["producer_metadata"]["status"] == "failed"


# --- curated traceability boundary (consumer-pilot#59) -----------------------

import shutil
import sys as _sys

_sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_easter3_pack as recheck  # noqa: E402

PACK_DIR = Path(__file__).resolve().parent.parent / "evidence" / "easter3-pack"


@pytest.fixture()
def pack_copy(tmp_path):
    dst = tmp_path / "pack"
    shutil.copytree(PACK_DIR, dst)
    return dst


def traceability_check(pack_dir):
    return recheck.check_agent_traceability_boundary(pack_dir)


def rewrite_traceability(pack_dir, mutate):
    doc = json.loads((pack_dir / "agent_traceability.json").read_text())
    mutate(doc)
    (pack_dir / "agent_traceability.json").write_text(json.dumps(doc))
    return doc


def test_vendored_pack_traceability_established(pack_copy):
    check = traceability_check(pack_copy)
    assert check["status"] == "established"
    assert "structural consistency only" in check["detail"]
    # structural consistency never upgrades beyond assumed_correspondence
    assert check["edge_class"] == "assumed_correspondence"


def test_missing_fixture_fails_closed(pack_copy):
    (pack_copy / "agent_traceability.json").unlink()
    assert traceability_check(pack_copy)["status"] == "failed"


def test_malformed_fixture_fails_closed(pack_copy):
    (pack_copy / "agent_traceability.json").write_text("{ corrupt")
    assert traceability_check(pack_copy)["status"] == "failed"


def test_wrong_schema_fails(pack_copy):
    rewrite_traceability(pack_copy, lambda d: d.update(schema="evil/v9"))
    assert "schema" in traceability_check(pack_copy)["detail"]


def test_non_curated_provenance_fails(pack_copy):
    rewrite_traceability(pack_copy, lambda d: d["provenance"].update(kind="llm-mined"))
    check = traceability_check(pack_copy)
    assert check["status"] == "failed"
    assert "reviewer-curated" in check["detail"]


def test_clause_text_not_verbatim_fails(pack_copy):
    def mutate(d):
        row = next(r for r in d["requirements"] if r["linked_clauses"])
        row["linked_clauses"][0]["clause_text"] = "result / 100 == 99"
    rewrite_traceability(pack_copy, mutate)
    check = traceability_check(pack_copy)
    assert check["status"] == "failed"
    assert "verbatim" in check["detail"]


def test_clause_link_typo_atom_fails(pack_copy):
    def mutate(d):
        row = next(r for r in d["requirements"] if r["linked_clauses"])
        row["linked_clauses"][0]["atom"] = "easter3_month_day_typo"
    rewrite_traceability(pack_copy, mutate)
    assert "absent atom" in traceability_check(pack_copy)["detail"]


def test_status_divergence_from_requirements_fails(pack_copy):
    rewrite_traceability(pack_copy, lambda d: [r.update(status="formalized") for r in d["requirements"] if r["requirement_id"] == "REQ-R2"])
    check = traceability_check(pack_copy)
    assert check["status"] == "failed"
    assert "never upgrades" in check["detail"]


def test_dropped_requirement_fails(pack_copy):
    rewrite_traceability(pack_copy, lambda d: d.update(requirements=d["requirements"][1:]))
    assert "dropped" in traceability_check(pack_copy)["detail"]


def test_needs_review_approved_is_laundering(pack_copy):
    rewrite_traceability(pack_copy, lambda d: [r["approval"].update(state="approved", actor="x") for r in d["requirements"] if r["status"] == "needs_review"])
    check = traceability_check(pack_copy)
    assert check["status"] == "failed"
    assert "unreviewed never approves" in check["detail"]


def test_approval_without_actor_fails(pack_copy):
    def mutate(d):
        row = next(r for r in d["requirements"] if r["approval"]["state"] == "approved")
        row["approval"] = {"state": "approved"}
    rewrite_traceability(pack_copy, mutate)
    assert "laundering" in traceability_check(pack_copy)["detail"]


def test_fabricated_link_on_rejected_row_still_verbatim_checked(pack_copy):
    # injecting a fabricated link into a rejected row: verbatim control must judge the text
    def mutate(d):
        row = next(r for r in d["requirements"] if r["status"] == "rejected")
        row["linked_clauses"] = [{"atom": "easter3_month_day", "clause_type": "ensures", "clause_text": "totally fabricated"}]
    rewrite_traceability(pack_copy, mutate)
    assert traceability_check(pack_copy)["status"] == "failed"


def test_never_established_boundary_unchanged_by_traceability(pack_copy):
    report = recheck.build_report(pack_copy)
    names = [n["edge"] for n in report["never_established"]]
    assert "host_semantic_equivalence" in names
    assert "business_domain_adequacy" in names
    assert all(n["status"] == "not_established" for n in report["never_established"])


# --- spec-validation structural boundary (consumer-pilot#61) -----------------

def specval_check(pack_dir):
    return recheck.check_spec_validation_boundary(pack_dir)


def rewrite_specval(pack_dir, mutate):
    doc = json.loads((pack_dir / "spec_validation_current.json").read_text())
    mutate(doc)
    (pack_dir / "spec_validation_current.json").write_text(json.dumps(doc))
    return doc


def test_vendored_specval_established(pack_copy):
    check = specval_check(pack_copy)
    assert check["status"] == "established"
    assert "structural consistency only" in check["detail"]
    assert "never independent solver evidence" in check["detail"]
    assert "warning visibility preserved" in check["detail"]
    assert check["edge_class"] == "assumed_correspondence"


def test_specval_missing_fails_closed(pack_copy):
    (pack_copy / "spec_validation_current.json").unlink()
    assert specval_check(pack_copy)["status"] == "failed"


def test_specval_malformed_fails_closed(pack_copy):
    (pack_copy / "spec_validation_current.json").write_text("{ corrupt")
    assert specval_check(pack_copy)["status"] == "failed"


def test_specval_schema_mismatch_fails(pack_copy):
    rewrite_specval(pack_copy, lambda d: d.update(schema="other/v2"))
    assert "schema" in specval_check(pack_copy)["detail"]


def test_warning_to_valid_laundering_fails(pack_copy):
    # the atom's postcondition_vacuity check carries the warning; laundering it
    # into valid must fail — but note findings are embedded in the check itself,
    # so simulate laundering at atom level: status valid while check stays warning
    rewrite_specval(pack_copy, lambda d: d["atoms"][0].update(status="valid"))
    check = specval_check(pack_copy)
    assert check["status"] == "failed"
    assert "laundered" in check["detail"]


def test_findings_with_clean_status_is_laundering(pack_copy):
    def mutate(d):
        checks = d["atoms"][0]["checks"]
        key = next(iter(checks))
        checks[key]["findings"] = ["some finding"]
        checks[key]["status"] = "valid"
    rewrite_specval(pack_copy, mutate)
    assert "laundering evidence into clean" in specval_check(pack_copy)["detail"]


def test_basis_outside_vocabulary_fails(pack_copy):
    def mutate(d):
        checks = d["atoms"][0]["checks"]
        key = next(iter(checks))
        checks[key]["basis"] = "solver-ish"
    rewrite_specval(pack_copy, mutate)
    check = specval_check(pack_copy)
    assert check["status"] == "failed"
    assert "must not be collapsed" in check["detail"]


def test_unknown_status_not_collapsed(pack_copy):
    # an honest unknown status must be accepted as-is (not collapsed), and the
    # summary must agree with it
    def mutate(d):
        checks = d["atoms"][0]["checks"]
        key = next(iter(checks))
        checks[key]["status"] = "unknown"
        checks[key]["findings"] = []
    rewrite_specval(pack_copy, mutate)
    check = specval_check(pack_copy)
    # atom status warning stays consistent since postcondition_vacuity is still warning;
    # the unknown check must not itself trigger a vocabulary violation
    assert "outside vocabulary" not in check["detail"]


def test_summary_inconsistency_fails(pack_copy):
    rewrite_specval(pack_copy, lambda d: d["summary"].update(warning=0, valid=1))
    check = specval_check(pack_copy)
    assert check["status"] == "failed"
    assert "summary inconsistency" in check["detail"]


def test_trust_boundary_removal_fails(pack_copy):
    rewrite_specval(pack_copy, lambda d: d["validation_provenance"].update(note="validation evidence"))
    check = specval_check(pack_copy)
    assert check["status"] == "failed"
    assert "trust-boundary" in check["detail"]


def test_overclaim_vocabulary_in_detail_absent(pack_copy):
    # the check detail itself must never claim independent solver evidence
    check = specval_check(pack_copy)
    detail_lower = check["detail"].lower()
    assert "independent solver evidence" in detail_lower  # only as a negation
    assert "never independent solver evidence" in detail_lower


def test_digest_binding_covers_specval(pack_copy):
    # tampered bytes must be caught by the content-identity digest check
    rewrite_specval(pack_copy, lambda d: d.update(atoms=[]))
    identity = recheck.check_content_identity(pack_copy)
    assert identity["status"] == "failed", "digest binding must catch tampered spec-validation bytes"
