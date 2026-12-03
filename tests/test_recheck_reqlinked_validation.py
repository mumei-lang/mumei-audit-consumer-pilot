"""Live consumer validation of the real reqlinked validation artifacts (consumer-pilot#73).

Positive lane: the vendored real artifacts (byte-for-byte from the pinned
mumei-demo commit) pass end-to-end. Negative lanes: synthetic mutations of the
real artifact shapes fail closed in a scratch bundle — digest mismatch,
malformed roll-up, dangling links, stale provenance, absolute/traversal paths,
approval-laundering attempts, cross-pin breakage, vendoring-record corruption.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import recheck_reqlinked_validation as harness  # noqa: E402

BUNDLE = ROOT / "evidence" / "reqlinked-validation"


def _load(lane: str) -> dict:
    return json.loads((BUNDLE / harness.LANES[lane]).read_text(encoding="utf-8"))


def _write_bundle(tmp_path: Path, lane_docs: dict[str, dict], with_inputs: bool = True, with_pack: bool = True) -> Path:
    """Build a scratch bundle mirroring the producer layout with mutated docs."""
    bundle = tmp_path / "bundle"
    for lane, doc in lane_docs.items():
        rel = harness.LANES[lane]
        dest = bundle / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if with_inputs:
            # copy the real input bytes so resolution succeeds unless the test mutates paths
            inputs = (doc.get("validation_provenance") or {}).get("inputs") or {}
            for key in ("spec", "traceability", "original_validation"):
                entry = inputs.get(key) or {}
                path = entry.get("path")
                stable = (
                    isinstance(path, str) and path and not path.startswith("/")
                    and "\\" not in path and ".." not in path.split("/")
                )
                if stable and (BUNDLE / path).is_file():
                    target = bundle / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes((BUNDLE / path).read_bytes())
        if with_pack:
            pack_src = BUNDLE / str(Path(rel).parent / "evidence" / "pack.json")
            pack_dest = bundle / str(Path(rel).parent / "evidence" / "pack.json")
            pack_dest.parent.mkdir(parents=True, exist_ok=True)
            pack_dest.write_bytes(pack_src.read_bytes())
    return bundle


def _lane_problems(report: dict, lane: str) -> list[str]:
    return report["lanes"][lane]["problems"]


# ---------------------------------------------------------------- positive


class TestRealArtifactsPass:
    def test_all_lanes_pass(self) -> None:
        report = harness.run(BUNDLE)
        assert report["status"] == "pass", json.dumps(report, indent=1)[:2000]
        assert set(report["lanes"]) == {"easter3", "payment_ledger", "ymd2ord"}
        for lane in report["lanes"]:
            assert report["lanes"][lane]["status"] == "pass"

    def test_producer_commit_recorded(self) -> None:
        report = harness.run(BUNDLE)
        commit = report["producer_commit_consumed"]
        assert isinstance(commit, str) and len(commit) == 40

    def test_contemporaneity_is_post_hoc_everywhere(self) -> None:
        report = harness.run(BUNDLE)
        for lane, r in report["lanes"].items():
            assert r["contemporaneity"] == "post_hoc_regeneration", lane

    def test_all_inputs_resolved(self) -> None:
        report = harness.run(BUNDLE)
        for lane, r in report["lanes"].items():
            for key, res in r["resolved_inputs"].items():
                assert res["resolved"], f"{lane}.{key} unresolved"

    def test_pack_cross_pin_consistent(self) -> None:
        report = harness.run(BUNDLE)
        for lane, r in report["lanes"].items():
            assert r["pack_cross_pin"]["status"] == "consistent", lane

    def test_report_boundary_honest(self) -> None:
        report = harness.run(BUNDLE)
        blob = json.dumps(report)
        assert "Never approval" in report["boundary"] or "never approval" in report["boundary"].lower()
        for never in ("host_semantic_equivalence", "business_domain_adequacy"):
            assert never in blob
        # the harness must never claim approval/adequacy/correctness as established
        assert report["never_established"]
        assert "approval_of_any_requirement" in report["never_established"]

    def test_artifact_digests_match_pinned_source(self) -> None:
        pin = json.loads((BUNDLE / "PINNED_SOURCE.json").read_text(encoding="utf-8"))
        by_path = {e["path"]: e["sha256"] for e in pin["files"]}
        for lane, rel in harness.LANES.items():
            actual = hashlib.sha256((BUNDLE / rel).read_bytes()).hexdigest()
            assert by_path[rel] == actual, lane

    def test_warning_visibility_preserved_not_laundered(self) -> None:
        # easter3 carries a vacuity warning — live validation must surface it
        report = harness.run(BUNDLE)
        assert report["lanes"]["easter3"]["warning_count"] >= 1

    def test_exit_codes(self, tmp_path: Path) -> None:
        assert harness.run(BUNDLE)["status"] == "pass"
        doc = _load("easter3")
        doc["schema"] = "tampered"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        assert harness.run(bundle)["status"] == "fail"


# ---------------------------------------------------------------- negatives


class TestDigestBindingFailures:
    def test_input_digest_mismatch_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        entry = doc["validation_provenance"]["inputs"]["spec"]
        entry["sha256"] = "0" * 64
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("digest mismatch" in p for p in problems)

    def test_missing_input_in_bundle_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        bundle = _write_bundle(tmp_path, {"easter3": doc}, with_inputs=False)
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("not resolvable" in p for p in problems)

    def test_absolute_path_input_rejected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["validation_provenance"]["inputs"]["spec"]["path"] = "/home/ubuntu/spec.mm"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("stable repo-relative" in p for p in problems)

    def test_traversal_path_input_rejected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["validation_provenance"]["inputs"]["traceability"]["path"] = "../escape/trace.json"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("stable repo-relative" in p for p in problems)

    def test_non_hex_digest_rejected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["validation_provenance"]["inputs"]["traceability"]["sha256"] = "zzz"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("sha256" in p and "hex" in p for p in problems)


class TestProvenanceFailures:
    def test_contemporaneous_mislabel_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["validation_provenance"]["kind"] = "contemporaneous"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        report = harness.run(bundle)
        assert report["lanes"]["easter3"]["contemporaneity"] == "contemporaneous"
        assert any("post_hoc_regeneration" in p for p in _lane_problems(report, "easter3"))

    def test_post_hoc_note_required(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["validation_provenance"]["note"] = "fresh validation evidence"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("post-hoc" in p for p in problems)

    def test_missing_provenance_block_fails_closed(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        del doc["validation_provenance"]
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        assert _lane_problems(harness.run(bundle), "easter3")

    def test_unknown_provenance_kind_fails_closed(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["validation_provenance"]["kind"] = "trusted_generation"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("vocabulary" in p for p in problems)


class TestRollupFailures:
    def test_malformed_rollup_laundering_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        # declare a warning requirement as valid — upward laundering
        target = next(r for r in doc["requirements"] if r.get("validation_rollup") == "warning")
        target["validation_rollup"] = "valid"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert problems

    def test_dangling_linked_atom_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        linked = next(r for r in doc["requirements"] if r.get("linked_atoms"))
        linked["linked_atoms"] = ["atom_that_does_not_exist"]
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("link" in p.lower() or "atom" in p.lower() for p in problems)

    def test_summary_count_tampering_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["requirements_summary"]["warning"] = 0
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        assert _lane_problems(harness.run(bundle), "easter3")

    def test_linked_atoms_empty_must_stay_not_established(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        empty = next(r for r in doc["requirements"] if not r.get("linked_atoms"))
        empty["validation_rollup"] = "valid"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        assert _lane_problems(harness.run(bundle), "easter3")


class TestApprovalLaunderingGuards:
    def test_approval_state_outside_vocabulary_rejected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["requirements"][0]["approval_state"] = "human_approved_final"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        assert _lane_problems(harness.run(bundle), "easter3")

    def test_approved_state_never_inferred_as_approval(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        for r in doc["requirements"]:
            r["approval_state"] = "approved"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        report = harness.run(bundle)
        # structurally passable (mirroring producer-declared states is legal) —
        # but the report must still carry the never-approval boundary
        assert "approval_of_any_requirement" in report["never_established"]
        blob = json.dumps(report).lower()
        assert "consumer-established approval" not in blob
        assert "approved" in json.dumps(report["lanes"]["easter3"]["approval_states_mirrored"])

    def test_status_cleaner_than_worst_check_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        atom = doc["atoms"][0]
        atom["status"] = "valid"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("cleaner" in p for p in problems)


class TestCrossPinAndVendoringRecord:
    def test_pack_digest_mismatch_detected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        # mutate artifact content so its digest diverges from the pack pin
        doc["summary"] = dict(doc.get("summary") or {}, atoms=doc.get("summary", {}).get("atoms", 1))
        doc["extraction_limitations"] = list(doc.get("extraction_limitations") or []) + ["tampered"]
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("cross-pin" in p for p in problems)

    def test_missing_pack_degrades_not_checked(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        bundle = _write_bundle(tmp_path, {"easter3": doc}, with_pack=False)
        report = harness.run(bundle)
        # pack absent is degrade-only for cross-pin — but vendoring integrity is separate;
        # with no pack the cross-pin is not checked, and the lane still validates structurally
        assert report["lanes"]["easter3"]["pack_cross_pin"]["status"] == "not_checked"

    def test_pinned_source_digest_corruption_detected(self, tmp_path: Path) -> None:
        pin = json.loads((BUNDLE / "PINNED_SOURCE.json").read_text(encoding="utf-8"))
        pin["files"][0]["sha256"] = "0" * 64
        bundle = tmp_path / "bundle2"
        import shutil
        shutil.copytree(BUNDLE, bundle)
        (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin), encoding="utf-8")
        report = harness.run(bundle)
        assert report["status"] == "fail"
        assert any("diverge" in p for p in report["top_level_problems"])

    def test_missing_pinned_source_fails(self, tmp_path: Path) -> None:
        bundle = tmp_path / "bundle3"
        import shutil
        shutil.copytree(BUNDLE, bundle)
        (bundle / "PINNED_SOURCE.json").unlink()
        report = harness.run(bundle)
        assert report["status"] == "fail"
        assert any("PINNED_SOURCE" in p for p in report["top_level_problems"])


class TestBackwardCompatibility:
    def test_no_requirements_block_is_noop_not_failure(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        del doc["requirements"]
        del doc["requirements_summary"]
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        # pre-roll-up artifacts are backward-compatible: no roll-up problems
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert not any("roll-up" in p or "requirement" in p.lower() for p in problems)

    def test_trust_boundary_note_required(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        doc["validation_provenance"]["note"] = "post-hoc regeneration without boundary wording"
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        problems = _lane_problems(harness.run(bundle), "easter3")
        # post-hoc present so regeneration check passes, but the trust boundary
        # note ("not approval") must still be present in the provenance note
        assert any("trust-boundary" in p or "approval" in p for p in problems)


class TestWorkflowRegistration:
    def test_harness_test_file_registered_in_consumer_semantics_workflow(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "consumer-semantics.yml").read_text(encoding="utf-8")
        assert "tests/test_recheck_reqlinked_validation.py" in workflow

    def test_vendored_evidence_registered_in_workflow_paths(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "consumer-semantics.yml").read_text(encoding="utf-8")
        assert "evidence/reqlinked-validation" in workflow


class TestMalformedArtifacts:
    def test_unparseable_artifact_fails_closed(self, tmp_path: Path) -> None:
        bundle = tmp_path / "bundle"
        rel = harness.LANES["easter3"]
        dest = bundle / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"{not json")
        report = harness.run(bundle)
        assert report["lanes"]["easter3"]["status"] == "fail"
        assert any("not parseable" in p for p in report["lanes"]["easter3"]["problems"])

    def test_missing_artifact_fails_closed(self, tmp_path: Path) -> None:
        report = harness.run(tmp_path / "empty-bundle")
        assert report["lanes"]["easter3"]["status"] == "fail"
        assert any("missing" in p for p in report["lanes"]["easter3"]["problems"])

    def test_unparseable_pack_fails_closed(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        bundle = _write_bundle(tmp_path, {"easter3": doc}, with_pack=False)
        pack_dest = bundle / "scenarios/real_migration_easter3/evidence/pack.json"
        pack_dest.parent.mkdir(parents=True, exist_ok=True)
        pack_dest.write_bytes(b"<<<>>>")
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("pack.json is not parseable" in p for p in problems)

    def test_ambiguous_pack_entries_rejected(self, tmp_path: Path) -> None:
        doc = _load("easter3")
        bundle = _write_bundle(tmp_path, {"easter3": doc})
        pack_dest = bundle / "scenarios/real_migration_easter3/evidence/pack.json"
        pack = json.loads(pack_dest.read_text(encoding="utf-8"))
        dup = dict(pack["artifacts"][0])
        dup["id"] = "spec_validation_current_reqlinked"
        pack["artifacts"].append(dup)
        # now two entries share the id — ambiguous pinning must fail
        existing = [e for e in pack["artifacts"] if e["id"] == "spec_validation_current_reqlinked"]
        assert len(existing) == 2
        pack_dest.write_text(json.dumps(pack), encoding="utf-8")
        problems = _lane_problems(harness.run(bundle), "easter3")
        assert any("ambiguous" in p or "multiple" in p for p in problems)


def _bundle_with_mutated_pin(tmp_path: Path, mutate) -> Path:
    import shutil
    bundle = tmp_path / "pin-bundle"
    shutil.copytree(BUNDLE, bundle)
    pin = json.loads((bundle / "PINNED_SOURCE.json").read_text(encoding="utf-8"))
    mutate(pin)
    (bundle / "PINNED_SOURCE.json").write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return bundle


class TestPinnedSourceHardening:
    def test_required_artifact_entry_omission_fails(self, tmp_path: Path) -> None:
        target = harness.LANES["easter3"]
        def mutate(pin):
            pin["files"] = [f for f in pin["files"] if f["path"] != target]
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("required entry omitted" in p and target in p for p in report["top_level_problems"])

    def test_required_input_entry_omission_fails(self, tmp_path: Path) -> None:
        target = "scenarios/real_migration_easter3/agent_traceability.json"
        def mutate(pin):
            pin["files"] = [f for f in pin["files"] if f["path"] != target]
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("required entry omitted" in p for p in report["top_level_problems"])

    def test_required_pack_entry_omission_fails(self, tmp_path: Path) -> None:
        target = "scenarios/real_migration_ymd2ord/evidence/pack.json"
        def mutate(pin):
            pin["files"] = [f for f in pin["files"] if f["path"] != target]
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("required entry omitted" in p for p in report["top_level_problems"])

    def test_producer_commit_malformed_fails(self, tmp_path: Path) -> None:
        report = harness.run(_bundle_with_mutated_pin(tmp_path, lambda pin: pin.__setitem__("producer_commit", "not-a-commit")))
        assert report["status"] == "fail"
        assert any("producer_commit" in p for p in report["top_level_problems"])

    def test_producer_commit_missing_fails(self, tmp_path: Path) -> None:
        report = harness.run(_bundle_with_mutated_pin(tmp_path, lambda pin: pin.pop("producer_commit")))
        assert report["status"] == "fail"

    def test_absolute_path_entry_fails(self, tmp_path: Path) -> None:
        def mutate(pin):
            pin["files"][0]["path"] = "/etc/passwd"
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("stable repo-relative" in p for p in report["top_level_problems"])

    def test_traversal_path_entry_fails(self, tmp_path: Path) -> None:
        def mutate(pin):
            pin["files"][0]["path"] = "../../outside.json"
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("stable repo-relative" in p for p in report["top_level_problems"])

    def test_duplicate_path_entry_fails(self, tmp_path: Path) -> None:
        def mutate(pin):
            pin["files"].append(dict(pin["files"][0]))
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("duplicate path" in p for p in report["top_level_problems"])

    def test_byte_size_mismatch_fails(self, tmp_path: Path) -> None:
        def mutate(pin):
            pin["files"][0]["bytes"] = pin["files"][0]["bytes"] + 1
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("size mismatch" in p for p in report["top_level_problems"])

    def test_malformed_entry_shape_fails(self, tmp_path: Path) -> None:
        def mutate(pin):
            pin["files"][0]["sha256"] = "UPPERCASE"
            pin["files"][1]["bytes"] = -3
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        blob = " ".join(report["top_level_problems"])
        assert "64 lowercase hex" in blob and "non-negative integer" in blob

    def test_schema_missing_fails(self, tmp_path: Path) -> None:
        report = harness.run(_bundle_with_mutated_pin(tmp_path, lambda pin: pin.pop("schema")))
        assert report["status"] == "fail"
        assert any("schema" in p for p in report["top_level_problems"])

    def test_files_not_a_list_fails(self, tmp_path: Path) -> None:
        report = harness.run(_bundle_with_mutated_pin(tmp_path, lambda pin: pin.__setitem__("files", {})))
        assert report["status"] == "fail"

    def test_hardened_record_still_passes_real_bundle(self) -> None:
        report = harness.run(BUNDLE)
        assert report["status"] == "pass"
        assert not report["top_level_problems"]


class TestPinnedSourceFinalHardening:
    def test_invalid_utf8_pin_fails_closed_not_crash(self, tmp_path: Path) -> None:
        import shutil
        bundle = tmp_path / "utf8-bundle"
        shutil.copytree(BUNDLE, bundle)
        (bundle / "PINNED_SOURCE.json").write_bytes(b"\xff\xfe\x00invalid")
        report = harness.run(bundle)  # must not raise
        assert report["status"] == "fail"
        assert any("not parseable" in p for p in report["top_level_problems"])

    def test_wrong_producer_repo_fails(self, tmp_path: Path) -> None:
        def mutate(pin):
            pin["producer_repo"] = "attacker/forked-demo"
        report = harness.run(_bundle_with_mutated_pin(tmp_path, mutate))
        assert report["status"] == "fail"
        assert any("producer_repo" in p for p in report["top_level_problems"])

    def test_exact_producer_repo_passes(self) -> None:
        pin = json.loads((BUNDLE / "PINNED_SOURCE.json").read_text(encoding="utf-8"))
        assert pin["producer_repo"] == "mumei-lang/mumei-demo"
        assert harness.run(BUNDLE)["status"] == "pass"
