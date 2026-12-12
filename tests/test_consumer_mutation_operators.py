import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import scripts.build_consumer_mutation_operators as build
import scripts.consumer_mutation_operators as cm
import scripts.validate_consumer_mutation_operators as validate

ROOT = Path(__file__).resolve().parents[1]
METRIC = ROOT / "metrics/consumer-mutation-operators/v0.json"


def test_split_port_extracts_reference_sections():
    text = "struct S {\n    ok: bool,\n}\n\natom f(x: i64) -> S\n    requires: true;\n    ensures: true;\n    body: {\n        S { ok: true }\n    }\n"
    prelude, header, body = cm.split_port(text, "f")
    assert prelude.startswith("struct S")
    assert header.startswith("atom f")
    assert "ensures:" in header and "body:" not in header
    assert body.startswith("body:")


def test_rejection_clause_enforcement_directions():
    assert cm.clause_enforcement("x <= 0") == "lower"
    assert cm.clause_enforcement("x < 0") == "lower"
    assert cm.clause_enforcement("x >= 10") == "upper"
    assert cm.clause_enforcement("x > 10") == "upper"
    assert cm.clause_enforcement("x <= 0", acceptance=True) == "upper"
    assert cm.clause_enforcement("x >= 10", acceptance=True) == "lower"
    assert cm.clause_enforcement("x == 0") is None


def validation_body(condition: str) -> str:
    return (
        "body: {\n"
        f"        if {condition} {{ Stock {{ ok: false, stock: stock }} }}\n"
        "        else { Stock { ok: true, stock: stock + 1 } }\n"
        "    }\n"
    )


def test_multi_clause_negative_domain_mutants_are_structural():
    body = validation_body("packs <= 0 || per_pack <= 0")
    mutants = cm.negative_domain_mutants(body)
    assert any(m["op"] == "drop-lower-bound" and "packs <= 0" in m["mutant"] for m in mutants)
    assert any(m["op"] == "drop-lower-bound" and "per_pack <= 0" in m["mutant"] for m in mutants)
    assert len([m for m in mutants if m["op"] == "widen-bound"]) == 2
    assert len([m for m in mutants if m["op"] == "drop-rejection-path"]) == 1
    widen = [m for m in mutants if m["op"] == "widen-bound"]
    assert {m["replacement"] for m in widen} == {"-1"}
    assert all("0 -> -1" in m["mutant"] for m in widen)
    assert len({(m["op"], m["at"], m["end"], m["replacement"]) for m in mutants}) == len(mutants)


def test_single_clause_drop_bound_degenerates_to_branch_removal():
    body = validation_body("packs <= 0")
    mutants = cm.negative_domain_mutants(body)
    drops = [m for m in mutants if m["op"] == "drop-lower-bound"]
    assert len(drops) == 1
    assert "single-clause validation branch" in drops[0]["mutant"]
    assert drops[0]["replacement"].strip().startswith("Stock { ok: true")


def test_acceptance_form_flips_enforcement_direction():
    body = (
        "body: {\n"
        "        if packs > 0 { Stock { ok: true, stock: stock + packs } }\n"
        "        else { Stock { ok: false, stock: stock } }\n"
        "    }\n"
    )
    mutants = cm.negative_domain_mutants(body)
    assert any(m["op"] == "drop-lower-bound" for m in mutants)
    widen = [m for m in mutants if m["op"] == "widen-bound"]
    assert len(widen) == 1
    assert widen[0]["replacement"] == "-1"


def test_negated_condition_flips_polarity_before_mutation():
    body = validation_body("!(packs > 0)")
    branches = cm.validation_branches(body)
    assert len(branches) == 1
    assert branches[0]["cond"] == "packs > 0"
    assert branches[0]["polarity"] == "acceptance"
    assert any(m["op"] == "drop-lower-bound" for m in cm.negative_domain_mutants(body))


