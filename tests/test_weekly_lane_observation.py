import base64,hashlib,json
import pytest
from pathlib import Path
from scripts.validate_weekly_lane_observation import validate
import scripts.capture_weekly_lane_observation as capture

RUN={"repository":"mumei-lang/mumei-demo","run_id":123,"workflow_id":456,"run_number":7,"run_attempt":1,"name":"execution-chain-lane","path":".github/workflows/execution-chain-lane.yml","head_sha":"a"*40,"event":"schedule","status":"completed","conclusion":"success","created_at":"2026-12-07T05:20:00Z","updated_at":"2026-12-07T06:00:00Z","html_url":"https://github.com/mumei-lang/mumei-demo/actions/runs/123"}

def write(root,name,obj):
 p=root/name; p.write_text(json.dumps(obj)+"\n"); return p

def pre(obs='obs1'):
 return {"schema":"mumei-audit-consumer-pilot.weekly-observation-pre-registration/v0","observation_id":obs,"lanes":["execution-chain"],"scoring_rubric_version":"v0","allowed_sources":["github-actions"],"fail_closed_conditions":["digest mismatch"],"observer_actor_type":"automation","independence_boundary":"none","created_at":"2026-12-05T00:00:00Z","target_repository":"mumei-lang/mumei-demo","workflow_path":".github/workflows/execution-chain-lane.yml","scheduled_window_start":"2026-12-07T05:17:00Z","scheduled_window_end":"2026-12-08T05:17:00Z"}

def scoring(obs='obs1'):
 return {"schema":"mumei-audit-consumer-pilot.weekly-observation-scoring/v0","observation_id":obs,"lane_results":[{"lane":"execution-chain","classification":"not_established","evidence_references":["workflow-run.json"],"rationale":"machinery test"}],"scored_at":"2026-12-07T06:05:00Z","scoring_rubric_version":"v0"}

def fixture(root):
 write(root,"pre-registration.json",pre()); write(root,"scoring.json",scoring()); write(root,"workflow-run.json",RUN)
 write(root,"jobs.json",{"jobs":[]}); write(root,"artifact-inventory.json",{"artifacts":[],"note":"test inventory"}); (root/"workflow.yml").write_bytes(b"name: execution-chain-lane\n"); (root/"logs.zip").write_bytes(b"log bytes")
 lb=(root/"logs.zip").read_bytes(); write(root,"logs-capture.json",{"schema":"mumei-audit-consumer-pilot.weekly-log-capture/v0","run_id":123,"captured_at":"2026-12-07T06:04:00Z","sha256":hashlib.sha256(lb).hexdigest(),"byte_count":len(lb)})
 files=[]
 for name in ["pre-registration.json","scoring.json","workflow-run.json","jobs.json","artifact-inventory.json","workflow.yml","logs.zip","logs-capture.json"]:
  b=(root/name).read_bytes(); files.append({"path":name,"sha256":hashlib.sha256(b).hexdigest(),"byte_count":len(b)})
 man={"schema":"mumei-audit-consumer-pilot.weekly-observation-capture/v0","observation_id":"obs1","captured_at":"2026-12-07T06:06:00Z","files":files}
 write(root,"capture-manifest.json",man)
 return man

def test_valid_structure_verified(tmp_path):
 fixture(tmp_path); r=validate(tmp_path); assert r["outcome"]=="verified",r

def test_missing_scoring_manifest_is_reported(tmp_path):
 fixture(tmp_path); man=json.loads((tmp_path/"capture-manifest.json").read_text()); man["files"]=[x for x in man["files"] if x["path"]!="scoring.json"]; write(tmp_path,"capture-manifest.json",man); assert "manifest missing scoring.json" in validate(tmp_path)["problems"]

def test_missing_workflow_bytes_manifest_is_reported(tmp_path):
 fixture(tmp_path); man=json.loads((tmp_path/"capture-manifest.json").read_text()); man["files"]=[x for x in man["files"] if x["path"]!="workflow.yml"]; write(tmp_path,"capture-manifest.json",man); assert "manifest missing workflow.yml" in validate(tmp_path)["problems"]

def test_unknown_classification_rejected(tmp_path):
 fixture(tmp_path); s=json.loads((tmp_path/"scoring.json").read_text()); s["lane_results"][0]["classification"]="success"; write(tmp_path,"scoring.json",s); assert validate(tmp_path)["outcome"]=="not_established"

def test_exact_keys_rejected(tmp_path):
 fixture(tmp_path); s=json.loads((tmp_path/"scoring.json").read_text()); s["extra"]=1; write(tmp_path,"scoring.json",s); assert any("exact keys" in x for x in validate(tmp_path)["problems"])

