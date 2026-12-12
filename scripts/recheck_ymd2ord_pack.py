#!/usr/bin/env python3
"""Independent consumer re-check of the pinned `_ymd2ord` evidence pack.

This harness is consumer-owned: it does not invoke or depend on any
mumei-demo producer script. Everything it establishes is one of:

- content identity (artifact sha256 recomputed here),
- finite observation (consumer-side recomputation or an explicitly
  supplied trusted mumei binary rerun),
- structural consistency of producer-declared classifications (which
  never upgrades them to independent evidence).

Host semantic equivalence and business/domain adequacy are never
established by this harness. Assumed constructor correspondence stays
assumed. Pre-1970 observation rows are finite observations outside the
reviewed contract and never expand the formal domain.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_containment as ec
import semantic_export as sx

REPORT_SCHEMA = "mumei-audit-consumer-pilot.ymd2ord-recheck/v0"

REQUIREMENT_IDS = [f"R{i}" for i in range(1, 12)]
REQUIREMENT_STATUSES = {
    "formalized",
    "unformalized",
    "rejected",
    "assumed",
    "needs_review",
}
MUTATION_EXPECTED = {"rejected": "rejecting", "accepted_fidelity_gap": "insensitive"}

# Edges this harness never establishes, by design.
NEVER_ESTABLISHED = [
    "host_semantic_equivalence",
    "business_domain_adequacy",
    "assumed_constructor_correspondence",
    "invalid_date_host_behavior",
    "pre_1970_contract_domain",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json_bytes(data: bytes, what: str) -> dict:
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{what} is not valid JSON: {exc}") from exc


def consumer_ordinal(year: int, month: int, day: int) -> int:
    """Consumer-owned epoch-day ordinal arithmetic, written from the
    proleptic Gregorian calendar definition — not copied from the reviewed
    contract text. Cross-checked against `datetime.date` below; the two
    implementations are independent of each other and of the producer."""
    y = year - 1
    days_before_year = y * 365 + y // 4 - y // 100 + y // 400
    # Cumulative non-leap month lengths, indexed honestly per month.
    month_lengths = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    days_before_month = sum(month_lengths[: month - 1])
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    leap_day = 1 if (month > 2 and leap) else 0
    ordinal_from_epoch = days_before_year + days_before_month + leap_day + day - 719163
    return ordinal_from_epoch


def datetime_ordinal(year: int, month: int, day: int) -> int:
    """Second independent implementation: the Python standard library's
    own proleptic Gregorian calendar, consumerside and never producer
    derived."""
    return (datetime.date(year, month, day) - datetime.date(1970, 1, 1)).days


def valid_gregorian(year: int, month: int, day: int) -> bool:
    try:
        datetime.date(year, month, day)
    except ValueError:
        return False
    return True


def in_reviewed_domain(year: int, month: int, day: int) -> bool:
    return 1970 <= year <= 9999 and valid_gregorian(year, month, day)


# Compile-time closed set of the ymd2ord flat pack. Required core absence is
# ordinary absent evidence (legacy missing semantics); additive/optional
# absence stays non-error/degraded exactly as before — the closed set only
# decides which basenames may exist and be read at all.
PACK_REQUIRED_FILES = (
    "PINNED_SOURCE.json",
    "README.md",
    "mutation_controls.json",
    "pack.json",
    "requirements.json",
    "ymd2ord.mm",
)
PACK_OPTIONAL_FILES = (
    "agent-spec-quality.json",
    "agent_spec_quality_ymd2ord.py",
    "agent_traceability.json",
    "agent_traceability_before_epoch_refinement.json",
    "epoch_ordinal_refinement_review.json",
    "generated_weak_true_true.mm",
    "spec_validation_after_epoch_refinement.json",
    "spec_validation_before_epoch_refinement.json",
)
PACK_ALLOWED_FILES = PACK_REQUIRED_FILES + PACK_OPTIONAL_FILES


class Pack:
    """The vendored pack directory: raw bytes per artifact basename, with
    the basename mapping being an explicit consumer-side decision — the
    pack records repo-relative producer paths, and this consumer pins the
    same bytes under basenames in its own evidence directory."""

    def __init__(self, directory: Path, allowed=PACK_ALLOWED_FILES):
        self.directory = directory
        self.files: dict[str, bytes] = {}
        if directory.is_dir():
            for name in sorted(allowed):
                candidate = directory / name
                if candidate.is_file():
                    self.files[name] = candidate.read_bytes()

    def get(self, basename: str) -> bytes | None:
        return self.files.get(basename)


def check_content_identity(pack: Pack) -> dict:
    pack_json_raw = pack.get("pack.json")
    if pack_json_raw is None:
        return {
            "name": "content_identity",
            "edge_class": "content_identity",
            "status": "failed",
            "detail": "pack.json is missing from the evidence directory",
            "artifacts": [],
        }
    try:
        pack_doc = load_json_bytes(pack_json_raw, "pack.json")
    except ValueError as exc:
        return {
            "name": "content_identity",
            "edge_class": "content_identity",
            "status": "failed",
            "detail": str(exc),
            "artifacts": [],
        }
    rows = []
    ok = True
    for artifact in pack_doc.get("artifacts", []):
        basename = Path(artifact["path"]).name
        data = pack.get(basename)
        if data is None:
            rows.append({"id": artifact["id"], "status": "failed", "detail": "artifact missing"})
            ok = False
            continue
        actual = sha256_bytes(data)
        match = actual == artifact["sha256"]
        rows.append(
            {
                "id": artifact["id"],
                "status": "established" if match else "failed",
                "detail": "digest recomputed consumer-side"
                if match
                else "digest mismatch: artifact bytes are not what the pack pins",
            }
        )
        ok = ok and match
    return {
        "name": "content_identity",
        "edge_class": "content_identity",
        "status": "established" if ok else "failed",
        "detail": "every artifact digest recomputed independently",
        "artifacts": rows,
    }


def check_requirement_matrix(pack: Pack) -> dict:
    raw = pack.get("requirements.json")
    if raw is None:
        return {
            "name": "requirement_matrix",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "requirements.json missing",
        }
    try:
        doc = load_json_bytes(raw, "requirements.json")
    except ValueError as exc:
        return {
            "name": "requirement_matrix",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": str(exc),
        }
    problems = []
    requirements = {entry["id"]: entry for entry in doc.get("requirements", [])}
    missing = [rid for rid in REQUIREMENT_IDS if rid not in requirements]
    if missing:
        problems.append(f"missing requirement rows: {', '.join(missing)}")
    for rid, entry in requirements.items():
        if entry.get("status") not in REQUIREMENT_STATUSES:
            problems.append(f"{rid}: unknown status {entry.get('status')!r}")
        if not entry.get("rationale"):
            problems.append(f"{rid}: rationale missing")
        if not entry.get("requirement"):
            problems.append(f"{rid}: requirement text missing")
    decisions = doc.get("domain_decisions", [])
    decision_ids = {entry.get("requirement_id") for entry in decisions}
    for expected in ("R2", "R3", "R11"):
        if expected not in decision_ids:
            problems.append(f"domain decision for {expected} missing")
    for entry in decisions:
        if entry.get("contract_treatment") not in {
            "caller_assumption",
            "host_enforcement",
            "deliberate_refinement",
        }:
            problems.append(
                f"domain decision {entry.get('requirement_id')}: "
                f"unknown contract_treatment {entry.get('contract_treatment')!r}"
            )
    return {
        "name": "requirement_matrix",
        # The classification decisions are producer judgments; this check
        # is structural consistency only and never upgrades them.
        "edge_class": "assumed_correspondence",
        "status": "established" if not problems else "failed",
        "detail": "structural consistency of the producer-declared requirement matrix"
        if not problems
        else "; ".join(problems),
    }


def check_host_observations(pack: Pack) -> dict:
    raw = pack.get("requirements.json")
    if raw is None:
        return {
            "name": "host_observations",
            "edge_class": "finite_observation",
            "status": "failed",
            "detail": "requirements.json missing",
        }
    doc = load_json_bytes(raw, "requirements.json")
    rows = []
    problems = []
    outside_rows = []
    for obs in doc.get("host_observations", []):
        year, month, day = obs["input"]
        expected = obs["output"]
        edge = obs.get("edge", "")
        inside = in_reviewed_domain(year, month, day)
        reference = consumer_ordinal(year, month, day)
        crosscheck = datetime_ordinal(year, month, day)
        if reference != crosscheck:
            problems.append(
                f"consumer reference arithmetic disagrees with datetime at {obs['input']}: "
                f"{reference} vs {crosscheck} — the harness itself is broken"
            )
            continue
        if edge == "finite_observation":
            if not inside:
                problems.append(
                    f"{obs['input']}: marked finite_observation but outside the reviewed contract domain"
                )
                continue
            match = expected == reference
            rows.append(
                {
                    "input": obs["input"],
                    "status": "established" if match else "failed",
                    "detail": "producer-reported observation matches independent consumer arithmetic"
                    if match
                    else f"observation {expected} != independent arithmetic {reference}",
                }
            )
            if not match:
                problems.append(f"{obs['input']}: observation contradicts independent arithmetic")
        elif edge == "finite_observation_outside_reviewed_contract":
            if inside:
                problems.append(
                    f"{obs['input']}: marked outside-contract but inside the reviewed domain"
                )
                continue
            # Never domain-expanding: the row is reported as an outside
            # observation only, even when extended arithmetic happens to
            # agree with it.
            outside_rows.append(
                {
                    "input": obs["input"],
                    "observed": expected,
                    "extended_arithmetic": reference,
                    "status": "established",
                    "detail": "finite observation outside the reviewed contract; "
                    "never evidence for the formal domain",
                }
            )
        else:
            problems.append(f"{obs['input']}: unknown edge {edge!r}")
    if not rows:
        # A pack with no in-domain observations is degraded evidence, not a
        # vacuous pass: consistency of nothing establishes nothing.
        problems.append("no in-domain host observation rows present")
    ok = not problems and all(row["status"] == "established" for row in rows)
    return {
        "name": "host_observations",
        "edge_class": "finite_observation",
        "status": "established" if ok else "failed",
        "detail": "in-domain observations consistent with two independent consumer arithmetic implementations"
        if ok
        else "; ".join(problems),
        "in_domain_rows": rows,
        "outside_contract_rows": outside_rows,
    }


def check_boundary_monotonicity(pack: Pack) -> dict:
    """Adjacent-date monotonicity is unformalized in the producer matrix
    (R7). The consumer can still check the producer-reported observations
    for internal consistency with it — finite evidence, honestly bounded."""
    raw = pack.get("requirements.json")
    if raw is None:
        return {
            "name": "boundary_monotonicity",
            "edge_class": "finite_observation",
            "status": "not_established",
            "detail": "requirements.json missing",
        }
    doc = load_json_bytes(raw, "requirements.json")
    problems = []
    rows = sorted(
        (tuple(obs["input"]), obs["output"])
        for obs in doc.get("host_observations", [])
        if obs.get("edge") == "finite_observation"
    )
    for (y1, m1, d1), out1 in rows:
        try:
            nxt = datetime.date(y1, m1, d1) + datetime.timedelta(days=1)
        except OverflowError:
            continue
        for (y2, m2, d2), out2 in rows:
            if (y2, m2, d2) == (nxt.year, nxt.month, nxt.day):
                if out2 - out1 != 1:
                    problems.append(
                        f"adjacent rows {(y1, m1, d1)} → {(y2, m2, d2)} differ by {out2 - out1}, not 1"
                    )
    return {
        "name": "boundary_monotonicity",
        "edge_class": "finite_observation",
        "status": "established" if not problems else "failed",
        "detail": "producer-reported adjacent observations are internally monotone-consistent"
        if not problems
        else "; ".join(problems),
    }


def check_weak_true_true_provenance(pack: Pack) -> dict:
    try:
        pack_doc = load_json_bytes(pack.get("pack.json") or b"{}", "pack.json")
    except ValueError as exc:
        return {"name": "weak_true_true_provenance", "edge_class": "content_identity", "status": "failed", "detail": f"pack.json unparseable — malformed metadata fails closed: {exc}"}
    artifact = next(
        (a for a in pack_doc.get("artifacts", []) if a["id"] == "generated_weak_true_true_provenance"),
        None,
    )
    problems = []
    if artifact is None:
        problems.append("the weak true/true provenance artifact is not declared in the pack")
    else:
        if artifact.get("role") != "provenance_only":
            problems.append("weak artifact role is not provenance_only")
        if artifact.get("adoption_evidence") is not False:
            problems.append("weak artifact is marked as adoption evidence — provenance laundering")
    raw = pack.get("generated_weak_true_true.mm")
    if raw is None:
        problems.append("generated_weak_true_true.mm missing")
    else:
        text = raw.decode("utf-8", errors="replace")
        # Consumer-owned vacuity inspection: the artifact is provenance
        # precisely because its contract is vacuous. If it ever carried a
        # non-vacuous contract, the provenance label would be wrong.
        if "requires: true" not in text or "ensures: true" not in text:
            problems.append(
                "the artifact labeled weak true/true provenance is not actually vacuous — "
                "the provenance label does not match the bytes"
            )
    return {
        "name": "weak_true_true_provenance",
        "edge_class": "content_identity",
        "status": "established" if not problems else "failed",
        "detail": "weak artifact is provenance-only, never adoption evidence"
        if not problems
        else "; ".join(problems),
    }


def check_mutation_matrix_structure(pack: Pack) -> dict:
    raw_matrix = pack.get("mutation_controls.json")
    raw_contract = pack.get("ymd2ord.mm")
    if raw_matrix is None or raw_contract is None:
        return {
            "name": "mutation_matrix_structure",
            "edge_class": "content_identity",
            "status": "failed",
            "detail": "mutation matrix or contract artifact missing",
        }, None
    doc = load_json_bytes(raw_matrix, "mutation_controls.json")
    contract = raw_contract.decode("utf-8", errors="replace")
    problems = []
    mutations = doc.get("mutations", [])
    if len(mutations) < 7:
        problems.append(f"expected at least the 7 analysis mutations, found {len(mutations)}")
    for mutation in mutations:
        expected = mutation.get("expected")
        if expected not in MUTATION_EXPECTED:
            problems.append(f"{mutation.get('id')}: unknown expected value {expected!r}")
            continue
        # Structural consistency a tampered matrix cannot pass offline:
        # the declared expectation must agree with the declared sensitivity,
        # and the pre-image pattern must exist in the pinned contract.
        if mutation.get("sensitivity") != MUTATION_EXPECTED[expected]:
            problems.append(
                f"{mutation['id']}: expected {expected} inconsistent with sensitivity "
                f"{mutation.get('sensitivity')}"
            )
        if mutation.get("old") not in contract:
            problems.append(f"{mutation['id']}: pre-image pattern absent from the pinned contract")
        if mutation.get("old") == mutation.get("new"):
            problems.append(f"{mutation['id']}: mutation is a no-op")
    gap_rows = [m for m in mutations if m.get("expected") == "accepted_fidelity_gap"]
    if len(gap_rows) != 1 or not gap_rows[0].get("interpretation"):
        problems.append("the accepted fidelity gap row must be exactly one row with a recorded interpretation")
    status = "established" if not problems else "failed"
    return {
        "name": "mutation_matrix_structure",
        "edge_class": "content_identity",
        "status": status,
        "detail": "mutation matrix internally consistent and anchored to the pinned contract"
        if not problems
        else "; ".join(problems),
    }, (doc if not problems else None)


def rerun_with_mumei(pack: Pack, mumei_bin: str | None, matrix: dict | None) -> list[dict]:
    if mumei_bin is None:
        return [
            {
                "name": "mumei_verification",
                "edge_class": "finite_observation",
                "status": "not_established",
                "detail": "no trusted mumei binary was explicitly supplied",
            },
            {
                "name": "mutation_control_rerun",
                "edge_class": "finite_observation",
                "status": "not_established",
                "detail": "no trusted mumei binary was explicitly supplied",
            },
        ]
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "ymd2ord.mm"
        target.write_bytes(pack.get("ymd2ord.mm") or b"")
        proc = subprocess.run(
            [mumei_bin, "verify", str(target), "--json"],
            cwd=tmp,
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        rows.append(
            {
                "name": "mumei_verification",
                "edge_class": "finite_observation",
                "status": "established" if proc.returncode == 0 else "failed",
                "detail": "consumer reran mumei verify on the digest-pinned contract with the supplied binary"
                if proc.returncode == 0
                else (proc.stderr or proc.stdout).strip()[:400],
            }
        )
        if matrix is not None:
            contract = (pack.get("ymd2ord.mm") or b"").decode("utf-8")
            mismatches = []
            for mutation in matrix["mutations"]:
                probe = Path(tmp) / f"{mutation['id']}.mm"
                probe.write_text(contract.replace(mutation["old"], mutation["new"], 1), encoding="utf-8")
                proc = subprocess.run(
                    [mumei_bin, "verify", str(probe), "--json"],
                    cwd=tmp,
                    text=True,
                    capture_output=True,
                    check=False,
                    timeout=120,
                )
                if mutation["expected"] == "rejected" and proc.returncode == 0:
                    mismatches.append(f"{mutation['id']}: should-reject mutation verified")
                if mutation["expected"] == "accepted_fidelity_gap" and proc.returncode != 0:
                    mismatches.append(f"{mutation['id']}: fidelity-gap mutation unexpectedly failed")
            rows.append(
                {
                    "name": "mutation_control_rerun",
                    "edge_class": "finite_observation",
                    "status": "established" if not mismatches else "failed",
                    "detail": "mutation matrix independently rerun with the supplied binary"
                    if not mismatches
                    else "; ".join(mismatches),
                }
            )
    return rows


FIDELITY_STATUSES_VOCABULARY = {"supported", "weak", "unsupported", "contradicted", "needs_review"}


def validate_generated_artifact(data: bytes) -> list[str]:
    """Strict validation of a vendored generated agent-spec-quality artifact.

    Returns a list of problems; empty means the artifact respects its
    documented boundary. This consumer never executes producer scripts —
    validation here is structural: schema, vocabulary, provenance, and the
    trust-boundary text that must survive verbatim."""
    problems: list[str] = []
    try:
        artifact = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"generated artifact is not valid JSON: {exc}"]
    if artifact.get("schema") != "mumei-demo.ymd2ord-agent-spec-quality/v0":
        problems.append("generated artifact schema is missing or wrong")
        return problems
    if artifact.get("status") == "not_established":
        return problems  # honest unavailability is valid content
    if artifact.get("provenance") != "deterministic-generation":
        problems.append("generated artifact provenance is not deterministic-generation")
    fidelity = artifact.get("contract_fidelity") or {}
    if fidelity.get("schema") != "mumei-agent.contract-fidelity/v1":
        problems.append("embedded contract-fidelity schema missing or wrong")
    boundary = fidelity.get("trust_boundary", "")
    if "not semantic equivalence" not in boundary:
        problems.append("trust boundary weakened: semantic-equivalence disclaimer missing")
    if "adequacy" not in boundary:
        problems.append("trust boundary weakened: adequacy disclaimer missing")
    for contract in fidelity.get("contracts", []):
        if contract.get("status") not in FIDELITY_STATUSES_VOCABULARY:
            problems.append(f"contract status outside documented vocabulary: {contract.get('status')!r}")
    return problems


REQUIREMENT_STATUSES_VOCABULARY = {"formalized", "unformalized", "rejected", "assumed", "needs_review"}
APPROVAL_STATES_VOCABULARY = {"unreviewed", "approved", "rejected"}


def check_agent_traceability_boundary(pack: Pack) -> dict:
    """Validate the reviewer-curated requirement-traceability fixture boundary.

    The fixture is pinned evidence input, never executed. Fail-closed controls:

    - provenance must be explicitly reviewer-curated; mined, LLM-only or
      unmarked provenance is never accepted as curated evidence
    - every clause link must target an atom present in the vendored
      ymd2ord.mm — a typo'd link is an integrity failure, never silent
    - honest gap rows (unformalized/rejected/needs_review) must not be
      laundered into formalized; approval states stay inside vocabulary and
      approved/rejected rows must name an actor
    - the fixture evidences requirement-intent linkage only: never host
      semantic equivalence, business adequacy, or human approval of the
      migration itself"""
    problems: list[str] = []
    raw = pack.get("agent_traceability.json")
    if raw is None:
        return {
            "name": "agent_traceability_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "reviewer-curated traceability fixture missing from the pinned pack — post-#492 packs must carry it",
        }
    doc = load_json_bytes(raw, "agent_traceability.json")
    if not isinstance(doc, dict):
        problems.append("traceability fixture is not a JSON object")
        doc = {}
    if doc.get("schema") != "mumei-agent.requirement-traceability/v1":
        problems.append("unexpected traceability schema — integrity violation")
    provenance = doc.get("provenance") or {}
    if provenance.get("kind") != "reviewer-curated":
        problems.append("provenance is not explicitly reviewer-curated — mined or LLM-only links are never curated evidence")
    contract_text = (pack.get("ymd2ord.mm") or b"").decode("utf-8", errors="replace")
    atom_names = set(re.findall(r"atom\s+([A-Za-z_][A-Za-z0-9_]*)", contract_text))
    requirements = doc.get("requirements", [])
    if not requirements:
        problems.append("traceability fixture carries no requirements")
    seen_ids: set[str] = set()
    formalized_without_link = 0
    for req in requirements if isinstance(requirements, list) else []:
        req_id = req.get("requirement_id", "?")
        if req_id in seen_ids:
            problems.append(f"duplicate requirement id: {req_id}")
        seen_ids.add(req_id)
        if not str(req_id).startswith("REQ-"):
            problems.append(f"requirement id outside canonical vocabulary: {req_id!r}")
        status = req.get("status")
        if status not in REQUIREMENT_STATUSES_VOCABULARY:
            problems.append(f"{req_id}: status outside vocabulary: {status!r}")
        approval = req.get("approval", {})
        state = approval.get("state")
        if state not in APPROVAL_STATES_VOCABULARY:
            problems.append(f"{req_id}: approval state outside vocabulary: {state!r}")
        elif state in ("approved", "rejected") and not approval.get("actor"):
            problems.append(f"{req_id}: {state} approval without an actor — approval laundering")
        links = req.get("linked_clauses", [])
        for link in links if isinstance(links, list) else []:
            atom = link.get("atom")
            if atom not in atom_names:
                problems.append(f"{req_id}: clause link targets absent atom: {atom!r}")
        if status == "formalized" and not links:
            formalized_without_link += 1
    # structural cross-check against the demo-local requirement rows: the
    # conversion must not drop rows — a dropped requirement is a silent pass
    rows_doc = load_json_bytes(pack.get("requirements.json") or b"{}", "requirements.json")
    row_ids = {f"REQ-{row['id']}" for row in rows_doc.get("requirements", []) if isinstance(row, dict) and row.get("id")}
    if row_ids and row_ids != seen_ids:
        missing = sorted(row_ids - seen_ids)
        extra = sorted(seen_ids - row_ids)
        if missing:
            problems.append(f"dropped requirements — rows present in requirements.json but absent from the fixture: {', '.join(missing)}")
        if extra:
            problems.append(f"fixture carries requirements with no source row: {', '.join(extra)}")

    status = "failed" if problems else "established"
    detail = "; ".join(problems) if problems else (
        f"curated traceability boundary validated: {len(requirements)} requirements, "
        f"{len(seen_ids)} unique ids, provenance reviewer-curated, all clause links target real atoms"
        + (f"; {formalized_without_link} formalized rows carry no clause link (honest not_established in roll-up)" if formalized_without_link else "")
    )
    return {
        "name": "agent_traceability_boundary",
        # Structural consistency of reviewer-curated linkage: never upgrades
        # to approval, host equivalence, or adequacy evidence.
        "edge_class": "assumed_correspondence",
        "status": status,
        "detail": detail,
    }


def check_agent_spec_quality_boundary(pack: Pack) -> dict:
    """Validate the additive agent specification-quality evidence boundary.

    Three independent fail-closed controls:

    - approval laundering: the pack entry for the producer must keep
      adoption_evidence false; marking generated evidence as adoption
      evidence is a hard failure, never a warning.
    - pinned producer-script boundary: the vendored script bytes (already
      digest-validated by content_identity) must carry the documented
      boundary markers — schema, deterministic-generation provenance,
      explicit not_established handling. Structural consistency only; this
      consumer never executes the script.
    - optional vendored generated artifact: when absent the additive
      evidence is explicitly not_established (never failure, never success);
      when present it is strictly validated and malformed, overclaiming or
      boundary-weakened content fails closed."""
    problems: list[str] = []
    notes: list[str] = []

    try:
        pack_doc = load_json_bytes(pack.get("pack.json") or b"{}", "pack.json")
    except ValueError as exc:
        return {"name": "agent_spec_quality_boundary", "edge_class": "assumed_correspondence", "status": "failed", "detail": f"pack.json unparseable — malformed metadata fails closed: {exc}"}
    entry = next(
        (a for a in pack_doc.get("artifacts", []) if a.get("id") == "agent_spec_quality_producer"),
        None,
    )
    if entry is None:
        problems.append("pack carries no agent_spec_quality_producer entry")
    else:
        if entry.get("adoption_evidence") is not False:
            problems.append(
                "approval laundering: generated-evidence producer entry is not pinned adoption_evidence false"
            )
        if entry.get("role") != "additive_evidence_producer":
            problems.append(f"unexpected producer role: {entry.get('role')!r}")

    script_raw = pack.get("agent_spec_quality_ymd2ord.py")
    if script_raw is None:
        problems.append("pinned producer script missing from evidence directory")
    else:
        script_text = script_raw.decode("utf-8", errors="replace")
        for marker, label in [
            ("mumei-demo.ymd2ord-agent-spec-quality/v0", "artifact schema constant"),
            ("deterministic-generation", "provenance marker"),
            ("not_established", "fail-closed unavailability handling"),
        ]:
            if marker not in script_text:
                problems.append(f"pinned producer script is missing the {label}")
        # note: negated boundary discussions ("never approval", "not host
        # semantic-equivalence evidence") legitimately mention those terms, so
        # laundering detection is limited to unambiguous positive markers
        for laundering in ("adoption_evidence = True", 'adoption_evidence": true', "adoption_evidence: true"):
            if laundering in script_text:
                problems.append(f"pinned producer script carries an approval-laundering marker: {laundering!r}")

    generated = pack.get("agent-spec-quality.json")
    if generated is None:
        notes.append("no vendored generated artifact: additive agent evidence is not_established here")
        artifact_state = "not_established"
    else:
        artifact_problems = validate_generated_artifact(generated)
        problems.extend(artifact_problems)
        artifact_state = "validated" if not artifact_problems else "failed"

    status = "failed" if problems else "established"
    detail = "; ".join(problems) if problems else (
        "additive evidence boundary validated structurally: producer pinned as non-adoption evidence, "
        "script boundary markers present, "
        + ("generated artifact absent (explicitly not_established)" if artifact_state == "not_established" else "generated artifact classification valid")
    )
    return {
        "name": "agent_spec_quality_boundary",
        # Structural consistency of producer-declared artifacts: this edge
        # never upgrades generated content to independent evidence, approval,
        # host semantic equivalence, or adequacy.
        "edge_class": "assumed_correspondence",
        "status": status,
        "detail": detail,
        "generated_artifact": artifact_state,
    }


def _snapshot(entry: dict | None) -> dict | None:
    if entry is None:
        return None
    raw_links = entry.get("linked_clauses", [])
    if not isinstance(raw_links, list):
        raw_links = []
    links = sorted(
        (dict(link) for link in raw_links if isinstance(link, dict)),
        key=lambda link: (link.get("atom", ""), link.get("clause_type", ""), link.get("clause_text", "")),
    )
    return {"status": entry.get("status"), "linked_clauses": links}


def check_epoch_refinement_boundary(pack: Pack) -> dict:
    """Independently validate the epoch-ordinal refinement chain boundary.

    This is structural consistency validation over pinned bytes. It never
    treats artifact creation as approval and never closes host-equivalence
    or business-adequacy gaps."""
    name = "epoch_refinement_boundary"
    edge_class = "assumed_correspondence"
    missing = [n for n in ("agent_traceability_before_epoch_refinement.json", "agent_traceability.json", "epoch_ordinal_refinement_review.json") if pack.get(n) is None]
    if missing:
        return {"name": name, "edge_class": edge_class, "status": "not_established", "detail": "refinement artifacts absent: " + ", ".join(missing)}
    try:
        before = load_json_bytes(pack.get("agent_traceability_before_epoch_refinement.json") or b"{}", "before traceability")
        after = load_json_bytes(pack.get("agent_traceability.json") or b"{}", "after traceability")
        review = load_json_bytes(pack.get("epoch_ordinal_refinement_review.json") or b"{}", "refinement review")
    except ValueError as exc:
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": str(exc)}
    if not all(isinstance(doc, dict) for doc in (before, after, review)):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "refinement artifacts must be JSON objects"}

    problems: list[str] = []
    if before.get("schema") != "mumei-agent.requirement-traceability/v1" or after.get("schema") != "mumei-agent.requirement-traceability/v1":
        problems.append("before/after traceability schema mismatch")
    if review.get("schema") != "mumei-agent.spec-refinement-review/v1":
        problems.append("unexpected refinement review schema")
    before_prov = before.get("provenance", {})
    after_prov = after.get("provenance", {})
    if not isinstance(before_prov, dict) or before_prov.get("kind") != "reviewer-curated-retrospective-reconstruction":
        problems.append("retrospective provenance hidden or recast")
    if not isinstance(after_prov, dict) or after_prov.get("kind") != "reviewer-curated":
        problems.append("after provenance is not reviewer-curated")
    boundary = review.get("evidence_boundary", "")
    if not isinstance(boundary, str) or not all(x in boundary for x in ("not approval", "host semantic equivalence", "business-domain adequacy")):
        problems.append("refinement evidence boundary missing or weakened")

    def trace_entries(doc: dict, label: str) -> dict:
        raw = doc.get("requirements", [])
        if not isinstance(raw, list):
            problems.append(f"{label} requirements must be a list")
            return {}
        entries = {}
        for item in raw:
            if not isinstance(item, dict):
                problems.append(f"{label} requirement entries must be objects")
                continue
            rid = item.get("requirement_id")
            if rid in entries:
                problems.append(f"{label} duplicate requirement id: {rid}")
            entries[rid] = item
        return entries

    before_entries = trace_entries(before, "before")
    after_entries = trace_entries(after, "after")
    for item in before_entries.values():
        approval = item.get("approval", {})
        if not isinstance(approval, dict) or approval.get("state") != "unreviewed":
            problems.append("retrospective before artifact fabricates historical approval")
            break
    refinements = review.get("refinements", []) if isinstance(review.get("refinements"), list) else []
    review_entries = {e.get("requirement_id"): e for e in refinements if isinstance(e, dict)}
    expected_ids = set(before_entries) | set(after_entries)
    if not expected_ids or set(review_entries) != expected_ids or len(review_entries) != len(refinements):
        problems.append("refinement entries do not cover exactly the before/after requirement ids without duplication")
    for rid in expected_ids & set(review_entries):
        entry = review_entries[rid]
        if entry.get("before") != _snapshot(before_entries.get(rid)) or entry.get("after") != _snapshot(after_entries.get(rid)):
            problems.append(f"{rid}: linkage snapshot inconsistent")
        approval = entry.get("approval", {})
        if not isinstance(approval, dict) or approval.get("state") not in {"unreviewed", "human_reviewed", "rejected"}:
            problems.append(f"{rid}: approval state outside refinement vocabulary")
        elif approval.get("state") in {"human_reviewed", "rejected"} and not approval.get("actor"):
            problems.append(f"{rid}: reviewed/rejected approval without actor")
    modified = sorted(rid for rid, entry in review_entries.items() if entry.get("change_type") == "modified")
    if modified != ["REQ-R4"]:
        problems.append(f"epoch chain must modify exactly REQ-R4, found {modified}")
    r4 = review_entries.get("REQ-R4", {})
    if r4.get("weakening") is not True or not r4.get("rationale"):
        problems.append("REQ-R4 possible-weakening flag or rationale missing")
    r4_approval = r4.get("approval", {})
    if not isinstance(r4_approval, dict) or r4_approval.get("state") != "unreviewed":
        problems.append("REQ-R4 artifact creation must remain unreviewed")
    def first_clause_text(snapshot: dict | None) -> str:
        links = (snapshot or {}).get("linked_clauses", [])
        if not isinstance(links, list) or not links or not isinstance(links[0], dict):
            return ""
        return links[0].get("clause_text", "")

    before_text = first_clause_text(r4.get("before"))
    after_text = first_clause_text(r4.get("after"))
    if "719162" not in before_text or "719163" in before_text:
        problems.append("before epoch constant missing or contaminated")
    if "719163" not in after_text or "719162" in after_text:
        problems.append("after epoch constant missing or contaminated")
    impacted = {(item.get("direction"), item.get("clause_text")) for item in r4.get("impacted_clauses", []) if isinstance(item, dict)} if isinstance(r4.get("impacted_clauses"), list) else set()
    if ("removed", before_text) not in impacted or ("added", after_text) not in impacted:
        problems.append("REQ-R4 impacted clauses do not preserve exact removed/added linkage")
    refs = r4.get("evidence_refs", [])
    if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) or ref.startswith("/") or ".." in ref for ref in refs):
        problems.append("REQ-R4 evidence references malformed or unsafe")
    elif not any(ref.endswith("mutation_controls.json") for ref in refs):
        problems.append("REQ-R4 shifted-epoch mutation evidence reference missing")

    return {
        "name": name,
        "edge_class": edge_class,
        "status": "failed" if problems else "established",
        "detail": "; ".join(problems) if problems else "refinement chain integrity structurally validated; it remains non-approval refinement evidence only",
    }


# --- producer edge-classification metadata cross-check (consumer-pilot#47) ---
#
# Contract: mumei docs/analysis/2026-12-03-producer-edge-metadata-contract.md.
# Producer metadata is producer_declared input only: these comparisons judge the
# producer's claims, they never reclassify any consumer edge and never upgrade a
# claim into independent evidence or semantic equality.
CONSUMER_STRENGTH_ORDER = [
    "assumed_correspondence",
    "producer_declared",
    "content_identity",
    "finite_observation",
    "translation_validation",
    "semantic_equality",
]
CONSUMER_KNOWN_CLASSES = set(CONSUMER_STRENGTH_ORDER) | {"unsupported", "not_established"}

# Taxonomy-version pinning (contract section 4.3): the consumer pins the taxonomy
# version it implements as a content digest over its pinned vocabulary, so a
# taxonomy change is visible in the pin itself. If producer metadata declares a
# taxonomy version that mismatches, the cross-check degrades to structural-only
# (the pre-metadata baseline) with an explicit note — never failing previously
# passable evidence. Producer metadata that declares no version is cross-checked
# under the consumer-pinned taxonomy with a note, since the metadata itself is
# additive-optional and unversioned emission predates versioning.
CONSUMER_TAXONOMY_VERSION = "consumer-taxonomy-sha256:" + sha256_bytes(
    "|".join(sorted(CONSUMER_KNOWN_CLASSES)).encode("utf-8")
)[:16]

# The consumer's own honest expectation of each artifact's evidence nature,
# derived consumer-side from artifact roles — never copied from producer
# metadata. The mutation matrix's content is finite sensitivity evidence (its
# rows are rerun through real verification); everything else is pinned bytes.
CONSUMER_PRODUCER_METADATA_EXPECTATIONS = {
    "requirements_artifact": "content_identity",
    "reviewed_contract": "content_identity",
    "fixture_documentation": "content_identity",
    "generated_weak_true_true_provenance": "content_identity",
    "mutation_control_matrix": "finite_observation",
    "agent_spec_quality_producer": "content_identity",
    "epoch_refinement_before_traceability": "content_identity",
    "reviewer_curated_traceability": "content_identity",
    "epoch_ordinal_refinement_review": "content_identity",
    "spec_validation_before_epoch_refinement": "content_identity",
    "spec_validation_after_epoch_refinement": "content_identity",
}


def check_producer_metadata(pack: Pack) -> dict:
    """Cross-check producer_classification fields as producer_declared claims.

    Verdicts follow the contract mismatch matrix: agreement passes; strictly
    weaker claims pass with an agree_conservative note; strictly stronger claims
    are producer_overclaim failures; unknown vocabulary, terminal absence classes
    as positive claims, and malformed metadata fail closed; absent metadata
    passes as not_established. Taxonomy-version mismatch degrades to
    structural-only with an explicit note."""
    name = "producer_metadata"
    edge_class = "producer_declared"
    raw = pack.get("pack.json")
    if raw is None:
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "pack.json missing — malformed metadata fails closed"}
    try:
        pack_doc = load_json_bytes(raw, "pack.json")
    except ValueError as exc:
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": f"pack.json unparseable — malformed metadata fails closed: {exc}"}
    artifacts = pack_doc.get("artifacts")
    if not isinstance(artifacts, list):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "pack artifacts missing or not a list — malformed metadata fails closed"}

    declared_version = pack_doc.get("producer_metadata_taxonomy_version")
    version_notes = []
    if declared_version is not None:
        if not isinstance(declared_version, str):
            return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "producer_metadata_taxonomy_version is not a string — malformed metadata fails closed"}
        if declared_version != CONSUMER_TAXONOMY_VERSION:
            return {
                "name": name,
                "edge_class": edge_class,
                "status": "not_established",
                "detail": (
                    f"taxonomy-version mismatch (producer '{declared_version}' vs consumer-pinned "
                    f"'{CONSUMER_TAXONOMY_VERSION}') — degraded to structural-only checking per contract; "
                    "previously passable evidence is unaffected"
                ),
            }
    else:
        version_notes.append("producer metadata declares no taxonomy version — cross-checked under consumer-pinned taxonomy")

    problems: list[str] = []
    notes: list[str] = list(version_notes)
    seen = 0
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            problems.append("artifact entry is not an object — malformed metadata fails closed")
            continue
        artifact_id = artifact.get("id")
        claim = artifact.get("producer_classification")
        if claim is None:
            notes.append(f"{artifact_id}: absent — not_established, never silent evidence")
            continue
        if not isinstance(claim, str):
            problems.append(f"{artifact_id}: producer_classification is not a string — malformed metadata fails closed")
            continue
        seen += 1
        if claim not in CONSUMER_KNOWN_CLASSES:
            problems.append(f"{artifact_id}: claim '{claim}' outside consumer-pinned vocabulary — unsupported, failing closed")
            continue
        if claim in ("unsupported", "not_established"):
            problems.append(f"{artifact_id}: terminal absence class '{claim}' used as a positive claim")
            continue
        expected = CONSUMER_PRODUCER_METADATA_EXPECTATIONS.get(artifact_id)
        if expected is None:
            notes.append(f"{artifact_id}: no consumer expectation — claim recorded, not cross-checked")
            continue
        if claim == expected:
            continue
        if CONSUMER_STRENGTH_ORDER.index(claim) < CONSUMER_STRENGTH_ORDER.index(expected):
            notes.append(f"{artifact_id}: agree_conservative — weaker claim '{claim}' vs expected '{expected}'")
        else:
            problems.append(f"{artifact_id}: producer_overclaim — '{claim}' is stronger than consumer-established '{expected}'")
    if problems:
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "; ".join(problems)}
    detail = f"{seen} producer claims cross-checked as producer_declared input (consumer taxonomy {CONSUMER_TAXONOMY_VERSION})"
    if notes:
        detail += "; " + "; ".join(notes)
    return {"name": name, "edge_class": edge_class, "status": "established", "detail": detail}


# --- refinement validation transitions (consumer-pilot#55) -------------------
# Independent recomputation of the producer's validation_transitions block:
# the consumer never executes producer comparison code and never trusts the
# producer-emitted classification. It re-derives atom/check transitions from
# the vendored spec-validation artifacts and compares fail-closed.

SPEC_VALIDATION_SCHEMA = "mumei-agent.spec-validation/v1"
VALIDATION_STATUSES_VOCAB = {"valid", "warning", "invalid", "unknown", "not_checkable"}
_NO_POSITIVE = {"unknown", "not_checkable"}
_POSITIVE = {"valid", "warning", "invalid"}
TRANSITION_CLASSIFICATIONS = {
    "contradiction_fixed", "contradiction_introduced", "contradiction_no_longer_observed",
    "warning_introduced", "warning_resolved", "checkability_gained", "checkability_lost",
    "no_positive_evidence_unchanged", "unchanged", "status_changed",
    "atom_added", "atom_removed", "malformed_check_status",
}


def _status_transitions(before_status: str, after_status: str) -> list[str]:
    out: list[str] = []
    if before_status != "invalid" and after_status == "invalid":
        out.append("contradiction_introduced")
    if before_status == "invalid" and after_status == "valid":
        out.append("contradiction_fixed")
    elif before_status == "invalid" and after_status != "invalid":
        out.append("contradiction_no_longer_observed")
    if before_status != "warning" and after_status == "warning":
        out.append("warning_introduced")
    if before_status == "warning" and after_status == "valid":
        out.append("warning_resolved")
    if before_status in _NO_POSITIVE and after_status in _POSITIVE:
        out.append("checkability_gained")
    if before_status in _POSITIVE and after_status in _NO_POSITIVE:
        out.append("checkability_lost")
    if not out:
        if before_status == after_status and before_status in _NO_POSITIVE:
            out.append("no_positive_evidence_unchanged")
        elif before_status == after_status:
            out.append("unchanged")
        else:
            out.append("status_changed")
    return out


def _validation_atom_index(artifact) -> tuple[dict | None, str | None]:
    if not isinstance(artifact, dict):
        return None, "validation artifact is not a JSON object"
    if artifact.get("schema") != SPEC_VALIDATION_SCHEMA:
        return None, "validation artifact schema mismatch"
    atoms = artifact.get("atoms")
    if not isinstance(atoms, list):
        return None, "validation artifact atoms missing"
    indexed: dict = {}
    for atom in atoms:
        if not isinstance(atom, dict) or not isinstance(atom.get("atom"), str):
            return None, "malformed atom entry"
        if atom.get("status") not in VALIDATION_STATUSES_VOCAB:
            return None, "atom status outside vocabulary"
        if atom["atom"] in indexed:
            return None, "duplicate atom"
        indexed[atom["atom"]] = atom
    return indexed, None


def recompute_validation_transitions(before: dict, after: dict) -> list[dict]:
    """Consumer-independent recomputation of atom/check transitions."""
    transitions: list[dict] = []
    for name in sorted(set(before) | set(after)):
        b = before.get(name)
        a = after.get(name)
        if b is None:
            transitions.append({"atom": name, "before_status": None, "after_status": a["status"], "classifications": ["atom_added"]})
            continue
        if a is None:
            transitions.append({"atom": name, "before_status": b["status"], "after_status": None, "classifications": ["atom_removed"]})
            continue
        entry = {
            "atom": name,
            "before_status": b["status"],
            "after_status": a["status"],
            "classifications": _status_transitions(b["status"], a["status"]),
        }
        check_transitions = []
        bchecks = b.get("checks") if isinstance(b.get("checks"), dict) else {}
        achecks = a.get("checks") if isinstance(a.get("checks"), dict) else {}
        for check_name in sorted(set(bchecks) | set(achecks)):
            bc = bchecks.get(check_name) if isinstance(bchecks.get(check_name), dict) else {}
            ac = achecks.get(check_name) if isinstance(achecks.get(check_name), dict) else {}
            bs = bc.get("status", "not_established")
            as_ = ac.get("status", "not_established")
            if bs == as_:
                continue
            if bs == "not_established" and as_ in _POSITIVE | {"unknown"}:
                cc = ["checkability_gained"]
            elif bs in _POSITIVE | {"unknown"} and as_ == "not_established":
                cc = ["checkability_lost"]
            elif (bs, as_) in (("not_established", "not_checkable"), ("not_checkable", "not_established")):
                cc = ["status_changed"]
            elif bs not in VALIDATION_STATUSES_VOCAB or as_ not in VALIDATION_STATUSES_VOCAB:
                cc = ["malformed_check_status"]
            else:
                cc = _status_transitions(bs, as_)
            check_transitions.append({"check": check_name, "before_status": bs, "after_status": as_, "classifications": cc})
        if check_transitions:
            entry["check_transitions"] = check_transitions
        transitions.append(entry)
    return transitions


def _transitions_equal(producer: list, recomputed: list) -> bool:
    return json.dumps(producer, sort_keys=True) == json.dumps(recomputed, sort_keys=True)


def check_spec_validation_boundary(pack: Pack) -> dict:
    """Structural consistency validation of the before/after spec-validation artifacts.

    Shares the canonical rules via spec_validation_boundary (consumer-pilot#63)
    — no producer scripts, no solver execution, structural consistency only,
    never independent solver evidence. Additionally cross-checks that the
    refinement review's atom_transitions statuses are consistent with the
    artifact statuses — a transition row contradicting its source artifacts is
    an integrity failure even when the recomputation check passes, because the
    recomputation proves internal agreement, not consistency with the pinned
    before/after validation status vocabulary."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from spec_validation_boundary import validate_spec_validation_doc
    problems: list[str] = []
    docs: dict[str, dict] = {}
    missing: list[str] = []
    for label, fname in (("before", "spec_validation_before_epoch_refinement.json"),
                         ("after", "spec_validation_after_epoch_refinement.json")):
        raw = pack.get(fname)
        if raw is None:
            missing.append(label)
            continue
        try:
            doc = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            problems.append(f"{label} spec-validation artifact malformed — fails closed")
            continue
        if not isinstance(doc, dict):
            problems.append(f"{label} spec-validation artifact is not a JSON object")
            continue
        docs[label] = doc
        sub, count, _warnings = validate_spec_validation_doc(doc)
        problems.extend(f"{label}: {p}" for p in sub)

    if len(missing) == 2 and not docs:
        # pre-#509 packs had no validation artifacts at all: complete absence
        # mirrors the transitions check's backward-compatible not_established.
        # Partial absence is never legacy — a pack that pinned one artifact
        # must have both, so one-sided absence is an integrity failure.
        return {
            "name": "spec_validation_boundary",
            "edge_class": "assumed_correspondence",
            "status": "not_established",
            "detail": ("before/after spec-validation artifacts absent — legacy pre-#509 pack shape, "
                       "backward-compatible not_established; nothing validated or invalidated"),
        }
    for label in missing:
        problems.append(f"{label} spec-validation artifact missing while its counterpart is present — "
                        "partial absence is not a legacy pack shape")

    problems.extend(_transitions_artifact_consistency(pack, docs))

    atom_total = sum(len(d.get("atoms", [])) for d in docs.values())
    detail = "; ".join(problems) if problems else (
        f"before/after spec-validation structural consistency validated ({atom_total} atoms over 2 artifacts), "
        "transitions statuses consistent with source artifacts — structural consistency only, "
        "never independent solver evidence, never approval or adequacy"
    )
    return {
        "name": "spec_validation_boundary",
        "edge_class": "assumed_correspondence",
        "status": "failed" if problems else "established",
        "detail": detail,
    }


def _transitions_artifact_consistency(pack: Pack, docs: dict) -> list[str]:
    problems: list[str] = []
    if len(docs) != 2:
        return problems  # artifact-level failures already reported; nothing consistent to cross-check
    review_raw = pack.get("epoch_ordinal_refinement_review.json")
    if review_raw is None:
        return problems  # legacy absence handled by the transitions check itself
    try:
        review = json.loads(review_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return problems
    transitions = review.get("validation_transitions") if isinstance(review, dict) else None
    if not isinstance(transitions, dict) or transitions.get("status") != "established":
        return problems
    before_atoms = {a.get("atom"): a.get("status") for a in docs["before"].get("atoms", []) if isinstance(a, dict)}
    after_atoms = {a.get("atom"): a.get("status") for a in docs["after"].get("atoms", []) if isinstance(a, dict)}
    for row in transitions.get("atom_transitions", []) or []:
        if not isinstance(row, dict):
            continue
        atom = row.get("atom")
        b_status = row.get("before_status")
        a_status = row.get("after_status")
        if atom in before_atoms and before_atoms[atom] != b_status:
            problems.append(f"{atom}: transitions before_status {b_status!r} contradicts artifact status {before_atoms[atom]!r}")
        if atom in after_atoms and after_atoms[atom] != a_status:
            problems.append(f"{atom}: transitions after_status {a_status!r} contradicts artifact status {after_atoms[atom]!r}")
    return problems


def check_refinement_validation_transitions(pack: Pack) -> dict:
    name = "refinement_validation_transitions"
    edge_class = "producer_declared"
    review_raw = pack.get("epoch_ordinal_refinement_review.json")
    if review_raw is None:
        return {"name": name, "edge_class": edge_class, "status": "not_established", "detail": "refinement review artifact absent — legacy evidence unaffected"}
    try:
        review = load_json_bytes(review_raw, "refinement review")
    except ValueError:
        return {"name": name, "edge_class": edge_class, "status": "not_established", "detail": "refinement review unparseable — byte-level checks report malformed evidence independently"}
    transitions_block = review.get("validation_transitions") if isinstance(review, dict) else None
    if transitions_block is None:
        return {"name": name, "edge_class": edge_class, "status": "not_established", "detail": "legacy refinement review without validation_transitions — backward-compatible not_established"}

    # approval laundering vector: the transitions block must never carry approval semantics
    def contains_approval(obj) -> bool:
        if isinstance(obj, dict):
            return "approval" in obj or any(contains_approval(v) for v in obj.values())
        if isinstance(obj, list):
            return any(contains_approval(v) for v in obj)
        return False
    if contains_approval(transitions_block):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "approval key embedded in validation_transitions — transition evidence is never approval"}

    # discover spec-validation artifacts by schema scan — no naming convention trusted
    validation_docs = []
    for fname, raw in sorted(pack.files.items()):
        if not fname.endswith(".json"):
            continue
        try:
            doc = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict) and doc.get("schema") == SPEC_VALIDATION_SCHEMA:
            validation_docs.append((fname, doc))
    if len(validation_docs) != 2:
        return {
            "name": name,
            "edge_class": edge_class,
            "status": "not_established",
            "detail": f"expected exactly 2 spec-validation artifacts for pairing, found {len(validation_docs)} — transition evidence unavailable; refinement/byte-level evidence unaffected",
        }
    doc_a, doc_b = validation_docs[0][1], validation_docs[1][1]
    atoms_a, err_a = _validation_atom_index(doc_a)
    atoms_b, err_b = _validation_atom_index(doc_b)
    if atoms_a is None or atoms_b is None:
        return {
            "name": name,
            "edge_class": edge_class,
            "status": "not_established",
            "detail": f"validation artifact malformed ({err_a or err_b}) — explicit not_established; existing refinement evidence unaffected",
        }

    producer_transitions = transitions_block.get("atom_transitions")
    if not isinstance(producer_transitions, list):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "producer atom_transitions missing or not a list — malformed transitions block"}

    # both orderings: filenames are untrusted, so accept the pairing when exactly
    # one ordering matches, or when both match (symmetric transition sets).
    fwd = recompute_validation_transitions(atoms_a, atoms_b)
    rev = recompute_validation_transitions(atoms_b, atoms_a)
    match_fwd = _transitions_equal(producer_transitions, fwd)
    match_rev = _transitions_equal(producer_transitions, rev)
    if not match_fwd and not match_rev:
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "independent recomputation does not agree with producer transitions — fabricated or drifted transition evidence fails closed"}

    # summary consistency: counts must match the producer transitions themselves
    summary = transitions_block.get("summary")
    if not isinstance(summary, dict):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "established comparison requires a summary object"}
    if summary.get("total_atoms") != len(producer_transitions):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "summary total_atoms inconsistent with transitions"}
    counts = summary.get("classification_counts")
    if not isinstance(counts, dict):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "classification_counts missing"}
    recomputed_counts: dict[str, int] = {}
    for entry in producer_transitions:
        for classification in entry.get("classifications", []):
            if classification not in TRANSITION_CLASSIFICATIONS:
                return {"name": name, "edge_class": edge_class, "status": "failed", "detail": f"transition classification '{classification}' outside pinned vocabulary"}
            recomputed_counts[classification] = recomputed_counts.get(classification, 0) + 1
    stripped = {k: v for k, v in counts.items() if v}
    if stripped != recomputed_counts:
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "classification_counts inconsistent with transitions"}

    provenance_note = ""
    before_prov = transitions_block.get("before_extraction_provenance")
    after_prov = transitions_block.get("after_extraction_provenance")
    if before_prov or after_prov:
        provenance_note = f"; extraction provenance before={before_prov} after={after_prov} (metadata only, never approval)"
    ordering = "both orderings symmetric" if match_fwd and match_rev else ("forward pairing" if match_fwd else "reverse pairing")
    directionality = ""
    if not (match_fwd and match_rev):
        directionality = (
            "; directionality is producer-claimed only — the vendored artifact pair is unordered, "
            "so a direction-inverted fabrication is indistinguishable from honest reversal without "
            "ordering provenance"
        )
    return {
        "name": name,
        "edge_class": edge_class,
        "status": "established",
        "detail": (
            f"independent recomputation agrees with producer transitions ({ordering}, "
            f"{len(producer_transitions)} atoms) — internal specification-quality transition evidence only, "
            "never approval/adequacy/host equivalence" + provenance_note + directionality
        ),
    }


