#!/usr/bin/env python3
"""Independent consumer re-check of migration trust reports (consumer-pilot#99).

The producer-side migration trust report (mumei-demo#557) is producer-authored
packaging. This lane never trusts it: the consumer re-derives the entire
deterministic report wholesale from the vendored migration evidence bytes —
digest edge outcomes, artifact id/path bindings, presence floor, open-row
packet coverage, semantic layer classification, by_class counters and the
links-not-established vocabulary — and compares the re-derived lanes against
the vendored producer report by object equality. Any drift between what the
producer claims and what the evidence actually pins fails closed.

Consumer independence discipline:

- The taxonomy is pinned HERE, consumer-side, as values — never imported
  from or executed out of the producer repository. Taxonomy drift on either
  side is a mismatch and fails closed.
- Producer scripts are never imported or executed. The vendored
  scripts/*.py bytes exist only because a pack digest pins them as data.
- Where the schema-v0 report is deterministic (the successful case), object
  equality is exact. Anything the consumer cannot recompute is a problem,
  never a skip.
- The consumer never accepts producer-declared evidence. Even if the
  vendored report records a producer-side opt-in, that opt-in binds nothing
  consumer-side — it is reported as a producer claim, never adopted.
- Nothing here upgrades readiness, approval, correctness, adequacy or
  semantic equivalence. The re-check establishes internal consistency and
  honest labeling of the trust report only.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_containment
import recheck_decision_packets as rdp

BUNDLE = Path(__file__).resolve().parents[1] / "evidence" / "migration-trust-report"
REPORT_SCHEMA = "mumei-audit-consumer-pilot.migration-trust-report-recheck/v0"
PIN_SCHEMA = "mumei-audit-consumer-pilot.migration-trust-report-pin/v0"
TRUST_SCHEMA = "mumei-demo.migration-trust-report/v0"

# the trust boundary text is deterministic producer output — the consumer pins
# the exact wording because a weakened or strengthened boundary changes what
# the report means; prose drift is taxonomy drift and fails closed
EXPECTED_TRUST_BOUNDARY = (
    "migration trust reporting is additive and report-only — it never replaces the readiness "
    "validators or the consumer-pilot re-checks, and it never establishes approval, correctness, "
    "production or business adequacy, or host semantic equivalence. Cryptographic chain integrity "
    "and semantic chain correctness are different things: digest edges establish which bytes the "
    "evidence is about; the semantic edge class caps what those bytes can mean. Finite observations "
    "stay finite; producer-declared verdicts stay producer-declared; assumed correspondences stay "
    "assumed without an explicit recorded consumer opt-in."
)
LANES = ("real_migration_easter3", "real_migration_ymd2ord", "real_migration_payment_ledger")

# ---------------------------------------------------------------------------
# Consumer-pinned taxonomy. These values mirror the public evidence-edge
# vocabulary; they are pinned here, consumer-side, and never imported from
# the producer. Drift on either side is a re-derivation mismatch.
# ---------------------------------------------------------------------------
CONTENT_IDENTITY = "content_identity"
SEMANTIC_EQUALITY = "semantic_equality"
TRANSLATION_VALIDATION = "translation_validation"
FINITE_OBSERVATION = "finite_observation"
PRODUCER_DECLARED = "producer_declared"
ASSUMED_CORRESPONDENCE = "assumed_correspondence"
UNSUPPORTED = "unsupported"
NOT_ESTABLISHED = "not_established"

EDGE_CLASSES = {
    CONTENT_IDENTITY, SEMANTIC_EQUALITY, TRANSLATION_VALIDATION, FINITE_OBSERVATION,
    PRODUCER_DECLARED, ASSUMED_CORRESPONDENCE, UNSUPPORTED, NOT_ESTABLISHED,
}
INDEPENDENTLY_ESTABLISHED_CLASSES = {CONTENT_IDENTITY, SEMANTIC_EQUALITY, TRANSLATION_VALIDATION, FINITE_OBSERVATION}

CANONICAL_INPUT_KEYS = {
    "mutation_controls",
    "refinement_candidates",
    "requirements",
    "traceability",
    "validation_reqlinked",
}

CHAIN_EDGE_REGISTRY = {
    "candidates_pin_validation",
    "traceability_pin_requirements",
    "validation_provenance_pin_original",
    "pack_crosslink_readiness_report",
    "pack_artifact_digest",
}

SEMANTIC_EDGE_CLASSES = {
    "readiness_verdict": PRODUCER_DECLARED,
    "approval_surfaces": PRODUCER_DECLARED,
    "requirement_classification": PRODUCER_DECLARED,
    "requirements_content": PRODUCER_DECLARED,
    "decision_packet_content": PRODUCER_DECLARED,
    "provenance_record": PRODUCER_DECLARED,
    "fixture_documentation": PRODUCER_DECLARED,
    "refinement_candidates_content": PRODUCER_DECLARED,
    "spec_quality_producer": PRODUCER_DECLARED,
    "validation_verdicts": PRODUCER_DECLARED,
    "verified_contract_verdict": PRODUCER_DECLARED,
    "mutation_control_observations": FINITE_OBSERVATION,
    "host_observations": FINITE_OBSERVATION,
    "refinement_review_record": PRODUCER_DECLARED,
    "traceability_correspondence": ASSUMED_CORRESPONDENCE,
}

ARTIFACT_KIND_PATTERNS = {
    "readiness_report": "readiness_verdict",
    "requirements_artifact": "requirements_content",
    "mutation_control_matrix": "mutation_control_observations",
    "spec_validation_current": "validation_verdicts",
    "spec_validation_current_reqlinked": "validation_verdicts",
    "spec_validation_before_epoch_refinement": "validation_verdicts",
    "spec_validation_after_epoch_refinement": "validation_verdicts",
    "spec_validation_after_epoch_refinement_reqlinked": "validation_verdicts",
    "spec_refinement_candidates": "refinement_candidates_content",
    "curated_traceability": "traceability_correspondence",
    "agent_fixture_traceability": "traceability_correspondence",
    "verified_contract": "verified_contract_verdict",
    "fixture_documentation": "fixture_documentation",
    "epoch_ordinal_refinement_review": "refinement_review_record",
    "epoch_refinement_before_traceability": "traceability_correspondence",
    "agent_traceability_after_epoch_refinement": "traceability_correspondence",
    "template_split_cents_provenance": "provenance_record",
    "generated_weak_true_true_provenance": "provenance_record",
    "agent_spec_quality_producer": "spec_quality_producer",
    "decision_packet_*": "decision_packet_content",
}

ARTIFACT_PATH_RULES = {
    "readiness_report": ("exact", "scenarios/{lane}/readiness_report.json"),
    "requirements_artifact": ("exact", "scenarios/{lane}/requirements.json"),
    "mutation_control_matrix": ("exact", "scenarios/{lane}/mutation_controls.json"),
    "spec_refinement_candidates": ("exact", "scenarios/{lane}/spec_refinement_candidates.json"),
    "curated_traceability": ("exact", "scenarios/{lane}/agent_traceability.json"),
    "agent_fixture_traceability": ("exact", "scenarios/{lane}/agent_traceability.json"),
    "epoch_refinement_before_traceability": ("exact", "scenarios/{lane}/agent_traceability_before_epoch_refinement.json"),
    "agent_traceability_after_epoch_refinement": ("exact", "scenarios/{lane}/agent_traceability_after_epoch_refinement.json"),
    "epoch_ordinal_refinement_review": ("exact", "scenarios/{lane}/epoch_ordinal_refinement_review.json"),
    "fixture_documentation": ("exact", "scenarios/{lane}/README.md"),
    "generated_weak_true_true_provenance": ("exact", "scenarios/{lane}/generated_weak_true_true.mm"),
    "template_split_cents_provenance": ("exact", "scenarios/{lane}/template_split_cents_provenance.mm"),
    "spec_validation_current": ("exact", "scenarios/{lane}/spec_validation_current.json"),
    "spec_validation_current_reqlinked": ("exact", "scenarios/{lane}/spec_validation_current_reqlinked.json"),
    "spec_validation_before_epoch_refinement": ("exact", "scenarios/{lane}/spec_validation_before_epoch_refinement.json"),
    "spec_validation_after_epoch_refinement": ("exact", "scenarios/{lane}/spec_validation_after_epoch_refinement.json"),
    "spec_validation_after_epoch_refinement_reqlinked": ("exact", "scenarios/{lane}/spec_validation_after_epoch_refinement_reqlinked.json"),
    "verified_contract": ("lane_glob", "mumei/*.mm"),
    "agent_spec_quality_producer": ("producer_script_exception", "scripts/*.py"),
    "decision_packet_*": ("exact", "scenarios/{lane}/decision_packets/{suffix}.json"),
}

INPUT_PACK_BINDINGS = {
    "requirements": ("requirements_artifact",),
    "mutation_controls": ("mutation_control_matrix",),
    "refinement_candidates": ("spec_refinement_candidates",),
    "traceability": ("curated_traceability", "agent_fixture_traceability"),
    "validation_reqlinked": ("spec_validation_current_reqlinked", "spec_validation_after_epoch_refinement_reqlinked"),
}

LINKS_NOT_ESTABLISHED = {
    "host_semantic_equivalence": NOT_ESTABLISHED,
    "approval_or_human_review": NOT_ESTABLISHED,
    "implementation_correctness": NOT_ESTABLISHED,
    "business_or_production_adequacy": NOT_ESTABLISHED,
    "requirements_intent_fidelity": NOT_ESTABLISHED,
    "extraction_fidelity": UNSUPPORTED,
    "decision_packet_human_adoption": NOT_ESTABLISHED,
    "natural_language_to_clause_correspondence": ASSUMED_CORRESPONDENCE,
    "validation_consumer_replay_in_this_pack": NOT_ESTABLISHED,
    "mutation_controls_finite_not_correctness": FINITE_OBSERVATION,
    "host_observations_finite_not_equivalence": FINITE_OBSERVATION,
}

CORE_REQUIRED = {
    "readiness_report", "requirements_artifact", "mutation_control_matrix",
    "spec_refinement_candidates", "fixture_documentation", "verified_contract",
}

# semantic-overclaim vocabulary: digest-layer evidence must never be described
# with these in the trust report's machine-readable classification
OVERCLAIM_CLASSES_FOR_DIGEST = {SEMANTIC_EQUALITY, TRANSLATION_VALIDATION}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _match_kind(artifact_id: str) -> str | None:
    if artifact_id in ARTIFACT_KIND_PATTERNS:
        return ARTIFACT_KIND_PATTERNS[artifact_id]
    for pattern, kind in ARTIFACT_KIND_PATTERNS.items():
        if pattern.endswith("*") and artifact_id.startswith(pattern[:-1]):
            return kind
    return None


def rederive_lane_report(root: Path, lane: str) -> dict:
    """Consumer-side wholesale re-derivation of one lane's deterministic
    trust report. Mirrors the schema-v0 deterministic construction exactly;
    taxonomy is consumer-pinned. `root` is the vendored bundle's scenarios/
    directory."""
    lane_dir = root / lane
    problems: list[str] = []
    digest_edges: list[dict] = []
    semantic_edges: list[dict] = []

    def digest_edge(name: str, established: bool, detail: str) -> None:
        digest_edges.append(
            {
                "name": name,
                "layer": "digest",
                "edge_class": "content_identity",
                "established": bool(established),
                "independent": True,
                "detail": detail,
            }
        )

    def semantic_edge(name: str, kind: str, present: bool, detail: str) -> None:
        edge_class = SEMANTIC_EDGE_CLASSES.get(kind, "unsupported")
        semantic_edges.append(
            {
                "name": name,
                "layer": "semantic",
                "kind": kind,
                "edge_class": edge_class,
                "present": bool(present),
                "independent": edge_class in INDEPENDENTLY_ESTABLISHED_CLASSES,
                "detail": detail,
            }
        )

    report_path = lane_dir / "readiness_report.json"
    report = None
    if report_path.is_file():
        try:
            report = _load_json(report_path)
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems.append(f"{lane}: readiness report unparseable — digest edges cannot be recomputed")
    else:
        problems.append(f"{lane}: readiness report missing — the pack index artifact is absent")

    lane_root_real = (root.parent / "scenarios" / lane).resolve()

    def lane_confined(rel: str):
        if not isinstance(rel, str) or not rel.startswith(f"scenarios/{lane}/"):
            return None
        resolved = (root.parent / rel).resolve()
        try:
            resolved.relative_to(lane_root_real)
        except ValueError:
            return None
        return resolved

    input_refs: dict[str, dict] = {}
    if isinstance(report, dict):
        inputs = report.get("inputs")
        if not isinstance(inputs, dict):
            problems.append(f"{lane}: report inputs missing or not an object — pin edges absent, never vacuous")
        else:
            unknown_keys = sorted(set(inputs) - CANONICAL_INPUT_KEYS)
            if unknown_keys:
                problems.append(
                    f"{lane}: report inputs keys outside the canonical classified set: {unknown_keys} — unclassified drift fails closed"
                )
            for key in sorted(CANONICAL_INPUT_KEYS):
                ref = inputs.get(key)
                if not isinstance(ref, dict):
                    digest_edge(
                        f"report_input_pin:{key}",
                        False,
                        "canonical input ref absent or not an object — a missing or malformed pin is never an established edge",
                    )
                    continue
                target = ref.get("path")
                pinned = ref.get("sha256")
                if not isinstance(target, str) or not isinstance(pinned, str) or len(pinned) != 64:
                    digest_edge(f"report_input_pin:{key}", False, "pin ref malformed — path/sha256 must be explicit strings")
                    continue
                input_refs[key] = ref
                fpath = lane_confined(target)
                if fpath is None:
                    digest_edge(f"report_input_pin:{key}", False, f"pin path {target!r} escapes the lane after resolution — traversal and cross-lane pins fail closed")
                    continue
                if not fpath.is_file():
                    digest_edge(f"report_input_pin:{key}", False, "pin target missing")
                    continue
                actual = _sha256(fpath)
                digest_edge(
                    f"report_input_pin:{key}",
                    actual == pinned,
                    "digest recomputed byte-exactly" if actual == pinned else "digest mismatch — pinned bytes diverge",
                )

    repo_root_real = root.parent.resolve()

    def repo_confined(rel: str):
        if not isinstance(rel, str) or Path(rel).is_absolute():
            return None
        resolved = (root.parent / rel).resolve()
        try:
            resolved.relative_to(repo_root_real)
        except ValueError:
            return None
        return resolved

    def chain_pin(name: str, pin_value, target_rel, what: str) -> None:
        if not isinstance(pin_value, str) or not target_rel:
            digest_edge(name, False, f"{what} pin missing or malformed — absence never reads as established")
            return
        fpath = lane_confined(target_rel)
        if fpath is None:
            digest_edge(name, False, f"{what} pin target {target_rel!r} escapes the lane after resolution — chain pins never point outside the lane")
            return
        if not fpath.is_file():
            digest_edge(name, False, f"{what} target missing")
            return
        actual = _sha256(fpath)
        digest_edge(
            name,
            actual == pin_value,
            f"{what} chain pin recomputed byte-exactly" if actual == pin_value else f"{what} chain pin mismatch",
        )

    def input_path(key: str):
        ref = input_refs.get(key) or {}
        rel = ref.get("path")
        if isinstance(rel, str):
            return lane_confined(rel)
        return None

    requirements_path = input_path("requirements")
    validation_path = input_path("validation_reqlinked")
    candidates_path = input_path("refinement_candidates")
    traceability_path = input_path("traceability")

    validation = candidates = traceability = requirements = None
    for var, path in (("requirements", requirements_path), ("validation", validation_path), ("candidates", candidates_path), ("traceability", traceability_path)):
        try:
            doc = _load_json(path) if path is not None and path.is_file() else None
        except (json.JSONDecodeError, UnicodeDecodeError):
            doc = None
        if var == "requirements":
            requirements = doc
        elif var == "validation":
            validation = doc
        elif var == "candidates":
            candidates = doc
        else:
            traceability = doc

    if isinstance(candidates, dict):
        pin = (candidates.get("inputs") or {}).get("validation") or {}
        chain_pin("chain:candidates_pin_validation", pin.get("sha256"), pin.get("path"), "candidates→validation")
    else:
        digest_edge("chain:candidates_pin_validation", False, "refinement candidates unreadable — chain edge absent")

    if isinstance(traceability, dict):
        prov = traceability.get("provenance") or {}
        chain_pin("chain:traceability_pin_requirements", prov.get("requirements_sha256"), prov.get("curated_source"), "traceability→requirements")
    else:
        digest_edge("chain:traceability_pin_requirements", False, "traceability unreadable — chain edge absent")

    if isinstance(validation, dict):
        prov = validation.get("validation_provenance") or {}
        original = (prov.get("inputs") or {}).get("original_validation") or {}
        chain_pin("chain:validation_provenance_pin_original", original.get("sha256"), original.get("path"), "validation→original-validation")
    else:
        digest_edge("chain:validation_provenance_pin_original", False, "validation unreadable — chain edge absent")

    pack_path = lane_dir / "evidence" / "pack.json"
    pack = None
    if pack_path.is_file():
        try:
            pack = _load_json(pack_path)
        except (json.JSONDecodeError, UnicodeDecodeError):
            problems.append(f"{lane}: pack.json unparseable — pack edges fail closed")
    else:
        problems.append(f"{lane}: evidence/pack.json missing — pack edge layer absent")

    if isinstance(pack, dict) and isinstance(pack.get("artifacts"), list) and isinstance(report, dict):
        entries_by_id = {}
        for a in pack["artifacts"]:
            if isinstance(a, dict) and isinstance(a.get("id"), str):
                entries_by_id[a["id"]] = a
        for key, pack_ids in sorted(INPUT_PACK_BINDINGS.items()):
            ref = input_refs.get(key)
            if not isinstance(ref, dict):
                continue
            ref_path = ref.get("path")
            hit = next((entries_by_id[pid] for pid in pack_ids if pid in entries_by_id), None)
            if hit is None:
                continue
            pack_path_str = hit.get("path")
            digest_edge(
                f"input_pack_binding:{key}",
                isinstance(ref_path, str) and ref_path == pack_path_str,
                "report input pin and pack artifact entry bind the same path" if ref_path == pack_path_str else
                f"input ref path {ref_path!r} diverges from pack entry path {pack_path_str!r} — the two pin surfaces never silently disagree",
            )

    if isinstance(pack, dict) and isinstance(pack.get("artifacts"), list):
        entries = [a for a in pack["artifacts"] if isinstance(a, dict) and isinstance(a.get("id"), str)]
        ids = [a["id"] for a in entries]
        counts: dict[str, int] = {}
        for i in ids:
            counts[i] = counts.get(i, 0) + 1
        for required in sorted(CORE_REQUIRED):
            n = counts.get(required, 0)
            if n == 0:
                digest_edge(f"pack_presence:{required}", False, "required core artifact absent from the pack — deletion never reads as a pass")
            elif n > 1:
                digest_edge(f"pack_presence:{required}", False, f"required core artifact duplicated {n} times — exactly-once presence enforced")
            else:
                digest_edge(f"pack_presence:{required}", True, "required core artifact present exactly once")
        traceability_ids = [i for i in ids if i in {"curated_traceability", "agent_fixture_traceability"}]
        digest_edge(
            "pack_presence:traceability",
            len(traceability_ids) == 1,
            "exactly one lane traceability artifact present" if len(traceability_ids) == 1 else
            f"traceability artifact count {len(traceability_ids)} — exactly-once presence enforced",
        )
        reqlinked = [i for i in ids if i.endswith("_reqlinked") and i.startswith("spec_validation")]
        digest_edge(
            "pack_presence:validation_reqlinked",
            len(reqlinked) == 1,
            "exactly one reqlinked validation artifact present" if len(reqlinked) == 1 else
            f"reqlinked validation artifact count {len(reqlinked)} — exactly-once presence enforced",
        )
        open_rows: set[str] = set()
        all_row_ids: set[str] = set()
        if isinstance(requirements, dict) and isinstance(requirements.get("requirements"), list):
            for row in requirements["requirements"]:
                if isinstance(row, dict) and isinstance(row.get("id"), str):
                    all_row_ids.add(row["id"])
                    if row.get("status") in {"needs_review", "unformalized"}:
                        open_rows.add(row["id"])
        packets_dir = lane_dir / "decision_packets"
        on_disk = {p.stem for p in packets_dir.glob("*.json")} if packets_dir.is_dir() else set()
        pack_packet_rows = {i[len("decision_packet_"):] for i in ids if i.startswith("decision_packet_")}

        for row in sorted(open_rows):
            expected = f"decision_packet_{row}"
            n = counts.get(expected, 0)
            file_present = row in on_disk
            digest_edge(
                f"pack_presence:{expected}",
                n == 1 and file_present,
                "open-row decision packet present on disk and covered exactly once in the pack" if (n == 1 and file_present) else
                f"open row {row} packet coverage broken (pack entries: {n}, file present: {file_present}) — an open row never loses its packet silently",
            )
        for row in sorted((on_disk | pack_packet_rows) - open_rows):
            verdict = "closed row" if row in all_row_ids else "nonexistent row"
            present_where = []
            if row in on_disk:
                present_where.append("file")
            if row in pack_packet_rows:
                present_where.append("pack entry")
            digest_edge(
                f"pack_presence:decision_packet_{row}",
                False,
                f"decision packet for {verdict} {row} present ({' + '.join(present_where)}) — fabricated inclusion of closed or nonexistent rows fails closed",
            )

    seen_kinds: set[str] = set()
    if isinstance(pack, dict) and isinstance(pack.get("artifacts"), list):
        for artifact in pack["artifacts"]:
            if not isinstance(artifact, dict) or not isinstance(artifact.get("id"), str):
                problems.append(f"{lane}: pack artifact entry malformed — unclassified entries fail closed")
                digest_edge("pack_artifact_digest:<malformed-entry>", False, "pack artifact entry malformed — malformed entries are failed edges, never skipped")
                continue
            aid = artifact["id"]
            rel = artifact.get("path")
            fpath = repo_confined(rel) if isinstance(rel, str) else None
            pinned = artifact.get("sha256")
            if fpath is not None and fpath.is_file() and isinstance(pinned, str):
                actual = _sha256(fpath)
                edge_name = "pack_crosslink:readiness_report" if aid == "readiness_report" else f"pack_artifact_digest:{aid}"
                digest_edge(
                    edge_name,
                    actual == pinned,
                    "pack digest recomputed byte-exactly" if actual == pinned else "pack digest mismatch",
                )
            else:
                edge_name = "pack_crosslink:readiness_report" if aid == "readiness_report" else f"pack_artifact_digest:{aid}"
                digest_edge(edge_name, False, "pack artifact missing or digest unpinned")

            kind = _match_kind(aid)
            if kind is None:
                problems.append(
                    f"{lane}: pack artifact {aid!r} matches no pinned taxonomy pattern — unclassified artifact kinds fail closed, never silently pass"
                )
                continue

            rule = None
            if aid in ARTIFACT_PATH_RULES:
                rule = ARTIFACT_PATH_RULES[aid]
            elif aid.startswith("decision_packet_"):
                rule = ARTIFACT_PATH_RULES["decision_packet_*"]
            if rule is not None:
                mode, shape = rule
                suffix = aid[len("decision_packet_"):] if aid.startswith("decision_packet_") else ""
                expected = shape.replace("{lane}", lane).replace("{suffix}", suffix)
                binding_ok = False
                if isinstance(rel, str):
                    if mode == "exact":
                        binding_ok = rel == expected
                    elif mode == "lane_glob":
                        lane_prefix = f"scenarios/{lane}/"
                        binding_ok = rel.startswith(lane_prefix) and fnmatch.fnmatch(rel[len(lane_prefix):], expected) and lane_confined(rel) is not None
                    elif mode == "producer_script_exception":
                        binding_ok = fnmatch.fnmatch(rel, expected) and repo_confined(rel) is not None
                digest_edge(
                    f"pack_binding:{aid}",
                    binding_ok,
                    f"artifact id binds its canonical path ({mode}: {expected})" if binding_ok else
                    f"artifact id {aid!r} path {rel!r} violates the pinned canonical binding ({mode}: {expected}) — wrong-lane or wrong-kind substitution never reads as a pass",
                )
            seen_kinds.add(kind)
            semantic_edge(
                f"pack_content:{aid}",
                kind,
                fpath is not None and fpath.is_file(),
                "artifact content present; the edge class caps what presence means — a matching digest never upgrades the semantic class",
            )

    if isinstance(report, dict):
        semantic_edge(
            "report_content:approval_surfaces",
            "approval_surfaces",
            isinstance(report.get("approval"), (dict, str)) or any(
                isinstance(row, dict) and ("approval_state" in row or "approval" in row)
                for row in (report.get("requirements") or [])
            ),
            "approval surfaces are producer-declared unreviewed states — never evidence of human review",
        )
        semantic_edge(
            "report_content:requirement_classification",
            "requirement_classification",
            isinstance(report.get("requirements"), list) and bool(report.get("requirements")),
            "requirement classification rows mirror producer-declared statuses — the assignment itself is never consumer-established here",
        )
        semantic_edge(
            "report_content:readiness_verdict",
            "readiness_verdict",
            report.get("readiness") == "ready_for_human_review",
            "the readiness verdict is the producer's packaging claim — producer-declared even when internally consistent",
        )
    if isinstance(requirements, dict):
        semantic_edge(
            "requirements_content:host_observations",
            "host_observations",
            isinstance(requirements.get("host_observations"), list) and bool(requirements.get("host_observations")),
            "bounded input-output observations — finite evidence, never host semantic equivalence",
        )

    # links not established — consumer never opts in; every producer-declared
    # gap stays fail-closed in the consumer view. The producer report was
    # generated without opt-in for the deterministic vendored artifact, so the
    # re-derived disposition vocabulary matches it exactly.
    gaps = []
    for name, edge_class in sorted(LINKS_NOT_ESTABLISHED.items()):
        gaps.append({"name": name, "edge_class": edge_class, "disposition": "fail_closed"})

    edges = digest_edges + semantic_edges
    all_classes = sorted(EDGE_CLASSES)
    by_class: dict[str, dict[str, int]] = {cls: {"established": 0, "failed": 0, "not_established": 0} for cls in all_classes}
    for edge in digest_edges:
        by_class[edge["edge_class"]]["established" if edge["established"] else "failed"] += 1
    for gap in gaps:
        by_class[gap["edge_class"]]["not_established"] += 1

    for e in digest_edges:
        if e["name"].startswith("chain:"):
            kind_key = e["name"][len("chain:"):]
            if kind_key not in CHAIN_EDGE_REGISTRY:
                problems.append(f"{lane}: chain edge {kind_key!r} outside the pinned registry — taxonomy drift fails closed")
        elif e["name"].startswith("pack_crosslink:"):
            if "pack_crosslink_" + e["name"][len("pack_crosslink:"):] not in CHAIN_EDGE_REGISTRY:
                problems.append(f"{lane}: pack crosslink {e['name']!r} outside the pinned registry — taxonomy drift fails closed")

    digest_failed = [e["name"] for e in digest_edges if not e["established"]]
    relied_on_trust = [
        e["name"]
        for e in semantic_edges
        if e["present"] and e["edge_class"] in {PRODUCER_DECLARED, ASSUMED_CORRESPONDENCE}
    ]
    return {
        "lane": lane,
        "ok": not digest_failed and not problems,
        "digest_edges_failed": digest_failed,
        "taxonomy_problems": problems,
        "edges": edges,
        "edges_not_established": gaps,
        "by_class": by_class,
        "present_but_not_independent": relied_on_trust,
    }


def validate_report_shape(report: object) -> list[str]:
    """Consumer-side shape validation of the vendored trust report beyond
    re-derivation equality: exact schema, lane coverage, layer separation,
    vocabulary, opt-in recording honesty."""
    problems: list[str] = []
    if not isinstance(report, dict):
        return ["trust report top level is not an object — malformed shapes fail closed"]
    if report.get("schema_version") != TRUST_SCHEMA:
        problems.append(f"trust report schema {report.get('schema_version')!r} — must be exactly {TRUST_SCHEMA!r}; stale schema versions fail closed")
    lanes = report.get("lanes")
    if not isinstance(lanes, dict) or set(lanes) != set(LANES):
        problems.append(f"lane coverage must be exactly {sorted(LANES)} — missing or extra lanes are coverage drift")
    if report.get("report_only") is not True:
        problems.append("report_only must be exactly true — the trust report is never a verdict")
    if not isinstance(report.get("producer_declared_accepted"), bool):
        problems.append("producer_declared_accepted missing or not boolean — opt-in recording must be explicit")
    elif report["producer_declared_accepted"] is True:
        # a producer-recorded opt-in binds nothing consumer-side, but it must
        # be surfaced loudly rather than passing silently
        problems.append("vendored report records a producer-side opt-in — the consumer never adopts producer-declared acceptance; this lane validates the no-opt-in deterministic artifact only")
    expected_top_keys = {"schema_version", "lanes", "ok", "producer_declared_accepted", "report_only", "taxonomy_problems", "trust_boundary"}
    if isinstance(report, dict) and set(report.keys()) != expected_top_keys:
        extra = sorted(set(report.keys()) - expected_top_keys)
        missing = sorted(expected_top_keys - set(report.keys()))
        problems.append(f"top-level keys must be exactly {sorted(expected_top_keys)} — extra keys {extra} risk smuggled truth claims (e.g. approval/authority vocabulary), missing keys {missing} break the deterministic contract; both fail closed")
    if report.get("trust_boundary") != EXPECTED_TRUST_BOUNDARY:
        problems.append("trust_boundary text diverges from the consumer-pinned deterministic wording — a weakened or strengthened boundary changes what the report means; prose drift is taxonomy drift and fails closed")

    for lane in LANES:
        lr = lanes.get(lane) if isinstance(lanes, dict) else None
        if not isinstance(lr, dict):
            continue
        for edge in lr.get("edges") or []:
            if not isinstance(edge, dict):
                problems.append(f"{lane}: edge entry malformed")
                continue
            cls = edge.get("edge_class")
            if cls not in EDGE_CLASSES:
                problems.append(f"{lane}: edge {edge.get('name')!r} class {cls!r} outside the pinned vocabulary — semantic-overclaim or drift fails closed")
            layer = edge.get("layer")
            if layer == "digest":
                if cls != CONTENT_IDENTITY:
                    problems.append(f"{lane}: digest edge {edge.get('name')!r} classified {cls!r} — digest edges are content_identity of bytes, never semantic classes")
                if cls in OVERCLAIM_CLASSES_FOR_DIGEST:
                    problems.append(f"{lane}: digest edge {edge.get('name')!r} uses overclaim vocabulary {cls!r}")
                if "established" not in edge:
                    problems.append(f"{lane}: digest edge {edge.get('name')!r} missing established flag")
            elif layer == "semantic":
                if cls == CONTENT_IDENTITY:
                    problems.append(f"{lane}: semantic edge {edge.get('name')!r} classified content_identity — pinning bytes never establishes content meaning")
                if "established" in edge:
                    problems.append(f"{lane}: semantic edge {edge.get('name')!r} carries an established field — presence is never establishment")
                if "present" not in edge:
                    problems.append(f"{lane}: semantic edge {edge.get('name')!r} missing present flag")
            else:
                problems.append(f"{lane}: edge {edge.get('name')!r} layer {layer!r} outside digest/semantic — the two layers must stay distinct")
            expected_independent = cls in INDEPENDENTLY_ESTABLISHED_CLASSES
            if edge.get("independent") != expected_independent:
                problems.append(f"{lane}: edge {edge.get('name')!r} independent flag inconsistent with its class — independence is derived, never declared")
        gaps = lr.get("edges_not_established")
        if not isinstance(gaps, list) or not gaps:
            problems.append(f"{lane}: edges_not_established missing or empty — links not established must be enumerated, never hidden")
        else:
            gap_names = {g.get("name") for g in gaps if isinstance(g, dict)}
            missing_gaps = set(LINKS_NOT_ESTABLISHED) - gap_names
            if missing_gaps:
                problems.append(f"{lane}: links not established missing entries {sorted(missing_gaps)} — hiding gaps fails closed")
            for g in gaps:
                if not isinstance(g, dict):
                    problems.append(f"{lane}: gap entry malformed")
                    continue
                if g.get("disposition") != "fail_closed":
                    problems.append(f"{lane}: gap {g.get('name')!r} disposition {g.get('disposition')!r} — the consumer never accepts anything but fail-closed dispositions")
                if g.get("name") not in LINKS_NOT_ESTABLISHED:
                    problems.append(f"{lane}: gap {g.get('name')!r} outside the pinned not-established vocabulary")
                elif g.get("edge_class") != LINKS_NOT_ESTABLISHED[g["name"]]:
                    problems.append(f"{lane}: gap {g.get('name')!r} edge class drifted from the pinned vocabulary")
        # honesty invariant: producer-declared/assumed content never appears in
        # any consumer-independent establishment position
        for name in lr.get("present_but_not_independent") or []:
            match = next((e for e in (lr.get("edges") or []) if isinstance(e, dict) and e.get("name") == name), None)
            if match is not None and match.get("edge_class") not in {PRODUCER_DECLARED, ASSUMED_CORRESPONDENCE}:
                problems.append(f"{lane}: {name!r} listed as trust-based but classified {match.get('edge_class')!r} — classification inversion")
    return problems


def recheck(bundle: Path = BUNDLE) -> dict:
    report = {
        "schema": REPORT_SCHEMA,
        "overall": "not_established",
        "problems": [],
        "lanes": {},
        "independently_recomputed": [
            "digest edge outcomes from vendored evidence bytes",
            "artifact id/path bindings against the consumer-pinned taxonomy",
            "presence floor and open-row packet coverage",
            "semantic layer classification shape",
            "by_class counters, links-not-established vocabulary, dispositions",
            "object equality of the deterministic schema-v0 per-lane reports",
        ],
        "remains_producer_declared": "every semantic edge content — readiness verdicts, approval surfaces, decision packets, validation verdicts, refinement records; the consumer re-derivation verifies shape and consistency, never truth",
        "remains_not_established": sorted(LINKS_NOT_ESTABLISHED),
        "boundary": (
            "this re-check establishes internal consistency and honest labeling of the migration trust report "
            "only — never approval, correctness, production or business adequacy, readiness, semantic "
            "equivalence, or producer honesty; a fully consistent producer fabrication passes the digest layer "
            "and is constrained only by independent consumer re-derivation of content, which is out of scope here; "
            "evidence absence is not_established, never zero"
        ),
    }
    if evidence_containment.bundle_entry_gate(bundle, "bundle", report["problems"]):
        # a contaminated bundle is never read further — lane reads, scenarios/
        # tree re-derivation and trust-report consumption are all skipped:
        # detection means no-read, never read-and-judge-invalid
        return report
    pinlist_problems = evidence_containment.pinlist_read_closure(bundle)
    if pinlist_problems:
        report["problems"].extend(pinlist_problems)
        return report
    pin_path = bundle / "PINNED_SOURCE.json"
    if not pin_path.exists():
        report["problems"].append("PINNED_SOURCE.json missing — vendored evidence has no integrity record")
        return report
    try:
        pin = json.loads(pin_path.read_text())
    except (json.JSONDecodeError, UnicodeDecodeError):
        report["problems"].append("PINNED_SOURCE.json malformed")
        return report
    # the shared validator pins the decision-packets schema constant; this
    # lane's bundle carries its own exact schema — validate with the same
    # logic against this lane's pinned schema value
    original_schema = rdp.PIN_SCHEMA
    try:
        rdp.PIN_SCHEMA = PIN_SCHEMA
        report["problems"].extend(rdp.validate_pin_integrity(pin, bundle))
    finally:
        rdp.PIN_SCHEMA = original_schema

    trust_path = bundle / "trust-report.json"
    vendored = None
    if trust_path.is_file():
        try:
            vendored = json.loads(trust_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            report["problems"].append(f"trust-report.json unparseable — malformed valid-JSON shapes fail closed: {str(exc)[:80]}")
    else:
        report["problems"].append("trust-report.json missing — nothing to re-check; absence is never a pass")

    if isinstance(vendored, dict):
        report["problems"].extend(validate_report_shape(vendored))

    # wholesale independent re-derivation — the consumer reconstructs the
    # deterministic schema-v0 per-lane reports from vendored evidence bytes and
    # compares object equality. a mismatch means the producer's report does not
    # follow from the evidence it pins: dishonest or drifted, fail closed.
    scenarios_root = bundle / "scenarios"
    per_lane_status = {}
    for lane in LANES:
        try:
            rederived = rederive_lane_report(scenarios_root, lane)
        except Exception as exc:  # noqa: BLE001 — untrusted bytes never crash the verifier
            report["problems"].append(f"{lane}: consumer re-derivation failed — fail closed, never a skip: {type(exc).__name__}")
            per_lane_status[lane] = "failed"
            continue
        vlane = (vendored.get("lanes") or {}).get(lane) if isinstance(vendored, dict) else None
        lane_problems: list[str] = []
        if vlane is None:
            lane_problems.append(f"{lane}: vendored report has no lane object — coverage drift")
        elif rederived != vlane:
            diff_keys = sorted(k for k in set(rederived) | set(vlane) if rederived.get(k) != vlane.get(k))
            lane_problems.append(
                f"{lane}: re-derived report diverges from the vendored producer report in {diff_keys} — the report is not an honest function of the pinned evidence"
            )
        if lane_problems:
            report["problems"].extend(lane_problems)
        per_lane_status[lane] = "verified" if not lane_problems else "failed"
        report["lanes"][lane] = {
            "status": per_lane_status[lane],
            "rederived_ok": rederived.get("ok"),
            "edge_count": len(rederived.get("edges") or []),
            "problems": lane_problems,
            # additive machine-readable semantic export for the unified
            # trust rollup: the consumer re-derived these edges byte-exactly
            # from vendored evidence — digest-layer edges are independently
            # re-derived content identity; semantic-layer edges are
            # presence/classification only, never truth
            "semantic": {
                "schema": "mumei-audit-consumer-pilot.lane-semantic-export/v0",
                "by_class": rederived.get("by_class"),
                "edges_not_established": [
                    {"name": g.get("name"), "edge_class": g.get("edge_class"), "disposition": g.get("disposition")}
                    for g in (rederived.get("edges_not_established") or [])
                ],
                "present_but_not_independent": rederived.get("present_but_not_independent"),
                "edges": [
                    {
                        "name": e.get("name"),
                        "layer": e.get("layer"),
                        "edge_class": e.get("edge_class"),
                        **({"established": e.get("established")} if e.get("layer") == "digest" else {"present": e.get("present")}),
                    }
                    for e in (rederived.get("edges") or [])
                ],
            },
        }

    # top-level wholesale re-derivation: per-lane object equality is not
    # enough — the deterministic composition layer (ok synthesis, taxonomy
    # problem aggregation, boundary wording, schema/report_only/opt-in
    # constants) is itself producer output and must be reproducible by the
    # consumer, or the producer can distort the verdict layer undetected
    if isinstance(vendored, dict) and isinstance(vendored.get("lanes"), dict):
        lane_order = [l for l in vendored["lanes"] if l in LANES]
        lane_objs = [vendored["lanes"][l] for l in lane_order if isinstance(vendored["lanes"][l], dict)]
        expected_taxonomy_problems = [p for lo in lane_objs for p in (lo.get("taxonomy_problems") if isinstance(lo.get("taxonomy_problems"), list) else [])]
        expected_ok = all(lo.get("ok") is True for lo in lane_objs) and len(lane_objs) == len(LANES) and not expected_taxonomy_problems
        top_level_expectations = {
            "schema_version": TRUST_SCHEMA,
            "report_only": True,
            "producer_declared_accepted": False,
            "ok": expected_ok,
            "taxonomy_problems": expected_taxonomy_problems,
            "trust_boundary": EXPECTED_TRUST_BOUNDARY,
        }
        for key, expected in top_level_expectations.items():
            if vendored.get(key) != expected:
                report["problems"].append(
                    f"top-level {key} diverges from the consumer re-derivation — the verdict composition layer is not an honest function of the per-lane reports"
                )

    if not report["problems"]:
        report["overall"] = "verified"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = recheck()
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered)
    else:
        print(rendered, end="")
    if result["overall"] != "verified":
        print("migration-trust-report recheck FAILED", file=sys.stderr)
        return 1
    print("migration-trust-report recheck clean", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
