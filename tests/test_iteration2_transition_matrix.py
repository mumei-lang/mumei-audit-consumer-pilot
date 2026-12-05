import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import build_iteration2_transition_matrix as m


def write_json(path,obj):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,sort_keys=True))

def cand(path,ensures):
 write_json(path,{'ensures':ensures})
 return {'reference':'artifact://'+str(path.relative_to(path.parents[1])),'sha256':m.sha(path.read_bytes())}

def make_round(root,rows,refused=(),extra_plan=()):
 write_json(root/'plan.json',{'cohorts':{'training':{'keys':[{'id':k.split('/run')[0],'run':int(k.split('/run')[1])} for k in sorted(set(rows)|set(refused)|set(extra_plan))]}}})
 cases=[]
 for k,row in rows.items():
  cases.append({'id':k.split('/run')[0],'run':int(k.split('/run')[1]),'ensures':row['baseline']})
 write_json(root/'inputs/benchmark.json',{'cases':cases})
 out=[]
 for k,row in sorted(rows.items()):
  rel=Path('candidates')/k.split('/run')[0]/('run'+k.split('/run')[1]+'.json')
  p=root/rel;write_json(p,{'ensures':row['candidate']})
  out.append({'cohort_key':{'id':k.split('/run')[0],'run':int(k.split('/run')[1])},'classification':row['classification'],'candidate_artifact':{'reference':'artifact://'+str(rel),'sha256':m.sha(p.read_bytes())},'post_replacement_buggy_outcome':'refuted','post_replacement_fixed_outcome':'proven'})
 write_json(root/'report.training.json',{'cohort':'training','rows':out})
 if refused:
  write_json(root/'candidates/refusals.json',{'entries':[{'cohort_key':{'id':k.split('/run')[0],'run':int(k.split('/run')[1])}} for k in sorted(refused)]})
 elif (root/'candidates/refusals.json').exists() is False:
  pass


def test_copy_shape_byte_normalized_exemplar_and_other():
 assert m.copy_shape('x == 1','x == 1','x == 2')=='baseline-copy-byte-identical'
 assert m.copy_shape('x==1','x == 1','x == 2')=='baseline-copy-normalized'
 assert m.copy_shape('nwritten == srclen','x == 1','x == 2')=='exemplar-copy-shaped'
 assert m.copy_shape('nwritten == srclen','x == 1','nwritten == srclen')=='other'
 assert m.copy_shape('srclen <= bufsize implies result == srclen','x == 1','x == 2')=='exemplar-copy-shaped'


def test_unresolved_without_reference_input():
 assert m.copy_shape('nwritten == srclen','x == 1',None)=='other-or-exemplar-unresolved'
 assert m.copy_shape('y == 1','x == 1',None)=='other-or-exemplar-unresolved'


def test_two_round_matrix_transitions_and_states(tmp_path):
 r1=tmp_path/'r1';r2=tmp_path/'r2'
 make_round(r1,{'A/run1':{'candidate':'x == 1','baseline':'x == 1','classification':'correct_behavior_retained'},'B/run1':{'candidate':'y == 1','baseline':'y == 1','classification':'not_established'}})
 make_round(r2,{'A/run1':{'candidate':'x==1','baseline':'x == 1','classification':'correct_behavior_retained'},'C/run1':{'candidate':'z == 1','baseline':'q == 1','classification':'false_acceptance_resolution'}},refused={'B/run1'})
 doc=m.build([m.read_round(r1,'round1'),m.read_round(r2,'round2')])
 assert doc['rounds'][0]['copy_shape_counts']['baseline-copy-byte-identical']==2
 assert doc['rounds'][1]['copy_shape_counts']['baseline-copy-normalized']==1
 assert doc['rounds'][1]['copy_shape_counts']['other-or-exemplar-unresolved']==1
 tr=doc['transitions'][0]['transitions']
 pairs={x['transition']:x['rows'] for x in tr}
 assert pairs['measured:correct_behavior_retained -> measured:correct_behavior_retained']==1
 assert pairs['measured:not_established -> generation_refused']==1
 assert pairs['absent_from_plan -> measured:false_acceptance_resolution']==1


def test_duplicate_json_key_fails(tmp_path):
 p=tmp_path/'dup.json';p.write_text('{"a":1,"a":2}')
 with pytest.raises(ValueError,match='duplicate JSON key'):m.load(p)


def test_candidate_digest_mismatch_fails(tmp_path):
 r=tmp_path/'r';make_round(r,{'A/run1':{'candidate':'x','baseline':'x','classification':'c'}})
 rel=Path('candidates/A/run1.json');(r/rel).write_text('{"ensures":"changed"}')
 with pytest.raises(ValueError,match='candidate digest mismatch'):m.read_round(r,'roundx')


def test_missing_benchmark_case_fails(tmp_path):
 r=tmp_path/'r';make_round(r,{'A/run1':{'candidate':'x','baseline':'x','classification':'c'}})
 write_json(r/'inputs/benchmark.json',{'cases':[]})
 with pytest.raises(ValueError,match='missing benchmark case'):m.read_round(r,'roundx')


def test_real_rounds_generated_matrix_consistent():
 p=Path('docs/analysis/2026-12-05-iteration2-round1-round4-transition-matrix.json')
 doc=json.loads(p.read_text())
 assert doc['schema']==m.SCHEMA
 assert len(doc['row_lineage'])==41 and len(doc['rounds'])==4
 assert [x['state_counts'].get('measured') for x in doc['rounds']]==[26,20,26,34]
 assert [x['state_counts'].get('generation_refused',0) for x in doc['rounds']]==[0,9,6,7]
 assert 'other-or-exemplar-unresolved' in doc['rounds'][3]['copy_shape_counts']
 assert doc['copy_shape_semantics']['exemplar_limitation'].startswith('rounds 1-4 do not carry')
 assert len(doc['defect_round_matrix'])==60


def test_real_transition_counts_include_refusal_reentry():
 doc=json.loads(Path('docs/analysis/2026-12-05-iteration2-round1-round4-transition-matrix.json').read_text())
 t=doc['transitions'][1]['transitions']
 pairs={x['transition']:x['rows'] for x in t}
 assert pairs['generation_refused -> measured:correct_behavior_retained']==5
 assert pairs['generation_refused -> measured:regression']==2
 assert pairs['generation_refused -> generation_refused']==2
