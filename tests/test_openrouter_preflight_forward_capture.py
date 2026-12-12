import hashlib
import json
import re
import shutil
from pathlib import Path

import scripts.validate_openrouter_preflight_forward_capture as v

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "metrics/openrouter-preflight-forward-capture/v0.json"
DOC = ROOT / "docs/analysis/2026-12-11-openrouter-preflight-forward-capture-final-state.md"
EVIDENCE = ROOT / "evidence/openrouter-preflight-forward-capture"
PREFLIGHT_EVIDENCE = ROOT / "evidence/openrouter-preflight-capture"
REPORT = ROOT / "docs/analysis/2026-12-11-openrouter-request-id-fresh-probe-partial-resolution.md"


def metric():
    return json.loads(ART.read_text())


def write(tmp, data):
    path = tmp / "x.json"
    path.write_text(json.dumps(data, sort_keys=True))
    return path


def mismatch(tmp, mutate):
    data = metric()
    mutate(data)
    result = v.validate(ROOT, write(tmp, data))
    return result["outcome"] == "not_established" and "independent recomputation mismatch" in result["problems"]


def sha(path):
    raw = Path(path).read_bytes()
    return hashlib.sha256(raw).hexdigest(), len(raw)


def test_valid():
    result = v.validate(ROOT, ART)
    assert result["outcome"] == "verified", result["problems"]


def test_inventory_exact():
    inventory = v.validate(ROOT, ART)["inventory"]
    assert inventory == {
        "capture_count": 3,
        "statuses": [200, 200, 200],
        "response_id_present": [True, True, True],
        "request_id_present": [False, False, False],
    }


def test_capture_order_and_sources_exact():
    data = metric()
    assert data["capture_order"] == [
        "lane-c-round5-2026-12-10",
        "prompt-round3-2026-12-10",
        "lane-c-provenance-live-2026-12-11",
    ]
    expected = {
        "lane-c-round5-2026-12-10": "f3669d3d97c9e96ce586f6568f349b5f3be6d63b",
        "prompt-round3-2026-12-10": "542f9fadd6f63416ba827045635f3d55fd7b3694",
        "lane-c-provenance-live-2026-12-11": "67697e2925ef3d05bcc1cdeed5c91b5c7b7d36c9",
    }
    assert {cid: row["source"]["commit"] for cid, row in data["captures"].items()} == expected
    assert all(row["source"]["repo"] == "mumei-lang/mumei-demo" for row in data["captures"].values())


def test_capture_facts_exact():
    keys = [
        "choices",
        "created",
        "id",
        "model",
        "object",
        "provider",
        "service_tier",
        "system_fingerprint",
        "usage",
    ]
    for row in metric()["captures"].values():
        assert row["facts"]["status"] == 200
        assert row["facts"]["ok"] is True
        assert row["facts"]["model"] == "openai/gpt-6-luna"
        assert row["facts"]["base_url_host"] == "openrouter.ai"
        assert row["facts"]["response_id_present"] is True
        assert row["facts"]["request_id_present"] is False
        assert row["facts"]["body_request_id_key_present"] is False
        assert row["facts"]["body_id_is_response_id"] is True
        assert row["facts"]["body_top_level_keys"] == keys
        assert row["facts"]["compatibility_dropped"] == []
        assert all(row["consistency"].values())


def test_aggregate_and_boundary_exact():
    data = metric()
    keys = [
        "choices",
        "created",
        "id",
        "model",
        "object",
        "provider",
        "service_tier",
        "system_fingerprint",
        "usage",
    ]
    assert all(data["aggregate"].values())
    assert data["request_id_reading"] == "unresolved_provider_or_capture"
    assert data["request_id_body_channel"] == {
        "established": "for these three vendored HTTP 200 response bodies, no top-level request_id/x-request-id/requestId key is present and the top-level id field is the captured response_id",
        "body_top_level_keys": [keys, keys, keys],
        "request_id_key_present": [False, False, False],
        "id_is_response_id": [True, True, True],
        "not_established": "universal provider behavior, header-channel emission, SDK exposure behavior in the preflight capture path, and per-audit-call wire completeness remain unresolved",
    }
    assert data["historical_preflights"] == {
        "lane_c_round4_http200": "never_recorded_unrecoverable_producer_reported",
        "prompt_round2_http200": "never_recorded_unrecoverable_producer_reported",
    }
    for text in data["not_established"].values():
        assert text
    assert "response-body top-level key absence is established only for the three vendored captures" in data["not_established"]["request_id_cause"]
    assert "producer chain-of-custody remains a boundary" in data["boundary"]
    assert "no historical missing byte is recovered" in data["boundary"]


