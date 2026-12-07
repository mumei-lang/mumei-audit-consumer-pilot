import hashlib,json
from pathlib import Path
from scripts.validate_weekly_manual_deviation import validate

def write(root,name,obj):p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj)+'\n');return p
def wf():return {"repository":"mumei-lang/mumei-demo","run_id":123,"workflow_id":456,"run_number":7,"run_attempt":1,"name":"execution-chain-lane","path":".github/workflows/execution-chain-lane.yml","head_sha":"a"*40,"event":"workflow_dispatch","status":"completed","conclusion":"success","created_at":"2026-12-07T13:50:00Z","updated_at":"2026-12-07T13:58:00Z","html_url":"https://github.com/mumei-lang/mumei-demo/actions/runs/123"}
def fixture(tmp_path):
 repo=tmp_path/'repo';root=repo/'evidence/weekly-lane-deviations/test-manual';root.mkdir(parents=True);(repo/'scripts').mkdir()
 for name in ['capture_weekly_lane_observation.py','validate_weekly_manual_deviation.py']:(repo/'scripts'/name).write_bytes((Path('scripts')/name).read_bytes())
 rec={"schema":"mumei-audit-consumer-pilot.weekly-lane-manual-deviation/v0","deviation_id":"test-manual","run_id":123,"target_repository":"mumei-lang/mumei-demo","workflow_path":".github/workflows/execution-chain-lane.yml","created_at":"2026-12-07T13:59:00Z","capture_root":"evidence/weekly-lane-deviations/test-manual","capture_script_sha256":hashlib.sha256((repo/'scripts/capture_weekly_lane_observation.py').read_bytes()).hexdigest(),"validation_script_sha256":hashlib.sha256((repo/'scripts/validate_weekly_manual_deviation.py').read_bytes()).hexdigest(),"deviation_reason":"maintainer-directed manual deviation after schedule nonappearance","weekly_observation_boundary":"manual workflow_dispatch evidence does not count as the schedule observation","actor":"automation"}
 write(root,'deviation-record.json',rec);write(root,'workflow-run.json',wf());write(root,'jobs.json',{'jobs':[{'id':1,'name':'lane','status':'completed','conclusion':'success','started_at':'s','completed_at':'c'}]})
 artifact=root/'artifacts/1-art.zip';artifact.parent.mkdir(exist_ok=True);artifact.write_bytes(b'artifact')
 ab=artifact.read_bytes();inv={'schema':'mumei-audit-consumer-pilot.weekly-artifact-zip-inventory/v0','artifact_path':'artifacts/1-art.zip','classification':'structural_inventory_only','valid':True,'problems':[],'entries':[]}
 write(root,'artifact-inventories/1-art.json',inv)
 write(root,'artifact-inventory.json',{'artifacts':[{'id':1,'name':'art','size_in_bytes':len(ab),'expired':False,'path':'artifacts/1-art.zip','sha256':hashlib.sha256(ab).hexdigest(),'byte_count':len(ab),'inventory_path':'artifact-inventories/1-art.json'}],'note':'test'});(root/'workflow.yml').write_bytes(b'workflow');(root/'logs.zip').write_bytes(b'logs')
 lb=(root/'logs.zip').read_bytes();write(root,'logs-capture.json',{'schema':'mumei-audit-consumer-pilot.weekly-log-capture/v0','run_id':123,'captured_at':'2026-12-07T13:59:00Z','sha256':hashlib.sha256(lb).hexdigest(),'byte_count':len(lb)})
 files=[]
 for name in ['deviation-record.json','workflow-run.json','jobs.json','artifact-inventory.json','artifacts/1-art.zip','artifact-inventories/1-art.json','workflow.yml','logs.zip','logs-capture.json']:
  b=(root/name).read_bytes();files.append({'path':name,'sha256':hashlib.sha256(b).hexdigest(),'byte_count':len(b)})
 write(root,'capture-manifest.json',{'schema':'mumei-audit-consumer-pilot.weekly-observation-capture/v0','observation_id':'test-manual','captured_at':'2026-12-07T13:59:00Z','files':files})
 return repo,root

def mutate(root,name,fn,manifest_refresh=True):
 p=root/name;x=json.loads(p.read_text());fn(x);write(root,name,x)
 if manifest_refresh:
  man=json.loads((root/'capture-manifest.json').read_text());b=(root/name).read_bytes()
  for f in man['files']:
   if f['path']==name:f['sha256']=hashlib.sha256(b).hexdigest();f['byte_count']=len(b)
  write(root,'capture-manifest.json',man)

