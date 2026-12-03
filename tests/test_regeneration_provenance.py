"""Consumer semantics for regeneration provenance — synthetic fixtures only (consumer-pilot#71).

Pins the structural semantics of `validation_provenance.kind = regeneration_with_traceability`
(mumei-demo#521) BEFORE any real artifact is vendored: post-hoc regeneration is a distinct
contemporaneity class, digest-bound inputs are the anti-history-rewriting pin, roll-up
structure fails closed, and approval states are producer-declared mirrored metadata only.
No real artifacts, no producer execution — structural consistency only.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from spec_validation_boundary import (  # noqa: E402
    REGENERATION_KIND,
    resolve_digest_bindings,
    validate_regeneration_provenance,
    validate_spec_validation_doc,
    validation_contemporaneity,
)


def _hex(byte: int = 0) -> str:
    return f"{byte:02x}" * 32


def valid_regeneration_doc() -> dict:
    """Minimal well-formed regeneration artifact — synthetic, never vendored."""
    return {
        "schema": "mumei-agent.spec-validation/v1",
        "spec_source": {"path": "scenarios/synthetic/mumei/example.mm", "kind": "mm", "extraction_provenance": "none"},
        "validation_provenance": {
            "kind": REGENERATION_KIND,
            "generated_by": "scripts/generate_reqlinked_validation.py",
            "note": (
                "post-hoc re-measurement of the unchanged pinned spec bytes with the "
                "reviewer-curated traceability input that was missing at the original emission; "
                "internal-consistency evidence only — not approval, business adequacy, extraction "
                "fidelity, correctness, or semantic equivalence"
            ),
            "inputs": {
                "spec": {"path": "scenarios/synthetic/mumei/example.mm", "sha256": _hex(1)},
                "traceability": {
                    "path": "scenarios/synthetic/agent_traceability.json",
                    "sha256": _hex(2),
                    "kind": "reviewer-curated",
                },
                "original_validation": {
                    "path": "scenarios/synthetic/spec_validation_current.json",
                    "sha256": _hex(3),
                    "note": "untouched historical artifact this regeneration does not replace",
                },
            },
        },
        "atoms": [
            {
                "atom": "example_atom",
                "status": "warning",
                "traceability": {"status": "linked", "requirement_ids": ["REQ-R1"]},
                "checks": {
                    "vacuity": {"status": "warning", "basis": "solver", "findings": [{"kind": "vacuous"}]}
                },
            }
        ],
        "summary": {"atoms": 1, "valid": 0, "invalid": 0, "unknown": 0, "not_checkable": 0, "warning": 1},
        "adequacy": {"status": "not_checkable"},
        "extraction_limitations": [],
        "requirements": [
            {
                "requirement_id": "REQ-R1",
                "traceability_status": "formalized",
                "approval_state": "approved",
                "linked_atoms": ["example_atom"],
                "validation_rollup": "warning",
            },
            {
                "requirement_id": "REQ-R2",
                "traceability_status": "assumed",
                "approval_state": "unreviewed",
                "linked_atoms": [],
                "validation_rollup": "not_established",
                "note": "requirement has no linked clauses — validation roll-up not meaningful",
            },
        ],
        "requirements_summary": {"warning": 1, "not_established": 1, "total": 2},
    }


def mutate(doc: dict, mutation) -> dict:
    copy = json.loads(json.dumps(doc))
    mutation(copy)
    return copy


# --- valid fixture baseline ---------------------------------------------------


def test_valid_regeneration_fixture_passes():
    problems, atom_count, warning_count = validate_spec_validation_doc(valid_regeneration_doc())
    assert problems == [], f"well-formed regeneration fixture must validate clean: {problems}"
    assert atom_count == 1
    assert warning_count == 1, "warning visibility preserved — warnings are evidence, never failure"


def test_contemporaneity_is_post_hoc_never_contemporaneous():
    assert validation_contemporaneity(valid_regeneration_doc()) == "post_hoc_regeneration"
    assert validation_contemporaneity(valid_regeneration_doc()) != "contemporaneous"


# --- provenance kind handling ---------------------------------------------------


def test_missing_provenance_kind_fails_closed():
    def strip(doc):
        doc["validation_provenance"] = {"note": "post-hoc; not approval"}

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), strip))
    assert any("outside vocabulary" in p for p in problems)


def test_unknown_provenance_kind_fails_closed():
    def corrupt(doc):
        doc["validation_provenance"]["kind"] = "retroactive_validation"  # invented contemporaneity upgrade

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert any("outside vocabulary" in p for p in problems), "invented kinds must never smuggle contemporaneity"


def test_contemporaneous_regression_unchanged():
    def contemporaneous(doc):
        doc["validation_provenance"] = {
            "kind": "contemporaneous",
            "note": "validation of the current reviewed contract, run contemporaneously; internal-consistency evidence only, not approval",
        }

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), contemporaneous))
    assert problems == [], f"contemporaneous artifacts must keep validating exactly as before: {problems}"
    assert validation_contemporaneity(mutate(valid_regeneration_doc(), contemporaneous)) == "contemporaneous"


def test_historical_reconstruction_regression_unchanged():
    def reconstruction(doc):
        doc["validation_provenance"] = {"kind": "historical_reconstruction", "note": "reconstructed after the fact"}

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), reconstruction))
    assert problems == [], f"historical reconstruction behavior must be preserved: {problems}"
    assert validation_contemporaneity(mutate(valid_regeneration_doc(), reconstruction)) == "historical_reconstruction"


# --- regeneration shape pinning ---------------------------------------------------


def test_missing_post_hoc_label_fails_closed():
    def corrupt(doc):
        doc["validation_provenance"]["note"] = (
            "re-measurement of the spec bytes; internal-consistency evidence only — not approval"
        )

    problems = validate_regeneration_provenance(mutate(valid_regeneration_doc(), corrupt))
    assert any("post-hoc" in p for p in problems), "without the post-hoc label regeneration could read as contemporaneous"


def test_regeneration_without_trust_boundary_fails_closed():
    def corrupt(doc):
        doc["validation_provenance"]["note"] = "post-hoc re-measurement of the spec bytes"

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert any("trust-boundary" in p for p in problems), (
        "regeneration never lowers the approval/adequacy boundary — the note requirement is additive"
    )


def test_missing_inputs_block_fails_closed():
    def corrupt(doc):
        del doc["validation_provenance"]["inputs"]

    problems = validate_regeneration_provenance(mutate(valid_regeneration_doc(), corrupt))
    assert any("inputs" in p for p in problems)


@pytest.mark.parametrize("key", ["spec", "traceability", "original_validation"])
def test_each_required_input_missing_fails_closed(key):
    def corrupt(doc):
        del doc["validation_provenance"]["inputs"][key]

    problems = validate_regeneration_provenance(mutate(valid_regeneration_doc(), corrupt))
    assert any(key in p for p in problems), f"missing {key} input must fail closed"


@pytest.mark.parametrize(
    "bad_digest",
    ["", "xyz", "A" * 64, "ab" * 32, _hex(1)[:-1], _hex(1) + "0"],
    ids=["empty", "non-hex", "uppercase", "short-32-bytes-ok-length-check", "truncated", "overlong"],
)
def test_malformed_digests_fail_closed(bad_digest):
    def corrupt(doc):
        doc["validation_provenance"]["inputs"]["spec"]["sha256"] = bad_digest

    problems = validate_regeneration_provenance(mutate(valid_regeneration_doc(), corrupt))
    if bad_digest == "ab" * 32:
        # 64 lowercase hex chars — this one is actually well-formed, no problem expected for it
        assert not any("spec" in p and "sha256" in p for p in problems)
    else:
        assert any("sha256" in p for p in problems), f"digest {bad_digest!r} must fail closed"


@pytest.mark.parametrize(
    "bad_path",
    [
        "/home/ubuntu/repos/mumei-demo/scenarios/x.json",
        "/tmp/ymdwork/reconstruction.mm",
        "tmp/staging/spec.mm",
        "../outside/repo.json",
        "scenarios/../../etc/passwd",
        "C:\\staging\\spec.mm",
        "",
    ],
    ids=["absolute", "tmp-scratch", "tmp-relative", "escape", "embedded-escape", "windows-drive", "empty"],
)
def test_absolute_and_staging_paths_rejected(bad_path):
    def corrupt(doc):
        doc["validation_provenance"]["inputs"]["spec"]["path"] = bad_path

    problems = validate_regeneration_provenance(mutate(valid_regeneration_doc(), corrupt))
    assert any("path" in p for p in problems), f"path {bad_path!r} is not portable evidence and must be rejected"


def test_original_validation_must_be_distinct_artifact():
    def corrupt(doc):
        doc["validation_provenance"]["inputs"]["original_validation"]["path"] = (
            doc["validation_provenance"]["inputs"]["spec"]["path"]
        )

    problems = validate_regeneration_provenance(mutate(valid_regeneration_doc(), corrupt))
    assert any("distinct" in p for p in problems)


def test_missing_provenance_block_degrades_artifact_not_chain():
    def corrupt(doc):
        del doc["validation_provenance"]

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert problems, "missing provenance must produce artifact-scoped problems"
    assert all(isinstance(p, str) for p in problems), "problems are per-artifact strings — never exceptions, never chain-wide aborts"


# --- digest resolution -----------------------------------------------------------


def test_digest_resolution_detects_mismatch(tmp_path):
    doc = valid_regeneration_doc()
    spec_rel = doc["validation_provenance"]["inputs"]["spec"]["path"]
    target = tmp_path / spec_rel
    target.parent.mkdir(parents=True)
    target.write_bytes(b"not the pinned bytes")
    problems = resolve_digest_bindings(doc, tmp_path)
    assert any("digest mismatch" in p for p in problems)


def test_digest_resolution_clean_when_bytes_match(tmp_path):
    doc = valid_regeneration_doc()
    for key in ("spec", "traceability", "original_validation"):
        entry = doc["validation_provenance"]["inputs"][key]
        target = tmp_path / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        content = f"pinned bytes for {key}".encode()
        target.write_bytes(content)
        entry["sha256"] = hashlib.sha256(content).hexdigest()
    assert resolve_digest_bindings(doc, tmp_path) == []


def test_unresolved_bindings_degrade_not_fail(tmp_path):
    # no files present at all: bindings are unresolved — degrade-only, never
    # fabricated resolution and never a mismatch error
    assert resolve_digest_bindings(valid_regeneration_doc(), tmp_path) == []


# --- roll-up structure in regeneration context -----------------------------------


def test_dangling_rollup_link_fails_closed():
    def corrupt(doc):
        doc["requirements"][0]["linked_atoms"] = ["atom_that_does_not_exist"]

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert any("absent from the artifact" in p for p in problems)


def test_malformed_summary_fails_closed():
    def corrupt(doc):
        doc["requirements_summary"] = {"warning": 1, "not_established": 1, "total": 5}

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert any("total inconsistent" in p for p in problems)


def test_unlinked_requirement_cannot_pass():
    def corrupt(doc):
        doc["requirements"][1]["validation_rollup"] = "valid"

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert any("never silently pass" in p for p in problems)


def test_rollup_not_laundered_upward():
    def corrupt(doc):
        doc["requirements"][0]["validation_rollup"] = "valid"  # linked atom is warning

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert any("laundered upward" in p for p in problems)


# --- approval mirroring boundary ---------------------------------------------------


def test_approval_state_outside_vocabulary_fails_closed():
    def corrupt(doc):
        doc["requirements"][0]["approval_state"] = "consumer_verified"  # invented upgrade

    problems, _, _ = validate_spec_validation_doc(mutate(valid_regeneration_doc(), corrupt))
    assert any("producer-declared metadata only" in p for p in problems)


def test_approved_state_with_valid_rollup_is_not_consumer_evidence():
    # structural validation passes even when approval_state is approved — because
    # the consumer never reads it as approval evidence either way. pin that the
    # contemporaneity classifier and structural validation carry NO approval signal:
    doc = valid_regeneration_doc()
    problems, _, _ = validate_spec_validation_doc(doc)
    assert problems == []
    assert validation_contemporaneity(doc) == "post_hoc_regeneration"
    # nothing in the consumer vocabulary derives approval from validation:
    # this test documents the boundary — approval_state is mirrored metadata
    # and mumei-demo#525 will shift values toward unreviewed without any
    # consumer semantic change
    assert doc["requirements"][0]["approval_state"] == "approved"
    assert doc["requirements"][1]["approval_state"] == "unreviewed"


# --- no producer execution ---------------------------------------------------------


def test_validation_is_structural_only_no_execution():
    # the validators are pure functions over parsed JSON: no subprocess, no network,
    # no producer logic. pin by feeding a doc whose spec path is executable-shaped —
    # nothing may be invoked
    doc = mutate(valid_regeneration_doc(), lambda d: d["spec_source"].update({"path": "scenarios/x/evil.sh"}))
    problems, _, _ = validate_spec_validation_doc(doc)
    assert problems == [], "spec source path is evidence metadata, never an invocation target"
