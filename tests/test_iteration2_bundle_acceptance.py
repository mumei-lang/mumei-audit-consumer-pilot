import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import recheck_iteration2_generation_evidence as generation
import recheck_iteration2_v2_evidence as base
import recheck_iteration2_v2_evidence_v1 as measurement

ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_COMBINED_FIXTURE = ROOT / "evidence" / "iteration2-generation-synthetic"
REAL_ACCEPTANCE_ROOT = ROOT / "evidence" / "iteration2-real-bundles"


def real_bundle_dirs():
    if not REAL_ACCEPTANCE_ROOT.exists():
        return []
    return sorted(
        path
        for path in REAL_ACCEPTANCE_ROOT.iterdir()
        if path.is_dir() and (path / "PINNED_SOURCE.json").is_file()
    )


def acceptance_bundles():
    bundles = [pytest.param(SYNTHETIC_COMBINED_FIXTURE, id="synthetic-combined-wiring")]
    bundles.extend(pytest.param(path, id=f"real-{path.name}") for path in real_bundle_dirs())
    return bundles


@pytest.mark.parametrize("bundle", acceptance_bundles())
def test_measurement_lane_rechecks_acceptance_bundle(bundle):
    result, code = measurement.recheck(bundle)
    assert code == 0 and result["outcome"] == "verified", result["problems"]


@pytest.mark.parametrize("bundle", acceptance_bundles())
def test_generation_lane_rechecks_acceptance_bundle(bundle):
    result, code = generation.recheck(bundle)
    assert code == 0 and result["outcome"] == "verified", result["problems"]


def test_real_bundle_discovery_contract():
    """Real bundles are opt-in by directory convention.

    A later fixtureization PR only needs to place the extracted bundle under
    evidence/iteration2-real-bundles/<name>/ with its PINNED_SOURCE.json.  This
    test then discovers it without further test wiring, while the synthetic
    combined fixture above keeps the wiring executable before real bytes are
    committed.  Real bytes are deliberately absent now.
    """
    dirs = real_bundle_dirs()
    if REAL_ACCEPTANCE_ROOT.exists():
        assert dirs, "iteration2-real-bundles exists but contains no bundle with PINNED_SOURCE.json"
    for bundle in dirs:
        pin = json.loads((bundle / "PINNED_SOURCE.json").read_text())
        assert pin.get("synthetic_fixture") is False
        assert pin.get("boundary") == base.REAL_SHAPED_BUNDLE_BOUNDARY


def test_acceptance_test_registered_in_consumer_semantics_workflow():
    workflow = (ROOT / ".github" / "workflows" / "consumer-semantics.yml").read_text(encoding="utf-8")
    assert "tests/test_iteration2_bundle_acceptance.py" in workflow
    assert "evidence/iteration2-real-bundles/**" in workflow
    assert "scripts/recheck_iteration2_generation_evidence.py" in workflow
    assert "scripts/iteration2_producer_compatibility.py" in workflow


def test_round1_real_fixture_remains_verified_under_historical_revision():
    bundle = REAL_ACCEPTANCE_ROOT / "round1"
    assert (bundle / "PINNED_SOURCE.json").is_file()
    measurement_result, measurement_code = measurement.recheck(bundle)
    generation_result, generation_code = generation.recheck(bundle)
    assert measurement_code == 0 and measurement_result["outcome"] == "verified", measurement_result["problems"]
    assert generation_code == 0 and generation_result["outcome"] == "verified", generation_result["problems"]

def test_round2_real_fixture_verified_and_consumer_overlay_recorded():
    bundle = REAL_ACCEPTANCE_ROOT / "round2"
    assert (bundle / "PINNED_SOURCE.json").is_file()
    measurement_result, measurement_code = measurement.recheck(bundle)
    generation_result, generation_code = generation.recheck(bundle)
    assert measurement_code == 0 and measurement_result["outcome"] == "verified", measurement_result["problems"]
    assert generation_code == 0 and generation_result["outcome"] == "verified", generation_result["problems"]

    overlay = bundle / "consumer_verification"
    digests = json.loads((overlay / "digests.json").read_text())
    assert digests["source_tarball_sha256"] == "8b6ed8b3a4cd802327defe7c8125ce0f458bfb2d64d6df5242a4e997ef34eb93"
    assert digests["frozen_plan_digest"] == "839d8be18f5caab01055bf6a332aff16de7c85616d0107a87a626c95dad963e9"
    assert digests["initial_consumer_verification"]["problems"] == []
    for name in ("measurement-result.json", "generation-result.json"):
        result = json.loads((overlay / name).read_text())
        assert result["outcome"] == "verified"
        assert result["problems"] == []

def test_round3_real_fixture_verified_and_consumer_overlay_recorded():
    bundle = REAL_ACCEPTANCE_ROOT / "round3"
    assert (bundle / "PINNED_SOURCE.json").is_file()
    measurement_result, measurement_code = measurement.recheck(bundle)
    generation_result, generation_code = generation.recheck(bundle)
    assert measurement_code == 0 and measurement_result["outcome"] == "verified", measurement_result["problems"]
    assert generation_code == 0 and generation_result["outcome"] == "verified", generation_result["problems"]

    overlay = bundle / "consumer_verification"
    digests = json.loads((overlay / "digests.json").read_text())
    assert digests["source_tarball_sha256"] == "212db584965114cff0029ba05fc4f08bf6430c40b0b066cbf617756735d47d74"
    assert digests["frozen_plan_digest"] == "cde75fde123067cc4db73fa6c15a10f6665ea90eba8c981235656d1d87677cc8"
    assert digests["initial_consumer_verification"]["problems"] == []
    assert digests["replay_sidecar_v2"]["rows_replayed"] == 26
    assert digests["replay_sidecar_v2"]["rows_failed"] == 0
    for name in ("measurement-result.json", "generation-result.json"):
        result = json.loads((overlay / name).read_text())
        assert result["outcome"] == "verified"
        assert result["problems"] == []
    replay_manifest = json.loads((overlay / "replay-sidecar-v2-manifest.json").read_text())
    replay_result = json.loads((overlay / "replay-sidecar-v2-result.json").read_text())
    assert replay_manifest["binding"]["target_bundle_tarball_sha256"] == digests["source_tarball_sha256"]
    assert replay_result["outcome"] == "verified"
    assert replay_result["rows_failed"] == 0
    assert all("outcome" not in row for row in replay_result["rows"])
