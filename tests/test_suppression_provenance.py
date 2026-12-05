import json
from pathlib import Path
from scripts.validate_suppression_provenance import validate

H="a"*64
BOUNDARY="suppression provenance only; never correctness, adequacy, approval, justification, defect truth, detection, resolution, semantic equivalence, or outcome-quality evidence"

def decision(**kw):
 d={"decision_id":"d1","finding_id":"f1","source_artifact_sha256":H,"rule_id":"baseline-1","rule_version":"v0","baseline_policy_sha256":H,"decision_type":"baseline_match","actor_type":"automation","created_at":"2026-12-05T00:00:00Z","rationale":{"state":"digest_pinned","artifact_sha256":H,"byte_count":10,"summary":"pinned rationale"},"scope":{"scope_type":"report","targets":["r1"],"expires_at":None,"review_at":"2026-12-12T00:00:00Z"},"report_effects":[{"report_id":"r1","effect":"baseline_matched"}],"supersedes":None,"boundary":BOUNDARY}
 d.update(kw); return d

def write_case(tmp_path,jmut=lambda j:None,smut=lambda s:None):
 j={"schema":"mumei-audit-consumer-pilot.suppression-decision-journal/v0","decisions":[decision()],"boundary":BOUNDARY}; jmut(j)
 s={"schema":"mumei-audit-consumer-pilot.report-suppression-sidecar/v0","report_id":"r1","report_sha256":H,"decision_ids":["d1"],"counts":{"suppressed_with_provenance":1,"suppressed_missing_provenance":0,"unsuppressed":2},"boundary":BOUNDARY}; smut(s)
 (tmp_path/"suppression-journal.json").write_text(json.dumps(j)); (tmp_path/"report-suppression-sidecar.json").write_text(json.dumps(s))
 return validate(tmp_path)

def test_valid(tmp_path): assert write_case(tmp_path)["outcome"]=="verified"
def test_missing_file(tmp_path): assert validate(tmp_path)["outcome"]=="not_established"
def test_duplicate_json_rejected(tmp_path):
 (tmp_path/"suppression-journal.json").write_text('{"schema":"x","schema":"x"}'); (tmp_path/"report-suppression-sidecar.json").write_text('{}')
 assert any("unreadable" in x for x in validate(tmp_path)["problems"])
def test_exact_journal_keys(tmp_path):
 r=write_case(tmp_path,lambda j:j.update(extra=1)); assert any("journal: exact keys" in x for x in r["problems"])
def test_exact_decision_keys(tmp_path):
 r=write_case(tmp_path,lambda j:j["decisions"][0].pop("finding_id")); assert any("exact keys" in x for x in r["problems"])
def test_bad_digest(tmp_path):
 r=write_case(tmp_path,lambda j:j["decisions"][0].update(source_artifact_sha256="z"*64)); assert any("malformed sha256" in x for x in r["problems"])
def test_unknown_actor(tmp_path):
 r=write_case(tmp_path,lambda j:j["decisions"][0].update(actor_type="unknown")); assert any("unknown actor_type" in x for x in r["problems"])
def test_missing_rationale_nulls_required(tmp_path):
 def m(j): j["decisions"][0]["rationale"]={"state":"missing_evidence","artifact_sha256":H,"byte_count":None,"summary":"historical rationale absent"}
 r=write_case(tmp_path,m,lambda s:s["counts"].update(suppressed_with_provenance=0,suppressed_missing_provenance=1)); assert any("null artifact pin" in x for x in r["problems"])
def test_missing_rationale_valid(tmp_path):
 def m(j): j["decisions"][0]["rationale"]={"state":"missing_evidence","artifact_sha256":None,"byte_count":None,"summary":"historical rationale absent"}
 r=write_case(tmp_path,m,lambda s:s["counts"].update(suppressed_with_provenance=0,suppressed_missing_provenance=1)); assert r["outcome"]=="verified"
def test_sidecar_unknown_decision(tmp_path):
 r=write_case(tmp_path,smut=lambda s:s.update(decision_ids=["other"])); assert any("absent from journal" in x for x in r["problems"])
def test_sidecar_count_mismatch(tmp_path):
 r=write_case(tmp_path,smut=lambda s:s["counts"].update(unsuppressed=0,suppressed_with_provenance=0)); assert any("do not equal" in x for x in r["problems"])
def test_unknown_effect(tmp_path):
 r=write_case(tmp_path,lambda j:j["decisions"][0]["report_effects"][0].update(effect="hidden")); assert any("unknown effect" in x for x in r["problems"])
def test_bad_time(tmp_path):
 r=write_case(tmp_path,lambda j:j["decisions"][0].update(created_at="today")); assert any("RFC3339" in x for x in r["problems"])
def test_supersession_unknown(tmp_path):
 r=write_case(tmp_path,lambda j:j["decisions"][0].update(supersedes="old")); assert any("superseded decision id absent" in x for x in r["problems"])
