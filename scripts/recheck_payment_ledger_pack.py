#!/usr/bin/env python3
"""Independent consumer re-check of the pinned payment-ledger evidence pack.

Consumer-owned validation over vendored bytes. It never executes producer
scripts. It establishes content identity, finite arithmetic observations,
structural matrix/provenance integrity, and documented evidence boundaries;
it never establishes host semantic equivalence, business adequacy, or
production payment behavior.
"""

from __future__ import annotations

import argparse
import hashlib
import sys as _sxsys
from pathlib import Path as _P2

_sxsys.path.insert(0, str(_P2(__file__).resolve().parent))
import json
import sys
from pathlib import Path

import evidence_containment as ec
import semantic_export as sx

REPORT_SCHEMA = "mumei-audit-consumer-pilot.payment-ledger-recheck/v0"
REQUIREMENT_IDS = [*(f"P{i}" for i in range(1, 9)), *(f"L{i}" for i in range(1, 7)), *(f"X{i}" for i in range(1, 5))]
BUSINESS_ROWS = {"P6", "P7", "L2", "L6"}
NEVER_ESTABLISHED = [
    "host_semantic_equivalence",
    "business_domain_adequacy",
    "overdraft_legality_decision",
    "rounding_policy_adequacy",
    "remainder_ownership_decision",
    "production_payment_behavior",
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# Compile-time closed set of the payment-ledger flat pack — the exact vendored
# basenames. Anything outside this set is a closed-set violation, never read.
PACK_REQUIRED_FILES = (
    "PINNED_SOURCE.json",
    "README.md",
    "agent_traceability.json",
    "mutation_controls.json",
    "pack.json",
    "payment_ledger.mm",
    "requirements.json",
    "spec_validation_current.json",
    "template_split_cents_provenance.mm",
)


class Pack:
    def __init__(self, directory: Path, allowed=PACK_REQUIRED_FILES):
        self.directory = directory
        self.files = {}
        if directory.is_dir():
            for name in sorted(allowed):
                candidate = directory / name
                if candidate.is_file():
                    self.files[name] = candidate.read_bytes()

    def get(self, name: str) -> bytes | None:
        return self.files.get(name)


def load_json(data: bytes | None, what: str) -> dict:
    if data is None:
        raise ValueError(f"{what} is missing")
    try:
        value = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{what} is not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise TypeError(f"{what} must be a JSON object")
    return value


def result(name: str, edge: str, problems: list[str], success: str, missing: bool = False) -> dict:
    if missing:
        return {"name": name, "edge_class": edge, "status": "not_established", "detail": success}
    return {
        "name": name,
        "edge_class": edge,
        "status": "failed" if problems else "established",
        "detail": "; ".join(problems) if problems else success,
    }


CHECK_EDGE_CLASSES = {
    "content_identity": "content_identity",
    "template_provenance": "content_identity",
    "pinned_source_provenance": "content_identity",
    "requirement_matrix": "content_identity",
    "host_observations": "finite_observation",
    "mutation_matrix": "content_identity",
    "traceability_boundary": "assumed_correspondence",
    "documented_boundaries": "content_identity",
    "producer_metadata": "producer_declared",
}


# Consumer-pinned strength ordering and taxonomy version, matching the shared
# producer-metadata contract implemented for ymd2ord in this repository. The
# taxonomy digest is computed over the pinned vocabulary so a taxonomy change
# is visible in the pin itself.
CONSUMER_STRENGTH_ORDER = [
    "assumed_correspondence",
    "producer_declared",
    "content_identity",
    "finite_observation",
    "translation_validation",
    "semantic_equality",
]
CONSUMER_KNOWN_CLASSES = set(CONSUMER_STRENGTH_ORDER) | {"unsupported", "not_established"}
CONSUMER_TAXONOMY_VERSION = "consumer-taxonomy-sha256:" + sha256(
    "|".join(sorted(CONSUMER_KNOWN_CLASSES)).encode("utf-8")
)[:16]

# The consumer's own honest expectation of each artifact's evidence nature,
# derived consumer-side from artifact roles — never copied from producer
# metadata. The mutation matrix is finite sensitivity evidence (its rows are
# re-executable through real verification); everything else is pinned bytes.
CONSUMER_PRODUCER_METADATA_EXPECTATIONS = {
    "requirements_artifact": "content_identity",
    "reviewed_contract": "content_identity",
    "fixture_documentation": "content_identity",
    "template_split_cents_provenance": "content_identity",
    "mutation_control_matrix": "finite_observation",
    "curated_traceability": "content_identity",
    "spec_validation_current": "content_identity",
}


def safe(check, pack: Pack) -> dict:
    try:
        return check(pack)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        name = check.__name__.removeprefix("check_")
        edge = CHECK_EDGE_CLASSES.get(name, "content_identity")
        return {"name": name, "edge_class": edge, "status": "failed", "detail": f"malformed evidence: {exc}"}


def check_content_identity(pack: Pack) -> dict:
    doc = load_json(pack.get("pack.json"), "pack.json")
    problems = []
    if doc.get("schema") != "mumei-demo.payment-ledger-evidence-pack/v0":
        problems.append("unexpected pack schema")
    artifacts = doc.get("artifacts", [])
    if not isinstance(artifacts, list) or not artifacts:
        problems.append("artifacts missing or not a list")
    expected_artifacts = [
        "requirements_artifact",
        "reviewed_contract",
        "fixture_documentation",
        "template_split_cents_provenance",
        "mutation_control_matrix",
        "curated_traceability",
        "spec_validation_current",
    ]
    artifact_ids = [a.get("id") for a in artifacts if isinstance(a, dict)] if isinstance(artifacts, list) else []
    if artifact_ids != expected_artifacts:
        problems.append("artifact ids do not match the pinned payment-ledger evidence set exactly once and in order")
    basenames = [Path(str(a.get("path", ""))).name for a in artifacts if isinstance(a, dict)] if isinstance(artifacts, list) else []
    if len(basenames) != len(set(basenames)):
        problems.append("artifact basenames are duplicated")
    for artifact in artifacts if isinstance(artifacts, list) else []:
        if not isinstance(artifact, dict):
            problems.append("artifact row is not an object")
            continue
        name = Path(str(artifact.get("path", ""))).name
        data = pack.get(name)
        if data is None:
            problems.append(f"missing {name}")
        elif sha256(data) != artifact.get("sha256"):
            problems.append(f"digest mismatch for {name}")
        if artifact.get("edge_class") != "content_identity":
            problems.append(f"{name} edge class is not content_identity")
    never = doc.get("never_established", [])
    if not isinstance(never, list) or set(never) != set(NEVER_ESTABLISHED) or len(never) != len(NEVER_ESTABLISHED):
        problems.append("pack never_established boundary is missing, weakened, or duplicated")
    return result("content_identity", "content_identity", problems, "all artifact digests match the pinned pack bytes")


def check_pinned_source_provenance(pack: Pack) -> dict:
    doc = load_json(pack.get("PINNED_SOURCE.json"), "PINNED_SOURCE.json")
    problems = []
    if doc.get("schema") != "mumei-audit-consumer-pilot.pinned-evidence-source/v0":
        problems.append("unexpected pinned-source schema")
    if doc.get("producer_repository") != "mumei-lang/mumei-demo":
        problems.append("unexpected producer repository")
    revision = doc.get("producer_revision", "")
    if not isinstance(revision, str) or len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        problems.append("producer revision is not an immutable lowercase 40-hex commit")
    if doc.get("producer_paths_prefix") != "scenarios/real_migration_payment_ledger/":
        problems.append("unexpected producer path prefix")
    return result("pinned_source_provenance", "content_identity", problems, "consumer acquisition provenance is explicit and immutably revision-pinned")


def check_template_provenance(pack: Pack) -> dict:
    doc = load_json(pack.get("pack.json"), "pack.json")
    rows = [a for a in doc.get("artifacts", []) if isinstance(a, dict) and a.get("id") == "template_split_cents_provenance"]
    problems = []
    if len(rows) != 1:
        problems.append("template provenance artifact missing or duplicated")
    else:
        row = rows[0]
        if row.get("role") != "provenance_only" or row.get("adoption_evidence") is not False:
            problems.append("template provenance is not pinned as provenance-only non-adoption evidence")
    return result("template_provenance", "content_identity", problems, "pre-existing template remains provenance-only and cannot launder adoption trust")


def req_doc(pack: Pack) -> dict:
    return load_json(pack.get("requirements.json"), "requirements.json")


def check_requirement_matrix(pack: Pack) -> dict:
    doc = req_doc(pack)
    problems = []
    rows = doc.get("requirements", [])
    if not isinstance(rows, list):
        return result("requirement_matrix", "content_identity", ["requirements must be a list"], "")
    ids = [r.get("id") for r in rows if isinstance(r, dict)]
    if ids != REQUIREMENT_IDS:
        problems.append("requirement ids do not match the expected P/L/X matrix exactly once and in order")
    by_id = {r.get("id"): r for r in rows if isinstance(r, dict)}
    for rid in BUSINESS_ROWS:
        row = by_id.get(rid, {})
        if row.get("status") != "needs_review":
            problems.append(f"business row {rid} is not needs_review")
        decision = row.get("business_decision", "")
        if not isinstance(decision, str) or not decision.startswith("OPEN"):
            problems.append(f"business row {rid} decision is missing or no longer openly unresolved")
    boundary = doc.get("evidence_boundary", "")
    if not isinstance(boundary, str) or "mathematical validation never evidences their adequacy" not in boundary or "not host semantic-equivalence proof" not in boundary:
        problems.append("evidence boundary omits business-adequacy or host-equivalence exclusion")
    for rid in ("P1", "L4"):
        if by_id.get(rid, {}).get("status") != "formalized":
            problems.append(f"negative-amount boundary row {rid} is not visibly formalized")
    for rid in ("L3", "L5"):
        if by_id.get(rid, {}).get("status") != "unformalized":
            problems.append(f"account auto-creation boundary row {rid} is not visibly unformalized")
    for rid in ("X1", "X2", "X3", "X4"):
        if by_id.get(rid, {}).get("status") != "rejected":
            problems.append(f"unsupported edge {rid} is not rejected")
    return result("requirement_matrix", "content_identity", problems, "requirement matrix preserves business-decision visibility and unsupported-edge boundaries")


def split(amount: int, count: int) -> int:
    return amount // count


def fee(amount: int, bp: int) -> int:
    return amount * bp // 10000


def payout(amount: int, count: int, bp: int) -> dict:
    f = fee(amount, bp)
    distributable = amount - f
    share = split(distributable, count)
    return {"fee_cents": f, "share_cents": share, "remainder_cents": distributable - share * count}


def check_host_observations(pack: Pack) -> dict:
    doc = req_doc(pack)
    observations = doc.get("host_observations", [])
    problems = []
    if not isinstance(observations, list) or not observations:
        problems.append("host observations missing")
    for row in observations if isinstance(observations, list) else []:
        try:
            inp = row["input"]
            fn = inp["function"]
            if fn == "split_cents":
                expected = split(inp["amount_cents"], inp["recipient_count"])
            elif fn == "fee_cents":
                expected = fee(inp["amount_cents"], inp["basis_points"])
            elif fn == "payout_summary":
                expected = payout(inp["amount_cents"], inp["recipient_count"], inp["fee_basis_points"])
            else:
                problems.append(f"unknown observation function {fn}")
                continue
            if expected != row.get("output"):
                problems.append(f"observation mismatch for {fn} {inp}: pinned {row.get('output')} vs consumer-computed {expected}")
            if row.get("edge") not in {"finite_observation", "finite_observation_boundary"}:
                problems.append(f"observation for {fn} uses non-finite edge {row.get('edge')}")
        except (KeyError, TypeError, ZeroDivisionError) as exc:
            problems.append(f"malformed observation row: {exc}")
    return result("host_observations", "finite_observation", problems, "finite host observations agree with consumer-owned arithmetic recomputation; finite evidence only")


def check_mutation_matrix(pack: Pack) -> dict:
    doc = load_json(pack.get("mutation_controls.json"), "mutation_controls.json")
    contract = (pack.get("payment_ledger.mm") or b"").decode("utf-8", errors="replace")
    rows = doc.get("mutations", [])
    problems = []
    if [r.get("id") for r in rows if isinstance(r, dict)] != [f"M{i}" for i in range(1, 8)]:
        problems.append("mutation ids M1-M7 are not present exactly once and in order")
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            problems.append("mutation row is not an object")
            continue
        expected = row.get("expected")
        sensitivity = row.get("sensitivity")
        if (expected, sensitivity) not in {("rejected", "rejecting"), ("accepted", "insensitive")}:
            problems.append(f"{row.get('id')} invalid expected/sensitivity pair")
        if row.get("id") in {"M2", "M7"} and expected != "accepted":
            problems.append(f"{row.get('id')} fidelity-gap mutation was laundered into rejection evidence")
        if row.get("id") not in {"M2", "M7"} and expected != "rejected":
            problems.append(f"{row.get('id')} rejecting control missing")
        atom = row.get("atom", "")
        if not isinstance(atom, str) or f"atom {atom}" not in contract:
            problems.append(f"{row.get('id')} mutation atom missing from reviewed contract")
        old = row.get("old", "")
        if not isinstance(old, str) or old not in contract:
            problems.append(f"{row.get('id')} mutation target text absent from reviewed contract")
        elif contract.count(old) != 1:
            problems.append(f"{row.get('id')} mutation target text is not atom-unique")
    boundary = doc.get("evidence_boundary", "")
    if "not host semantic-equivalence proof" not in boundary:
        problems.append("mutation boundary omits host-equivalence exclusion")
    return result("mutation_matrix", "content_identity", problems, "mutation matrix structure and target anchors validate; accepted rows remain explicit fidelity gaps")


def check_traceability_boundary(pack: Pack) -> dict:
    doc = load_json(pack.get("agent_traceability.json"), "agent_traceability.json")
    contract = (pack.get("payment_ledger.mm") or b"").decode("utf-8", errors="replace")
    problems = []
    if doc.get("schema") != "mumei-agent.requirement-traceability/v1":
        problems.append("unexpected traceability schema")
    prov = doc.get("provenance", {})
    if not isinstance(prov, dict) or prov.get("kind") != "reviewer-curated":
        problems.append("traceability provenance is not reviewer-curated")
    rows = doc.get("requirements", [])
    if not isinstance(rows, list):
        return result("traceability_boundary", "assumed_correspondence", ["traceability requirements must be a list"], "")
    by_id = {r.get("requirement_id"): r for r in rows if isinstance(r, dict)}
    expected = {"REQ-" + rid for rid in REQUIREMENT_IDS if not rid.startswith("X")}
    if set(by_id) != expected or len(by_id) != len(rows):
        problems.append("traceability requirement ids do not exactly cover non-rejected requirement rows without duplication")
    for rid in BUSINESS_ROWS:
        row = by_id.get("REQ-" + rid, {})
        approval = row.get("approval", {})
        if row.get("status") != "needs_review" or not isinstance(approval, dict) or approval.get("state") != "unreviewed":
            problems.append(f"business row {rid} approval laundering or status drift")
    for row in rows:
        if not isinstance(row, dict):
            problems.append("traceability row is not an object")
            continue
        approval = row.get("approval", {})
        if not isinstance(approval, dict) or approval.get("state") not in {"approved", "unreviewed"}:
            problems.append(f"{row.get('requirement_id')} approval state outside pinned vocabulary")
        elif approval.get("state") == "approved" and not approval.get("actor"):
            problems.append(f"{row.get('requirement_id')} approved without actor")
        links = row.get("linked_clauses", [])
        if not isinstance(links, list) or any(not isinstance(link, dict) for link in links):
            problems.append(f"{row.get('requirement_id')} linked clauses malformed")
        else:
            for link in links:
                atom = link.get("atom", "")
                if not isinstance(atom, str) or f"atom {atom}" not in contract:
                    problems.append(f"{row.get('requirement_id')} linked clause references unknown atom {atom}")
                if link.get("clause_type") not in {"requires", "ensures"}:
                    problems.append(f"{row.get('requirement_id')} linked clause type outside requires/ensures")
    return result("traceability_boundary", "assumed_correspondence", problems, "curated traceability is structurally consistent and business rows remain honestly unreviewed")


def check_spec_validation_boundary(pack: Pack) -> dict:
    """Structural consistency validation of the contemporaneous spec-validation artifact.

    Shares the canonical rules with the easter3 lane via spec_validation_boundary
    (consumer-pilot#63 — no duplicated rule logic). Never executes producer
    scripts or the solver — structural consistency only, never independent
    solver evidence."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from spec_validation_boundary import structural_detail, validate_spec_validation_doc
    raw = pack.get("spec_validation_current.json")
    if raw is None:
        return {
            "name": "spec_validation_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "spec-validation artifact missing from the vendored pack — post-#515 packs must carry it",
        }
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {
            "name": "spec_validation_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "spec-validation artifact malformed — fails closed, never silently skipped",
        }
    if not isinstance(doc, dict):
        return {
            "name": "spec_validation_boundary",
            "edge_class": "assumed_correspondence",
            "status": "failed",
            "detail": "spec-validation artifact is not a JSON object — fails closed",
        }
    problems, atom_count, warning_count = validate_spec_validation_doc(doc)
    return {
        "name": "spec_validation_boundary",
        "edge_class": "assumed_correspondence",
        "status": "failed" if problems else "established",
        "detail": structural_detail(problems, atom_count, warning_count),
    }


def check_documented_boundaries(pack: Pack) -> dict:
    readme = (pack.get("README.md") or b"").decode("utf-8", errors="replace").lower()
    contract = (pack.get("payment_ledger.mm") or b"").decode("utf-8", errors="replace")
    problems = []
    for text in ("non-negative", "dynamic accounts", "ledger history", "exceptions", "host semantic equivalence"):
        if text not in readme:
            problems.append(f"README boundary text missing: {text}")
    for atom in ("split_cents", "fee_cents", "transfer_conservation_residual", "new_source_balance", "payout_remainder_cents"):
        if f"atom {atom}" not in contract:
            problems.append(f"reviewed contract missing atom {atom}")
    if "amount_cents >= 0" not in contract or "recipient_count > 0" not in contract:
        problems.append("non-negative arithmetic domain preconditions absent")
    return result("documented_boundaries", "content_identity", problems, "division-domain and unsupported-edge documentation is present")


def check_producer_metadata(pack: Pack) -> dict:
    """Cross-check producer_classification fields as producer_declared claims.

    Verdicts follow the shared contract mismatch matrix: agreement passes;
    strictly weaker claims pass with an agree_conservative note; strictly
    stronger claims are producer_overclaim failures; unknown vocabulary,
    terminal absence classes as positive claims, and malformed metadata fail
    closed; absent metadata passes as not_established. Taxonomy-version
    mismatch degrades to structural-only with an explicit note — never failing
    previously passable evidence."""
    name = "producer_metadata"
    edge_class = "producer_declared"
    pack_doc = load_json(pack.get("pack.json"), "pack.json")
    artifacts = pack_doc.get("artifacts")
    if not isinstance(artifacts, list):
        return {"name": name, "edge_class": edge_class, "status": "failed", "detail": "pack artifacts missing or not a list — malformed metadata fails closed"}

    declared_version = pack_doc.get("producer_metadata_taxonomy_version")
    notes: list[str] = []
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
        notes.append("producer metadata declares no taxonomy version — cross-checked under consumer-pinned taxonomy")

    problems: list[str] = []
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
        detail += "; notes: " + " | ".join(notes)
    return {"name": name, "edge_class": edge_class, "status": "established", "detail": detail}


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


def recheck(directory: Path) -> dict:
    gate_problems: list[str] = []
    if ec.fixed_pack_shape_gate(directory, PACK_REQUIRED_FILES, label="payment-ledger pack", problems=gate_problems):
        return containment_report(gate_problems)
    pack = Pack(directory)
    checks = [safe(fn, pack) for fn in (
        check_content_identity,
        check_pinned_source_provenance,
        check_template_provenance,
        check_requirement_matrix,
        check_host_observations,
        check_mutation_matrix,
        check_traceability_boundary,
        check_spec_validation_boundary,
        check_documented_boundaries,
        check_producer_metadata,
    )]
    never = [{"edge": edge, "status": "not_established", "detail": "never established by design"} for edge in NEVER_ESTABLISHED]
    ok = all(c["status"] in {"established", "not_established"} for c in checks)
    return {
        "schema": REPORT_SCHEMA,
        "ok": ok,
        "checks": checks,
        "never_established": never,
        # additive lane-semantic-export/v0: checks are the lane's genuine
        # edge-level recomputations — digest identity stays byte-level,
        # observations/producer surfaces never upgrade
        "semantic": sx.export_from_checks(checks, NEVER_ESTABLISHED),
        "independence_disclosure": "Content identity, arithmetic observations, matrix structure and boundary consistency are independently recomputed consumer-side. No producer scripts are executed. Business adequacy, production payment correctness, and host semantic equivalence remain outside this evidence.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-dir", type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = recheck(args.pack_dir)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for check in report["checks"]:
            print(f"{check['status']:>15} [{check['edge_class']}] {check['name']}: {check['detail'][:100]}")
        print(f"overall: {'PASS' if report['ok'] else 'FAIL'}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