def test_digest_mismatch_rejected(tmp_path):
 fixture(tmp_path); (tmp_path/"scoring.json").write_text('{"x":1}\n'); assert validate(tmp_path)["outcome"]=="not_established"

def test_observation_id_mismatch_rejected(tmp_path):
 fixture(tmp_path); s=json.loads((tmp_path/"scoring.json").read_text()); s["observation_id"]="other"; write(tmp_path,"scoring.json",s); assert validate(tmp_path)["outcome"]=="not_established"

def test_repository_provenance_mismatch_rejected(tmp_path):
 fixture(tmp_path); w=json.loads((tmp_path/"workflow-run.json").read_text()); w["repository"]="mumei-lang/other"; write(tmp_path,"workflow-run.json",w); assert "workflow-run repository does not match pre-registration" in validate(tmp_path)["problems"]

def test_workflow_path_provenance_mismatch_rejected(tmp_path):
 fixture(tmp_path); w=json.loads((tmp_path/"workflow-run.json").read_text()); w["path"]=".github/workflows/other.yml"; write(tmp_path,"workflow-run.json",w); assert "workflow-run workflow path does not match pre-registration" in validate(tmp_path)["problems"]

def test_non_schedule_event_rejected(tmp_path):
 fixture(tmp_path); w=json.loads((tmp_path/"workflow-run.json").read_text()); w["event"]="workflow_dispatch"; write(tmp_path,"workflow-run.json",w); assert "workflow-run event is not schedule" in validate(tmp_path)["problems"]

def test_created_outside_window_rejected(tmp_path):
 fixture(tmp_path); w=json.loads((tmp_path/"workflow-run.json").read_text()); w["created_at"]="2026-12-06T05:20:00Z"; write(tmp_path,"workflow-run.json",w); assert "workflow-run created outside pre-registered schedule window" in validate(tmp_path)["problems"]

def test_incomplete_run_rejected(tmp_path):
 fixture(tmp_path); w=json.loads((tmp_path/"workflow-run.json").read_text()); w["status"]="in_progress"; write(tmp_path,"workflow-run.json",w); assert "workflow-run is not completed" in validate(tmp_path)["problems"]

def test_manifest_path_escape_rejected(tmp_path):
 fixture(tmp_path); man=json.loads((tmp_path/"capture-manifest.json").read_text()); man["files"][0]["path"]="../outside"; write(tmp_path,"capture-manifest.json",man); assert validate(tmp_path)["outcome"]=="not_established"

def test_capture_rejects_run_id_mismatch(monkeypatch,tmp_path):
 monkeypatch.setattr(capture,'gh_json',lambda args: dict(RUN,id=999))
 with pytest.raises(ValueError,match='provenance'): capture.capture('mumei-lang/mumei-demo',123,tmp_path)

def test_capture_writes_exact_provenance_and_manifests_workflow_bytes(monkeypatch,tmp_path):
 def fake(args):
  if args[0].endswith('/jobs'): return {'jobs':[{'id':1,'name':'lane','status':'completed','conclusion':'success','started_at':'s','completed_at':'c'}]}
  if args[0].endswith('/artifacts'): return {'artifacts':[]}
  if '/contents/' in args[0]: return {'content':base64.b64encode(b'workflow-bytes\n').decode()}
  return dict(RUN,id=123)
 monkeypatch.setattr(capture,'gh_json',fake)
 capture.capture('mumei-lang/mumei-demo',123,tmp_path); capture.manifest(tmp_path,'obs1')
 w=json.loads((tmp_path/'workflow-run.json').read_text())
 assert w['run_id']==123 and w['workflow_id']==456 and w['repository']=='mumei-lang/mumei-demo'
 man=json.loads((tmp_path/'capture-manifest.json').read_text())
 assert 'workflow.yml' in {x['path'] for x in man['files']}

def test_capture_digest_pins_downloaded_artifact_zip(monkeypatch,tmp_path):
 blob=b'PK fake artifact bytes'
 def fake(args):
  if args[0].endswith('/jobs'): return {'jobs':[]}
  if args[0].endswith('/artifacts'): return {'artifacts':[{'id':99,'name':'execution evidence/x','size_in_bytes':len(blob),'expired':False}]}
  if '/contents/' in args[0]: return {'content':base64.b64encode(b'workflow-bytes\n').decode()}
  return dict(RUN,id=123)
 monkeypatch.setattr(capture,'gh_json',fake); monkeypatch.setattr(capture,'gh_bytes',lambda args: blob)
 capture.capture('mumei-lang/mumei-demo',123,tmp_path); capture.manifest(tmp_path,'obs1')
 inv=json.loads((tmp_path/'artifact-inventory.json').read_text()); entry=inv['artifacts'][0]
 assert entry['sha256']==hashlib.sha256(blob).hexdigest() and entry['byte_count']==len(blob)
 assert entry['path']=='artifacts/99-execution-evidence-x.zip' and (tmp_path/entry['path']).read_bytes()==blob
 man=json.loads((tmp_path/'capture-manifest.json').read_text())
 assert entry['path'] in {x['path'] for x in man['files']}