def test_non_validation_and_malformed_branches_are_not_mutated():
    assert cm.negative_domain_mutants("body: { if x > 0 { y } else { z } }") == []
    assert cm.negative_domain_mutants("body: { if x > 0 { Stock { ok: false } }") == []
    equality_only = cm.negative_domain_mutants("body: { if x == 0 { Stock { ok: false } } else { ok } }")
    assert [m["op"] for m in equality_only] == ["drop-rejection-path"]


def test_implication_antecedent_extraction_shapes():
    ensures = "(x > 0) => result.ok && y >= 0 => result.ok"
    assert cm.implication_antecedents(ensures) == ["x > 0", "y >= 0"]
    assert cm.implication_antecedents("result.ok => result.x >= 0") == []
    assert cm.implication_antecedents("true") == []


def test_corrupt_first_literal_integer_then_boolean():
    assert cm.corrupt_first_literal("Stock { stock: 41 }") == "Stock { stock: 42 }"
    assert cm.corrupt_first_literal("Stock { ok: true }") == "Stock { ok: false }"
    assert cm.corrupt_first_literal("Stock { ok: flag }") is None


def test_antecedent_vacuity_mutants_wrap_happy_payload():
    body = validation_body("packs <= 0")
    mutants = cm.antecedent_vacuity_mutants(body, "packs > 0 => result.ok")
    assert len(mutants) == 1
    mutant = mutants[0]
    assert mutant["op"] == "antecedent-vacuity"
    assert mutant["replacement"].startswith("if (packs > 0) {")
    assert "stock + 2" in mutant["replacement"]
    assert "guard 'packs > 0'" in mutant["mutant"]


def test_antecedent_vacuity_result_guard_is_not_input_domain_evidence():
    body = validation_body("packs <= 0")
    assert cm.antecedent_vacuity_mutants(body, "result.ok => result.stock >= stock") == []


def test_round_robin_interleaves_operator_families_before_cap():
    body = validation_body("packs <= 0")
    mutants, truncated = cm.round_robin_mutants(body, "packs > 0 => result.ok", max_mutants=4)
    assert not truncated
    assert [m["op"] for m in mutants] == [
        "drop-lower-bound", "antecedent-vacuity", "widen-bound", "drop-rejection-path",
    ]
    mutants, truncated = cm.round_robin_mutants(body, "packs > 0 => result.ok", max_mutants=2)
    assert truncated
    assert len(mutants) == 2


def test_operator_module_has_no_producer_imports():
    text = (ROOT / "scripts/consumer_mutation_operators.py").read_text()
    assert "measure_negative_domain_mutation" not in text
    assert "run_contract_bench" not in text
    assert "mumei-demo" not in text


def test_corpus_shape_and_case_hash_binding():
    corpus = cm.load_corpus(ROOT / "evidence/consumer-mutation-operators/corpus")
    assert len(corpus) == 71
    sample = corpus["GO01-D02"]
    assert sample["case_hash"] == "a1c6e43469a4f68e929600b544f00669617e1d5273c7abafa80b56b5472e5c1d"
    assert sample["atom"] == "restockHandler"
    assert sample["body"].startswith("body:")


def test_assessment_is_verified_and_exact_for_measured_population():
    problems, assessment = build.compute(ROOT)
    assert problems == []
    assert assessment["status"] == "verified"
    totals = assessment["totals"]
    assert totals["generation_cases"] == 220
    assert totals["exact_mutant_sequence_cases"] == 220
    assert totals["mismatch_cases"] == 0
    assert totals["rows_compared"] == 647
    assert totals["truncated_cases"] == 0
    assert totals["skipped_missing_contract"] == 1
    assert set(assessment["rounds"]) == {f"round{r}-arm{a}" for r in range(1, 6) for a in "AB"}


def test_validator_exact_recomputation_verified():
    result = validate.validate(ROOT, METRIC)
    assert result["outcome"] == "verified"
    assert result["problems"] == []
    assert result["inventory"]["rows_compared"] == 647


def copy_lane(tmp_path: Path) -> tuple[Path, Path]:
    work = tmp_path / "repo"
    work.mkdir()
    for name in ["scripts", "evidence", "metrics"]:
        shutil.copytree(ROOT / name, work / name)
    artifact = tmp_path / "metric.json"
    shutil.copyfile(METRIC, artifact)
    return work, artifact


