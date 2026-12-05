import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import recheck_iteration2_generation_evidence as g
import recheck_iteration2_v2_evidence as base

SRC=Path(__file__).resolve().parents[1]/"evidence"/"iteration2-generation-synthetic"
REPORTS=["report.training.json","report.confirmatory.json","report.held_out.json","report.auxiliary.json"]
def clone(tmp): d=tmp/"bundle";shutil.copytree(SRC,d);return d
def load(b,p): return json.loads((b/p).read_text())
def save(b,p,x): (b/p).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")))
def sha(x): return hashlib.sha256(x).hexdigest()
def repin(b):
 pin=load(b,"PINNED_SOURCE.json")
 for e in pin["files"]: e["sha256"]=sha((b/e["path"]).read_bytes())
 (b/"PINNED_SOURCE.json").write_text(json.dumps(pin,indent=2,sort_keys=True)+"\n")
def run(b): return g.recheck(b)
def probs(r): return " | ".join(r["problems"])
def sync_workspace(b,path):
 e=load(b,"generation_evidence.json");data=(b/path).read_bytes()
 for x in e["workspace_manifest"]:
  if x["path"]==path: x["sha256"]=sha(data);x["byte_count"]=len(data)
 if path=="policy.json": e["policy_document"]["sha256"]=sha(data)
 save(b,"generation_evidence.json",e);repin(b)

def real_shaped_bundle(tmp):
 b=clone(tmp)
 pin=load(b,"PINNED_SOURCE.json")
 refmap={e.get("reference"):"artifact://"+e["path"] for e in pin["files"] if e["role"]=="artifact" and str(e.get("reference","")).startswith("synthetic://")}
 for path in b.rglob("*.json"):
  if path.name=="PINNED_SOURCE.json": continue
  x=load(b,str(path.relative_to(b)))
  def cv(o):
   if isinstance(o,dict):
    return {k:cv(v) for k,v in o.items() if k!="synthetic"}
   if isinstance(o,list): return [cv(v) for v in o]
   return refmap.get(o,o) if isinstance(o,str) else o
  x=cv(x)
  save(b,str(path.relative_to(b)),x)
 for rp in REPORTS:
  x=load(b,rp);x["synthetic"]=False;save(b,rp,x)
 for e in pin["files"]:
  if e.get("reference") in refmap: e["reference"]=refmap[e["reference"]]
 pin["synthetic_fixture"]=False;pin["boundary"]=base.REAL_SHAPED_BUNDLE_BOUNDARY
 (b/"PINNED_SOURCE.json").write_text(json.dumps(pin,indent=2,sort_keys=True)+"\n")
 plan=load(b,"plan.json")
 if isinstance(plan["candidate_generation"].get("refusals"),dict):
  ref=plan["candidate_generation"]["refusals"]["reference"].removeprefix("artifact://")
  data=(b/ref).read_bytes();plan["candidate_generation"]["refusals"]["sha256"]=sha(data);plan["candidate_generation"]["refusals"]["byte_count"]=len(data)
 plan["plan_digest"]=base.plan_digest(plan);save(b,"plan.json",plan)
 handoff=load(b,"freeze_handoff.json")
 if isinstance(handoff.get("refusals"),dict):
  handoff["refusals"]=dict(plan["candidate_generation"]["refusals"]);save(b,"freeze_handoff.json",handoff)
 for rp in REPORTS:
  x=load(b,rp);x["evaluation_plan_digest"]=plan["plan_digest"];save(b,rp,x)
 e=load(b,"generation_evidence.json")
 for w in e["workspace_manifest"]:
  data=(b/w["path"]).read_bytes();w["sha256"]=sha(data);w["byte_count"]=len(data)
 for row in e["row_artifact_chain"]:
  for field in ("prompt","draft","candidate"):
   ref=row[field+"_reference"].removeprefix("artifact://")
   row[field+"_sha256"]=sha((b/ref).read_bytes())
 e["policy_document"]["sha256"]=sha((b/"policy.json").read_bytes())
 e["completion_declaration"]["candidate_manifest_digest"]=sha((b/"candidates/manifest.json").read_bytes())
 save(b,"generation_evidence.json",e)
 repin(b)
 return b

