import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import recheck_iteration2_generation_evidence as g

SRC=Path(__file__).resolve().parents[1]/"evidence"/"iteration2-generation-synthetic"
def clone(tmp): d=tmp/"bundle";shutil.copytree(SRC,d);return d
def load(b,p): return json.loads((b/p).read_text())
def save(b,p,x): (b/p).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")))
def sha(x): return hashlib.sha256(x).hexdigest()
def repin(b):
 pin=load(b,"PINNED_SOURCE.json")
 for e in pin["files"]: e["sha256"]=sha((b/e["path"]).read_bytes())
 save(b,"PINNED_SOURCE.json",pin)
def run(b): return g.recheck(b)
def probs(r): return " | ".join(r["problems"])
def sync_workspace(b,path):
 e=load(b,"generation_evidence.json");data=(b/path).read_bytes()
 for x in e["workspace_manifest"]:
  if x["path"]==path: x["sha256"]=sha(data);x["byte_count"]=len(data)
 if path=="generation_policy.json": e["policy_document"]["sha256"]=sha(data)
 save(b,"generation_evidence.json",e);repin(b)
def test_positive_verified():
 r,c=run(SRC);assert c==0 and r["outcome"]=="verified",probs(r)
 assert "actual uniform-blind behavior" in " ".join(r["producer_declared_not_consumer_verified"])
def test_policy_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);p=load(b,"generation_policy.json");p["policy_id"]="changed";save(b,"generation_policy.json",p);repin(b)
 r,c=run(b);assert c==1 and "evidence.policy_document: sha256 does not recompute" in probs(r)
def test_uniform_blind_wording_rejected(tmp_path):
 b=clone(tmp_path);p=load(b,"generation_policy.json");p["uniform_blind_declaration"]=p["uniform_blind_declaration"].replace("no iteration-1","no any iteration-1");save(b,"generation_policy.json",p);sync_workspace(b,"generation_policy.json")
 r,c=run(b);assert c==1 and "uniform_blind_declaration: verbatim mismatch" in probs(r)
def test_bundled_repo_relative_input_is_digest_verified(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["access_log"][0]["artifact_reference"]="benchmark_input.json";save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==0,probs(r)

def test_explicit_external_pin_input_allowed_but_not_byte_verified(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["access_log"][0]["artifact_reference"]="proofs/replacement_recheck/vendored/llm_contract_benchmark.json";save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==0 and "benchmark input bytes not supplied" in " ".join(r["producer_declared_not_consumer_verified"])

def test_forbidden_input_access_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["access_log"].append({"artifact_reference":"artifact://benchmark-input","artifact_sha256":e["access_log"][0]["artifact_sha256"],"declared_purpose":"iteration-1 outcome fields consultation"});save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "forbidden input access" in probs(r)
def test_row_chain_candidate_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["candidate_sha256"]="0"*64;save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "candidate sha256 does not recompute" in probs(r)
def test_prompt_and_draft_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["prompt_sha256"]="0"*64;e["row_artifact_chain"][0]["draft_sha256"]="0"*64;save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "prompt sha256 mismatch" in probs(r) and "draft sha256 mismatch" in probs(r)
def test_missing_workspace_bytes_unresolved(tmp_path):
 b=clone(tmp_path);pin=load(b,"PINNED_SOURCE.json");pin["files"]=[x for x in pin["files"] if x["path"]!="generation/prompts/PY03-D05/run1.txt"];save(b,"PINNED_SOURCE.json",pin);(b/"generation/prompts/PY03-D05/run1.txt").unlink()
 r,c=run(b);assert c==1 and "unresolved workspace bytes" in probs(r)
def test_duplicate_cohort_key_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["row_artifact_chain"].append(dict(e["row_artifact_chain"][0]));save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "duplicate" in probs(r)
def test_real_shaped_synthetic_marker_rejected(tmp_path):
 b=clone(tmp_path);pin=load(b,"PINNED_SOURCE.json");pin["synthetic_fixture"]=False;save(b,"PINNED_SOURCE.json",pin);rep=load(b,"measurement_report.json");rep["synthetic"]=False;save(b,"measurement_report.json",rep)
 path="generation/drafts/PY03-D05/run1.json";d=load(b,path);d["synthetic"]=True;save(b,path,d);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "real-shaped bundle contains synthetic marker" in probs(r)
def test_secret_like_output_rejected(tmp_path):
 b=clone(tmp_path);path="generation/drafts/PY03-D05/run1.json";d=load(b,path);d["requires"]="api_key = 'not-a-real-credential-but-secret-shaped'";save(b,path,d);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "secret-looking" in probs(r)
