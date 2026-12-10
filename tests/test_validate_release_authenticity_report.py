import json
from pathlib import Path

from scripts.validate_release_authenticity_report import (
    EXPECTED_BOUNDARY,
    EXPECTED_SCHEMA,
    TOP,
    validate,
)
from scripts.verify_mumei_release import BOUNDARY, SCHEMA


def sha(char: str) -> str:
    return char * 64


def commit(char: str) -> str:
    return char * 40


def valid_report():
    return {
        "schema": SCHEMA,
        "release_tag": "v0.7.5",
        "inventory_scope": "complete",
        "outcome": "verified",
        "problems": [],
        "artifact_row_count": 2,
        "attestation_attempt_count": 3,
        "cargo_version": "0.7.5",
        "verifier": {"script_sha256": sha("f"), "script_bytes": 12345},
        "digest_pins": {
            "sha256sums_sha256": sha("a"),
            "artifacts": {
                "one.tar.gz": {"sha256": sha("b"), "bytes": 3},
                "two.zip": {"sha256": sha("c"), "bytes": 4},
            },
            "tag_target_commit": commit("d"),
            "origin_main_commit": commit("e"),
            "release_signers_sha256": sha("1"),
            "release_signers_bytes": 42,
        },
        "boundary": BOUNDARY,
    }


def failure_report():
    report = valid_report()
    report.update(
        {
            "outcome": "not_established",
            "problems": [
                "archive.tar.gz has no SHA256SUMS.txt row",
                "verifier script bytes are unavailable for digest pinning",
            ],
            "artifact_row_count": 0,
            "attestation_attempt_count": 0,
            "cargo_version": None,
            "verifier": None,
        }
    )
    report["digest_pins"] = {"sha256sums_sha256": None, "artifacts": {}}
    return report


def write(tmp_path: Path, value) -> Path:
    path = tmp_path / "release-verification.json"
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")
    return path


def check(tmp_path: Path, value):
    return validate(write(tmp_path, value))


def test_valid_verified_report_verified(tmp_path):
    result = check(tmp_path, valid_report())
    assert result["outcome"] == "verified", result


def test_valid_not_established_report_verified(tmp_path):
    result = check(tmp_path, failure_report())
    assert result["outcome"] == "verified", result


def test_duplicate_json_key_rejected(tmp_path):
    path = tmp_path / "dup.json"
    path.write_text('{"schema":"x","schema":"x"}', encoding="utf-8")
    assert validate(path)["outcome"] == "not_established"


def test_non_json_constant_rejected(tmp_path):
    path = tmp_path / "nan.json"
    path.write_text('{"schema": NaN}', encoding="utf-8")
    result = validate(path)
    assert result["outcome"] == "not_established"
    assert "artifact unreadable strict json" in result["problems"]


def test_deep_nesting_fails_closed_without_crash(tmp_path):
    path = tmp_path / "deep.json"
    path.write_text("[" * 2000 + "0" + "]" * 2000, encoding="utf-8")
    result = validate(path)
    assert result["outcome"] == "not_established"
    assert result["problems"]


def test_oversized_report_rejected_before_parse(tmp_path):
    path = tmp_path / "oversized.json"
    path.write_bytes(b" " * 1_000_001)
    result = validate(path)
    assert result["outcome"] == "not_established"
    assert "artifact exceeds maximum report byte size" in result["problems"]


def test_top_level_extra_key_rejected(tmp_path):
    report = valid_report()
    report["human_approved"] = False
    assert any("exact keys" in problem for problem in check(tmp_path, report)["problems"])


def test_verified_with_problem_rejected(tmp_path):
    report = valid_report()
    report["problems"] = ["hidden problem"]
    assert "verified outcome must have zero problems" in check(tmp_path, report)["problems"]


def test_not_established_without_problem_rejected(tmp_path):
    report = failure_report()
    report["problems"] = []
    assert "not_established outcome must retain at least one problem" in check(tmp_path, report)["problems"]


def test_uppercase_digest_rejected(tmp_path):
    report = valid_report()
    report["digest_pins"]["artifacts"]["one.tar.gz"]["sha256"] = "A" * 64
    assert any("sha256" in problem for problem in check(tmp_path, report)["problems"])


def test_path_like_artifact_key_rejected(tmp_path):
    report = valid_report()
    report["digest_pins"]["artifacts"]["../evil.tar.gz"] = report["digest_pins"]["artifacts"].pop("one.tar.gz")
    report["artifact_row_count"] = 2
    assert any("release archive name" in problem for problem in check(tmp_path, report)["problems"])