def test_valid_fixture_verified(tmp_path):repo,root=fixture(tmp_path);r=validate(root,repo);assert r['outcome']=='verified',r
def test_schedule_event_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'workflow-run.json',lambda x:x.update(event='schedule'));assert 'deviation workflow-run event is not workflow_dispatch' in validate(root,repo)['problems']
def test_incomplete_run_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'workflow-run.json',lambda x:x.update(status='in_progress'));assert 'deviation workflow-run is not completed' in validate(root,repo)['problems']
def test_run_id_mismatch_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'workflow-run.json',lambda x:x.update(run_id=999));assert 'deviation run_id mismatch' in validate(root,repo)['problems']
def test_repository_mismatch_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'workflow-run.json',lambda x:x.update(repository='mumei-lang/other'));assert 'deviation repository mismatch' in validate(root,repo)['problems']
def test_validation_digest_mismatch_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'deviation-record.json',lambda x:x.update(validation_script_sha256='0'*64));assert 'validation script digest mismatch' in validate(root,repo)['problems']
def test_capture_root_mismatch_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'deviation-record.json',lambda x:x.update(capture_root='evidence/other'));assert 'deviation capture_root does not match capture directory' in validate(root,repo)['problems']
def test_missing_boundary_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'deviation-record.json',lambda x:x.update(weekly_observation_boundary='manual evidence'));assert 'weekly schedule boundary absent' in validate(root,repo)['problems']
def test_log_digest_mismatch_rejected(tmp_path):repo,root=fixture(tmp_path);(root/'logs.zip').write_bytes(b'other');assert 'logs.zip digest or byte count mismatch' in validate(root,repo)['problems']
def test_manifest_missing_required_rejected(tmp_path):repo,root=fixture(tmp_path);man=json.loads((root/'capture-manifest.json').read_text());man['files']=[x for x in man['files'] if x['path']!='workflow.yml'];write(root,'capture-manifest.json',man);assert 'manifest missing workflow.yml' in validate(root,repo)['problems']
def test_manifest_file_digest_mismatch_rejected(tmp_path):repo,root=fixture(tmp_path);(root/'jobs.json').write_text('{}\n');assert validate(root,repo)['outcome']=='not_established'
def test_manifest_id_mismatch_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'capture-manifest.json',lambda x:x.update(observation_id='other'),False);assert 'deviation/manifest id mismatch' in validate(root,repo)['problems']
def test_exact_keys_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'deviation-record.json',lambda x:x.update(extra=1));assert any('deviation-record: exact keys violation' in x for x in validate(root,repo)['problems'])
def test_jobs_not_completed_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'jobs.json',lambda x:x['jobs'][0].update(status='in_progress'));assert 'jobs[0] is not completed' in validate(root,repo)['problems']
def test_empty_jobs_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'jobs.json',lambda x:x.update(jobs=[]));assert 'jobs empty' in validate(root,repo)['problems']
def test_artifact_zip_absent_from_manifest_rejected(tmp_path):repo,root=fixture(tmp_path);man=json.loads((root/'capture-manifest.json').read_text());man['files']=[x for x in man['files'] if x['path']!='artifacts/1-art.zip'];write(root,'capture-manifest.json',man);assert 'manifest missing artifacts/1-art.zip' in validate(root,repo)['problems']
def test_zip_inventory_absent_from_manifest_rejected(tmp_path):repo,root=fixture(tmp_path);man=json.loads((root/'capture-manifest.json').read_text());man['files']=[x for x in man['files'] if x['path']!='artifact-inventories/1-art.json'];write(root,'capture-manifest.json',man);assert 'manifest missing artifact-inventories/1-art.json' in validate(root,repo)['problems']
def test_artifact_path_backslash_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'artifact-inventory.json',lambda x:x['artifacts'][0].update(path='artifacts\\1-art.zip'));assert 'artifacts[0]: unsafe artifact path' in validate(root,repo)['problems']
def test_inventory_path_backslash_rejected(tmp_path):repo,root=fixture(tmp_path);mutate(root,'artifact-inventory.json',lambda x:x['artifacts'][0].update(inventory_path='artifact-inventories\\1-art.json'));assert 'artifacts[0]: unsafe inventory path' in validate(root,repo)['problems']
def test_manifest_path_backslash_normalized(tmp_path):
 repo,root=fixture(tmp_path);man=json.loads((root/'capture-manifest.json').read_text())
 for x in man['files']:
  if x['path']=='artifacts/1-art.zip':x['path']='artifacts\\1-art.zip'
 write(root,'capture-manifest.json',man);assert validate(root,repo)['outcome']=='verified'
