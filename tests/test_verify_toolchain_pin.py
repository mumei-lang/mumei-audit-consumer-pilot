import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import verify_toolchain_pin as verifier


FIXTURES = Path(__file__).parent / "fixtures"
SCRIPT = Path(verifier.__file__).resolve()
SOURCE = "atom identity(x: i64) -> i64 requires: true; ensures: result == x; body: x;\n"


def read_json(path):
    return json.loads(path.read_bytes())


def write_json(path, document):
    path.write_text(json.dumps(document), encoding="utf-8")


@pytest.fixture
def review(tmp_path):
    (tmp_path / "sample.mm").write_text(SOURCE, encoding="utf-8")
    write_json(tmp_path / "certificate.json", {"file": "sample.mm"})
    for name in ("matching", "mismatched"):
        shutil.copyfile(
            FIXTURES / f"toolchain-pin-{name}.json", tmp_path / f"{name}.json"
        )
    return tmp_path.resolve()


def mocked_observed():
    return {
        field: value
        for field, value in read_json(FIXTURES / "toolchain-pin-matching.json").items()
        if field != "schema"
    }


def stub_core(monkeypatch, observed, status, rows=(), *, rc=0, error=None):
    data = {
        "observed_toolchain": observed,
        "pin_verification": {"status": status, "mismatches": list(rows), "error": error},
    }

    def run(command, **kwargs):
        assert command[1] == "verify-cert"
        assert {"--json", "--strict"} <= set(command)
        assert kwargs["stderr"] is subprocess.DEVNULL
        assert kwargs["timeout"] > 0
        assert "FAKE_PRIVATE_ENV" not in kwargs["env"]
        run.command = command
        run.env = kwargs["env"]
        return subprocess.CompletedProcess(command, rc, stdout=json.dumps(data).encode())

    monkeypatch.setattr(verifier.subprocess, "run", run)
    return run


def recheck(review, pin=None, source=None):
    return verifier.recheck(review, "certificate.json", source, pin, "/trusted/mumei")


def test_matching_pin_replays_with_source_from_certificate(review, monkeypatch):
    monkeypatch.setenv("FAKE_PRIVATE_ENV", "FAKE_PRIVATE_VALUE")
    observed = mocked_observed()
    run = stub_core(monkeypatch, observed, "matched")
    report = recheck(review, "matching.json")
    assert report["accepted"]
    assert report["observed_toolchain"] == observed
    assert report["pin_verification"] == {"status": "matched", "mismatches": []}
    assert "publisher authenticity not checked" in report["boundary"]
    assert run.command == [
        "/trusted/mumei", "verify-cert", str(review / "certificate.json"),
        str(review / "sample.mm"), "--strict", "--json", "--toolchain-pin",
        str(review / "matching.json"),
    ]


def test_relative_review_root_and_std_path(review, monkeypatch):
    (review / "caller").mkdir()
    monkeypatch.chdir(review / "caller")
    monkeypatch.setenv("MUMEI_STD_PATH", "additional-stdlib")
    run = stub_core(monkeypatch, mocked_observed(), "matched")
    assert recheck(Path(".."), "matching.json")["accepted"]
    assert run.command[2] == str(review / "certificate.json")
    assert run.env["MUMEI_STD_PATH"] == "additional-stdlib"


def test_mismatches_retain_every_expected_and_observed_value(review, monkeypatch):
    observed = mocked_observed()
    pin = read_json(review / "mismatched.json")
    rows = [
        {"field": field, "expected": expected, "observed": observed[field]}
        for field, expected in pin.items()
        if field != "schema"
    ]
    stub_core(monkeypatch, observed, "mismatch", rows, rc=1)
    report = recheck(review, "mismatched.json")
    assert not report["accepted"]
    assert report["core_exit_code"] == 1
    assert report["pin_verification"] == {"status": "mismatched", "mismatches": rows}


def test_unrecorded_pin_cannot_match(review, monkeypatch):
    observed = mocked_observed() | {"core_git_commit": None}
    row = {"field": "core_git_commit", "expected": "a" * 40, "observed": None}
    stub_core(monkeypatch, observed, "mismatch", [row], rc=1)
    report = recheck(review, "matching.json")
    assert not report["accepted"]
    assert report["pin_verification"] == {"status": "mismatched", "mismatches": [row]}