def test_naive_schedule_window_rejected(tmp_path):
 fixture(tmp_path); p=json.loads((tmp_path/"pre-registration.json").read_text()); p["scheduled_window_start"]="2026-12-07T05:17:00"; write(tmp_path,"pre-registration.json",p); assert "pre-registration scheduled window malformed" in validate(tmp_path)["problems"]

def test_reversed_schedule_window_rejected(tmp_path):
 fixture(tmp_path); p=json.loads((tmp_path/"pre-registration.json").read_text()); p["scheduled_window_end"]="2026-12-07T05:17:00Z"; write(tmp_path,"pre-registration.json",p); assert "pre-registration scheduled window malformed" in validate(tmp_path)["problems"]


def test_non_expired_artifact_without_digest_rejected(tmp_path):
 fixture(tmp_path); write(tmp_path,"artifact-inventory.json",{"artifacts":[{"id":1,"name":"x","size_in_bytes":2,"expired":False}],"note":"test inventory"}); assert "artifacts[0]: non-expired artifact digest fields required" in validate(tmp_path)["problems"]

def test_artifact_inventory_digest_mismatch_rejected(tmp_path):
 fixture(tmp_path); (tmp_path/"artifact.bin").write_bytes(b"xx"); write(tmp_path,"artifact-inventory.json",{"artifacts":[{"id":1,"name":"x","size_in_bytes":2,"expired":False,"path":"artifact.bin","sha256":"0"*64,"byte_count":2}],"note":"test inventory"}); assert validate(tmp_path)["outcome"]=="not_established"

def test_expired_artifact_may_lack_bytes(tmp_path):
 fixture(tmp_path); write(tmp_path,"artifact-inventory.json",{"artifacts":[{"id":1,"name":"x","size_in_bytes":2,"expired":True}],"note":"test inventory"}); assert "non-expired artifact" not in " ".join(validate(tmp_path)["problems"])


def test_missing_logs_manifest_is_reported(tmp_path):
 fixture(tmp_path); man=json.loads((tmp_path/"capture-manifest.json").read_text()); man["files"]=[x for x in man["files"] if x["path"]!="logs.zip"]; write(tmp_path,"capture-manifest.json",man); assert "manifest missing logs.zip" in validate(tmp_path)["problems"]

def test_log_digest_mismatch_rejected(tmp_path):
 fixture(tmp_path); (tmp_path/"logs.zip").write_bytes(b"other"); assert "logs.zip digest or byte count mismatch" in validate(tmp_path)["problems"]

def test_log_run_id_mismatch_rejected(tmp_path):
 fixture(tmp_path); x=json.loads((tmp_path/"logs-capture.json").read_text()); x["run_id"]=999; write(tmp_path,"logs-capture.json",x); assert "logs-capture run_id mismatch" in validate(tmp_path)["problems"]

def test_weekly_capture_preflight_committed():
 from scripts.preflight_weekly_capture import preflight
 r=preflight(Path('.'),tool_lookup=lambda x:True)
 assert r['outcome']=='verified',r['problems']

def test_weekly_capture_preflight_tool_failure():
 from scripts.preflight_weekly_capture import preflight
 r=preflight(Path('.'),tool_lookup=lambda x:None)
 assert r['outcome']=='not_established'

def test_weekly_capture_preflight_digest_failure(tmp_path):
 import json
 from scripts.preflight_weekly_capture import preflight
 d=json.loads(Path('profiles/weekly-capture-preflight/v0.json').read_text());d['pins'][0]['sha256']='0'*64
 p=tmp_path/'p.json';p.write_text(json.dumps(d))
 assert preflight(Path('.'),p,lambda x:True)['outcome']=='not_established'

def v1_repo_fixture(tmp_path):
 repo=tmp_path/'repo'; root=repo/'evidence/weekly-lane-observations/test-first'; root.mkdir(parents=True); (repo/'scripts').mkdir()
 for name in ['capture_weekly_lane_observation.py','validate_weekly_lane_observation.py']:
  (repo/'scripts'/name).write_bytes((Path('scripts')/name).read_bytes())
 fixture(root)
 p=pre()
 p['schema']='mumei-audit-consumer-pilot.weekly-observation-pre-registration/v1'
 p.update({'run_id':123,'capture_root':'evidence/weekly-lane-observations/test-first','capture_script_sha256':hashlib.sha256((repo/'scripts/capture_weekly_lane_observation.py').read_bytes()).hexdigest(),'validation_script_sha256':hashlib.sha256((repo/'scripts/validate_weekly_lane_observation.py').read_bytes()).hexdigest()})
 write(root,'pre-registration.json',p)
 man=json.loads((root/'capture-manifest.json').read_text()); b=(root/'pre-registration.json').read_bytes(); man['files']=[x for x in man['files'] if x['path']!='pre-registration.json']+[{'path':'pre-registration.json','sha256':hashlib.sha256(b).hexdigest(),'byte_count':len(b)}]; write(root,'capture-manifest.json',man)
 return repo,root

