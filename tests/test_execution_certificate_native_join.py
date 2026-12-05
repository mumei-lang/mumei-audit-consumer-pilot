import json
from pathlib import Path
from scripts.validate_execution_certificate_native_join import validate

def sha(c): return c*64

def obj():
 return {"schema":"mumei-audit-consumer-pilot.execution-certificate-native-join/v0","row_id":"PY01-D01/run1","iteration":{"candidate_artifact_sha256":sha('a'),"candidate_mm_sha256":sha('b'),"frozen_plan_digest":sha('c'),"bundle_sha256":sha('d'),"sidecar_sha256":sha('e')},"certificate":{"certificate_sha256":sha('f'),"certificate_hash_field":"producer-value","atom_content_hashes":{"atom1":"opaque"},"source_file_sha256":sha('b'),"z3_version":"4.x"},"native":{"build_id":None,"llvm_sha256":None,"object_sha256":None,"evidence_fingerprint":None},"join_classes":["row-internal","certificate-source","runtime-environment"],"boundary":"join identity evidence only; never correctness evidence"}

def write(tmp_path,x):
 p=tmp_path/"join.json"; p.write_text(json.dumps(x)+"\n"); return p

def check(tmp_path,x): return validate(write(tmp_path,x))

def test_valid_artifact_verified(tmp_path):
 r=check(tmp_path,obj()); assert r["outcome"]=="verified",r

def test_exact_keys_rejected(tmp_path):
 x=obj(); x["extra"]=1
 assert any("exact keys" in x for x in check(tmp_path,x)["problems"])

def test_duplicate_json_key_rejected(tmp_path):
 p=tmp_path/"join.json"; p.write_text('{"schema":"x","schema":"x"}')
 assert validate(p)["outcome"]=="not_established"

def test_schema_mismatch_rejected(tmp_path):
 x=obj(); x["schema"]="other"
 assert "schema mismatch" in check(tmp_path,x)["problems"]

def test_unknown_join_class_rejected(tmp_path):
 x=obj(); x["join_classes"]=["semantic-equivalence"]
 assert any("closed class" in p for p in check(tmp_path,x)["problems"])

def test_uppercase_digest_rejected(tmp_path):
 x=obj(); x["iteration"]["candidate_artifact_sha256"]="A"*64
 assert any("candidate_artifact" in p for p in check(tmp_path,x)["problems"])

def test_all_iteration_absence_rejected(tmp_path):
 x=obj(); x["iteration"]={k:None for k in x["iteration"]}
 assert any("at least one digest" in p for p in check(tmp_path,x)["problems"])

def test_certificate_source_requires_source_join(tmp_path):
 x=obj(); x["certificate"]["source_file_sha256"]=None
 assert any("certificate-source" in p for p in check(tmp_path,x)["problems"])

def test_row_internal_requires_bundle_or_sidecar(tmp_path):
 x=obj(); x["iteration"]["bundle_sha256"]=None; x["iteration"]["sidecar_sha256"]=None
 assert any("row-internal" in p for p in check(tmp_path,x)["problems"])

def test_runtime_environment_requires_z3_and_sidecar(tmp_path):
 x=obj(); x["certificate"]["z3_version"]=None
 assert any("runtime-environment" in p for p in check(tmp_path,x)["problems"])

def test_native_class_requires_native_key(tmp_path):
 x=obj(); x["join_classes"]=["native-artifact"]
 assert any("native-artifact" in p for p in check(tmp_path,x)["problems"])

def test_optional_absence_is_explicitly_valid(tmp_path):
 x=obj(); x["join_classes"]=["row-internal"]; x["certificate"]["certificate_sha256"]=None; x["certificate"]["certificate_hash_field"]=None
 assert check(tmp_path,x)["outcome"]=="verified"

def test_atom_hashes_must_be_strings(tmp_path):
 x=obj(); x["certificate"]["atom_content_hashes"]={"atom":None}
 assert any("atom_content_hashes" in p for p in check(tmp_path,x)["problems"])

def test_boundary_required(tmp_path):
 x=obj(); x["boundary"]="join"
 assert any("boundary" in p for p in check(tmp_path,x)["problems"])
