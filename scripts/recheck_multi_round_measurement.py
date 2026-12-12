#!/usr/bin/env python3
"""Independent consumer re-check of deterministic multi-round replacement-iteration measurement evidence (consumer-pilot#81).

The measurement evidence (mumei-agent#1594/#1595) is vendored under
``evidence/multi-round-measurement/`` at the producer commit recorded in
``PINNED_SOURCE.json``. This harness re-checks it consumer-side from first
principles — never executing producer scripts, never importing producer
validators, parsing artifacts as untrusted data only:

- vendored bytes match the vendoring record (fail-closed PINNED_SOURCE integrity)
- report schema and input digest binding: the fixture pin inside the report
  must match the vendored fixture bytes independently re-hashed
- per-series cross-checks independently recomputed: terminal states inside the
  canonical vocabulary, stop reasons inside the closed vocabulary, digest
  lineage anchors (v1's parent binds the initial draft digest; each committed
  version's parent binds the previously committed digest), the
  semantic/infrastructure/admission accounting partition recounted from
  round-level data — never trusted from producer totals
- burden coverage consistency: sparse burden must never present as an
  established complete series — per-version presence independently cross-checked
  against the established claim and the coverage block
- committed draft artifact references: stable relative paths, bytes present,
  sha256 binding, no path collisions (overwrite), dedup visibility in the
  burden denominator
- draft-content burden remains a sibling section — the report must not present
  a single summed process+draft burden score
- validator claims never assumed: series self-validation problems must be
  machine-visible; absence of evidence is reported as not_established, never zero

What this establishes: internal consistency and honest labeling of the producer
evidence pack only. Never approval, correctness, defect detection, semantic
equivalence, live-backend behavior, or specification adequacy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import evidence_containment

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "multi-round-measurement"

REPORT_SCHEMA = "mumei-audit-consumer-pilot.multi-round-measurement-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.multi-round-measurement-pin/v0"
PRODUCER_REPORT_SCHEMA = "mumei-agent.multi-round-fixture-measurement/v1"
PRODUCER_SERIES_SCHEMA = "mumei-agent.multi-round-measurement/v0"

FIXTURE_REL = "fixtures/multi_round_measurement_fixture.json"
REPORT_REL = "measurement-output/measurement_report.json"
ANALYSIS_DOC_REL = "docs/analysis/2026-12-04-multi-round-fixture-measurement.md"

# terminal states and stop reasons, independently restated consumer-side from
# the published semantics documents — never imported from producer code
CANONICAL_TERMINAL_STATES = frozenset({
    "draft_candidate_for_review", "human_decision_required", "no_progress",
    "solver_limitation", "input_not_established", "loop_bound_exhausted",
})
CLOSED_STOP_REASONS = frozenset({
    "terminal_state_final", "no_progress_stationary", "no_progress_cap",
    "input_not_established_cap", "backend_failure_cap", "malformed_output_cap",
    "loop_bound_exhausted", "admission_not_justified", "backend_not_configured",
    "generation_not_available",
})
INFRASTRUCTURE_GENERATION_OUTCOMES = frozenset({
    "backend_not_configured", "backend_failure", "malformed_or_schema_invalid_output",
})
RESOLVING_KINDS = frozenset({"resolve_contradiction", "resolve_vacuity"})
ACCOUNTING_PARTITIONS = ("semantic", "infrastructure", "admission_failures")

NEVER_ESTABLISHED = [
    "approval", "correctness", "defect_detection", "semantic_equivalence",
    "live_backend_behavior", "specification_adequacy",
]


def _is_hex64(v) -> bool:
    return isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)


def _is_hex40(v) -> bool:
    return isinstance(v, str) and len(v) == 40 and all(c in "0123456789abcdef" for c in v)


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


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_pinned_source(pin: object, bundle_root: Path) -> list[str]:
    problems: list[str] = []
    if not isinstance(pin, dict):
        return ["PINNED_SOURCE is not a JSON object — vendoring record malformed"]
    if pin.get("schema") != PIN_SCHEMA:
        problems.append("PINNED_SOURCE schema missing or unexpected")
    if pin.get("producer_repo") != "mumei-lang/mumei-agent":
        problems.append("PINNED_SOURCE producer_repo is not mumei-lang/mumei-agent — fixed-lane validation fails closed on any other repo identity")
    if not _is_hex40(pin.get("producer_commit")):
        problems.append("PINNED_SOURCE producer_commit missing or not 40 lowercase hex")
    files = pin.get("files")
    if not isinstance(files, list) or not files:
        problems.append("PINNED_SOURCE files missing or empty — nothing is pinned")
        return problems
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
            problems.append(f"PINNED_SOURCE {path}: sha256 missing or malformed")
        read_problems = evidence_containment.pin_read_problems(bundle_root, path)
        if read_problems:
            problems.extend(f"PINNED_SOURCE {path}: {rp}" for rp in read_problems)
            continue
        fpath = bundle_root / path
        if not fpath.is_file():
            problems.append(f"PINNED_SOURCE file missing: {path}")
            continue
        actual = fpath.read_bytes()
        if _is_hex64(digest) and _sha256_bytes(actual) != digest:
            problems.append(f"PINNED_SOURCE digest mismatch: {path} — vendored bytes diverge from the vendoring record")
        size = entry.get("bytes")
        if isinstance(size, int) and not isinstance(size, bool) and size >= 0 and len(actual) != size:
            problems.append(f"PINNED_SOURCE size mismatch: {path}")
    for required in (FIXTURE_REL, REPORT_REL, ANALYSIS_DOC_REL):
        if required not in recorded:
            problems.append(f"PINNED_SOURCE required entry omitted: {required}")
    return problems


def _kinds(candidates: object) -> set:
    if not isinstance(candidates, dict):
        return set()
    inner = candidates.get("candidates")
    if not isinstance(inner, list):
        return set()
    return {c.get("kind") for c in inner if isinstance(c, dict)}


def recheck_series(series: object, row_id: object, bundle_root: Path = BUNDLE) -> list[str]:
    """Independent per-series cross-checks. Everything recomputed from
    round-level data — producer totals are compared, never trusted."""
    problems: list[str] = []
    prefix = f"series {row_id!r}"
    if not isinstance(series, dict):
        return [f"{prefix}: not an object"]
    if series.get("schema") != PRODUCER_SERIES_SCHEMA:
        problems.append(f"{prefix}: schema mismatch — expected {PRODUCER_SERIES_SCHEMA}")
    stop = series.get("stop_reason")
    if stop not in CLOSED_STOP_REASONS:
        problems.append(f"{prefix}: stop_reason {stop!r} outside the closed vocabulary")
    rounds = series.get("rounds")
    if not isinstance(rounds, list):
        problems.append(f"{prefix}: rounds missing or not a list")
        return problems
    anchor = series.get("initial_draft_sha256")
    if not _is_hex64(anchor):
        problems.append(f"{prefix}: initial_draft_sha256 missing or malformed — the lineage anchor is mandatory")

    # --- lineage independently re-walked: committed versions chain by digest.
    # the first committed record per version is canonical; a second committed
    # record for one version is a lineage violation
    committed: dict[int, str] = {}
    for r in rounds:
        if not isinstance(r, dict):
            problems.append(f"{prefix}: round entry is not an object")
            continue
        if r.get("validation_outcome") != "validation_completed" or "draft_sha256" not in r:
            continue
        idx = r.get("version_index")
        if not isinstance(idx, int) or isinstance(idx, bool):
            problems.append(f"{prefix}: committed round missing integer version_index")
            continue
        if idx in committed:
            problems.append(f"{prefix}: version {idx} committed twice — lineage violation")
            continue
        committed[idx] = r["draft_sha256"]
        if not _is_hex64(r.get("draft_sha256")):
            problems.append(f"{prefix}: version {idx} draft_sha256 malformed")
        parent = r.get("parent_draft_sha256")
        if idx == 1:
            if parent != anchor:
                problems.append(f"{prefix}: version 1 parent digest does not bind the pinned initial draft anchor")
        elif isinstance(idx, int) and idx > 1:
            if idx - 1 not in committed:
                # the consumer never assumes sequential commitment — a version
                # whose predecessor never committed has no verifiable anchor
                problems.append(f"{prefix}: version {idx} committed but version {idx - 1} never did — lineage anchor unverifiable, never assumed")
            elif parent != committed[idx - 1]:
                problems.append(f"{prefix}: version {idx} parent digest does not bind version {idx - 1} — lineage gap")
    # terminal states are mandatory on completed validation — a missing or
    # null state is malformed input reading as a semantic outcome downstream,
    # and the consumer enforces this independently of the producer fixture validator
    for r in rounds:
        if isinstance(r, dict) and r.get("validation_outcome") == "validation_completed":
            ts = r.get("terminal_state")
            if ts is None:
                problems.append(f"{prefix}: validation_completed round missing terminal_state — malformed evidence must never read as a semantic outcome")
            elif ts not in CANONICAL_TERMINAL_STATES:
                problems.append(f"{prefix}: round terminal_state {ts!r} outside canonical vocabulary")

    # --- accounting partition independently recounted from round-level data.
    accounting = series.get("accounting")
    if not isinstance(accounting, dict):
        problems.append(f"{prefix}: accounting block missing — partition cannot be cross-checked")
    else:
        for key in ACCOUNTING_PARTITIONS:
            if key not in accounting:
                problems.append(f"{prefix}: accounting partition {key!r} missing")
        # infrastructure recount: generation outcomes in the infrastructure class
        infra_recount: dict[str, int] = {}
        semantic_recount: dict[str, int] = {}
        for r in rounds:
            if not isinstance(r, dict):
                continue
            gen = r.get("generation_outcome")
            if gen in INFRASTRUCTURE_GENERATION_OUTCOMES:
                infra_recount[gen] = infra_recount.get(gen, 0) + 1
            if r.get("validation_outcome") and r["validation_outcome"] != "validation_completed":
                key = r["validation_outcome"]
                infra_recount[key] = infra_recount.get(key, 0) + 1
            so = r.get("semantic_outcome")
            if so:
                # producer-side classify maps semantic outcomes to outcome
                # vocabulary; consumer recounts the raw semantic labels and
                # compares counts per family rather than trusting labels
                semantic_recount[so] = semantic_recount.get(so, 0) + 1
        infra_claimed = accounting.get("infrastructure") if isinstance(accounting.get("infrastructure"), dict) else {}
        for outcome, count in infra_recount.items():
            if infra_claimed.get(outcome) != count:
                problems.append(f"{prefix}: infrastructure accounting for {outcome!r} claims {infra_claimed.get(outcome)!r}, independently recounted {count}")
        claimed_semantic_total = sum(v for v in (accounting.get("semantic") or {}).values() if isinstance(v, int))
        recounted_semantic_total = sum(semantic_recount.values())
        if claimed_semantic_total != recounted_semantic_total:
            problems.append(f"{prefix}: semantic accounting total claims {claimed_semantic_total}, independently recounted {recounted_semantic_total}")
        # partition disjointness: no outcome key appears in two partitions
        seen_keys: dict[str, str] = {}
        for part in ACCOUNTING_PARTITIONS:
            block = accounting.get(part)
            if not isinstance(block, dict):
                continue
            for key in block:
                if key in seen_keys:
                    problems.append(f"{prefix}: outcome {key!r} double-counted across partitions {seen_keys[key]!r} and {part!r}")
                seen_keys[key] = part

    # --- burden coverage consistency: sparse must never read as complete.
    per_version = series.get("burden_per_version")
    established = series.get("burden_established")
    coverage = series.get("burden_coverage")
    burden_series = series.get("burden_series")
    if not isinstance(per_version, list):
        problems.append(f"{prefix}: burden_per_version missing — per-version presence/absence is mandatory ground truth")
    else:
        missing_versions = [e.get("version_index") for e in per_version if isinstance(e, dict) and e.get("burden") is None]
        numeric = [e.get("burden") for e in per_version if isinstance(e, dict) and isinstance(e.get("burden"), (int, float)) and not isinstance(e.get("burden"), bool)]
        if missing_versions and established is True:
            problems.append(f"{prefix}: burden_established contradicted by per-version absence at versions {missing_versions} — sparse coverage presented as complete")
        if isinstance(coverage, dict):
            claimed_missing = coverage.get("missing_versions")
            if isinstance(claimed_missing, list) and sorted(claimed_missing) != sorted(missing_versions):
                problems.append(f"{prefix}: coverage missing_versions {claimed_missing} contradicts per-version ground truth {missing_versions}")
            total = coverage.get("total_versions")
            if isinstance(total, int) and total != len(per_version):
                problems.append(f"{prefix}: coverage total_versions {total} contradicts per-version entries {len(per_version)}")
        else:
            problems.append(f"{prefix}: burden_coverage block missing — partial coverage must be machine-readable")
        if isinstance(burden_series, list):
            if missing_versions and len(burden_series) == len(per_version) and all(isinstance(x, (int, float)) for x in burden_series):
                problems.append(f"{prefix}: burden_series presents a full numeric series despite missing versions — sparse read as complete")
            # monotone check on the numeric series as presented
            for i in range(1, len(burden_series)):
                if isinstance(burden_series[i], (int, float)) and isinstance(burden_series[i - 1], (int, float)) and burden_series[i] < burden_series[i - 1]:
                    problems.append(f"{prefix}: burden decreased across the presented series — undercounting or illegitimate reset")
                    break
            if len(numeric) != len(burden_series):
                problems.append(f"{prefix}: burden_series length {len(burden_series)} contradicts numeric per-version count {len(numeric)}")

    # --- committed draft refs: stable paths, presence, digest binding, no collisions
    refs = series.get("committed_draft_refs")
    if refs is not None:
        if not isinstance(refs, list):
            problems.append(f"{prefix}: committed_draft_refs not a list")
        else:
            paths: set[str] = set()
            for entry in refs:
                if not isinstance(entry, dict):
                    problems.append(f"{prefix}: committed_draft_refs entry not an object")
                    continue
                ref = entry.get("ref")
                if not isinstance(ref, dict):
                    problems.append(f"{prefix}: committed draft ref malformed")
                    continue
                path = ref.get("path")
                sha = ref.get("sha256")
                if not _is_stable_relative_path(path):
                    problems.append(f"{prefix}: draft ref path {path!r} is not a stable relative reference")
                    continue
                if path in paths:
                    problems.append(f"{prefix}: duplicate artifact path {path!r} — overwrite collapses distinct versions")
                paths.add(path)
                if not _is_hex64(sha):
                    problems.append(f"{prefix}: draft ref sha256 malformed for {path}")
                # v0 artifact bytes must hash to the series lineage anchor —
                # the anchor is binding, not decoration
                fpath = bundle_root / "measurement-output" / path
                draft_read = evidence_containment.pin_read_problems(bundle_root / "measurement-output", path)
                if draft_read:
                    problems.extend(f"{prefix}: {rp}" for rp in draft_read)
                elif not fpath.is_file():
                    problems.append(f"{prefix}: referenced draft artifact missing: {path}")
                elif _is_hex64(sha) and _sha256_bytes(fpath.read_bytes()) != sha:
                    problems.append(f"{prefix}: draft artifact digest mismatch for {path} — reference does not bind the bytes")
                elif entry.get("version_index") == 0 and _is_hex64(anchor) and _sha256_bytes(fpath.read_bytes()) != anchor:
                    problems.append(f"{prefix}: v0 artifact bytes do not hash to the initial draft anchor — anchor/reference inconsistency")
    # series self-validation problems must be machine-visible, never assumed clean
    if "series_validation_problems" not in series:
        problems.append(f"{prefix}: series_validation_problems key absent — producer validator output must be machine-visible, never assumed")
    return problems


# --- v2 verifier provenance boundary (consumer-pilot#89) -------------------
# Independently reimplemented structural validation of epistemically typed
# verifier provenance (mumei-agent#1598/#1599). Never imports producer code:
# the canonical strings below are schema-contract constants the consumer pins
# for itself. Binary facts are established; the path-layout source commit is
# inference, never a trust root.

V2_PROVENANCE_SCHEMA = "mumei-agent.verifier-provenance/v2"
V2_INFERENCE_BASIS = "inferred_from_binary_path_layout"
V2_INFERENCE_CEILING = (
    "path-layout-derived inference: the commit was read from a git repository found by "
    "walking up from the binary's location — a copied binary inside a repository-shaped "
    "directory produces the same shape, so this value is a reproduction convenience only "
    "and never a verified trust root, never evidence the binary was built from this commit"
)
V2_ESTABLISHED_KEYS = frozenset({"mumei_bin_present", "mumei_bin_sha256", "mumei_bin_resolved_path"})
V2_INFERRED_KEYS = frozenset({"mumei_source_commit", "mumei_source_commit_basis", "inference_ceiling"})
V2_UPGRADED_TOKENS = ("verified", "trust_root", "trusted", "attested", "verified_source", "build_provenance")
# flat v1 keys that must never appear un-nested anymore
V1_FLAT_KEYS = frozenset({"mumei_bin_present", "mumei_bin_sha256", "mumei_bin_resolved_path", "mumei_source_commit"})


def validate_v2_provenance(prov: object, where: str) -> list[str]:
    """Fail-closed consumer-side structural validation of v2 provenance."""
    problems: list[str] = []
    if not isinstance(prov, dict):
        return [f"{where}: verifier_provenance is not an object"]
    if prov.get("epistemic_typing") != V2_PROVENANCE_SCHEMA:
        problems.append(f"{where}: epistemic_typing must be exactly {V2_PROVENANCE_SCHEMA} — flat/v1/untyped provenance rejected")
    established = prov.get("established")
    if not isinstance(established, dict):
        problems.append(f"{where}: established block missing — strong facts must be structurally separated from inference")
    else:
        missing = V2_ESTABLISHED_KEYS - established.keys()
        if missing:
            problems.append(f"{where}: established block missing keys {sorted(missing)}")
        if not isinstance(established.get("mumei_bin_present"), bool):
            problems.append(f"{where}: established.mumei_bin_present not a strict bool")
        sha = established.get("mumei_bin_sha256")
        if isinstance(sha, str) and not sha.startswith("not_established") and not _is_hex64(sha):
            problems.append(f"{where}: established.mumei_bin_sha256 must be lowercase 64-hex or honest not_established")
    inferred = prov.get("inferred")
    if not isinstance(inferred, dict):
        problems.append(f"{where}: inferred block missing — source metadata must never sit in the established tier")
    else:
        missing = V2_INFERRED_KEYS - inferred.keys()
        if missing:
            problems.append(f"{where}: inferred block missing keys {sorted(missing)}")
        if inferred.get("inference_ceiling") != V2_INFERENCE_CEILING:
            problems.append(f"{where}: inference_ceiling must be the exact pinned text — a weakened ceiling is structural failure")
        commit = inferred.get("mumei_source_commit")
        basis = inferred.get("mumei_source_commit_basis")
        if isinstance(commit, str) and _is_hex40(commit) and basis != V2_INFERENCE_BASIS:
            problems.append(
                f"{where}: concrete source commit without the exact inferred basis reads as a verified trust root — upgraded provenance rejected"
            )
        scan = str(basis) + str({k: v for k, v in inferred.items() if k not in V2_INFERRED_KEYS})
        for token in V2_UPGRADED_TOKENS:
            if token in scan:
                problems.append(f"{where}: upgraded provenance token {token!r} in inferred block — inference is never a trust root")
                break
    return problems


def scan_for_provenance(node: object, where: str, problems: list[str], count: list[int] | None = None) -> None:
    """Walk vendored bytes: every verifier_provenance block is validated as exact
    v2; every flat v1-shaped provenance is fail-closed. Absence is honest — this
    scan never fabricates presence. ``count`` (a one-element list) tallies the
    provenance blocks actually observed so callers can distinguish a finite
    negative observation (nothing malformed) from an established boundary."""
    if isinstance(node, dict):
        keys = set(node.keys())
        if "verifier_provenance" in keys:
            if count is not None:
                count[0] += 1
            problems.extend(validate_v2_provenance(node["verifier_provenance"], where))
        elif keys & {"mumei_bin_present", "mumei_bin_sha256"} or ("mumei_source_commit" in keys and "epistemic_typing" not in keys):
            problems.append(f"{where}: flat v1-shaped provenance keys present without v2 typing — schema drift / downgraded provenance rejected")
        for key, value in node.items():
            if key != "verifier_provenance":
                scan_for_provenance(value, f"{where}.{key}", problems, count)
    elif isinstance(node, list):
        for i, item in enumerate(node):
            scan_for_provenance(item, f"{where}[{i}]", problems, count)


def recheck_report(report: object, bundle_root: Path) -> tuple[list[str], dict]:
    problems: list[str] = []
    outcomes: dict = {}
    if not isinstance(report, dict):
        return ["report is not an object"], outcomes
    if report.get("schema") != PRODUCER_REPORT_SCHEMA:
        problems.append(f"report schema mismatch — expected {PRODUCER_REPORT_SCHEMA}")
    if report.get("overall") != "measured":
        problems.append(f"report overall {report.get('overall')!r} — a not_established producer report cannot be re-checked as measurement evidence")

    # input digest binding: fixture pin independently re-hashed against vendored bytes
    digests = report.get("input_digests")
    fixture_path = bundle_root / FIXTURE_REL
    if not isinstance(digests, dict) or not _is_hex64(digests.get("fixture_sha256")):
        problems.append("input_digests.fixture_sha256 missing or malformed — deterministic input binding is mandatory")
    elif evidence_containment.pin_read_problems(bundle_root, FIXTURE_REL):
        problems.extend(f"vendored fixture: {rp}" for rp in evidence_containment.pin_read_problems(bundle_root, FIXTURE_REL))
    elif not fixture_path.is_file():
        problems.append(f"vendored fixture missing: {FIXTURE_REL}")
    elif digests["fixture_sha256"] != _sha256_bytes(fixture_path.read_bytes()):
        problems.append("fixture digest mismatch — report input binding does not match the vendored fixture bytes")
    else:
        outcomes["fixture_input_binding"] = "established"

    rows = report.get("rows")
    if not isinstance(rows, list) or not rows:
        problems.append("report rows missing or empty")
    else:
        per_series = {}
        for entry in rows:
            if not isinstance(entry, dict):
                problems.append("row entry is not an object")
                continue
            row_id = entry.get("row_id")
            series_problems = recheck_series(entry.get("series"), row_id, bundle_root)
            problems.extend(series_problems)
            per_series[str(row_id)] = "not_established" if series_problems else "established"
        outcomes["per_series"] = per_series

    # burden sibling separation: draft-content burden must never merge into a
    # single summed score with process burden. the multi-round report carries
    # no process burden at all — any key presenting a combined total is fabrication
    burden = report.get("reviewer_burden")
    if not isinstance(burden, dict):
        problems.append("reviewer_burden section missing — draft-content burden evidence must be machine-readable")
    else:
        if burden.get("schema") != "mumei-agent.replacement-draft-burden/v1":
            problems.append("reviewer_burden schema unexpected")
        status = burden.get("status")
        denom = burden.get("denominator")
        if status == "established" and isinstance(denom, dict) and denom.get("drafts_resolved", 0) < denom.get("drafts_total", 1):
            problems.append("burden status established despite unresolved drafts — partial coverage presented as complete")
        outcomes["burden_status"] = status if isinstance(status, str) else "not_established"
    forbidden_combined = [k for k in report if isinstance(k, str) and ("combined" in k.lower() or "total_burden" in k.lower() or "summed" in k.lower())]
    if forbidden_combined:
        problems.append(f"report presents combined/summed burden keys {forbidden_combined} — process and draft burden must remain siblings, never one score")

    # evidence-absence honesty: additive applicability must never claim produced
    applicability = report.get("additive_evidence_applicability")
    # Canonical honesty contract (#90 review): in a deterministic replay pack the
    # only legal shape is the exact `not_applicable` label prefix followed by an
    # explanatory sentence. Meaning is never inferred from token substrings — a
    # value containing "produced" is rejected regardless of negation words, and a
    # value merely containing the substring "not_applicable" anywhere does not
    # qualify. This closes the laundering gap where
    # "not_applicable wording but produced anyway" passed both checks.
    not_applicable_prefix = "not_applicable"
    if isinstance(applicability, dict):
        for key, value in applicability.items():
            if isinstance(value, str) and "produced" in value.lower():
                problems.append(
                    f"additive evidence {key!r} contains 'produced' in a deterministic replay pack — fabricated evidence; "
                    "negation words never launder a produced claim"
                )
        for required_key in ("escape_evidence", "witness_evidence"):
            if required_key not in applicability:
                problems.append(
                    f"additive_evidence_applicability lacks {required_key!r} — absent escape/witness evidence must be explicitly "
                    "machine-readable as not_applicable, never silent (silence would read as zero, not absence)"
                )
                continue
            value = applicability.get(required_key)
            # canonical shape: exactly the label, or the label followed by whitespace
            # and an explanation — "not_applicable" as a mere substring anywhere, or
            # a glued-on suffix like "not_applicablex", never qualifies
            canonical = isinstance(value, str) and (
                value == not_applicable_prefix or value.startswith(not_applicable_prefix + " ")
            )
            if not canonical:
                problems.append(
                    f"additive evidence {required_key!r} is not the canonical not_applicable label — substring or paraphrase "
                    "never establishes honest absence in a deterministic replay pack"
                )
    else:
        problems.append("additive_evidence_applicability missing — absence of escape/witness evidence must be machine-readable, never silent")

    # v2 verifier provenance boundary: scan all vendored report bytes — any
    # provenance block present must be exact v2; flat v1 shapes are schema drift;
    # absence is honest (the replay path never executes a verifier)
    provenance_count = [0]
    problems_before_scan = len(problems)
    scan_for_provenance(report, "report", problems, provenance_count)
    scan_problems = len(problems) - problems_before_scan
    # epistemic separation (#90 review): "nothing malformed was found" over zero
    # observed provenance blocks is a finite negative observation, never an
    # established boundary — the vendored replay pack generates no verifier
    # provenance at all, so the honest outcome is not_applicable, separated from
    # both established (blocks present AND all valid) and not_established
    # (malformed provenance present)
    outcomes["provenance_present"] = provenance_count[0]
    if scan_problems:
        outcomes["provenance_boundary"] = "not_established"
    elif provenance_count[0] == 0:
        outcomes["provenance_boundary"] = "not_applicable"
    else:
        outcomes["provenance_boundary"] = "established"

    # forbidden positive claims across the whole report blob — verdict-position scan
    blob = json.dumps(report).lower()
    for token in ('"approved": true', '"correct": true', '"defect-free"', '"adopted": true', '"semantically_equivalent": true'):
        if token in blob:
            problems.append(f"forbidden positive claim {token!r} present in measurement evidence")

    # negative results machine-visible
    if not isinstance(report.get("negative_results"), list):
        problems.append("negative_results missing or not a list — negative results are evidence and must be machine-readable")
    else:
        outcomes["negative_results_count"] = len(report["negative_results"])
    if not isinstance(report.get("interpretation_ceiling"), str) or not report.get("interpretation_ceiling"):
        problems.append("interpretation_ceiling missing — the ceiling is part of the evidence")
    return problems, outcomes


def run_recheck(bundle_root: Path) -> dict:
    outcomes: dict = {"per_input": {}}
    problems: list[str] = []

    pin_path = bundle_root / "PINNED_SOURCE.json"
    contamination: list[str] = []
    symlink_hit = evidence_containment.reject_symlink_contamination(bundle_root, "bundle", contamination)
    evidence_containment.reject_non_regular_contamination(bundle_root, "bundle", contamination)
    if symlink_hit or contamination:
        return {
            "schema": REPORT_SCHEMA,
            "overall": "not_established",
            "reason": "bundle contamination — vendored evidence is never read: " + "; ".join(contamination[:5]),
        }
    pin_entry_read = evidence_containment.pin_read_problems(bundle_root, "PINNED_SOURCE.json")
    if pin_entry_read:
        return {
            "schema": REPORT_SCHEMA,
            "overall": "not_established",
            "reason": "PINNED_SOURCE.json unreadable fail-closed: " + "; ".join(pin_entry_read),
        }
    if not pin_path.is_file():
        return {
            "schema": REPORT_SCHEMA,
            "overall": "not_established",
            "reason": "PINNED_SOURCE.json missing — vendored evidence has no integrity record",
        }
    try:
        pin = json.loads(pin_path.read_text())
    except ValueError:
        return {"schema": REPORT_SCHEMA, "overall": "not_established", "reason": "PINNED_SOURCE.json malformed"}
    pin_problems = validate_pinned_source(pin, bundle_root)
    problems.extend(pin_problems)
    outcomes["per_input"]["pinned_source_integrity"] = "not_established" if pin_problems else "established"

    report_path = bundle_root / REPORT_REL
    report_read = evidence_containment.pin_read_problems(bundle_root, REPORT_REL)
    if report_read:
        problems.extend(f"measurement report: {rp}" for rp in report_read)
        outcomes["per_input"]["measurement_report"] = "not_established"
    elif not report_path.is_file():
        problems.append(f"measurement report missing: {REPORT_REL}")
        outcomes["per_input"]["measurement_report"] = "not_established"
    else:
        try:
            report = json.loads(report_path.read_text())
        except ValueError:
            report = None
            problems.append("measurement report is not valid JSON")
            outcomes["per_input"]["measurement_report"] = "not_established"
        if report is not None:
            report_problems, report_outcomes = recheck_report(report, bundle_root)
            problems.extend(report_problems)
            outcomes["per_input"]["measurement_report"] = "not_established" if report_problems else "established"
            outcomes.update(report_outcomes)

    # solver/verifier reproduction is honestly out of scope consumer-side:
    # the deterministic pack replays validation outcomes, so there is nothing
    # to reproduce — recorded as a limitation, never silently assumed
    limitations = [
        "verifier reproduction not_established — the deterministic pack replays validation outcomes rather than producing verifier-executed evidence; nothing verifier-side is reproducible or claimed consumer-side",
        "producer semantics conformance is cross-checked structurally (vocabulary, lineage, partition recount, burden consistency) — the consumer does not re-execute the producer measure_series implementation and never assumes its internal correctness beyond what round-level data establishes",
        "fixture realism is not established — the fixture is hand-authored to exercise stop rules, not benchmark-derived",
    ]
    return {
        "schema": REPORT_SCHEMA,
        "overall": "established" if not problems else "not_established",
        "problems": problems,
        "outcomes": outcomes,
        "never_established": NEVER_ESTABLISHED,
        "limitations": limitations,
        "boundary": (
            "this re-check establishes internal consistency and honest labeling of the vendored "
            "producer evidence pack only — never approval, correctness, defect detection, semantic "
            "equivalence, live-backend behavior, or specification adequacy; evidence absence is "
            "not_established, never zero"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit the machine-readable report")
    args = parser.parse_args()
    result = run_recheck(BUNDLE)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        if result["problems"]:
            for p in result["problems"]:
                print(f"PROBLEM: {p}", file=sys.stderr)
        print(f"overall: {result['overall']} ({len(result['problems'])} problems)")
    return 0 if result["overall"] == "established" else 1


if __name__ == "__main__":
    raise SystemExit(main())
