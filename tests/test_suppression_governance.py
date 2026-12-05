import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_suppression_governance as v

FP='a'*64
def write(tmp_path,entries=None,fps=None):
 g=tmp_path/'g.json';b=tmp_path/'b.json'
 entries=[{'fingerprint':FP,'decision':'suppress','decided_by':'reviewer','decided_at':'2026-12-05T00:00:00Z','rationale':'reviewed','reversal_procedure':'reverse on drift','evidence_reference':'review.json'}] if entries is None else entries
 g.write_text(json.dumps({'schema':v.SCHEMA,'entries':entries,'boundary':v.BOUNDARY}));b.write_text(json.dumps({'version':'mumei.audit-baseline/v1','fingerprints':[FP] if fps is None else fps}));return g,b
def test_positive(tmp_path):
 g,b=write(tmp_path);r,c=v.validate(g,b);assert c==0 and r['outcome']=='verified'
def test_missing_governance_rejected(tmp_path):
 g,b=write(tmp_path,entries=[]);r,c=v.validate(g,b);assert c==1 and any('missing=' in x for x in r['problems'])
def test_extra_governance_rejected(tmp_path):
 g,b=write(tmp_path,fps=[]);r,c=v.validate(g,b);assert c==1 and any('extra=' in x for x in r['problems'])
def test_duplicate_rejected(tmp_path):
 es=[];g,b=write(tmp_path);e=json.loads(g.read_text())['entries'][0];es=[e,e];g,b=write(tmp_path,es);r,c=v.validate(g,b);assert c==1 and any('duplicate' in x for x in r['problems'])
def test_bad_decision_rejected(tmp_path):
 g,b=write(tmp_path);x=json.loads(g.read_text());x['entries'][0]['decision']='approved';g.write_text(json.dumps(x));r,c=v.validate(g,b);assert c==1 and any('decision unknown' in z for z in r['problems'])
def test_reverse_entry_does_not_count_as_active_suppression_governance(tmp_path):
 g,b=write(tmp_path);x=json.loads(g.read_text());x['entries'][0]['decision']='reverse-suppression';g.write_text(json.dumps(x));r,c=v.validate(g,b);assert c==1 and any('missing=' in z for z in r['problems'])
def test_template_matches_schema_shape():
 x=json.loads((Path(__file__).resolve().parents[1]/'templates/suppression-governance.template.json').read_text());assert x['schema']==v.SCHEMA and x['boundary']==v.BOUNDARY
