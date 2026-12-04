"""Consumer-side independent reformulate mechanical rules (consumer-pilot).

Independently re-implemented from the mumei-demo#573 public merged content —
never imported, never executed producer code. Unlike narrowing, replacement
carries NO strengthening guarantee, so the consumer verifies exact mechanical
application plus exact/complete before-after disclosure — and nothing more.

- v2 command exact shape: v0 keys + exactly `revised_clauses`, decision exactly
  `reformulate` — schema/decision mismatch fails closed in both directions
- revised_clauses exact shape: [{atom, clause_type, clause_text}], exact keys,
  non-empty list, no duplicate (atom, clause_type) targets, clause_type in
  {requires, ensures} — body is implementation content, not a spec clause;
  clause_text never carries ';', 'body:', '\\natom ', or padding whitespace
- clause region location inside .mm spec text (requires/ensures, never body)
- replacement recomputation: exact mechanical splice per target clause, in
  command order, byte-invariant outside replaced regions; unknown/ambiguous
  atom or unlocatable clause is never guessed
"""

from __future__ import annotations

REVISED_CLAUSE_KEYS_EXACT = {"atom", "clause_type", "clause_text"}
CLAUSE_TYPES_ALLOWED = {"requires", "ensures"}

COMMAND_V0_KEYS = {"affected_rows", "decision", "lane", "rationale", "requirement_id", "schema"}
COMMAND_V2_SCHEMA = "mumei-demo.human-decision-command/v2"


