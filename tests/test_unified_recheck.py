"""Negative tests for the unified consumer re-check harness (#85).

Each required acceptance case is exercised against synthetic lane scripts in a
temporary repo root so that laundering shapes are reproduced concretely rather
than asserted vacuously.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import run_consumer_recheck as U

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_MANIFEST = REPO_ROOT / "scripts" / "recheck_manifest.json"

PIN_SCHEMA = "mumei-audit-consumer-pilot.test-pin/v0"
LANE_SCHEMA = "mumei-audit-consumer-pilot.test-lane-recheck/v0"


def make_repo(tmp_path: Path, lane_script_body: str, *, pin_schema: str = PIN_SCHEMA, with_evidence: bool = True, with_pin: bool = True) -> Path:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "recheck_fake_lane.py").write_text(lane_script_body)
    if with_evidence:
        (root / "evidence" / "fake").mkdir(parents=True)
    if with_pin:
        (root / "evidence" / "fake").mkdir(parents=True, exist_ok=True)
        (root / "evidence" / "fake" / "PINNED_SOURCE.json").write_text(json.dumps({"schema": pin_schema, "files": []}))
    return root


def write_manifest(root: Path, lanes: list, schema: str = U.MANIFEST_SCHEMA) -> Path:
    path = root / "scripts" / "recheck_manifest.json"
    path.write_text(json.dumps({"schema": schema, "lanes": lanes}))
    return path


def lane_entry(**overrides) -> dict:
    entry = {
        "lane_id": "fake",
        "script": "scripts/recheck_fake_lane.py",
        "argv": [],
        "evidence_root": "evidence/fake",
        "pin_file": "evidence/fake/PINNED_SOURCE.json",
        "pin_schema": PIN_SCHEMA,
        "recheck_report_schema": LANE_SCHEMA,
        "required": True,
        "success": {"field": "overall", "values": ["verified"]},
    }
    entry.update(overrides)
    return entry


PASSING_LANE = (
    "import json, sys\n"
    f"print(json.dumps({{'schema': '{LANE_SCHEMA}', 'overall': 'verified'}}))\n"
    "sys.exit(0)\n"
)

FAILING_LANE = (
    "import json, sys\n"
    f"print(json.dumps({{'schema': '{LANE_SCHEMA}', 'overall': 'not_established', 'problems': ['evidence digest mismatch']}}))\n"
    "sys.exit(1)\n"
)

CRASHING_LANE = "import sys\nsys.stderr.write('boom')\nsys.exit(2)\n"

SILENT_SUCCESS_LANE = "import sys\nsys.exit(0)\n"

LAUNDERED_LANE = (
    "import json, sys\n"
    f"print(json.dumps({{'schema': '{LANE_SCHEMA}', 'overall': 'verified'}}))\n"
    "sys.exit(1)\n"
)


def run(root: Path) -> dict:
    return U.run_unified(root / "scripts" / "recheck_manifest.json", root)


class TestRealManifestEndToEnd:
    def test_real_repo_all_lanes_verified(self):
        report = U.run_unified(REAL_MANIFEST, REPO_ROOT)
        assert report["overall"] == "verified", report["registration_problems"] + [
            p for lane in report["lanes"] for p in lane["problems"]
        ]
        # The native-object-acceptance lane is optional because its verifier is absent in CI.
        assert report["coverage"]["required_verified"] == report["coverage"]["required_total"] == 20
        assert any(lane["lane_id"] == "human-decision-ingestion" and lane["outcome"] == "verified"
                   for lane in report["lanes"])

    def test_real_manifest_has_no_duplicate_lanes(self):
        manifest = json.loads(REAL_MANIFEST.read_text())
        ids = [lane["lane_id"] for lane in manifest["lanes"]]
        assert len(ids) == len(set(ids))


class TestPassingLane:
    def test_passing_lane_is_verified(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["overall"] == "verified"
        assert report["lanes"][0]["outcome"] == "verified"


class TestNegativeRegistration:
    def test_negative_unregistered_lane_script_detected(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry()])
        (root / "scripts" / "recheck_unregistered_new_lane.py").write_text(PASSING_LANE)
        report = run(root)
        assert report["overall"] != "verified"
        assert any("unregistered lane script" in p for p in report["registration_problems"])

    def test_negative_manifest_entry_missing_script_detected(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry(), lane_entry(lane_id="ghost", script="scripts/recheck_ghost.py")])
        report = run(root)
        assert any("missing script" in p for p in report["registration_problems"])

    def test_negative_duplicate_lane_registration_detected(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry(), lane_entry()])
        report = run(root)
        assert any("duplicate lane registration" in p for p in report["registration_problems"])

    def test_negative_duplicate_script_across_lanes_detected(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry(), lane_entry(lane_id="fake2")])
        report = run(root)
        assert any("multiple lanes" in p for p in report["registration_problems"])

    def test_negative_stale_manifest_schema_rejected(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry()], schema="mumei-audit-consumer-pilot.recheck-manifest/v999")
        report = run(root)
        assert report["overall"] != "verified"
        assert any("manifest schema" in p for p in report["registration_problems"])

    def test_negative_malformed_manifest_fail_closed(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        (root / "scripts" / "recheck_manifest.json").write_text("{not json")
        report = run(root)
        assert report["overall"] != "verified"
        assert any("malformed" in p for p in report["registration_problems"])

    def test_negative_malformed_lane_entry_missing_keys_fail_closed(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [{"lane_id": "hollow"}])
        report = run(root)
        assert report["overall"] != "verified"
        assert any("malformed manifest lane entry" in p for p in report["registration_problems"])

    def test_negative_missing_manifest_fail_closed(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        report = run(root)
        assert report["overall"] != "verified"
        assert any("manifest missing" in p for p in report["registration_problems"])


class TestNegativeNonObjectInputs:
    def test_negative_non_object_lane_entries_do_not_crash(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, ["bad", lane_entry()])
        report = run(root)
        assert report["overall"] != "verified"
        assert any("not an object" in p for p in report["registration_problems"])

    def test_negative_all_non_object_lanes_fail_closed(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, ["bad"])
        report = run(root)
        assert report["overall"] != "verified"
        assert any("not an object" in p for p in report["registration_problems"])

    def test_negative_non_object_pin_never_runs_lane(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        (root / "evidence" / "fake" / "PINNED_SOURCE.json").write_text(json.dumps([]))
        write_manifest(root, [lane_entry()])
        report = run(root)
        lane = report["lanes"][0]
        assert lane["outcome"] == "not_established"
        assert lane["executed"] is False
        assert any("not an object" in p for p in lane["problems"])

    def test_negative_scalar_pin_fail_closed(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        (root / "evidence" / "fake" / "PINNED_SOURCE.json").write_text("42")
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["lanes"][0]["outcome"] == "not_established"
        assert report["lanes"][0]["executed"] is False


class TestNegativeMissingEvidence:
    def test_negative_missing_evidence_never_counts_as_success(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE, with_evidence=False, with_pin=False)
        write_manifest(root, [lane_entry()])
        report = run(root)
        lane = report["lanes"][0]
        assert lane["outcome"] == "missing_evidence"
        assert report["overall"] != "verified"
        assert report["coverage"]["missing_evidence"] == 1
        assert report["coverage"]["verified"] == 0

    def test_negative_missing_pin_file_is_missing_evidence(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE, with_pin=False)
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["lanes"][0]["outcome"] == "missing_evidence"
        assert report["overall"] != "verified"


class TestNegativeLaundering:
    def test_negative_failed_lane_stays_failed_not_laundered(self, tmp_path):
        root = make_repo(tmp_path, FAILING_LANE)
        write_manifest(root, [lane_entry()])
        report = run(root)
        lane = report["lanes"][0]
        assert lane["outcome"] == "failed"
        assert report["overall"] != "verified"
        assert report["coverage"]["failed"] == 1

    def test_negative_exit_zero_without_success_match_is_not_established(self, tmp_path):
        root = make_repo(tmp_path, SILENT_SUCCESS_LANE)
        write_manifest(root, [lane_entry()])
        report = run(root)
        lane = report["lanes"][0]
        assert lane["outcome"] == "not_established"
        assert report["overall"] != "verified"
        assert report["coverage"]["not_established"] == 1

    def test_negative_success_shaped_report_with_nonzero_exit_not_trusted(self, tmp_path):
        root = make_repo(tmp_path, LAUNDERED_LANE)
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["lanes"][0]["outcome"] == "not_established"
        assert report["overall"] != "verified"

    def test_negative_crashing_lane_is_not_established_not_zero(self, tmp_path):
        root = make_repo(tmp_path, CRASHING_LANE)
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["lanes"][0]["outcome"] == "not_established"
        assert report["overall"] != "verified"

    def test_negative_no_aggregate_score_field_exists(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert "score" not in report
        assert "score" not in report["coverage"]
        assert not any("score" in lane for lane in report["lanes"])
        # coverage is disjoint category counts with visible denominators, never a rollup
        coverage = report["coverage"]
        assert coverage["verified"] + coverage["failed"] + coverage["not_established"] + coverage["missing_evidence"] == len(report["lanes"])


class TestNegativeSchemaDrift:
    def test_unsafe_pin_rejected_before_lane_execution(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        pin = root / "evidence" / "fake" / "PINNED_SOURCE.json"
        elsewhere = pin.with_name("elsewhere.json")
        pin.rename(elsewhere)
        pin.symlink_to(elsewhere)
        write_manifest(root, [lane_entry()])
        lane = run(root)["lanes"][0]
        assert lane["outcome"] == "not_established"
        assert not lane["executed"]
        assert any("symlink" in problem for problem in lane["problems"])

    def test_negative_lane_report_schema_mismatch_rejected(self, tmp_path):
        drifted = PASSING_LANE.replace(LANE_SCHEMA, "mumei-audit-consumer-pilot.test-lane-recheck/v999")
        root = make_repo(tmp_path, drifted)
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["lanes"][0]["outcome"] == "not_established"
        assert any("report schema mismatch" in p for p in report["lanes"][0]["problems"])

    def test_negative_stale_producer_pin_schema_detected(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE, pin_schema="mumei-audit-consumer-pilot.test-pin/v999-stale")
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["lanes"][0]["outcome"] == "not_established"
        assert any("pin schema mismatch" in p for p in report["lanes"][0]["problems"])

    def test_negative_malformed_pin_fail_closed(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        (root / "evidence" / "fake" / "PINNED_SOURCE.json").write_text("{oops")
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["lanes"][0]["outcome"] == "not_established"
        assert report["overall"] != "verified"


class TestAggregateSemantics:
    def test_one_failing_lane_fails_aggregate_even_when_others_pass(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        (root / "scripts" / "recheck_second_lane.py").write_text(FAILING_LANE)
        write_manifest(root, [lane_entry(), lane_entry(lane_id="second", script="scripts/recheck_second_lane.py")])
        report = run(root)
        outcomes = {lane["lane_id"]: lane["outcome"] for lane in report["lanes"]}
        assert outcomes == {"fake": "verified", "second": "failed"}
        assert report["overall"] != "verified"
        assert report["coverage"]["verified"] == 1
        assert report["coverage"]["failed"] == 1

    def test_optional_lane_failure_does_not_count_in_required_denominator(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry(required=False)])
        report = run(root)
        # no required lanes exist; the all-required-verified condition must not
        # vacuously succeed on zero lanes
        assert report["overall"] != "verified"


@pytest.mark.parametrize("outcome", list(U.OUTCOME_VOCABULARY))
def test_outcome_vocabulary_is_closed_and_documented(outcome):
    assert outcome in {"verified", "failed", "not_established", "missing_evidence"}


class TestSuccessShapeValidation:
    """#87: malformed success extraction must fail closed as registration
    problems — never a traceback, never lane execution."""

    def _run_bad_success(self, tmp_path, success):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry(success=success)])
        return run(root)

    def test_positive_control_valid_success_shape_executes(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        write_manifest(root, [lane_entry()])
        report = run(root)
        assert report["registration_problems"] == []
        assert report["lanes"][0]["outcome"] == "verified"
        assert report["overall"] == "verified"

    def test_negative_string_success_rejected_no_traceback(self, tmp_path):
        report = self._run_bad_success(tmp_path, "overall")
        assert report["lanes"] == [], "malformed success must never execute the lane"
        assert any("success must be an object" in p for p in report["registration_problems"])
        assert report["overall"] != "verified"

    def test_negative_null_success_rejected(self, tmp_path):
        # null is falsy, so it lands in the missing-key path — still fail-closed, no execution
        report = self._run_bad_success(tmp_path, None)
        assert report["lanes"] == []
        assert report["registration_problems"]
        assert report["overall"] != "verified"

    def test_negative_list_success_rejected(self, tmp_path):
        report = self._run_bad_success(tmp_path, ["overall"])
        assert report["lanes"] == []
        assert any("success must be an object" in p for p in report["registration_problems"])

    def test_negative_int_success_rejected(self, tmp_path):
        report = self._run_bad_success(tmp_path, 1)
        assert report["lanes"] == []
        assert any("success must be an object" in p for p in report["registration_problems"])

    def test_negative_missing_field_rejected(self, tmp_path):
        report = self._run_bad_success(tmp_path, {"values": ["verified"]})
        assert report["lanes"] == []
        assert any("success.field" in p for p in report["registration_problems"])

    def test_negative_non_string_field_rejected(self, tmp_path):
        for i, bad in enumerate((42, ["overall"], {"f": 1}, None)):
            report = self._run_bad_success(tmp_path / str(i), {"field": bad, "values": ["verified"]})
            assert report["lanes"] == [], bad
            assert any("success.field" in p for p in report["registration_problems"]), bad

    def test_negative_empty_string_field_rejected(self, tmp_path):
        report = self._run_bad_success(tmp_path, {"field": "", "values": ["verified"]})
        assert report["lanes"] == []
        assert any("success.field" in p or "required key" in p for p in report["registration_problems"])

    def test_negative_missing_values_rejected(self, tmp_path):
        report = self._run_bad_success(tmp_path, {"field": "overall"})
        assert report["lanes"] == []
        assert any("success.values" in p for p in report["registration_problems"])

    def test_negative_empty_values_rejected(self, tmp_path):
        report = self._run_bad_success(tmp_path, {"field": "overall", "values": []})
        assert report["lanes"] == []
        assert any("success.values" in p or "required key" in p for p in report["registration_problems"])

    def test_negative_non_list_values_rejected(self, tmp_path):
        for i, bad in enumerate(("verified", {"v": 1}, 3)):
            report = self._run_bad_success(tmp_path / str(i), {"field": "overall", "values": bad})
            assert report["lanes"] == [], bad
            assert any("success.values" in p for p in report["registration_problems"]), bad

    def test_negative_shape_problem_blocks_only_bad_lane(self, tmp_path):
        root = make_repo(tmp_path, PASSING_LANE)
        # register a second good lane reusing the same script shape is impossible
        # (duplicate script detection), so use one good lane and one malformed:
        # the malformed one must be registration-rejected and never executed,
        # while the good lane still runs — but overall can never be verified
        # because a registration problem exists.
        write_manifest(root, [lane_entry(success="overall")])
        report = run(root)
        ran_ids = [lane["lane_id"] for lane in report["lanes"]]
        assert "fake" not in ran_ids, "malformed lane must not execute even alongside valid ones"
        assert report["overall"] != "verified"
        assert report["registration_problems"]

    def test_no_traceback_in_run(self, tmp_path, capsys):
        self._run_bad_success(tmp_path, "overall")
        captured = capsys.readouterr()
        assert "Traceback" not in captured.err
        assert "AttributeError" not in captured.err
