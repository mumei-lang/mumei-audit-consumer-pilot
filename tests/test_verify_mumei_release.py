from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.validate_release_authenticity_report import (
    validate as validate_release_report,
)
from scripts.verify_mumei_release import (
    attestation_command,
    build_report,
    parse_sha256sums,
    verify_artifact_inventory,
    verify_attestations,
    verify_signed_tag,
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_artifact_dir(tmp_path: Path, files: dict[str, bytes]) -> Path:
    root = tmp_path / "artifacts"
    root.mkdir()
    rows = []
    for name, data in sorted(files.items()):
        (root / name).write_bytes(data)
        rows.append(f"{digest(data)}  {name}")
    (root / "SHA256SUMS.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return root


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def commit_all(repo: Path) -> str:
    git(repo, "add", ".")
    git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "fixture")
    return git(repo, "rev-parse", "HEAD")


def sign_key(tmp_path: Path) -> tuple[Path, str]:
    key = tmp_path / "release-key"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "release@example.com", "-f", str(key)],
        check=True,
        capture_output=True,
    )
    parts = key.with_suffix(".pub").read_text(encoding="utf-8").split()
    return key, f"release@example.com {parts[0]} {parts[1]}\n"


@pytest.fixture
def signed_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "mumei"
    repo.mkdir()
    git(repo, "init", "-q")
    key, allowed = sign_key(tmp_path)
    (repo / "Cargo.toml").write_text('[package]\nversion = "0.7.5"\n', encoding="utf-8")
    (repo / ".github").mkdir()
    (repo / ".github" / "release-signing-keys").write_text(allowed, encoding="utf-8")
    main_commit = commit_all(repo)
    git(repo, "update-ref", "refs/remotes/origin/main", main_commit)
    git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "-c",
        "gpg.format=ssh",
        "-c",
        f"user.signingkey={key}",
        "tag",
        "-s",
        "v0.7.5",
        "-m",
        "release",
    )
    return repo


def ok_runner(command, **kwargs):
    return subprocess.CompletedProcess(command, 0, "", "")


def failing_runner(command, **kwargs):
    return subprocess.CompletedProcess(command, 1, "", "")


def timeout_runner(command, **kwargs):
    raise subprocess.TimeoutExpired(command, 120)


def test_ci_lane_registration() -> None:
    workflow = Path(".github/workflows/consumer-semantics.yml").read_text(encoding="utf-8")
    assert "scripts/verify_mumei_release.py" in workflow
    assert workflow.count("tests/test_verify_mumei_release.py") >= 2


def test_parse_sha256sums_accepts_exact_gnu_rows() -> None:
    row_digest = "a" * 64
    rows, problems = parse_sha256sums(f"{row_digest}  mumei-x86_64-unknown-linux-gnu.tar.gz\n")
    assert problems == []
    assert rows == {"mumei-x86_64-unknown-linux-gnu.tar.gz": row_digest}


@pytest.mark.parametrize(
    "line",
    [
        "A" * 64 + "  artifact.tar.gz",
        "a" * 64 + " artifact.tar.gz",
        "a" * 64 + "  ../artifact.tar.gz",
        "a" * 64 + "  artifact.txt",
        "",
    ],
)
def test_parse_sha256sums_rejects_malformed_rows(line: str) -> None:
    _rows, problems = parse_sha256sums(line + "\n")
    assert problems


def test_parse_sha256sums_rejects_duplicate_names() -> None:
    text = f"{'a' * 64}  one.tar.gz\n{'b' * 64}  one.tar.gz\n"
    _rows, problems = parse_sha256sums(text)
    assert any("duplicate artifact name" in problem for problem in problems)


def test_parse_sha256sums_rejects_duplicate_digest() -> None:
    text = f"{'a' * 64}  one.tar.gz\n{'a' * 64}  two.tar.gz\n"
    _rows, problems = parse_sha256sums(text)
    assert any("duplicate digest" in problem for problem in problems)


