#!/usr/bin/env python3
"""Recompute the byte-established parts of the domain-lint baseline.

The vendored input is the historical measurement artifact recovered byte-for-byte
from mumei-demo git object 452c3793f40c09b6eca7a7d3b5c580cea188dbb6.  This
script recomputes raw false-acceptance rows and syntactic domain-evidence rows.
It deliberately does not manufacture the undocumented manual 'consumer-rejectable'
classification needed to reproduce 0.67/71.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

SCHEMA = 'mumei-audit-consumer-pilot.domain-lint-baseline-recompute/v0'
ARTIFACT_SHA256 = '4a1ab7f39ea0e8632dc61d8da00d24af6eb6296dca34f6be2d1b8654355fbd50'
ARTIFACT_BYTES = 417201
SOURCE_COMMIT = '2c19af7eb969aa699906bf5dfb838b715a3956ec'
SOURCE_BLOB = '452c3793f40c09b6eca7a7d3b5c580cea188dbb6'
SOURCE_PATH = 'proofs/results/llm-contract-openai__gpt-6-luna.json'

STRING = r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`[^`]*`"""


def scrub(text):
    return re.sub(STRING + r"|//[^\n]*|(?s:/\*.*?\*/)", " ", text)


def strip_wrapping_parens(text):
    text = text.strip()
    while text.startswith("(") and text.endswith(")"):
        depth = 0
        wraps = True
        for index, char in enumerate(text):
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0 and index != len(text) - 1:
                    wraps = False
                    break
        if not wraps:
            break
        text = text[1:-1].strip()
    return text


def trivial_clause(text):
    compact = re.sub(r"[\s()]+", "", text).removesuffix(";")
    return compact in {"", "true", "result==result"}


def top_level_conjuncts(text):
    text = strip_wrapping_parens(text)
    parts, start, depth = [], 0, 0
    i = 0
    while i < len(text):
        char = text[i]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        elif char == "&" and i + 1 < len(text) and text[i + 1] == "&" and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 2
            i += 1
        i += 1
    parts.append(text[start:].strip())
    return [part for part in parts if part]


def numeric_param_bounds(requires):
    integer = r"(?:\d+|\(0\s*-\s*\d+\))"
    bounds = {}
    flipped = {">": "<", "<": ">", ">=": "<=", "<=": ">="}
    for conjunct in top_level_conjuncts(requires):
        reversed_matches = [
            (m.group(3), flipped[m.group(2)], m.group(1))
            for m in re.finditer(rf"\b({integer})\s*(>=|>|<=|<)\s*([A-Za-z_]\w*)\b", conjunct)
        ]
        forward = [
            (m.group(1), m.group(2), m.group(3))
            for m in re.finditer(rf"\b([A-Za-z_]\w*)\s*(>=|>|<=|<)\s*({integer})\b", conjunct)
        ]
        for name, op, raw in forward + reversed_matches:
            negative = re.match(r"\(0\s*-\s*(\d+)\)", raw)
            value = -int(negative.group(1)) if negative else int(raw)
            entry = bounds.setdefault(name, {"lower": None, "upper": None})
            if op in (">", ">="):
                if entry["lower"] is None or value > entry["lower"][0]:
                    entry["lower"] = (value, op == ">")
            else:
                if entry["upper"] is None or value < entry["upper"][0]:
                    entry["upper"] = (value, op == "<")
    return bounds


def domain_shrinking_evidence(requires, ensures):
    requires_text = scrub(requires)
    ensures_text = scrub(ensures)
    rows = []
    if not trivial_clause(requires_text):
        rejection_implications = []
        for conjunct in top_level_conjuncts(ensures_text):
            impl = (re.match(r"^\((.*)\)\s*=>\s*(.*)$", conjunct)
                    or re.match(r"^(.*?)\s*=>\s*(.*)$", conjunct))
            if not impl:
                continue
            consequence = impl.group(2).strip()
            if (re.match(r"^\(?\s*!\s*result\.ok\s*\)?$", consequence)
                    or re.match(r"^\(?\s*result\.ok\s*==\s*false\s*\)?$", consequence)):
                rejection_implications.append(impl.group(1))
        for name, entry in sorted(numeric_param_bounds(requires_text).items()):
            lower, upper = entry["lower"], entry["upper"]
            if lower is None and upper is None:
                continue
            excluded_parts = []
            bound_parts = []
            if lower is not None:
                value, strict = lower
                bound_parts.append(f"{value} {'<' if strict else '<='} {name}")
                excluded_parts.append(f"{name} <= {value}" if strict else f"{name} < {value}")
            if upper is not None:
                value, strict = upper
                bound_parts.append(f"{name} {'<' if strict else '<='} {value}")
                excluded_parts.append(f"{name} >= {value}" if strict else f"{name} > {value}")
            refers = any(re.search(rf"\b{re.escape(name)}\b", guard) for guard in rejection_implications)
            rows.append({
                "kind": "domain_shrinking_precondition",
                "parameter": name,
                "bound": " and ".join(bound_parts),
                "excluded_region": " or ".join(excluded_parts),
                "rejection_specified_in_ensures": bool(refers),
            })
    for conjunct in top_level_conjuncts(ensures_text):
        match = (re.match(r"^\((.*)\)\s*=>\s*(.*)$", conjunct)
                 or re.match(r"^(.*?)\s*=>\s*(.*)$", conjunct))
        if not match:
            continue
        guard, consequence = match.group(1).strip(), match.group(2).strip()
        if not guard or trivial_clause(guard):
            continue
        positive = (re.search(r"\bresult\.ok\b", consequence) is not None
                    and not re.search(r"!\s*\(?\s*result\.ok|result\.ok\s*==\s*false", consequence))
        rows.append({
            "kind": "guarded_ensures_exclusion",
            "guard": guard,
            "consequence": consequence[:120],
            "unconstrained_region": f"inputs where NOT ({guard})",
            "consequence_is_positive_ok": bool(positive),
        })
    return rows


