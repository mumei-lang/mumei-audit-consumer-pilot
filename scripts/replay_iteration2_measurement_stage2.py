#!/usr/bin/env python3
"""Stage-2 row-field replay for iteration-2 measurement evidence.

Consumer-owned deterministic recomputation of candidate/port substitution,
rendered digests, control-spec digests, and baseline witness retention. Vacuity
control replay is fail-closed missing evidence unless raw control witness values
are supplied; this script never treats producer replay fields as recomputation.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import recheck_iteration2_v2_evidence as base
import replay_iteration2_measurement_stage01 as stage01

SCHEMA = "mumei-audit-consumer-pilot.iteration2-measurement-replay-stage2/v0"
CANDIDATE_SCHEMA = "mumei-demo.iteration2-candidate/v1"
CANDIDATE_KEYS = {"schema_version", "atom", "params", "types", "struct_defs", "requires", "ensures", "provenance", "policy_id"}
VACUITY_SCHEMAS = base.REPLAY_WITNESS_SCHEMAS
RETENTION_SCHEMA = base.RETENTION_SCHEMA
ROW_EVIDENCE_SCHEMA = "mumei-demo.iteration2-row-evidence/v0"
INTEGER_TYPES = {"i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "isize", "usize"}
INT_RANGES = {
    "i8": (-(2**7), 2**7 - 1), "i16": (-(2**15), 2**15 - 1),
    "i32": (-(2**31), 2**31 - 1), "i64": (-(2**63), 2**63 - 1),
    "u8": (0, 2**8 - 1), "u16": (0, 2**16 - 1),
    "u32": (0, 2**32 - 1), "u64": (0, 2**64 - 1),
    "isize": (-(2**63), 2**63 - 1), "usize": (0, 2**64 - 1),
}
BOUNDARY = (
    "stage2 row-field replay only — deterministic candidate/port substitution, rendered digest, "
    "control-spec digest, evidence-artifact transcription, and baseline-witness retention recomputation; "
    "vacuity witness replay is missing_evidence when raw control witness values are absent; never correctness, "
    "adequacy, approval, verifier correctness, detection, resolution, separation, or semantic-equivalence evidence"
)

_TOKEN = re.compile(r"\s*(?:(?P<int>\d+)|(?P<ident>[A-Za-z_][A-Za-z0-9_]*)|(?P<op>&&|\|\||==|!=|<=|>=|<|>|\+|-|\*|/|%|!|\(|\)))", re.VERBOSE)


class Unsupported(Exception):
    pass


class ReplayUnknown(Exception):
    pass


def tokenize(expr):
    out, pos = [], 0
    while pos < len(expr):
        m = _TOKEN.match(expr, pos)
        if not m:
            raise Unsupported(f"unlexable at offset {pos}")
        pos = m.end()
        if m.group("int") is not None:
            out.append(("int", int(m.group("int"))))
        elif m.group("ident") is not None:
            out.append(("ident", m.group("ident")))
        else:
            out.append(("op", m.group("op")))
    return out


class Parser:
    def __init__(self, tokens):
        self.tokens, self.pos = tokens, 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else (None, None)

    def next(self):
        tok = self.peek(); self.pos += 1; return tok

    def expect(self, op):
        if self.next() != ("op", op):
            raise Unsupported(f"expected {op}")

    def parse(self):
        node = self.or_expr()
        if self.pos != len(self.tokens):
            raise Unsupported("trailing tokens")
        return node

    def or_expr(self):
        left = self.and_expr()
        while self.peek() == ("op", "||"):
            self.next(); left = ("or", left, self.and_expr())
        return left

    def and_expr(self):
        left = self.cmp_expr()
        while self.peek() == ("op", "&&"):
            self.next(); left = ("and", left, self.cmp_expr())
        return left

    def cmp_expr(self):
        left = self.add_expr()
        ops = {("op", "=="): "eq", ("op", "!="): "ne", ("op", "<"): "lt", ("op", "<="): "le", ("op", ">"): "gt", ("op", ">="): "ge"}
        while self.peek() in ops:
            left = (ops[self.next()], left, self.add_expr())
        return left

    def add_expr(self):
        left = self.mul_expr()
        while self.peek() in (("op", "+"), ("op", "-")):
            op = self.next()[1]; left = ("add" if op == "+" else "sub", left, self.mul_expr())
        return left

    def mul_expr(self):
        left = self.unary()
        while self.peek() in (("op", "*"), ("op", "/"), ("op", "%")):
            op = self.next()[1]; left = ({"*": "mul", "/": "div", "%": "mod"}[op], left, self.unary())
        return left

    def unary(self):
        if self.peek() == ("op", "!"):
            self.next(); return ("not", self.unary())
        if self.peek() == ("op", "-"):
            self.next(); return ("neg", self.unary())
        return self.atom()

    def atom(self):
        kind, val = self.next()
        if kind == "int":
            return ("lit", val)
        if kind == "ident":
            if val in ("true", "false"):
                return ("lit", val == "true")
            if val == "result":
                raise Unsupported("result is not a requires parameter")
            return ("var", val)
        if (kind, val) == ("op", "("):
            node = self.or_expr(); self.expect(")"); return node
        raise Unsupported(f"unexpected token {val!r}")


def trunc_div(a, b):
    if b == 0:
        raise ReplayUnknown("division by zero in replay")
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def eval_expr(node, values):
    tag = node[0]
    if tag == "lit":
        return node[1]
    if tag == "var":
        if node[1] not in values:
            raise Unsupported(f"identifier {node[1]!r} absent")
        return values[node[1]]
    if tag == "neg":
        v = eval_expr(node[1], values)
        if not isinstance(v, int) or isinstance(v, bool):
            raise Unsupported("unary minus on non-integer")
        return -v
    if tag == "not":
        v = eval_expr(node[1], values)
        if not isinstance(v, bool):
            raise Unsupported("logical not on non-boolean")
        return not v
    if tag in ("and", "or"):
        a, b = eval_expr(node[1], values), eval_expr(node[2], values)
        if not isinstance(a, bool) or not isinstance(b, bool):
            raise Unsupported("boolean connective on non-boolean")
        return a and b if tag == "and" else a or b
    a, b = eval_expr(node[1], values), eval_expr(node[2], values)
    if isinstance(a, bool) or isinstance(b, bool):
        if isinstance(a, bool) != isinstance(b, bool):
            raise Unsupported("mixed boolean/integer equality")
        if tag == "eq":
            return a == b
        if tag == "ne":
            return a != b
        raise Unsupported("arithmetic/comparison on boolean")
    if not isinstance(a, int) or not isinstance(b, int):
        raise Unsupported("operand outside integer/boolean fragment")
    if tag == "eq": return a == b
    if tag == "ne": return a != b
    if tag == "lt": return a < b
    if tag == "le": return a <= b
    if tag == "gt": return a > b
    if tag == "ge": return a >= b
    if tag == "add": return a + b
    if tag == "sub": return a - b
    if tag == "mul": return a * b
    if tag == "div": return trunc_div(a, b)
    if tag == "mod":
        q = trunc_div(a, b)
        return a - q * b
    raise Unsupported("unknown expression node")


def retention_verdict(requires, params, types, witness_values):
    if set(witness_values) != set(params):
        return "unknown", "witness keys do not exactly match candidate params"
    typed = {}
    for name in params:
        raw = witness_values[name]
        ptype = types.get(name)
        if ptype != "bool" and ptype not in INTEGER_TYPES:
            return "unknown", f"param {name}: unsupported type {ptype}"
        if isinstance(raw, bool):
            if ptype != "bool":
                return "unknown", f"param {name}: boolean witness for non-boolean type"
            typed[name] = raw
        elif isinstance(raw, int):
            if ptype == "bool":
                return "unknown", f"param {name}: integer witness for boolean type"
            lo, hi = INT_RANGES[ptype]
            if not lo <= raw <= hi:
                return "unknown", f"param {name}: witness outside {ptype} range"
            typed[name] = raw
        else:
            return "unknown", f"param {name}: unsupported witness type"
    try:
        tree = Parser(tokenize(requires)).parse()
        outcome = eval_expr(tree, typed)
    except (Unsupported, ReplayUnknown) as exc:
        return "unknown", str(exc)
    if not isinstance(outcome, bool):
        return "unknown", "requires did not evaluate to boolean"
    return ("retained" if outcome else "excluded"), ""


def substitute_contract(port_text, atom, requires, ensures):
    m = re.search(rf"^(?:trusted\s+)?atom\s+{re.escape(atom)}\s*\(", port_text, re.MULTILINE)
    if not m:
        return None
    b = port_text.find("body:", m.start())
    if b < 0:
        return None
    header = port_text[m.start():b]
    req = re.search(r"^([ \t]*requires:[ \t]*)([\s\S]*?);[ \t]*(?=\n)", header, re.MULTILINE)
    ens = re.search(r"^([ \t]*ensures:[ \t]*)([\s\S]*?);[ \t]*(?=\n)", header, re.MULTILINE)
    if not req or not ens or req.end(2) > ens.start(2):
        return None
    new_header = header[:req.start(2)] + requires + header[req.end(2):ens.start(2)] + ensures + header[ens.end(2):]
    return port_text[:m.start()] + new_header + port_text[b:]


def clause_neutral(text):
    text = re.sub(r"^([ \t]*requires:[ \t]*)[\s\S]*?;[ \t]*(?=\n)", r"\g<1>__CLAUSE__;", text, flags=re.MULTILINE)
    return re.sub(r"^([ \t]*ensures:[ \t]*)[\s\S]*?;[ \t]*(?=\n)", r"\g<1>__CLAUSE__;", text, flags=re.MULTILINE)


def substitution_invariant(original, rendered):
    return clause_neutral(original) == clause_neutral(rendered) and original.split("body:", 1)[1] == rendered.split("body:", 1)[1]


def build_control_spec(candidate):
    params = ", ".join(f"{p['name']}: {p['type']}" for p in candidate["params"])
    structs = "".join(s + "\n" for s in candidate.get("struct_defs") or [])
    return f"{structs}atom control_{candidate['atom']}({params}) -> i64\n  requires: {candidate['requires']};\n  ensures: false;\n  body: {{\n    0\n  }}\n"


def artifact_doc(bundle, reference, label, problems):
    path = stage01.artifact_path(bundle, reference, label, problems)
    if path is None:
        return None, None
    data = path.read_bytes()
    return base.parse_strict(data, label, problems), base.sha256_bytes(data)


def validate_candidate(candidate, label, problems):
    if not isinstance(candidate, dict) or set(candidate) != CANDIDATE_KEYS or candidate.get("schema_version") != CANDIDATE_SCHEMA:
        problems.append(f"{label}: candidate exact shape/schema violation")
        return False
    if not isinstance(candidate.get("params"), list) or not isinstance(candidate.get("types"), dict):
        problems.append(f"{label}: candidate params/types malformed")
        return False
    if not all(isinstance(p, dict) and set(p) == {"name", "type"} for p in candidate["params"]):
        problems.append(f"{label}: candidate params entries malformed")
        return False
    return True


def replay_stage2(bundle: Path, sidecar_root: Path | None):
    problems: list[str] = []
    missing_vacuity_rows = []
    vacuity_honest_absent_rows = []
    rows_replayed = 0
    retention_mismatches = []
    substitution_mismatches = []
    transcription_mismatches = []
    vacuity_mismatches = []
    vacuity_verified_rows = []
    vacuity_unknown_rows = []
    retention_recomputed_rows = []
    retention_missing_rows = []
    _plan, plan_digest = stage01.load_plan(bundle, problems)
    _reports, rows = stage01.load_reports(bundle, problems)
    sidecar_manifest = None
    witness_provenance_by_defect = {}
    if sidecar_root is not None:
        sidecar_manifest = stage01.parse_guarded(sidecar_root, "sidecar_manifest.json", "sidecar manifest", problems)
        if isinstance(sidecar_manifest, dict):
            pin = sidecar_manifest.get("witness_manifest")
            path = stage01.safe_sidecar_path(sidecar_root, (pin or {}).get("file"), "witness provenance manifest", problems) if isinstance(pin, dict) else None
            if path is not None:
                data = path.read_bytes()
                if base.sha256_bytes(data) != pin.get("sha256") or len(data) != pin.get("byte_count"):
                    problems.append("witness provenance manifest pin mismatch")
                else:
                    witness_manifest = base.parse_strict(data, "witness provenance manifest", problems)
                    if isinstance(witness_manifest, dict):
                        for entry in witness_manifest.get("witnesses") or []:
                            if isinstance(entry, dict) and isinstance(entry.get("defect_id"), str):
                                witness_provenance_by_defect[entry["defect_id"]] = entry.get("witness_provenance_classification", "undeclared")
    for report_name, index, cohort, row in rows:
        label = f"{report_name}.rows[{index}]"
        if not stage01.validate_row_shape(row, label, problems):
            continue
        key = stage01.row_key(row)
        cid, run = row["cohort_key"]["id"], row["cohort_key"]["run"]
        candidate_ref = (row.get("candidate_artifact") or {}).get("reference")
        candidate, candidate_sha = artifact_doc(bundle, candidate_ref, f"{label}.candidate", problems)
        if candidate_sha is None:
            continue
        if (row.get("candidate_artifact") or {}).get("sha256") != candidate_sha:
            problems.append(f"{label}: candidate artifact digest transcription mismatch")
            transcription_mismatches.append(key)
        if validate_candidate(candidate, label, problems):
            docs = stage01.load_intermediate_docs(bundle, row, label, problems)
            if docs is None:
                continue
            vacuity, vacuity_sha = docs["vacuity"]
            retention, retention_sha = docs["retention"]
            row_evidence, row_sha = docs["row_evidence"]
            expected_refs = [
                {"reference": f"artifact://iteration2/vacuity/{cid}/run{run}", "sha256": vacuity_sha},
                {"reference": f"artifact://iteration2/retention/{cid}/run{run}", "sha256": retention_sha},
                {"reference": f"artifact://iteration2/row-evidence/{cid}/run{run}", "sha256": row_sha},
            ]
            if row.get("evidence_artifacts") != expected_refs:
                problems.append(f"{label}: evidence artifact ordered reference/digest list mismatch")
                transcription_mismatches.append(key)

            control_sha = base.sha256_bytes(build_control_spec(candidate).encode())
            if vacuity.get("schema") not in VACUITY_SCHEMAS or vacuity.get("atom") != candidate["atom"] or vacuity.get("plan_digest") != plan_digest:
                problems.append(f"{label}: vacuity identity binding mismatch")
                transcription_mismatches.append(key)
            if vacuity.get("control_spec_sha256") != control_sha:
                problems.append(f"{label}: vacuity control spec digest does not recompute from candidate bytes")
                substitution_mismatches.append(key)
            extraction = vacuity.get("extraction") or {}
            if "witness" in extraction:
                problems.append(f"{label}: vacuity extraction unexpectedly embeds witness values")

            # round-4 v0 sidecar: control witness raw values are packaged precisely so the
            # consumer can independently recompute replay consistency (mumei-demo#671 commitment).
            control_values = None
            if isinstance(sidecar_manifest, dict) and set(sidecar_manifest) == stage01.SIDECAR_V0_TOP_KEYS:
                port_entry = (sidecar_manifest.get("ports") or {}).get(key)
                if isinstance(port_entry, dict) and isinstance(port_entry.get("vacuity_control_witness_raw_values"), dict):
                    control_values = port_entry["vacuity_control_witness_raw_values"]
                    pin = port_entry.get("vacuity_control_witness_sha256")
                    recomputed = base.sha256_bytes(json.dumps(control_values, sort_keys=True).encode())
                    if pin != recomputed:
                        problems.append(f"{label}: control witness pin does not recompute from raw values")
                        control_values = None
                    elif control_values != vacuity.get("witness_raw_values"):
                        problems.append(f"{label}: sidecar control witness values diverge from bundle vacuity artifact")
                        control_values = None
            if control_values is None:
                port_for_absence = (sidecar_manifest.get("ports") or {}).get(key) if isinstance(sidecar_manifest, dict) else None
                if not (isinstance(port_for_absence, dict) and port_for_absence.get("vacuity_witness_absent_reason")):
                    missing_vacuity_rows.append(key)
                else:
                    vacuity_honest_absent_rows.append(key)
            else:
                typed_values = {}
                conversion_failed = False
                for wname, wraw in control_values.items():
                    if isinstance(wraw, bool):
                        typed_values[wname] = wraw
                    elif isinstance(wraw, int):
                        typed_values[wname] = wraw
                    elif isinstance(wraw, str):
                        try:
                            typed_values[wname] = int(wraw)
                        except ValueError:
                            if wraw in ("true", "false"):
                                typed_values[wname] = wraw == "true"
                            else:
                                conversion_failed = True
                    else:
                        conversion_failed = True
                params = [pp["name"] for pp in candidate["params"]]
                types = {pp["name"]: pp["type"] for pp in candidate["params"]}
                if conversion_failed:
                    problems.append(f"{label}: control witness value conversion failed")
                    vacuity_mismatches.append(key)
                else:
                    verdict, reason = retention_verdict(candidate["requires"], params, types, typed_values)
                    replay_decl = vacuity.get("replay") or {}
                    if verdict == "unknown":
                        # consumer bounded-fragment limitation is honest unknown, never a mismatch
                        vacuity_unknown_rows.append(key)
                    else:
                        nonempty = verdict == "retained"
                        consistent = nonempty == (vacuity.get("verdict") == "nonempty_witness_replayed")
                        if not consistent or replay_decl.get("consistent") is not True:
                            problems.append(f"{label}: independently recomputed control witness replay inconsistent")
                            vacuity_mismatches.append(key)
                        else:
                            vacuity_verified_rows.append(key)

            witness_values = None
            provenance = None
            # v1 sidecar: baseline witness inputs live in replay_inputs/<defect>/replay.json
            # with pins in replay_inputs/baseline_defect_witnesses.json (mumei-demo#680).
            v1_input_pin = None
            bw_path = stage01.guarded_path(sidecar_root, "replay_inputs/baseline_defect_witnesses.json", "baseline witnesses index", problems) if sidecar_root is not None else None
            if bw_path is not None and bw_path.is_file():
                bw_index = stage01.parse_file(bw_path, "baseline witnesses index", problems)
                if isinstance(bw_index, dict):
                    for entry in bw_index.get("witnesses") or []:
                        if isinstance(entry, dict) and entry.get("defect_id") == cid:
                            witness_provenance_by_defect[cid] = entry.get("witness_provenance_classification", "undeclared")
                            v1_input_pin = {"file": f"replay_inputs/{cid}/replay.json", "sha256": entry.get("sha256"), "bytes": entry.get("bytes")}
            if isinstance(sidecar_manifest, dict):
                input_pin = (sidecar_manifest.get("replay_inputs") or {}).get(cid) or v1_input_pin
                if isinstance(input_pin, dict):
                    path = stage01.safe_sidecar_path(sidecar_root, input_pin.get("file"), f"{label}.baseline witness", problems)
                    if path is not None:
                        data = path.read_bytes()
                        if base.sha256_bytes(data) != input_pin.get("sha256") or len(data) != input_pin.get("bytes"):
                            problems.append(f"{label}: baseline witness sidecar pin mismatch")
                        else:
                            witness_doc = base.parse_strict(data, f"{label}.baseline witness", problems)
                            inputs = (witness_doc or {}).get("inputs") if isinstance(witness_doc, dict) else None
                            counterexamples = [x for x in inputs or [] if isinstance(x, dict) and x.get("name") == "counterexample"]
                            if len(counterexamples) == 1 and isinstance(counterexamples[0].get("values"), dict):
                                witness_values = counterexamples[0]["values"]
                                provenance = witness_provenance_by_defect.get(cid, "undeclared")
                            else:
                                problems.append(f"{label}: baseline witness counterexample shape malformed")
            if witness_values is None:
                problems.append(f"{label}: baseline witness closure absent")
                retention_missing_rows.append(key)
            else:
                params = [p["name"] for p in candidate["params"]]
                verdict, _reason = retention_verdict(candidate["requires"], params, candidate["types"], witness_values)
                if verdict != retention.get("verdict"):
                    problems.append(f"{label}: independently recomputed retention verdict mismatch")
                    retention_mismatches.append(key)
                else:
                    retention_recomputed_rows.append(key)
                if retention.get("witness_provenance_classification") != provenance:
                    problems.append(f"{label}: retention provenance transcription mismatch")
                    transcription_mismatches.append(key)
                summary = row.get("baseline_witness_retention") or {}
                if summary.get("verdict") != verdict or summary.get("artifact_digest") != retention_sha or summary.get("artifact_schema") != RETENTION_SCHEMA:
                    problems.append(f"{label}: report retention row-field transcription mismatch")
                    transcription_mismatches.append(key)

            if sidecar_root is not None and isinstance(sidecar_manifest, dict):
                port_entry = (sidecar_manifest.get("ports") or {}).get(key)
                if not isinstance(port_entry, dict):
                    problems.append(f"{label}: sidecar port closure absent")
                else:
                    files = port_entry.get("sidecar_files") or {}
                    for variant in ("buggy", "fixed"):
                        path = stage01.safe_sidecar_path(sidecar_root, files.get(variant), f"{label}.{variant} port", problems)
                        if path is None:
                            continue
                        port_text = path.read_text(encoding="utf-8")
                        rendered = substitute_contract(port_text, candidate["atom"], candidate["requires"], candidate["ensures"])
                        if rendered is None:
                            problems.append(f"{label}: substitution failed for {variant}")
                            substitution_mismatches.append(key)
                            continue
                        if not substitution_invariant(port_text, rendered):
                            problems.append(f"{label}: substitution altered bytes outside requires/ensures for {variant}")
                            substitution_mismatches.append(key)
                        rendered_sha = base.sha256_bytes(rendered.encode())
                        if row_evidence.get(f"rendered_{variant}_sha256") != rendered_sha:
                            problems.append(f"{label}: rendered {variant} digest mismatch")
                            substitution_mismatches.append(key)
                        if row_evidence.get(f"source_{variant}_mm_sha256") != base.sha256_bytes(path.read_bytes()):
                            problems.append(f"{label}: source {variant} port digest mismatch")
                            transcription_mismatches.append(key)
            rows_replayed += 1

    component = {
        "row_field_transcription": "verified" if not transcription_mismatches else "not_established",
                "baseline_witness_retention_recomputation": (
            "verified" if not retention_mismatches and retention_recomputed_rows and not retention_missing_rows
            else "missing_evidence" if not retention_mismatches and not retention_recomputed_rows
            else "not_established"
        ),
        "substitution_and_rendered_digest_recomputation": "verified" if not substitution_mismatches else "not_established",
                "vacuity_control_witness_replay": (
            "missing_evidence" if missing_vacuity_rows and not vacuity_verified_rows
            else "not_established" if vacuity_mismatches or missing_vacuity_rows
            else "verified"
        ),
    }
    fatal = [p for p in problems if not p.startswith("sidecar manifest")]
    result = {
        "schema": SCHEMA,
        "outcome": "verified" if not fatal and not missing_vacuity_rows else "not_established",
        "boundary": BOUNDARY,
        "evaluation_plan_digest": plan_digest,
        "rows_processed": rows_replayed,
        "component_outcomes": component,
        "vacuity_rows_missing_control_witness_closure": len(set(missing_vacuity_rows)),
        "vacuity_rows_honest_absence_annotated": len(set(vacuity_honest_absent_rows)),
        "counts_redacted_by_component": {
            "transcription_mismatch_rows": len(set(transcription_mismatches)),
            "retention_mismatch_rows": len(set(retention_mismatches)),
            "substitution_mismatch_rows": len(set(substitution_mismatches)),
        },
        "consumer_verification_scope": [
            "candidate artifact exact shape/digest transcription",
            "ordered evidence-artifact reference/digest transcription",
            "consumer-owned bounded integer/boolean baseline-witness retention recomputation",
            "consumer-owned contract substitution, substitution invariance, and rendered digest recomputation",
            "vacuity control-spec digest recomputation; raw control witness replay explicitly missing_evidence in round-3 closure",
        ],
        "producer_declared_not_consumer_verified": [
            "raw vacuity control witness values and extraction completeness",
            "executor output correctness",
            "correctness/adequacy/approval/detection/resolution/separation/semantic equivalence",
        ],
        "problems": problems,
    }
    return result, 0 if result["outcome"] == "verified" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--sidecar-root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result, code = replay_stage2(args.bundle, args.sidecar_root)
    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text)
    else:
        print(text, end="")
    return code


if __name__ == "__main__":
    sys.exit(main())
