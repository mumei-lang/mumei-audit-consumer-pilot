#!/usr/bin/env python3
"""Consumer-side authenticity verification for Mumei release artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

SCHEMA = "mumei-audit-consumer-pilot.release-authenticity-verification/v0"
TAG_RE = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?$")
SUM_ROW_RE = re.compile(r"^([0-9a-f]{64})  ([A-Za-z0-9._-]+\.(?:tar\.gz|zip))$")
SSH_SIGNATURE_RE = re.compile(r"^-----BEGIN SSH SIGNATURE-----$", re.MULTILINE)
SIGNERS_PATH = ".github/release-signing-keys"
REPO = "mumei-lang/mumei"
SIGNER_WORKFLOW = "mumei-lang/mumei/.github/workflows/release.yml"
BOUNDARY = (
    "release artifact integrity, GitHub Actions provenance, and SSH tag authenticity only; "
    "not semantic correctness, review completeness, reproducible-build equivalence, key-holder "
    "identity beyond the repository key-pinning policy, provenance of the supplied mumei checkout, "
    "verifier correctness, defect absence, or production acceptance"
)

Runner = Callable[..., subprocess.CompletedProcess[str]]


def verifier_pin() -> dict[str, Any] | None:
    try:
        data = Path(__file__).read_bytes()
    except OSError:
        return None
    return {"script_sha256": hashlib.sha256(data).hexdigest(), "script_bytes": len(data)}


def sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    byte_count = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            byte_count += len(chunk)
    return digest.hexdigest(), byte_count


def parse_sha256sums(text: str) -> tuple[dict[str, str], list[str]]:
    rows: dict[str, str] = {}
    problems: list[str] = []
    if not text:
        return rows, ["SHA256SUMS.txt is empty"]
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line:
            problems.append(f"SHA256SUMS.txt line {line_number} is blank")
            continue
        match = SUM_ROW_RE.fullmatch(line)
        if not match:
            problems.append(f"SHA256SUMS.txt line {line_number} is malformed")
            continue
        expected, name = match.groups()
        if name in rows:
            problems.append(f"SHA256SUMS.txt contains duplicate artifact name {name}")
            continue
        if expected in rows.values():
            problems.append(f"SHA256SUMS.txt contains duplicate digest for {name}")
        rows[name] = expected
    return rows, problems


def verify_artifact_inventory(artifact_dir: Path, allow_partial: bool = False) -> dict[str, Any]:
    problems: list[str] = []
    sums_path = artifact_dir / "SHA256SUMS.txt"
    artifacts: dict[str, dict[str, Any]] = {}
    sums_sha256 = None
    if sums_path.is_symlink():
        return {
            "problems": ["SHA256SUMS.txt is a symlink"],
            "artifacts": artifacts,
            "sha256sums_sha256": None,
            "row_count": 0,
        }
    if not sums_path.is_file():
        return {
            "problems": ["SHA256SUMS.txt is missing"],
            "artifacts": artifacts,
            "sha256sums_sha256": None,
            "row_count": 0,
        }
    try:
        raw = sums_path.read_bytes()
    except OSError:
        return {
            "problems": ["SHA256SUMS.txt is unreadable"],
            "artifacts": artifacts,
            "sha256sums_sha256": None,
            "row_count": 0,
        }
    sums_sha256 = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return {
            "problems": ["SHA256SUMS.txt is not UTF-8"],
            "artifacts": artifacts,
            "sha256sums_sha256": sums_sha256,
            "row_count": 0,
        }
    rows, parse_problems = parse_sha256sums(text)
    problems.extend(parse_problems)
    if not rows:
        problems.append("SHA256SUMS.txt contains no release artifact rows")
    for name in sorted(rows):
        path = artifact_dir / name
        if path.is_symlink():
            problems.append(f"artifact {name} is a symlink")
            continue
        if not path.is_file():
            if not allow_partial:
                problems.append(f"artifact {name} is missing")
            continue
        try:
            actual, byte_count = sha256_file(path)
        except OSError:
            problems.append(f"artifact {name} is unreadable")
            continue
        artifacts[name] = {"sha256": actual, "bytes": byte_count}
        if actual != rows[name]:
            problems.append(f"artifact {name} digest does not match SHA256SUMS.txt")
    if allow_partial and not artifacts:
        problems.append("no local release artifacts are covered by SHA256SUMS.txt")
    if not allow_partial:
        try:
            local_archives = {
                path.name
                for path in artifact_dir.iterdir()
                if path.is_file() and (path.name.endswith(".tar.gz") or path.name.endswith(".zip"))
            }
        except OSError:
            local_archives = set()
            problems.append("artifact directory is unreadable")
        for name in sorted(local_archives - set(rows)):
            problems.append(f"local archive {name} has no SHA256SUMS.txt row")
    return {
        "problems": problems,
        "artifacts": artifacts,
        "sha256sums_sha256": sums_sha256,
        "row_count": len(rows),
    }


def attestation_command(tag: str, path: Path, source_digest: str | None = None) -> list[str]:
    command = [
        "gh",
        "attestation",
        "verify",
        str(path),
        "--repo",
        REPO,
        "--signer-workflow",
        SIGNER_WORKFLOW,
        "--source-ref",
        f"refs/tags/{tag}",
        "--predicate-type",
        "https://slsa.dev/provenance/v1",
        "--cert-oidc-issuer",
        "https://token.actions.githubusercontent.com",
        "--deny-self-hosted-runners",
    ]
    if source_digest:
        command.extend(["--source-digest", source_digest])
    return command


def verify_attestations(
    tag: str,
    paths: list[Path],
    runner: Runner = subprocess.run,
    source_digest: str | None = None,
) -> tuple[list[list[str]], list[str]]:
    commands: list[list[str]] = []
    problems: list[str] = []
    for path in paths:
        command = attestation_command(tag, path, source_digest)
        commands.append(command)
        try:
            result = runner(command, capture_output=True, text=True, check=False, timeout=120)
        except subprocess.TimeoutExpired:
            problems.append(f"gh attestation verify timed out for {path.name}")
            continue
        except (OSError, ValueError):
            problems.append(f"gh attestation verify could not start for {path.name}")
            continue
        if result.returncode != 0:
            problems.append(f"gh attestation verify failed for {path.name}")
    return commands, problems


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    command = ["git", "-C", str(repo), *args]
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
    except OSError as exc:
        return subprocess.CompletedProcess(command, 127, "", str(exc))


def git_bytes(repo: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    command = ["git", "-C", str(repo), *args]
    try:
        return subprocess.run(
            command,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        return subprocess.CompletedProcess(command, 127, b"", str(exc).encode("utf-8", errors="replace"))


def cargo_version(repo: Path, commit: str) -> str | None:
    result = git(repo, "show", f"{commit}:Cargo.toml")
    if result.returncode != 0:
        return None
    match = re.search(r'^version\s*=\s*"([^"]+)"', result.stdout, re.MULTILINE)
    return match.group(1) if match else None


def verify_signed_tag(repo: Path, tag: str) -> tuple[dict[str, Any], list[str]]:
    details: dict[str, Any] = {}
    problems: list[str] = []
    if not TAG_RE.fullmatch(tag):
        return details, [f"tag {tag} is not a semantic version tag"]
    tag_ref = f"refs/tags/{tag}"
    object_type = git(repo, "cat-file", "-t", tag_ref)
    if object_type.returncode != 0:
        return details, [f"tag {tag} does not exist in the supplied mumei repository"]
    if object_type.stdout.strip() != "tag":
        problems.append(f"tag {tag} is lightweight; an annotated SSH-signed tag is required")
        tag_object = ""
    else:
        object_result = git(repo, "cat-file", "-p", tag_ref)
        tag_object = object_result.stdout if object_result.returncode == 0 else ""
        if not SSH_SIGNATURE_RE.search(tag_object):
            problems.append(f"tag {tag} has no SSH signature section")
    commit_result = git(repo, "rev-parse", f"{tag_ref}^{{commit}}")
    target_commit = commit_result.stdout.strip() if commit_result.returncode == 0 else None
    if target_commit:
        details["tag_target_commit"] = target_commit
        actual_version = cargo_version(repo, target_commit)
        details["cargo_version"] = actual_version
        expected_version = tag.removeprefix("v")
        if actual_version != expected_version:
            problems.append(
                f"tag {tag} expects Cargo.toml version {expected_version}, found {actual_version or 'unreadable'}"
            )
    else:
        problems.append(f"tag {tag} does not resolve to a commit")
    main = git(repo, "rev-parse", "--verify", "origin/main")
    if main.returncode != 0:
        problems.append("origin/main is unavailable in the supplied mumei repository")
    elif target_commit:
        details["origin_main_commit"] = main.stdout.strip()
        ancestor = git(repo, "merge-base", "--is-ancestor", target_commit, "origin/main")
        if ancestor.returncode != 0:
            problems.append(f"tag {tag} target commit is not on origin/main")
    signers = git_bytes(repo, "show", f"origin/main:{SIGNERS_PATH}")
    if signers.returncode != 0 or not signers.stdout.strip():
        problems.append(f"trusted release signing keys are missing from origin/main:{SIGNERS_PATH}")
    else:
        signers_bytes = signers.stdout
        details["release_signers_sha256"] = hashlib.sha256(signers_bytes).hexdigest()
        details["release_signers_bytes"] = len(signers_bytes)
        try:
            signers_text = signers_bytes.decode("utf-8")
        except UnicodeDecodeError:
            problems.append(f"trusted release signing keys at origin/main:{SIGNERS_PATH} are not UTF-8")
            signers_text = None
        if signers_text is not None and SSH_SIGNATURE_RE.search(tag_object):
            with tempfile.TemporaryDirectory(prefix="consumer-release-signers-") as tmp:
                allowed = Path(tmp) / "allowed-signers"
                allowed.write_bytes(signers_bytes)
                verified = git(
                    repo,
                    "-c",
                    f"gpg.ssh.allowedSignersFile={allowed}",
                    "tag",
                    "-v",
                    tag,
                )
            if verified.returncode != 0:
                problems.append(f"tag {tag} signature does not verify against trusted release signing keys")
    return details, problems


def build_report(
    tag: str,
    artifact_dir: Path,
    mumei_repo: Path,
    allow_partial: bool = False,
    runner: Runner = subprocess.run,
) -> dict[str, Any]:
    inventory = verify_artifact_inventory(artifact_dir, allow_partial)
    tag_details, tag_problems = verify_signed_tag(mumei_repo, tag)
    attestation_paths = []
    if (artifact_dir / "SHA256SUMS.txt").is_file():
        attestation_paths.append(artifact_dir / "SHA256SUMS.txt")
    attestation_paths.extend(artifact_dir / name for name in sorted(inventory["artifacts"]))
    _commands, attestation_problems = verify_attestations(
        tag,
        attestation_paths,
        runner,
        tag_details.get("tag_target_commit"),
    )
    problems = inventory["problems"] + tag_problems + attestation_problems
    verifier = verifier_pin()
    if verifier is None:
        problems.append("verifier script bytes are unavailable for digest pinning")
    return {
        "schema": SCHEMA,
        "release_tag": tag,
        "inventory_scope": "partial" if allow_partial else "complete",
        "outcome": "verified" if not problems else "not_established",
        "problems": problems,
        "artifact_row_count": inventory["row_count"],
        "attestation_attempt_count": len(attestation_paths),
        "cargo_version": tag_details.get("cargo_version"),
        "verifier": verifier,
        "digest_pins": {
            "sha256sums_sha256": inventory["sha256sums_sha256"],
            "artifacts": inventory["artifacts"],
            **{key: value for key, value in tag_details.items() if key != "cargo_version"},
        },
        "boundary": BOUNDARY,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tag", required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    parser.add_argument("--mumei-repo", type=Path, required=True)
    parser.add_argument("--allow-partial-inventory", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    report = build_report(
        args.release_tag,
        args.artifact_dir,
        args.mumei_repo,
        args.allow_partial_inventory,
    )
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["outcome"] == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
