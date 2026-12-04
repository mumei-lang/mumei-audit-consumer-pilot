"""#108 machine-TV native-object acceptance consumer re-check lane."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recheck_native_object_acceptance as lane

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "native-object-acceptance"
MUMEI = "/home/ubuntu/repos/mumei/target/debug/mumei"


def _solver_present():
    """Replay-dependent tests require the pinned toolchain itself, not just any
    file at the path: a digest-mismatched binary honestly yields not_established,
    so the guard must be digest-aware or local runs fail on toolchain drift."""
    try:
        path = Path(MUMEI)
        if not path.is_file():
            return False
        import hashlib
        pin = json.loads((EVIDENCE / "PINNED_SOURCE.json").read_text())
        declared = pin.get("mumei_binary_sha256")
        return isinstance(declared, str) and hashlib.sha256(path.read_bytes()).hexdigest() == declared
    except (PermissionError, OSError):
        return False


@pytest.fixture()
def ws(tmp_path):
    """Copy of the vendored evidence root for tamper tests."""
    dest = tmp_path / "evidence"
    shutil.copytree(EVIDENCE, dest)
    return dest


def _run(root: Path, **kw):
    return lane.recheck(evidence_root=root, **kw)


class TestPositive:
    @pytest.mark.skipif(not _solver_present(), reason="pinned solver binary absent")
    def test_vendored_valid_descriptor_verifies(self):
        out = _run(EVIDENCE, mumei_bin=MUMEI)
        assert out["overall"] == "verified", out.get("problems")
        for key, res in out["digest_content_identity"].items():
            assert res["match"] is True, key

    @pytest.mark.skipif(not _solver_present(), reason="pinned solver binary absent")
    def test_independence_classes_machine_readable(self):
        out = _run(EVIDENCE, mumei_bin=MUMEI)
        classes = out["independence_classes"]
        assert classes["digest_content_identity"] == "independent_recomputation"
        assert classes["verdict_consistency_replay"] == "same_toolchain_finite_observation"
        assert "producer_declared" in classes["producer_verdict_independence"]

    @pytest.mark.skipif(not _solver_present(), reason="pinned solver binary absent")
    def test_no_unbounded_upgrade(self):
        out = _run(EVIDENCE, mumei_bin=MUMEI)
        blob = json.dumps(out).lower()
        assert "unbounded_correspondence" in out["never_supported"]
        assert "semantic_equivalence" in out["never_supported"]
        assert '"correctness": true' not in blob


class TestNegativeTampering:
    @pytest.mark.skipif(not _solver_present(), reason="pinned solver binary absent")
    def test_tampered_object_bytes_fail(self, ws):
        obj = ws / "bundle" / "program.o"
        data = bytearray(obj.read_bytes())
        data[len(data) // 2] ^= 0xFF
        obj.write_bytes(bytes(data))
        out = _run(ws, mumei_bin=MUMEI)
        assert out["overall"] == "failed"

    def test_digest_mismatch_fails_closed(self, ws):
        # tamper source bytes — pin digest no longer matches
        (ws / "source.mm").write_bytes((ws / "source.mm").read_bytes() + b"\n")
        out = _run(ws, mumei_bin=MUMEI)
        assert out["overall"] == "failed"
        assert any("mismatch" in p for p in out["problems"])

    @pytest.mark.skipif(not _solver_present(), reason="pinned solver binary absent")
    def test_verdict_flip_fails(self, ws):
        descriptor = json.loads((ws / "acceptance.json").read_text())
        descriptor["accepted"] = False
        (ws / "acceptance.json").write_text(json.dumps(descriptor, indent=2))
        # pin digest must be resynced so the failure is the verdict, not the digest
        pin = json.loads((ws / "PINNED_SOURCE.json").read_text())
        import hashlib
        pin["descriptor_sha256"] = hashlib.sha256((ws / "acceptance.json").read_bytes()).hexdigest()
        (ws / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2))
        out = _run(ws, mumei_bin=MUMEI)
        assert out["overall"] == "failed"

    def test_missing_checks_not_performed_fails(self, ws):
        import hashlib
        descriptor = json.loads((ws / "acceptance.json").read_text())
        del descriptor["checks_not_performed"]
        (ws / "acceptance.json").write_text(json.dumps(descriptor, indent=2))
        pin = json.loads((ws / "PINNED_SOURCE.json").read_text())
        pin["descriptor_sha256"] = hashlib.sha256((ws / "acceptance.json").read_bytes()).hexdigest()
        (ws / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2))
        out = _run(ws, mumei_bin=MUMEI)
        assert out["overall"] == "failed"
        assert any("checks_not_performed" in p for p in out["problems"])

    def test_truncated_checks_not_performed_empty_fails(self, ws):
        import hashlib
        descriptor = json.loads((ws / "acceptance.json").read_text())
        descriptor["checks_not_performed"] = []
        (ws / "acceptance.json").write_text(json.dumps(descriptor, indent=2))
        pin = json.loads((ws / "PINNED_SOURCE.json").read_text())
        pin["descriptor_sha256"] = hashlib.sha256((ws / "acceptance.json").read_bytes()).hexdigest()
        (ws / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2))
        out = _run(ws, mumei_bin=MUMEI)
        assert out["overall"] == "failed"

    def test_malformed_descriptor_no_traceback(self, ws):
        (ws / "acceptance.json").write_bytes(b"{not json")
        try:
            out = _run(ws, mumei_bin=MUMEI)
        except Exception as exc:  # noqa: BLE001 — the test asserts the lane never raises ANY exception
            raise AssertionError(f"malformed input must fail closed without raising: {exc}")
        assert out["overall"] == "failed"

    @pytest.mark.skipif(not _solver_present(), reason="pinned solver binary absent — staleness detection requires replay through the pinned toolchain")
    def test_stale_build_id_binding_fails(self, ws):
        import hashlib
        descriptor = json.loads((ws / "acceptance.json").read_text())
        descriptor["build_id"] = "0" * 64
        (ws / "acceptance.json").write_text(json.dumps(descriptor, indent=2))
        pin = json.loads((ws / "PINNED_SOURCE.json").read_text())
        pin["descriptor_sha256"] = hashlib.sha256((ws / "acceptance.json").read_bytes()).hexdigest()
        (ws / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2))
        out = _run(ws, mumei_bin=MUMEI)
        assert out["overall"] == "failed"


class TestDegradedPaths:
    def test_missing_evidence_never_success(self, tmp_path):
        out = _run(tmp_path, mumei_bin=MUMEI)
        assert out["overall"] == "missing_evidence"

    def test_absent_binary_not_established(self, ws):
        out = _run(ws, mumei_bin="/nonexistent/mumei")
        assert out["overall"] == "not_established"
        assert out.get("digest_identity_established") is True

    def test_wrong_binary_digest_not_established(self, ws, tmp_path):
        fake = tmp_path / "fake-mumei"
        fake.write_bytes(b"not the pinned binary")
        out = _run(ws, mumei_bin=str(fake))
        assert out["overall"] == "not_established"
        assert "digest mismatch" in out.get("reason", "")


class TestCli:
    @pytest.mark.skipif(not _solver_present(), reason="pinned solver binary absent")
    def test_cli_verified_zero(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "recheck_native_object_acceptance.py"), "--json"],
            capture_output=True, text=True, check=False, cwd=ROOT,
        )
        assert proc.returncode == 0, proc.stdout[-300:]
        assert '"overall": "verified"' in proc.stdout
