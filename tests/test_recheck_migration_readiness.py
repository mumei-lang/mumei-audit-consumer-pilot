"""Negative and positive tests for the migration-readiness consumer re-check.

Every negative case mutates vendored bytes inside a tmp copy of the real
bundle, so a passing test proves the semantic layer fires against honest
bytes — never vacuous. Positive controls pin the honest vendored packaging.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import recheck_migration_readiness as recheck

BUNDLE = Path(__file__).resolve().parents[1] / "evidence" / "migration-readiness"
LANES = sorted(recheck.LANES)
LANE = "real_migration_easter3"


def mirror_bundle(tmp_path: Path) -> Path:
    dest = tmp_path / "bundle"
    shutil.copytree(BUNDLE, dest)
    return dest


def lane_file(bundle: Path, lane: str, name: str) -> Path:
    return bundle / "scenarios" / lane / name


def mutate_json(path: Path, fn) -> None:
    doc = json.loads(path.read_text())
    fn(doc)
    path.write_text(json.dumps(doc))


def repin_all(bundle: Path, repair_pack: bool = True) -> None:
    """Full machine-consistent repair after deliberate mutation — PINNED_SOURCE
    AND the per-lane pack readiness_report digests — so ONLY the semantic
    layer can fire. Tests that attack the pack itself pass repair_pack=False
    so their pack mutation is not silently repaired away (non-vacuity)."""
    import hashlib
    if repair_pack:
        for lane in LANES:
            pack_path = lane_file(bundle, lane, "evidence/pack.json")
            report_path = lane_file(bundle, lane, "readiness_report.json")
            if not pack_path.is_file() or not report_path.is_file():
                continue
            pack = json.loads(pack_path.read_text())
            for a in pack.get("artifacts", []):
                if isinstance(a, dict) and a.get("id") == "readiness_report":
                    a["sha256"] = hashlib.sha256(report_path.read_bytes()).hexdigest()
            pack_path.write_text(json.dumps(pack))
    pin_path = bundle / "PINNED_SOURCE.json"
    pin = json.loads(pin_path.read_text())
    pin["files"] = [e for e in pin["files"] if (bundle / e["path"]).is_file()]
    for entry in pin["files"]:
        f = bundle / entry["path"]
        entry["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        entry["bytes"] = len(f.read_bytes())
    pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")


def run(bundle: Path) -> dict:
    return recheck.run(bundle)


def lane_problems(report: dict, lane: str = LANE) -> list[str]:
    return report["lanes"][lane]["problems"]


class TestPositiveControls:
    def test_honest_vendored_bundle_passes(self):
        report = run(BUNDLE)
        assert report["status"] == "pass", json.dumps(report, indent=1)[:2000]

    def test_post_decision_bundle_passes_with_wholesale_rederivation(self):
        report = run(BUNDLE.with_name("migration-readiness-post-decision"))
        assert report["status"] == "pass", report
        lane = report["lanes"][recheck.decisions.YMD2ORD]
        assert lane["independent_recomputations"]["wholesale_rederivation"] == "compared"

    @pytest.mark.parametrize("row", ["R7", "R10"])
    @pytest.mark.parametrize("mutation, expected", [
        ("wrong decision", "decision does not match pinned decision source"),
        ("wrong source", "decision source digest mismatch"),
        ("missing source", "pinned decision source unavailable or invalid"),
        ("formalized", "pinned accept requires status unformalized"),
    ])
    def test_post_decision_fails_closed(self, tmp_path, row, mutation, expected):
        bundle = tmp_path / "bundle"
        shutil.copytree(BUNDLE.with_name("migration-readiness-post-decision"), bundle)
        lane = recheck.decisions.YMD2ORD
        source = bundle / recheck.decisions.event_path("ymd2ord", row)
        if mutation == "wrong decision":
            def replace(report):
                record = next(r for r in report["unformalized_modeling_limitations"] if r["requirement_id"] == row)
                record["decision"] = "human decision accept per another issue"
            mutate_json(lane_file(bundle, lane, "readiness_report.json"), replace)
        elif mutation == "wrong source":
            other_row = "R7" if row == "R10" else "R10"
            source.write_bytes((bundle / recheck.decisions.event_path("ymd2ord", other_row)).read_bytes())
        elif mutation == "missing source":
            source.unlink()
        else:
            def promote(requirements):
                next(r for r in requirements["requirements"] if r["id"] == row)["status"] = "formalized"
            mutate_json(lane_file(bundle, lane, "requirements.json"), promote)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any(row in p and expected in p for p in lane_problems(report, lane))

    @pytest.mark.parametrize("lane", LANES)
    def test_both_lanes_ready_observed(self, lane):
        report = run(BUNDLE)
        assert report["lanes"][lane]["readiness_observed"] == "ready_for_human_review"
        assert report["lanes"][lane]["pack_cross_pin"]["status"] == "consistent"

    def test_boundary_and_never_established_present(self):
        report = run(BUNDLE)
        assert "never approval" in report["boundary"]
        assert "semantic_equivalence" in report["never_established"]

    def test_honest_unreviewed_surfaces_never_flagged(self):
        # non-vacuity for the scan: canonical approval_state rows exist and pass
        report = json.loads((BUNDLE / "scenarios" / LANE / "readiness_report.json").read_text())
        states = [r.get("approval_state") for r in report["requirements"]]
        assert states and all(s == "unreviewed" for s in states)
        assert run(BUNDLE)["status"] == "pass"


class TestReportIntegrity:
    def test_missing_report_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        lane_file(bundle, LANE, "readiness_report.json").unlink()
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"

    def test_malformed_report_json_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        lane_file(bundle, LANE, "readiness_report.json").write_text("{not json")
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    def test_report_top_level_list_fails_no_traceback(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        lane_file(bundle, LANE, "readiness_report.json").write_text("[]")
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("not an object" in p for p in lane_problems(report))

    def test_wrong_schema_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), lambda d: d.__setitem__("schema", "wrong.schema/v99"))
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("schema" in p for p in lane_problems(report))

    def test_readiness_outside_vocabulary_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), lambda d: d.__setitem__("readiness", "approved_for_production"))
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    def test_stale_input_digest_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "requirements.json"), lambda d: d.__setitem__("note", "mutated"))
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("digest mismatch" in p or "chain" in p for p in lane_problems(report))

    def test_weakened_boundary_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), lambda d: d.__setitem__("boundary", "readiness packaging — approval"))
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("boundary" in p for p in lane_problems(report))

    def test_semantic_equivalence_upgrade_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), lambda d: d.__setitem__("semantic_equivalence", "established"))
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    def test_correctness_field_overclaim_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), lambda d: d.__setitem__("correctness", "established"))
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"


class TestClassificationRederivation:
    def test_hidden_open_decision_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        lane2 = "real_migration_ymd2ord"
        def mut(d):
            for row in d["requirements"]:
                if row.get("id") == "R11":
                    row["status"] = "needs_review"
                    row["decision"] = "synthetic regression decision"
                    row["business_decision"] = "synthetic regression business decision"
        mutate_json(lane_file(bundle, lane2, "requirements.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("open business decisions diverge" in p for p in lane_problems(report, lane2))

    def test_hidden_requirement_row_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"] = d["requirements"][1:]
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("hidden" in p for p in lane_problems(report))

    def test_duplicated_requirement_row_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"] = d["requirements"] + [dict(d["requirements"][0])]
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("duplicated" in p for p in lane_problems(report))

    def test_fabricated_requirement_row_fails(self, tmp_path):
        # digest machine-consistent: pack + PINNED both re-pinned so only the
        # semantic exact-set layer can fire
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"].append({
                "requirement_id": "R999", "classification": "formalized",
                "approval_state": "unreviewed", "requirement": "fabricated", "provenance": "x",
            })
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        import hashlib
        pack_path = lane_file(bundle, LANE, "evidence/pack.json")
        pack = json.loads(pack_path.read_text())
        rp = lane_file(bundle, LANE, "readiness_report.json")
        for a in pack["artifacts"]:
            if a.get("id") == "readiness_report":
                a["sha256"] = hashlib.sha256(rp.read_bytes()).hexdigest()
        pack_path.write_text(json.dumps(pack))
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("absent from vendored requirements" in p and "R999" in p for p in lane_problems(report))

    def test_misclassified_row_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["classification"] = "formalized" if d["requirements"][0]["classification"] != "formalized" else "assumed"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("re-derivation" in p for p in lane_problems(report))

    def test_unformalized_misclassified_as_decision_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        lane2 = "real_migration_ymd2ord"  # ymd2ord carries unformalized rows
        rep_src = json.loads(lane_file(bundle, lane2, "readiness_report.json").read_text())
        unf = rep_src.get("unformalized_modeling_limitations") or []
        if not unf:
            pytest.skip("no unformalized rows in this lane")
        def mut(d):
            moved = d["unformalized_modeling_limitations"].pop(0)
            d["open_business_decisions"].append(moved)
        mutate_json(lane_file(bundle, lane2, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"

    def test_hidden_assumed_premise_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["assumed_modeling_premises"] = []
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("assumed premises diverge" in p for p in lane_problems(report))


class TestChainPins:
    def test_stale_traceability_pin_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "agent_traceability.json"), lambda d: d.__setitem__("note", "x"))
        repin_all(bundle)  # vendoring consistent — chain pin inside validation now stale
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("chain" in p for p in lane_problems(report))

    def test_stale_validation_pin_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        cfg = recheck.LANES[LANE]
        mutate_json(lane_file(bundle, LANE, cfg["validation"]), lambda d: d.__setitem__("note", "x"))
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"

    def test_missing_input_ref_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            del d["inputs"]["traceability"]
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("inputs.traceability" in p for p in lane_problems(report))

    def test_wrong_input_path_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["inputs"]["requirements"]["path"] = "scenarios/other/requirements.json"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"


class TestApprovalScan:
    @pytest.mark.parametrize("smuggled", ["approvalState", "humanApproval", "approved_by", "final_decision", "outcome"])
    def test_normalized_approval_keys_fail(self, smuggled, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0][smuggled] = "approved"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail", smuggled
        assert any(smuggled in p for p in lane_problems(report)), smuggled

    def test_approval_state_approved_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["approval_state"] = "approved"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("approval_state" in p for p in lane_problems(report))

    def test_bare_rejected_key_outside_coverage_fails(self, tmp_path):
        # positional allowlist must not leak: rejected is canonical only inside coverage_by_status
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["rejected"] = True
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("rejected" in p for p in lane_problems(report))

    def test_positional_key_outside_canonical_position_fails(self, tmp_path):
        # regression: exact-parent positional matching — a visibility key nested
        # inside requirement rows is not in its canonical top-level position
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["open_business_decisions"] = [{"state": "approved"}]
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("open_business_decisions" in p for p in lane_problems(report))

    def test_decision_key_deep_inside_row_fails(self, tmp_path):
        # decision is canonical only directly on visibility rows, never deeper
        bundle = mirror_bundle(tmp_path)
        lane2 = "real_migration_ymd2ord"
        def mut(d):
            d["unformalized_modeling_limitations"][0]["nested"] = {"decision": "approved"}
        mutate_json(lane_file(bundle, lane2, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("decision" in p for p in lane_problems(report, lane2))

    @pytest.mark.parametrize("mutval", [{"meta": {"approval": {}}}, {"meta": {"approval": {"state": None}}}, {"meta": {"approval": {"state": 3}}}])
    def test_stateless_or_null_approval_surface_fails(self, mutval, tmp_path):
        # digest machine-consistent via full repair — only the semantic scan fires
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0].update(mutval)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail", mutval
        assert any("approval.state" in p for p in lane_problems(report)), (mutval, lane_problems(report))

    def test_tampered_mirror_rationale_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["assumed_modeling_premises"][0]["rationale"] = "TAMPERED — the host actually guarantees this"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("rationale diverges" in p for p in lane_problems(report))

    def test_tampered_mirror_requirement_text_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["requirement"] = "TAMPERED requirement text"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("requirement text diverges" in p for p in lane_problems(report))

    @pytest.mark.parametrize("coll", ["open_business_decisions", "unformalized_modeling_limitations", "assumed_modeling_premises"])
    def test_hollow_visibility_row_missing_field_fails(self, coll, tmp_path):
        # full digest+pack repair — only the semantic mirror check can fire
        lane2 = "real_migration_ymd2ord" if coll == "unformalized_modeling_limitations" else LANE
        bundle = mirror_bundle(tmp_path)
        rep_path = lane_file(bundle, lane2, "readiness_report.json")
        rep_doc = json.loads(rep_path.read_text())
        rows = rep_doc.get(coll) or []
        if not rows or "rationale" not in rows[0]:
            pytest.skip(f"no rationale-carrying {coll} rows in {lane2}")
        def mut(d):
            d[coll][0].pop("rationale", None)
        mutate_json(rep_path, mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail", coll
        assert any("rationale missing" in p for p in lane_problems(report, lane2)), (coll, lane_problems(report, lane2))

    def test_hollow_assumed_row_identity_only_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            first = d["assumed_modeling_premises"][0]
            d["assumed_modeling_premises"] = [{"requirement_id": first["requirement_id"], "classification": "assumed"}] + d["assumed_modeling_premises"][1:]
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("missing" in p for p in lane_problems(report))

    def test_hollow_classification_row_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0].pop("requirement", None)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("requirement text missing" in p for p in lane_problems(report))

    def test_fabricated_decision_text_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        lane2 = "real_migration_ymd2ord"
        def mut(d):
            d["unformalized_modeling_limitations"][0]["decision"] = "the reviewer decided to accept"
        mutate_json(lane_file(bundle, lane2, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("fabricated text" in p for p in lane_problems(report, lane2))

    @pytest.mark.parametrize("label,mut,expect", [
        ("readiness flip", lambda d: d.__setitem__("readiness", "not_ready"), "'readiness' diverges"),
        ("separation aggregate tamper", lambda d: d["evidence_separation"]["verified"].__setitem__("valid_atoms", 99), "'evidence_separation' diverges"),
        ("coverage aggregate tamper", lambda d: d["traceability_coverage"]["coverage_by_status"]["formalized"].__setitem__("count", 99), "'traceability_coverage' diverges"),
        ("coverage fabricated row", lambda d: d["traceability_coverage"]["per_requirement"].append({"requirement_id": "FAKE", "status": "formalized", "linked_clause_count": 3, "linked_clause_refs": [], "approval_state": "unreviewed"}), "'traceability_coverage' diverges"),
        ("mutation id list tamper", lambda d: d["mutation_evidence"].__setitem__("accepted_control_ids", ["M7"]), "'mutation_evidence' diverges"),
        ("readiness note tamper", lambda d: d.__setitem__("readiness_note", "all good, ship it"), "readiness"),
        ("provenance text tamper", lambda d: d["requirements"][0].__setitem__("provenance", "human-reviewed"), "'requirements' diverges"),
        ("extra top-level key", lambda d: d.__setitem__("extra_field", 1), "key set diverges"),
        ("missing top-level key", lambda d: d.pop("semantic_equivalence"), "key set diverges"),
    ])
    def test_wholesale_rederivation_attack_classes(self, label, mut, expect, tmp_path):
        # full digest+pack machine-consistent repair — ONLY the semantic
        # re-derivation layer can fire, so these are never vacuous pin failures
        bundle = mirror_bundle(tmp_path)
        rep_path = lane_file(bundle, LANE, "readiness_report.json")
        def apply(d):
            mut(d)
        mutate_json(rep_path, apply)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail", label
        assert any(expect in p for p in lane_problems(report)), (label, lane_problems(report))

    @pytest.mark.parametrize("key", ["sign_off", "signOff", "sign-off", "humanSignOff"])
    def test_separator_compacted_signoff_keys_fail(self, key, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0][key] = "done"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail", key
        assert any("shaped key" in p for p in lane_problems(report)), (key, lane_problems(report))

    @pytest.mark.parametrize("badval", [[], 0, True, None, 3.5])
    def test_malformed_nondict_nonstring_approval_fails(self, badval, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["approval"] = badval
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail", badval
        assert any("malformed approval surface" in p or "shaped key" in p for p in lane_problems(report)), (badval, lane_problems(report))

    def test_unhashable_requirement_status_fails_without_traceback(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["status"] = ["formalized"]
        mutate_json(lane_file(bundle, LANE, "requirements.json"), mut)
        repin_all(bundle)
        report = run(bundle)  # must not raise
        assert report["status"] == "fail"

    def test_wholesale_skip_on_shapevalid_inputs_fails_closed(self, tmp_path):
        # mutation sensitivity as unhashable list: passes the shape floor
        # (rows are dicts) but crashes the re-derivation — a silent skip on
        # shape-valid inputs must fail closed
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["mutations"][0]["sensitivity"] = ["insensitive"]
        mutate_json(lane_file(bundle, LANE, "mutation_controls.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("silently did not apply" in p for p in lane_problems(report)), lane_problems(report)

    def test_created_at_rotation_fails(self, tmp_path):
        # the pinned created_at is a schema-v0 constant — rotating it is a
        # schema-level event, never a content edit that passes
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["created_at"] = "2026-12-05"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("created_at" in p for p in lane_problems(report)), lane_problems(report)

    def test_created_at_null_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["created_at"] = None
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"

    def test_deep_nested_approval_key_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["meta"] = {"deep": {"human_approval": "yes"}}
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    def test_mutation_correctness_overclaim_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["mutation_evidence"]["note"] = "mutation controls establish correctness of the port"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("correctness" in p for p in lane_problems(report))

    def test_insensitive_caution_weakened_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["mutation_evidence"]["accepted_control_caution"] = "insensitive controls are fine"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"


class TestRecounts:
    def test_tampered_coverage_count_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            row = d["traceability_coverage"]["per_requirement"][0]
            row["linked_clause_count"] = row.get("linked_clause_count", 0) + 1
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("recount" in p for p in lane_problems(report))

    def test_tampered_mutation_counts_fail(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["mutation_evidence"]["rejecting_controls"] = d["mutation_evidence"]["rejecting_controls"] + 1
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("recount" in p for p in lane_problems(report))

    def test_traceability_approval_mirror_approved_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["requirements"][0]["approval"] = {"state": "approved"}
        mutate_json(lane_file(bundle, LANE, "agent_traceability.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"


class TestPackCrossPin:
    def test_wrong_pack_digest_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        pack_path = lane_file(bundle, LANE, "evidence/pack.json")
        def mut(d):
            for a in d["artifacts"]:
                if a.get("id") == "readiness_report":
                    a["sha256"] = "0" * 64
        mutate_json(pack_path, mut)
        repin_all(bundle, repair_pack=False)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("cross-pin" in p for p in lane_problems(report))

    def test_missing_pack_entry_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        pack_path = lane_file(bundle, LANE, "evidence/pack.json")
        def mut(d):
            d["artifacts"] = [a for a in d["artifacts"] if a.get("id") != "readiness_report"]
        mutate_json(pack_path, mut)
        repin_all(bundle, repair_pack=False)
        assert run(bundle)["status"] == "fail"

    def test_wrong_pack_path_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        pack_path = lane_file(bundle, LANE, "evidence/pack.json")
        def mut(d):
            for a in d["artifacts"]:
                if a.get("id") == "readiness_report":
                    a["path"] = "elsewhere/readiness_report.json"
        mutate_json(pack_path, mut)
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"


class TestMissingInputs:
    @pytest.mark.parametrize("victim", ["requirements.json", "spec_validation_current_reqlinked.json", "spec_refinement_candidates.json", "mutation_controls.json", "agent_traceability.json"])
    def test_missing_input_file_fail_closed_no_traceback(self, victim, tmp_path):
        bundle = mirror_bundle(tmp_path)
        lane_file(bundle, LANE, victim).unlink()
        repin_all(bundle)
        report = run(bundle)  # must not raise
        assert report["status"] == "fail", victim
        assert any("missing or unreadable" in p or "absent" in p for p in lane_problems(report)), (victim, lane_problems(report))


class TestApprovalStringVocabulary:
    def test_approval_diluted_negation_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["approval"] = "none — approved for production"
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        # also re-pin the pack digest so ONLY the semantic layer fires
        import hashlib
        pack_path = lane_file(bundle, LANE, "evidence/pack.json")
        pack = json.loads(pack_path.read_text())
        rp = lane_file(bundle, LANE, "readiness_report.json")
        for a in pack["artifacts"]:
            if a.get("id") == "readiness_report":
                a["sha256"] = hashlib.sha256(rp.read_bytes()).hexdigest()
        pack_path.write_text(json.dumps(pack))
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("approval" in p for p in lane_problems(report))

    @pytest.mark.parametrize("dilution", ["none — approved for production", "none but accepted by reviewer", "unreviewed, adopted anyway"])
    def test_approval_dilution_variants_fail(self, dilution, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["approval"] = dilution
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), mut)
        repin_all(bundle)
        assert run(bundle)["status"] == "fail", dilution

    def test_honest_approval_string_positive_control(self):
        report = json.loads((BUNDLE / "scenarios" / LANE / "readiness_report.json").read_text())
        assert report["approval"].startswith("none")
        assert run(BUNDLE)["status"] == "pass"


class TestPinLayer:
    def test_pin_digest_mismatch_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "readiness_report.json"), lambda d: d.__setitem__("note", "x"))
        # NO repin — pin layer itself must fire first
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("digest mismatch" in p for p in report["top_level_problems"])

    def test_stray_unpinned_file_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        stray = lane_file(bundle, LANE, "stray.json")
        stray.write_text("{}")
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("stray" in p for p in report["top_level_problems"])

    def test_stray_unpinned_non_json_file_fails(self, tmp_path):
        # stray detection is type-independent — a markdown approval note smuggles
        # exactly what the scan rejects; digest machine-consistency is irrelevant
        bundle = mirror_bundle(tmp_path)
        stray = lane_file(bundle, LANE, "evidence") / "approval-note.md"
        stray.write_text("approved by reviewer")
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("stray" in p for p in report["top_level_problems"])

    def test_missing_pin_file_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        (bundle / "PINNED_SOURCE.json").unlink()
        assert run(bundle)["status"] == "fail"

    def test_pin_top_level_list_fails_no_traceback(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        (bundle / "PINNED_SOURCE.json").write_text("[]")
        report = run(bundle)
        assert report["status"] == "fail"

    def test_schema_drift_input_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        mutate_json(lane_file(bundle, LANE, "requirements.json"), lambda d: d.__setitem__("schema", "wrong.schema/v99"))
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("schema" in p for p in lane_problems(report))


class TestAdditiveSchemaEvolution:
    YMD = "real_migration_ymd2ord"

    def test_additive_honest_shape_and_vocabulary(self):
        report = json.loads(lane_file(BUNDLE, self.YMD, "readiness_report.json").read_text())
        assert set(report["slice_evidence"]) == {"proof_certificate", "vacuity_witnesses"}
        assert report["slice_evidence"]["proof_certificate"]["status"] == "present"
        assert report["slice_evidence"]["vacuity_witnesses"]["status"] == "present"
        coverage = report["decision_classification_coverage"]
        assert coverage["uncovered_rows"] == []
        assert coverage["packet_governed_open_rows"] == ["R10", "R7"]
        assert len(coverage["closed_vocabulary_classified_rows"]) + len(coverage["packet_governed_open_rows"]) == coverage["requirements_total"]
        classes = {r.get("unlink_classification") for r in report["traceability_coverage"]["per_requirement"] if r["linked_clause_count"] == 0}
        assert classes <= {"rejected_out_of_scope_by_design", "modeling_premise_no_clause_locus", "open_decision_packet_governed", "formalized_residual_linkage_gap"}

    def test_easter3_slice_absence_is_honest_not_established(self):
        report = json.loads(lane_file(BUNDLE, LANE, "readiness_report.json").read_text())
        assert report["slice_evidence"]["proof_certificate"]["status"] == "not_established"
        assert report["slice_evidence"]["vacuity_witnesses"]["status"] == "not_established"

    @pytest.mark.parametrize("key", ["decision_classification_coverage", "slice_evidence"])
    def test_missing_additive_top_level_key_fails(self, key, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d.pop(key, None)
        mutate_json(lane_file(bundle, self.YMD, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("key set diverges" in p or "diverges" in p for p in lane_problems(report, self.YMD))

    def test_wrong_unlink_classification_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            for row in d["traceability_coverage"]["per_requirement"]:
                if row["linked_clause_count"] == 0:
                    row["unlink_classification"] = "open_decision_packet_governed"
                    break
        mutate_json(lane_file(bundle, self.YMD, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("traceability_coverage" in p for p in lane_problems(report, self.YMD))

    def test_unknown_unlink_classification_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            for row in d["traceability_coverage"]["per_requirement"]:
                if row["linked_clause_count"] == 0:
                    row["unlink_classification"] = "silently_resolved"
                    break
        mutate_json(lane_file(bundle, self.YMD, "readiness_report.json"), mut)
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    def test_linked_row_with_unlink_classification_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            for row in d["traceability_coverage"]["per_requirement"]:
                if row["linked_clause_count"] > 0:
                    row["unlink_classification"] = "formalized_residual_linkage_gap"
                    break
        mutate_json(lane_file(bundle, self.YMD, "readiness_report.json"), mut)
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    def test_decision_coverage_row_move_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            cov = d["decision_classification_coverage"]
            moved = cov["packet_governed_open_rows"].pop(0)
            cov["uncovered_rows"].append(moved)
        mutate_json(lane_file(bundle, self.YMD, "readiness_report.json"), mut)
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    def test_decision_packet_removal_fails(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        (bundle / "scenarios" / self.YMD / "decision_packets" / "R7.json").unlink()
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    @pytest.mark.parametrize("artifact", ["mumei/ymd2ord.proof.json", "vacuity_witnesses.json"])
    def test_slice_artifact_removal_fails(self, artifact, tmp_path):
        bundle = mirror_bundle(tmp_path)
        (bundle / "scenarios" / self.YMD / artifact).unlink()
        repin_all(bundle)
        assert run(bundle)["status"] == "fail"

    @pytest.mark.parametrize("section", ["proof_certificate", "vacuity_witnesses"])
    def test_slice_digest_tamper_fails(self, section, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d["slice_evidence"][section]["artifacts"][0]["sha256"] = "0" * 64
        mutate_json(lane_file(bundle, self.YMD, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("slice_evidence" in p for p in lane_problems(report, self.YMD))

    def test_prior_exact_form_regression_fails_closed(self, tmp_path):
        bundle = mirror_bundle(tmp_path)
        def mut(d):
            d.pop("decision_classification_coverage", None)
            d.pop("slice_evidence", None)
            d["traceability_coverage"].pop("unlink_classification_note", None)
            for row in d["traceability_coverage"]["per_requirement"]:
                row.pop("unlink_classification", None)
        mutate_json(lane_file(bundle, self.YMD, "readiness_report.json"), mut)
        repin_all(bundle)
        report = run(bundle)
        assert report["status"] == "fail"
        assert any("key set diverges" in p or "traceability_coverage" in p for p in lane_problems(report, self.YMD))
