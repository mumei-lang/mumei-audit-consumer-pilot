import json
from pathlib import Path
from scripts.validate_acceptance_vocabulary_mapping import validate

ROOT=Path(__file__).resolve().parents[1]
PROFILE=ROOT/"profiles/acceptance-vocabulary-mapping/v0.json"

def load():
 return json.loads(PROFILE.read_text())

def write(tmp_path,obj):
 p=tmp_path/"profile.json"; p.write_text(json.dumps(obj)+"\n"); return p

def result(tmp_path,obj): return validate(write(tmp_path,obj))

def test_committed_profile_verified():
 r=validate(PROFILE); assert r["outcome"]=="verified",r

def test_exact_keys_enforced(tmp_path):
 obj=load(); obj["extra"]=True
 assert any("exact keys" in x for x in result(tmp_path,obj)["problems"])

def test_duplicate_json_key_rejected(tmp_path):
 p=tmp_path/"profile.json"; p.write_text('{"schema":"x","schema":"x"}')
 assert validate(p)["outcome"]=="not_established"

def test_unknown_demo_token_rejected(tmp_path):
 obj=load(); obj["mapping_entries"][0]["mumei_demo_token"]="GREEN"
 assert any("unknown mumei-demo token" in x for x in result(tmp_path,obj)["problems"])

def test_rejected_certified_direct_mapping_rejected(tmp_path):
 obj=load(); obj["mapping_entries"][0]["mumei_demo_token"]="CERTIFIED"
 assert any("no direct consumer analogue" in x for x in result(tmp_path,obj)["problems"])

def test_semantic_equivalence_true_rejected(tmp_path):
 obj=load(); obj["mapping_entries"][0]["semantic_equivalence"]=True
 assert any("semantic_equivalence must be false" in x for x in result(tmp_path,obj)["problems"])

def test_unknown_mapping_safety_rejected(tmp_path):
 obj=load(); obj["mapping_entries"][0]["mapping_safety"]="safe"
 assert any("unknown mapping_safety" in x for x in result(tmp_path,obj)["problems"])

def test_missing_consumer_token_coverage_rejected(tmp_path):
 obj=load(); obj["mapping_entries"]=obj["mapping_entries"][:-1]
 assert any("cover each inventoried consumer token" in x for x in result(tmp_path,obj)["problems"])

def test_duplicate_consumer_token_rejected(tmp_path):
 obj=load(); obj["mapping_entries"][1]["consumer_token"]="verified"
 assert any("duplicate consumer token" in x for x in result(tmp_path,obj)["problems"])

def test_consumer_token_not_in_inventory_rejected(tmp_path):
 obj=load(); obj["mapping_entries"][0]["consumer_token"]="pass"
 assert any("not inventoried" in x for x in result(tmp_path,obj)["problems"])

def test_missing_unmapped_explanation_rejected(tmp_path):
 obj=load(); obj["unmapped_mumei_demo_tokens"]=obj["unmapped_mumei_demo_tokens"][:1]
 assert any("explanation set mismatch" in x for x in result(tmp_path,obj)["problems"])

def test_boundary_non_equivalence_required(tmp_path):
 obj=load(); obj["boundary"]="operational mapping"
 assert any("boundary" in x for x in result(tmp_path,obj)["problems"])
