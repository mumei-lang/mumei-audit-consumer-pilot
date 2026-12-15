"""Negative-control and positive tests for the payment-readiness consumer recheck.

The vendored bundle is copied to a tmp mirror per test so mutations never
touch the committed evidence. Every mutation must fail closed — a mutation
that still passes means the consumer boundary is not real.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_payment_readiness as recheck

ROOT = Path(__file__).resolve().parent.parent
REAL_BUNDLE = ROOT / "evidence" / "payment-readiness"
LANE = "scenarios/real_migration_payment_ledger"


def mirror(tmp_path: Path) -> Path:
    bundle = tmp_path / "bundle"
    shutil.copytree(REAL_BUNDLE, bundle)
    return bundle


def mutate_json(bundle: Path, rel: str, fn) -> None:
    path = bundle / rel
    doc = json.loads(path.read_text(encoding="utf-8"))
    fn(doc)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def report_path(rel=LANE + "/readiness_report.json"):
    return rel


class TestRealBundlePositive:
    def test_real_vendored_lane_passes(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        assert report["status"] == "pass", json.dumps(report, indent=2)[:2000]

    def test_post_decision_bundle_passes(self):
        report = recheck.run(REAL_BUNDLE.with_name("payment-readiness-post-decision"))
        assert report["status"] == "pass", report
        assert report["lane"]["independent_recomputations"]["traceability_coverage_recount_mismatches"] == []

    def test_historical_limitation_cannot_claim_an_unpinned_decision(self, tmp_path):
        bundle = mirror(tmp_path)
        mutate_json(bundle, report_path(), lambda report: next(
            r for r in report["unformalized_modeling_limitations"] if r["requirement_id"] == "L5"
        ).update(decision="human decision accept"))
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert "L5: readiness decision has no pinned decision source" in report["lane"]["problems"]

    @pytest.mark.parametrize("mutation, expected", [
        ("wrong decision", "L5: readiness limitation does not match pinned decision source"),
        ("missing source", "L5: pinned decision source unavailable or invalid"),
        ("formalized", "L5: current readiness classification must be unformalized"),
    ])
    def test_post_decision_fails_closed(self, tmp_path, mutation, expected):
        bundle = tmp_path / "bundle"
        shutil.copytree(REAL_BUNDLE.with_name("payment-readiness-post-decision"), bundle)
        if mutation == "missing source":
            (bundle / recheck.decision_sources.event_path("payment-ledger", "L5")).unlink()
        elif mutation == "wrong decision":
            mutate_json(bundle, report_path(), lambda report: report["unformalized_modeling_limitations"][0].update(
                decision="human decision accept per another issue"
            ))
        else:
            def promote(report):
                next(row for row in report["requirements"] if row["requirement_id"] == "L5")["classification"] = "formalized"
            mutate_json(bundle, report_path(), promote)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any(expected in p for p in report["lane"]["problems"])

    def test_producer_commit_machine_verifiable(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        commit = report["producer_commit_consumed"]
        assert commit and len(commit) == 40 and all(c in "0123456789abcdef" for c in commit)

    def test_independent_recomputations_present(self) -> None:
        lane = recheck.run(REAL_BUNDLE)["lane"]
        rec = lane["independent_recomputations"]
        assert rec["mutation_recount"]["total"] == 7
        assert rec["traceability_coverage_recount_mismatches"] == []

    def test_boundary_and_never_established(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        assert "never approval" in report["boundary"]
        assert "semantic_equivalence" in report["never_established"]
        assert "approval" in report["never_established"]


class TestStaleDigest:
    def test_input_digest_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["inputs"]["requirements"]["sha256"] = "0" * 64
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("inputs.requirements" in p and "digest mismatch" in p for p in report["lane"]["problems"])

    def test_vendored_bytes_tampered_fails_pinned_source(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        req = bundle / (LANE + "/requirements.json")
        req.write_text(req.read_text() + " ", encoding="utf-8")  # one byte mutation
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("digest mismatch" in p for p in report["top_level_problems"])

    def test_pack_cross_pin_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for a in doc["artifacts"]:
                if a["id"] == "readiness_report":
                    a["sha256"] = "0" * 64
        mutate_json(bundle, LANE + "/evidence/pack.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("cross-pin" in p for p in report["lane"]["problems"])

    def test_chain_pin_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["inputs"]["validation"]["sha256"] = "f" * 64
        mutate_json(bundle, LANE + "/spec_refinement_candidates.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("chain: refinement candidates" in p for p in report["lane"]["problems"])

    def test_requirements_root_pin_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["provenance"]["requirements_sha256"] = "e" * 64
        mutate_json(bundle, LANE + "/agent_traceability.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("root link" in p for p in report["lane"]["problems"])


class TestMissingPin:
    def test_missing_input_digest_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            del doc["inputs"]["traceability"]["sha256"]
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("inputs.traceability" in p for p in report["lane"]["problems"])

    def test_pinned_source_missing_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        (bundle / "PINNED_SOURCE.json").unlink()
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("PINNED_SOURCE.json missing" in p for p in report["top_level_problems"])

    def test_pinned_source_required_entry_omitted_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
        pin["files"] = [f for f in pin["files"] if "readiness_report" not in f["path"]]
        (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("required entry omitted" in p for p in report["top_level_problems"])

    def test_pinned_source_producer_commit_malformed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
        pin["producer_commit"] = "not-a-commit"
        (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("producer_commit" in p for p in report["top_level_problems"])

    def test_pinned_source_wrong_repo_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
        pin["producer_repo"] = "evil/corp"
        (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("producer_repo" in p for p in report["top_level_problems"])


class TestApprovalSmuggling:
    def test_approval_state_fabricated_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["requirements"][0]["approval_state"] = "approved"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("approval" in p for p in report["lane"]["problems"])

    def test_approval_field_records_review_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["approval"] = "approved by reviewer on 2026-12-01"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("approval" in p for p in report["lane"]["problems"])

    def test_coverage_approval_state_smuggled_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["traceability_coverage"]["per_requirement"][0]["approval_state"] = "human_reviewed"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("approval" in p for p in report["lane"]["problems"])

    def test_approved_true_boolean_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["approved"] = True
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("affirmative boolean" in p for p in report["lane"]["problems"])

    def test_reviewer_signoff_key_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["traceability_coverage"]["reviewer_signoff"] = "reviewed and signed off by alice"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_human_approved_key_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["human_approved"] = True
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_adopted_true_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["open_business_decisions"][0]["adopted"] = True
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_explicit_negation_allowed(self, tmp_path) -> None:
        # explicit negations on approval-like keys are honest metadata — must not fail
        bundle = mirror(tmp_path)
        def m(doc):
            doc["reviewer_signoff"] = "no human review recorded"
            doc["adopted"] = False
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        lane_report = recheck.run(bundle)
        approval_problems = [p for p in lane_report["lane"]["problems"] if "signoff" in p or "adopted" in p]
        assert approval_problems == [], approval_problems

    def test_approved_pending_marker_substring_fails(self, tmp_path) -> None:
        # "pending" appearing mid-string in an affirmative claim is NOT a negation
        bundle = mirror(tmp_path)
        def m(doc):
            doc["reviewer_signoff"] = "approved pending final confirmation"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("signoff" in p for p in report["lane"]["problems"])

    def test_approved_but_not_final_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["reviewer_signoff"] = "approved but not final"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("signoff" in p for p in report["lane"]["problems"])

    def test_exact_negation_word_allowed(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["reviewer_signoff"] = "unreviewed"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert not any("signoff" in p for p in report["lane"]["problems"])

    def test_negation_prefix_allowed(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["reviewer_signoff"] = "never performed — no reviewer exists"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert not any("signoff" in p for p in report["lane"]["problems"])


class TestSemanticEquivalenceOverclaim:
    def test_semantic_equivalence_claimed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["semantic_equivalence"] = "established — host behavior matches exactly"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("semantic" in p for p in report["lane"]["problems"])


class TestHiddenOpenDecision:
    def test_open_decision_removed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["open_business_decisions"] = [d for d in doc["open_business_decisions"] if d["requirement_id"] != "P6"]
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("P6" in p and "missing or hidden" in p for p in report["lane"]["problems"])

    def test_open_decision_text_stripped_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for d in doc["open_business_decisions"]:
                if d["requirement_id"] == "P7":
                    d["business_decision"] = None
                    d["decision"] = None
                    d["rationale"] = None
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("P7" in p and "no decision/rationale text" in p for p in report["lane"]["problems"])


class TestMisclassifiedLimitation:
    def test_limitation_moved_into_business_decisions_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            lim = next(d for d in doc["unformalized_modeling_limitations"] if d["requirement_id"] == "L3")
            doc["unformalized_modeling_limitations"] = [d for d in doc["unformalized_modeling_limitations"] if d["requirement_id"] != "L3"]
            doc["open_business_decisions"].append(lim)
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        problems = report["lane"]["problems"]
        assert any("misclassified" in p or "not surfaced in their own class" in p for p in problems)

    def test_limitations_dropped_entirely_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["unformalized_modeling_limitations"] = []
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"


class TestTamperedCoverage:
    def test_zero_coverage_fact_erased_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for e in doc["traceability_coverage"]["per_requirement"]:
                if e["requirement_id"] == "REQ-P6":
                    e["linked_clause_count"] = 2
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("REQ-P6" in p or "recount" in p for p in report["lane"]["problems"])

    def test_coverage_note_weakened_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["traceability_coverage"]["note"] = "coverage looks good"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("coverage note" in p for p in report["lane"]["problems"])


class TestWeakenedBoundary:
    def test_boundary_negation_removed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["boundary"] = "readiness packaging — everything is fine"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("boundary missing required negation" in p for p in report["lane"]["problems"])

    def test_readiness_note_approval_negation_removed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["readiness_note"] = "ready — approved-equivalent packaging complete"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("never-approval" in p or "never approval" in p for p in report["lane"]["problems"])

    def test_mutation_caution_weakened_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["mutation_evidence"]["accepted_control_caution"] = "controls pass — correctness assured"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("caution" in p for p in report["lane"]["problems"])

    def test_readiness_outside_vocabulary_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["readiness"] = "production_ready"
        mutate_json(bundle, LANE + "/readiness_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("vocabulary" in p for p in report["lane"]["problems"])


class TestNeverReadAsApproval:
    def test_passing_lane_is_consistency_only(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        assert report["status"] == "pass"
        lane = report["lane"]
        assert lane["readiness_observed"] == "ready_for_human_review"
        # the consumer never upgrades: the boundary and never_established travel with every pass
        assert "never approval" in report["boundary"]
        assert lane["independent_recomputations"]["chain_digests_match"] is True
