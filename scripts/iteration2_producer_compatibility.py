#!/usr/bin/env python3
"""Explicit producer-revision compatibility registry for iteration-2 consumers.

The registry is consumer-owned validation metadata. Adding a revision is a
reviewed consumer compatibility decision, never evidence that the producer
revision is correct.
"""

ROUND1_PRODUCER_REFERENCE_COMMIT = "f390ef8edc34aa982ebf5492b61465005f4376f5"
ROUND2_INTERMEDIATE_PRODUCER_REFERENCE_COMMIT = "24cca20316d29d4ddd239e5f5dd8521ac33a62d1"
ROUND2_CORPUS29_PRODUCER_REFERENCE_COMMIT = "d038aa4bcf4476b2d7a2139d0f671b546cbe90c9"
ROUND2_FAIL_DISTINCTION_PRODUCER_REFERENCE_COMMIT = "d1fd6e2627c97cf595b2ed295545fe0c242f7b73"
ROUND2_REFUSAL_AWARE_PRODUCER_REFERENCE_COMMIT = "b3584cb7f30d663e596020c39f1681090656db3f"
ROUND2_WITNESS_COMPLETION_PRODUCER_REFERENCE_COMMIT = "53fa2d9d015d00f1fc0609c843c30b6fe6e48a97"
ROUND3_CORPUS32_PRODUCER_REFERENCE_COMMIT = "9abfe0383436e9d8cfc81c9bda637d55acd23eed"
ROUND3_E04A_PRODUCER_REFERENCE_COMMIT = "e04a141e483e1a97e522137c5322db5f9afeb7b8"
ROUND4_CORPUS41_PRODUCER_REFERENCE_COMMIT = "ead82d628f34bd5bc9b08d4d4abf56adcedaf046"
ROUND5_CORPUS41_PRODUCER_REFERENCE_COMMIT = "8570fec35bd4184ccf60b590fce7def3406a83fc"
ROUND6_CORPUS75_PRODUCER_REFERENCE_COMMIT = "42a9a74cd9c41bd5d4ec69953c6a1b656a5ac5bb"
ROUND7_LANE_THREADING_PRODUCER_REFERENCE_COMMIT = "8506340747822414d769f673e276b5d3449a12dc"
CURRENT_PRODUCER_REFERENCE_COMMIT = ROUND7_LANE_THREADING_PRODUCER_REFERENCE_COMMIT

ITERATION2_V2_BUNDLE_SCHEMA = "mumei-audit-consumer-pilot.iteration2-v2-evidence-bundle/v1"
MEASUREMENT_VALIDATION_PROFILE = "iteration2-v2-measurement-recheck/v1"
GENERATION_VALIDATION_PROFILE = "iteration2-generation-evidence-recheck/v0"


def _v1_entry(refusal_accounting=False):
    return {
        "bundle_schema": ITERATION2_V2_BUNDLE_SCHEMA,
        "measurement_validation_profile": MEASUREMENT_VALIDATION_PROFILE,
        "generation_validation_profile": GENERATION_VALIDATION_PROFILE,
        "generation_refusal_accounting": refusal_accounting,
        "lane_aware_round7": False,
    }


PRODUCER_REVISION_COMPATIBILITY = {
    ROUND1_PRODUCER_REFERENCE_COMMIT: _v1_entry(),
    ROUND2_INTERMEDIATE_PRODUCER_REFERENCE_COMMIT: _v1_entry(),
    ROUND2_CORPUS29_PRODUCER_REFERENCE_COMMIT: _v1_entry(),
    ROUND2_FAIL_DISTINCTION_PRODUCER_REFERENCE_COMMIT: _v1_entry(),
    ROUND2_REFUSAL_AWARE_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True),
    ROUND2_WITNESS_COMPLETION_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True),
    ROUND3_CORPUS32_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True),
    ROUND3_E04A_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True),
    ROUND4_CORPUS41_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True),
    ROUND5_CORPUS41_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True),
    ROUND6_CORPUS75_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True),
    ROUND7_LANE_THREADING_PRODUCER_REFERENCE_COMMIT: _v1_entry(refusal_accounting=True) | {"lane_aware_round7": True},
}

VALIDATION_PROFILES = {
    "measurement": MEASUREMENT_VALIDATION_PROFILE,
    "generation": GENERATION_VALIDATION_PROFILE,
}


def validate_producer_reference(pin, producer, lane, problems, label):
    """Validate a pinned producer reference against the explicit allowlist."""
    if producer.get("repository") != "mumei-lang/mumei-demo":
        problems.append(f"{label}: unexpected producer repository")
        return
    commit = producer.get("merge_commit")
    entry = PRODUCER_REVISION_COMPATIBILITY.get(commit) if isinstance(commit, str) else None
    if entry is None:
        problems.append(f"{label}: unexpected producer revision — no compatibility entry")
        return
    expected_schema = entry["bundle_schema"]
    if pin.get("schema") != expected_schema:
        problems.append(f"{label}: producer revision expects bundle schema {expected_schema}")
    profile_key = f"{lane}_validation_profile"
    if lane not in VALIDATION_PROFILES or entry.get(profile_key) != VALIDATION_PROFILES[lane]:
        problems.append(f"{label}: producer revision requires unsupported {lane} validation profile")
