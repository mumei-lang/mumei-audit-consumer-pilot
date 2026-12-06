import json
from pathlib import Path
from scripts.validate_round6_byte_copy_backfill import validate
R=Path(__file__).resolve().parents[1];M=R/'evidence/semantic-copy-round6-byte-copy-backfill/v0.json'
def test_committed():
 x=validate(R,M);assert x['outcome']=='verified',x;assert x['inventory']=={'measured_rows':31,'byte_copy_count':1,'rate':1/31}
def var(tmp_path,fn):
 d=json.loads(M.read_text());fn(d);p=tmp_path/'m.json';p.write_text(json.dumps(d));return validate(R,p)
def test_exact_keys(tmp_path):assert var(tmp_path,lambda d:d.update(extra=1))['outcome']=='not_established'
def test_copy_flag_mutation(tmp_path):assert var(tmp_path,lambda d:d['rows'][0].update(byte_copy=not d['rows'][0]['byte_copy']))['outcome']=='not_established'
def test_count_mutation(tmp_path):assert var(tmp_path,lambda d:d['aggregate'].update(byte_copy_count=0))['outcome']=='not_established'
def test_boundary(tmp_path):assert var(tmp_path,lambda d:d.update(boundary='x'))['outcome']=='not_established'