def test_core_validated_strings_are_not_retrimmed(review, monkeypatch):
    # Rust does not classify U+001C as whitespace, unlike Python str.strip().
    value = "\u001c"
    observed = mocked_observed() | {"core_build_profile": value}
    write_json(
        review / "matching.json",
        {"schema": "mumei.toolchain-pin/v1", "core_build_profile": value},
    )
    stub_core(monkeypatch, observed, "matched")
    report = recheck(review, "matching.json")
    assert report["accepted"]
    assert report["observed_toolchain"]["core_build_profile"] == value
    assert report["pin_verification"]["status"] == "matched"


@pytest.mark.parametrize(
    ("pinned", "core_status", "code", "expected_status", "accepted"),
    [
        (False, "unchecked", 0, "unchecked", True),
        (False, "matched", 0, "unchecked", False),
        (True, "unchecked", 0, "unchecked", False),
        (True, "matched", 1, "matched", False),
        (True, "invalid", 1, "unchecked", False),
    ],
)
def test_exit_and_report_must_both_allow_acceptance(
    review, monkeypatch, pinned, core_status, code, expected_status, accepted
):
    run = stub_core(
        monkeypatch, mocked_observed(), core_status, rc=code,
        error="FAKE_PRIVATE_CORE_ERROR" if core_status == "invalid" else None,
    )
    report = recheck(review, "matching.json" if pinned else None, "sample.mm")
    assert report["accepted"] is accepted
    assert report["pin_verification"]["status"] == expected_status
    assert ("--toolchain-pin" in run.command) is pinned
    assert "FAKE_PRIVATE_CORE_ERROR" not in json.dumps(report)


@pytest.mark.parametrize("raw", [b"", b"FAKE_PRIVATE_STDOUT", b'{"a":1,"a":2}'])
def test_malformed_core_report_does_not_leak_output(review, monkeypatch, raw):
    monkeypatch.setattr(
        verifier.subprocess, "run",
        lambda *_args, **_kwargs: subprocess.CompletedProcess([], 0, stdout=raw),
    )
    report = recheck(review, "matching.json")
    assert not report["accepted"]
    assert report["error"] == "invalid or inconsistent Core toolchain report"
    assert "FAKE_PRIVATE_STDOUT" not in json.dumps(report)


def test_timeout_fails_without_copying_child_output(review, monkeypatch):
    def timeout(*_args, **_kwargs):
        raise subprocess.TimeoutExpired(["mumei"], 60, output=b"FAKE_PRIVATE_STDOUT")

    monkeypatch.setattr(verifier.subprocess, "run", timeout)
    assert recheck(review, "matching.json")["error"] == "Core verification did not complete"


