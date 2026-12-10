#!/usr/bin/env python3
"""Consumer-owned structural mutation operators for contract-sensitivity evidence.

This module is an independent implementation of the finite operator family used
for the prompt-round2 antecedent-vacuity recheck. It never imports or executes
producer mutation machinery. The operators are syntactic transformations of a
reference port body, scoped to validation branches and implication antecedents.
Boolean connectives are matched structurally rather than logically normalized.

Boundary: mutant generation is structural evidence machinery only. A generated
or surviving mutant is not semantic-equivalence, correctness, extraction
fidelity, business adequacy, approval, productivity, or outcome-quality
evidence. Completeness is limited to the explicit grammar documented here.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

CLAUSE = re.compile(r"(?P<name>[A-Za-z_][\w.]*)\s*(?P<op><=|>=|<|>)\s*(?P<const>-?\d+)")
CONN = re.compile(r"\s*(&&|\|\|)\s*")
OPERATORS = ["drop-lower-bound", "drop-upper-bound", "widen-bound", "drop-rejection-path", "antecedent-vacuity"]


def strict_json(path: Path):
    def hook(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate key")
            out[key] = value
        return out
    return json.loads(path.read_text(), object_pairs_hook=hook)


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def split_port(text: str, atom: str) -> tuple[str, str, str] | None:
    """Return (prelude, header, body-section) for the final target atom.

    This is a small consumer-side parser for the corpus shape: one target atom
    whose body is introduced by literal ``body:``. It intentionally does not
    parse full Mumei syntax.
    """
    matches = list(re.finditer(rf"^(?:trusted\s+)?atom\s+{re.escape(atom)}\s*\(", text, re.MULTILINE))
    if not matches:
        return None
    match = matches[-1]
    next_atom = re.search(r"^(?:trusted\s+)?atom\s+[A-Za-z_][\w.]*\s*\(", text[match.end():], re.MULTILINE)
    search_end = len(text) if next_atom is None else match.end() + next_atom.start()
    body_at = text.find("body:", match.start(), search_end)
    if body_at < 0:
        return None
    return text[:match.start()], text[match.start():body_at], text[body_at:]


def scan_if_else(body: str, start: int) -> dict | None:
    """Scan ``if COND { THEN } else { REST }`` starting at an ``if`` keyword."""
    match = re.match(r"if\s+", body[start:])
    if not match:
        return None
    cond_start = start + match.end()
    open_then = body.find("{", cond_start)
    if open_then < 0:
        return None
    cond = body[cond_start:open_then].strip()

    def matching_brace(open_at: int) -> int | None:
        depth = 0
        for pos in range(open_at, len(body)):
            if body[pos] == "{":
                depth += 1
            elif body[pos] == "}":
                depth -= 1
                if depth == 0:
                    return pos
        return None

    close_then = matching_brace(open_then)
    if close_then is None:
        return None
    rest = body[close_then + 1:]
    else_match = re.match(r"\s*else\s*\{", rest)
    if not else_match:
        return None
    open_else = close_then + 1 + else_match.end() - 1
    close_else = matching_brace(open_else)
    if close_else is None:
        return None
    return {
        "if_start": start,
        "cond_start": cond_start,
        "cond_end": open_then,
        "cond": cond,
        "then": body[open_then + 1:close_then],
        "else": body[open_else + 1:close_else],
        "end": close_else + 1,
    }


def validation_branches(body: str) -> list[dict]:
    """Validation branches with a rejection payload and a happy-path payload.

    ``polarity`` records whether source clauses are written as rejection
    conditions (``if bad { reject }``) or acceptance conditions
    (``if good { happy } else { reject }``). A leading negated condition is
    unwrapped and the polarity is flipped, matching the branch semantics rather
    than its surface sign.
    """
    branches = []
    for match in re.finditer(r"\bif\s", body):
        branch = scan_if_else(body, match.start())
        if not branch:
            continue
        if "ok: false" in (branch["then"] or ""):
            polarity = "rejection"
            branch["happy"] = branch["else"]
        elif "ok: false" in (branch["else"] or ""):
            polarity = "acceptance"
            branch["happy"] = branch["then"]
        else:
            continue
        cond = branch["cond"]
        inner_start, inner_end = branch["cond_start"], branch["cond_end"]
        if re.match(r"!\s*\(", cond) and cond.rstrip().endswith(")"):
            open_at = cond.index("(")
            close_at = cond.rindex(")")
            inner = cond[open_at + 1:close_at]
            lead = len(inner) - len(inner.lstrip())
            trail = len(inner.rstrip())
            inner_start = branch["cond_start"] + open_at + 1 + lead
            inner_end = branch["cond_start"] + open_at + 1 + trail
            branch["cond"] = inner.strip()
            polarity = "acceptance" if polarity == "rejection" else "rejection"
        branch["polarity"] = polarity
        branch["clause_start"] = inner_start
        branch["clause_end"] = inner_end
        branches.append(branch)
    return branches


def clause_enforcement(clause: str, acceptance: bool = False) -> str | None:
    """Classify the input bound enforced when this clause rejects input.

    Rejecting ``x <= C``/``x < C`` enforces a lower accepted bound; rejecting
    ``x >= C``/``x > C`` enforces an upper accepted bound. In acceptance-form
    branches the clause itself is the happy-path guard, so the enforced domain
    direction is reversed.
    """
    match = CLAUSE.fullmatch(clause.strip())
    if not match:
        return None
    kind = "lower" if match.group("op") in ("<=", "<") else "upper"
    if acceptance:
        kind = "upper" if kind == "lower" else "lower"
    return kind


def negative_domain_mutants(body: str) -> list[dict]:
    """Generate boundary mutations for validation branches.

    Operators:
    - ``drop-lower-bound`` / ``drop-upper-bound``: remove one enforcing clause;
      a sole-clause validation degenerates to removing the whole branch.
    - ``widen-bound``: move one constant one unit in the direction that weakens
      rejection.
    - ``drop-rejection-path``: remove the validation branch and leave only the
      happy payload.
    """
    mutants: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(op: str, start: int, end: int, replacement: str, description: str) -> None:
        text = body[:start] + replacement + body[end:]
        if text == body or (op, text) in seen:
            return
        seen.add((op, text))
        mutants.append({
            "op": op,
            "at": start,
            "end": end,
            "replacement": replacement,
            "mutant": description,
            "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        })

    for branch in validation_branches(body):
        cond = branch["cond"]
        cond_start, cond_end = branch["clause_start"], branch["clause_end"]
        acceptance = branch["polarity"] == "acceptance"
        clauses = CONN.split(cond)
        comparisons = [part for part in clauses if CLAUSE.fullmatch(part.strip())]
        enforced: dict[str, str] = {}
        for clause in comparisons:
            kind = clause_enforcement(clause, acceptance)
            if kind is not None:
                enforced[clause.strip()] = kind

        happy = branch["happy"]
        for clause, kind in enforced.items():
            op_name = f"drop-{kind}-bound"
            if len(comparisons) > 1:
                index = clauses.index(next(part for part in clauses if part.strip() == clause))
                if index + 1 < len(clauses) and CONN.fullmatch(clauses[index + 1]):
                    new_cond = "".join(clauses[:index] + clauses[index + 2:])
                elif index - 1 >= 0 and CONN.fullmatch(clauses[index - 1]):
                    new_cond = "".join(clauses[:index - 1] + clauses[index + 1:])
                else:
                    continue
                if not new_cond.strip():
                    continue
                add(op_name, cond_start, cond_end, " " + new_cond.strip() + " ",
                    f"{op_name}: drop clause '{clause}' from validation condition")
            else:
                add(op_name, branch["if_start"], branch["end"], happy,
                    f"{op_name}: single-clause validation branch '{clause}' removed — falls through to happy path")

        for match in CLAUSE.finditer(cond):
            kind = clause_enforcement(match.group(0), acceptance)
            if kind is None:
                continue
            value = int(match.group("const"))
            source_op = match.group("op")
            weaker_direction_down = source_op in ("<=", "<")
            if acceptance:
                weaker_direction_down = not weaker_direction_down
            shifted = value - 1 if weaker_direction_down else value + 1
            abs_start = cond_start + match.start("const")
            abs_end = cond_start + match.end("const")
            add("widen-bound", abs_start, abs_end, str(shifted),
                f"widen-bound: constant {value} -> {shifted} (weaker rejection)")

        add("drop-rejection-path", branch["if_start"], branch["end"], happy,
            f"drop-rejection-path: validation branch '{cond[:40]}' removed — falls through to happy path")
    return mutants


def implication_antecedents(ensures: str) -> list[str]:
    """Input-side antecedents of implication-form ensures clauses.

    Output-conditional antecedents containing ``result`` are excluded because
    they describe outcome reachability, not input-domain exclusion.
    """
    guards: list[str] = []
    for match in re.finditer(r"=>", ensures):
        pos = match.start() - 1
        while pos >= 0 and ensures[pos] == " ":
            pos -= 1
        if pos < 0:
            continue
        if ensures[pos] == ")":
            depth = 0
            open_pos = pos
            while open_pos >= 0:
                if ensures[open_pos] == ")":
                    depth += 1
                elif ensures[open_pos] == "(":
                    depth -= 1
                    if depth == 0:
                        break
                open_pos -= 1
            guard = ensures[open_pos + 1:pos].strip() if open_pos >= 0 and depth == 0 else ""
        else:
            open_pos = pos
            while open_pos >= 0 and ensures[open_pos] not in "(&|":
                open_pos -= 1
            guard = ensures[open_pos + 1:pos + 1].strip()
        if guard and "result" not in guard and guard not in guards:
            guards.append(guard)
    return guards


def corrupt_first_literal(text: str) -> str | None:
    """Shift the first integer literal by +1, else flip the first boolean."""
    match = re.search(r"(?<![\w.\d])(\d+)(?![\w.\d])", text)
    if match:
        return text[:match.start(1)] + str(int(match.group(1)) + 1) + text[match.end(1):]
    match = re.search(r"\b(true|false)\b", text)
    if match:
        flipped = "false" if match.group(1) == "true" else "true"
        return text[:match.start(1)] + flipped + text[match.end(1):]
    return None


def antecedent_vacuity_mutants(body: str, ensures: str) -> list[dict]:
    """Generate guard-targeted corruption mutants.

    For each input-side implication guard ``g`` and validation happy payload
    ``H``, rewrite ``H`` as ``if (g) { H } else { Hc }`` where ``Hc`` corrupts
    one literal. Survival is at most finite vacuity-sensitivity evidence: when
    the guard-false region is already unreachable, survival is reachability
    noise and remains an upper-bound signal only.
    """
    guards = implication_antecedents(ensures)
    if not guards:
        return []
    mutants: list[dict] = []
    seen: set[str] = set()
    for branch in validation_branches(body):
        happy = branch.get("happy")
        if not happy or not happy.strip():
            continue
        corrupted = corrupt_first_literal(happy)
        if corrupted is None:
            continue
        branch_text = body[branch["if_start"]:branch["end"]]
        relative = branch_text.find(happy)
        if relative < 0:
            continue
        start = branch["if_start"] + relative
        end = start + len(happy)
        for guard in guards:
            replacement = f"if ({guard}) {{{happy}}} else {{{corrupted}}}"
            text = body[:start] + replacement + body[end:]
            if text in seen:
                continue
            seen.add(text)
            mutants.append({
                "op": "antecedent-vacuity",
                "at": start,
                "end": end,
                "replacement": replacement,
                "mutant": f"antecedent-vacuity: corrupt happy payload where guard '{guard[:40]}' is false",
                "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
            })
    return mutants


def round_robin_mutants(body: str, ensures: str, max_mutants: int = 24) -> tuple[list[dict], bool]:
    """Interleave the operator families and apply the finite per-case cap."""
    negative = negative_domain_mutants(body)
    vacuity = antecedent_vacuity_mutants(body, ensures)
    mutants: list[dict] = []
    pools = [negative, vacuity]
    while any(pools):
        for pool in pools:
            if pool:
                mutants.append(pool.pop(0))
    truncated = len(mutants) > max_mutants
    return mutants[:max_mutants], truncated


def corpus_case(case_dir: Path) -> dict:
    """Load one vendored corpus case and recompute its producer case hash."""
    meta = strict_json(case_dir / "contract.json")
    buggy = (case_dir / "buggy.mm").read_text()
    fixed = (case_dir / "fixed.mm").read_text()
    case_hash = hashlib.sha256(json.dumps([meta, buggy, fixed], sort_keys=True).encode()).hexdigest()
    parts = split_port(fixed, meta["atom"])
    if parts is None:
        raise ValueError(f"target atom missing from fixed port: {case_dir}")
    return {
        "id": meta["id"],
        "atom": meta["atom"],
        "meta": meta,
        "buggy_mm": buggy,
        "fixed_mm": fixed,
        "case_hash": case_hash,
        "prelude": parts[0],
        "header": parts[1],
        "body": parts[2],
    }


def load_corpus(root: Path) -> dict[str, dict]:
    """Load all vendored corpus cases keyed by case id."""
    cases = {}
    for contract in sorted(root.glob("*/*/*/contract.json")):
        case = corpus_case(contract.parent)
        if case["id"] in cases:
            raise ValueError(f"duplicate corpus case id {case['id']}")
        cases[case["id"]] = case
    return cases
