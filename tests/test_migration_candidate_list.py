import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import migration_candidate_list as m


def src(tmp_path,cands=None,summary=True):
 c=cands if cands is not None else [{'function_name':'split_cents','execution_state':'blocked','generated_mm':{'sha256':'1'*64}}]
 d={'schema':'mumei.migration-execution/v1','candidates':c,'summary':{'candidate_count':len(c),'blocked':sum(x['execution_state']=='blocked' for x in c),'ready_for_human_review':sum(x['execution_state']=='ready_for_human_review' for x in c),'operational_error':sum(x['execution_state']=='operational_error' for x in c)}}
 p=tmp_path/'migration_execution.json';p.write_text(json.dumps(d));return p
def review(tmp_path,cand='payment_ledger.split_cents'):
 p=tmp_path/'review.json';p.write_text(json.dumps({'candidate_dispositions':[{'candidate':cand,'disposition':'adopt-with-edits','rationale':'reviewed'}]}));return p
def build(tmp_path):
 p=src(tmp_path);o=tmp_path/'list.json';r=m.build(p,o,'payment_ledger.');assert r['status']=='completed';return o
def test_build_counts_and_digests(tmp_path):
 o=build(tmp_path);x=json.loads(o.read_text());assert x['candidate_count']==1 and x['counts']['blocked']==1 and len(x['candidates'][0]['candidate_digest'])==64
def test_positive_crosscheck(tmp_path):
 o=build(tmp_path);r,c=m.validate(o,review(tmp_path));assert c==0 and r['outcome']=='verified'
def test_missing_disposition_rejected(tmp_path):
 o=build(tmp_path);p=tmp_path/'review.json';p.write_text(json.dumps({'candidate_dispositions':[]}));r,c=m.validate(o,p);assert c==1 and any('missing=' in z for z in r['problems'])
def test_extra_disposition_rejected(tmp_path):
 o=build(tmp_path);p=tmp_path/'review.json';p.write_text(json.dumps({'candidate_dispositions':[{'candidate':'payment_ledger.split_cents','disposition':'defer','rationale':'x'},{'candidate':'extra','disposition':'reject','rationale':'x'}]}));r,c=m.validate(o,p);assert c==1 and any('extra=' in z for z in r['problems'])
def test_digest_mutation_rejected(tmp_path):
 o=build(tmp_path);x=json.loads(o.read_text());x['candidates'][0]['candidate_digest']='0'*64;o.write_text(json.dumps(x));r,c=m.validate(o,review(tmp_path));assert c==1 and any('candidate_digest mismatch' in z for z in r['problems'])
def test_count_mutation_rejected(tmp_path):
 o=build(tmp_path);x=json.loads(o.read_text());x['counts']['blocked']=0;o.write_text(json.dumps(x));r,c=m.validate(o,review(tmp_path));assert c==1 and 'counts do not recompute' in r['problems']
def test_duplicate_candidate_build_fails(tmp_path):
 c=[{'function_name':'x','execution_state':'blocked'},{'function_name':'x','execution_state':'blocked'}];p=src(tmp_path,c);o=tmp_path/'list.json';r=m.build(p,o);assert r['status']=='invalid' and 'duplicate candidate_id' in r['problems']
def test_bad_disposition_vocabulary_rejected(tmp_path):
 o=build(tmp_path);p=tmp_path/'review.json';p.write_text(json.dumps({'candidate_dispositions':[{'candidate':'payment_ledger.split_cents','disposition':'approved','rationale':'x'}]}));r,c=m.validate(o,p);assert c==1 and 'malformed disposition row' in r['problems']


def test_legacy_v0_schema_accepted(tmp_path):
 p=src(tmp_path);x=json.loads(p.read_text());x['schema']='mumei-agent.migration-execution/v0';p.write_text(json.dumps(x));o=tmp_path/'list.json';r=m.build(p,o);assert r['status']=='completed'

def test_unknown_schema_rejected(tmp_path):
 p=src(tmp_path);x=json.loads(p.read_text());x['schema']='unknown';p.write_text(json.dumps(x));o=tmp_path/'list.json';r=m.build(p,o);assert r['status']=='invalid' and 'migration execution schema mismatch' in r['problems']