def test_unsafe_files_never_reach_core(review, monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("unsafe input reached Core")

    monkeypatch.setattr(verifier.subprocess, "run", forbidden)
    (review / "pin-link.json").symlink_to("matching.json")
    (review / "parent-link").symlink_to(review, target_is_directory=True)
    (review / "alias").symlink_to(review / "caller", target_is_directory=True)
    (review / "caller").mkdir()
    assert not recheck(review / "parent-link", "matching.json")["accepted"]
    assert not recheck(review / "alias" / "..", "matching.json")["accepted"]
    with (review / "too-large.json").open("wb") as stream:
        stream.truncate(verifier.PIN_LIMIT + 1)
    for pin in (
        None, "../outside.json", "pin-link.json", "parent-link/matching.json",
        "too-large.json", "absent.json",
    ):
        assert not recheck(review, pin, "parent-link/sample.mm" if pin is None else None)["accepted"]
    write_json(review / "certificate.json", {"file": "../outside.mm"})
    assert not recheck(review, "matching.json")["accepted"]


@pytest.fixture
def live_core():
    binary = os.environ.get("MUMEI_BIN")
    if not binary:
        pytest.skip("MUMEI_BIN not supplied")
    assert Path(binary).is_absolute() and Path(binary).is_file()
    return binary


def live_recheck(root, binary, pin=None):
    command = [
        sys.executable, str(SCRIPT), "certificate.json", "--root", str(root),
        "--mumei-bin", binary,
    ]
    if pin is not None:
        command.extend(["--toolchain-pin", pin])
    result = subprocess.run(command, capture_output=True, check=False, timeout=65)
    return result.returncode, json.loads(result.stdout)


def test_real_core_uses_configured_std_path(live_core, review, monkeypatch):
    std = review / "extra-stdlib"
    std.mkdir()
    (std / "consumer_pin_only.mm").write_text(SOURCE, encoding="utf-8")
    (review / "sample.mm").write_text(
        'import "std/consumer_pin_only" as dependency;\n' + SOURCE,
        encoding="utf-8",
    )
    monkeypatch.setenv("MUMEI_STD_PATH", "extra-stdlib")
    result = subprocess.run(
        [live_core, "verify", "--proof-cert", "--output", "certificate.json", "sample.mm"],
        cwd=review, capture_output=True, check=False, timeout=60,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    version = read_json(review / "certificate.json")["mumei_version"]
    write_json(review / "matching.json", {"schema": "mumei.toolchain-pin/v1", "mumei_version": version})
    rc, report = live_recheck(review, live_core, "matching.json")
    assert (rc, report["pin_verification"]["status"]) == (0, "matched"), report
    monkeypatch.delenv("MUMEI_STD_PATH")
    rc, report = live_recheck(review, live_core, "matching.json")
    assert rc == 1 and not report["accepted"], report


def test_real_core_toolchain_pin_matrix(live_core, review):
    std = review / "std"
    std.mkdir()
    (std / "prelude.mm").write_text("// local prelude\n", encoding="utf-8")
    result = subprocess.run(
        [live_core, "verify", "--proof-cert", "--output", "certificate.json", "sample.mm"],
        cwd=review, capture_output=True, check=False, timeout=60,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    certificate = read_json(review / "certificate.json")
    core = certificate["core_build_identity"]
    pins = {
        "mumei_version": certificate["mumei_version"],
        "z3_version": certificate["z3_version"],
        "verifier_policy_version": certificate["verifier_policy_version"],
        "core_git_commit": core["git_commit"],
        "core_build_profile": core["build_profile"],
        "core_target_triple": core["target_triple"],
        "std_tree_digest": certificate["std_tree_digest"],
    }
    header = {"schema": "mumei.toolchain-pin/v1"}
    write_json(review / "matching.json", header | pins)
    rc, report = live_recheck(review, live_core, "matching.json")
    assert (rc, report["pin_verification"]["status"]) == (0, "matched"), report
    assert report["observed_toolchain"] == pins
    rc, report = live_recheck(review, live_core)
    assert (rc, report["pin_verification"]["status"]) == (0, "unchecked")

    wrong = read_json(review / "mismatched.json")
    wrong["verifier_policy_version"] = pins["verifier_policy_version"] + 1
    write_json(review / "mismatched.json", wrong)
    rc, report = live_recheck(review, live_core, "mismatched.json")
    assert (rc, report["pin_verification"]["status"]) == (1, "mismatched")
    assert report["pin_verification"]["mismatches"] == [
        {"field": field, "expected": value, "observed": pins[field]}
        for field, value in wrong.items() if field != "schema"
    ]

    write_json(review / "invalid.json", {"schema": "invalid", "z3_version": "FAKE_PRIVATE_PIN"})
    rc, report = live_recheck(review, live_core, "invalid.json")
    assert (rc, report["pin_verification"]["status"]) == (1, "unchecked")
    assert "FAKE_PRIVATE_PIN" not in json.dumps(report)

    # Recreate a legacy certificate without provenance fields and with its own
    # correct integrity hash, so missing metadata is the only failing check.
    del certificate["core_build_identity"]
    del certificate["std_tree_digest"]
    certificate["certificate_hash"] = ""
    hash_input = json.dumps(certificate, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    certificate["certificate_hash"] = hashlib.sha256(hash_input.encode()).hexdigest()
    write_json(review / "certificate.json", certificate)
    rc, report = live_recheck(review, live_core)
    assert (rc, report["pin_verification"]["status"]) == (0, "unchecked"), report
    write_json(review / "std-only.json", header | {"std_tree_digest": pins["std_tree_digest"]})
    rc, report = live_recheck(review, live_core, "std-only.json")
    assert (rc, report["pin_verification"]["status"]) == (1, "mismatched")
    assert report["pin_verification"]["mismatches"] == [
        {"field": "std_tree_digest", "expected": pins["std_tree_digest"], "observed": None}
    ]
