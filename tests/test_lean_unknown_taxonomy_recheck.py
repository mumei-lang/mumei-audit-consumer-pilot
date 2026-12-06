import json,shutil
from pathlib import Path
import scripts.validate_lean_unknown_taxonomy_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def build(tmp_path,mutate=None):
 w=tmp_path/'repo';shutil.copytree(ROOT/'evidence/lean-unknown-taxonomy-recheck',w/'evidence/lean-unknown-taxonomy-recheck');shutil.copytree(ROOT/'evidence/lean-phase4-scan-recheck',w/'evidence/lean-phase4-scan-recheck');x=json.loads((ROOT/'metrics/lean-unknown-taxonomy-recheck/v0.json').read_text())
 if mutate:mutate(x)
 o=w/'metrics/lean-unknown-taxonomy-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x,sort_keys=True));return w,o/'v0.json'
def test_valid():assert v.validate(ROOT,ROOT/'metrics/lean-unknown-taxonomy-recheck/v0.json')['outcome']=='verified'
def test_boundary():assert v.validate(ROOT,ROOT/'metrics/lean-unknown-taxonomy-recheck/v0.json')['inventory']['live_replay_claims']=='producer_declared_not_byte_established'
def test_mutation(tmp_path):
 def m(x):x['checks']['cert_input_digest']=False
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_bool_type_mutation(tmp_path):
 def m(x):x['checks']['doc_digest']=1
 w,a=build(tmp_path,m);assert v.validate(w,a)['problems']
def test_doc_mutation(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lean-unknown-taxonomy-recheck/2026-12-06-std-unknown-3-atoms-taxonomy.md';p.write_bytes(p.read_bytes()+b'x');assert v.validate(w,a)['problems']
def test_missing_scan(tmp_path):
 w,a=build(tmp_path);(w/'evidence/lean-phase4-scan-recheck/phase4-std-scan.tar.gz').unlink();assert v.validate(w,a)['problems']
def test_duplicate_pinlist_rejected(tmp_path):
 w,a=build(tmp_path);p=w/'evidence/lean-unknown-taxonomy-recheck/CONSUMER_PINLIST.sha256';first=p.read_text().splitlines()[0];p.write_text(first+'\n'+p.read_text());assert v.validate(w,a)['problems']
def test_duplicate_key_rejected(tmp_path):
 w,a=build(tmp_path);(w/'metrics/lean-unknown-taxonomy-recheck/v0.json').write_text('{"a":1,"a":2}');assert v.validate(w,a)['problems']
def test_binary_evidence_rule():assert 'evidence/** binary' in (ROOT/'.gitattributes').read_text().splitlines()