def test_evidence_file_set_closed():
    actual = {p.relative_to(EVIDENCE).as_posix() for p in EVIDENCE.rglob("*") if p.is_file()}
    assert actual == {
        "CONSUMER_PINLIST.sha256",
        "source-manifest.json",
        "lane-c-round5-2026-12-10/metadata.json",
        "lane-c-round5-2026-12-10/response-body.bin",
        "prompt-round3-2026-12-10/metadata.json",
        "prompt-round3-2026-12-10/response-body.bin",
        "lane-c-provenance-live-2026-12-11/metadata.json",
        "lane-c-provenance-live-2026-12-11/response-body.bin",
    }


def test_pinlist_exact_and_complete():
    rows = {}
    for line in (EVIDENCE / "CONSUMER_PINLIST.sha256").read_text().splitlines():
        digest, size, rel = line.split(maxsplit=2)
        rows[rel] = (digest, int(size))
    assert set(rows) == set(v.PINS)
    for rel, want in v.PINS.items():
        assert rows[rel] == want
        assert sha(EVIDENCE / rel) == want


def test_source_manifest_strict_values():
    manifest = json.loads((EVIDENCE / "source-manifest.json").read_text())
    assert set(manifest) == v.SOURCE_MANIFEST_KEYS
    assert manifest["schema"] == "mumei-audit-consumer-pilot.openrouter-preflight-forward-capture-source/v0"
    assert len(manifest["captures"]) == 3
    for capture in manifest["captures"]:
        cid = capture["capture_id"]
        assert capture["source_commit"] == v.SOURCE[cid]["commit"]
        assert set(capture) == v.SOURCE_CAPTURE_KEYS
        assert len(capture["files"]) == 2
        for item in capture["files"]:
            assert set(item) == v.SOURCE_FILE_KEYS
            assert item["sha256"], item
            assert item["bytes"] > 0


def test_status_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["captures"]["lane-c-round5-2026-12-10"]["facts"].__setitem__("status", 201))


def test_request_id_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["captures"]["lane-c-round5-2026-12-10"]["facts"].__setitem__("request_id_present", True))


def test_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__("request_id_reading", "provider_does_not_emit_request_id"))


def test_source_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["captures"]["lane-c-round5-2026-12-10"]["source"].__setitem__("commit", "0" * 40))


def copy_evidence(tmp):
    work = tmp / "repo"
    shutil.copytree(EVIDENCE, work / "evidence/openrouter-preflight-forward-capture")
    target = work / "metrics/openrouter-preflight-forward-capture"
    target.mkdir(parents=True)
    target.joinpath("v0.json").write_text(json.dumps(metric(), sort_keys=True))
    return work, target / "v0.json"


def test_response_body_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / "evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/response-body.bin"
    path.write_bytes(path.read_bytes() + b" ")
    assert v.validate(work, artifact)["outcome"] == "not_established"


def test_evidence_file_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / "evidence/openrouter-preflight-forward-capture/lane-c-round5-2026-12-10/metadata.json"
    outside = tmp_path / "outside-metadata.json"
    outside.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result["outcome"] == "not_established"
    assert result["problems"] == ["vendored evidence unreadable: ValueError"], "contamination is a zero-byte hard-stop, never read-and-judge"


def test_evidence_root_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    root = work / "evidence/openrouter-preflight-forward-capture"
    outside = tmp_path / "outside-evidence-root"
    shutil.copytree(root, outside)
    shutil.rmtree(root)
    root.symlink_to(outside, target_is_directory=True)
    result = v.validate(work, artifact)
    assert result["outcome"] == "not_established"
    assert result["problems"] == ["vendored evidence unreadable: ValueError"], "contamination is a zero-byte hard-stop, never read-and-judge"


def test_pinlist_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    pinlist = work / "evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256"
    outside = tmp_path / "outside-pinlist.sha256"
    outside.write_bytes(pinlist.read_bytes())
    pinlist.unlink()
    pinlist.symlink_to(outside)
    result = v.validate(work, artifact)
    assert result["outcome"] == "not_established"
    assert result["problems"] == ["vendored evidence unreadable: ValueError"], "contamination is a zero-byte hard-stop, never read-and-judge"


