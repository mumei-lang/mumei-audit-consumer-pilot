"""consumer-pilot#81 — negative-test-heavy suite for the independent multi-round
measurement re-checker. Each test mutates real vendored evidence and asserts the
specific detection, never mere non-emptiness."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import recheck_multi_round_measurement as rc  # noqa: E402


def _report():
    return json.loads((rc.BUNDLE / "measurement-output/measurement_report.json").read_text())


def _problems(report):
    problems, _ = rc.recheck_report(report, rc.BUNDLE)
    return problems


def _mutate_row(report, row_id, fn):
    for row in report["rows"]:
        if row["row_id"] == row_id:
            fn(row["series"])
            return
    raise AssertionError(f"row {row_id} not found in fixture report")


class TestHonestPack:
    def test_vendored_pack_rechecks_established(self):
        result = rc.run_recheck(rc.BUNDLE)
        assert result["overall"] == "established", result["problems"]
        assert result["problems"] == []

    def test_per_input_outcomes_machine_readable(self):
        result = rc.run_recheck(rc.BUNDLE)
        per_input = result["outcomes"]["per_input"]
        assert per_input["pinned_source_integrity"] == "established"
        assert per_input["measurement_report"] == "established"
        per_series = result["outcomes"]["per_series"]
        assert len(per_series) == 6  # all fixture rows cross-checked
        assert all(v == "established" for v in per_series.values())

    def test_pin_integrity_established(self):
        pin = json.loads((rc.BUNDLE / "PINNED_SOURCE.json").read_text())
        assert rc.validate_pinned_source(pin, rc.BUNDLE) == []

    def test_never_established_vocabulary_present(self):
        result = rc.run_recheck(rc.BUNDLE)
        for token in ("approval", "correctness", "semantic_equivalence", "live_backend_behavior", "specification_adequacy"):
            assert token in result["never_established"]
        assert result["limitations"]


class TestDigestAndSchema:
    def test_negative_fixture_digest_mismatch(self):
        report = _report()
        report["input_digests"]["fixture_sha256"] = "0" * 64
        problems = _problems(report)
        assert any("fixture digest mismatch" in p for p in problems)

    def test_negative_stale_schema(self):
        report = _report()
        report["schema"] = "mumei-agent.multi-round-fixture-measurement/v0"
        assert any("schema mismatch" in p for p in _problems(report))

    def test_negative_series_stale_schema(self):
        report = _report()
        report["rows"][0]["series"]["schema"] = "stale"
        assert any("schema mismatch" in p for p in _problems(report))

    def test_negative_pin_digest_mismatch(self, tmp_path):
        pin = json.loads((rc.BUNDLE / "PINNED_SOURCE.json").read_text())
        pin["files"][0]["sha256"] = "0" * 64
        problems = rc.validate_pinned_source(pin, rc.BUNDLE)
        assert any("digest mismatch" in p for p in problems)

    def test_negative_pin_file_missing(self):
        pin = json.loads((rc.BUNDLE / "PINNED_SOURCE.json").read_text())
        pin["files"].append({"path": "measurement-output/ghost.json", "sha256": "0" * 64, "bytes": 1})
        problems = rc.validate_pinned_source(pin, rc.BUNDLE)
        assert any("file missing" in p for p in problems)


class TestLineage:
    def test_negative_lineage_gap(self):
        report = _report()
        def gap(series):
            for rd in series["rounds"]:
                if rd.get("version_index") == 2 and rd.get("validation_outcome") == "validation_completed":
                    rd["parent_draft_sha256"] = "f" * 64
        _mutate_row(report, "no-progress-cap", gap)
        assert any("lineage gap" in p for p in _problems(report))

    def test_negative_anchor_not_bound(self):
        report = _report()
        def anchor_break(series):
            for rd in series["rounds"]:
                if rd.get("version_index") == 1 and rd.get("validation_outcome") == "validation_completed":
                    rd["parent_draft_sha256"] = "0" * 64
        _mutate_row(report, "clean-termination", anchor_break)
        assert any("does not bind the pinned initial draft anchor" in p for p in _problems(report))

    def test_negative_skipped_predecessor_unverifiable(self):
        report = _report()
        def skip(series):
            # drop v1's committed record but keep v2 — v2's anchor becomes unverifiable
            series["rounds"] = [rd for rd in series["rounds"] if not (
                rd.get("version_index") == 1 and rd.get("validation_outcome") == "validation_completed")]
        _mutate_row(report, "no-progress-cap", skip)
        assert any("never assumed" in p or "unverifiable" in p for p in _problems(report))

    def test_negative_double_committed_version(self):
        report = _report()
        def double(series):
            committed = [rd for rd in series["rounds"] if rd.get("validation_outcome") == "validation_completed" and "draft_sha256" in rd]
            if committed:
                series["rounds"].append(dict(committed[0]))
        _mutate_row(report, "clean-termination", double)
        assert any("committed twice" in p for p in _problems(report))


class TestTerminalStateEnforcement:
    def test_negative_terminal_state_missing_key(self):
        report = _report()
        def drop(series):
            for rd in series["rounds"]:
                if rd.get("validation_outcome") == "validation_completed":
                    rd.pop("terminal_state", None)
        _mutate_row(report, "clean-termination", drop)
        assert any("missing terminal_state" in p for p in _problems(report))

    def test_negative_terminal_state_null(self):
        report = _report()
        def nullify(series):
            for rd in series["rounds"]:
                if rd.get("validation_outcome") == "validation_completed":
                    rd["terminal_state"] = None
        _mutate_row(report, "clean-termination", nullify)
        assert any("missing terminal_state" in p for p in _problems(report))

    def test_negative_terminal_state_unknown_vocabulary(self):
        report = _report()
        def bogus(series):
            for rd in series["rounds"]:
                if rd.get("validation_outcome") == "validation_completed":
                    rd["terminal_state"] = "invented_state"
        _mutate_row(report, "clean-termination", bogus)
        assert any("outside canonical vocabulary" in p for p in _problems(report))


class TestAccountingPartition:
    def test_negative_infrastructure_recount_mismatch(self):
        report = _report()
        _mutate_row(report, "infrastructure-failure", lambda s: s["accounting"]["infrastructure"].update(backend_failure=1))
        assert any("independently recounted" in p for p in _problems(report))

    def test_negative_semantic_total_mismatch(self):
        report = _report()
        def lie(series):
            key = next(iter(series["accounting"]["semantic"]), None)
            if key:
                series["accounting"]["semantic"][key] += 5
        _mutate_row(report, "clean-termination", lie)
        assert any("semantic accounting total" in p for p in _problems(report))

    def test_negative_partition_double_counting(self):
        report = _report()
        def double_count(series):
            key = next(iter(series["accounting"]["infrastructure"]), None) or "backend_failure"
            series["accounting"]["semantic"][key] = 1
        _mutate_row(report, "infrastructure-failure", double_count)
        assert any("double-counted across partitions" in p for p in _problems(report))


class TestBurdenCoverage:
    def test_negative_sparse_burden_as_complete(self):
        report = _report()
        _mutate_row(report, "sparse-burden", lambda s: s.update(burden_established=True))
        assert any("sparse coverage presented as complete" in p for p in _problems(report))

    def test_negative_coverage_missing_versions_lie(self):
        report = _report()
        _mutate_row(report, "sparse-burden", lambda s: s["burden_coverage"].update(missing_versions=[]))
        assert any("contradicts per-version ground truth" in p for p in _problems(report))

    def test_negative_burden_decrease(self):
        report = _report()
        def decrease(series):
            if len(series["burden_series"]) >= 2:
                series["burden_series"][-1] = 0
        _mutate_row(report, "no-progress-cap", decrease)
        assert any("burden decreased" in p for p in _problems(report))

    def test_negative_burden_series_length_lie(self):
        report = _report()
        _mutate_row(report, "sparse-burden", lambda s: s.update(burden_series=[10, 20, 30]))
        problems = _problems(report)
        assert any("burden_series length" in p or "sparse" in p for p in problems)

    def test_negative_per_version_dropped(self):
        report = _report()
        _mutate_row(report, "clean-termination", lambda s: s.pop("burden_per_version"))
        assert any("burden_per_version missing" in p for p in _problems(report))

    def test_honest_sparse_series_not_flagged(self):
        """the vendored sparse-burden row is honest — recheck must not false-positive it"""
        result = rc.run_recheck(rc.BUNDLE)
        assert result["overall"] == "established"
        report = _report()
        for row in report["rows"]:
            if row["row_id"] == "sparse-burden":
                assert row["series"]["burden_established"] is False
                assert row["series"]["burden_coverage"]["missing_versions"]


class TestArtifactReferences:
    def test_negative_missing_artifact(self):
        report = _report()
        def break_ref(series):
            refs = series.get("committed_draft_refs") or []
            if refs:
                refs[0]["ref"]["path"] = "committed-drafts/nonexistent.json"
        _mutate_row(report, "clean-termination", break_ref)
        assert any("referenced draft artifact missing" in p for p in _problems(report))

    def test_negative_artifact_digest_mismatch(self):
        report = _report()
        def corrupt(series):
            refs = series.get("committed_draft_refs") or []
            if refs:
                refs[0]["ref"]["sha256"] = "0" * 64
        _mutate_row(report, "clean-termination", corrupt)
        problems = _problems(report)
        assert any("digest mismatch" in p or "anchor" in p for p in problems)

    def test_negative_duplicate_artifact_path_overwrite(self):
        report = _report()
        def dup(series):
            refs = series.get("committed_draft_refs") or []
            if len(refs) >= 2:
                refs[1]["ref"]["path"] = refs[0]["ref"]["path"]
        _mutate_row(report, "clean-termination", dup)
        assert any("overwrite collapses" in p for p in _problems(report))

    def test_negative_path_escape_reference(self):
        report = _report()
        def escape(series):
            refs = series.get("committed_draft_refs") or []
            if refs:
                refs[0]["ref"]["path"] = "../outside.json"
        _mutate_row(report, "clean-termination", escape)
        assert any("not a stable relative reference" in p for p in _problems(report))


class TestEvidenceHonesty:
    def test_negative_validator_claim_without_evidence(self):
        report = _report()
        for row in report["rows"]:
            row["series"].pop("series_validation_problems", None)
        assert any("never assumed" in p for p in _problems(report))

    def test_negative_summed_burden_key(self):
        report = _report()
        report["combined_total_burden"] = 42
        assert any("must remain siblings" in p for p in _problems(report))

    def test_negative_forbidden_positive_claim(self):
        report = _report()
        report["approved"] = True
        assert any("forbidden positive claim" in p for p in _problems(report))

    def test_negative_fabricated_additive_evidence(self):
        report = _report()
        report["additive_evidence_applicability"]["escape_evidence"] = "produced and clean"
        assert any("fabricated evidence" in p for p in _problems(report))

    def test_negative_results_machine_visible(self):
        result = rc.run_recheck(rc.BUNDLE)
        assert result["outcomes"]["negative_results_count"] >= 3  # cap/bound stops are honest negative results

    def test_evidence_absence_not_zero(self):
        """limitations never silently assume verifier reproduction"""
        result = rc.run_recheck(rc.BUNDLE)
        blob = json.dumps(result)
        assert "not_established" in blob
        assert '"solver_reproduction": "established"' not in blob.lower()


class TestCli:
    def test_cli_runs_and_exit_zero_on_honest_pack(self):
        result = subprocess.run(
            [sys.executable, "scripts/recheck_multi_round_measurement.py"],
            capture_output=True, text=True, cwd=REPO,
        )
        assert result.returncode == 0, result.stderr
        assert "established" in result.stdout

    def test_cli_json_machine_readable(self):
        result = subprocess.run(
            [sys.executable, "scripts/recheck_multi_round_measurement.py", "--json"],
            capture_output=True, text=True, cwd=REPO,
        )
        assert result.returncode == 0
        parsed = json.loads(result.stdout)
        assert parsed["schema"] == rc.REPORT_SCHEMA


def _v2_provenance(**overrides):
    prov = {
        "epistemic_typing": rc.V2_PROVENANCE_SCHEMA,
        "established": {
            "mumei_bin_present": True,
            "mumei_bin_sha256": "a" * 64,
            "mumei_bin_resolved_path": "/x/mumei",
        },
        "inferred": {
            "mumei_source_commit": "not_established — no verifier binary",
            "mumei_source_commit_basis": "not_established",
            "inference_ceiling": rc.V2_INFERENCE_CEILING,
        },
    }
    for key, value in overrides.items():
        prov[key] = value
    return prov


class TestV2ProvenanceValidation:
    """consumer-pilot#89: independent structural validation of v2 verifier
    provenance — never importing producer code."""

    def test_positive_control_valid_v2_accepted(self):
        assert rc.validate_v2_provenance(_v2_provenance(), "t") == []

    def test_positive_control_commit_with_exact_basis_accepted(self):
        prov = _v2_provenance()
        prov["inferred"]["mumei_source_commit"] = "b" * 40
        prov["inferred"]["mumei_source_commit_basis"] = rc.V2_INFERENCE_BASIS
        assert rc.validate_v2_provenance(prov, "t") == []

    def test_negative_flat_v1_rejected(self):
        legacy = {
            "mumei_bin_present": True,
            "mumei_bin_sha256": "a" * 64,
            "mumei_bin_resolved_path": "/x",
            "mumei_source_commit": "b" * 40,
        }
        problems = rc.validate_v2_provenance(legacy, "t")
        assert problems
        assert any("epistemic_typing" in p or "established block" in p for p in problems)

    def test_negative_commit_without_basis_rejected(self):
        prov = _v2_provenance()
        prov["inferred"]["mumei_source_commit"] = "b" * 40
        # basis stays "not_established" — trust-root-shaped
        problems = rc.validate_v2_provenance(prov, "t")
        assert any("trust root" in p for p in problems)

    def test_negative_upgraded_labels_rejected(self):
        for bad in ("verified", "trust_root", "trusted", "attested"):
            prov = _v2_provenance()
            prov["inferred"]["mumei_source_commit"] = "b" * 40
            prov["inferred"]["mumei_source_commit_basis"] = bad
            problems = rc.validate_v2_provenance(prov, "t")
            assert problems, bad

    def test_negative_upgraded_extra_key_rejected(self):
        prov = _v2_provenance()
        prov["inferred"]["build_attestation"] = "verified"
        assert rc.validate_v2_provenance(prov, "t")

    def test_negative_missing_established_block(self):
        prov = _v2_provenance()
        del prov["established"]
        assert rc.validate_v2_provenance(prov, "t")

    def test_negative_missing_inferred_block(self):
        prov = _v2_provenance()
        del prov["inferred"]
        assert rc.validate_v2_provenance(prov, "t")

    def test_negative_missing_block_keys(self):
        for key in ("mumei_bin_present", "mumei_bin_sha256", "mumei_bin_resolved_path"):
            prov = _v2_provenance()
            del prov["established"][key]
            assert rc.validate_v2_provenance(prov, "t"), key
        for key in ("mumei_source_commit", "mumei_source_commit_basis", "inference_ceiling"):
            prov = _v2_provenance()
            del prov["inferred"][key]
            assert rc.validate_v2_provenance(prov, "t"), key

    def test_negative_weakened_ceiling_rejected(self):
        prov = _v2_provenance()
        prov["inferred"]["inference_ceiling"] = "trustworthy metadata"
        assert rc.validate_v2_provenance(prov, "t")

    def test_negative_non_bool_presence_rejected(self):
        prov = _v2_provenance()
        prov["established"]["mumei_bin_present"] = "true"
        assert rc.validate_v2_provenance(prov, "t")

    def test_negative_non_hex_digest_rejected(self):
        prov = _v2_provenance()
        prov["established"]["mumei_bin_sha256"] = "zz" * 32
        assert rc.validate_v2_provenance(prov, "t")

    def test_negative_wrong_typing_version_rejected(self):
        prov = _v2_provenance()
        prov["epistemic_typing"] = "mumei-agent.verifier-provenance/v1"
        assert rc.validate_v2_provenance(prov, "t")


class TestProvenanceScanInReport:
    """The whole vendored report blob is scanned: any provenance anywhere must
    be exact v2; flat v1 shapes are schema drift; absence is honest."""

    def test_positive_control_vendored_report_absence_is_honest(self):
        report = _report()
        problems = _problems(report)
        assert problems == []

    def test_negative_flat_v1_nested_in_report_rejected(self):
        report = _report()
        report["rows"][0]["series"]["verifier_provenance_block"] = {
            "mumei_bin_present": True,
            "mumei_bin_sha256": "a" * 64,
        }
        problems = _problems(report)
        assert any("flat v1" in p for p in problems)

    def test_negative_valid_shaped_but_upgraded_provenance_in_report_rejected(self):
        report = _report()
        report["rows"][0]["verifier_provenance"] = _v2_provenance()
        report["rows"][0]["verifier_provenance"]["inferred"]["mumei_source_commit"] = "b" * 40
        problems = _problems(report)
        assert any("trust root" in p for p in problems)

    def test_positive_control_valid_v2_in_report_accepted(self):
        report = _report()
        report["rows"][0]["verifier_provenance"] = _v2_provenance()
        assert _problems(report) == []

    def test_negative_missing_applicability_keys_rejected(self):
        for key in ("escape_evidence", "witness_evidence"):
            report = _report()
            del report["additive_evidence_applicability"][key]
            problems = _problems(report)
            assert any(key in p for p in problems), key

    def test_negative_applicability_not_honest_rejected(self):
        report = _report()
        report["additive_evidence_applicability"]["escape_evidence"] = "measured live"
        problems = _problems(report)
        assert any("escape_evidence" in p for p in problems)

    def test_provenance_boundary_three_way_epistemic_split(self):
        # absent provenance: finite negative observation, never "established"
        report = _report()
        _, outcomes = rc.recheck_report(report, rc.BUNDLE)
        assert outcomes["provenance_present"] == 0
        assert outcomes["provenance_boundary"] == "not_applicable"
        # malformed provenance present: not_established
        report = _report()
        report["rows"][0]["verifier_provenance"] = {"mumei_bin_present": True}
        _, outcomes = rc.recheck_report(report, rc.BUNDLE)
        assert outcomes["provenance_present"] == 1
        assert outcomes["provenance_boundary"] == "not_established"
        # valid provenance present: established — and not vacuously
        report = _report()
        report["rows"][0]["verifier_provenance"] = _v2_provenance()
        _, outcomes = rc.recheck_report(report, rc.BUNDLE)
        assert outcomes["provenance_present"] == 1
        assert outcomes["provenance_boundary"] == "established"

    def test_provenance_present_counts_multiple_blocks(self):
        report = _report()
        report["rows"][0]["verifier_provenance"] = _v2_provenance()
        report["rows"][1]["verifier_provenance"] = _v2_provenance()
        _, outcomes = rc.recheck_report(report, rc.BUNDLE)
        assert outcomes["provenance_present"] == 2
        assert outcomes["provenance_boundary"] == "established"

    def test_negative_mixed_valid_and_malformed_is_not_established(self):
        report = _report()
        report["rows"][0]["verifier_provenance"] = _v2_provenance()
        report["rows"][1]["verifier_provenance"] = {"mumei_bin_present": True}
        _, outcomes = rc.recheck_report(report, rc.BUNDLE)
        assert outcomes["provenance_present"] == 2
        assert outcomes["provenance_boundary"] == "not_established"

    def test_not_applicable_never_collapses_to_established_vocabulary(self):
        report = _report()
        _, outcomes = rc.recheck_report(report, rc.BUNDLE)
        assert outcomes["provenance_boundary"] != "established"
        assert "not_applicable" in outcomes["provenance_boundary"]


class TestApplicabilityHonestyLaundering:
    """#90 review: token-substring meaning inference is laundering-prone."""

    def test_negative_mixed_wording_produced_anyway_rejected(self):
        report = _report()
        report["additive_evidence_applicability"]["escape_evidence"] = "not_applicable wording but produced anyway"
        problems = _problems(report)
        assert any("produced" in p for p in problems)

    def test_negative_produced_with_negation_still_rejected(self):
        report = _report()
        report["additive_evidence_applicability"]["witness_evidence"] = "not_applicable — evidence not produced here"
        problems = _problems(report)
        assert any("produced" in p and "launder" in p or "produced" in p for p in problems)

    def test_negative_substring_not_applicable_rejected(self):
        for bad in (
            "measured, not_applicable in this context",
            "xnot_applicable",
            "not_applicablex",
            "NOT_APPLICABLE — replay",
            "not applicable — replay",
        ):
            report = _report()
            report["additive_evidence_applicability"]["escape_evidence"] = bad
            problems = _problems(report)
            assert any("canonical" in p or "produced" in p for p in problems), bad

    def test_positive_control_canonical_label_accepted(self):
        report = _report()
        assert _problems(report) == []
        report["additive_evidence_applicability"]["escape_evidence"] = "not_applicable"
        report["additive_evidence_applicability"]["witness_evidence"] = "not_applicable — deterministic replay, never zero"
        assert _problems(report) == []

    def test_negative_non_string_value_rejected(self):
        report = _report()
        report["additive_evidence_applicability"]["escape_evidence"] = {"status": "not_applicable"}
        problems = _problems(report)
        assert any("canonical" in p for p in problems)
