"""Consumer-side independent narrow_domain mechanical rules (consumer-pilot).

Independently re-implemented from the mumei-demo#571 public merged content —
never imported, never executed producer code. The consumer re-implements only
the minimal mechanical rules needed to re-verify a narrow_domain application:

- domain_restriction exact shape validation ({atom, clause_type, parameter,
  added_constraint} — all non-empty strings, clause_type exactly "requires",
  parameter must appear as a token in added_constraint)
- depth-aware top-level `&&` conjunct splitting
- whitespace-insensitive exact normalization (whitespace collapse + balanced
  outer-paren stripping)
- requires-clause region location inside .mm spec text
- narrowing recomputation: confirmatory (constraint already an exact top-level
  conjunct — no edit) or strengthened (mechanical conjunction splice
  `old && (added)`), with byte-preservation outside the clause region

These rules are text mechanics only — they judge nothing about adequacy or
correctness of a narrowing, only whether the vendored after bytes are exactly
what the mechanical rules produce.
"""

from __future__ import annotations

import re

RESTRICTION_KEYS_EXACT = {"atom", "clause_type", "parameter", "added_constraint"}

COMMAND_V0_KEYS = {"affected_rows", "decision", "lane", "rationale", "requirement_id", "schema"}
COMMAND_V1_SCHEMA = "mumei-demo.human-decision-command/v1"


def validate_v1_command_shape(command: object) -> list[str]:
    """v1 commands are exactly v0 keys plus exactly one additional key
    domain_restriction, and exactly narrow_domain decisions — anything else is
    a schema/decision mismatch failing closed."""
    problems: list[str] = []
    if not isinstance(command, dict):
        return ["command is not an object — malformed shapes fail closed"]
    keys = set(command)
    extra = keys - COMMAND_V0_KEYS - {"domain_restriction"}
    missing = COMMAND_V0_KEYS - keys
    if extra or missing:
        problems.append(f"v1 command keys diverge from v0+domain_restriction — extra {sorted(extra)}, missing {sorted(missing)}")
    if "domain_restriction" not in keys:
        problems.append("v1 command lacks domain_restriction — v1 is exactly the narrow_domain carrying schema")
    if command.get("schema") != COMMAND_V1_SCHEMA:
        problems.append(f"command schema {command.get('schema')!r} is not {COMMAND_V1_SCHEMA}")
    if command.get("decision") != "narrow_domain":
        problems.append(
            f"v1 command decision {command.get('decision')!r} is not narrow_domain — "
            "v1 carries exactly narrow_domain; any other decision is a schema/decision mismatch"
        )
    return problems


def validate_domain_restriction(obj: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(obj, dict):
        return ["domain_restriction is not an object — malformed shapes fail closed"]
    keys = set(obj)
    if keys != RESTRICTION_KEYS_EXACT:
        return [
            (
                f"domain_restriction keys must be exactly {sorted(RESTRICTION_KEYS_EXACT)} — "
                f"extra {sorted(keys - RESTRICTION_KEYS_EXACT)}, missing {sorted(RESTRICTION_KEYS_EXACT - keys)}; fail closed"
            )
        ]
    for key in sorted(RESTRICTION_KEYS_EXACT):
        if not isinstance(obj[key], str) or not obj[key].strip():
            problems.append(f"domain_restriction.{key} missing or not a non-empty string — malformed restrictions fail closed")
    if obj.get("clause_type") != "requires":
        problems.append("domain_restriction.clause_type must be exactly 'requires' — narrowing strengthens preconditions only")
    param = obj.get("parameter")
    constraint = obj.get("added_constraint")
    if isinstance(param, str) and param.strip() and isinstance(constraint, str) and constraint.strip() and not re.search(r"\b" + re.escape(param.strip()) + r"\b", constraint):
        problems.append(
            f"domain_restriction.parameter {param!r} never appears as a token in added_constraint — cross-field contradiction fails closed"
        )
    return problems


def split_top_level_conjuncts(clause: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    i = 0
    while i < len(clause):
        ch = clause[i]
        if ch == "(":
            depth += 1
            current.append(ch)
            i += 1
        elif ch == ")":
            depth = max(0, depth - 1)
            current.append(ch)
            i += 1
        elif ch == "&" and i + 1 < len(clause) and clause[i + 1] == "&" and depth == 0:
            parts.append("".join(current))
            current = []
            i += 2
        else:
            current.append(ch)
            i += 1
    parts.append("".join(current))
    return parts


def normalized(text: str) -> str:
    compact = "".join(text.split())
    while compact.startswith("(") and compact.endswith(")"):
        depth = 0
        balanced_outer = True
        for index, ch in enumerate(compact):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and index != len(compact) - 1:
                    balanced_outer = False
                    break
        if not balanced_outer or depth != 0:
            break
        compact = compact[1:-1]
    return compact


def locate_requires_region(spec_text: str, atom: str) -> tuple[int, int] | None:
    marker = f"atom {atom}("
    atom_index = spec_text.find(marker)
    if atom_index == -1:
        return None
    requires_index = spec_text.find("requires:", atom_index)
    if requires_index == -1:
        return None
    ensures_index = spec_text.find("ensures:", atom_index)
    if ensures_index != -1 and ensures_index < requires_index:
        return None
    next_atom = spec_text.find("\natom ", atom_index + 1)
    if next_atom != -1 and next_atom < requires_index:
        return None
    start = requires_index + len("requires:")
    end = spec_text.find(";", start)
    if end == -1:
        return None
    if ensures_index != -1 and end > ensures_index:
        return None
    return (start, end)


def count_atom_occurrences(spec_text: str, atom: str) -> int:
    return spec_text.count(f"atom {atom}(")


def is_confirmatory(clause_text: str, added_constraint: str) -> bool:
    added_norm = normalized(added_constraint)
    if not added_norm:
        return False
    return any(normalized(conjunct) == added_norm for conjunct in split_top_level_conjuncts(clause_text))


def recompute_narrowing(spec_before: str, *, atom: str, added_constraint: str) -> dict:
    """Independently recompute what the after-spec must be. Returns dict with
    status strengthened/confirmatory/not_established and expected spec text.
    never fabricates: unknown/ambiguous atom or unlocatable clause is
    not_established with problems."""
    occurrences = count_atom_occurrences(spec_before, atom)
    if occurrences == 0:
        return {"status": "not_established", "problems": [f"atom {atom!r} absent from the before spec — narrowing never guessed"]}
    if occurrences > 1:
        return {"status": "not_established", "problems": [f"atom {atom!r} ambiguous ({occurrences} occurrences) in the before spec — narrowing never guessed"]}
    region = locate_requires_region(spec_before, atom)
    if region is None:
        return {"status": "not_established", "problems": [f"atom {atom!r} requires clause not locatable — narrowing never guessed"]}
    start, end = region
    clause_text = spec_before[start:end]
    if is_confirmatory(clause_text, added_constraint):
        return {"status": "confirmatory", "spec_text": spec_before}
    new_clause = clause_text.rstrip() + f" && ({added_constraint.strip()})"
    new_text = spec_before[:start] + new_clause + spec_before[end:]
    if new_text[:start] != spec_before[:start] or new_text[start + len(new_clause):] != spec_before[end:]:
        return {"status": "not_established", "problems": ["splice boundary verification failed — fail closed"]}
    return {"status": "strengthened", "spec_text": new_text}
