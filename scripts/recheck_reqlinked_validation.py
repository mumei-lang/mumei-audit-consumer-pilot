#!/usr/bin/env python3
"""Live consumer validation of the real requirement-linked validation artifacts (consumer-pilot#73).

The regenerated ``*_reqlinked.json`` artifacts (mumei-demo#521, provenance
relabeled honest in mumei-demo#525) are vendored byte-for-byte under
``evidence/reqlinked-validation/`` at the producer commit recorded in
``PINNED_SOURCE.json``. This harness validates them consumer-side with the
pre-pinned structural semantics (consumer-pilot#67/#68/#71) — never executing
producer scripts, never re-running solver work:

- schema shape and structural consistency (statuses/bases vocabulary, summary
  consistency, no laundering of warnings into clean statuses)
- regeneration provenance: kind, post-hoc contemporaneity class, digest-bound
  inputs with stable repo-relative paths
- digest binding resolution: every provenance input's pinned sha256 is
  recomputed against the vendored bytes — a mismatch is an evidence-chain
  inconsistency, never silently accepted
- requirement roll-up consistency, including dangling-link fail-closed
  behavior (a linked atom absent from the artifact is an inconsistency)
- cross-pin: the vendored artifact's own digest must match its entry in the
  vendored producer evidence pack
- approval_state values are producer-declared mirrored metadata only — this
  harness never infers approval, adequacy, correctness, or semantic
  equivalence, and the report says so explicitly

What this establishes: internal consistency of the evidence chain only.
What it never establishes: host semantic equivalence, business adequacy,
correctness of the validated contract, approval of any requirement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import evidence_containment

import sys as _sxsys
_sxsys.path.insert(0, str(Path(__file__).resolve().parent))
import semantic_export as sx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spec_validation_boundary import (  # noqa: E402
    resolve_digest_bindings,
    validate_spec_validation_doc,
    validation_contemporaneity,
)

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "reqlinked-validation"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.reqlinked-validation-recheck/v0"

LANES = {
    "easter3": "scenarios/real_migration_easter3/spec_validation_current_reqlinked.json",
    "payment_ledger": "scenarios/real_migration_payment_ledger/spec_validation_current_reqlinked.json",
    "ymd2ord": "scenarios/real_migration_ymd2ord/spec_validation_after_epoch_refinement_reqlinked.json",
}

NEVER_ESTABLISHED = [
    "approval_of_any_requirement",
    "host_semantic_equivalence",
    "business_domain_adequacy",
    "correctness_of_validated_contract",
    "independent_solver_evidence",
    "contemporaneity_of_validation",
]

REQUIRED_INPUTS = ("spec", "traceability", "original_validation")


def check_lane(lane: str, artifact_rel: str, bundle_root: Path) -> dict:
    """Validate one vendored lane artifact. Returns a per-lane report entry."""
    problems: list[str] = []
    artifact_path = bundle_root / artifact_rel
    artifact_read = evidence_containment.pin_read_problems(bundle_root, artifact_rel)
    if artifact_read:
        return {
            "lane": lane,
            "artifact": artifact_rel,
            "status": "fail",
            "problems": [f"vendored artifact unreadable fail-closed: {rp}" for rp in artifact_read],
        }
    if not artifact_path.is_file():
        return {
            "lane": lane,
            "artifact": artifact_rel,
            "status": "fail",
            "problems": [f"vendored artifact missing: {artifact_rel} — vendoring chain broken"],
        }
    try:
        doc = json.loads(artifact_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {
            "lane": lane,
            "artifact": artifact_rel,
            "status": "fail",
            "problems": [f"vendored artifact is not parseable JSON: {exc} — fail closed"],
        }

    structural_problems, atom_count, warning_count = validate_spec_validation_doc(doc)
    problems.extend(structural_problems)

    contemporaneity = validation_contemporaneity(doc)
    if contemporaneity != "post_hoc_regeneration":
        problems.append(
            f"contemporaneity class is {contemporaneity!r}, expected post_hoc_regeneration — "
            "the reqlinked chain is additive post-hoc evidence and must classify as such"
        )

    # digest binding resolution against vendored input bytes
    problems.extend(resolve_digest_bindings(doc, bundle_root))

    # every required input must be resolvable in the vendored bundle — an
    # unresolvable input is degrade-only inside the boundary module, but this
    # harness vendored the inputs precisely so resolution must succeed
    inputs = (doc.get("validation_provenance") or {}).get("inputs") or {}
    resolved_inputs = {}
    for key in REQUIRED_INPUTS:
        entry = inputs.get(key) if isinstance(inputs.get(key), dict) else {}
        path = entry.get("path")
        stable = (
            isinstance(path, str) and path and not path.startswith("/")
            and "\\" not in path and ".." not in path.split("/")
        )
        if stable and (bundle_root / path).is_file():
            resolved_inputs[key] = {"path": path, "sha256": entry.get("sha256"), "resolved": True}
        else:
            resolved_inputs[key] = {"path": path, "sha256": entry.get("sha256"), "resolved": False}
            problems.append(
                f"regeneration input {key!r} not resolvable in the vendored bundle — "
                "the live validation requires the digest-pinned inputs to be present"
            )

    # cross-pin: the artifact digest must match its producer evidence-pack entry
    artifact_digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    pack_rel = str(Path(artifact_rel).parent / "evidence" / "pack.json")
    pack_path = bundle_root / pack_rel
    pack_pin = {"status": "not_checked", "detail": "pack.json not vendored"}
    pack_read = evidence_containment.pin_read_problems(bundle_root, pack_rel)
    if pack_read:
        problems.extend(f"vendored pack unreadable fail-closed: {rp}" for rp in pack_read)
    elif pack_path.is_file():
        try:
            pack = json.loads(pack_path.read_text(encoding="utf-8"))
            artifact_stem = Path(artifact_rel).stem
            entries = [
                e for e in (pack.get("artifacts") or [])
                if isinstance(e, dict) and e.get("id") == artifact_stem
            ]
            if len(entries) == 1:
                pinned = entries[0].get("sha256")
                if pinned == artifact_digest:
                    pack_pin = {"status": "consistent", "detail": "artifact digest matches producer pack entry"}
                else:
                    pack_pin = {"status": "inconsistent", "detail": "artifact digest does not match producer pack entry"}
                    problems.append(
                        f"pack cross-pin mismatch for {artifact_stem}: producer pack pins {pinned!r} "
                        f"but vendored bytes digest to {artifact_digest!r} — evidence chain inconsistent"
                    )
            elif not entries:
                problems.append(f"no pack entry for {artifact_stem} — the reqlinked artifact must be digest-pinned in the evidence pack")
                pack_pin = {"status": "inconsistent", "detail": "no pack entry for the reqlinked artifact"}
            else:
                problems.append(f"multiple pack entries match {artifact_stem} — pack pinning must be unambiguous")
                pack_pin = {"status": "inconsistent", "detail": "ambiguous pack entries"}
        except json.JSONDecodeError:
            problems.append("vendored pack.json is not parseable — cross-pin impossible")

    # approval-laundering guard: approval_state values are mirrored metadata;
    # scan for any vocabulary violation (validate_requirement_rollup already
    # covers this) and pin that this harness asserts nothing beyond mirroring
    approval_states = sorted({
        r.get("approval_state")
        for r in (doc.get("requirements") or [])
        if isinstance(r, dict) and r.get("approval_state") is not None
    })

    edges = [
        sx.digest_edge("artifact_digest_recomputed", bool(artifact_digest) and not problems),
        sx.digest_edge("pack_cross_pin", pack_pin.get("status") == "consistent" if isinstance(pack_pin, dict) else False),
        sx.digest_edge("input_digest_bindings_resolved", bool(resolved_inputs)),
        sx.semantic_edge("structural_shape_scan", "finite_observation", True),
        sx.semantic_edge("contemporaneity_classification", "finite_observation", contemporaneity == "post_hoc_regeneration"),
        sx.semantic_edge("validation_verdicts", "producer_declared", doc.get("requirements_summary") is not None),
    ]
    gaps = sx.gaps_from_never_established(NEVER_ESTABLISHED)
    return {
        "lane": lane,
        "artifact": artifact_rel,
        "artifact_sha256": artifact_digest,
        "status": "fail" if problems else "pass",
        "problems": problems,
        "atom_count": atom_count,
        "warning_count": warning_count,
        "contemporaneity": contemporaneity,
        "resolved_inputs": resolved_inputs,
        "pack_cross_pin": pack_pin,
        "approval_states_mirrored": approval_states,
        "requirements_summary": doc.get("requirements_summary"),
        # additive edge-level export for the unified semantic rollup — digest
        # edges are byte/content identity only; validation verdicts stay
        # producer-declared
        "semantic": sx.make_export(edges, gaps),
    }


def _is_hex40(value) -> bool:
    return isinstance(value, str) and len(value) == 40 and all(c in "0123456789abcdef" for c in value)


def _is_hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _is_stable_relative_path(value) -> bool:
    """Repo-relative evidence path: canonical strict lexical closure plus the
    lane-specific first-component blocklist as a separate defense-in-depth
    condition (parent policy decision: never absorbed into the canonical
    helper, never weakened, never removed)."""
    # canonical lexical closure first — traversal, backslash, drive, tilde,
    # dot/empty components and non-normalized carriers are all rejected there
    if evidence_containment.strict_relpath(value) is None:
        return False
    return value.split("/")[0] not in {"tmp", "var", "run", "home", "Users"}


def _required_record_paths(bundle_root: Path) -> set[str]:
    """Every file the vendoring record must pin for the live validation to be
    evidence-complete: lane artifacts, their digest-pinned provenance inputs,
    and the lane evidence packs used for cross-pinning. Input paths are read
    from the artifacts in the bundle under validation; an unreadable artifact
    still requires its own entry and pack (its problems surface lane-side)."""
    required: set[str] = set()
    for rel in LANES.values():
        required.add(rel)
        try:
            artifact = json.loads((bundle_root / rel).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            artifact = {}
        inputs = (artifact.get("validation_provenance") or {}).get("inputs") or {}
        for key in REQUIRED_INPUTS:
            path = (inputs.get(key) or {}).get("path")
            if isinstance(path, str):
                required.add(path)
        required.add(str(Path(rel).parent / "evidence" / "pack.json"))
    return required


def validate_pinned_source(pin: object, bundle_root: Path) -> tuple[list[str], object]:
    """Fail-closed shape and integrity validation of the vendoring record.

    The record is the consumer's only evidence of which producer bytes were
    consumed, so every weakness here is fail-open downstream: shape problems,
    missing required entries, unstable paths, duplicates, digest/size mismatch
    all fail closed. Returns (problems, producer_commit).
    """
    problems: list[str] = []
    if not isinstance(pin, dict):
        return ["PINNED_SOURCE is not a JSON object — vendoring record malformed"], None
    if pin.get("schema") != "mumei-audit-consumer-pilot.reqlinked-validation-pin/v0":
        problems.append("PINNED_SOURCE schema missing or unexpected — vendoring record must declare its shape")
    if pin.get("producer_repo") != "mumei-lang/mumei-demo":
        problems.append(
            "PINNED_SOURCE producer_repo is not mumei-lang/mumei-demo — this harness validates fixed "
            "mumei-demo lane artifacts, so any other repo identity fails closed"
        )
    producer_commit = pin.get("producer_commit")
    if not _is_hex40(producer_commit):
        problems.append("PINNED_SOURCE producer_commit missing or not 40 lowercase hex — the consumed commit must be machine-verifiable")
        producer_commit = None
    if not isinstance(pin.get("vendored_at"), str) or not pin.get("vendored_at"):
        problems.append("PINNED_SOURCE vendored_at missing — the vendoring date is evidence metadata")
    files = pin.get("files")
    if not isinstance(files, list) or not files:
        problems.append("PINNED_SOURCE files missing or not a non-empty list — nothing is pinned")
        return problems, producer_commit

    seen_paths: set[str] = set()
    recorded_paths: set[str] = set()
    for index, entry in enumerate(files):
        if not isinstance(entry, dict):
            problems.append(f"PINNED_SOURCE files[{index}] is not an object — every entry must pin path/sha256/bytes")
            continue
        path = entry.get("path")
        if not _is_stable_relative_path(path):
            problems.append(
                f"PINNED_SOURCE files[{index}].path {path!r} is not a stable repo-relative reference — "
                "absolute/traversal/scratch paths would read outside the vendored bundle"
            )
            continue
        if path in seen_paths:
            problems.append(f"PINNED_SOURCE duplicate path entry: {path!r} — pinning must be unambiguous")
        seen_paths.add(path)
        recorded_paths.add(path)
        digest = entry.get("sha256")
        if not _is_hex64(digest):
            problems.append(f"PINNED_SOURCE {path}: sha256 missing or not 64 lowercase hex — digest binding must be machine-verifiable")
        size = entry.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            problems.append(f"PINNED_SOURCE {path}: bytes missing or not a non-negative integer — size pinning must be machine-verifiable")
        read_problems = evidence_containment.pin_read_problems(bundle_root, path)
        if read_problems:
            problems.extend(f"PINNED_SOURCE {path}: {rp}" for rp in read_problems)
            continue
        fpath = bundle_root / path
        if not fpath.is_file():
            problems.append(f"PINNED_SOURCE file missing: {path}")
            continue
        actual_bytes = fpath.read_bytes()
        if _is_hex64(digest) and hashlib.sha256(actual_bytes).hexdigest() != digest:
            problems.append(f"PINNED_SOURCE digest mismatch: {path} — vendored bytes diverge from the vendoring record")
        if isinstance(size, int) and not isinstance(size, bool) and size >= 0 and len(actual_bytes) != size:
            problems.append(f"PINNED_SOURCE size mismatch: {path} — vendored bytes diverge from the vendoring record")

    # required coverage: an omitted required file must fail closed — the record
    # is the evidence of what was consumed, and a dropped entry is silent weakening
    for required in sorted(_required_record_paths(bundle_root)):
        if required not in recorded_paths:
            problems.append(f"PINNED_SOURCE required entry omitted: {required} — the vendoring record must cover every validated artifact, input, and pack")
    return problems, producer_commit


def run(bundle_root: Path) -> dict:
    pin_path = bundle_root / "PINNED_SOURCE.json"
    producer_commit = None
    problems_top: list[str] = []
    contamination: list[str] = []
    contaminated = evidence_containment.reject_symlink_contamination(bundle_root, "bundle", contamination)
    if evidence_containment.reject_non_regular_contamination(bundle_root, "bundle", contamination):
        contaminated = True
    if contaminated:
        problems_top.extend(contamination)
    pin_entry_read = evidence_containment.pin_read_problems(bundle_root, "PINNED_SOURCE.json")
    if pin_entry_read:
        problems_top.extend(f"PINNED_SOURCE.json: {rp}" for rp in pin_entry_read)
    elif contaminated:
        pass  # a contaminated bundle is never read further — not even the pinlist
    elif pin_path.is_file():
        try:
            pin = json.loads(pin_path.read_text(encoding="utf-8"))
            pin_problems, producer_commit = validate_pinned_source(pin, bundle_root)
            problems_top.extend(pin_problems)
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems_top.append("PINNED_SOURCE.json is not parseable as UTF-8 JSON — vendoring evidence broken")
    else:
        problems_top.append("PINNED_SOURCE.json missing — no evidence of which producer bytes were consumed")

    lanes = {} if contaminated else {lane: check_lane(lane, rel, bundle_root) for lane, rel in LANES.items()}
    failing = [lane for lane, r in lanes.items() if r["status"] != "pass"]
    return {
        "schema": REPORT_SCHEMA,
        "producer_commit_consumed": producer_commit,
        "semantic": sx.merge_row_exports(
            {lane: result.get("semantic") for lane, result in lanes.items()}
        ),
        "lanes": lanes,
        "status": "fail" if (failing or problems_top) else "pass",
        "top_level_problems": problems_top,
        "boundary": (
            "internal consistency of the vendored evidence chain only — "
            "structural shape, digest bindings, provenance contemporaneity class, roll-up consistency. "
            "Never approval, adequacy, correctness, semantic equivalence, or independent solver evidence. "
            "approval_state values are producer-declared mirrored metadata in both directions."
        ),
        "never_established": NEVER_ESTABLISHED,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit the full JSON report")
    parser.add_argument("--bundle", type=Path, default=BUNDLE, help="vendored bundle root (testing override)")
    args = parser.parse_args()

    report = run(args.bundle)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"reqlinked live validation: {report['status']} (producer commit {report['producer_commit_consumed']})")
        for lane, r in report["lanes"].items():
            print(f"  {lane}: {r['status']} — {r.get('atom_count', '?')} atoms, "
                  f"contemporaneity {r.get('contemporaneity')}, pack cross-pin {r.get('pack_cross_pin', {}).get('status')}")
            for p in r.get("problems") or []:
                print(f"    problem: {p}")
        for p in report["top_level_problems"]:
            print(f"  problem: {p}")
        print(f"boundary: {report['boundary']}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
