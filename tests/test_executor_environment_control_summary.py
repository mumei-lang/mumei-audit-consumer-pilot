import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_executor_environment_control_summary as v


def variant(pin="4.14.1.0", alt="4.8.12.0", same=False, pinerr=None, alterr=None):
    p = {"outcome": "proven", "status": "success", "diagnostics": [], "budget_seconds": 120}
    a = dict(p) if same else {"outcome": "refuted", "status": "failed", "diagnostics": [{"atom": "f", "code": "failed", "message": "x"}], "budget_seconds": 120}
    out = {"pinned": p, "pinned_z3_version": pin, "altered": a, "altered_z3_version": alt}
    if pinerr:
        out["pinned_error"] = pinerr
    if alterr:
        out["altered_error"] = alterr
    return out


def write(tmp_path, mut=None):
    row = {"variants": {"buggy": variant(), "fixed": variant()}}
    doc = {"rows": 1, "pinned_result": {"rows": 1, "verified": 1, "problems": []}, "details": {"D/run1": row}}
    if mut:
        mut(doc)
    p = tmp_path / "summary.json"
    p.write_text(json.dumps(doc))
    return p


def result(tmp_path, mut=None):
    return v.validate(write(tmp_path, mut))


def test_valid_parseable_divergence(tmp_path):
    r, code = result(tmp_path)
    assert code == 0 and r["outcome"] == "verified"
    assert r["parseable_divergence_count"] == 1
    assert r["z3_version_pairs"] == [["4.14.1.0", "4.8.12.0"]]


def test_missing_file_not_established(tmp_path):
    r, code = v.validate(tmp_path / "missing.json")
    assert code == 1 and r["outcome"] == "not_established"


def test_exact_agreement_fails_closed(tmp_path):
    r, code = result(tmp_path, lambda x: x["details"]["D/run1"].update({"variants": {"buggy": variant(same=True), "fixed": variant(same=True)}}))
    assert code == 1 and any("no parseable altered-environment divergence" in p for p in r["problems"])


def test_altered_environment_error_fails_closed(tmp_path):
    r, code = result(tmp_path, lambda x: x["details"]["D/run1"]["variants"]["buggy"].update(altered_error="unparseable_output"))
    assert code == 1 and any("altered environment errors" in p for p in r["problems"])


def test_same_z3_version_fails_closed(tmp_path):
    r, code = result(tmp_path, lambda x: x["details"]["D/run1"].update({"variants": {"buggy": variant(alt="4.14.1.0"), "fixed": variant(alt="4.14.1.0")}}))
    assert code == 1 and "pinned/altered z3 versions do not differ" in r["problems"]


def test_pinned_incomplete_fails_closed(tmp_path):
    r, code = result(tmp_path, lambda x: x["pinned_result"].update(verified=0, problems=["x"]))
    assert code == 1 and "pinned environment incomplete" in r["problems"]


def test_round4_unset_ld_summary_validates():
    root = Path(__file__).resolve().parents[1] / "evidence" / "iteration2-real-bundles" / "round4" / "consumer_verification" / "environment-soname-trap-control" / "environment-control-summary.json"
    r, code = v.validate(root)
    assert code == 0 and r["outcome"] == "verified"
    assert r["parseable_rows"] == 34 and r["parseable_divergence_count"] == 29