def sync_policy_binding(b):
 data=(b/"policy.json").read_bytes();digest=sha(data)
 plan=load(b,"plan.json");plan["candidate_generation"]["policy_document"]["sha256"]=digest;plan["plan_digest"]=base.plan_digest(plan);save(b,"plan.json",plan)
 for rp in REPORTS:
  report=load(b,rp);report["evaluation_plan_digest"]=plan["plan_digest"];save(b,rp,report)
 handoff=load(b,"freeze_handoff.json");handoff["policy_document"]["sha256"]=digest;save(b,"freeze_handoff.json",handoff)
 sync_workspace(b,"policy.json")



def refresh_fixture_plan_binding(b):
 plan=load(b,"plan.json");plan["plan_digest"]=base.plan_digest(plan);save(b,"plan.json",plan)
 for rp in REPORTS:
  if not (b/rp).exists(): continue
  report=load(b,rp);report["evaluation_plan_digest"]=plan["plan_digest"];save(b,rp,report)
 repin(b)


def make_one_row_refused(b):
 key={"id":"PY03-D05","run":1};rendered="PY03-D05/run1"
 plan=load(b,"plan.json");cg=plan["candidate_generation"]
 cg["refused_rows"]=[rendered]
 refs_path="candidates/refusals.json";refs=load(b,refs_path)
 refs["entries"]=[{"cohort_key":dict(key),"fail_bytes_sha256":"1"*64,"byte_count":4,"rejection_record":"model declared FAIL — model-refusal rejection under the prompt escape hatch, not a parse failure"}]
 save(b,refs_path,refs);data=(b/refs_path).read_bytes();cg["refusals"]["sha256"]=sha(data);cg["refusals"]["byte_count"]=len(data)
 cm_path="candidates/manifest.json";cm=load(b,cm_path);cm["entries"]=[e for e in cm["entries"] if e["cohort_key"]!=key]
 save(b,cm_path,cm);data=(b/cm_path).read_bytes();cg["candidate_bytes"]["manifest_digest"]=sha(data);cg["candidate_bytes"]["byte_count"]=len(data)
 save(b,"plan.json",plan)
 (b/"report.training.json").unlink()
 pin=load(b,"PINNED_SOURCE.json");pin["files"]=[e for e in pin["files"] if e["path"]!="report.training.json"];save(b,"PINNED_SOURCE.json",pin)
 evidence=load(b,"generation_evidence.json")
 evidence["row_artifact_chain"]=[r for r in evidence["row_artifact_chain"] if r["cohort_key"]!=key]
 evidence["completion_declaration"]["candidate_manifest_digest"]=sha(data)
 save(b,"generation_evidence.json",evidence)
 handoff=load(b,"freeze_handoff.json");handoff["manifest_digest"]=sha(data);handoff["byte_count"]=len(data);handoff["refusals"]=dict(cg["refusals"]);save(b,"freeze_handoff.json",handoff)
 refresh_fixture_plan_binding(b)
 e=load(b,"generation_evidence.json")
 for w in e["workspace_manifest"]:
  fp=b/w["path"]
  if fp.exists(): data=(fp).read_bytes();w["sha256"]=sha(data);w["byte_count"]=len(data)
 save(b,"generation_evidence.json",e);repin(b)
 return rendered