def containment_report(problems: list[str]) -> dict:
    checks = [{
        "name": "evidence_containment",
        "edge_class": "content_identity",
        "status": "failed",
        "detail": "; ".join(problems),
    }]
    never = [
        {"edge": name, "status": "not_established", "detail": "never established by design"}
        for name in NEVER_ESTABLISHED
    ]
    return {
        "schema": REPORT_SCHEMA,
        "ok": False,
        "checks": checks,
        "semantic": sx.export_from_checks(checks, NEVER_ESTABLISHED),
        "never_established": never,
        "independence_disclosure": (
            "content identity, reference arithmetic, matrix structural consistency and "
            "boundary consistency are independent consumer recomputation. mumei verification "
            "and mutation reruns depend on trusting the explicitly supplied mumei binary; "
            "without it they are not_established, never silently skipped."
        ),
    }


def recheck(directory: Path, mumei_bin: str | None) -> dict:
    gate_problems: list[str] = []
    if ec.fixed_pack_shape_gate(directory, PACK_REQUIRED_FILES, PACK_OPTIONAL_FILES, label="ymd2ord pack", problems=gate_problems):
        return containment_report(gate_problems)
    pack = Pack(directory)
    checks = [
        check_content_identity(pack),
        check_requirement_matrix(pack),
        check_host_observations(pack),
        check_boundary_monotonicity(pack),
        check_weak_true_true_provenance(pack),
        check_agent_traceability_boundary(pack),
        check_agent_spec_quality_boundary(pack),
        check_epoch_refinement_boundary(pack),
        check_producer_metadata(pack),
        check_spec_validation_boundary(pack),
        check_refinement_validation_transitions(pack),
    ]
    structure, matrix = check_mutation_matrix_structure(pack)
    checks.append(structure)
    checks.extend(rerun_with_mumei(pack, mumei_bin, matrix))
    never = [
        {"edge": name, "status": "not_established", "detail": "never established by design"}
        for name in NEVER_ESTABLISHED
    ]
    ok = all(check["status"] in {"established", "not_established"} for check in checks) and all(
        check["status"] == "established"
        for check in checks
        if check["name"] in {"content_identity", "requirement_matrix", "host_observations", "weak_true_true_provenance", "mutation_matrix_structure"}
    )
    return {
        "schema": REPORT_SCHEMA,
        "ok": ok,
        "checks": checks,
        "semantic": sx.export_from_checks(checks, NEVER_ESTABLISHED),
        "never_established": never,
        "independence_disclosure": (
            "content identity, reference arithmetic, matrix structural consistency and "
            "boundary consistency are independent consumer recomputation. mumei verification "
            "and mutation reruns depend on trusting the explicitly supplied mumei binary; "
            "without it they are not_established, never silently skipped."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", type=Path, required=True)
    parser.add_argument("--mumei-bin", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = recheck(args.pack_dir, str(args.mumei_bin) if args.mumei_bin else None)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for check in report["checks"]:
            print(f"{check['status']:>15} [{check['edge_class']}] {check['name']}: {check['detail'][:100]}")
        print(f"overall: {'PASS' if report['ok'] else 'FAIL'}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