def test_inventory_rejects_non_utf8_sha256sums(tmp_path: Path) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    (root / "SHA256SUMS.txt").write_bytes(b"\xff\xfe\n")
    result = verify_artifact_inventory(root)
    assert result["problems"] == ["SHA256SUMS.txt is not UTF-8"]
    assert result["sha256sums_sha256"] is not None


def test_inventory_verifies_complete_artifact_digests(tmp_path: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one", "two.zip": b"two"})
    result = verify_artifact_inventory(root)
    assert result["problems"] == []
    assert result["row_count"] == 2
    assert result["artifacts"]["one.tar.gz"]["sha256"] == digest(b"one")


def test_inventory_rejects_digest_mismatch(tmp_path: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    (root / "one.tar.gz").write_bytes(b"tampered")
    result = verify_artifact_inventory(root)
    assert any("digest does not match" in problem for problem in result["problems"])


def test_inventory_rejects_empty_sha256sums_rows(tmp_path: Path) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    (root / "SHA256SUMS.txt").write_text("", encoding="utf-8")
    result = verify_artifact_inventory(root)
    assert "SHA256SUMS.txt contains no release artifact rows" in result["problems"]


def test_inventory_requires_all_rows_by_default(tmp_path: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one", "two.zip": b"two"})
    (root / "two.zip").unlink()
    complete = verify_artifact_inventory(root)
    partial = verify_artifact_inventory(root, allow_partial=True)
    assert any("two.zip is missing" in problem for problem in complete["problems"])
    assert partial["problems"] == []


def test_inventory_rejects_symlinked_artifact(tmp_path: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    target = tmp_path / "target.bin"
    target.write_bytes(b"one")
    (root / "one.tar.gz").unlink()
    (root / "one.tar.gz").symlink_to(target)
    result = verify_artifact_inventory(root)
    assert any("one.tar.gz is a symlink" in problem for problem in result["problems"])


def test_inventory_rejects_unlisted_local_archive(tmp_path: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    (root / "extra.zip").write_bytes(b"extra")
    result = verify_artifact_inventory(root)
    assert any("extra.zip has no SHA256SUMS.txt row" in problem for problem in result["problems"])


def test_attestation_command_pins_repo_workflow_tag_and_source_digest() -> None:
    source_digest = "a" * 40
    command = attestation_command("v0.7.5", Path("/tmp/artifact.tar.gz"), source_digest)
    assert command[:3] == ["gh", "attestation", "verify"]
    assert "--signer-workflow" in command
    assert "mumei-lang/mumei/.github/workflows/release.yml" in command
    assert "refs/tags/v0.7.5" in command
    assert "https://slsa.dev/provenance/v1" in command
    assert "https://token.actions.githubusercontent.com" in command
    assert "--deny-self-hosted-runners" in command
    assert command[-2:] == ["--source-digest", source_digest]


def test_attestation_failure_is_not_established() -> None:
    _commands, problems = verify_attestations("v0.7.5", [Path("artifact.tar.gz")], failing_runner)
    assert problems == ["gh attestation verify failed for artifact.tar.gz"]


def test_attestation_timeout_is_not_established() -> None:
    _commands, problems = verify_attestations("v0.7.5", [Path("artifact.tar.gz")], timeout_runner)
    assert problems == ["gh attestation verify timed out for artifact.tar.gz"]


def test_git_startup_failure_is_fail_closed(monkeypatch, signed_repo: Path) -> None:
    def missing_git(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", missing_git)
    _details, problems = verify_signed_tag(signed_repo, "v0.7.5")
    assert problems
    assert any("does not exist" in problem for problem in problems)


def test_signed_tag_verifies_and_reports_digest_pins(signed_repo: Path) -> None:
    details, problems = verify_signed_tag(signed_repo, "v0.7.5")
    assert problems == []
    assert details["cargo_version"] == "0.7.5"
    assert len(details["tag_target_commit"]) == 40
    assert len(details["origin_main_commit"]) == 40
    assert len(details["release_signers_sha256"]) == 64


def test_signed_tag_rejects_version_mismatch(signed_repo: Path) -> None:
    key = signed_repo.parent / "release-key"
    git(
        signed_repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "-c",
        "gpg.format=ssh",
        "-c",
        f"user.signingkey={key}",
        "tag",
        "-s",
        "v0.7.6",
        "-m",
        "release",
    )
    _details, problems = verify_signed_tag(signed_repo, "v0.7.6")
    assert any("expects Cargo.toml version 0.7.6" in problem for problem in problems)


def test_signers_digest_pin_uses_exact_bytes(signed_repo: Path) -> None:
    details, problems = verify_signed_tag(signed_repo, "v0.7.5")
    assert problems == []
    expected = (signed_repo / ".github" / "release-signing-keys").read_bytes()
    assert details["release_signers_sha256"] == hashlib.sha256(expected).hexdigest()
    assert details["release_signers_bytes"] == len(expected)


def test_tag_signature_must_match_main_trusted_key(signed_repo: Path, tmp_path: Path) -> None:
    other = tmp_path / "other-key"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "release@example.com", "-f", str(other)],
        check=True,
        capture_output=True,
    )
    parts = other.with_suffix(".pub").read_text(encoding="utf-8").split()
    (signed_repo / ".github" / "release-signing-keys").write_text(
        f"release@example.com {parts[0]} {parts[1]}\n", encoding="utf-8"
    )
    main_commit = commit_all(signed_repo)
    git(signed_repo, "update-ref", "refs/remotes/origin/main", main_commit)
    _details, problems = verify_signed_tag(signed_repo, "v0.7.5")
    assert any("does not verify against trusted release signing keys" in problem for problem in problems)


def test_tag_target_must_be_on_origin_main(signed_repo: Path) -> None:
    (signed_repo / "Cargo.toml").write_text('[package]\nversion = "0.7.6"\n', encoding="utf-8")
    commit_all(signed_repo)
    key = signed_repo.parent / "release-key"
    git(
        signed_repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "-c",
        "gpg.format=ssh",
        "-c",
        f"user.signingkey={key}",
        "tag",
        "-s",
        "v0.7.6",
        "-m",
        "release",
    )
    _details, problems = verify_signed_tag(signed_repo, "v0.7.6")
    assert any("not on origin/main" in problem for problem in problems)


@pytest.mark.parametrize("tag", ["0.7.5", "v0.7", "v0.7.5/../x", "v0.7.5\x00"])
def test_invalid_tag_shape_fails_before_git_lookup(tag: str, signed_repo: Path) -> None:
    _details, problems = verify_signed_tag(signed_repo, tag)
    assert problems == [f"tag {tag} is not a semantic version tag"]


def test_missing_trusted_signers_fail(signed_repo: Path) -> None:
    (signed_repo / ".github" / "release-signing-keys").unlink()
    main_commit = commit_all(signed_repo)
    git(signed_repo, "update-ref", "refs/remotes/origin/main", main_commit)
    _details, problems = verify_signed_tag(signed_repo, "v0.7.5")
    assert any("trusted release signing keys are missing" in problem for problem in problems)


def test_lightweight_tag_fails(signed_repo: Path) -> None:
    git(signed_repo, "tag", "-d", "v0.7.5")
    git(signed_repo, "tag", "v0.7.5")
    _details, problems = verify_signed_tag(signed_repo, "v0.7.5")
    assert any("lightweight" in problem for problem in problems)


def test_unsigned_tag_fails(signed_repo: Path) -> None:
    git(signed_repo, "tag", "-d", "v0.7.5")
    git(
        signed_repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "tag",
        "-a",
        "v0.7.5",
        "-m",
        "release",
    )
    _details, problems = verify_signed_tag(signed_repo, "v0.7.5")
    assert any("no SSH signature" in problem for problem in problems)


def test_report_is_verified_only_when_all_lanes_pass(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    report = build_report("v0.7.5", root, signed_repo, runner=ok_runner)
    assert report["outcome"] == "verified", report
    assert report["schema"] == "mumei-audit-consumer-pilot.release-authenticity-verification/v0"
    assert report["digest_pins"]["artifacts"]["one.tar.gz"]["bytes"] == 3
    assert report["inventory_scope"] == "complete"
    assert report["cargo_version"] == "0.7.5"
    script_bytes = Path("scripts/verify_mumei_release.py").read_bytes()
    assert report["verifier"] == {
        "script_sha256": hashlib.sha256(script_bytes).hexdigest(),
        "script_bytes": len(script_bytes),
    }
    assert "cargo_version" not in report["digest_pins"]
    assert report["attestation_attempt_count"] == 2
    assert "not semantic correctness" in report["boundary"]
    assert "verifier correctness" in report["boundary"]


def test_partial_report_is_explicitly_scoped(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one", "two.zip": b"two"})
    (root / "two.zip").unlink()
    report = build_report("v0.7.5", root, signed_repo, allow_partial=True, runner=ok_runner)
    assert report["outcome"] == "verified"
    assert report["inventory_scope"] == "partial"
    assert report["artifact_row_count"] == 2
    assert report["attestation_attempt_count"] == 2


def test_report_binds_attestation_to_signed_tag_target(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    commands = []

    def capture_runner(command, **kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    report = build_report("v0.7.5", root, signed_repo, runner=capture_runner)
    target = report["digest_pins"]["tag_target_commit"]
    assert commands
    assert all(command[-2:] == ["--source-digest", target] for command in commands)


def test_report_excludes_local_attestation_commands_and_surfaces_failures(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    report = build_report("v0.7.5", root, signed_repo, runner=failing_runner)
    assert report["outcome"] == "not_established"
    assert "attestation_commands" not in report
    assert str(root) not in str(report)
    assert any("gh attestation verify failed" in problem for problem in report["problems"])


def test_cli_writes_machine_readable_report(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    output = tmp_path / "report.json"
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    gh = fake_bin / "gh"
    gh.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    gh.chmod(0o755)
    result = subprocess.run(
        [
            sys.executable,
            "scripts/verify_mumei_release.py",
            "--release-tag",
            "v0.7.5",
            "--artifact-dir",
            str(root),
            "--mumei-repo",
            str(signed_repo),
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": f"{fake_bin}:/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stderr
    stdout_report = json.loads(result.stdout)
    file_report = json.loads(output.read_text(encoding="utf-8"))
    assert stdout_report == file_report
    assert file_report["outcome"] == "verified"


def test_real_success_report_passes_closed_world_structural_validation(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    report = build_report("v0.7.5", root, signed_repo, runner=ok_runner)
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report) + "\n", encoding="utf-8")
    result = validate_release_report(path)
    assert result["outcome"] == "verified", result


def test_real_failure_report_passes_closed_world_structural_validation(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one"})
    report = build_report("v0.7.5", root, signed_repo, runner=failing_runner)
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report) + "\n", encoding="utf-8")
    result = validate_release_report(path)
    assert result["outcome"] == "verified", result


def test_real_partial_report_passes_closed_world_structural_validation(tmp_path: Path, signed_repo: Path) -> None:
    root = write_artifact_dir(tmp_path, {"one.tar.gz": b"one", "two.zip": b"two"})
    (root / "two.zip").unlink()
    report = build_report("v0.7.5", root, signed_repo, allow_partial=True, runner=ok_runner)
    assert report["outcome"] == "verified"
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report) + "\n", encoding="utf-8")
    result = validate_release_report(path)
    assert result["outcome"] == "verified", result


def test_empty_inventory_report_fails_closed_and_remains_structurally_valid(tmp_path: Path, signed_repo: Path) -> None:
    root = tmp_path / "artifacts"
    root.mkdir()
    (root / "SHA256SUMS.txt").write_text("", encoding="utf-8")
    report = build_report("v0.7.5", root, signed_repo, runner=ok_runner)
    assert report["outcome"] == "not_established"
    assert "SHA256SUMS.txt contains no release artifact rows" in report["problems"]
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report) + "\n", encoding="utf-8")
    result = validate_release_report(path)
    assert result["outcome"] == "verified", result
