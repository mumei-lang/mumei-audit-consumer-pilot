#!/usr/bin/env python3
import argparse,json,re,sys
from pathlib import Path
try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.validator-mutation-matrix/v0';KEYS={'schema','entries','summary','boundary'};E={'stage','validator_surface','mutation_test_file','mutation_test_count','coverage_state','notes'};SUM={'stages_total','covered','not_applicable','uncovered','matrix_state'}
def validate(repo,p):
 pr=[]
 try:d=json.loads(p.read_text())
 except Exception:return {'outcome':'not_established','problems':['matrix unreadable']}
 if set(d)!=KEYS:pr.append('exact keys violation')
 if d.get('schema')!=S:pr.append('schema mismatch')
 rows=d.get('entries',[])
 if not isinstance(rows,list) or len(rows)!=6:pr.append('exactly six stage rows required');rows=[]
 if [x.get('stage') for x in rows if isinstance(x,dict)]!=['stage0','stage1','stage2','stage3','stage4','stage5']:pr.append('stage order/coverage mismatch')
 for i,x in enumerate(rows):
  if not isinstance(x,dict) or set(x)!=E:pr.append(f'entries[{i}] exact keys violation');continue
  state=x['coverage_state']
  if x['stage']=='stage4':
   if state!='not_applicable_no_stage4_validator' or x['validator_surface'] is not None or x['mutation_test_file'] is not None or x['mutation_test_count']!=0:pr.append('stage4 must remain structural not_applicable')
   continue
  if state!='covered':pr.append(f'{x["stage"]}: expected covered')
  closed={}
  for f in ('validator_surface','mutation_test_file'):
   rel=x[f]
   rp=ec.pin_read_problems(repo,rel) if isinstance(rel,str) else [f'{f} is not a string path']
   if rp:pr.extend(f'{x["stage"]}: {m}' for m in rp);closed[f]=False
   else:closed[f]=True
  for f in ('validator_surface','mutation_test_file'):
   rel=x[f]
   if closed.get(f) and (not isinstance(rel,str) or Path(rel).is_absolute() or '..' in Path(rel).parts or not (repo/rel).is_file()):pr.append(f'{x["stage"]}: missing/unsafe {f}')
  test=(repo/x['mutation_test_file']).read_text() if closed.get('mutation_test_file') and isinstance(x['mutation_test_file'],str) and (repo/x['mutation_test_file']).is_file() else ''
  pats={
   'stage0':r'stage0.*fail|bundle_intermediate_loss|sidecar_manifest_shape|file_pin_positive_and_negative',
   'stage1':r'classification_mutation|aggregation_rows_mutation|baseline_label_mutation',
   'stage2':r'witness_value_mutation|port_byte_mutation|vacuity_control_digest_mutation',
   'stage3':r'classification_mutation_breaks|manifest_access_log_mutation|plan_digest_mutation',
   'stage5':r'distribution_count_mutation|report_copy_digest_mutation|missing_source_pin_fails'}[x['stage']]
  if not re.search(pats,test):pr.append(f'{x["stage"]}: expected mutation tests not found')
  counted=len(re.findall(r'^def test_\w*(mutation|fails|rejects)\w*\(',test,re.M))
  if x['mutation_test_count']>counted:pr.append(f'{x["stage"]}: mutation count exceeds executable mutation-like tests')
 s=d.get('summary',{})
 if set(s)!=SUM:pr.append('summary exact keys violation')
 elif s!={'stages_total':6,'covered':5,'not_applicable':1,'uncovered':0,'matrix_state':'complete_for_existing_validator_surfaces'}:pr.append('summary mismatch')
 if 'never correctness' not in d.get('boundary','') or 'mutation coverage inventory only' not in d.get('boundary',''):pr.append('boundary insufficient')
 return {'schema':'mumei-audit-consumer-pilot.validator-mutation-matrix-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'boundary':'mutation coverage inventory only; never correctness, detection completeness, approval, or outcome-quality evidence'}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('matrix',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.matrix),sort_keys=True))
if __name__=='__main__':main()
