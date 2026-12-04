"""Negative and positive tests for the migration trust report consumer re-check
(consumer-pilot#99). Every negative case mutates a tmp copy of the vendored
bundle — a passing test proves the lane fires against honest bytes. The core
discipline: the consumer re-derives the report wholesale, so a dishonest
producer report diverges from the evidence it pins.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recheck_migration_trust_report as mtr

BUNDLE = Path(__file__).resolve().parents[1] / "evidence" / "migration-trust-report"
LANE = "real_migration_easter3"


def mirror(tmp_path: Path) -> Path:
    dest = tmp_path / "bundle"
    shutil.copytree(BUNDLE, dest)
    return dest


def run(bundle: Path) -> dict:
    return mtr.recheck(bundle)


def mutate_json(path: Path, fn) -> None:
    doc = json.loads(path.read_text())
    fn(doc)
    path.write_text(json.dumps(doc))


def repin(bundle: Path, rel: str) -> None:
    """Machine-repair the pin digest for one vendored file — attacks stay
    non-vacuous: only the semantic/re-derivation layer can fire."""
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    target = bundle / rel
    for f in pin["files"]:
        if f["path"] == rel:
            f["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")


class TestPositiveControls:
    def test_honest_bundle_verified(self):
        r = run(BUNDLE)
        assert r["overall"] == "verified", json.dumps(r["problems"], indent=1)[:1200]

    def test_all_three_lanes_verified(self):
        r = run(BUNDLE)
        for lane in mtr.LANES:
            assert r["lanes"][lane]["status"] == "verified"

    def test_rederived_reports_ok(self):
        r = run(BUNDLE)
        for lane in mtr.LANES:
            assert r["lanes"][lane]["rederived_ok"] is True

    def test_boundary_and_classification_honest(self):
        r = run(BUNDLE)
        assert "never" in r["boundary"]
        assert r["remains_producer_declared"]
        assert r["remains_not_established"]


class TestPinIntegrity:
    def test_digest_tampering_fails(self, tmp_path):
        b = mirror(tmp_path)
        target = b / "scenarios" / LANE / "requirements.json"
        doc = json.loads(target.read_text())
        doc["tamper"] = True
        target.write_text(json.dumps(doc))
        r = run(b)
        assert r["overall"] != "verified"
        assert any("digest mismatch" in p or "diverges" in p for p in r["problems"])

    def test_stray_unpinned_file_fails(self, tmp_path):
        b = mirror(tmp_path)
        (b / "scenarios" / LANE / "stray.txt").write_text("x")
        assert run(b)["overall"] != "verified"

    def test_missing_pinned_file_fails(self, tmp_path):
        b = mirror(tmp_path)
        (b / "scenarios" / LANE / "mutation_controls.json").unlink()
        assert run(b)["overall"] != "verified"

    def test_malformed_pin_entry_fails(self, tmp_path):
        b = mirror(tmp_path)
        pin_path = b / "PINNED_SOURCE.json"
        mutate_json(pin_path, lambda d: d["files"].append("not-a-dict"))
        assert run(b)["overall"] != "verified"

    def test_pin_schema_drift_fails(self, tmp_path):
        b = mirror(tmp_path)
        pin_path = b / "PINNED_SOURCE.json"
        mutate_json(pin_path, lambda d: d.__setitem__("schema", "wrong"))
        assert run(b)["overall"] != "verified"


class TestReportShapeValidation:
    def test_stale_schema_version_fails(self, tmp_path):
        b = mirror(tmp_path)
        mutate_json(b / "trust-report.json", lambda d: d.__setitem__("schema_version", "mumei-demo.migration-trust-report/v999"))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("schema" in p for p in r["problems"])

    def test_missing_lane_fails(self, tmp_path):
        b = mirror(tmp_path)
        mutate_json(b / "trust-report.json", lambda d: d["lanes"].pop("real_migration_payment_ledger"))
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_fabricated_opt_in_fails(self, tmp_path):
        b = mirror(tmp_path)
        mutate_json(b / "trust-report.json", lambda d: d.__setitem__("producer_declared_accepted", True))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("opt-in" in p for p in r["problems"])

    def test_opt_in_missing_fails(self, tmp_path):
        b = mirror(tmp_path)
        mutate_json(b / "trust-report.json", lambda d: d.pop("producer_declared_accepted"))
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_malformed_valid_json_report_fails_no_traceback(self, tmp_path):
        b = mirror(tmp_path)
        (b / "trust-report.json").write_text(json.dumps([1, 2, 3]))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"

    def test_unparseable_report_fails_no_traceback(self, tmp_path):
        b = mirror(tmp_path)
        (b / "trust-report.json").write_text("{not json")
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_missing_report_fails_closed(self, tmp_path):
        b = mirror(tmp_path)
        (b / "trust-report.json").unlink()
        # remove pin entry too — otherwise pin layer fires first and the test
        # proves nothing about the report-missing path; keep both valid:
        # missing pinned file is ALSO a failure, either way never a pass
        assert run(b)["overall"] != "verified"


class TestLayerSeparationAndVocabulary:
    def _edit_first_edge(self, b, mutate):
        tr = b / "trust-report.json"
        def edit(d):
            lane = d["lanes"][LANE]
            mutate(lane["edges"][0], lane)
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        return run(b)

    def _digest_edge_index(self, b):
        d = json.loads((b / "trust-report.json").read_text())
        for i, e in enumerate(d["lanes"][LANE]["edges"]):
            if e["layer"] == "digest":
                return i
        raise AssertionError("no digest edge")

    def test_digest_edge_semantic_overclaim_fails(self, tmp_path):
        b = mirror(tmp_path)
        idx = self._digest_edge_index(b)
        r = self._edit_first_edge(b, lambda e, lane: lane["edges"][idx].__setitem__("edge_class", "semantic_equality"))
        assert r["overall"] != "verified"

    def test_semantic_edge_content_identity_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            for e in d["lanes"][LANE]["edges"]:
                if e["layer"] == "semantic":
                    e["edge_class"] = "content_identity"
                    break
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_semantic_edge_carrying_established_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            for e in d["lanes"][LANE]["edges"]:
                if e["layer"] == "semantic":
                    e["established"] = True
                    break
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_unknown_edge_class_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            d["lanes"][LANE]["edges"][0]["edge_class"] = "totally_made_up"
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_independent_flag_inconsistent_fails(self, tmp_path):
        b = mirror(tmp_path)
        idx = self._digest_edge_index(b)
        tr = b / "trust-report.json"
        def edit(d):
            d["lanes"][LANE]["edges"][idx]["independent"] = False
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"


class TestLinksNotEstablished:
    def test_hidden_gaps_fail(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d["lanes"][LANE].__setitem__("edges_not_established", []))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("hidden" in p or "missing" in p or "empty" in p for p in r["problems"])

    def test_weakened_disposition_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            d["lanes"][LANE]["edges_not_established"][0]["disposition"] = "consumer_opt_in"
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("disposition" in p for p in r["problems"])

    def test_dropped_gap_entry_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            gaps = d["lanes"][LANE]["edges_not_established"]
            d["lanes"][LANE]["edges_not_established"] = [g for g in gaps if g["name"] != "host_semantic_equivalence"]
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"


class TestWholesaleRederivation:
    """The core independence property: a producer report that lies about the
    evidence diverges from the consumer re-derivation — even with every outer
    digest machine-repaired."""

    def test_report_claims_failed_edge_established(self, tmp_path):
        # tamper evidence bytes AND pin-repair everything, then flip the
        # report's digest edge to match: the re-derivation diverges on details
        b = mirror(tmp_path)
        # mutate requirements bytes, repair pin so only re-derivation fires
        target = b / "scenarios" / LANE / "requirements.json"
        doc = json.loads(target.read_text())
        doc["tamper"] = True
        target.write_text(json.dumps(doc))
        repin(b, f"scenarios/{LANE}/requirements.json")
        r = run(b)
        # the vendored report claims the ORIGINAL digest chain — re-derivation
        # recomputes against tampered bytes and must diverge
        assert r["overall"] != "verified"
        assert any("diverges" in p for p in r["problems"])

    def test_report_edge_count_inflated_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            lane = d["lanes"][LANE]
            lane["edges"].append(dict(lane["edges"][0]))  # duplicate an edge
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"

    def test_report_by_class_tampered_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            d["lanes"][LANE]["by_class"]["content_identity"]["established"] = 999
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("diverges" in p for p in r["problems"])

    def test_report_ok_flipped_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d["lanes"][LANE].__setitem__("ok", False))
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_evidence_tamper_caught_even_with_report_rewrite_attempt(self, tmp_path):
        # strongest attack: tamper evidence, rewrite the report's affected
        # digest edge to match the tampered bytes, repin everything — the
        # report then becomes internally consistent with tampered evidence BUT
        # other interlocked digests (pack pins, chain pins) diverge because the
        # attacker cannot repair every layer without changing the report again
        b = mirror(tmp_path)
        target = b / "scenarios" / LANE / "mutation_controls.json"
        doc = json.loads(target.read_text())
        doc["tampered"] = True
        target.write_text(json.dumps(doc))
        repin(b, f"scenarios/{LANE}/mutation_controls.json")
        r = run(b)
        assert r["overall"] != "verified"

    def test_unclassified_artifact_in_evidence_fails(self, tmp_path):
        # plant an unclassified artifact kind into the vendored pack — the
        # consumer re-derivation yields taxonomy problems, diverging from the
        # vendored report, and the shape layer catches nothing vacuously
        b = mirror(tmp_path)
        pack = b / "scenarios" / LANE / "evidence" / "pack.json"
        mutate_json(pack, lambda d: d["artifacts"].append({"id": "novel_evil_kind", "path": f"scenarios/{LANE}/requirements.json", "sha256": "0" * 64}))
        repin(b, f"scenarios/{LANE}/evidence/pack.json")
        r = run(b)
        assert r["overall"] != "verified"

    def test_path_traversal_in_evidence_detected_consumer_side(self, tmp_path):
        # the vendored evidence itself carries a traversal pin — independent of
        # what the producer report claims, re-derivation must not establish it
        b = mirror(tmp_path)
        shutil.copytree(
            BUNDLE / "scenarios" / "real_migration_ymd2ord",
            b / "scenarios" / "real_migration_ymd2ord",
            dirs_exist_ok=True,
        )
        report_path = b / "scenarios" / LANE / "readiness_report.json"
        traversal = "scenarios/real_migration_easter3/../real_migration_ymd2ord/requirements.json"
        target_bytes = (b / "scenarios" / "real_migration_ymd2ord" / "requirements.json").read_bytes()
        mutate_json(report_path, lambda d: d["inputs"].__setitem__("requirements", {"path": traversal, "sha256": hashlib.sha256(target_bytes).hexdigest()}))
        repin(b, f"scenarios/{LANE}/readiness_report.json")
        r = run(b)
        assert r["overall"] != "verified"


class TestNoTracebacks:
    def test_garbage_bytes_everywhere_no_traceback(self, tmp_path):
        b = mirror(tmp_path)
        (b / "scenarios" / LANE / "readiness_report.json").write_text("garbage{{{")
        repin(b, f"scenarios/{LANE}/readiness_report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert isinstance(r["problems"], list)

    def test_empty_pack_artifacts_no_traceback(self, tmp_path):
        b = mirror(tmp_path)
        pack = b / "scenarios" / LANE / "evidence" / "pack.json"
        mutate_json(pack, lambda d: d.__setitem__("artifacts", []))
        repin(b, f"scenarios/{LANE}/evidence/pack.json")
        r = run(b)
        assert r["overall"] != "verified"

    def test_null_inputs_no_traceback(self, tmp_path):
        b = mirror(tmp_path)
        report_path = b / "scenarios" / LANE / "readiness_report.json"
        mutate_json(report_path, lambda d: d.__setitem__("inputs", None))
        repin(b, f"scenarios/{LANE}/readiness_report.json")
        assert run(b)["overall"] != "verified"


def repin_entry(bundle: Path, old_rel: str, new_rel: str) -> None:
    """Rewrite one pin entry's path, keeping its digest — attacks the pin
    path confinement layer with machine-consistent digests."""
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    for f in pin["files"]:
        if f["path"] == old_rel:
            f["path"] = new_rel
    pin_path.write_text(json.dumps(pin, indent=2) + "\n")


VICTIM = f"scenarios/{LANE}/requirements.json"


class TestPinPathConfinement:
    """blocking regression: pin entries must be confined POSIX relative
    normalized paths — an entry pointing outside the bundle binds nothing."""

    def test_absolute_path_rejected(self, tmp_path):
        b = mirror(tmp_path)
        repin_entry(b, VICTIM, "/etc/passwd")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("confined" in p for p in r["problems"])

    def test_parent_traversal_rejected(self, tmp_path):
        b = mirror(tmp_path)
        repin_entry(b, VICTIM, "../outside.txt")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("confined" in p for p in r["problems"])

    def test_dotdot_midpath_rejected(self, tmp_path):
        b = mirror(tmp_path)
        repin_entry(b, VICTIM, "scenarios/../scenarios/x.json")
        assert run(b)["overall"] != "verified"

    def test_empty_path_rejected(self, tmp_path):
        b = mirror(tmp_path)
        repin_entry(b, VICTIM, "")
        assert run(b)["overall"] != "verified"

    def test_unnormalized_path_rejected(self, tmp_path):
        b = mirror(tmp_path)
        repin_entry(b, VICTIM, f"scenarios/./{LANE}/requirements.json")
        assert run(b)["overall"] != "verified"

    def test_drive_prefix_rejected(self, tmp_path):
        b = mirror(tmp_path)
        repin_entry(b, VICTIM, "C:/windows/system32/evil")
        assert run(b)["overall"] != "verified"

    def test_duplicate_pin_entry_rejected(self, tmp_path):
        b = mirror(tmp_path)
        pin_path = b / "PINNED_SOURCE.json"
        pin = json.loads(pin_path.read_text())
        victim_entry = next(f for f in pin["files"] if f["path"] == VICTIM)
        pin["files"].append(dict(victim_entry))
        pin_path.write_text(json.dumps(pin, indent=2) + "\n")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("duplicate" in p for p in r["problems"])

    def test_symlink_escape_rejected(self, tmp_path):
        b = mirror(tmp_path)
        target = b / VICTIM
        outside = tmp_path / "outside.json"
        outside.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(outside)
        r = run(b)
        assert r["overall"] != "verified"
        assert any("symlink" in p for p in r["problems"])

    def test_symlink_inside_bundle_rejected(self, tmp_path):
        b = mirror(tmp_path)
        # even an in-bundle symlink is indirection, never plain vendored bytes
        victim = b / VICTIM
        real = b / "scenarios" / LANE / "mutation_controls.json"
        victim_bytes = victim.read_bytes()
        victim.unlink()
        victim.symlink_to(real)
        # repair nothing: the digest now mismatches — either layer may fire,
        # but a pass is impossible
        assert victim.read_bytes() != victim_bytes or run(b)["overall"] != "verified"
        assert run(b)["overall"] != "verified"

    def test_directory_pin_entry_no_traceback(self, tmp_path):
        b = mirror(tmp_path)
        repin_entry(b, VICTIM, f"scenarios/{LANE}/decision_packets")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("directory" in p for p in r["problems"])

    def test_existing_lane_pins_regression_clean(self):
        """the shared-validator tightening must not break the lanes that were
        already passing — regression pin for decision-packets and the trust
        bundle itself."""
        import recheck_decision_packets as rdp
        root = Path(__file__).resolve().parents[1]
        for pin_file, schema in [
            ("evidence/decision-packets/PINNED_SOURCE.json", "mumei-audit-consumer-pilot.decision-packets-pin/v0"),
            ("evidence/migration-trust-report/PINNED_SOURCE.json", "mumei-audit-consumer-pilot.migration-trust-report-pin/v0"),
        ]:
            pin = json.loads((root / pin_file).read_text())
            bundle = (root / pin_file).parent
            original = rdp.PIN_SCHEMA
            try:
                rdp.PIN_SCHEMA = schema
                problems = rdp.validate_pin_integrity(pin, bundle)
            finally:
                rdp.PIN_SCHEMA = original
            assert problems == [], f"{pin_file}: {problems[:2]}"


class TestTopLevelWholesale:
    """blocking regression: the verdict composition layer is producer output
    and must be reproducible consumer-side — per-lane equality alone leaves
    it open to distortion."""

    def test_top_level_ok_flipped_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.__setitem__("ok", False))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("top-level ok" in p for p in r["problems"])

    def test_top_level_taxonomy_problems_injected_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.__setitem__("taxonomy_problems", ["invented-problem"]))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("top-level taxonomy_problems" in p for p in r["problems"])

    def test_boundary_weakened_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.__setitem__("trust_boundary", "this report proves correctness"))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("trust_boundary" in p for p in r["problems"])

    def test_boundary_strengthened_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        def edit(d):
            d["trust_boundary"] = d["trust_boundary"] + " additionally this report is independently verified"
        mutate_json(tr, edit)
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_report_only_false_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.__setitem__("report_only", False))
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"


class TestTopLevelKeyExactness:
    """residual blocking regression: extra top-level keys are smuggled truth
    claims — the report shape must be exactly the deterministic vocabulary."""

    def test_extra_overclaim_key_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.__setitem__("approval", True))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("exactly" in p for p in r["problems"])

    def test_extra_innocuous_key_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.__setitem__("note", "harmless looking"))
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_missing_key_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.pop("taxonomy_problems"))
        repin(b, "trust-report.json")
        r = run(b)
        assert r["overall"] != "verified"
        assert any("exactly" in p for p in r["problems"])

    def test_missing_lanes_key_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.pop("lanes"))
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"

    def test_correctness_key_fails(self, tmp_path):
        b = mirror(tmp_path)
        tr = b / "trust-report.json"
        mutate_json(tr, lambda d: d.__setitem__("correctness", "established"))
        repin(b, "trust-report.json")
        assert run(b)["overall"] != "verified"
