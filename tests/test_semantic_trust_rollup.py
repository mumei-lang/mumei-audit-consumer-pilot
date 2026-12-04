"""Tests for the unified semantic trust rollup (consumer-pilot#102)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_semantic_trust_rollup as rollup_mod
import pytest

EDGE_DIGEST = {"name": "report_input_pin:requirements_artifact", "layer": "digest", "edge_class": "content_identity", "established": True}
EDGE_SEMANTIC_PD = {"name": "readiness_verdict", "layer": "semantic", "edge_class": "producer_declared", "present": True}
EDGE_SEMANTIC_AC = {"name": "cross_lane_traceability", "layer": "semantic", "edge_class": "assumed_correspondence", "present": True}
GAP = {"name": "machine_tv", "edge_class": "semantic_equality", "disposition": "fail_closed"}


def _migration_report(edges=None, gaps=None, status="verified", schema=rollup_mod.LANE_EXPORT_SCHEMA):
    edges = edges if edges is not None else [copy.deepcopy(EDGE_DIGEST), copy.deepcopy(EDGE_SEMANTIC_PD)]
    gaps = gaps if gaps is not None else [copy.deepcopy(GAP)]
    return {
        "lanes": {
            "real_migration_easter3": {
                "status": status,
                "semantic": {
                    "schema": schema,
                    "edges": edges,
                    "edges_not_established": gaps,
                    "by_class": {},
                    "present_but_not_independent": [],
                },
            }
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
