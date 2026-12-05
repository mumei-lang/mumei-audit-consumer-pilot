import json
from pathlib import Path
from scripts.instrumentation_events import append_event,event,validate_event,validate_jsonl

def valid(): return event("consumer re-check","completed",row_key="r1")
def test_valid_event(): assert validate_event(valid())==[]
def test_exact_keys():
 x=valid(); x["extra"]=1; assert "event: exact keys violation" in validate_event(x)
def test_unknown_span():
 x=valid(); x["span"]="hidden"; assert "unknown span" in validate_event(x)
def test_bad_time():
 x=valid(); x["occurred_at"]="now"; assert "occurred_at malformed" in validate_event(x)
def test_unknown_quality():
 x=valid(); x["capture_quality"]="perfect"; assert "unknown capture_quality" in validate_event(x)
def test_bad_row_key():
 x=valid(); x["row_key"]=""; assert "row_key malformed" in validate_event(x)
def test_bad_reference_key():
 x=valid(); x["artifact_references"]=[{"path":"a","sha256":"a"*64,"byte_count":1,"x":1}]; assert any("exact keys" in p for p in validate_event(x))
def test_bad_reference_digest():
 x=valid(); x["artifact_references"]=[{"path":"a","sha256":"z"*64,"byte_count":1}]; assert any("sha256 malformed" in p for p in validate_event(x))
def test_bad_reference_path():
 x=valid(); x["artifact_references"]=[{"path":"../a","sha256":"a"*64,"byte_count":1}]; assert any("unsafe path" in p for p in validate_event(x))
def test_unknown_outcome():
 x=valid(); x["outcome"]="success"; assert "unknown outcome" in validate_event(x)
def test_friction_type():
 x=valid(); x["friction"]=[1]; assert "friction string list required" in validate_event(x)
def test_secret_rejected():
 x=valid(); x["friction"]=["api_key exposed"]; assert "secret-shaped output forbidden" in validate_event(x)
def test_append_and_validate(tmp_path):
 p=tmp_path/"events.jsonl"; assert append_event(p,valid())==[]; r=validate_jsonl(p); assert r["outcome"]=="verified" and r["event_count"]==1
def test_validate_missing(tmp_path): assert validate_jsonl(tmp_path/"missing")["outcome"]=="not_established"
def test_validate_empty(tmp_path):
 p=tmp_path/"events.jsonl"; p.write_text(""); assert validate_jsonl(p)["outcome"]=="not_established"
def test_validate_invalid_line(tmp_path):
 p=tmp_path/"events.jsonl"; p.write_text("not json\n"); r=validate_jsonl(p); assert any("invalid json" in x for x in r["problems"])
