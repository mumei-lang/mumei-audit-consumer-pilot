"""Shared helpers for lane-semantic-export/v0 blocks (consumer-pilot#104).

Lanes emit these exports only when they genuinely re-derive edge-level
evidence. Shape discipline matches the unified rollup's strict validation:
digest-layer edges are content identity with boolean ``established``;
semantic-layer edges carry boolean ``present`` only, never an
``established`` key — presence is never establishment.
"""
from __future__ import annotations

EXPORT_SCHEMA = "mumei-audit-consumer-pilot.lane-semantic-export/v0"


def digest_edge(name: str, established: bool, edge_class: str = "content_identity") -> dict:
    """Byte/content identity edge — independently recomputed by the consumer."""
    return {"name": name, "layer": "digest", "edge_class": edge_class, "established": bool(established)}


def semantic_edge(name: str, edge_class: str, present: bool) -> dict:
    """Semantic-layer edge — presence/classification only, never truth."""
    return {"name": name, "layer": "semantic", "edge_class": edge_class, "present": bool(present)}


def gap(name: str, edge_class: str) -> dict:
    return {"name": name, "edge_class": edge_class, "disposition": "fail_closed"}


def make_export(edges: list[dict], gaps: list[dict]) -> dict:
    return {
        "schema": EXPORT_SCHEMA,
        "edges": edges,
        "edges_not_established": gaps,
        "boundary": (
            "edge classification is consumer bookkeeping — never approval, correctness, "
            "adequacy or semantic equivalence; digest edges are byte/content identity only"
        ),
    }


NEVER_ESTABLISHED_CLASS = {
    "approval": "unsupported",
    "correctness": "unsupported",
    "production_adequacy": "unsupported",
    "business_adequacy": "unsupported",
    "semantic_equivalence": "semantic_equality",
    "traceability_coverage_as_approval": "unsupported",
    "mutation_acceptance_as_correctness": "unsupported",
}


def gaps_from_never_established(never_established: list) -> list[dict]:
    """Map a lane's never_established vocabulary to rollup gaps. Unknown
    entries degrade to ``unsupported`` — never silently dropped."""
    out = []
    for item in never_established or []:
        if isinstance(item, str):
            out.append(gap(item, NEVER_ESTABLISHED_CLASS.get(item, "unsupported")))
    return out


def merge_row_exports(row_exports: dict) -> dict:
    """Merge per-row exports into one lane-level export, prefixing edge and
    gap names with their row. Merging never invents coverage: every edge
    keeps its layer/class/shape exactly, only namespaced.

    Presence floor: a row whose export is missing or malformed is never
    silently skipped — partial coverage must not read as full coverage, so
    every absent row contributes an explicit ``<row>:semantic_export``
    not-established gap. Silent absence is coverage inflation."""
    edges: list[dict] = []
    gaps: list[dict] = []
    for row, export in sorted(row_exports.items()):
        # fail-closed shape floor: schema-valid is not enough — the internal
        # edges/edges_not_established lists must exist and be lists, or the
        # export is malformed and the row degrades to a gap. Never crash,
        # never silently pass partial structure.
        if (
            not isinstance(export, dict)
            or export.get("schema") != EXPORT_SCHEMA
            or not isinstance(export.get("edges"), list)
            or not isinstance(export.get("edges_not_established"), list)
        ):
            gaps.append(gap(f"{row}:semantic_export", "not_established"))
            continue
        for edge in export["edges"]:
            if isinstance(edge, dict):
                edges.append({**edge, "name": f"{row}:{edge.get('name')}"})
        for g in export["edges_not_established"]:
            if isinstance(g, dict):
                gaps.append({**g, "name": f"{row}:{g.get('name')}"})
    return make_export(edges, gaps)