def test_validator_detects_corpus_tampering(tmp_path):
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02/fixed.mm"
    target.write_text(target.read_text() + "\n")
    assert validate.validate(work, artifact)["problems"]


def test_validator_detects_benchmark_artifact_tampering(tmp_path):
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/prompt-round2-recheck/producer/artifacts/round1-armA.json"
    target.write_bytes(target.read_bytes() + b" ")
    assert validate.validate(work, artifact)["problems"]


def test_validator_detects_mutation_artifact_tampering(tmp_path):
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/prompt-round2-antecedent-vacuity-recheck/raw/round1-armA.json"
    target.write_bytes(target.read_bytes() + b" ")
    assert validate.validate(work, artifact)["problems"]


def test_validator_detects_metric_mismatch(tmp_path):
    data = json.loads(METRIC.read_text())
    data["totals"]["exact_mutant_sequence_cases"] = 219
    artifact = tmp_path / "bad.json"
    artifact.write_text(json.dumps(data, sort_keys=True))
    result = validate.validate(ROOT, artifact)
    assert result["outcome"] == "not_established"
    assert "independent recomputation mismatch" in result["problems"]


def test_metric_has_no_secret_or_overclaim_literals():
    raw = METRIC.read_bytes()
    assert b"sk-" not in raw
    text = raw.decode()
    assert "semantic equivalence, implementation correctness" in text
    assert "never proof or production acceptance" in text
    assert "producer_mutation_machinery_executed" in text


def test_pinlist_is_stable():
    pinlist = ROOT / "evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256"
    payload = pinlist.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == build.CORPUS_PINLIST_SHA256
    assert len(payload) == build.CORPUS_PINLIST_BYTES
    assert len(payload.decode().splitlines()) == 213


def test_exact_sequence_counts_distinguish_executed_and_empty_inapplicable_cases():
    _, assessment = build.compute(ROOT)
    totals = assessment["totals"]
    assert totals["exact_cases_by_status"] == {"measured": 87, "not_established": 19, "inapplicable": 114}
    assert totals["exact_nonempty_cases"] == 106
    assert totals["exact_empty_cases"] == 114


def test_validator_detects_duplicate_corpus_case_id(tmp_path):
    work, artifact = copy_lane(tmp_path)
    source = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02"
    target = work / "evidence/consumer-mutation-operators/corpus/go/go-01-inventory-api/GO01-D02-duplicate"
    shutil.copytree(source, target)
    pinlist = work / "evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256"
    lines = pinlist.read_text().splitlines()
    extra = [line.replace("GO01-D02/", "GO01-D02-duplicate/", 1) for line in lines if "GO01-D02/" in line]
    pinlist.write_text("\n".join(lines + extra) + "\n")
    try:
        cm.load_corpus(work / "evidence/consumer-mutation-operators/corpus")
    except ValueError as exc:
        assert "duplicate corpus case id" in str(exc)
    else:
        raise AssertionError("duplicate corpus case id accepted")
    assert validate.validate(work, artifact)["problems"]


def test_validator_detects_malformed_mutation_rows(tmp_path):
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/prompt-round2-antecedent-vacuity-recheck/raw/round1-armA.json"
    data = json.loads(target.read_text())
    case = next(row for row in data["cases"] if row["id"] == "GO01-D02")
    case["rows"] = "malformed"
    target.write_text(json.dumps(data, sort_keys=True))
    problems = validate.validate(work, artifact)["problems"]
    assert any("mutation rows malformed" in problem for problem in problems)


def test_validator_detects_duplicate_mutation_case_id(tmp_path):
    work, artifact = copy_lane(tmp_path)
    target = work / "evidence/prompt-round2-antecedent-vacuity-recheck/raw/round1-armA.json"
    data = json.loads(target.read_text())
    data["cases"].append(dict(data["cases"][0]))
    target.write_text(json.dumps(data, sort_keys=True))
    problems = validate.validate(work, artifact)["problems"]
    assert any("duplicate mutation case id" in problem for problem in problems)


