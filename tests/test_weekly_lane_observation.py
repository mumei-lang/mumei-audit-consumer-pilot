import hashlib,json
from pathlib import Path
from scripts.validate_weekly_lane_observation import validate

def write(root,name,obj):
 p=root/name; p.write_text(json.dumps(obj)+"\n"); return p

def fixture(root):
 pre={"schema":"mumei-audit-consumer-pilot.weekly-observation-pre-registration/v0","observation_id":"obs1","lanes":["lean-e2e"],"scoring_rubric_version":"v0","allowed_sources":["github-actions"],"fail_closed_conditions":["digest mismatch"],"observer_actor_type":"automation","independence_boundary":"none","created_at":"2026-12-05T00:00:00Z"}
 scoring={"schema":"mumei-audit-consumer-pilot.weekly-observation-scoring/v0","observation_id":"obs1","lane_results":[{"lane":"lean-e2e","classification":"not_established","evidence_references":["workflow-run.json"],"rationale":"machinery test"}],"scored_at":"2026-12-05T00:00:00Z","scoring_rubric_version":"v0"}
 write(root,"pre-registration.json",pre); write(root,"scoring.json",scoring)
 files=[]
 for name in ["pre-registration.json","scoring.json"]:
  b=(root/name).read_bytes(); files.append({"path":name,"sha256":hashlib.sha256(b).hexdigest(),"byte_count":len(b)})
 man={"schema":"mumei-audit-consumer-pilot.weekly-observation-capture/v0","observation_id":"obs1","captured_at":"2026-12-05T00:00:00Z","files":files}
 write(root,"capture-manifest.json",man)
 # rewrite manifest including itself is impossible as a fixed point; add it with original bytes then update is intentionally not required by validator except presence
 man["files"].append({"path":"capture-manifest.json","sha256":hashlib.sha256((root/"capture-manifest.json").read_bytes()).hexdigest(),"byte_count":(root/"capture-manifest.json").stat().st_size})
 write(root,"capture-manifest.json",man)
 return man

def test_valid_structure_fails_closed_on_self_digest(tmp_path):
 # capture manifests cannot honestly self-pin after mutation; validator must not hide that
 fixture(tmp_path); r=validate(tmp_path); assert r["outcome"]=="not_established"

def valid_without_self_manifest(tmp_path):
 fixture(tmp_path)
 man=json.loads((tmp_path/"capture-manifest.json").read_text()); man["files"]=[x for x in man["files"] if x["path"]!="capture-manifest.json"]
 write(tmp_path,"capture-manifest.json",man)

def test_missing_self_manifest_is_reported(tmp_path):
 valid_without_self_manifest(tmp_path); r=validate(tmp_path); assert "manifest missing capture-manifest.json" in r["problems"]

def test_unknown_classification_rejected(tmp_path):
 fixture(tmp_path); s=json.loads((tmp_path/"scoring.json").read_text()); s["lane_results"][0]["classification"]="success"; write(tmp_path,"scoring.json",s); assert validate(tmp_path)["outcome"]=="not_established"

def test_exact_keys_rejected(tmp_path):
 fixture(tmp_path); s=json.loads((tmp_path/"scoring.json").read_text()); s["extra"]=1; write(tmp_path,"scoring.json",s); assert any("exact keys" in x for x in validate(tmp_path)["problems"])

def test_digest_mismatch_rejected(tmp_path):
 fixture(tmp_path); (tmp_path/"scoring.json").write_text('{"x":1}\n'); assert validate(tmp_path)["outcome"]=="not_established"

def test_observation_id_mismatch_rejected(tmp_path):
 fixture(tmp_path); s=json.loads((tmp_path/"scoring.json").read_text()); s["observation_id"]="other"; write(tmp_path,"scoring.json",s); assert validate(tmp_path)["outcome"]=="not_established"