def make_all_rows_refused(b):
 plan=load(b,"plan.json");cg=plan["candidate_generation"]
 keyobjs=[k for cohort in plan["cohorts"].values() for k in cohort["keys"]]
 cg["refused_rows"]=sorted(f"{k['id']}/run{k['run']}" for k in keyobjs)
 refs_path="candidates/refusals.json";refs=load(b,refs_path)
 refs["entries"]=[{"cohort_key":dict(k),"fail_bytes_sha256":"1"*64,"byte_count":4,"rejection_record":"model declared FAIL — model-refusal rejection under the prompt escape hatch, not a parse failure"} for k in keyobjs]
 save(b,refs_path,refs);data=(b/refs_path).read_bytes();cg["refusals"]["sha256"]=sha(data);cg["refusals"]["byte_count"]=len(data)
 cm_path="candidates/manifest.json";cm=load(b,cm_path);cm["entries"]=[];save(b,cm_path,cm)
 data=(b/cm_path).read_bytes();cg["candidate_bytes"]["manifest_digest"]=sha(data);cg["candidate_bytes"]["byte_count"]=len(data)
 save(b,"plan.json",plan)
 for rp in REPORTS:
  if (b/rp).exists(): (b/rp).unlink()
 pin=load(b,"PINNED_SOURCE.json");pin["files"]=[e for e in pin["files"] if e["role"]!="report"];save(b,"PINNED_SOURCE.json",pin)
 evidence=load(b,"generation_evidence.json");evidence["row_artifact_chain"]=[];evidence["completion_declaration"]["candidate_manifest_digest"]=sha(data);save(b,"generation_evidence.json",evidence)
 handoff=load(b,"freeze_handoff.json");handoff["manifest_digest"]=sha(data);handoff["byte_count"]=len(data);handoff["refusals"]=dict(cg["refusals"]);save(b,"freeze_handoff.json",handoff)
 refresh_fixture_plan_binding(b)
 e=load(b,"generation_evidence.json")
 for w in e["workspace_manifest"]:
  fp=b/w["path"]
  if fp.exists(): data=(fp).read_bytes();w["sha256"]=sha(data);w["byte_count"]=len(data)
 save(b,"generation_evidence.json",e);repin(b)


def test_positive_verified_multi_report_v1_package():
 r,c=run(SRC);assert c==0 and r["outcome"]=="verified",probs(r)
 assert "actual uniform-blind behavior" in " ".join(r["producer_declared_not_consumer_verified"])
 assert "iteration2-v2-evidence-bundle/v1" in r["integration"]
 assert "benchmark input bytes not supplied" not in " ".join(r["producer_declared_not_consumer_verified"])
 assert len(REPORTS)==4

def test_raw_draft_and_canonical_candidate_bytes_are_distinct():
 e=load(SRC,"generation_evidence.json")
 row=e["row_artifact_chain"][0]
 assert row["draft_sha256"]!=row["candidate_sha256"]
 assert sha((SRC/row["draft_reference"]).read_bytes())==row["draft_sha256"]

def test_producer_reference_commit_mismatch_rejected(tmp_path):
 b=clone(tmp_path);pin=load(b,"PINNED_SOURCE.json");pin["producer_reference"]["merge_commit"]="0"*40
 (b/"PINNED_SOURCE.json").write_text(json.dumps(pin,indent=2,sort_keys=True)+"\n")
 r,c=run(b);assert c==1 and "unexpected producer revision" in probs(r)

def test_frozen_plan_manifest_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);plan=load(b,"plan.json");plan["candidate_generation"]["candidate_bytes"]["manifest_digest"]="0"*64;save(b,"plan.json",plan);repin(b)
 r,c=run(b);assert c==1 and "frozen plan candidate manifest digest mismatch" in probs(r)

def test_frozen_plan_manifest_byte_count_mismatch_rejected(tmp_path):
 b=clone(tmp_path);plan=load(b,"plan.json");plan["candidate_generation"]["candidate_bytes"]["byte_count"]+=1;save(b,"plan.json",plan);repin(b)
 r,c=run(b);assert c==1 and "frozen plan candidate manifest byte_count mismatch" in probs(r)

def test_frozen_plan_policy_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);plan=load(b,"plan.json");plan["candidate_generation"]["policy_document"]["sha256"]="0"*64;save(b,"plan.json",plan);repin(b)
 r,c=run(b);assert c==1 and "frozen plan policy document digest mismatch" in probs(r)

def test_policy_id_must_match_frozen_plan(tmp_path):
 b=clone(tmp_path);plan=load(b,"plan.json");plan["candidate_generation"]["policy_id"]="foreign-policy";save(b,"plan.json",plan);repin(b)
 r,c=run(b);assert c==1 and "frozen plan policy_id does not match policy document" in probs(r)

def test_policy_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);p=load(b,"policy.json");p["policy_id"]="changed";save(b,"policy.json",p);repin(b)
 r,c=run(b);assert c==1 and "evidence.policy_document: sha256 does not recompute" in probs(r)