def test_validator_cli_fails_closed_on_metric_mismatch(tmp_path):
    artifact = tmp_path / "bad.json"
    artifact.write_text("{}")
    completed = subprocess.run(
        [sys.executable, "scripts/validate_consumer_mutation_operators.py", ".", str(artifact)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 1
    assert "not_established" in completed.stdout


def test_strict_json_rejects_duplicate_keys(tmp_path):
    path = tmp_path / "duplicate.json"
    path.write_text('{"a": 1, "a": 2}')
    try:
        validate.strict(path)
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate keys accepted")


def test_analysis_doc_digest_pins_match_current_files():
    doc = (ROOT / "docs/analysis/2026-12-10-consumer-mutation-operators.md").read_text()
    for rel in [
        "metrics/consumer-mutation-operators/v0.json",
        "scripts/consumer_mutation_operators.py",
        "scripts/build_consumer_mutation_operators.py",
        "scripts/validate_consumer_mutation_operators.py",
        "evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256",
    ]:
        payload = (ROOT / rel).read_bytes()
        needle = f"| `{rel}` | `{hashlib.sha256(payload).hexdigest()}` | {len(payload)} |"
        assert needle in doc


def test_validator_reports_malformed_pinlist_without_crashing(tmp_path):
    work, artifact = copy_lane(tmp_path)
    pinlist = work / "evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256"
    pinlist.write_text("not-a-valid-pinlist-row\n")
    problems = validate.validate(work, artifact)["problems"]
    assert any("corpus pinlist malformed" in problem for problem in problems)


def test_validator_reports_unsafe_pinlist_path(tmp_path):
    work, artifact = copy_lane(tmp_path)
    pinlist = work / "evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256"
    pinlist.write_text("0" * 64 + " 1 ../outside.json\n")
    problems = validate.validate(work, artifact)["problems"]
    # canonical closure message (strict-relpath refusal) — the unsafe carrier is
    # still reported as a degradation problem, never silently accepted
    assert any("not a confined POSIX relative normalized path" in problem or "corpus pinlist unsafe path" in problem for problem in problems)


def test_corpus_pinlist_is_exact_sorted_regeneration():
    root = ROOT / "evidence/consumer-mutation-operators/corpus"
    lines = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = str(path.relative_to(root))
        payload = path.read_bytes()
        lines.append(f"{hashlib.sha256(payload).hexdigest()} {len(payload)} {rel}")
    expected = ("\n".join(lines) + "\n").encode()
    assert (ROOT / "evidence/consumer-mutation-operators/CONSUMER_PINLIST.sha256").read_bytes() == expected


def test_split_port_uses_final_target_atom_and_does_not_cross_into_next_atom():
    text = (
        "atom target(x: i64) -> R\n    body: { R { ok: false } }\n"
        "atom helper(x: i64) -> R\n    body: { R { ok: true } }\n"
        "atom target(x: i64) -> R\n    body: { R { ok: true } }\n"
    )
    prelude, _header, body = cm.split_port(text, "target")
    assert prelude.count("atom target") == 1
    assert body == "body: { R { ok: true } }\n"

    malformed = (
        "atom target(x: i64) -> R\n    requires: true;\n"
        "atom helper(x: i64) -> R\n    body: { R { ok: true } }\n"
    )
    assert cm.split_port(malformed, "target") is None


def test_non_comparison_conjunct_is_structural_approximation_not_logical_normalization():
    body = validation_body("has_limit && limit < 0")
    mutants = cm.negative_domain_mutants(body)
    drops = [m for m in mutants if m["op"] == "drop-lower-bound"]
    assert len(drops) == 1
    assert "single-clause validation branch 'limit < 0' removed" in drops[0]["mutant"]
    assert drops[0]["replacement"].strip().startswith("Stock { ok: true")
    assert any(m["op"] == "widen-bound" and m["replacement"] == "-1" for m in mutants)