def test_parent_evidence_symlink_rejected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    evidence = work / "evidence"
    outside = tmp_path / "evidence-outside"
    shutil.copytree(evidence, outside)
    shutil.rmtree(evidence)
    evidence.symlink_to(outside, target_is_directory=True)
    result = v.validate(work, artifact)
    assert result["outcome"] == "not_established"
    assert result["problems"] == ["vendored evidence unreadable: ValueError"], "contamination is a zero-byte hard-stop, never read-and-judge"


def test_metadata_mutation_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / "evidence/openrouter-preflight-forward-capture/prompt-round3-2026-12-10/metadata.json"
    data = json.loads(path.read_text())
    data["status"] = 500
    path.write_text(json.dumps(data, sort_keys=True))
    assert v.validate(work, artifact)["outcome"] == "not_established"


def test_missing_pinlist_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    (work / "evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256").unlink()
    assert v.validate(work, artifact)["outcome"] == "not_established"


def test_duplicate_key_rejected(tmp_path):
    path = tmp_path / "dup.json"
    path.write_text('{"schema":1,"schema":2}')
    assert v.validate(ROOT, path)["problems"] == ["strict json unreadable"]


def test_nonfinite_constant_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"schema": NaN}')
    assert v.validate(ROOT, path)["problems"] == ["strict json unreadable"]


def test_evidence_has_no_secret_or_sensitive_headers():
    for path in EVIDENCE.rglob("*"):
        if path.is_file():
            raw = path.read_bytes()
            assert not re.search(rb"sk-or-[A-Za-z0-9_-]{8,}", raw), path
            assert b"set-cookie" not in raw.lower()
            assert b"__cf_bm" not in raw
    for metadata_path in EVIDENCE.glob("*/metadata.json"):
        metadata = json.loads(metadata_path.read_text())
        assert not (set(metadata["response_headers"]) & v.SENSITIVE_HEADERS)
        assert set(metadata["response_headers"]) <= v.SAFE_HEADERS


def test_historical_analysis_doc_pins_are_exact():
    text = DOC.read_text()
    files = [p for p in EVIDENCE.rglob("*") if p.is_file()]
    for path in files:
        digest, size = sha(path)
        assert f"| `{path.relative_to(ROOT)}` | `{digest}` | {size} |" in text
    assert "| `metrics/openrouter-preflight-forward-capture/v0.json` | `c1c23ab5231f83e3e512e7d891a943ddffd6fae86870c578e8b51ede4b3c5555` | 8523 |" in text


def test_analysis_doc_boundary_words():
    text = DOC.read_text()
    assert "No new LLM call" in text
    assert "unrecoverable" in text
    assert "unresolved_provider_or_capture" in text
    assert "not cryptographically prove" in text
    assert "not per-audit-call wire evidence" in text
    assert "never" in text and "production-acceptance evidence" in text


def test_request_id_fresh_probe_addendum_pins():
    text = REPORT.read_text()
    exact_pins = {
        "metrics/openrouter-preflight-forward-capture/v0.json": ("d6b283a8816ec7f040941f70395b89c5e87ee58846c024316580354f8016fb2b", 10998),
        "metrics/independent-reverification-edge-reduction/v0.json": ("395b5bdcc9d346dbfe60f1232e796bb2dd96477cbd4b42fc446905ceea7bef61", 27287),
        "metrics/consumer-trust-report/v1.json": ("c3ff4d88b30c89e9387e2f336831147ff43a9ccfb252056bbb5db380e89a28a2", 34686),
        "scripts/capture_openrouter_preflight.py": ("421b7af50550da220bd51d4b00a990b1653c3248aacfbf6c91acad84343eeaa5", 3433),
        "scripts/validate_openrouter_preflight_forward_capture.py": ("325ce5c6feb5c04f85405fa0e9797c81eeee2261ed362a8853640eeed5c4b0e0", 17671),
        "scripts/validate_independent_reverification_edge_reduction.py": ("ff68d015f8b410a4037d31dc0052c24c930884bb133fb1709362a812a44226ad", 32419),
        "scripts/build_consumer_trust_report_v1.py": ("83245e511e5d05c33bdea8cfcbcc8cc8ff45c5bf0c8e48404f241d358d283e10", 9319),
        "scripts/validate_consumer_trust_report_v1.py": ("0cc2287bde62e61371a1b4c91b58fc4c6328afdd7833b22afc4e0234bfe3fe02", 3285),
        "evidence/openrouter-preflight-capture/CONSUMER_PINLIST.sha256": ("d482b349e87cb7a1f5ae35524f0014e10f6b2f7e1e1c28bc71b0864584d74a68", 670),
    }
    for rel, (digest, size) in exact_pins.items():
        assert f"| `{rel}` | `{digest}` | {size} |" in text
    # The addendum's pin table is historical context. Later probe captures and
    # the rolling pinlist are validated in the edge-reduction lane rather than
    # retroactively rewritten into this report.
    for path in EVIDENCE.rglob("*"):
        if path.is_file():
            digest, size = sha(path)
            assert f"| `{path.relative_to(ROOT)}` | `{digest}` | {size} |" in text
    for capture in ["org-key-2026-12-10", "valid-openrouter-key-2026-12-11"]:
        for path in (PREFLIGHT_EVIDENCE / capture).rglob("*"):
            if path.is_file():
                digest, size = sha(path)
                assert f"| `{path.relative_to(ROOT)}` | `{digest}` | {size} |" in text


