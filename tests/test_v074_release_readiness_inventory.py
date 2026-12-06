import json
from pathlib import Path
from scripts.validate_v074_release_readiness_inventory import validate
R=Path(__file__).resolve().parents[1];M=R/'metrics/v074-release-readiness-inventory/v0.json'
def test_committed():assert validate(R,M)['outcome']=='verified',validate(R,M)
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'x.json';p.write_text(json.dumps(d));return validate(R,p)
def test_state_mutation(tmp_path):assert var(tmp_path,lambda d:d['entries'][3].update(state='established'))['outcome']=='not_established'
def test_missing_reference(tmp_path):assert var(tmp_path,lambda d:d['entries'][0].update(evidence_references=['missing']))['outcome']=='not_established'
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(extra=1))['outcome']=='not_established'