def validate_v2_command_shape(command: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(command, dict):
        return ["command is not an object — malformed shapes fail closed"]
    keys = set(command)
    extra = keys - COMMAND_V0_KEYS - {"revised_clauses"}
    missing = COMMAND_V0_KEYS - keys
    if extra or missing:
        problems.append(f"v2 command keys diverge from v0+revised_clauses — extra {sorted(extra)}, missing {sorted(missing)}")
    if "revised_clauses" not in keys:
        problems.append("v2 command lacks revised_clauses — v2 is exactly the reformulate carrying schema")
    if command.get("schema") != COMMAND_V2_SCHEMA:
        problems.append(f"command schema {command.get('schema')!r} is not {COMMAND_V2_SCHEMA}")
    if command.get("decision") != "reformulate":
        problems.append(
            f"v2 command decision {command.get('decision')!r} is not reformulate — "
            "v2 carries exactly reformulate; any other decision is a schema/decision mismatch"
        )
    return problems


def validate_revised_clauses(obj: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(obj, list):
        return ["revised_clauses is not a list — malformed shapes fail closed"]
    if not obj:
        return ["revised_clauses is empty — a reformulate decision without exact revised content is meaningless, fail closed"]
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(obj):
        if not isinstance(item, dict):
            problems.append(f"revised_clauses[{index}] is not an object — malformed shapes fail closed")
            continue
        keys = set(item)
        if keys != REVISED_CLAUSE_KEYS_EXACT:
            problems.append(
                f"revised_clauses[{index}] keys must be exactly {sorted(REVISED_CLAUSE_KEYS_EXACT)} — "
                f"extra {sorted(keys - REVISED_CLAUSE_KEYS_EXACT)}, missing {sorted(REVISED_CLAUSE_KEYS_EXACT - keys)}; fail closed"
            )
            continue
        for key in sorted(REVISED_CLAUSE_KEYS_EXACT):
            if not isinstance(item[key], str) or not item[key].strip():
                problems.append(f"revised_clauses[{index}].{key} missing or not a non-empty string — malformed content fails closed")
        clause_type = item.get("clause_type")
        if isinstance(clause_type, str) and clause_type not in CLAUSE_TYPES_ALLOWED:
            problems.append(
                f"revised_clauses[{index}].clause_type {clause_type!r} outside {sorted(CLAUSE_TYPES_ALLOWED)} — "
                "body is implementation content, not a spec clause; unknown clause surfaces fail closed"
            )
        text = item.get("clause_text")
        if isinstance(text, str):
            if text != text.strip():
                problems.append(
                    f"revised_clauses[{index}].clause_text has leading/trailing whitespace — the replacement must be "
                    "exactly the human-typed bytes; normalization is never invented, fail closed"
                )
            if ";" in text:
                problems.append(
                    f"revised_clauses[{index}].clause_text contains ';' — the clause terminator can never be part of "
                    "clause content; structural corruption fails closed"
                )
            if "body:" in text or "\natom " in text:
                problems.append(
                    f"revised_clauses[{index}].clause_text contains structure keywords — clause content never carries "
                    "atom or body structure, fail closed"
                )
        pair = (item.get("atom", ""), item.get("clause_type", ""))
        if pair in seen:
            problems.append(f"revised_clauses[{index}] duplicates (atom, clause_type) {pair} — ambiguous replacement target, fail closed")
        seen.add(pair)
    return problems


def locate_clause_region(spec_text: str, atom: str, clause_type: str) -> tuple[int, int] | None:
    marker = f"atom {atom}("
    atom_index = spec_text.find(marker)
    if atom_index == -1:
        return None
    next_atom = spec_text.find("\natom ", atom_index + 1)
    atom_end = next_atom if next_atom != -1 else len(spec_text)
    label = f"{clause_type}:"
    label_index = spec_text.find(label, atom_index, atom_end)
    if label_index == -1:
        return None
    start = label_index + len(label)
    end = spec_text.find(";", start, atom_end)
    if end == -1:
        return None
    segment = spec_text[start:end]
    if "body:" in segment or "\natom " in segment:
        return None
    body_index = spec_text.find("body:", atom_index, atom_end)
    if body_index != -1 and label_index > body_index:
        return None
    return (start, end)


def recompute_reformulation(spec_before: str, replacements: list[dict]) -> dict:
    """Independently recompute the after-spec and exact disclosures. Applies
    replacements in command order — each splice is boundary-verified. Returns
    status reformulated/not_established; never partially applies."""
    disclosures: list[dict] = []
    new_text = spec_before
    for item in replacements:
        region = locate_clause_region(new_text, item["atom"], item["clause_type"])
        if region is None:
            return {
                "status": "not_established",
                "problems": [
                    f"atom {item['atom']!r} {item['clause_type']} clause not locatable in the vendored before bytes — replacement never guessed"
                ],
            }
        start, end = region
        before_text = new_text[start:end]
        replacement_content = " " + item["clause_text"]
        spliced = new_text[:start] + replacement_content + new_text[end:]
        if spliced[:start] != new_text[:start] or spliced[start + len(replacement_content):] != new_text[end:]:
            return {"status": "not_established", "problems": ["splice boundary verification failed — fail closed"]}
        disclosures.append({
            "atom": item["atom"],
            "clause_type": item["clause_type"],
            "before_exact": before_text,
            "after_exact": replacement_content,
        })
        new_text = spliced
    return {"status": "reformulated", "spec_text": new_text, "clause_diffs": disclosures}


def disclosures_match_exactly(disclosed: object, recomputed: list[dict], *, spec_file: str | None = None) -> list[str]:
    """Exactness/completeness verification of clause_diffs disclosure against
    independent recomputation. Keyed by (spec_file, atom, clause_type) —
    order-independent; key collisions or missing/extra entries fail closed."""
    problems: list[str] = []
    if not isinstance(disclosed, list):
        return ["application clause_diffs disclosure absent or not a list — exact before/after disclosure is mandatory, never optional"]
    def key_of(d):
        return (d.get("spec_file") if spec_file is None else spec_file if "spec_file" not in d else d.get("spec_file"), d.get("atom"), d.get("clause_type"))
    disc_map: dict = {}
    for d in disclosed:
        if not isinstance(d, dict):
            problems.append("clause_diffs entry is not an object — malformed disclosure fails closed")
            continue
        k = (d.get("spec_file"), d.get("atom"), d.get("clause_type"))
        if k in disc_map:
            problems.append(f"clause_diffs duplicate key {k} — order-dependent ambiguity fails closed")
            continue
        disc_map[k] = d
    rec_map: dict = {}
    for d in recomputed:
        k = (d.get("spec_file"), d.get("atom"), d.get("clause_type"))
        if k in rec_map:
            problems.append(f"recomputed disclosure duplicate key {k} — ambiguous replacement surface fails closed")
            continue
        rec_map[k] = d
    missing = sorted(set(rec_map) - set(disc_map), key=str)
    extra = sorted(set(disc_map) - set(rec_map), key=str)
    if missing:
        problems.append(f"clause_diffs omission — replacements applied but not disclosed: {missing}")
    if extra:
        problems.append(f"clause_diffs extra entries — disclosed replacements with no recomputed counterpart: {extra}")
    for k in sorted(set(rec_map) & set(disc_map), key=str):
        d, r = disc_map[k], rec_map[k]
        if d.get("before_exact") != r.get("before_exact"):
            problems.append(f"clause_diffs {k}: before_exact diverges from the vendored before bytes — disclosure inaccuracy fails closed")
        if d.get("after_exact") != r.get("after_exact"):
            problems.append(f"clause_diffs {k}: after_exact diverges from the exact human-typed replacement — disclosure inaccuracy fails closed")
    return problems
