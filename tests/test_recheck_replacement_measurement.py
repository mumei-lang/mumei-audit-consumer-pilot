"""Negative-control and positive tests for the replacement-measurement consumer recheck."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import recheck_replacement_measurement as recheck

ROOT = Path(__file__).resolve().parent.parent
REAL_BUNDLE = ROOT / "evidence" / "replacement-measurement"
EV = "artifacts/replacement_measurement"


def mirror(tmp_path: Path) -> Path:
    bundle = tmp_path / "bundle"
    shutil.copytree(REAL_BUNDLE, bundle)
    return bundle


def mutate_json(bundle: Path, rel: str, fn) -> None:
    path = bundle / rel
    doc = json.loads(path.read_text(encoding="utf-8"))
    fn(doc)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")


class TestRealBundlePositive:
    def test_real_vendored_lane_passes(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        assert report["status"] == "pass", json.dumps(report["lane"]["problems"] + report["top_level_problems"], indent=2)[:2000]

    def test_solver_reproduction_explicitly_not_established(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        assert report["solver_reproduction"]["status"] == "not_established"
        assert "never silently treated as verification" in report["solver_reproduction"]["reason"]

    def test_independent_recounts_match_published_facts(self) -> None:
        lane = recheck.run(REAL_BUNDLE)["lane"]
        rec = lane["independent_recomputations"]
        assert rec["row_count"] == 213
        assert rec["routing_recount"]["strict_discriminatory_cases"] == 0
        assert rec["routing_recount"]["fa_routed_final"] == 4
        assert rec["routing_recount"]["fa_routed_baseline"] == 7
        assert rec["routing_recount"]["correct_routed_final"] == 65
        assert rec["routing_recount"]["correct_routed_baseline"] == 88
        assert rec["measurability_loss_rows"] == 1
        assert rec["evidence_refs_resolved"] == "78/78"
        assert rec["v1_inputs_resolved"] is True

    def test_boundary_and_never_established(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        assert "never approval" in report["boundary"]
        for key in ("approval", "correctness", "semantic_equivalence", "live_llm_capability", "solver_reproduction"):
            assert key in report["never_established"]

    def test_producer_commit_machine_verifiable(self) -> None:
        report = recheck.run(REAL_BUNDLE)
        commit = report["producer_commit_consumed"]
        assert commit and len(commit) == 40 and all(c in "0123456789abcdef" for c in commit)


class TestStaleDigest:
    def test_rows_bytes_tampered_breaks_config_pin(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        p = bundle / (EV + "/measurement_rows_input.json")
        p.write_text(p.read_text() + " ", encoding="utf-8")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("rows" in p and "pin" in p for p in report["lane"]["problems"]) or any("digest mismatch" in p for p in report["top_level_problems"])

    def test_config_pin_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["input_digests"]["rows"] = "0" * 64
        mutate_json(bundle, EV + "/measurement_config.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("rows" in p for p in report["lane"]["problems"])

    def test_evidence_ref_digest_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for row in doc["rows"]:
                refs = row.get("evidence_refs")
                if refs and "v0_candidates" in refs:
                    refs["v0_candidates"]["sha256"] = "f" * 64
                    break
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("digest mismatch" in p for p in report["lane"]["problems"])

    def test_vendored_byte_tampered_fails_pinned_source(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        f = bundle / (EV + "/candidates_v1/GO03-D06_run1.json")
        f.write_text(f.read_text() + " ", encoding="utf-8")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("digest mismatch" in p for p in report["top_level_problems"])


class TestMissingArtifact:
    def test_missing_candidates_artifact_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        (bundle / (EV + "/candidates_v1/GO03-D06_run1.json")).unlink()
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_missing_report_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        (bundle / (EV + "/measurement_report.json")).unlink()
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_pinned_source_required_omitted_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
        pin["files"] = [f for f in pin["files"] if "measurement_config" not in f["path"]]
        (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("required entry omitted" in p for p in report["top_level_problems"])


class TestPathTraversal:
    def test_traversal_ref_path_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for row in doc["rows"]:
                refs = row.get("evidence_refs")
                if refs and "v0_candidates" in refs:
                    refs["v0_candidates"]["path"] = "../../../etc/passwd"
                    break
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("unsafe path" in p for p in report["lane"]["problems"])

    def test_absolute_ref_path_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for row in doc["rows"]:
                refs = row.get("evidence_refs")
                if refs and "v0_candidates" in refs:
                    refs["v0_candidates"]["path"] = "/etc/passwd"
                    break
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("unsafe path" in p for p in report["lane"]["problems"])


class TestHiddenApproval:
    def test_approved_true_smuggled_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["approved"] = True
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("approval fabrication" in p for p in report["lane"]["problems"])

    def test_reviewer_signoff_smuggled_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["reviewer_signoff"] = "approved pending final confirmation"
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("signoff" in p for p in report["lane"]["problems"])

    def test_candidate_approval_state_fabricated_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for c in doc.get("candidates") or []:
                c["approval"] = {"state": "approved"}
                break
        # use a v0 artifact with candidates
        target = None
        for f in sorted((bundle / (EV + "/candidates_v0")).glob("*.json")):
            d = json.loads(f.read_text())
            if d.get("candidates"):
                target = f
                break
        assert target is not None
        mutate_json(bundle, str(target.relative_to(bundle)), m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("approval" in p for p in report["lane"]["problems"])

    def test_explicit_negation_allowed(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["reviewer_signoff"] = "no human review recorded"
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert not any("signoff" in p for p in report["lane"]["problems"])


class TestEvidenceGradeWeakening:
    def test_remediation_disclosure_removed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        doc = bundle / "docs/analysis/2026-12-04-replacement-iteration-fixture-measurement.md"
        text = doc.read_text(encoding="utf-8")
        text = text.replace("remediated second execution", "standard execution")
        doc.write_text(text, encoding="utf-8")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("evidence-grade" in p for p in report["lane"]["problems"])

    def test_capability_boundary_removed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        doc = bundle / "docs/analysis/2026-12-04-replacement-iteration-fixture-measurement.md"
        text = doc.read_text(encoding="utf-8")
        text = text.replace("no live LLM capability", "some LLM capability")
        doc.write_text(text, encoding="utf-8")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("live" in p.lower() for p in report["lane"]["problems"])


class TestAggregationTampering:
    def test_discriminatory_count_inflated_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["aggregation"]["discriminatory_routing_cases"] = 5
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("discriminatory" in p and "recount" in p for p in report["lane"]["problems"])

    def test_fa_routing_count_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["aggregation"]["false_acceptance_rows"]["routed_to_review"] = 0
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("false-acceptance" in p for p in report["lane"]["problems"])

    def test_row_level_routing_tampered_recount_catches(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            # flip one FA row to unrouted — recount diverges from aggregation
            for row in doc["rows"]:
                if row.get("is_false_acceptance") and row.get("routed_to_review"):
                    row["routed_to_review"] = False
                    break
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_derivation_flag_tampered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        rows_path = bundle / (EV + "/measurement_rows_input.json")
        rows = json.loads(rows_path.read_text())
        rows[0]["is_false_acceptance"] = not rows[0]["is_false_acceptance"]
        rows_path.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_enrichment_adds_non_evidence_keys_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        rows_path = bundle / (EV + "/measurement_rows_input.json")
        rows = json.loads(rows_path.read_text())
        rows[0]["human_verdict"] = "looks correct"
        rows_path.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"


class TestMeasurabilityLossHonesty:
    def test_measurability_loss_classification_laundered_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            for row in doc["rows"]:
                if row.get("routing_change_classification") == "routing_removed_due_to_measurability_loss":
                    row["terminal_state"] = "draft_candidate_for_review"
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("classification laundering" in p for p in report["lane"]["problems"])


class TestRowShapeFailClosed:
    def test_missing_bool_key_fails_not_crashes(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            del doc["rows"][0]["is_false_acceptance"]
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_wrong_bool_type_fails_not_crashes(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["rows"][0]["is_correct_behavior"] = "yes"
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"

    def test_non_dict_row_fails_not_crashes(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["rows"][0] = "not-a-row"
        mutate_json(bundle, EV + "/measurement_report.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("non-dict row" in p for p in report["lane"]["problems"])

    def test_missing_run_and_id_fail_not_crash(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        rows_path = bundle / (EV + "/measurement_rows_input.json")
        rows = json.loads(rows_path.read_text())
        rows[0].pop("id")
        rows[1].pop("run")
        rows_path.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("malformed row shape" in p for p in report["lane"]["problems"])

    def test_missing_bool_key_in_input_rows_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        rows_path = bundle / (EV + "/measurement_rows_input.json")
        rows = json.loads(rows_path.read_text())
        del rows[0]["routed_to_review"]
        rows_path.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
        report = recheck.run(bundle)
        assert report["status"] == "fail"


class TestUnpinnedExtraFiles:
    def test_extra_unpinned_artifact_fails_closed(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        rogue = bundle / (EV + "/candidates_v1/injected_extra.json")
        rogue.write_text('{"schema": "mumei-agent.spec-refinement-candidates/v1", "candidates": []}\n')
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("unpinned" in p for p in report["top_level_problems"])


class TestMachineReadableEvidenceGrade:
    def test_grade_field_missing_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            del doc["measurement_disclosure"]["evidence_grade"]
        mutate_json(bundle, EV + "/measurement_config.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("evidence-grade weakening" in p for p in report["lane"]["problems"])

    def test_grade_weakened_to_single_shot_claim_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["measurement_disclosure"]["evidence_grade"] = "untouched single-shot pre-registered measurement"
        mutate_json(bundle, EV + "/measurement_config.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("evidence-grade weakening" in p for p in report["lane"]["problems"])

    def test_witness_scaffolding_disclosure_removed_fails(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        def m(doc):
            doc["measurement_disclosure"]["evidence_grade"] = (
                "this is a REMEDIATED second execution, not an untouched single-shot pre-registered measurement"
            )
        mutate_json(bundle, EV + "/measurement_config.json", m)
        report = recheck.run(bundle)
        assert report["status"] == "fail"
        assert any("witness" in p for p in report["lane"]["problems"])

    def test_real_grade_passes_positive(self, tmp_path) -> None:
        bundle = mirror(tmp_path)
        report = recheck.run(bundle)
        assert not any("evidence-grade" in p for p in report["lane"]["problems"])
