import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recheck_payment_ledger_pack as recheck

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "evidence" / "payment-ledger-pack"


def tree(tmp_path):
    dst = tmp_path / "pack"
    shutil.copytree(PACK, dst)
    return dst


def mutate_json(path, mutator):
    doc = json.loads(path.read_text())
    mutator(doc)
    path.write_text(json.dumps(doc, indent=2))


def check(report, name):
    return next(c for c in report["checks"] if c["name"] == name)


def test_post499_pack_establishes_consumer_boundaries():
    report = recheck.recheck(PACK)
    assert report["ok"] is True
    assert all(c["status"] == "established" for c in report["checks"])
    assert {r["edge"] for r in report["never_established"]} == set(recheck.NEVER_ESTABLISHED)
    assert "host_semantic_equivalence" in {r["edge"] for r in report["never_established"]}


def test_digest_tampering_fails_content_identity(tmp_path):
    dst = tree(tmp_path)
    (dst / "requirements.json").write_bytes((dst / "requirements.json").read_bytes() + b" ")
    report = recheck.recheck(dst)
    assert report["ok"] is False
    assert check(report, "content_identity")["status"] == "failed"
    assert "digest mismatch" in check(report, "content_identity")["detail"]


def test_template_promotion_fails_closed(tmp_path):
    dst = tree(tmp_path)
    mutate_json(dst / "pack.json", lambda d: next(a for a in d["artifacts"] if a["id"] == "template_split_cents_provenance").update({"adoption_evidence": True}))
    report = recheck.recheck(dst)
    assert check(report, "template_provenance")["status"] == "failed"
    assert "provenance-only" in check(report, "template_provenance")["detail"]


def test_business_decision_laundering_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["requirements"] if r["id"] == "P6")
        row["status"] = "formalized"
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    detail = check(report, "requirement_matrix")["detail"]
    assert check(report, "requirement_matrix")["status"] == "failed"
    assert "P6" in detail and "needs_review" in detail


def test_business_decision_no_longer_open_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["requirements"] if r["id"] == "L2")
        row["business_decision"] = "DECIDED — overdraft is legal"
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "requirement_matrix")["status"] == "failed"
    assert "L2" in check(report, "requirement_matrix")["detail"]


def test_silent_business_row_omission_fails_closed(tmp_path):
    def mutate(doc):
        doc["requirements"] = [r for r in doc["requirements"] if r["id"] != "P7"]
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "requirement_matrix")["status"] == "failed"
    assert "requirement ids" in check(report, "requirement_matrix")["detail"]


def test_traceability_approval_laundering_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["requirements"] if r["requirement_id"] == "REQ-L6")
        row["approval"] = {"state": "approved"}
    dst = tree(tmp_path)
    mutate_json(dst / "agent_traceability.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "traceability_boundary")["status"] == "failed"
    assert "L6" in check(report, "traceability_boundary")["detail"]


def test_actorless_approval_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["requirements"] if r["requirement_id"] == "REQ-P1")
        row["approval"] = {"state": "approved"}
    dst = tree(tmp_path)
    mutate_json(dst / "agent_traceability.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "traceability_boundary")["status"] == "failed"
    assert "without actor" in check(report, "traceability_boundary")["detail"]


def test_hidden_retrospective_provenance_fails_closed(tmp_path):
    dst = tree(tmp_path)
    mutate_json(dst / "agent_traceability.json", lambda d: d["provenance"].update({"kind": "generated"}))
    report = recheck.recheck(dst)
    assert check(report, "traceability_boundary")["status"] == "failed"
    assert "reviewer-curated" in check(report, "traceability_boundary")["detail"]


def test_host_observation_tampering_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["host_observations"] if r["input"]["function"] == "split_cents")
        row["output"] += 1
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "host_observations")["status"] == "failed"
    assert "observation mismatch" in check(report, "host_observations")["detail"]


def test_observation_edge_upgrade_fails_closed(tmp_path):
    def mutate(doc):
        doc["host_observations"][0]["edge"] = "semantic_equality"
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "host_observations")["status"] == "failed"
    assert "non-finite edge" in check(report, "host_observations")["detail"]


def test_mutation_result_tampering_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["mutations"] if r["id"] == "M1")
        row["expected"] = "accepted"
    dst = tree(tmp_path)
    mutate_json(dst / "mutation_controls.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "mutation_matrix")["status"] == "failed"
    assert "M1" in check(report, "mutation_matrix")["detail"]


def test_accepted_fidelity_gap_laundering_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["mutations"] if r["id"] == "M2")
        row["expected"] = "rejected"
        row["sensitivity"] = "rejecting"
    dst = tree(tmp_path)
    mutate_json(dst / "mutation_controls.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "mutation_matrix")["status"] == "failed"
    assert "M2" in check(report, "mutation_matrix")["detail"]


def test_mutation_target_anchor_removed_fails_closed(tmp_path):
    dst = tree(tmp_path)
    contract = (dst / "payment_ledger.mm").read_text()
    (dst / "payment_ledger.mm").write_text(contract.replace("amount_cents / recipient_count", "amount_cents // recipient_count", 1))
    report = recheck.recheck(dst)
    assert check(report, "mutation_matrix")["status"] == "failed"
    assert "mutation target text absent" in check(report, "mutation_matrix")["detail"]


def test_boundary_weakening_fails_closed(tmp_path):
    def mutate(doc):
        doc["evidence_boundary"] = "Mathematical validation establishes business adequacy."
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "requirement_matrix")["status"] == "failed"
    assert "evidence boundary" in check(report, "requirement_matrix")["detail"]