def test_boolean_counts_rejected(tmp_path):
    report = valid_report()
    report["artifact_row_count"] = True
    assert any("artifact_row_count" in problem for problem in check(tmp_path, report)["problems"])


def test_empty_cargo_version_rejected_even_when_not_verified(tmp_path):
    report = failure_report()
    report["cargo_version"] = ""
    assert "cargo_version: null or non-empty string required" in check(tmp_path, report)["problems"]


def test_artifact_row_count_below_digest_pin_count_rejected(tmp_path):
    report = valid_report()
    report["artifact_row_count"] = 1
    assert "artifact_row_count is smaller than digest-pinned artifact count" in check(tmp_path, report)["problems"]


def test_attestation_count_must_match_inventory_shape(tmp_path):
    report = valid_report()
    report["attestation_attempt_count"] = 1
    assert "attestation_attempt_count must equal artifact count plus optional SHA256SUMS attempt" in check(tmp_path, report)["problems"]


def test_verified_requires_exact_attestation_coverage(tmp_path):
    report = valid_report()
    report["attestation_attempt_count"] = 2
    assert "verified outcome requires SHA256SUMS plus every covered artifact attestation attempt" in check(tmp_path, report)["problems"]


def test_verified_missing_signer_pin_rejected(tmp_path):
    report = valid_report()
    del report["digest_pins"]["release_signers_sha256"]
    assert "verified outcome requires digest_pins.release_signers_sha256" in check(tmp_path, report)["problems"]


def test_verified_cargo_version_must_match_tag(tmp_path):
    report = valid_report()
    report["cargo_version"] = "0.7.4"
    assert "verified outcome cargo_version does not match release tag" in check(tmp_path, report)["problems"]


def test_missing_verifier_pin_requires_exact_problem_evidence(tmp_path):
    report = failure_report()
    report["problems"].remove("verifier script bytes are unavailable for digest pinning")
    assert "missing verifier digest pin must retain its exact problem evidence" in check(tmp_path, report)["problems"]


def test_complete_verified_inventory_must_cover_every_row(tmp_path):
    report = valid_report()
    report["artifact_row_count"] = 3
    assert "complete verified inventory must digest-pin every SHA256SUMS artifact row" in check(tmp_path, report)["problems"]


def test_sha256sums_pin_requires_checksum_attestation_attempt(tmp_path):
    report = valid_report()
    report["attestation_attempt_count"] = 2
    problems = check(tmp_path, report)["problems"]
    assert "attestation_attempt_count must equal artifact count plus optional SHA256SUMS attempt" in problems


def test_non_list_problems_fails_closed_without_crash(tmp_path):
    report = failure_report()
    report["problems"] = None
    result = check(tmp_path, report)
    assert result["outcome"] == "not_established"
    assert "problems: array of non-empty strings required" in result["problems"]


def test_verifier_extra_key_rejected(tmp_path):
    report = valid_report()
    report["verifier"]["trusted"] = True
    assert any("verifier: exact keys" in problem for problem in check(tmp_path, report)["problems"])


def test_boundary_exact_match_required(tmp_path):
    report = valid_report()
    report["boundary"] = report["boundary"].replace("not semantic correctness", "semantic correctness")
    assert "boundary mismatch" in check(tmp_path, report)["problems"]


def test_schema_file_closed_keys_match_validator():
    schema = json.loads(Path("schemas/release-authenticity-verification/v0.schema.json").read_text(encoding="utf-8"))
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == TOP
    assert set(schema["properties"]) == TOP
    assert schema["properties"]["schema"]["const"] == SCHEMA
    assert schema["properties"]["boundary"]["const"] == BOUNDARY


def test_independent_validator_constants_are_synchronized():
    assert EXPECTED_SCHEMA == SCHEMA
    assert EXPECTED_BOUNDARY == BOUNDARY


def test_validation_output_reports_only_structure(tmp_path):
    result = check(tmp_path, valid_report())
    assert set(result) == {"schema", "outcome", "problems", "boundary"}
    assert "correctness" in result["boundary"]
    assert "approval" in result["boundary"]
    assert "production acceptance" in result["boundary"]


def test_ci_lane_registration() -> None:
    workflow = Path(".github/workflows/consumer-semantics.yml").read_text(encoding="utf-8")
    assert "scripts/validate_release_authenticity_report.py" in workflow
    assert "schemas/release-authenticity-verification/v0.schema.json" in workflow
    assert workflow.count("tests/test_validate_release_authenticity_report.py") >= 2