def test_request_id_fresh_probe_addendum_boundary():
    text = " ".join(REPORT.read_text().split())
    for phrase in [
        "fresh consumer-controlled HTTP 200 probe established",
        "partially resolved for one direct-HTTP response",
        "audit SDK/capture-path cause remains unresolved",
        "exactly one direct-HTTP chat-completion request",
        "exact reproduction of the producer preflight request shape",
        "not an audit-quality measurement",
        "not cryptographic proof of network truth",
        "not itself an emitted request-ID header",
        "producer-generated filtered views rather than raw wire-header captures",
        "per-audit-call wire completeness",
        "network authenticity or producer chain-of-custody",
        "production acceptance",
        "narrowed, not erased",
    ]:
        assert phrase in text


def test_workflow_coverage():
    text = (ROOT / ".github/workflows/consumer-semantics.yml").read_text()
    assert "scripts/validate_openrouter_preflight_forward_capture.py" in text
    assert "tests/test_openrouter_preflight_forward_capture.py" in text
    assert "evidence/openrouter-preflight-forward-capture/**" in text
    assert "metrics/openrouter-preflight-forward-capture/**" in text
    assert "docs/analysis/2026-12-11-openrouter-preflight-forward-capture-final-state.md" in text
    assert "docs/analysis/2026-12-11-openrouter-request-id-fresh-probe-partial-resolution.md" in text


def test_capture_order_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__("capture_order", list(reversed(x["capture_order"]))))


def test_aggregate_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["aggregate"].__setitem__("request_id_absent_all", False))


def test_established_sentence_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x.__setitem__("established", "network authenticity established"))


def test_not_established_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["not_established"].__setitem__("network_authenticity", "proven"))


def test_historical_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["historical_preflights"].__setitem__("lane_c_round4_http200", "recovered"))


def test_body_channel_fact_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["captures"]["lane-c-round5-2026-12-10"]["facts"].__setitem__("body_request_id_key_present", True))


def test_body_channel_section_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["request_id_body_channel"].__setitem__("request_id_key_present", [True, False, False]))


def test_body_channel_boundary_mutation_fails(tmp_path):
    assert mismatch(tmp_path, lambda x: x["request_id_body_channel"].__setitem__("not_established", "provider non-emission established"))


def test_extra_evidence_file_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    (work / "evidence/openrouter-preflight-forward-capture/extra.json").write_text("{}")
    assert v.validate(work, artifact)["outcome"] == "not_established"


def test_nested_pinlist_name_is_not_an_escape_hole(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    nested = work / "evidence/openrouter-preflight-forward-capture/nested"
    nested.mkdir()
    (nested / "CONSUMER_PINLIST.sha256").write_text("junk")
    result = v.validate(work, artifact)
    assert result["outcome"] == "not_established"
    assert "pinlist file set mismatch" in result["problems"]


def test_malformed_pinlist_detected(tmp_path):
    work, artifact = copy_evidence(tmp_path)
    path = work / "evidence/openrouter-preflight-forward-capture/CONSUMER_PINLIST.sha256"
    path.write_text(path.read_text() + "malformed\n")
    assert v.validate(work, artifact)["outcome"] == "not_established"