def test_readme_boundary_removal_fails_closed(tmp_path):
    dst = tree(tmp_path)
    text = (dst / "README.md").read_text().replace("Dynamic accounts", "Accounts")
    (dst / "README.md").write_text(text)
    report = recheck.recheck(dst)
    assert check(report, "documented_boundaries")["status"] == "failed"
    assert "dynamic accounts" in check(report, "documented_boundaries")["detail"]


def test_malformed_json_fails_closed_not_crash(tmp_path):
    dst = tree(tmp_path)
    (dst / "requirements.json").write_text("not json")
    report = recheck.recheck(dst)
    assert report["ok"] is False
    assert check(report, "requirement_matrix")["status"] == "failed"
    assert "not valid JSON" in check(report, "requirement_matrix")["detail"]


def test_non_object_json_fails_closed(tmp_path):
    dst = tree(tmp_path)
    (dst / "mutation_controls.json").write_text("[]")
    report = recheck.recheck(dst)
    assert check(report, "mutation_matrix")["status"] == "failed"
    assert "must be a JSON object" in check(report, "mutation_matrix")["detail"]


def test_missing_pack_json_fails_content_identity(tmp_path):
    dst = tree(tmp_path)
    (dst / "pack.json").unlink()
    report = recheck.recheck(dst)
    assert check(report, "content_identity")["status"] == "failed"
    assert "missing" in check(report, "content_identity")["detail"]


def test_pack_never_established_boundary_weakening_fails_closed(tmp_path):
    def mutate(doc):
        doc["never_established"] = [x for x in doc["never_established"] if x != "business_domain_adequacy"]
    dst = tree(tmp_path)
    mutate_json(dst / "pack.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "content_identity")["status"] == "failed"
    assert "never_established" in check(report, "content_identity")["detail"]


def test_traceability_unknown_atom_linkage_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["requirements"] if r["requirement_id"] == "REQ-P1")
        row["linked_clauses"][0]["atom"] = "nonexistent_atom"
    dst = tree(tmp_path)
    mutate_json(dst / "agent_traceability.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "traceability_boundary")["status"] == "failed"
    assert "unknown atom" in check(report, "traceability_boundary")["detail"]


def test_mutation_target_must_be_atom_unique(tmp_path):
    dst = tree(tmp_path)
    contract = (dst / "payment_ledger.mm").read_text()
    target = "amount_cents / recipient_count"
    (dst / "payment_ledger.mm").write_text(contract + "\n" + target + "\n")
    report = recheck.recheck(dst)
    assert check(report, "mutation_matrix")["status"] == "failed"
    assert "not atom-unique" in check(report, "mutation_matrix")["detail"]


def test_account_auto_creation_boundary_laundering_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["requirements"] if r["id"] == "L3")
        row["status"] = "formalized"
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "requirement_matrix")["status"] == "failed"
    assert "account auto-creation" in check(report, "requirement_matrix")["detail"]


def test_negative_amount_boundary_laundering_fails_closed(tmp_path):
    def mutate(doc):
        row = next(r for r in doc["requirements"] if r["id"] == "L4")
        row["status"] = "unformalized"
    dst = tree(tmp_path)
    mutate_json(dst / "requirements.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "requirement_matrix")["status"] == "failed"
    assert "negative-amount" in check(report, "requirement_matrix")["detail"]


def test_silent_pack_artifact_omission_fails_closed(tmp_path):
    def mutate(doc):
        doc["artifacts"] = [a for a in doc["artifacts"] if a["id"] != "curated_traceability"]
    dst = tree(tmp_path)
    mutate_json(dst / "pack.json", mutate)
    report = recheck.recheck(dst)
    assert check(report, "content_identity")["status"] == "failed"
    assert "artifact ids" in check(report, "content_identity")["detail"]


def test_unpinned_or_mutable_source_revision_fails_closed(tmp_path):
    dst = tree(tmp_path)
    mutate_json(dst / "PINNED_SOURCE.json", lambda d: d.update({"producer_revision": "main"}))
    report = recheck.recheck(dst)
    assert check(report, "pinned_source_provenance")["status"] == "failed"
    assert "40-hex" in check(report, "pinned_source_provenance")["detail"]
