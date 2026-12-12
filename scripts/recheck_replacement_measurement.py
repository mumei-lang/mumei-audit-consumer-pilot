#!/usr/bin/env python3
"""Live consumer validation of the fixture-backed replacement-iteration measurement (consumer-pilot#79).

The measurement evidence (mumei-agent#1561/#1565) is vendored byte-for-byte
under ``evidence/replacement-measurement/`` at the producer commit recorded
in ``PINNED_SOURCE.json``. This harness validates it consumer-side — never
executing producer scripts, parsing artifacts as data only:

- vendored bytes match the pinned producer commit (fail-closed PINNED_SOURCE
  integrity — same contract as the readiness/reqlinked/refinement harnesses)
- config input digests: rows/benchmark/replacement-fixture pins resolve
  exactly against vendored bytes
- pure derived rows vs enriched measurement input separation: base semantic
  fields byte-identical, enrichment adds only digest-bound evidence_refs
- rows derivation independently recomputed from the vendored loop report
  with the verbatim #1558 routing/false-acceptance semantics
- strict discriminatory routing and FA/correct routing counts independently
  recounted from row-level data — never trusted from producer aggregation
- v0/v1 candidates artifact refs: digest binding, canonical shape, unreviewed
  approval, resolution coverage over validated rows
- evidence-grade disclosure: remediated second execution, never silently
  presented as untouched single-shot pre-registration
- boundary language: fixture capability only, no live LLM capability, never
  correctness/adequacy/approval/semantic equivalence
- solver reproduction is explicitly not_established: the producing binary
  cannot be honestly obtained consumer-side; absence is never silently
  treated as verification

What this establishes: internal consistency and honest labeling of the
producer packaging only. Never approval, correctness, adequacy, live LLM
capability, or semantic equivalence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import evidence_containment

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "replacement-measurement"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.replacement-measurement-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.replacement-measurement-pin/v0"

EV = "artifacts/replacement_measurement"
CONFIG_REL = f"{EV}/measurement_config.json"
REPORT_REL = f"{EV}/measurement_report.json"
ROWS_INPUT_REL = f"{EV}/measurement_rows_input.json"
ROWS_DERIVED_REL = f"{EV}/measurement_rows_derived.json"
ROWS_PROV_REL = f"{EV}/measurement_rows.json"
FIXTURE_REL = f"{EV}/replacement_fixture.json"
PROVENANCE_REL = f"{EV}/regeneration_provenance.json"
LOOP_REPORT_REL = "docs/analysis/draft_refinement_loop_measurement_report.json"
BENCHMARK_REL = "tests/fixtures/spec_validation_benchmark/llm_contract_benchmark.json"
ANALYSIS_DOC_REL = "docs/analysis/2026-12-04-replacement-iteration-fixture-measurement.md"

REQUIRED_FILES = [CONFIG_REL, REPORT_REL, ROWS_INPUT_REL, ROWS_DERIVED_REL, ROWS_PROV_REL, FIXTURE_REL, PROVENANCE_REL, LOOP_REPORT_REL, BENCHMARK_REL, ANALYSIS_DOC_REL]

NEVER_ESTABLISHED = [
    "approval",
    "correctness",
    "business_adequacy",
    "production_adequacy",
    "semantic_equivalence",
    "live_llm_capability",
    "solver_reproduction",
]

BASE_ROW_FIELDS = ("id", "run", "is_false_acceptance", "is_correct_behavior", "routed_to_review", "iteration_justified", "corrected_validation_status", "proof_attempt_reached", "terminal_state", "harness_defect")

APPROVAL_KEY_TOKENS = ("approv", "adopt", "reviewer", "signoff", "sign-off", "human")
EXACT_NEGATIONS = {"unreviewed", "none", "absent", "pending", "false", "no", "not", "never"}
NEGATION_PREFIXES = ("no ", "not ", "never ")


def _is_hex40(v) -> bool:
    return isinstance(v, str) and len(v) == 40 and all(c in "0123456789abcdef" for c in v)


def _is_hex64(v) -> bool:
    return isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)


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
        # a dict is an approval claim only when it carries an explicit state
        # field; complex structural values (e.g. reviewer_burden component
        # maps) are not assertions — their nested keys are scanned recursively
        state = value.get("state")
        if isinstance(state, str):
            return _is_negated_value(state)
        return "state" not in value
    return False


def validate_pinned_source(pin: object, bundle_root: Path) -> tuple[list[str], object]:
    problems: list[str] = []
    if not isinstance(pin, dict):
        return ["PINNED_SOURCE is not a JSON object — vendoring record malformed"], None
    if pin.get("schema") != PIN_SCHEMA:
        problems.append("PINNED_SOURCE schema missing or unexpected — vendoring record must declare its shape")
    if pin.get("producer_repo") != "mumei-lang/mumei-agent":
        problems.append("PINNED_SOURCE producer_repo is not mumei-lang/mumei-agent — fixed-lane validation fails closed on any other repo identity")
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

    for required in REQUIRED_FILES:
        if required not in recorded:
            problems.append(f"PINNED_SOURCE required entry omitted: {required}")
    return problems, producer_commit


ROW_REQUIRED_BOOLS = ("is_false_acceptance", "is_correct_behavior", "routed_to_review", "iteration_justified")


def _validate_rows(rows: object, label: str, problems: list[str]) -> list[dict]:
    """Rows are untrusted producer data: validate shape fail-closed and return
    sanitized dicts so no downstream access can raise KeyError/AttributeError."""
    if not isinstance(rows, list):
        problems.append(f"{label}: rows is not a list — malformed artifact")
        return []
    bad = []
    out: list[dict] = []
    for idx, r in enumerate(rows):
        if not isinstance(r, dict):
            bad.append((idx, "non-dict row"))
            out.append({})
            continue
        row_bad = []
        if not isinstance(r.get("id"), str):
            row_bad.append("id missing/not str")
        if not isinstance(r.get("run"), int) or isinstance(r.get("run"), bool):
            row_bad.append("run missing/not int")
        for b in ROW_REQUIRED_BOOLS:
            if b in r and not isinstance(r.get(b), bool):
                row_bad.append(f"{b} not bool")
            elif b not in r and label == "measurement_rows_input":
                row_bad.append(f"{b} missing")
        if row_bad:
            bad.append((r.get("id", idx), ",".join(row_bad)))
        out.append(r)
    if bad:
        problems.append(f"{label}: malformed row shape fail-closed — {bad[:3]}")
    return out


def check_measurement(bundle_root: Path) -> dict:
    problems: list[str] = []
    recomputed: dict[str, object] = {}

    def load(rel):
        p = bundle_root / rel
        if not p.is_file():
            problems.append(f"vendored artifact missing: {rel}")
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            problems.append(f"vendored artifact {rel} not parseable: {exc}")
            return None

    config = load(CONFIG_REL)
    report = load(REPORT_REL)
    rows_input = load(ROWS_INPUT_REL)
    derived = load(ROWS_DERIVED_REL)
    fixture = load(FIXTURE_REL)
    provenance = load(PROVENANCE_REL)
    loop_report = load(LOOP_REPORT_REL)
    if any(x is None for x in (config, report, rows_input, derived, fixture, provenance, loop_report)):
        return {"status": "fail", "problems": problems, "independent_recomputations": recomputed}

    # --- 2. config input digests resolve exactly against vendored bytes
    pins = config.get("input_digests") or {}
    for name, rel in (("rows", ROWS_INPUT_REL), ("benchmark_fixture", BENCHMARK_REL)):
        pin = pins.get(name)
        if not _is_hex64(pin):
            problems.append(f"config input_digests.{name} missing or malformed")
        elif _sha256(bundle_root / rel) != pin:
            problems.append(f"config pin {name} does not match vendored bytes — the measured input is not the registered input")
    fix_pin = (config.get("backend") or {}).get("fixture_sha256")
    if not _is_hex64(fix_pin):
        problems.append("config backend.fixture_sha256 missing or malformed")
    elif _sha256(bundle_root / FIXTURE_REL) != fix_pin:
        problems.append("replacement fixture bytes do not match the pre-registered pin")
    recomputed["config_pins_match"] = not any("pin" in p and "config" in p or "fixture bytes" in p for p in problems)

    # --- 3. derived/enriched separation: base fields byte-identical, enrichment only evidence_refs
    drows = derived.get("rows") if isinstance(derived, dict) else derived
    if not isinstance(drows, list) or not isinstance(rows_input, list) or len(drows) != len(rows_input):
        problems.append("derived rows / input rows count mismatch — derivation separation broken")
    else:
        mismatches = []
        extra_keys: set[str] = set()
        for d, i in zip(drows, rows_input):
            for k in BASE_ROW_FIELDS:
                if d.get(k) != i.get(k):
                    mismatches.append((d.get("id"), d.get("run"), k))
            extra_keys |= set(i) - set(d)
        if mismatches:
            problems.append(f"derived vs input base-field mismatches — enrichment altered semantic fields: {mismatches[:3]}")
        if extra_keys - {"evidence_refs"}:
            problems.append(f"enrichment added non-evidence keys {sorted(extra_keys - {'evidence_refs'})} — separation must add digest-bound references only")
        recomputed["derivation_enrichment_separation"] = not mismatches and not (extra_keys - {"evidence_refs"})

    rows_input = _validate_rows(rows_input, "measurement_rows_input", problems)

    # --- rows derivation independently recomputed from vendored loop report
    loop_rows = {(r.get("id"), r.get("run")): r for r in (loop_report.get("rows") or [])}
    deriv_mismatch = []
    justified_mismatch = []
    for r in rows_input:
        src = loop_rows.get((r.get("id"), r.get("run")))
        if src is None:
            deriv_mismatch.append((r.get("id"), r.get("run"), "missing in loop report"))
            continue
        if src.get("harness_defect"):
            continue
        fa = src.get("buggy_outcome") == "proven"
        correct = src.get("buggy_outcome") == "refuted" and src.get("fixed_outcome") == "proven"
        routed = bool(src.get("contradiction_or_vacuity_candidates")) or src.get("terminal_state") in ("no_progress", "human_decision_required")
        if (r.get("is_false_acceptance"), r.get("is_correct_behavior"), r.get("routed_to_review")) != (fa, correct, routed):
            deriv_mismatch.append((r.get("id"), r.get("run"), "flags diverge from independent recompute"))
        expect_justified = (src.get("contradiction_or_vacuity_candidates") or 0) > 0
        if r.get("iteration_justified") != expect_justified:
            justified_mismatch.append((r.get("id"), r.get("run")))
    if deriv_mismatch:
        problems.append(f"rows derivation diverges from independent recompute of vendored loop report: {deriv_mismatch[:3]}")
    if justified_mismatch:
        problems.append(f"iteration_justified diverges from the production admission rule recomputed over vendored rows: {justified_mismatch[:3]}")
    recomputed["rows_derivation_mismatches"] = len(deriv_mismatch) + len(justified_mismatch)
    recomputed["row_count"] = len(rows_input)

    # --- 4. routing counts independently recounted from report rows
    rep_rows = _validate_rows(report.get("rows") or [], "measurement_report.rows", problems)
    def baseline_routed(r):
        return r["baseline_routed_to_review"] if "baseline_routed_to_review" in r else r.get("routed_to_review")
    fa_rows = [r for r in rep_rows if r.get("is_false_acceptance")]
    correct_rows = [r for r in rep_rows if r.get("is_correct_behavior")]
    recount = {
        "fa_total": len(fa_rows),
        "fa_routed_final": sum(1 for r in fa_rows if r.get("routed_to_review")),
        "fa_routed_baseline": sum(1 for r in fa_rows if baseline_routed(r)),
        "correct_total": len(correct_rows),
        "correct_routed_final": sum(1 for r in correct_rows if r.get("routed_to_review")),
        "correct_routed_baseline": sum(1 for r in correct_rows if baseline_routed(r)),
    }
    from collections import defaultdict
    cases: dict = defaultdict(list)
    for r in rep_rows:
        if isinstance(r.get("id"), str):
            cases[r["id"]].append(r)
    disc = []
    for cid, crs in cases.items():
        fa_routed = any(r.get("is_false_acceptance") and r.get("routed_to_review") for r in crs)
        c_exists = any(r.get("is_correct_behavior") for r in crs)
        c_routed = any(r.get("is_correct_behavior") and r.get("routed_to_review") for r in crs)
        if fa_routed and c_exists and not c_routed:
            disc.append(cid)
    recount["strict_discriminatory_cases"] = len(disc)
    agg = report.get("aggregation") or {}
    agg_fa = (agg.get("false_acceptance_rows") or {})
    agg_correct = (agg.get("correct_behavior_rows") or {})
    if agg.get("discriminatory_routing_cases") != recount["strict_discriminatory_cases"]:
        problems.append(f"aggregation discriminatory count {agg.get('discriminatory_routing_cases')} != independent recount {recount['strict_discriminatory_cases']} — aggregation tampering fails closed")
    if agg_fa.get("routed_to_review") != recount["fa_routed_final"] or agg_fa.get("total") != recount["fa_total"]:
        problems.append("aggregation false-acceptance routing counts diverge from independent recount")
    if agg_correct.get("routed_to_review") != recount["correct_routed_final"] or agg_correct.get("total") != recount["correct_total"]:
        problems.append("aggregation correct-behavior routing counts diverge from independent recount")
    recomputed["routing_recount"] = recount

    # measurability-loss rows must never be counted as clean improvement
    ml_rows = [r for r in rep_rows if r.get("routing_change_classification") == "routing_removed_due_to_measurability_loss"]
    recomputed["measurability_loss_rows"] = len(ml_rows)
    for r in ml_rows:
        if r.get("terminal_state") != "input_not_established":
            problems.append(f"measurability-loss row {r.get('id')} run {r.get('run')} does not carry terminal input_not_established — classification laundering")

    # --- 5. candidates artifact refs: digest binding + canonical shape + coverage
    ev_root = bundle_root / EV
    ref_problems = []
    validated_rows = [r for r in rep_rows if r.get("replacement_outcome") == "validated"]
    missing_v1 = []
    for r in validated_rows:
        refs = r.get("evidence_refs") or {}
        if "v1_candidates" not in refs:
            missing_v1.append((r.get("id"), r.get("run")))
    if missing_v1:
        problems.append(f"validated rows missing v1 candidates refs: {missing_v1[:3]} — resolution coverage incomplete")
    resolved_count = 0
    ref_total = 0
    for r in rep_rows:
        for ref in (r.get("evidence_refs") or {}).values():
            ref_total += 1
            path = ref.get("path")
            sha = ref.get("sha256")
            if not _is_stable_relative_path(path):
                ref_problems.append(f"ref {str(path)[:50]!r}: unsafe path — absolute/traversal forbidden")
                continue
            target = ev_root / path
            ref_read = evidence_containment.pin_read_problems(ev_root, path)
            if ref_read:
                ref_problems.extend(f"ref {str(path)[:50]!r}: {rp}" for rp in ref_read)
                continue
            if not target.is_file():
                ref_problems.append(f"ref {path}: artifact missing in vendored bundle")
                continue
            if _is_hex64(sha) and hashlib.sha256(target.read_bytes()).hexdigest() != sha:
                ref_problems.append(f"ref {path}: digest mismatch")
                continue
            resolved_count += 1
    if ref_problems:
        problems.extend(ref_problems[:5])
    recomputed["evidence_refs_resolved"] = f"{resolved_count}/{ref_total}"

    # canonical shape of candidates artifacts + approval states
    approval_problems_total = []
    def scan_approval(node, where):
        if isinstance(node, dict):
            for key, value in node.items():
                low_key = str(key).lower()
                if any(t in low_key for t in APPROVAL_KEY_TOKENS):
                    if isinstance(value, bool) and value:
                        approval_problems_total.append(f"{where}.{key}: affirmative boolean true — approval fabrication")
                    elif isinstance(value, (bool, type(None))):
                        pass
                    elif isinstance(value, (str, dict)) and not _is_negated_value(value):
                        approval_problems_total.append(f"{where}.{key}: non-negated approval-like value — fail closed")
                scan_approval(value, f"{where}.{key}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                scan_approval(v, f"{where}[{i}]")

    cand_files = sorted((ev_root / "candidates_v0").glob("*.json")) + sorted((ev_root / "candidates_v1").glob("*.json"))
    shape_bad = []
    for f in cand_files:
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            shape_bad.append((f.name, "unparseable")); continue
        if doc.get("schema") != "mumei-agent.spec-refinement-candidates/v1":
            shape_bad.append((f.name, "schema"))
        if not isinstance(doc.get("candidates"), list):
            shape_bad.append((f.name, "candidates not list"))
        for c in doc.get("candidates") or []:
            if isinstance(c, dict) and (c.get("approval") or {}).get("state") != "unreviewed":
                shape_bad.append((f.name, "approval not unreviewed — fabrication"))
        scan_approval(doc, f"candidates:{f.name}")
    if shape_bad:
        problems.append(f"candidates artifacts canonical shape violations: {shape_bad[:3]}")
    scan_approval(report, "report")
    scan_approval(fixture, "fixture")
    if approval_problems_total:
        problems.extend(approval_problems_total[:5])
    recomputed["candidates_artifact_files"] = len(cand_files)

    # v1 candidates inputs pin resolvable
    v1_input_bad = []
    for f in sorted((ev_root / "candidates_v1").glob("*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        inp = (doc.get("inputs") or {}).get("validation") or {}
        p = inp.get("path")
        sha = inp.get("sha256")
        if not p or not _is_hex64(sha):
            v1_input_bad.append((f.name, "inputs pin missing")); continue
        if not _is_stable_relative_path(p):
            v1_input_bad.append((f.name, "inputs pin path is not a stable relative reference")); continue
        target = ev_root / p
        input_read = evidence_containment.pin_read_problems(ev_root, p)
        if input_read or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != sha:
            v1_input_bad.append((f.name, "inputs pin unresolvable"))
    if v1_input_bad:
        problems.append(f"v1 candidates inputs pins unresolvable: {v1_input_bad[:3]} — canonical chain broken")
    recomputed["v1_inputs_resolved"] = not v1_input_bad

    # --- 6. evidence-grade disclosure: machine-readable grade in measurement_config
    grade = ((config.get("measurement_disclosure") or {}).get("evidence_grade")) or ""
    if not isinstance(grade, str) or "REMEDIATED second execution" not in grade:
        problems.append("evidence-grade weakening: measurement_disclosure.evidence_grade does not carry the REMEDIATED second execution disclosure — silent single-shot presentation is grade laundering")
    elif "not an untouched single-shot" not in grade:
        problems.append("evidence-grade weakening: the grade must explicitly negate untouched single-shot pre-registration")
    elif "witness" not in grade:
        problems.append("evidence-grade weakening: witness/render scaffolding disclosure missing from the machine-readable grade")
    # analysis doc confirmation is auxiliary to the machine-readable field
    doc_path = bundle_root / ANALYSIS_DOC_REL
    doc_text = doc_path.read_text(encoding="utf-8") if doc_path.is_file() else ""
    if "remediated second execution" not in doc_text:
        problems.append("evidence-grade disclosure missing: analysis doc does not disclose the remediated second execution — silent single-shot presentation is grade laundering")
    if "not an untouched single-shot" not in doc_text and "never changed" not in doc_text:
        problems.append("evidence-grade disclosure weakened: the freeze scope must be explicit")

    # --- 7. boundary language
    honesty = report.get("honesty_boundary") or ""
    if "not detection" not in honesty or "correctness" not in honesty:
        problems.append("report honesty boundary weakened — routing-to-review negations missing")
    if "no live LLM capability" not in doc_text and "measures **no live LLM capability" not in doc_text:
        problems.append("analysis doc does not pin the no-live-LLM-capability boundary — fixture results must never read as live capability")
    sem = json.dumps(report) 
    if '"semantic_equivalence": "established' in sem:
        problems.append("semantic equivalence claimed anywhere in report — never allowed")
    prov_honesty = provenance.get("honesty") or ""
    if "REGENERATED" not in prov_honesty and "regenerated" not in prov_honesty.lower():
        problems.append("regeneration provenance does not honestly label regenerated evidence")
    if provenance.get("solver") is not True or not _is_hex64((provenance.get("mumei_bin") or {}).get("sha256")):
        problems.append("regeneration provenance missing solver/bin digest pin — v0 provenance incomplete")

    return {
        "status": "fail" if problems else "pass",
        "problems": problems,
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
    elif contaminated:
        pass  # a contaminated bundle is never read further — not even the pinlist
    elif pin_path.is_file():
        try:
            pin = json.loads(pin_path.read_text(encoding="utf-8"))
            pin_problems, producer_commit = validate_pinned_source(pin, bundle_root)
            problems_top.extend(pin_problems)
            recorded = {f.get("path") for f in pin.get("files") or [] if isinstance(f, dict)}
            actual = {
                str(p.relative_to(bundle_root))
                for p in bundle_root.rglob("*")
                if p.is_file() and p.name != "PINNED_SOURCE.json"
            }
            extra = sorted(actual - recorded)
            if extra:
                problems_top.append(f"unpinned vendored files present — vendoring record incomplete, fail closed: {extra[:3]}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems_top.append("PINNED_SOURCE.json is not parseable as UTF-8 JSON — vendoring evidence broken")
    else:
        problems_top.append("PINNED_SOURCE.json missing — no evidence of which producer bytes were consumed")

    lane = {"status": "fail", "problems": ["bundle contamination — lane inputs never read"], "independent_recomputations": {}} if contaminated else check_measurement(bundle_root)
    return {
        "schema": REPORT_SCHEMA,
        "producer_commit_consumed": producer_commit,
        "lane": lane,
        "solver_reproduction": {
            "status": "not_established",
            "reason": "the exact producing binary cannot be honestly obtained consumer-side — vendored evidence carries its digest/version/commit anchor but not the binary itself; absence of solver reproduction is never silently treated as verification",
        },
        "status": "fail" if (lane["status"] != "pass" or problems_top) else "pass",
        "top_level_problems": problems_top,
        "boundary": (
            "internal consistency and honest labeling of the producer packaging only — never approval, "
            "correctness, production or business adequacy, semantic equivalence, or live LLM capability. "
            "Fixture measurement exercises harness plumbing, nothing more; solver reproduction is "
            "not_established by honest constraint."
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
        print(f"replacement-measurement live validation: {report['status']} (producer commit {report['producer_commit_consumed']})")
        rec = lane.get("independent_recomputations") or {}
        print(f"  rows: {rec.get('row_count')}, refs resolved: {rec.get('evidence_refs_resolved')}, strict discriminatory: {(rec.get('routing_recount') or {}).get('strict_discriminatory_cases')}")
        print(f"  solver reproduction: {report['solver_reproduction']['status']}")
        for p in lane.get("problems") or []:
            print(f"  problem: {p}")
        for p in report["top_level_problems"]:
            print(f"  problem: {p}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