def test_v1_preregistration_valid_with_repo_binding(tmp_path):
 repo,root=v1_repo_fixture(tmp_path); r=validate(root,repo); assert r['outcome']=='verified',r

def test_v1_requires_repo_binding(tmp_path):
 repo,root=v1_repo_fixture(tmp_path); assert 'v1 pre-registration requires repository root binding' in validate(root)['problems']

def test_v1_run_id_mismatch_rejected(tmp_path):
 repo,root=v1_repo_fixture(tmp_path); p=json.loads((root/'pre-registration.json').read_text()); p['run_id']=999; write(root,'pre-registration.json',p); assert 'workflow-run run_id does not match pre-registration' in validate(root,repo)['problems']

def test_v1_capture_root_mismatch_rejected(tmp_path):
 repo,root=v1_repo_fixture(tmp_path); p=json.loads((root/'pre-registration.json').read_text()); p['capture_root']='evidence/other'; write(root,'pre-registration.json',p); assert 'pre-registration capture_root does not match capture directory' in validate(root,repo)['problems']

def test_v1_script_digest_mismatch_rejected(tmp_path):
 repo,root=v1_repo_fixture(tmp_path); p=json.loads((root/'pre-registration.json').read_text()); p['validation_script_sha256']='0'*64; write(root,'pre-registration.json',p); assert 'validation script digest mismatch' in validate(root,repo)['problems']

def test_v1_exact_keys_rejected(tmp_path):
 repo,root=v1_repo_fixture(tmp_path); p=json.loads((root/'pre-registration.json').read_text()); p['extra']=1; write(root,'pre-registration.json',p); assert any('pre-registration: exact keys violation' in x for x in validate(root,repo)['problems'])

def remove_scoring(root):
 (root/'scoring.json').unlink()
 man=json.loads((root/'capture-manifest.json').read_text());man['files']=[x for x in man['files'] if x['path']!='scoring.json'];write(root,'capture-manifest.json',man)

def test_pre_scoring_capture_validates_without_scoring(tmp_path):
 fixture(tmp_path);remove_scoring(tmp_path);r=validate(tmp_path,pre_scoring=True);assert r['outcome']=='verified',r;assert r['inventory']['pre_scoring'] is True

def test_missing_scoring_still_fails_final_validation(tmp_path):
 fixture(tmp_path);remove_scoring(tmp_path);r=validate(tmp_path);assert r['outcome']=='not_established';assert 'scoring: unreadable json' in r['problems'] or 'manifest missing scoring.json' in r['problems']

def test_pre_scoring_still_rejects_digest_mismatch(tmp_path):
 fixture(tmp_path);remove_scoring(tmp_path);(tmp_path/'logs.zip').write_bytes(b'other');assert validate(tmp_path,pre_scoring=True)['outcome']=='not_established'

def refresh_manifest_file(root,name):
 man=json.loads((root/'capture-manifest.json').read_text());b=(root/name).read_bytes()
 for x in man['files']:
  if x['path']==name:x['sha256']=hashlib.sha256(b).hexdigest();x['byte_count']=len(b)
 write(root,'capture-manifest.json',man)

def test_null_scoring_fails_final_validation_even_when_manifested(tmp_path):
 fixture(tmp_path);(tmp_path/'scoring.json').write_text('null\n');refresh_manifest_file(tmp_path,'scoring.json');r=validate(tmp_path);assert r['outcome']=='not_established';assert 'scoring: object required' in r['problems']
def test_pre_scoring_pre_registration_manifest_id_mismatch_rejected(tmp_path):
 fixture(tmp_path);remove_scoring(tmp_path);man=json.loads((tmp_path/'capture-manifest.json').read_text());man['observation_id']='other';write(tmp_path,'capture-manifest.json',man);r=validate(tmp_path,pre_scoring=True);assert 'pre-registration/manifest observation id mismatch' in r['problems']

def test_first_observation_evidence_lane_registered():
 workflow=Path('.github/workflows/consumer-semantics.yml').read_text();assert 'evidence/weekly-lane-observations/**' in workflow and 'tests/test_weekly_lane_observation.py' in workflow and 'scripts/validate_weekly_lane_observation.py' in workflow