def compact_row(row):
    if row['kind'] == 'domain_shrinking_precondition':
        return {
            'kind': row['kind'],
            'parameter': row['parameter'],
            'bound': row['bound'],
            'excluded_region': row['excluded_region'],
            'rejection_specified_in_ensures': row['rejection_specified_in_ensures'],
        }
    return {
        'kind': row['kind'],
        'guard': row['guard'],
        'consequence_is_positive_ok': row['consequence_is_positive_ok'],
    }


def recompute(artifact_path):
    raw = Path(artifact_path).read_bytes()
    artifact = json.loads(raw)
    rounds = []
    for index, run in enumerate(artifact['runs'], 1):
        fa = []
        for case in run:
            if case['buggy']['outcome'] == 'proven' and case['fixed']['outcome'] == 'proven':
                rows = [compact_row(row) for row in domain_shrinking_evidence(case['contract']['requires'], case['contract']['ensures'])]
                fa.append({
                    'id': case['id'],
                    'evidence_rows': rows,
                    'evidence_row_count': len(rows),
                    'evidence_kinds': sorted({row['kind'] for row in rows}),
                })
        rounds.append({
            'round': index,
            'cases': len(run),
            'raw_false_acceptance_ids': [row['id'] for row in fa],
            'raw_false_acceptance_count': len(fa),
            'rows_with_any_domain_evidence': sum(1 for row in fa if row['evidence_row_count']),
            'presence_based_evidence_surviving_count': sum(1 for row in fa if not row['evidence_row_count']),
            'false_acceptance_rows': fa,
        })
    return {
        'schema': SCHEMA,
        'input_artifact': {
            'path': str(artifact_path),
            'sha256': hashlib.sha256(raw).hexdigest(),
            'bytes': len(raw),
            'expected_sha256_match': hashlib.sha256(raw).hexdigest() == ARTIFACT_SHA256,
            'expected_bytes_match': len(raw) == ARTIFACT_BYTES,
            'git_recovery': {
                'repository': 'mumei-lang/mumei-demo',
                'commit_containing_measurement_doc_and_input': SOURCE_COMMIT,
                'git_blob_sha1': SOURCE_BLOB,
                'path': SOURCE_PATH,
                'command': f'git show {SOURCE_COMMIT}:{SOURCE_PATH}',
            },
        },
        'rounds': rounds,
        'raw_false_acceptance_mean_per_71': sum(row['raw_false_acceptance_count'] for row in rounds) / len(rounds),
        'presence_based_evidence_surviving_mean_per_71': sum(row['presence_based_evidence_surviving_count'] for row in rounds) / len(rounds),
        'pinned_rule_evidence_surviving_mean_per_71': sum(row['presence_based_evidence_surviving_count'] for row in rounds) / len(rounds),
        'producer_reported_baseline': {
            'consumer_rejectable_counts': [4, 3, 2],
            'evidence_surviving_counts': [0, 1, 1],
            'evidence_surviving_mean_per_71': 2 / 3,
            'survivor_ids': ['RS01-D12', 'PY04-D10'],
        },
        'derivation_gap': {
            'pinned_presence_rule_established': True,
            'pinned_rule': 'mumei-demo#746 defines the secondary metric as the count of buggy-proven rows flagged by domain evidence; evidence-surviving rows are unflagged rows',
            'producer_report_rule_established': False,
            'reason': 'the 0.67/71 report applies an undocumented narrower relevance judgment instead of the pinned any-domain-evidence-row rule',
            'reported_survivors_with_visible_lint_rows': {
                'RS01-D12': 'round 2 row has one domain_shrinking_precondition row',
                'PY04-D10': 'rounds 2 and 3 rows have one guarded_ensures_exclusion row each',
            },
            'consequence': 'producer-reported 0.67/71 remains not_established; under the pinned #746 presence rule the recomputed evidence-surviving mean is 0/71',
        },
        'boundary': 'byte recovery, raw false-acceptance row recomputation and syntactic lint-row recomputation only; no semantic adequacy, consumer acceptance decision, correctness, or outcome-quality verdict',
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('artifact', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = recompute(args.artifact)
    text = json.dumps(result, indent=2, sort_keys=True) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
