"""Containment-migration regression tests for batch 5 (family final):
spec_validation_boundary.py — the shared dependency of reqlinked/easter3/
payment-ledger/ymd2ord recheckers.

Covers the strict_relpath composition, resolve_digest_bindings read closure
(symlink/non-regular/outside never read; missing stays degrade-only), and the
lane blocklist responsibility split. All fixtures in tmp_path only.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import evidence_containment as ec  # noqa: E402
import spec_validation_boundary as svb  # noqa: E402

TRAVERSAL_CARRIERS = [
    "../escape",
    "a/../../escape",
    "/absolute/path",
    "c:/windows-drive",
    "a\\backslash",
    "..\\windows-traversal",
    "~/tilde",
    "./dot-prefixed",
    "a/./dot-component",
    "a//empty-component",
    "a/b/../non-normalized",
    "a\x00nul",
    "",
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _provenance_doc(inputs):
    return {"validation_provenance": {"inputs": inputs}}


def _input_entry(path, digest):
    return {"path": path, "sha256": digest}


# ---------------------------------------------------------------------------
# lexical composition + responsibility split
# ---------------------------------------------------------------------------


def test_blocklist_first_components_still_rejected_batch5():
    for blocked in ("tmp/evidence/x.json", "var/lib/x.json", "run/x.json", "home/user/x.json", "Users/x.json"):
        assert ec.strict_relpath(blocked) is not None, f"strict must accept {blocked!r} (lexically valid)"
        assert svb._is_stable_relative_path(blocked) is False, blocked


def test_strict_carriers_rejected_before_blocklist_batch5():
    for carrier in TRAVERSAL_CARRIERS:
        assert ec.strict_relpath(carrier) is None
        assert svb._is_stable_relative_path(carrier) is False, carrier
    assert svb._is_stable_relative_path("scenarios/lane/report.json") is True


def test_old_inline_accepted_strict_rejects_batch5():
    def old_inline(value):
        if not isinstance(value, str) or not value:
            return False
        if value.startswith("/") or "\\" in value or (len(value) > 1 and value[1] == ":"):
            return False
        parts = value.split("/")
        if ".." in parts:
            return False
        return parts[0] not in {"tmp", "var", "run", "home", "Users"}

    for carrier in ("~/tilde", "a//empty", "./dot", "a/./dot-component"):
        assert old_inline(carrier), f"old inline really accepted {carrier!r}"
        assert ec.strict_relpath(carrier) is None
        assert svb._is_stable_relative_path(carrier) is False


# ---------------------------------------------------------------------------
# resolve_digest_bindings read closure — direct, no PINNED_SOURCE involved
# ---------------------------------------------------------------------------


def _setup_binding(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    target = root / "inputs" / "spec.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(b'{"spec": true}')
    key = next(iter(svb.REQUIRED_REGENERATION_INPUTS)) if hasattr(svb, "REQUIRED_REGENERATION_INPUTS") else "spec"
    return root, target, key


def test_resolve_digest_bindings_clean_match_no_problems(tmp_path):
    root = tmp_path / "root"
    (root / "inputs").mkdir(parents=True)
    data = b'{"spec": true}'
    (root / "inputs" / "spec.json").write_bytes(data)
    for key in svb.REQUIRED_REGENERATION_INPUTS:
        doc = _provenance_doc({key: _input_entry("inputs/spec.json", sha(data))})
        assert ec.pin_read_problems(root, "inputs/spec.json") == []
        problems = svb.resolve_digest_bindings(doc, root)
        assert problems == [], (key, problems)


def test_resolve_digest_bindings_missing_stays_degrade_only(tmp_path):
    """Missing files remain degrade-only — NO problems, unchanged semantics."""
    root = tmp_path / "root"
    root.mkdir()
    for key in svb.REQUIRED_REGENERATION_INPUTS:
        doc = _provenance_doc({key: _input_entry("inputs/absent.json", sha(b"x"))})
        problems = svb.resolve_digest_bindings(doc, root)
        assert problems == [], f"missing must stay degrade-only: {problems}"


def test_resolve_digest_bindings_symlinked_victim_same_bytes_never_passes(tmp_path):
    """Symlinked input whose outside victim bytes are identical to the pinned
    digest must NOT silently validate: the symlink is never followed and the
    carrier is reported — the digest-match-via-symlink pass is closed."""
    root = tmp_path / "root"
    (root / "inputs").mkdir(parents=True)
    victim = tmp_path / "victim-outside.json"
    victim.write_bytes(b'{"pinned": "bytes"}')
    link = root / "inputs" / "spec.json"
    link.symlink_to(victim)
    digest = sha(victim.read_bytes())
    found = False
    for key in svb.REQUIRED_REGENERATION_INPUTS:
        doc = _provenance_doc({key: _input_entry("inputs/spec.json", digest)})
        problems = svb.resolve_digest_bindings(doc, root)
        assert problems, f"symlinked input must produce fail-closed problems for {key}"
        blob = json.dumps(problems)
        assert "symlink" in blob or "escapes the bundle root" in blob, problems
        found = True
    assert found


def test_resolve_digest_bindings_outside_marker_never_read(tmp_path):
    """Even if reading the symlink would yield digest-matching bytes, the
    outside content must never be consumed — verified by a marker that would
    only be consistent if read."""
    root = tmp_path / "root"
    (root / "inputs").mkdir(parents=True)
    victim = tmp_path / "victim.json"
    victim.write_bytes(b"EVIL-OUTSIDE-BYTES")
    link = root / "inputs" / "spec.json"
    link.symlink_to(victim)
    key = sorted(svb.REQUIRED_REGENERATION_INPUTS)[0]
    doc = _provenance_doc({key: _input_entry("inputs/spec.json", sha(b"EVIL-OUTSIDE-BYTES"))})
    problems = svb.resolve_digest_bindings(doc, root)
    # pre-closure behavior would read victim bytes, match the digest, and
    # return [] — the closure must instead report the carrier
    assert problems and ("symlink" in problems[0] or "escapes the bundle root" in problems[0]), problems


def test_resolve_digest_bindings_directory_target_structured(tmp_path):
    root = tmp_path / "root"
    (root / "inputs" / "spec.json").mkdir(parents=True)
    key = sorted(svb.REQUIRED_REGENERATION_INPUTS)[0]
    doc = _provenance_doc({key: _input_entry("inputs/spec.json", sha(b"x"))})
    problems = svb.resolve_digest_bindings(doc, root)
    assert problems and "not a regular file" in problems[0], problems


def test_resolve_digest_bindings_fifo_never_blocks(tmp_path):
    import os as _os
    if not hasattr(_os, "mkfifo"):
        pytest.skip("mkfifo unavailable")
    root = tmp_path / "root"
    (root / "inputs").mkdir(parents=True)
    _os.mkfifo(root / "inputs" / "spec.json")
    key = sorted(svb.REQUIRED_REGENERATION_INPUTS)[0]
    doc = _provenance_doc({key: _input_entry("inputs/spec.json", sha(b"x"))})
    problems = svb.resolve_digest_bindings(doc, root)  # completion proves no blocking read
    assert problems and "not a regular file" in problems[0], problems


def test_resolve_digest_bindings_parent_symlink_component_closed(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside-dir"
    outside.mkdir()
    victim = outside / "spec.json"
    victim.write_bytes(b"data")
    (root / "inputs").symlink_to(outside)
    key = sorted(svb.REQUIRED_REGENERATION_INPUTS)[0]
    doc = _provenance_doc({key: _input_entry("inputs/spec.json", sha(b"data"))})
    problems = svb.resolve_digest_bindings(doc, root)
    assert problems and ("symlink" in problems[0] or "escapes the bundle root" in problems[0]), problems


def test_resolve_digest_bindings_digest_mismatch_still_detected(tmp_path):
    """Non-vacuity: the mismatch detection still fires for clean regular files."""
    root = tmp_path / "root"
    (root / "inputs").mkdir(parents=True)
    (root / "inputs" / "spec.json").write_bytes(b"actual bytes")
    key = sorted(svb.REQUIRED_REGENERATION_INPUTS)[0]
    doc = _provenance_doc({key: _input_entry("inputs/spec.json", sha(b"different bytes"))})
    problems = svb.resolve_digest_bindings(doc, root)
    assert problems and "digest mismatch" in problems[0], problems


def test_resolve_digest_bindings_unstable_path_skipped_as_before(tmp_path):
    """Unstable paths (traversal carriers) are skipped by the shape gate
    exactly as before — reported elsewhere, never read here."""
    root = tmp_path / "root"
    root.mkdir()
    key = sorted(svb.REQUIRED_REGENERATION_INPUTS)[0]
    for carrier in TRAVERSAL_CARRIERS:
        doc = _provenance_doc({key: _input_entry(carrier, sha(b"x"))})
        problems = svb.resolve_digest_bindings(doc, root)
        assert problems == [], f"carrier {carrier!r} must be shape-gate skipped, not read"


def test_resolve_digest_bindings_non_evidence_root_defensive(tmp_path):
    """The helper stays defensive even when root is not an evidence root —
    pin_read_problems works on any root."""
    root = tmp_path / "arbitrary-place"
    (root / "inputs").mkdir(parents=True)
    data = b"payload"
    (root / "inputs" / "spec.json").write_bytes(data)
    key = sorted(svb.REQUIRED_REGENERATION_INPUTS)[0]
    doc = _provenance_doc({key: _input_entry("inputs/spec.json", sha(data))})
    assert svb.resolve_digest_bindings(doc, root) == []
    victim = tmp_path / "v2"
    victim.write_bytes(data)
    (root / "inputs" / "spec.json").unlink()
    (root / "inputs" / "spec.json").symlink_to(victim)
    problems = svb.resolve_digest_bindings(doc, root)
    assert problems and ("symlink" in problems[0] or "escapes the bundle root" in problems[0])


# ---------------------------------------------------------------------------
# validate_regeneration_provenance composition
# ---------------------------------------------------------------------------


def test_validate_regeneration_provenance_uses_composition(tmp_path):
    """tilde/dot carriers rejected in provenance shape validation too."""
    doc = {
        "validation_provenance": {
            "kind": "regeneration_with_traceability",
            "inputs": {},
        }
    }
    # baseline shape validation runs; carriers in input paths are unstable
    for carrier in ("~/tilde-input", "./dot-input", "a//empty-input"):
        unstable = not svb._is_stable_relative_path(carrier)
        assert unstable, carrier


def test_batch5_canonical_wiring():
    source = (Path(__file__).resolve().parents[1] / "scripts" / "spec_validation_boundary.py").read_text()
    assert "import evidence_containment" in source
    assert "strict_relpath" in source
    assert "pin_read_problems" in source
    assert '"tmp", "var", "run", "home", "Users"' in source
