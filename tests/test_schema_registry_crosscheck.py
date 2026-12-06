import json
from pathlib import Path
from scripts.validate_schema_registry_crosscheck import validate
ROOT=Path(__file__).resolve().parents[1];PROFILE=ROOT/'profiles/schema-registry-crosscheck/v0.json'
def result():return validate(ROOT,PROFILE)
def test_committed_crosscheck_machine_validation_verified():
 r=result();assert r['outcome']=='verified',r['problems']
def test_current_integration_gaps_honestly_enumerated():
 r=result();assert r['integration_state']=='not_established'
 gaps={x['schema_literal'] for x in r['entries'] if x['classification']=='integration_gap'}
 assert gaps=={'mumei-demo.easter3-evidence-pack/v0','mumei-demo.iteration2-replay-sidecar/v0','mumei-demo.payment-ledger-evidence-pack/v0'}
 assert r['inventory']['integration_gaps']==3
def test_negative_test_literals_are_not_integration_gaps():
 r=result();test_only={x['schema_literal'] for x in r['entries'] if x['classification']=='test_surface_only_not_integration_gap'}
 assert 'mumei-demo.invented-iteration1/v999' in test_only
 assert 'mumei-demo.iteration2-candidate/v2' in test_only
 assert 'mumei-demo.other-pack/v0' in test_only
def test_registered_literal_classified():
 r=result();entry=next(x for x in r['entries'] if x['schema_literal']=='mumei-demo.iteration2-measurement-report/v1')
 assert entry['classification']=='registered'
def variant(tmp_path,fn):
 d=json.loads(PROFILE.read_text());fn(d);p=tmp_path/'p.json';p.write_text(json.dumps(d));return validate(ROOT,p)
def test_profile_exact_keys(tmp_path):
 assert variant(tmp_path,lambda d:d.update(extra=1))['outcome']=='not_established'
def test_registry_digest_mutation_fails(tmp_path):
 assert variant(tmp_path,lambda d:d.update(vendored_registry_sha256='0'*64))['outcome']=='not_established'
def test_scan_root_narrowing_preserves_script_gaps(tmp_path):
 r=variant(tmp_path,lambda d:d.update(scan_roots=['scripts']))
 assert r['outcome']=='verified'
 assert {x['schema_literal'] for x in r['entries'] if x['classification']=='integration_gap'}=={'mumei-demo.easter3-evidence-pack/v0','mumei-demo.iteration2-replay-sidecar/v0','mumei-demo.payment-ledger-evidence-pack/v0'}
def test_boundary_present():assert 'never schema correctness' in result()['boundary']
