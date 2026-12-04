"""Tests for the unified semantic trust rollup (consumer-pilot#102)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_semantic_trust_rollup as rollup_mod
import semantic_export as sx
import pytest

EDGE_DIGEST = {"name": "report_input_pin:requirements_artifact", "layer": "digest", "edge_class": "content_identity", "established": True}
EDGE_SEMANTIC_PD = {"name": "readiness_verdict", "layer": "semantic", "edge_class": "producer_declared", "present": True}
EDGE_SEMANTIC_AC = {"name": "cross_lane_traceability", "layer": "semantic", "edge_class": "assumed_correspondence", "present": True}
GAP = {"name": "machine_tv", "edge_class": "semantic_equality", "disposition": "fail_closed"}


def _migration_report(edges=None, gaps=None, status="verified", schema=rollup_mod.LANE_EXPORT_SCHEMA):
    edges = edges if edges is not None else [copy.deepcopy(EDGE_DIGEST), copy.deepcopy(EDGE_SEMANTIC_PD)]
    gaps = gaps if gaps is not None else [copy.deepcopy(GAP)]
    def row():
        return {
            "status": status,
            "semantic": {
                "schema": schema,
                "edges": copy.deepcopy(edges),
                "edges_not_established": copy.deepcopy(gaps),
                "by_class": {},
                "present_but_not_independent": [],
            },
        }
    return {
        "lanes": {
            "real_migration_easter3": row(),
            "real_migration_payment_ledger": row(),
            "real_migration_ymd2ord": row(),
        }
    }


def _unified_report(lanes=None):
    default = [
        {"lane_id": "decision-packets", "outcome": "verified"},
        {"lane_id": "multi-round-measurement", "outcome": "verified"},
    ]
    return {"lanes": lanes if lanes is not None else default}


def fake_runner(migration=None, unified=None, fail_migration=False):
    def run(script, *args):
        if fail_migration and "migration_trust" in str(script):
            return None, "lane execution failed — fail closed: test"
        if "migration_trust" in str(script):
            return migration if migration is not None else _migration_report(), ""
        return unified if unified is not None else _unified_report(), ""
    return run


def build(**kwargs):
    return rollup_mod.build_rollup(lane_runner=fake_runner(**kwargs))


class TestPositiveControls:
    def test_honest_lane_classified(self):
        r = build()
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["semantic_coverage"] == "established"
        assert lane["per_class"]["content_identity"]["established"] == 1
        assert lane["independently_rederived"]["content_identity"] == 1
        assert r["problems"] == []

    def test_producer_declared_stays_declared(self):
        r = build()
        lane = r["lanes"]["real_migration_easter3"]
        assert "readiness_verdict" in lane["producer_declared_present"]
        # never counted as independent even though digest identity holds
        assert lane["independently_rederived"]["content_identity"] == 1

    def test_assumed_correspondence_visible(self):
        edges = [copy.deepcopy(EDGE_DIGEST), copy.deepcopy(EDGE_SEMANTIC_AC)]
        r = build(migration=_migration_report(edges=edges))
        assert "cross_lane_traceability" in r["lanes"]["real_migration_easter3"]["assumed_correspondence_present"]

    def test_gaps_enumerable(self):
        r = build()
        assert "machine_tv" in r["lanes"]["real_migration_easter3"]["not_established_edges"]

    def test_unified_lanes_enumerated_not_established(self):
        r = build()
        lane = r["lanes"]["lane:decision-packets"]
        assert lane["semantic_coverage"] == "not_established"
        assert lane["lane_outcome"] == "verified"
        assert "lane:decision-packets" in r["uncovered_lanes"]

    def test_no_single_score_no_approval_vocabulary(self):
        r = build()
        # no verdict-ish aggregate anywhere in the structure
        assert "overall" not in r
        assert "verdict" not in r
        assert "score" not in r

        def walk(obj, path=""):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    lowered = str(key).lower()
                    for banned in ("approval", "approved", "adequacy", "correctness", "score"):
                        assert banned not in lowered, f"approval vocabulary as key at {path}/{key}"
                    walk(value, f"{path}/{key}")
            elif isinstance(obj, list):
                for index, item in enumerate(obj):
                    walk(item, f"{path}[{index}]")
            elif isinstance(obj, str):
                # negation boundary prose may mention the words; verdict-like
                # values never take them
                assert obj.lower() not in {"approved", "correct", "adequate", "approval"}, obj

        walk(r)


class TestFailClosed:
    def test_verified_lane_without_semantic_export(self):
        report = _migration_report()
        del report["lanes"]["real_migration_easter3"]["semantic"]
        r = build(migration=report)
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["semantic_coverage"] == "not_established"
        assert any("no edge-level semantic export" in p for p in r["problems"])

    def test_missing_lane_report_fails(self):
        r = build(fail_migration=True)
        assert r["problems"]

    def test_unknown_edge_class_fails_closed(self):
        edges = [dict(EDGE_DIGEST, edge_class="llm_verified")]
        r = build(migration=_migration_report(edges=edges))
        assert any("outside the pinned semantic vocabulary" in p for p in r["problems"])

    def test_digest_edge_with_semantic_class_rejected(self):
        # byte identity must never carry a semantic class
        edges = [dict(EDGE_DIGEST, edge_class="producer_declared")]
        r = build(migration=_migration_report(edges=edges))
        assert any("never upgrades" in p for p in r["problems"])

    def test_export_schema_drift(self):
        r = build(migration=_migration_report(schema="mumei-audit-consumer-pilot.lane-semantic-export/v9"))
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["semantic_coverage"] == "not_established"
        assert r["problems"]

    def test_malformed_edges_fail(self):
        report = _migration_report()
        report["lanes"]["real_migration_easter3"]["semantic"]["edges"] = "not a list"
        r = build(migration=report)
        assert any("malformed" in p for p in r["problems"])

    def test_unknown_gap_class_fails(self):
        gaps = [{"name": "evil", "edge_class": "verified_correctness", "disposition": "fail_closed"}]
        r = build(migration=_migration_report(gaps=gaps))
        assert any("outside vocabulary" in p for p in r["problems"])

    def test_failed_digest_edge_counted_not_hidden(self):
        edges = [dict(EDGE_DIGEST, established=False)]
        r = build(migration=_migration_report(edges=edges))
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["per_class"]["content_identity"]["failed"] == 1
        assert lane["independently_rederived"]["content_identity"] == 0

    def test_lane_outcome_failure_visible_not_semantic(self):
        r = build(migration=_migration_report(status="failed"))
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["lane_outcome"] == "failed"
        # outcome failure never downgrades honest edge bookkeeping into silence
        assert lane["semantic_coverage"] == "established"


class TestTerminalStateHonesty:
    def test_taxonomy_invalid_lane_never_keeps_established(self):
        edges = [dict(EDGE_DIGEST, edge_class="semantic_equality")]
        r = build(migration=_migration_report(edges=edges))
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["semantic_coverage"] == "invalid"
        assert lane["semantic_coverage"] != "established"
        assert lane["lane_validation_problems"]

    def test_unknown_class_lane_invalid(self):
        edges = [dict(EDGE_DIGEST, edge_class="llm_verified")]
        r = build(migration=_migration_report(edges=edges))
        assert r["lanes"]["real_migration_easter3"]["semantic_coverage"] == "invalid"

    def test_gap_vocabulary_drift_lane_invalid(self):
        gaps = [{"name": "evil", "edge_class": "x", "disposition": "fail_closed"}]
        r = build(migration=_migration_report(gaps=gaps))
        assert r["lanes"]["real_migration_easter3"]["semantic_coverage"] == "invalid"

    def test_empty_edges_export_not_established(self):
        r = build(migration=_migration_report(edges=[]))
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["semantic_coverage"] == "not_established"
        assert any("no edges" in p for p in r["problems"])

    def test_invalid_lane_is_uncovered(self):
        edges = [dict(EDGE_DIGEST, edge_class="semantic_equality")]
        r = build(migration=_migration_report(edges=edges))
        assert "real_migration_easter3" in r["uncovered_lanes"]

    def test_invalid_lane_detail_preserved(self):
        edges = [dict(EDGE_DIGEST, edge_class="semantic_equality"), copy.deepcopy(EDGE_DIGEST)]
        r = build(migration=_migration_report(edges=edges))
        lane = r["lanes"]["real_migration_easter3"]
        # detail is not lost when coverage degrades
        assert lane["per_class"]["content_identity"]["established"] == 1
        assert lane["lane_validation_problems"]


class TestLayerShapeStrictness:
    """Layer/class confusion in either direction degrades the lane to
    invalid — never an established terminal state on mixed key shapes."""

    def _coverage(self, edge):
        r = build(migration=_migration_report(edges=[edge]))
        return r["lanes"]["real_migration_easter3"]["semantic_coverage"]

    def test_semantic_layer_content_identity_class_invalid(self):
        assert self._coverage(dict(EDGE_SEMANTIC_PD, edge_class="content_identity")) == "invalid"

    def test_semantic_edge_established_key_invalid(self):
        assert self._coverage(dict(EDGE_SEMANTIC_PD, established=True)) == "invalid"

    def test_semantic_edge_missing_present_invalid(self):
        edge = {k: v for k, v in EDGE_SEMANTIC_PD.items() if k != "present"}
        assert self._coverage(edge) == "invalid"

    def test_digest_edge_present_key_invalid(self):
        assert self._coverage(dict(EDGE_DIGEST, present=True)) == "invalid"

    def test_digest_edge_missing_established_invalid(self):
        edge = {k: v for k, v in EDGE_DIGEST.items() if k != "established"}
        assert self._coverage(edge) == "invalid"

    def test_unknown_layer_invalid(self):
        assert self._coverage(dict(EDGE_DIGEST, layer="proof")) == "invalid"

    def test_honest_mixed_edges_stay_established(self):
        edges = [copy.deepcopy(EDGE_DIGEST), copy.deepcopy(EDGE_SEMANTIC_PD)]
        r = build(migration=_migration_report(edges=edges))
        lane = r["lanes"]["real_migration_easter3"]
        assert lane["semantic_coverage"] == "established"
        assert lane["producer_declared_present"]


class TestVisibleDenominators:
    def test_per_class_covers_full_vocabulary(self):
        r = build()
        lane = r["lanes"]["real_migration_easter3"]
        assert set(lane["per_class"]) == set(rollup_mod.SEMANTIC_VOCABULARY)
        # zero-count classes explicit — absence never collapses
        assert lane["per_class"]["translation_validation"]["established"] == 0

    def test_producer_declared_not_in_independent_counts(self):
        edges = [copy.deepcopy(EDGE_SEMANTIC_PD)]
        r = build(migration=_migration_report(edges=edges))
        lane = r["lanes"]["real_migration_easter3"]
        assert sum(lane["independently_rederived"].values()) == 0
        assert lane["per_class"]["producer_declared"]["present"] == 1


class TestMainCli:
    def test_cli_writes_report_atomically(self, tmp_path):
        out = tmp_path / "rollup.json"
        original = rollup_mod._run_lane
        rollup_mod._run_lane = fake_runner()
        try:
            sys.argv = ["build_semantic_trust_rollup.py", "--report", str(out)]
            rc = rollup_mod.main()
        finally:
            rollup_mod._run_lane = original
        assert rc == 0
        data = json.loads(out.read_text())
        assert data["schema"] == rollup_mod.ROLLUP_SCHEMA

    def test_cli_exit_one_on_problems(self, tmp_path, capsys):
        original = rollup_mod._run_lane
        rollup_mod._run_lane = fake_runner(fail_migration=True)
        try:
            sys.argv = ["build_semantic_trust_rollup.py", "--report", str(tmp_path / "r.json")]
            assert rollup_mod.main() == 1
        finally:
            rollup_mod._run_lane = original


class TestAggregateComposition:
    """consumer-pilot#104: the migration-trust-report aggregate lane composes
    coverage from its child rows — never spuriously uncovered, never inflated."""

    def _build(self, unified_lanes):
        unified = {"lanes": unified_lanes}
        return build(unified=unified)

    def test_aggregate_established_when_children_established(self):
        r = self._build([{"lane_id": "migration-trust-report", "outcome": "verified"}])
        agg = r["lanes"]["lane:migration-trust-report"]
        assert agg["semantic_coverage"] == "established"
        assert "composed-of-child-rows" in agg["composition"]
        assert all(v == "established" for v in agg["child_coverage"].values())

    def test_aggregate_no_independent_counts(self):
        r = self._build([{"lane_id": "migration-trust-report", "outcome": "verified"}])
        agg = r["lanes"]["lane:migration-trust-report"]
        # edges stay with the child rows — never double-counted at aggregate
        assert agg["independently_rederived"] == {}
        assert agg["per_class"] == {}

    def test_aggregate_invalid_when_child_invalid(self):
        edges = [dict(EDGE_DIGEST, edge_class="semantic_equality")]
        unified = {"lanes": [{"lane_id": "migration-trust-report", "outcome": "verified"}]}
        r = build(migration=_migration_report(edges=edges), unified=unified)
        agg = r["lanes"]["lane:migration-trust-report"]
        assert agg["semantic_coverage"] == "invalid"


class TestLaneExportClassification:
    """lane-level semantic exports pass through the same strict validation."""

    def _export_lane(self, edges, gaps=None):
        export = sx.make_export(edges, gaps or [])
        unified = {"lanes": [{"lane_id": "migration-readiness", "outcome": "verified", "semantic": export}]}
        return build(unified=unified)

    def test_lane_with_export_classified(self):
        edges = [sx.digest_edge("pin", True), sx.semantic_edge("scan", "finite_observation", True)]
        r = self._export_lane(edges)
        lane = r["lanes"]["lane:migration-readiness"]
        assert lane["semantic_coverage"] == "established"
        assert lane["independently_rederived"]["content_identity"] == 1

    def test_lane_export_fake_class_invalid(self):
        edges = [sx.digest_edge("pin", True, edge_class="content_identity"),
                 {"name": "evil", "layer": "digest", "edge_class": "semantic_equality", "established": True}]
        r = self._export_lane(edges)
        assert r["lanes"]["lane:migration-readiness"]["semantic_coverage"] == "invalid"

    def test_lane_export_layer_reversal_invalid(self):
        edges = [{"name": "evil", "layer": "semantic", "edge_class": "content_identity", "present": True}]
        r = self._export_lane(edges)
        assert r["lanes"]["lane:migration-readiness"]["semantic_coverage"] == "invalid"

    def test_lane_without_export_stays_uncovered(self):
        unified = {"lanes": [{"lane_id": "ymd2ord-pack", "outcome": "verified"}]}
        r = build(unified=unified)
        lane = r["lanes"]["lane:ymd2ord-pack"]
        assert lane["semantic_coverage"] == "not_established"
        assert "lane:ymd2ord-pack" in r["uncovered_lanes"]

    def test_empty_export_lane_not_established(self):
        r = self._export_lane([])
        lane = r["lanes"]["lane:migration-readiness"]
        assert lane["semantic_coverage"] == "not_established"


class TestExportHelpers:
    def test_merge_row_exports_namespaces(self):
        e1 = sx.make_export([sx.digest_edge("pin", True)], [])
        merged = sx.merge_row_exports({"rowA": e1, "rowB": e1})
        names = [e["name"] for e in merged["edges"]]
        assert names == ["rowA:pin", "rowB:pin"]

    def test_merge_missing_row_export_presence_floor(self):
        merged = sx.merge_row_exports({"rowA": None})
        assert merged["edges"] == []
        # never silent: the missing row surfaces as an explicit gap
        names = [g["name"] for g in merged["edges_not_established"]]
        assert names == ["rowA:semantic_export"]
        assert merged["edges_not_established"][0]["edge_class"] == "not_established"

    def test_merge_malformed_row_export_presence_floor(self):
        good = sx.make_export([sx.digest_edge("pin", True)], [])
        merged = sx.merge_row_exports({"rowA": good, "rowB": {"schema": "evil"}})
        assert any(g["name"] == "rowB:semantic_export" for g in merged["edges_not_established"])
        # good rows still contribute their edges
        assert [e["name"] for e in merged["edges"]] == ["rowA:pin"]

    def test_merge_edges_missing_shape_floor(self):
        bad = {"schema": sx.EXPORT_SCHEMA}  # schema-valid but edges absent
        merged = sx.merge_row_exports({"rowA": bad})
        assert merged["edges"] == []
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_edges_not_list_no_crash(self):
        bad = {"schema": sx.EXPORT_SCHEMA, "edges": "evil", "edges_not_established": []}
        merged = sx.merge_row_exports({"rowA": bad})  # must never raise
        assert merged["edges"] == []
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_gaps_not_list_no_crash(self):
        bad = {"schema": sx.EXPORT_SCHEMA, "edges": [], "edges_not_established": 42}
        merged = sx.merge_row_exports({"rowA": bad})  # must never raise
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_nondict_members_floor_whole_row(self):
        bad = {"schema": sx.EXPORT_SCHEMA, "edges": [42, "x", None], "edges_not_established": []}
        merged = sx.merge_row_exports({"rowA": bad})
        assert merged["edges"] == []  # nothing silently kept, nothing dropped-and-counted
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_missing_name_member_never_fused(self):
        bad = {"schema": sx.EXPORT_SCHEMA,
               "edges": [{"layer": "digest", "edge_class": "content_identity", "established": True}],
               "edges_not_established": []}
        merged = sx.merge_row_exports({"rowB": bad})
        names = [e["name"] for e in merged["edges"]]
        assert "rowB:None" not in names and names == []
        assert any(g["name"] == "rowB:semantic_export" for g in merged["edges_not_established"])

    def test_merge_nonstring_name_member_floor(self):
        bad = {"schema": sx.EXPORT_SCHEMA,
               "edges": [{"name": 7, "layer": "digest", "edge_class": "content_identity", "established": True}],
               "edges_not_established": []}
        merged = sx.merge_row_exports({"rowB": bad})
        assert merged["edges"] == []
        assert any(g["name"] == "rowB:semantic_export" for g in merged["edges_not_established"])

    def test_merge_malformed_gap_member_floor(self):
        good_edge = sx.digest_edge("pin", True)
        bad = {"schema": sx.EXPORT_SCHEMA, "edges": [dict(good_edge)], "edges_not_established": [{}]}
        merged = sx.merge_row_exports({"rowA": bad})
        # the malformed gap member poisons the whole row — even its valid edges are not kept
        assert merged["edges"] == []
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_colon_in_member_name_rejected(self):
        bad = sx.make_export([sx.digest_edge("evil:pin", True)], [])
        merged = sx.merge_row_exports({"rowA": bad})
        assert merged["edges"] == []
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_colon_in_gap_name_rejected(self):
        bad = sx.make_export([], [sx.gap("evil:gap", "unsupported")])
        merged = sx.merge_row_exports({"rowA": bad})
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_colon_in_row_key_rejected(self):
        good = sx.make_export([sx.digest_edge("pin", True)], [])
        merged = sx.merge_row_exports({"evil:row": good})
        assert merged["edges"] == []
        names = [g["name"] for g in merged["edges_not_established"]]
        assert "evil:row:semantic_export" in names

    def test_merge_edge_gap_name_collision_rejected(self):
        bad = sx.make_export([sx.digest_edge("pin", True)], [sx.gap("pin", "unsupported")])
        merged = sx.merge_row_exports({"rowA": bad})
        assert merged["edges"] == []
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_duplicate_member_names_rejected(self):
        bad = sx.make_export([sx.digest_edge("pin", True), sx.digest_edge("pin", False)], [])
        merged = sx.merge_row_exports({"rowA": bad})
        assert merged["edges"] == []  # no double counting, no shadowing
        assert any(g["name"] == "rowA:semantic_export" for g in merged["edges_not_established"])

    def test_merge_valid_row_unaffected_by_malformed_sibling(self):
        good = sx.make_export([sx.digest_edge("pin", True)], [])
        bad = {"schema": sx.EXPORT_SCHEMA, "edges": None, "edges_not_established": []}
        merged = sx.merge_row_exports({"rowA": good, "rowB": bad})
        assert [e["name"] for e in merged["edges"]] == ["rowA:pin"]
        assert any(g["name"] == "rowB:semantic_export" for g in merged["edges_not_established"])

    def test_merge_missing_row_gap_visible_in_rollup(self):
        export = sx.merge_row_exports({"rowA": None})
        unified = {"lanes": [{"lane_id": "migration-readiness", "outcome": "verified", "semantic": export}]}
        r = build(unified=unified)
        lane = r["lanes"]["lane:migration-readiness"]
        assert "rowA:semantic_export" in lane["not_established_edges"]

    def test_gaps_from_never_established_classes(self):
        gaps = sx.gaps_from_never_established(["approval", "semantic_equivalence", "unknown_future_item"])
        by_name = {g["name"]: g["edge_class"] for g in gaps}
        assert by_name["approval"] == "unsupported"
        assert by_name["semantic_equivalence"] == "semantic_equality"
        # unknown entries degrade to unsupported, never dropped
        assert by_name["unknown_future_item"] == "unsupported"

    def test_export_shape_discipline(self):
        d = sx.digest_edge("x", True)
        s = sx.semantic_edge("y", "producer_declared", True)
        assert "present" not in d and "established" in d
        assert "established" not in s and "present" in s


class TestPackLaneExports:
    """consumer-pilot#106: pack/decision-edge lanes export only what their
    checks genuinely recompute — never inflated."""

    def test_export_from_checks_digest_identity_only(self):
        checks = [
            {"name": "content_identity", "edge_class": "content_identity", "status": "established"},
            {"name": "host_observations", "edge_class": "finite_observation", "status": "established"},
        ]
        export = sx.export_from_checks(checks, [])
        layers = {e["name"]: e["layer"] for e in export["edges"]}
        assert layers["content_identity"] == "digest"
        assert layers["host_observations"] == "semantic"
        assert "established" not in export["edges"][1]  # semantic layer never carries truth

    def test_export_from_checks_failed_check_not_established(self):
        checks = [{"name": "content_identity", "edge_class": "content_identity", "status": "failed"}]
        export = sx.export_from_checks(checks, [])
        assert export["edges"][0]["established"] is False

    def test_export_from_checks_never_invents_classes(self):
        checks = [{"name": "evil", "edge_class": "verified_correctness", "status": "established"}]
        export = sx.export_from_checks(checks, [])
        assert export["edges"] == []  # unknown class never enters the export

    def test_export_from_checks_colon_name_dropped(self):
        checks = [{"name": "evil:name", "edge_class": "content_identity", "status": "established"}]
        assert sx.export_from_checks(checks, [])["edges"] == []

    def test_export_from_checks_never_established_gaps(self):
        export = sx.export_from_checks([], ["host_semantic_equivalence", "approval"])
        names = {g["name"] for g in export["edges_not_established"]}
        assert names == {"host_semantic_equivalence", "approval"}

    def test_pack_lane_export_survives_rollup_validation(self):
        export = sx.export_from_checks(
            [{"name": "content_identity", "edge_class": "content_identity", "status": "established"}],
            ["approval"],
        )
        unified = {"lanes": [{"lane_id": "easter3-pack", "outcome": "verified", "semantic": export}]}
        r = build(unified=unified)
        assert r["lanes"]["lane:easter3-pack"]["semantic_coverage"] == "established"

    def test_pack_lane_export_tampered_class_invalid(self):
        export = sx.export_from_checks(
            [{"name": "content_identity", "edge_class": "content_identity", "status": "established"}], [])
        export["edges"][0]["edge_class"] = "semantic_equality"  # laundering attack
        unified = {"lanes": [{"lane_id": "easter3-pack", "outcome": "verified", "semantic": export}]}
        r = build(unified=unified)
        assert r["lanes"]["lane:easter3-pack"]["semantic_coverage"] == "invalid"

    def test_malformed_check_explicit_gap_never_silent(self):
        export = sx.export_from_checks([42, {"no_name": True}], [])
        assert export["edges"] == []
        gap_names = [g["name"] for g in export["edges_not_established"]]
        assert "malformed_check_entry" in gap_names
        assert any(n.startswith("malformed_check:") for n in gap_names)

    def test_unknown_class_check_explicit_gap(self):
        export = sx.export_from_checks(
            [{"name": "evil", "edge_class": "verified_correctness", "status": "established"}], [])
        assert export["edges"] == []
        assert any(g["name"] == "unclassifiable_check:evil" for g in export["edges_not_established"])

    def test_colon_check_name_explicit_gap(self):
        export = sx.export_from_checks(
            [{"name": "evil:name", "edge_class": "content_identity", "status": "established"}], [])
        assert export["edges"] == []
        assert any(g["name"].startswith("malformed_check:") for g in export["edges_not_established"])

    def test_reserved_prefix_check_name_rejected(self):
        # attack: a check literally named malformed_check_entry must never
        # collide with the floor's synthetic gap of the same name
        export = sx.export_from_checks([
            {"name": "malformed_check_entry", "edge_class": "content_identity", "status": "established"},
            42,
        ], [])
        edge_names = [e["name"] for e in export["edges"]]
        gap_names = [g["name"] for g in export["edges_not_established"]]
        assert not set(edge_names) & set(gap_names)
        assert "malformed_check_entry" not in edge_names

    def test_unclassifiable_prefix_check_name_rejected(self):
        export = sx.export_from_checks(
            [{"name": "unclassifiable_check:x", "edge_class": "content_identity", "status": "established"}], [])
        assert export["edges"] == []

    def test_edge_gap_collision_degrades_edge(self):
        export = sx.export_from_checks(
            [{"name": "pin", "edge_class": "verified_correctness", "status": "established"},
             {"name": "pin", "edge_class": "content_identity", "status": "established"}], [])
        names = [e["name"] for e in export["edges"]]
        gaps = [g["name"] for g in export["edges_not_established"]]
        assert not set(names) & set(gaps)

    def test_never_established_collision_edge_not_counted(self):
        export = sx.export_from_checks(
            [{"name": "approval", "edge_class": "content_identity", "status": "established"}], ["approval"])
        names = [e["name"] for e in export["edges"]]
        assert "approval" not in names

    def test_duplicate_edge_names_never_counted(self):
        # attack: two same-named edges must not double-count in the rollup
        export = sx.export_from_checks([
            {"name": "pin", "edge_class": "content_identity", "status": "established"},
            {"name": "pin", "edge_class": "content_identity", "status": "established"},
        ], [])
        assert export["edges"] == []
        assert any(g["name"] == "malformed_check:pin" for g in export["edges_not_established"])

    def test_duplicate_mixed_classes_never_counted(self):
        export = sx.export_from_checks([
            {"name": "pin", "edge_class": "content_identity", "status": "established"},
            {"name": "pin", "edge_class": "finite_observation", "status": "established"},
        ], [])
        assert export["edges"] == []

    def test_unique_edges_unaffected_by_duplicate_floor(self):
        export = sx.export_from_checks([
            {"name": "pin", "edge_class": "content_identity", "status": "established"},
            {"name": "scan", "edge_class": "finite_observation", "status": "established"},
        ], [])
        assert len(export["edges"]) == 2

    def test_never_established_collision_explicit_not_silent(self):
        export = sx.export_from_checks(
            [{"name": "approval", "edge_class": "content_identity", "status": "established"}], ["approval"])
        assert "approval" not in [e["name"] for e in export["edges"]]
        # the collision is explicit — the name surfaces as a malformed gap too
        assert any(g["name"] == "malformed_check:approval" for g in export["edges_not_established"])

    def test_no_dead_malformed_variable(self):
        import inspect
        src = inspect.getsource(sx.export_from_checks)
        assert "malformed = False" not in src

    def test_row_semantics_key_exact(self):
        # regression: a comment once corrupted the key literal — the unified
        # passthrough key must be exactly row_semantics
        import inspect
        import run_consumer_recheck as ucr
        src = inspect.getsource(ucr)
        assert 'result["row_semantics"]' in src
        assert "row_semantics  #" not in src

    def test_measurement_lanes_honestly_uncovered(self):
        unified = {"lanes": [{"lane_id": "multi-round-measurement", "outcome": "verified"}]}
        r = build(unified=unified)
        assert r["lanes"]["lane:multi-round-measurement"]["semantic_coverage"] == "not_established"
        assert "lane:multi-round-measurement" in r["uncovered_lanes"]
