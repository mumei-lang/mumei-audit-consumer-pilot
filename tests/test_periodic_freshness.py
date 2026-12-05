import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_periodic_freshness as v

def artifact(tmp_path,status='success',exit_code=0):
 root=tmp_path/'artifact';root.mkdir()
 (root/'x.stdout.json').write_text('{"status":"success"}\n');(root/'x.stderr.log').write_text('')
 idx={'entries':[{'id':'payment_ledger.split_cents','mm':'mumei/payment/split_cents.mm','exit_code':exit_code,'status':status,'stdout':'periodic-verification/x.stdout.json','stderr':'periodic-verification/x.stderr.log'}]}
 (root/'index.json').write_text(json.dumps(idx));return root
def meta(created='2026-12-05T15:00:00Z',conclusion='success'):
 return {'databaseId':1,'status':'completed','conclusion':conclusion,'createdAt':created,'updatedAt':created,'url':'https://example.invalid/run'}

def test_fresh_success_verified(tmp_path):
 r,c=v.validate(meta(),artifact(tmp_path),'2026-12-05T14:59:00Z');assert c==0 and r['outcome']=='verified'
def test_stale_run_rejected(tmp_path):
 r,c=v.validate(meta('2026-12-05T14:00:00Z'),artifact(tmp_path),'2026-12-05T14:59:00Z');assert c==1 and any('stale' in x for x in r['problems'])
def test_failed_run_rejected(tmp_path):
 r,c=v.validate(meta(conclusion='failure'),artifact(tmp_path),'2026-12-05T14:59:00Z');assert c==1
def test_failed_verify_rejected(tmp_path):
 r,c=v.validate(meta(),artifact(tmp_path,status='failed',exit_code=1),'2026-12-05T14:59:00Z');assert c==1
def test_missing_bytes_rejected(tmp_path):
 root=artifact(tmp_path);(root/'x.stdout.json').unlink();r,c=v.validate(meta(),root,'2026-12-05T14:59:00Z');assert c==1 and any('bytes absent' in x for x in r['problems'])
def test_malformed_start_rejected(tmp_path):
 r,c=v.validate(meta(),artifact(tmp_path),'not-a-time');assert c==1
def test_workflow_has_nonce_fallback_path():
 s=Path('.github/workflows/mumei-post-adoption-periodic.yml').read_text();assert '.mumei/periodic-freshness-trigger.json' in s
def test_trigger_file_schema_present():
 d=json.loads(Path('.mumei/periodic-freshness-trigger.json').read_text());assert d['schema']=='mumei-audit-consumer-pilot.periodic-freshness-trigger/v0'
def test_capture_pinning():
 assert v.pin_artifacts(Path('tests/fixtures/round6-five-run-sidecar/executor'))[0]['byte_count']>0
