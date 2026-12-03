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


# --- producer edge-classification metadata cross-check (consumer-pilot#51) --


def meta_detail(report):
    return check(report, "producer_metadata")["detail"]


def rewrite_pack(dst, mutate):
    doc = json.loads((dst / "pack.json").read_text())
    mutate(doc)
    (dst / "pack.json").write_text(json.dumps(doc), encoding="utf-8")
    return dst


def test_real_pack_metadata_agrees_and_stays_producer_declared():
    report = recheck.recheck(PACK)
    assert report["ok"]
    c = check(report, "producer_metadata")
    assert c["status"] == "established"
    assert c["edge_class"] == "producer_declared"
    assert "7 producer claims cross-checked" in c["detail"]


def test_metadata_absent_is_backward_compatible_not_established(tmp_path):
    dst = tree(tmp_path)
    def strip_all(doc):
        for artifact in doc["artifacts"]:
            artifact.pop("producer_classification", None)
    rewrite_pack(dst, strip_all)
    report = recheck.recheck(dst)
    assert report["ok"]
    assert check(report, "producer_metadata")["status"] == "established"
    assert "not_established" in meta_detail(report)


def test_agree_conservative_weaker_claim_passes(tmp_path):
    dst = tree(tmp_path)
    def weaken(doc):
        for artifact in doc["artifacts"]:
            if artifact["id"] == "mutation_control_matrix":
                artifact["producer_classification"] = "content_identity"
    rewrite_pack(dst, weaken)
    report = recheck.recheck(dst)
    assert report["ok"]
    assert "agree_conservative" in meta_detail(report)


def test_producer_overclaim_fails(tmp_path):
    dst = tree(tmp_path)
    def overclaim(doc):
        for artifact in doc["artifacts"]:
            if artifact["id"] == "reviewed_contract":
                artifact["producer_classification"] = "semantic_equality"
    rewrite_pack(dst, overclaim)
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert check(report, "producer_metadata")["status"] == "failed"
    assert "producer_overclaim" in meta_detail(report)


def test_translation_validation_claim_is_overclaim(tmp_path):
    dst = tree(tmp_path)
    def overclaim(doc):
        for artifact in doc["artifacts"]:
            artifact["producer_classification"] = "translation_validation"
    rewrite_pack(dst, overclaim)
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert "producer_overclaim" in meta_detail(report)


def test_unknown_vocabulary_fails_closed(tmp_path):
    dst = tree(tmp_path)
    def unknown(doc):
        doc["artifacts"][0]["producer_classification"] = "host_semantic_equivalence"
    rewrite_pack(dst, unknown)
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert "outside consumer-pinned vocabulary" in meta_detail(report)


import pytest


@pytest.mark.parametrize("absence_class", ["unsupported", "not_established"])
def test_terminal_absence_class_as_positive_claim_fails(tmp_path, absence_class):
    dst = tree(tmp_path)
    def terminal(doc):
        doc["artifacts"][0]["producer_classification"] = absence_class
    rewrite_pack(dst, terminal)
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert "terminal absence class" in meta_detail(report)


def test_malformed_unparseable_pack_fails_closed(tmp_path):
    dst = tree(tmp_path)
    (dst / "pack.json").write_text("{not json", encoding="utf-8")
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert check(report, "producer_metadata")["status"] == "failed"


def test_non_string_claim_is_malformed(tmp_path):
    dst = tree(tmp_path)
    def wrong_type(doc):
        doc["artifacts"][0]["producer_classification"] = 42
    rewrite_pack(dst, wrong_type)
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert "malformed" in meta_detail(report)


def test_taxonomy_version_mismatch_degrades_to_structural_only(tmp_path):
    dst = tree(tmp_path)
    def mismatch(doc):
        doc["producer_metadata_taxonomy_version"] = "some-other-taxonomy-v99"
    rewrite_pack(dst, mismatch)
    report = recheck.recheck(dst)
    # degradation never fails previously passable evidence
    assert report["ok"]
    assert check(report, "producer_metadata")["status"] == "not_established"
    assert "structural-only" in meta_detail(report)
    assert "taxonomy-version mismatch" in meta_detail(report)


def test_taxonomy_version_match_runs_crosscheck(tmp_path):
    dst = tree(tmp_path)
    def match(doc):
        doc["producer_metadata_taxonomy_version"] = recheck.CONSUMER_TAXONOMY_VERSION
    rewrite_pack(dst, match)
    report = recheck.recheck(dst)
    assert report["ok"]
    assert check(report, "producer_metadata")["status"] == "established"
    assert "7 producer claims cross-checked" in meta_detail(report)


def test_taxonomy_version_non_string_is_malformed(tmp_path):
    dst = tree(tmp_path)
    def wrong_type(doc):
        doc["producer_metadata_taxonomy_version"] = 42
    rewrite_pack(dst, wrong_type)
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert "malformed" in meta_detail(report)


