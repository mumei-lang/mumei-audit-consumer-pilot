#!/usr/bin/env python3
"""Live consumer validation of the real refinement-candidate artifacts (consumer-pilot#74).

The deterministic refinement-candidate artifacts (mumei-demo#531/#536) are
vendored byte-for-byte under ``evidence/refinement-candidates/`` at the
producer commit recorded in ``PINNED_SOURCE.json``. This harness validates
them consumer-side with the pre-pinned structural semantics
(consumer-pilot#69/#70) — never executing producer scripts:

- schema, candidate kind vocabulary, fabricated-clause-text prohibition,
  generation-status vocabulary, approval-smuggling rejection (structural,
  via refinement_candidates_boundary)
- digest-bound inputs resolved against the vendored bytes — a mismatch is an
  evidence-chain inconsistency, never silently accepted
- stable repo-relative paths everywhere: inputs and every candidate's
  evidence_refs, recursively — absolute/traversal/ephemeral paths fail closed
- approval state exactly ``unreviewed`` on every candidate — anything else is
  approval fabrication, not a stronger claim
- trust-boundary wording carries the required negations; weakening-to-pass
  language fails closed
- cross-pin: each artifact's digest must match its vendored producer pack entry
- vendoring-record integrity with the same fail-closed hardening as the
  reqlinked-validation harness (shape, required coverage, stable paths,
  duplicates, digest and size binding)

What this establishes: internal consistency of the evidence chain only.
Candidates are never adopted rewrites, approval, correctness, adequacy,
intent fidelity, extraction fidelity, or semantic-equivalence evidence.
Deterministic proposal generation is distinguished from any future
LLM-generated replacement draft: nothing here is or produces clause text.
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
from refinement_candidates_boundary import validate_refinement_candidates_doc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "refinement-candidates"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.refinement-candidates-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.refinement-candidates-pin/v0"

LANES = {
    "easter3": "scenarios/real_migration_easter3/spec_refinement_candidates.json",
    "payment_ledger": "scenarios/real_migration_payment_ledger/spec_refinement_candidates.json",
    "ymd2ord": "scenarios/real_migration_ymd2ord/spec_refinement_candidates.json",
}

NEVER_ESTABLISHED = [
    "adopted_rewrite",
    "approval",
    "correctness",
    "business_adequacy",
    "intent_fidelity",
    "extraction_fidelity",
    "semantic_equivalence",
    "llm_generated_replacement_draft",
]

REQUIRED_INPUTS = ("validation",)


def _is_hex40(value) -> bool:
    return isinstance(value, str) and len(value) == 40 and all(c in "0123456789abcdef" for c in value)


def _is_hex64(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _is_stable_relative_path(value) -> bool:
    # canonical lexical closure first — traversal, backslash, drive, tilde,
    # dot/empty components and non-normalized carriers are all rejected there
    if evidence_containment.strict_relpath(value) is None:
        return False
    # lane-specific defense-in-depth blocklist, deliberately NOT absorbed into
    # the canonical helper (parent policy decision): these first components are
    # never legitimate vendored-evidence roots in this lane even when lexically
    # valid relpaths, and weakening them is out of scope
    return value.split("/")[0] not in {"tmp", "var", "run", "home", "Users"}


def _walk_refs(node: object, out: list) -> None:
    """Collect every digest-bound ref {path, sha256} anywhere in the artifact."""
    if isinstance(node, dict):
        if "path" in node and "sha256" in node:
            out.append(node)
        for value in node.values():
            _walk_refs(value, out)
    elif isinstance(node, list):
        for item in node:
            _walk_refs(item, out)


def check_lane(lane: str, artifact_rel: str, bundle_root: Path) -> dict:
    problems: list[str] = []
    artifact_path = bundle_root / artifact_rel
    artifact_read = evidence_containment.pin_read_problems(bundle_root, artifact_rel)
    if artifact_read:
        return {"lane": lane, "artifact": artifact_rel, "status": "fail",
                "problems": [f"vendored artifact unreadable fail-closed: {rp}" for rp in artifact_read]}
    if not artifact_path.is_file():
        return {"lane": lane, "artifact": artifact_rel, "status": "fail",
                "problems": [f"vendored artifact missing: {artifact_rel} — vendoring chain broken"]}
    try:
        doc = json.loads(artifact_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"lane": lane, "artifact": artifact_rel, "status": "fail",
                "problems": [f"vendored artifact is not parseable as UTF-8 JSON: {exc} — fail closed"]}

    # structural validation via the canonical pre-pinned consumer semantics
    problems.extend(validate_refinement_candidates_doc(doc))

    # approval state exactly unreviewed on every candidate — anything else is fabrication
    candidates = doc.get("candidates") or []
    for index, entry in enumerate(candidates):
        if not isinstance(entry, dict):
            continue
        state = (entry.get("approval") or {}).get("state") if isinstance(entry.get("approval"), dict) else entry.get("approval")
        if state != "unreviewed":
            problems.append(
                f"candidates[{index}] approval state is {state!r}, not unreviewed — "
                "approval fabrication: candidates are review prompts and no review exists"
            )

    # every digest-bound ref anywhere in the artifact: stable path + resolved digest
    refs: list[dict] = []
    _walk_refs(doc, refs)
    resolved_count = 0
    for ref in refs:
        path = ref.get("path")
        digest = ref.get("sha256")
        label = f"ref {str(path)[:60]!r}"
        if not _is_stable_relative_path(path):
            problems.append(f"{label}: path is not a stable repo-relative reference — absolute/traversal/ephemeral paths are not portable evidence")
            continue
        if not _is_hex64(digest):
            continue  # shape problems already reported by structural validation
        target = bundle_root / path
        ref_read = evidence_containment.pin_read_problems(bundle_root, path)
        if ref_read:
            problems.extend(f"{label}: {rp}" for rp in ref_read)
            continue
        if not target.is_file():
            problems.append(f"{label}: referenced input is not resolvable in the vendored bundle — degradation stays artifact-local but resolution must not be fabricated")
            continue
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != digest:
            problems.append(f"{label}: digest mismatch — pinned input bytes do not match; the evidence chain is inconsistent")
        else:
            resolved_count += 1

    # cross-pin against the vendored producer evidence pack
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
            stem = Path(artifact_rel).stem
            entries = [e for e in (pack.get("artifacts") or []) if isinstance(e, dict) and e.get("id") == stem]
            if len(entries) == 1:
                pinned = entries[0].get("sha256")
                if pinned == artifact_digest:
                    pack_pin = {"status": "consistent", "detail": "artifact digest matches producer pack entry"}
                else:
                    pack_pin = {"status": "inconsistent", "detail": "digest mismatch against producer pack"}
                    problems.append(f"pack cross-pin mismatch for {stem} — evidence chain inconsistent")
            elif not entries:
                pack_pin = {"status": "inconsistent", "detail": "no pack entry"}
                problems.append(f"no pack entry for {stem} — the artifact must be digest-pinned in the evidence pack")
            else:
                pack_pin = {"status": "inconsistent", "detail": "ambiguous entries"}
                problems.append(f"multiple pack entries for {stem} — pinning must be unambiguous")
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems.append("vendored pack.json is not parseable — cross-pin impossible")

    edges = [
        sx.digest_edge("artifact_digest_recomputed", bool(artifact_digest) and not problems),
        sx.digest_edge("pack_cross_pin", pack_pin.get("status") == "consistent" if isinstance(pack_pin, dict) else False),
        sx.digest_edge("reference_resolution", resolved_count > 0),
        sx.semantic_edge("structural_shape_scan", "finite_observation", True),
        sx.semantic_edge("generation_status_content", "producer_declared", doc.get("generation_status") is not None),
        sx.semantic_edge("candidate_content", "producer_declared", len(candidates) > 0),
    ]
    gaps = sx.gaps_from_never_established(NEVER_ESTABLISHED)
    return {
        "lane": lane,
        "artifact": artifact_rel,
        "artifact_sha256": artifact_digest,
        "status": "fail" if problems else "pass",
        "problems": problems,
        "candidate_count": len(candidates),
        "generation_status": doc.get("generation_status"),
        "resolved_ref_count": resolved_count,
        "pack_cross_pin": pack_pin,
        # additive edge-level export for the unified semantic rollup
        "semantic": sx.make_export(edges, gaps),
    }


def _required_record_paths(bundle_root: Path) -> set[str]:
    required: set[str] = set()
    for rel in LANES.values():
        required.add(rel)
        try:
            artifact = json.loads((bundle_root / rel).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            artifact = {}
        refs: list[dict] = []
        _walk_refs(artifact, refs)
        for ref in refs:
            if _is_stable_relative_path(ref.get("path")):
                required.add(ref["path"])
        required.add(str(Path(rel).parent / "evidence" / "pack.json"))
    return required


def validate_pinned_source(pin: object, bundle_root: Path) -> tuple[list[str], object]:
    """Fail-closed shape and integrity validation of the vendoring record —
    same hardening contract as the reqlinked-validation harness."""
    problems: list[str] = []
    if not isinstance(pin, dict):
        return ["PINNED_SOURCE is not a JSON object — vendoring record malformed"], None
    if pin.get("schema") != PIN_SCHEMA:
        problems.append("PINNED_SOURCE schema missing or unexpected — vendoring record must declare its shape")
    if pin.get("producer_repo") != "mumei-lang/mumei-demo":
        problems.append("PINNED_SOURCE producer_repo is not mumei-lang/mumei-demo — fixed-lane validation fails closed on any other repo identity")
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
            problems.append(f"PINNED_SOURCE files[{index}] is not an object")
            continue
        path = entry.get("path")
        if not _is_stable_relative_path(path):
            problems.append(f"PINNED_SOURCE files[{index}].path {path!r} is not a stable repo-relative reference")
            continue
        if path in seen_paths:
            problems.append(f"PINNED_SOURCE duplicate path entry: {path!r}")
        seen_paths.add(path)
        recorded_paths.add(path)
        digest = entry.get("sha256")
        if not _is_hex64(digest):
            problems.append(f"PINNED_SOURCE {path}: sha256 missing or not 64 lowercase hex")
        size = entry.get("bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            problems.append(f"PINNED_SOURCE {path}: bytes missing or not a non-negative integer")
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
            problems.append(f"PINNED_SOURCE size mismatch: {path}")

    for required in sorted(_required_record_paths(bundle_root)):
        if required not in recorded_paths:
            problems.append(f"PINNED_SOURCE required entry omitted: {required}")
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
            "internal consistency of the vendored evidence chain only. Candidates are review prompts — "
            "never adopted rewrites, approval, correctness, adequacy, intent fidelity, extraction fidelity, "
            "or semantic-equivalence evidence. Deterministic proposal generation only; nothing here is or "
            "produces an LLM-generated replacement draft or clause text."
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
        print(f"refinement-candidates live validation: {report['status']} (producer commit {report['producer_commit_consumed']})")
        for lane, r in report["lanes"].items():
            print(f"  {lane}: {r['status']} — {r.get('candidate_count', '?')} candidates, "
                  f"generation {r.get('generation_status')}, pack cross-pin {r.get('pack_cross_pin', {}).get('status')}")
            for p in r.get("problems") or []:
                print(f"    problem: {p}")
        for p in report["top_level_problems"]:
            print(f"  problem: {p}")
        print(f"boundary: {report['boundary']}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