def test_uniform_blind_wording_rejected(tmp_path):
 b=clone(tmp_path);p=load(b,"policy.json");p["uniform_blind_declaration"]=p["uniform_blind_declaration"].replace("no iteration-1","no any iteration-1");save(b,"policy.json",p);sync_policy_binding(b)
 r,c=run(b);assert c==1 and "uniform_blind_declaration: verbatim mismatch" in probs(r)

def test_bundled_repo_relative_input_is_digest_verified(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["access_log"][0]["artifact_reference"]="benchmark_input.json";save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==0,probs(r)

def test_explicit_external_pin_input_allowed_but_not_byte_verified(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["access_log"][0]["artifact_reference"]="proofs/replacement_recheck/vendored/llm_contract_benchmark.json";save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==0 and "benchmark input bytes referenced only by external pin" in " ".join(r["producer_declared_not_consumer_verified"])

def test_forbidden_input_access_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["access_log"].append({"artifact_reference":"artifact://benchmark_input.json","artifact_sha256":e["access_log"][0]["artifact_sha256"],"declared_purpose":"iteration-1 outcome fields consultation"});save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "forbidden input access" in probs(r)

def test_row_chain_candidate_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["candidate_sha256"]="0"*64;save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "candidate sha256 does not recompute" in probs(r)

def test_prompt_and_draft_digest_mismatch_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["prompt_sha256"]="0"*64;e["row_artifact_chain"][0]["draft_sha256"]="0"*64;save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "prompt sha256 mismatch" in probs(r) and "draft sha256 mismatch" in probs(r)

def test_missing_workspace_bytes_unresolved(tmp_path):
 b=clone(tmp_path);pin=load(b,"PINNED_SOURCE.json");pin["files"]=[x for x in pin["files"] if x["path"]!="generation/prompts/PY03-D05/run1.txt"]
 (b/"PINNED_SOURCE.json").write_text(json.dumps(pin,indent=2,sort_keys=True)+"\n");(b/"generation/prompts/PY03-D05/run1.txt").unlink()
 r,c=run(b);assert c==1 and "unresolved workspace bytes" in probs(r)

def test_duplicate_cohort_key_rejected(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["row_artifact_chain"].append(dict(e["row_artifact_chain"][0]));save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "duplicate" in probs(r)

def test_non_first_report_candidate_pin_is_scanned(tmp_path):
 b=clone(tmp_path);rp="report.confirmatory.json";report=load(b,rp);report["rows"][0]["candidate_artifact"]["sha256"]="0"*64;save(b,rp,report);repin(b)
 r,c=run(b);assert c==1 and "v2 report candidate pin mismatch" in probs(r)

def test_candidate_types_must_match_param_declaration_values(tmp_path):
 b=clone(tmp_path);path="candidates/PY03-D05/run1.json";x=load(b,path);x["types"]["amount"]="i32";save(b,path,x);repin(b)
 r,c=run(b);assert c==1 and "types.amount: must match params type verbatim" in probs(r)

def test_draft_types_must_match_param_declaration_values(tmp_path):
 b=clone(tmp_path);path="generation/drafts/PY03-D05/run1.json";x=load(b,path);x["types"]["amount"]="i32";save(b,path,x);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "draft.PY03-D05/run1.types.amount: must match params type verbatim" in probs(r)

def test_candidate_provenance_class_must_match_frozen_plan(tmp_path):
 b=clone(tmp_path);path="candidates/PY03-D05/run1.json";x=load(b,path);x["provenance"]["class"]="synthetic";save(b,path,x);repin(b)
 r,c=run(b);assert c==1 and "provenance.class: does not match frozen plan provenance class" in probs(r)

def test_candidate_provenance_class_enum_and_runner_identity_fail_closed(tmp_path):
 b=clone(tmp_path);path="candidates/PY03-D05/run1.json";x=load(b,path);x["provenance"]={"class":"hand_picked","rendered_by":"hand-written"};save(b,path,x);repin(b)
 r,c=run(b);assert c==1 and "provenance.class: outside enum" in probs(r) and "rendered_by: mechanical runner identity mismatch" in probs(r)

def test_candidate_policy_id_must_match_policy_document(tmp_path):
 b=clone(tmp_path);path="candidates/PY03-D05/run1.json";x=load(b,path);x["policy_id"]="foreign-policy";save(b,path,x);repin(b)
 r,c=run(b);assert c==1 and "policy_id does not match generation policy" in probs(r)

def test_real_shaped_synthetic_marker_rejected(tmp_path):
 b=clone(tmp_path);pin=load(b,"PINNED_SOURCE.json");pin["synthetic_fixture"]=False;pin["boundary"]=base.REAL_SHAPED_BUNDLE_BOUNDARY
 (b/"PINNED_SOURCE.json").write_text(json.dumps(pin,indent=2,sort_keys=True)+"\n")
 for rp in REPORTS:
  rep=load(b,rp);rep["synthetic"]=False;save(b,rp,rep)
 path="generation/drafts/PY03-D05/run1.json";d=load(b,path);d["synthetic"]=True;save(b,path,d);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "real-shaped bundle contains synthetic marker" in probs(r)

def test_secret_like_output_rejected(tmp_path):
 b=clone(tmp_path);path="generation/drafts/PY03-D05/run1.json";d=load(b,path);d["requires"]="api_key = 'not-a-real-credential-but-secret-shaped'";save(b,path,d);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "secret-looking" in probs(r)

def set_prompt(b,text):
 path="generation/prompts/PY03-D05/run1.txt";(b/path).write_text(text);digest=sha((b/path).read_bytes());e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["prompt_sha256"]=digest;save(b,"generation_evidence.json",e);sync_workspace(b,path)

def test_domain_token_vault_prose_is_not_credential(tmp_path):
 b=clone(tmp_path);set_prompt(b,"Benchmark specimen sol-01-token-vault is domain metadata for a DeFi token vault; this prose mentions token semantics without assignment or key structure.")
 r,c=run(b);assert c==0,probs(r)

def test_token_assignment_sentinel_rejected(tmp_path):
 b=clone(tmp_path);set_prompt(b,"credential sentinel token = 'abc1234567890def' inside generated output")
 r,c=run(b);assert c==1 and "secret-looking" in probs(r)

def test_short_token_assignment_structure_still_rejected(tmp_path):
 b=clone(tmp_path);set_prompt(b,"credential sentinel token = 'x' is structurally secret-shaped even when the value is short")
 r,c=run(b);assert c==1 and "secret-looking" in probs(r)


def test_bearer_token_sentinel_rejected(tmp_path):
 b=clone(tmp_path);set_prompt(b,"authorization header sentinel Bearer abc1234567890def inside generated output")
 r,c=run(b);assert c==1 and "secret-looking" in probs(r)

def test_api_key_shape_sentinel_rejected(tmp_path):
 b=clone(tmp_path);set_prompt(b,"provider key shaped sentinel sk-live-abc1234567890def inside generated output")
 r,c=run(b);assert c==1 and "secret-looking" in probs(r)


def test_synthetic_bundle_artifact_marker_false_still_rejected(tmp_path):
 b=clone(tmp_path);path="generation/drafts/PY03-D05/run1.json";d=load(b,path);d["synthetic"]=False;save(b,path,d);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "optional synthetic marker must be true" in probs(r)


def test_real_shaped_bundle_without_artifact_markers_verified(tmp_path):
 b=real_shaped_bundle(tmp_path);r,c=run(b);assert c==0 and r["outcome"]=="verified",probs(r)

def test_real_shaped_artifact_marker_still_rejected(tmp_path):
 b=real_shaped_bundle(tmp_path);path="generation/drafts/PY03-D05/run1.json";d=load(b,path);d["synthetic"]=True;save(b,path,d);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "real-shaped bundle contains synthetic marker" in probs(r)

def test_real_shaped_report_role_synthetic_false_is_not_artifact_marker(tmp_path):
 b=real_shaped_bundle(tmp_path);r,c=run(b);assert c==0 and all("report.training.json: real-shaped" not in p for p in r["problems"])

def test_report_frozen_plan_digest_binding_rejected(tmp_path):
 b=clone(tmp_path);rp="report.held_out.json";report=load(b,rp);report["evaluation_plan_digest"]="0"*64;save(b,rp,report);repin(b)
 r,c=run(b);assert c==1 and "does not bind frozen plan digest" in probs(r)

def test_draft_contract_field_must_be_preserved_in_candidate(tmp_path):
 b=clone(tmp_path);path="generation/drafts/PY03-D05/run1.json";x=load(b,path);x["requires"]="amount > 1 && percent >= 0";save(b,path,x);e=load(b,"generation_evidence.json");e["row_artifact_chain"][0]["draft_sha256"]=sha((b/path).read_bytes());save(b,"generation_evidence.json",e);sync_workspace(b,path)
 r,c=run(b);assert c==1 and "does not exactly preserve the validated draft contract field" in probs(r)

def test_candidate_noncanonical_bytes_rejected(tmp_path):
 b=clone(tmp_path);path="candidates/PY03-D05/run1.json";x=load(b,path);(b/path).write_text(json.dumps(x,indent=2,sort_keys=True))
 # keep all digest chains honest so the isolated semantic failure is canonicalization
 data=(b/path).read_bytes();digest=sha(data);e=load(b,"generation_evidence.json")
 row=e["row_artifact_chain"][0];row["candidate_sha256"]=digest
 for w in e["workspace_manifest"]:
  if w["path"]==path:w["sha256"]=digest;w["byte_count"]=len(data)
 save(b,"generation_evidence.json",e)
 manifest=load(b,"candidates/manifest.json");manifest["entries"][0]["sha256"]=digest;manifest["entries"][0]["byte_count"]=len(data);save(b,"candidates/manifest.json",manifest)
 e=load(b,"generation_evidence.json");e["completion_declaration"]["candidate_manifest_digest"]=sha((b/"candidates/manifest.json").read_bytes());save(b,"generation_evidence.json",e)
 plan=load(b,"plan.json");plan["candidate_generation"]["candidate_bytes"]["manifest_digest"]=sha((b/"candidates/manifest.json").read_bytes());plan["candidate_generation"]["candidate_bytes"]["byte_count"]=len((b/"candidates/manifest.json").read_bytes());plan["plan_digest"]=base.plan_digest(plan);save(b,"plan.json",plan)
 for rp in REPORTS:
  report=load(b,rp);report["evaluation_plan_digest"]=plan["plan_digest"]
  if report["rows"][0]["cohort_key"]["id"]=="PY03-D05":report["rows"][0]["candidate_artifact"]["sha256"]=digest
  save(b,rp,report)
 sync_workspace(b,"candidates/manifest.json");sync_workspace(b,path)
 r,c=run(b);assert c==1 and "bytes are not canonical sorted compact JSON" in probs(r)

def test_non_artifact_bundled_input_still_requires_benchmark_purpose(tmp_path):
 b=clone(tmp_path);e=load(b,"generation_evidence.json");e["access_log"][0]["artifact_reference"]="benchmark_input.json";e["access_log"][0]["declared_purpose"]="unclassified input";save(b,"generation_evidence.json",e);repin(b)
 r,c=run(b);assert c==1 and "non-artifact input reference" in probs(r)

def test_nonfinite_json_rejected(tmp_path):
 b=clone(tmp_path);(b/"generation_evidence.json").write_text('{"schema_version":"mumei-demo.iteration2-generation-evidence/v0","x":NaN}');repin(b)
 r,c=run(b);assert c==1 and "malformed strict JSON" in probs(r)


def make_legacy_pre_refusal_shape(b):
 plan=load(b,"plan.json");plan["candidate_generation"].pop("refusals",None);plan["candidate_generation"].pop("refused_rows",None)
 plan["plan_digest"]=base.plan_digest(plan);save(b,"plan.json",plan)
 for rp in REPORTS:
  report=load(b,rp);report["evaluation_plan_digest"]=plan["plan_digest"];report["aggregation"].pop("generation_refused",None);save(b,rp,report)
 repin(b)


def test_round2_producer_revision_accepted_by_compatibility_map(tmp_path):
 b=clone(tmp_path);make_legacy_pre_refusal_shape(b)
 pin=load(b,"PINNED_SOURCE.json");pin["producer_reference"]["merge_commit"]="24cca20316d29d4ddd239e5f5dd8521ac33a62d1";save(b,"PINNED_SOURCE.json",pin)
 r,c=run(b);assert c==0 and r["outcome"]=="verified",probs(r)


def test_refusal_aware_empty_refusals_positive_fixture_verified():
 r,c=run(SRC);assert c==0 and r["outcome"]=="verified",probs(r)


def test_refusal_aware_nonempty_exact_accounting_positive(tmp_path):
 b=clone(tmp_path);rendered=make_one_row_refused(b)
 r,c=run(b);assert c==0 and r["outcome"]=="verified",probs(r)
 assert rendered


def test_refusals_artifact_digest_mismatch_fail_closed(tmp_path):
 b=clone(tmp_path);plan=load(b,"plan.json");plan["candidate_generation"]["refusals"]["sha256"]="0"*64;save(b,"plan.json",plan);repin(b)
 r,c=run(b);assert c==1 and "candidate_generation.refusals: sha256 mismatch" in probs(r)


def test_refusals_artifact_missing_bytes_fail_closed(tmp_path):
 b=clone(tmp_path);pin=load(b,"PINNED_SOURCE.json");pin["files"]=[e for e in pin["files"] if e["path"]!="candidates/refusals.json"];save(b,"PINNED_SOURCE.json",pin);(b/"candidates/refusals.json").unlink();repin(b)
 r,c=run(b);assert c==1 and "referenced artifact bytes absent" in probs(r)


def test_adopted_candidate_overlapping_generation_refused_fail_closed(tmp_path):
 b=clone(tmp_path);rendered=make_one_row_refused(b)
 original=load(SRC,"candidates/manifest.json");entry=next(e for e in original["entries"] if f"{e['cohort_key']['id']}/run{e['cohort_key']['run']}"==rendered)
 cm=load(b,"candidates/manifest.json");cm["entries"].append(entry);save(b,"candidates/manifest.json",cm);data=(b/"candidates/manifest.json").read_bytes()
 plan=load(b,"plan.json");plan["candidate_generation"]["candidate_bytes"]["manifest_digest"]=sha(data);plan["candidate_generation"]["candidate_bytes"]["byte_count"]=len(data);save(b,"plan.json",plan)
 evidence=load(b,"generation_evidence.json");evidence["completion_declaration"]["candidate_manifest_digest"]=sha(data);save(b,"generation_evidence.json",evidence)
 refresh_fixture_plan_binding(b)
 r,c=run(b);assert c==1 and "overlap generation-refused keys" in probs(r)


def test_refusals_unknown_schema_key_fail_closed(tmp_path):
 b=clone(tmp_path);report=load(b,"report.training.json");report["aggregation"]["invented_refusal_category"]=[];save(b,"report.training.json",report);repin(b)
 r,c=run(b);assert c==1 and "report.aggregation: shape mismatch" in probs(r)


def test_fabricated_generation_refused_statistic_fail_closed(tmp_path):
 b=clone(tmp_path);report=load(b,"report.training.json");report["aggregation"]["generation_refused"]=["PY03-D05/run1"];save(b,"report.training.json",report);repin(b)
 r,c=run(b);assert c==1 and "does not exactly account cohort refused keys" in probs(r)


def test_refusal_aware_all_rows_refused_positive(tmp_path):
 b=clone(tmp_path);make_all_rows_refused(b)
 r,c=run(b);assert c==0 and r["outcome"]=="verified",probs(r)


def test_refusal_aware_reports_rejected_when_all_rows_refused(tmp_path):
 b=clone(tmp_path);make_all_rows_refused(b)
 shutil.copy(SRC/"report.training.json",b/"report.training.json")
 pin=load(b,"PINNED_SOURCE.json");pin["files"].append({"path":"report.training.json","role":"report","sha256":sha((b/"report.training.json").read_bytes())});save(b,"PINNED_SOURCE.json",pin)
 r,c=run(b);assert c==1 and "every frozen plan row is generation-refused" in probs(r)