def test_taxonomy_version_pin_is_content_derived():
    assert recheck.CONSUMER_TAXONOMY_VERSION.startswith("consumer-taxonomy-sha256:")
    import hashlib
    expected = hashlib.sha256("|".join(sorted(recheck.CONSUMER_KNOWN_CLASSES)).encode("utf-8")).hexdigest()[:16]
    assert recheck.CONSUMER_TAXONOMY_VERSION == "consumer-taxonomy-sha256:" + expected
    assert recheck.CONSUMER_KNOWN_CLASSES == {
        "content_identity", "semantic_equality", "translation_validation",
        "finite_observation", "producer_declared", "assumed_correspondence",
        "unsupported", "not_established",
    }


def test_metadata_overclaim_does_not_reclassify_consumer_edges(tmp_path):
    # metadata is input only: even when it fails, no consumer edge class changes
    dst = tree(tmp_path)
    def overclaim(doc):
        for artifact in doc["artifacts"]:
            artifact["producer_classification"] = "semantic_equality"
    rewrite_pack(dst, overclaim)
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert check(report, "content_identity")["edge_class"] == "content_identity"
    assert check(report, "content_identity")["status"] == "established"
    assert check(report, "mutation_matrix")["edge_class"] == "content_identity"
    # and never-established edges are untouched by any metadata
    assert {r["edge"] for r in report["never_established"]} == set(recheck.NEVER_ESTABLISHED)


def test_metadata_digest_tampering_still_fails_independently(tmp_path):
    # digest integrity is orthogonal to metadata: tampering fails content identity
    dst = tree(tmp_path)
    target = dst / "payment_ledger.mm"
    target.write_bytes(target.read_bytes() + b"\n")
    report = recheck.recheck(dst)
    assert not report["ok"]
    assert check(report, "content_identity")["status"] == "failed"


def test_business_rows_unaffected_by_metadata_upgrade_attempt(tmp_path):
    # laundering vector: strong metadata claims must not launder business rows
    dst = tree(tmp_path)
    def upgrade(doc):
        for artifact in doc["artifacts"]:
            if artifact["id"] == "requirements_artifact":
                artifact["producer_classification"] = "semantic_equality"
    rewrite_pack(dst, upgrade)
    report = recheck.recheck(dst)
    assert not report["ok"]
    # the business rows themselves are still content_identity scope and the
    # requirement matrix check still pins needs_review on P6/P7/L2/L6
    matrix = check(report, "requirement_matrix")
    assert matrix["status"] == "established"


# --- live taxonomy-version agreement (consumer-pilot#53) ---------------------


def test_real_pack_version_agreement_is_live_no_fallback_note():
    """post-#507 pack declares the version; full matching runs without the
    unversioned-emission fallback note."""
    report = recheck.recheck(PACK)
    detail = meta_detail(report)
    assert check(report, "producer_metadata")["status"] == "established"
    assert "declares no taxonomy version" not in detail
    assert recheck.CONSUMER_TAXONOMY_VERSION in detail


def test_consumer_pin_is_independently_computed_not_copied():
    """the consumer expectation derives from the consumer-pinned vocabulary —
    never read from the pack. A pack declaring a different-looking string that
    happens to match nothing degrades rather than passes."""
    pack_doc = json.loads((PACK / "pack.json").read_text())
    emitted = pack_doc["producer_metadata_taxonomy_version"]
    # agreement is real because both sides derive the same vocabulary digest
    assert emitted == recheck.CONSUMER_TAXONOMY_VERSION
    # and the consumer value is computable without touching the pack at all
    import hashlib
    independent = "consumer-taxonomy-sha256:" + hashlib.sha256(
        "|".join(sorted(recheck.CONSUMER_KNOWN_CLASSES)).encode("utf-8")
    ).hexdigest()[:16]
    assert independent == emitted


def test_plausible_but_wrong_version_degrades_not_passes(tmp_path):
    dst = tree(tmp_path)
    def forged(doc):
        # well-formed but not the consumer-pinned derivation
        doc["producer_metadata_taxonomy_version"] = "consumer-taxonomy-sha256:1111111111111111"
    rewrite_pack(dst, forged)
    report = recheck.recheck(dst)
    assert report["ok"]
    assert check(report, "producer_metadata")["status"] == "not_established"
    assert "structural-only" in meta_detail(report)


def test_degraded_version_leaves_other_checks_untouched(tmp_path):
    """structural-only degradation never reclassifies or weakens any other edge."""
    dst = tree(tmp_path)
    def forged(doc):
        doc["producer_metadata_taxonomy_version"] = "consumer-taxonomy-sha256:1111111111111111"
    rewrite_pack(dst, forged)
    report = recheck.recheck(dst)
    assert report["ok"]
    for c in report["checks"]:
        if c["name"] != "producer_metadata":
            assert c["status"] == "established", c["name"]
    assert {r["edge"] for r in report["never_established"]} == set(recheck.NEVER_ESTABLISHED)


