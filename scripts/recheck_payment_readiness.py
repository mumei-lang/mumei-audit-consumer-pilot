#!/usr/bin/env python3
"""Live consumer validation of the payment-ledger readiness packaging (consumer-pilot#77).

The deterministic readiness report (mumei-demo#539/#540) is vendored
byte-for-byte under ``evidence/payment-readiness/`` at the producer commit
recorded in ``PINNED_SOURCE.json``. This harness validates it consumer-side —
never executing producer scripts, parsing artifacts as data only:

- byte-identical vendoring and PINNED_SOURCE integrity, fail-closed
  (shape, required coverage, stable paths, duplicates, digest and size binding)
- digest-bound inputs resolved against vendored bytes; mismatches are
  evidence-chain inconsistencies, never silently accepted
- the requirements→traceability→validation→refinement-candidates digest chain
  independently recomputed from vendored bytes (not trusted from the report)
- readiness vocabulary and boundary negations; ``ready_for_human_review`` is
  never consumable as approval, correctness, production/business adequacy,
  or semantic equivalence
- open business decisions visible with decision text; unformalized rows are
  modeling limitations, never misclassified as business decisions
- traceability coverage independently recounted from the vendored
  traceability artifact — including the zero-linked-clause facts for
  REQ-P6/REQ-P7/REQ-L6/REQ-L3/REQ-L5 — never read as approval or correctness
- mutation sensitivity independently recounted from the vendored mutation
  artifact — finite sensitivity evidence only, never correctness
- approval smuggling, semantic-equivalence overclaim, hidden open decisions,
  misclassified limitations, tampered coverage and weakened boundary wording
  all fail closed

What this establishes: internal consistency of the producer packaging only.
Nothing here is approval, correctness, production or business adequacy, or
host semantic equivalence — those remain unestablished by construction.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import evidence_containment
import readiness_decision_sources as decision_sources

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semantic_export as sx

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "payment-readiness"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.payment-readiness-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.payment-readiness-pin/v0"
PRODUCER_SCHEMA = "mumei-demo.payment-readiness/v0"

LANE_DIR = "scenarios/real_migration_payment_ledger"
REPORT_REL = f"{LANE_DIR}/readiness_report.json"
REQUIREMENTS_REL = f"{LANE_DIR}/requirements.json"
VALIDATION_REL = f"{LANE_DIR}/spec_validation_current_reqlinked.json"
CANDIDATES_REL = f"{LANE_DIR}/spec_refinement_candidates.json"
MUTATION_REL = f"{LANE_DIR}/mutation_controls.json"
TRACEABILITY_REL = f"{LANE_DIR}/agent_traceability.json"
PACK_REL = f"{LANE_DIR}/evidence/pack.json"

VENDORED_FILES = [REPORT_REL, REQUIREMENTS_REL, VALIDATION_REL, CANDIDATES_REL, MUTATION_REL, TRACEABILITY_REL, PACK_REL]

NEVER_ESTABLISHED = [
    "approval",
    "correctness",
    "production_adequacy",
    "business_adequacy",
    "semantic_equivalence",
    "traceability_coverage_as_approval",
    "mutation_acceptance_as_correctness",
]

REQUIRED_BOUNDARY_NEGATIONS = ["never approval", "correctness", "adequacy", "semantic equivalence"]
READINESS_VOCABULARY = {"ready_for_human_review", "not_ready", "not_established"}
OPEN_BUSINESS_DECISION_IDS = {"P1", "P6", "P7", "L2", "L6"}
UNFORMALIZED_LIMITATION_IDS = {"L3", "L5"}
ZERO_LINKED_FACTS = {"REQ-P6", "REQ-P7", "REQ-L6", "REQ-L3", "REQ-L5"}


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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_pinned_source(pin: object, bundle_root: Path) -> tuple[list[str], object]:
    """Fail-closed vendoring-record validation — same hardening contract as
    the reqlinked/refinement harnesses."""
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

    seen: set[str] = set()
    recorded: set[str] = set()
    for index, entry in enumerate(files):
        if not isinstance(entry, dict):
            problems.append(f"PINNED_SOURCE files[{index}] is not an object")
            continue
        path = entry.get("path")
        if not _is_stable_relative_path(path):
            problems.append(f"PINNED_SOURCE files[{index}].path {path!r} is not a stable repo-relative reference")
            continue
        if path in seen:
            problems.append(f"PINNED_SOURCE duplicate path entry: {path!r}")
        seen.add(path)
        recorded.add(path)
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
        actual = fpath.read_bytes()
        if _is_hex64(digest) and hashlib.sha256(actual).hexdigest() != digest:
            problems.append(f"PINNED_SOURCE digest mismatch: {path} — vendored bytes diverge from the vendoring record")
        if isinstance(size, int) and not isinstance(size, bool) and size >= 0 and len(actual) != size:
            problems.append(f"PINNED_SOURCE size mismatch: {path}")

    required_files = VENDORED_FILES
    if producer_commit == decision_sources.PRODUCER_COMMIT:
        required_files = [*VENDORED_FILES, *decision_sources.required_paths(decision_sources.PAYMENT)]
    for required in required_files:
        if required not in recorded:
            problems.append(f"PINNED_SOURCE required entry omitted: {required}")
    return problems, producer_commit


def check_readiness(bundle_root: Path, *, post_decision: bool = False) -> dict:
    problems: list[str] = []
    report_path = bundle_root / REPORT_REL
    report_read = evidence_containment.pin_read_problems(bundle_root, REPORT_REL)
    if report_read:
        return {"status": "fail", "problems": [f"vendored artifact unreadable fail-closed: {rp}" for rp in report_read], "independent_recomputations": {}}
    if not report_path.is_file():
        return {"status": "fail", "problems": [f"vendored artifact missing: {REPORT_REL} — vendoring chain broken"], "independent_recomputations": {}}
    try:
        report = _load_json(report_path)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"status": "fail", "problems": [f"vendored readiness report is not parseable: {exc} — fail closed"], "independent_recomputations": {}}

    recomputed: dict[str, object] = {}

    # --- schema and readiness vocabulary
    if report.get("schema") != PRODUCER_SCHEMA:
        problems.append(f"report schema {report.get('schema')!r} is not the pinned {PRODUCER_SCHEMA!r}")
    readiness = report.get("readiness")
    if readiness not in READINESS_VOCABULARY:
        problems.append(f"readiness value {readiness!r} outside the pinned vocabulary — never silently accept new readiness claims")

    # --- digest-bound inputs resolve against vendored bytes
    inputs = report.get("inputs") or {}
    for key in ("requirements", "validation_reqlinked", "refinement_candidates", "mutation_controls", "traceability"):
        ref = inputs.get(key) or {}
        path = ref.get("path")
        digest = ref.get("sha256")
        if not _is_stable_relative_path(path):
            problems.append(f"inputs.{key}: path is not a stable repo-relative reference — fail closed")
            continue
        if not _is_hex64(digest):
            problems.append(f"inputs.{key}: sha256 missing or malformed — digest binding must be explicit")
            continue
        target = bundle_root / path
        input_read = evidence_containment.pin_read_problems(bundle_root, path)
        if input_read:
            problems.extend(f"inputs.{key}: {rp}" for rp in input_read)
            continue
        if not target.is_file():
            problems.append(f"inputs.{key}: referenced input is not resolvable in the vendored bundle")
            continue
        if _sha256(target) != digest:
            problems.append(f"inputs.{key}: digest mismatch — pinned input bytes do not match vendored bytes")

    # --- chain independently recomputed from vendored bytes
    try:
        requirements = _load_json(bundle_root / REQUIREMENTS_REL)
        validation = _load_json(bundle_root / VALIDATION_REL)
        candidates = _load_json(bundle_root / CANDIDATES_REL)
        mutation = _load_json(bundle_root / MUTATION_REL)
        traceability = _load_json(bundle_root / TRACEABILITY_REL)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"status": "fail", "problems": problems + [f"vendored chain input not parseable: {exc}"], "independent_recomputations": recomputed}

    req_digest = _sha256(bundle_root / REQUIREMENTS_REL)
    val_digest = _sha256(bundle_root / VALIDATION_REL)
    tr_digest = _sha256(bundle_root / TRACEABILITY_REL)
    chain_consistent = True
    cand_val_pin = ((candidates.get("inputs") or {}).get("validation") or {}).get("sha256")
    if cand_val_pin != val_digest:
        chain_consistent = False
        problems.append("chain: refinement candidates pin a validation digest inconsistent with vendored validation bytes")
    tr_pin = (((validation.get("validation_provenance") or {}).get("inputs") or {}).get("traceability") or {}).get("sha256")
    if tr_pin != tr_digest:
        chain_consistent = False
        problems.append("chain: reqlinked validation pins a traceability digest inconsistent with vendored traceability bytes")
    req_pin = (traceability.get("provenance") or {}).get("requirements_sha256")
    if req_pin != req_digest:
        chain_consistent = False
        problems.append("chain: traceability requirements_sha256 pin inconsistent with vendored requirements bytes — root link broken")
    recomputed["chain_digests_match"] = chain_consistent

    # --- readiness may never be consumed as approval/correctness/adequacy/semantic-equivalence
    boundary = report.get("boundary") or ""
    for negation in REQUIRED_BOUNDARY_NEGATIONS:
        if negation not in boundary:
            problems.append(f"boundary missing required negation {negation!r} — weakening-to-pass language fails closed")
    note = report.get("readiness_note") or ""
    if readiness == "ready_for_human_review" and "never approval" not in note:
        problems.append("readiness_note does not pin never-approval — ready_for_human_review must never read as approval")
    approval_field = str(report.get("approval") or "")
    if "unreviewed" not in approval_field and "none" not in approval_field.lower():
        problems.append("approval field does not record the absence of review — approval smuggling fails closed")
    # approval smuggling scan — key-variant tolerant: any key naming an
    # approval-like concept must carry an explicit negation; unknown
    # affirmative states fail closed (same direction as the mumei-agent
    # canonical scan)
    APPROVAL_KEY_TOKENS = ("approv", "adopt", "reviewer", "signoff", "sign-off", "human")
    # explicit negation only: exact negation words or a clearly negated opening.
    # A marker appearing mid-string ("approved pending final confirmation") is
    # NOT a negation — fail closed.
    EXACT_NEGATIONS = {"unreviewed", "none", "absent", "pending", "false", "no", "not", "never"}
    NEGATION_PREFIXES = ("no ", "not ", "never ")

    def _is_negated_value(value) -> bool:
        if value is False or value is None:
            return True
        if isinstance(value, str):
            low = value.strip().lower()
            if not low:
                return True
            if low in EXACT_NEGATIONS:
                return True
            if low.startswith(NEGATION_PREFIXES):
                return True
            first_word = low.split()[0].strip(".,;—-–") if low.split() else ""
            return first_word in EXACT_NEGATIONS
        if isinstance(value, dict):
            state = value.get("state")
            if isinstance(state, str):
                return _is_negated_value(state)
            return False
        return False

    def _walk_approval(node, where):
        if isinstance(node, dict):
            for key, value in node.items():
                low_key = str(key).lower()
                if any(token in low_key for token in APPROVAL_KEY_TOKENS):
                    if isinstance(value, bool) and value:
                        problems.append(f"{where}.{key}: affirmative boolean true on approval-like key — approval fabrication, fail closed")
                    elif isinstance(value, (bool, type(None))):
                        pass  # explicit false/absent is an explicit negation
                    elif isinstance(value, (str, dict)) and not _is_negated_value(value):
                        problems.append(f"{where}.{key}: approval-like key carries a non-negated value — unknown affirmative states fail closed")
                    # approval_state exactly unreviewed is the canonical negation and passes via markers
                _walk_approval(value, f"{where}.{key}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                _walk_approval(v, f"{where}[{i}]")
    _walk_approval(report, "report")
    sem = str(report.get("semantic_equivalence") or "")
    if "not_established" not in sem:
        problems.append("semantic_equivalence is not not_established — finite observations must never upgrade to semantic equivalence")

    # --- open business decisions visible with decision text; limitations not misclassified
    decisions = {d.get("requirement_id"): d for d in (report.get("open_business_decisions") or [])}
    src_reqs = {r["id"]: r for r in (requirements.get("requirements") or [])}
    open_ids = OPEN_BUSINESS_DECISION_IDS
    limitation_ids = UNFORMALIZED_LIMITATION_IDS
    if post_decision:
        open_ids = set()
        limitation_ids = {"L5"}
        if len(src_reqs) != len(requirements["requirements"]):
            problems.append("duplicate requirement ids in vendored requirements")
        accepted = decision_sources.check_sources(
            bundle_root, decision_sources.PAYMENT, src_reqs, traceability, problems
        )
        expected_statuses = {row: "formalized" for row in OPEN_BUSINESS_DECISION_IDS - {"P6"}}
        expected_statuses.update({"P6": "rejected", "L3": "rejected", "L5": "unformalized"})
        report_rows = report.get("requirements") or []
        for row, expected in expected_statuses.items():
            matches = [r for r in report_rows if isinstance(r, dict) and r.get("requirement_id") == row]
            if (
                src_reqs.get(row, {}).get("status") != expected or len(matches) != 1
                or matches[0].get("classification") != expected
            ):
                problems.append(f"{row}: current readiness classification must be {expected}")
        limit_rows = report.get("unformalized_modeling_limitations") or []
        if decisions or len(limit_rows) != 1 or not isinstance(limit_rows[0], dict) or limit_rows[0].get("requirement_id") != "L5":
            problems.append("current readiness must list no open decisions and exactly the L5 limitation")
        elif (
            "L5" not in accepted or limit_rows[0].get("decision") != accepted["L5"]
            or limit_rows[0].get("classification") != "unformalized"
        ):
            problems.append("L5: readiness limitation does not match pinned decision source and unformalized status")
    for required in open_ids:
        if required not in decisions:
            problems.append(f"open business decision {required} missing or hidden — visibility is mandatory")
            continue
        d = decisions[required]
        if not d.get("business_decision") and not d.get("decision") and not d.get("rationale"):
            problems.append(f"open business decision {required} carries no decision/rationale text — hiding undecided-ness is fabrication")
    limitations = {d.get("requirement_id") for d in (report.get("unformalized_modeling_limitations") or [])}
    if not limitation_ids.issubset(limitations):
        label = "L5" if post_decision else "L3/L5"
        problems.append(f"unformalized modeling limitations ({label}) not surfaced in their own class — misclassification fails closed")
    for lid in limitation_ids:
        if lid in decisions:
            problems.append(f"unformalized limitation {lid} misclassified as a business decision — classifications must not be conflated")
    # independent cross-check against vendored requirements.json
    for rid in open_ids:
        if src_reqs.get(rid, {}).get("status") != "needs_review":
            problems.append(f"independent recompute: {rid} is not needs_review in vendored requirements — report diverges from source evidence")
    for rid in limitation_ids:
        if src_reqs.get(rid, {}).get("status") != "unformalized":
            problems.append(f"independent recompute: {rid} is not unformalized in vendored requirements — report diverges from source evidence")
    if not post_decision:
        for row in report.get("unformalized_modeling_limitations") or []:
            if row.get("decision") is not None:
                problems.append(f"{row.get('requirement_id')}: readiness decision has no pinned decision source")
        for rid in limitation_ids:
            if src_reqs.get(rid, {}).get("decision") is not None:
                problems.append(f"{rid}: requirement decision has no pinned decision source")

    # --- traceability coverage independently recounted from vendored artifact
    cov = report.get("traceability_coverage") or {}
    per = {e.get("requirement_id"): e for e in (cov.get("per_requirement") or [])}
    src_rows = {t.get("requirement_id"): t for t in (traceability.get("requirements") or [])}
    mismatches = []
    for rid, src in src_rows.items():
        actual_count = len(src.get("linked_clauses") or [])
        reported = per.get(rid, {}).get("linked_clause_count")
        if reported != actual_count:
            mismatches.append(f"{rid}: report {reported} != independent recount {actual_count}")
    if post_decision:
        l5_trace = [r for r in cov.get("per_requirement") or [] if r.get("requirement_id") == "REQ-L5"]
        if len(l5_trace) != 1 or l5_trace[0].get("status") != "unformalized":
            problems.append("L5: readiness traceability must keep unformalized status")
    recomputed["traceability_coverage_recount_mismatches"] = mismatches
    if mismatches:
        problems.append("traceability coverage in report diverges from independent recount of vendored artifact: " + "; ".join(mismatches))
    for rid in ZERO_LINKED_FACTS:
        if rid in per and per[rid].get("linked_clause_count") != 0:
            problems.append(f"{rid} reported with linked clauses — the zero-coverage fact must stay visible, never hidden")
    cov_note = cov.get("note") or ""
    if "never" not in cov_note or "approval" not in cov_note:
        problems.append("traceability coverage note does not pin never-approval — coverage must never read as approval or correctness")

    # --- mutation sensitivity independently recounted
    ev = report.get("mutation_evidence") or {}
    rows = mutation.get("mutations") or []
    total = len(rows)
    rejecting = sum(1 for r in rows if (r.get("sensitivity") or "") == "rejecting")
    insensitive = sum(1 for r in rows if (r.get("sensitivity") or "") == "insensitive")
    recomputed["mutation_recount"] = {"total": total, "rejecting": rejecting, "insensitive": insensitive}
    if ev.get("total_controls") != total or ev.get("rejecting_controls") != rejecting or ev.get("insensitive_controls") != insensitive:
        problems.append("mutation sensitivity counts diverge from independent recount of vendored mutation artifact")
    expected_accepted = sorted(r.get("id") for r in rows if r.get("expected") == "accepted" and r.get("sensitivity") == "insensitive")
    if sorted(ev.get("accepted_control_ids") or []) != expected_accepted:
        problems.append("accepted/insensitive control ids diverge from independent recount — finite sensitivity evidence must not be miscounted")
    caution = ev.get("accepted_control_caution") or ""
    if "never correctness" not in caution and "never correctness evidence" not in caution:
        problems.append("accepted-control caution does not pin never-correctness — mutation acceptance must never read as correctness")

    # --- pack cross-pin for the readiness artifact
    report_digest = _sha256(report_path)
    pack_pin = {"status": "not_checked", "detail": "pack.json not vendored"}
    pack_path = bundle_root / PACK_REL
    if pack_path.is_file():
        try:
            pack = _load_json(pack_path)
            entries = [e for e in (pack.get("artifacts") or []) if isinstance(e, dict) and e.get("id") == "readiness_report"]
            if len(entries) == 1:
                if entries[0].get("sha256") == report_digest:
                    pack_pin = {"status": "consistent", "detail": "artifact digest matches producer pack entry"}
                else:
                    pack_pin = {"status": "inconsistent", "detail": "digest mismatch"}
                    problems.append("pack cross-pin mismatch for readiness_report — evidence chain inconsistent")
            elif not entries:
                pack_pin = {"status": "inconsistent", "detail": "no pack entry"}
                problems.append("no pack entry for readiness_report — the artifact must be digest-pinned")
            else:
                problems.append("multiple pack entries for readiness_report — pinning must be unambiguous")
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems.append("vendored pack.json is not parseable — cross-pin impossible")

    return {
        "status": "fail" if problems else "pass",
        "problems": problems,
        "readiness_observed": readiness,
        "artifact_sha256": report_digest,
        "pack_cross_pin": pack_pin,
        "independent_recomputations": recomputed,
    }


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
    elif pin_path.is_file():
        try:
            pin = json.loads(pin_path.read_text(encoding="utf-8"))
            pin_problems, producer_commit = validate_pinned_source(pin, bundle_root)
            problems_top.extend(pin_problems)
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems_top.append("PINNED_SOURCE.json is not parseable as UTF-8 JSON — vendoring evidence broken")
    else:
        problems_top.append("PINNED_SOURCE.json missing — no evidence of which producer bytes were consumed")

    lane = {"status": "fail", "problems": ["bundle symlink contamination — lane inputs never read"], "independent_recomputations": {}} if contaminated else check_readiness(
        bundle_root, post_decision=producer_commit == decision_sources.PRODUCER_COMMIT
    )
    recomputed = lane.get("independent_recomputations") or {}
    pack_pin = lane.get("pack_cross_pin") or {}
    lane["semantic"] = sx.make_export(
        [
            sx.digest_edge("chain_input_digests", bool(recomputed.get("chain_digests_match"))),
            sx.digest_edge("wholesale_rederivation_object_equality", recomputed.get("wholesale_rederivation") == "compared"),
            sx.digest_edge("pack_cross_pin_readiness_report", pack_pin.get("status") == "consistent"),
            sx.semantic_edge("approval_surface_scan", "finite_observation", True),
            sx.semantic_edge("readiness_verdict", "producer_declared", lane.get("readiness_observed") is not None),
        ],
        sx.gaps_from_never_established(NEVER_ESTABLISHED),
    )
    return {
        "schema": REPORT_SCHEMA,
        "producer_commit_consumed": producer_commit,
        # single-lane recheck: the lane's own export is the top-level export
        "semantic": lane["semantic"],
        "lane": lane,
        "status": "fail" if (lane["status"] != "pass" or problems_top) else "pass",
        "top_level_problems": problems_top,
        "boundary": (
            "internal consistency of the vendored readiness packaging only. ready_for_human_review is "
            "reviewer-ready packaging — never approval, correctness, production or business adequacy, or "
            "semantic equivalence. Traceability coverage and mutation sensitivity are finite structural "
            "facts, never approval or correctness evidence. Open business decisions remain open."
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
        lane = report["lane"]
        print(f"payment-readiness live validation: {report['status']} (producer commit {report['producer_commit_consumed']})")
        print(f"  readiness observed: {lane.get('readiness_observed')} — pack cross-pin {lane.get('pack_cross_pin', {}).get('status')}")
        for p in lane.get("problems") or []:
            print(f"  problem: {p}")
        for p in report["top_level_problems"]:
            print(f"  problem: {p}")
        print(f"  boundary: {report['boundary']}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
