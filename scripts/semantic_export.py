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
        def _well_formed_members(items: list) -> bool:
            # member-level shape floor: a non-dict member or a member whose
            # name is absent/not a string must never be silently dropped or
            # fused into a 'None'-named edge — the whole row is malformed
            if not all(
                isinstance(m, dict) and isinstance(m.get("name"), str) and m["name"]
                for m in items
            ):
                return False
            # namespace discipline: the separator belongs to the merge, never
            # to members — a member name carrying ':' would let one row write
            # into another row's namespace or alias a fused name
            if any(":" in m["name"] for m in items):
                return False
            # duplicate member names within one row are aliasing — double
            # counting or shadowing, never well-formed
            names = [m["name"] for m in items]
            if len(names) != len(set(names)):
                return False
            return True

        if (
            not isinstance(export, dict)
            or export.get("schema") != EXPORT_SCHEMA
            or not isinstance(export.get("edges"), list)
            or not isinstance(export.get("edges_not_established"), list)
            or not _well_formed_members(export["edges"])
            or not _well_formed_members(export["edges_not_established"])
            # an edge and a gap sharing one name inside a row collide in the
            # fused namespace — established and not-established never alias
            or {e["name"] for e in export["edges"]} & {g["name"] for g in export["edges_not_established"]}
        ):
            gaps.append(gap(f"{row}:semantic_export", "not_established"))
            continue
        # row keys carrying ':' would poison the fused namespace
        if ":" in str(row):
            gaps.append(gap(f"{row}:semantic_export", "not_established"))
            continue
        for edge in export["edges"]:
            edges.append({**edge, "name": f"{row}:{edge['name']}"})
        for g in export["edges_not_established"]:
            gaps.append({**g, "name": f"{row}:{g['name']}"})
    return make_export(edges, gaps)


def export_from_checks(checks: list, never_established: list) -> dict:
    """Derive a lane export from a pack lane's per-check results. Each check
    is genuine edge-level consumer recomputation: content_identity checks
    recompute byte digests or structural byte-level comparisons (digest
    layer, boolean established); every other class stays semantic-layer
    presence — a finite observation, an assumed correspondence or a
    producer-declared surface, never truth. Checks whose names carry the
    merge separator or are malformed never enter the export."""
    edges: list[dict] = []
    gaps: list[dict] = []
    semantic_classes = {
        "finite_observation",
        "assumed_correspondence",
        "producer_declared",
        "translation_validation",
        "semantic_equality",
        "unsupported",
    }
    # reserved synthetic prefixes: a real check name must never occupy the
    # same flat namespace as the floor's synthetic gap names, or an
    # established edge and a not-established gap can coexist under one name
    reserved = ("malformed_check", "unclassifiable_check")
    for check in checks:
        # presence floor: a malformed or unclassifiable check is never
        # silently dropped — partial coverage must not read as full
        # coverage, so it surfaces as an explicit gap
        if not isinstance(check, dict):
            gaps.append(gap("malformed_check_entry", "not_established"))
            continue
        name = check.get("name")
        cls = check.get("edge_class")
        if (
            not isinstance(name, str)
            or not name
            or ":" in name
            or not isinstance(cls, str)
            or name.startswith(reserved)
        ):
            gaps.append(gap(f"malformed_check:{name if isinstance(name, str) and name and ':' not in name else 'unnamed'}", "not_established"))
            continue
        ok = check.get("status") == "established"
        if cls == "content_identity":
            edges.append(digest_edge(name, ok))
        elif cls in semantic_classes:
            edges.append(semantic_edge(name, cls, ok))
        else:
            # unknown class: the check recomputation exists but its class is
            # outside the pinned vocabulary — explicit gap, never silent
            gaps.append(gap(f"unclassifiable_check:{name}", "not_established"))
    # duplicate edge names inside one export are aliasing — double counting
    # or shadowing, so neither copy may count as coverage; both degrade to
    # an explicit malformed gap
    seen: dict[str, int] = {}
    for e in edges:
        seen[e["name"]] = seen.get(e["name"], 0) + 1
    deduped = []
    dropped: list[str] = []
    for e in edges:
        if seen[e["name"]] > 1:
            if e["name"] not in dropped:
                dropped.append(e["name"])
        else:
            deduped.append(e)
    for name in dropped:
        gaps.append(gap(f"malformed_check:{name}", "not_established"))
    # edge/gap name collision in the flat namespace is never allowed to
    # stand — degrade the colliding edge to a gap, never silently
    gap_names = {g["name"] for g in gaps}
    clean_edges = []
    for e in deduped:
        if e["name"] in gap_names:
            gaps.append(gap(f"malformed_check:{e['name']}", "not_established"))
        else:
            clean_edges.append(e)
    merged_gaps = gaps + gaps_from_never_established(never_established)
    # never-established gap names colliding with edges surface the collision
    # as an explicit gap — the edge never counts silently
    ne_names = {g["name"] for g in merged_gaps}
    final_edges = []
    for e in clean_edges:
        if e["name"] in ne_names:
            merged_gaps.append(gap(f"malformed_check:{e['name']}", "not_established"))
        else:
            final_edges.append(e)
    return make_export(final_edges, merged_gaps)