def test_version_field_byte_provenance_honest():
    """the vendored pack is byte-for-byte the post-#507 producer revision —
    digests still verify and the pin names that revision."""
    pin = json.loads((PACK / "PINNED_SOURCE.json").read_text())
    assert pin["producer_revision"] == "eb87ab1c2526934208c7e74163c13976a634bb2d"
    report = recheck.recheck(PACK)
    assert check(report, "content_identity")["status"] == "established"


# --- spec-validation structural boundary (consumer-pilot#63) -----------------

import shutil
import sys as _sys

_sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_payment_ledger_pack as recheck  # noqa: E402

PACK_DIR = Path(__file__).resolve().parent.parent / "evidence" / "payment-ledger-pack"


@pytest.fixture()
def payment_pack_copy(tmp_path):
    dst = tmp_path / "pack"
    shutil.copytree(PACK_DIR, dst)
    return dst


def payment_specval(pack_dir):
    pack = recheck.Pack(pack_dir)
    return recheck.check_spec_validation_boundary(pack)


def rewrite_payment_specval(pack_dir, mutate):
    doc = json.loads((pack_dir / "spec_validation_current.json").read_text())
    mutate(doc)
    (pack_dir / "spec_validation_current.json").write_text(json.dumps(doc))
    return doc


def test_vendored_payment_specval_established(payment_pack_copy):
    check = payment_specval(payment_pack_copy)
    assert check["status"] == "established"
    assert "structural consistency only" in check["detail"]
    assert "never independent solver evidence" in check["detail"]
    # payment validation is clean (valid) — unlike easter3's warning; both are honest
    assert "5 atoms" in check["detail"]


def test_payment_specval_missing_fails_closed(payment_pack_copy):
    (payment_pack_copy / "spec_validation_current.json").unlink()
    assert payment_specval(payment_pack_copy)["status"] == "failed"


def test_payment_specval_malformed_fails_closed(payment_pack_copy):
    (payment_pack_copy / "spec_validation_current.json").write_text("{ corrupt")
    assert payment_specval(payment_pack_copy)["status"] == "failed"


def test_payment_specval_schema_mismatch_fails(payment_pack_copy):
    rewrite_payment_specval(payment_pack_copy, lambda d: d.update(schema="other/v2"))
    assert "schema" in payment_specval(payment_pack_copy)["detail"]


def test_payment_warning_laundering_fails(payment_pack_copy):
    def mutate(d):
        atom = d["atoms"][0]
        checks = atom["checks"]
        key = next(iter(checks))
        checks[key]["status"] = "warning"
        checks[key]["findings"] = ["a finding"]
    rewrite_payment_specval(payment_pack_copy, mutate)
    check = payment_specval(payment_pack_copy)
    assert check["status"] == "failed"
    assert "laundered" in check["detail"]


def test_payment_basis_collapse_fails(payment_pack_copy):
    def mutate(d):
        checks = d["atoms"][0]["checks"]
        key = next(iter(checks))
        checks[key]["basis"] = "hybrid"
    rewrite_payment_specval(payment_pack_copy, mutate)
    assert "must not be collapsed" in payment_specval(payment_pack_copy)["detail"]


def test_payment_summary_inconsistency_fails(payment_pack_copy):
    rewrite_payment_specval(payment_pack_copy, lambda d: d["summary"].update(valid=0))
    assert "summary inconsistency" in payment_specval(payment_pack_copy)["detail"]


def test_payment_trust_boundary_removal_fails(payment_pack_copy):
    rewrite_payment_specval(payment_pack_copy, lambda d: d["validation_provenance"].update(note="validation"))
    assert "trust-boundary" in payment_specval(payment_pack_copy)["detail"]


def test_shared_module_single_owner():
    # consumer-pilot#63: no duplicated rule logic — both lanes delegate to the
    # shared canonical module
    easter3_src = (Path(__file__).resolve().parent.parent / "scripts" / "recheck_easter3_pack.py").read_text()
    payment_src = (Path(__file__).resolve().parent.parent / "scripts" / "recheck_payment_ledger_pack.py").read_text()
    assert "validate_spec_validation_doc" in easter3_src
    assert "validate_spec_validation_doc" in payment_src
    # the severity/vocabulary tables must live only in the shared module
    assert "STATUS_SEVERITY" not in easter3_src
    assert "STATUS_SEVERITY" not in payment_src


def test_payment_digest_binding_covers_specval(payment_pack_copy):
    rewrite_payment_specval(payment_pack_copy, lambda d: d.update(atoms=[]))
    identity = recheck.check_content_identity(recheck.Pack(payment_pack_copy))
    assert identity["status"] == "failed", "digest binding must catch tampered validation bytes"
