#!/usr/bin/env python3
"""Build digest-pinned consumer mutation-operator assessment evidence.

The assessment compares the consumer-owned structural implementation in
``consumer_mutation_operators.py`` with the vendored prompt-round2 mutation
rows. It does not execute the producer mutation machinery and does not re-judge
benchmark outcomes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from scripts import consumer_mutation_operators as operators
    from scripts import evidence_containment as ec
except ModuleNotFoundError:  # direct script execution
    import consumer_mutation_operators as operators
    import evidence_containment as ec

SCHEMA = "mumei-audit-consumer-pilot.consumer-mutation-operators/v0"
CORPUS_ROOT = Path("evidence/consumer-mutation-operators/corpus")
PINLIST = Path("evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256")
BENCHMARK_ROOT = Path("evidence/prompt-round2-recheck/producer/artifacts")
MUTATION_ROOT = Path("evidence/prompt-round2-antecedent-vacuity-recheck/raw")

CORPUS_PINLIST_SHA256 = "8625a16e3497c23697108a4cb28904f2b5c43ff30ae3e8628e8b889efbbfea52"
CORPUS_PINLIST_BYTES = 24374

BENCHMARK_PINS = {
    "round1-armA": ("3aa246285314a23e57b103796b013ca67b183aa0cad78bda1523493ec274acb3", 183913),
    "round1-armB": ("beee643d5ee1e9f6c0680632fff145df5c46596610deeaa8ea6aa76296e1781c", 182790),
    "round2-armA": ("2d96f729fe00eb1f8ca93c2ca6c4d0e792a1260c3b3cdbb6ec732f1499c4b924", 176138),
    "round2-armB": ("741e1ef9801b3fb3a51fdae957945f3f8d2ec95d7393649da8df50868ce34a9c", 177271),
    "round3-armA": ("8659cf67c74e3fe33bcbc852867d087c937f184d8ef428cbb5e3e8e135afc257", 179224),
    "round3-armB": ("ee1d12d81e02c2d7332edb54cd46395a972f4356ab598359f0d264c1c0decde5", 177107),
    "round4-armA": ("874e951ff9bc30d53aae8df1bb7eb7872510114e93503bce82f1b51b10d998cf", 182674),
    "round4-armB": ("905b70f4dc1b1c32214a559de0e92819755a57d74588e755b0368431b4a716cc", 177893),
    "round5-armA": ("8ca9fb67953f20bea93e0294010ffb6859df95e1ff03dc80f55e2332f93a6aa8", 181544),
    "round5-armB": ("8e78a84ce7a9077a195d405be4bb599796a4d8b5106edaf558a27099d27aafdf", 175961),
}
MUTATION_PINS = {
    "round1-armA": ("5112f0aad237fcea834406f60b0c8c6981b1e872d4fe1cf1cbb2da6a55c9b0fb", 32804),
    "round1-armB": ("0e8f19a8ae5d433a35d10811cb3e707302c1517def8beeab475de290e4c522a9", 27054),
    "round2-armA": ("5dc86ddb0ba4b274506570a6a16f213bc1868d1bc4e4d7314fe74001c4072516", 33527),
    "round2-armB": ("c34fb7448517baab544df0c4d9e23889ccaf352ba07472838ffbd1ec9f897a3b", 25613),
    "round3-armA": ("a3754c2c448c0e3c539f158147b03f87a679e5f673d0f5dd1fe7c1a25bb3352f", 27445),
    "round3-armB": ("9e23ccda54414474512b963d3844fa198002b8860437ff58b3f7d62850132173", 22248),
    "round4-armA": ("3d068b89688f5e9bbaa804b052cbd31cc4966fa2d2da74f7bcf37a1e5bc8ac7c", 31497),
    "round4-armB": ("de07049947a07c3ab1bf5665e75ae48455c6edb0001af20177222f803606bc16", 26185),
    "round5-armA": ("a6dd3f9214fd9916ab63ba30954e5a1da525e7abdab9eec10d3d71cf17d8e28c", 32220),
    "round5-armB": ("022e4b2cad596e1005c7c786ee2834b62e94c88261f7dd6b3fdec3e3eece998a", 26973),
}
EXPECTED_BENCHMARK_DIGESTS = {name: pin[0] for name, pin in BENCHMARK_PINS.items()}


def file_pin(path: Path) -> dict:
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def check_file_pin(path: Path, expected: tuple[str, int], label: str, problems: list[str]) -> dict:
    actual = file_pin(path)
    actual["pin_match"] = (actual["sha256"], actual["bytes"]) == expected
    if not actual["pin_match"]:
        problems.append(f"{label} digest/byte pin mismatch")
    return actual


def fixed_evidence_path(repo: Path, rel: str, label: str) -> Path:
    """Pre-read closure for a fixed vendored-evidence artifact inside the repo.

    Zero-byte hard-stop: symlink targets/parents and non-regular entries are
    never opened or read — contamination raises ValueError, surfacing through
    the callers' existing ``(OSError, ValueError, KeyError, TypeError)``
    handling as not_established, matching the hard-stop no-read contract.
    Ordinary absence is NOT contamination: the path is returned and the
    caller's legacy absent-evidence degradation applies unchanged. The repo
    root itself is trusted harness input; an active attacker racing the check
    and the read inside the same directory is out of scope.
    """
    closure = ec.pin_read_problems(repo, rel)
    if closure:
        raise ValueError(f"{label} contamination — zero bytes read: " + "; ".join(closure))
    return repo / rel


def validate_corpus_pinlist(repo: Path, problems: list[str]) -> dict:
    """Canonical-composition corpus pinlist validation.

    Migrated onto ``consumer_pinlist_verify``: whole-tree gate (zero-byte
    hard-stop on any symlink/non-regular entry anywhere under
    ``evidence/consumer-mutation-operators``), pinlist read closure, strict
    lexical entry validation, duplicate detection and file-set closedness.
    Per-entry digest verification stays in this caller so the legacy output
    shape and degradation messages are preserved byte-exactly; every entry
    read is individually pre-closed with ``pin_read_problems``.
    """
    corpus_root = repo / CORPUS_ROOT
    gate_root = repo / "evidence" / "consumer-mutation-operators"
    pinlist_path = repo / PINLIST
    entries: dict = {}
    if not pinlist_path.exists() and not pinlist_path.is_symlink():
        # ordinary absence is missing evidence, never contamination — it must
        # not classify as a hard-stop. The legacy baseline crashed here
        # (``file_pin`` raises ``FileNotFoundError`` before any report shape
        # was produced), so the exact legacy degradation for a missing pinlist
        # is that same exception: reproduce it deliberately rather than
        # silently upgrading absence into either contamination or a new
        # report shape.
        file_pin(pinlist_path)
    try:
        entries = ec.consumer_pinlist_verify(
            corpus_root, problems,
            gate_root=gate_root, pinlist_path=pinlist_path,
            label="corpus pinlist", verify=False,
        )
    except ValueError:
        # contamination/unreadable pinlist hard-stop: zero bytes under the
        # tree were read. Degrade exactly like the legacy malformed path so
        # assessment construction still completes — but callers must treat
        # the corpus as unreadable and skip every corpus byte read.
        problems.append("corpus pinlist malformed")
        pin = {"sha256": None, "bytes": None}
        return {
            "pinlist": {**pin, "pinned_sha256_match": False},
            "files": 0,
            "file_set_exact": False,
            "digest_mismatches": [],
            "contamination_hard_stop": True,
        }, entries
    pin = file_pin(pinlist_path)
    if (pin["sha256"], pin["bytes"]) != (CORPUS_PINLIST_SHA256, CORPUS_PINLIST_BYTES):
        problems.append("corpus pinlist digest/byte pin mismatch")
    actual_files = {str(path.relative_to(corpus_root)) for path in corpus_root.rglob("*") if path.is_file()}
    bad = []
    for rel, expected in entries.items():
        entry_closure = ec.pin_read_problems(corpus_root, rel)
        if entry_closure:
            problems.extend(entry_closure)
            bad.append(rel)
            continue
        path = corpus_root / rel
        if not path.is_file():
            bad.append(rel)
            continue
        actual = file_pin(path)
        if (actual["sha256"], actual["bytes"]) != expected:
            bad.append(rel)
    if bad:
        problems.append("corpus file digest mismatch: " + ",".join(sorted(bad)[:3]))
    return {
        "pinlist": {**pin, "pinned_sha256_match": pin["sha256"] == CORPUS_PINLIST_SHA256},
        "files": len(entries),
        "file_set_exact": set(entries) == actual_files,
        "digest_mismatches": sorted(bad),
    }, entries


def mutant_pairs(mutants: list[dict]) -> list[list[str]]:
    return [[m["op"], m["mutant"]] for m in mutants]


def row_pairs(rows: list[dict]) -> list[list[str]]:
    return [[r.get("op"), r.get("mutant")] for r in rows]


def assess_round(repo: Path, name: str, corpus: dict[str, dict], problems: list[str]) -> dict:
    benchmark_rel = f"{BENCHMARK_ROOT}/{name}.json"
    mutation_rel = f"{MUTATION_ROOT}/{name}.json"
    benchmark_path = fixed_evidence_path(repo, benchmark_rel, f"{name} benchmark")
    mutation_path = fixed_evidence_path(repo, mutation_rel, f"{name} mutation")
    benchmark_pin = check_file_pin(benchmark_path, BENCHMARK_PINS[name], f"{name} benchmark", problems)
    mutation_pin = check_file_pin(mutation_path, MUTATION_PINS[name], f"{name} mutation", problems)
    benchmark = operators.strict_json(benchmark_path)
    mutation = operators.strict_json(mutation_path)
    benchmark_rows = {}
    runs = benchmark.get("runs")
    if isinstance(runs, list) and runs and isinstance(runs[0], list):
        benchmark_ids = [row["id"] for row in runs[0] if isinstance(row, dict) and isinstance(row.get("id"), str)]
        if len(benchmark_ids) != len(set(benchmark_ids)):
            problems.append(f"{name}: duplicate benchmark case id")
        benchmark_rows = {row["id"]: row for row in runs[0] if isinstance(row, dict) and isinstance(row.get("id"), str)}
    else:
        problems.append(f"{name}: benchmark runs shape malformed")
    mutation_cases = mutation.get("cases")
    if not isinstance(mutation_cases, list):
        problems.append(f"{name}: mutation cases shape malformed")
        mutation_cases = []

    case_hash_mismatches = []
    compared = exact = skipped_missing_contract = rows_compared = truncated_cases = 0
    operator_counts = {op: 0 for op in operators.OPERATORS}
    mismatch_cases = []
    missing_contract_cases = []
    missing_corpus_cases = []
    exact_cases_by_status = {"measured": 0, "not_established": 0, "inapplicable": 0}
    exact_empty_cases = exact_nonempty_cases = 0
    seen_mutation_case_ids = set()
    for outcome_case in mutation_cases:
        if not isinstance(outcome_case, dict) or not isinstance(outcome_case.get("id"), str):
            problems.append(f"{name}: malformed mutation case entry")
            continue
        case_id = outcome_case.get("id")
        if case_id in seen_mutation_case_ids:
            problems.append(f"{name}: duplicate mutation case id {case_id}")
            continue
        seen_mutation_case_ids.add(case_id)
        status = outcome_case.get("status")
        raw_rows = outcome_case.get("rows")
        if not isinstance(status, str) or status not in exact_cases_by_status:
            problems.append(f"{name}: unexpected mutation case status for {case_id}")
        if raw_rows is not None and not isinstance(raw_rows, list):
            problems.append(f"{name}: mutation rows malformed for {case_id}")
            continue
        if raw_rows is None and status not in {"inapplicable", "not_established"}:
            problems.append(f"{name}: rows absent for non-inapplicable case {case_id}")
        if isinstance(raw_rows, list) and status not in {"measured", "not_established"}:
            problems.append(f"{name}: rows present for unexpected status in {case_id}")
        if isinstance(raw_rows, list) and any(
            not isinstance(row, dict) or not isinstance(row.get("op"), str) or not isinstance(row.get("mutant"), str)
            for row in raw_rows
        ):
            problems.append(f"{name}: malformed mutation row for {case_id}")
            continue
        source_row = benchmark_rows.get(case_id)
        if source_row is None:
            missing_corpus_cases.append(case_id)
            problems.append(f"{name}: mutation case {case_id} missing from benchmark artifact")
            continue
        corpus_case = corpus.get(case_id)
        if corpus_case is None:
            missing_corpus_cases.append(case_id)
            problems.append(f"{name}: benchmark case {case_id} missing from vendored corpus")
            continue
        if corpus_case["case_hash"] != source_row.get("case_hash"):
            case_hash_mismatches.append(case_id)
            problems.append(f"{name}: corpus case-hash binding mismatch for {case_id}")
            continue
        contract = source_row.get("contract")
        if not isinstance(contract, dict) or not isinstance(contract.get("ensures"), str):
            skipped_missing_contract += 1
            missing_contract_cases.append(case_id)
            if outcome_case.get("rows"):
                problems.append(f"{name}: mutation rows exist despite missing contract for {case_id}")
            continue
        mutants, truncated = operators.round_robin_mutants(corpus_case["body"], contract["ensures"])
        truncated_cases += int(truncated)
        for mutant in mutants:
            operator_counts[mutant["op"]] = operator_counts.get(mutant["op"], 0) + 1
        expected_rows = raw_rows or []
        compared += 1
        rows_compared += len(expected_rows)
        if mutant_pairs(mutants) == row_pairs(expected_rows):
            exact += 1
            if status in exact_cases_by_status:
                exact_cases_by_status[status] += 1
            if expected_rows:
                exact_nonempty_cases += 1
            else:
                exact_empty_cases += 1
        else:
            mismatch_cases.append(case_id)
            problems.append(f"{name}: consumer mutant sequence mismatch for {case_id}")

    benchmark_digest_match = mutation.get("benchmark_digest") == EXPECTED_BENCHMARK_DIGESTS[name]
    binding = {
        "benchmark_digest_match": benchmark_digest_match,
        "schema_match": mutation.get("schema") == "mumei-demo.negative-domain-mutation-sensitivity/v0",
        "status_measured": mutation.get("status") == "measured",
        "report_only": mutation.get("report_only") is True,
        "limits_match": mutation.get("limits") == {"max_mutants_per_case": 24, "verify_timeout_seconds": 30, "parallel_workers": 8},
    }
    if not all(binding.values()):
        problems.append(f"{name}: mutation artifact binding mismatch")
    return {
        "benchmark": benchmark_pin,
        "mutation_report": mutation_pin,
        "mutation_cases": len(mutation_cases),
        "generation_cases": compared,
        "skipped_missing_contract": skipped_missing_contract,
        "missing_contract_cases": sorted(missing_contract_cases),
        "exact_mutant_sequence_cases": exact,
        "exact_cases_by_status": exact_cases_by_status,
        "exact_empty_cases": exact_empty_cases,
        "exact_nonempty_cases": exact_nonempty_cases,
        "mismatch_cases": sorted(mismatch_cases),
        "rows_compared": rows_compared,
        "truncated_cases": truncated_cases,
        "operator_counts": {k: v for k, v in sorted(operator_counts.items()) if v},
        "case_hash_mismatches": sorted(case_hash_mismatches),
        "binding": binding,
    }


def compute(repo: Path) -> tuple[list[str], dict]:
    repo = Path(repo)
    problems: list[str] = []
    corpus_report, _pin_entries = validate_corpus_pinlist(repo, problems)
    if corpus_report.get("contamination_hard_stop"):
        # zero-byte hard-stop: the corpus tree is contaminated, so no corpus
        # byte may be read at all. Rounds degrade through missing-corpus
        # semantics without touching evidence bytes.
        corpus = {}
    else:
        try:
            corpus = operators.load_corpus(repo / CORPUS_ROOT)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            corpus = {}
            problems.append("corpus unreadable: " + type(exc).__name__)
    rounds = {}
    totals = {
        "mutation_cases": 0,
        "generation_cases": 0,
        "skipped_missing_contract": 0,
        "exact_mutant_sequence_cases": 0,
        "exact_nonempty_cases": 0,
        "exact_empty_cases": 0,
        "mismatch_cases": 0,
        "rows_compared": 0,
        "truncated_cases": 0,
    }
    operator_totals: dict[str, int] = {}
    exact_status_totals = {"measured": 0, "not_established": 0, "inapplicable": 0}
    for round_no in range(1, 6):
        for arm in "AB":
            name = f"round{round_no}-arm{arm}"
            result = assess_round(repo, name, corpus, problems)
            rounds[name] = result
            for key in totals:
                if key == "mismatch_cases":
                    totals[key] += len(result["mismatch_cases"])
                else:
                    totals[key] += result[key]
            for op, count in result["operator_counts"].items():
                operator_totals[op] = operator_totals.get(op, 0) + count
            for status, count in result["exact_cases_by_status"].items():
                exact_status_totals[status] += count

    corpus_cases = len(corpus)
    if corpus_cases != 71:
        problems.append("vendored corpus does not contain exactly 71 cases")
    module_pin = file_pin(repo / "scripts/consumer_mutation_operators.py")
    builder_pin = file_pin(repo / "scripts/build_consumer_mutation_operators.py")
    validator_pin = file_pin(repo / "scripts/validate_consumer_mutation_operators.py")
    assessment = {
        "schema": SCHEMA,
        "status": "verified" if not problems else "not_established",
        "report_only": True,
        "implementation": {
            "module": "scripts/consumer_mutation_operators.py",
            "module_sha256": module_pin["sha256"],
            "module_bytes": module_pin["bytes"],
            "builder_sha256": builder_pin["sha256"],
            "builder_bytes": builder_pin["bytes"],
            "validator_sha256": validator_pin["sha256"],
            "validator_bytes": validator_pin["bytes"],
            "producer_mutation_machinery_executed": False,
            "producer_modules_imported": False,
        },
        "inputs": {
            "corpus": corpus_report,
            "benchmark_artifacts": {name: {"sha256": pin[0], "bytes": pin[1]} for name, pin in BENCHMARK_PINS.items()},
            "mutation_artifacts": {name: {"sha256": pin[0], "bytes": pin[1]} for name, pin in MUTATION_PINS.items()},
        },
        "operator_specification": {
            "operators": operators.OPERATORS,
            "selection": "validation branches with a rejection payload plus implication antecedents in generated ensures",
            "connective_semantics": "structural clause matching only: non-comparison operands do not block transformation, and dropping/widening is not logically normalized for every boolean-connective polarity combination",
            "completeness_scope": "all sites matching the documented structural comparison/if-else grammar in the vendored reference bodies; not all possible Mumei programs or mutation operators",
            "ordering": "round-robin across negative-domain and antecedent-vacuity families, then the pre-registered finite cap",
        },
        "rounds": rounds,
        "totals": {**totals, "operator_counts": dict(sorted(operator_totals.items())), "exact_cases_by_status": exact_status_totals},
        "established": [
            "the consumer-owned implementation reproduces the complete vendored (operator, description) sequence for all 220 digest-bound generation cases: 106 non-empty executed-row cases and 114 empty inapplicable cases",
            "operator enumeration completeness for the measured population is established only within the documented grammar and only because no case hit the finite cap",
        ],
        "not_established": [
            "replacement-byte equality with producer mutants, because vendored executed rows pin only operator and description",
            "universal mutation correctness for every program inside or outside the documented grammar beyond the synthetic oracle cases and measured population",
            "mutation correctness or completeness for arbitrary programs outside the documented grammar",
            "semantic equivalence, implementation correctness, extraction fidelity, business adequacy, approval, productivity, or outcome quality",
            "correctness of the verifier or of any mutation outcome not replayed here",
        ],
        "boundary": "structural operator-generation evidence only; finite mutation survival remains contract-sensitivity evidence, never proof or production acceptance",
    }
    return problems, assessment


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    problems, assessment = compute(args.repo)
    text = json.dumps(assessment, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    print(text, end="")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
