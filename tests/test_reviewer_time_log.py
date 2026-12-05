import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import reviewer_time_log as r

E={'schema':r.EVENT_SCHEMA,'session_id':'s','sequence':1,'event':'session_start','runbook_section':'closeout','actor_role':'human_reviewer','elapsed_seconds':0,'intervention':'none','friction_tags':[],'artifact_references':[],'note':''}
def ev(seq,event,sec='x',elapsed=0,role='human_reviewer',inter='read_only'):
 x=dict(E);x.update(sequence=seq,event=event,runbook_section=sec,elapsed_seconds=elapsed,actor_role=role,intervention=inter);return x
def write(tmp,rows):
 p=tmp/'events.jsonl';p.write_text('\n'.join(json.dumps(x,sort_keys=True) for x in rows)+'\n');return p
def good():return [ev(1,'session_start'),ev(2,'section_start','gate_reading'),ev(3,'section_end','gate_reading',10),ev(4,'friction_observed','gate_reading',10),ev(5,'session_end','closeout',11)]
def test_positive(tmp_path):
 x,c=r.validate(write(tmp_path,good()));assert c==0 and x['outcome']=='verified' and x['closeout']['event_count']==5 and len(x['closeout']['events_sha256'])==64
def test_sequence_gap_fails(tmp_path):
 z=good();z[2]['sequence']=9;x,c=r.validate(write(tmp_path,z));assert c==1 and any('sequence/elapsed' in p for p in x['problems'])
def test_unclosed_section_fails(tmp_path):
 z=good();del z[2];x,c=r.validate(write(tmp_path,z));assert c==1 and 'unclosed sections present' in x['problems']
def test_bad_role_fails(tmp_path):
 z=good();z[1]['actor_role']='robot';x,c=r.validate(write(tmp_path,z));assert c==1 and any('vocabulary violation' in p for p in x['problems'])
def test_regressing_time_fails(tmp_path):
 z=good();z[-1]['elapsed_seconds']=1;x,c=r.validate(write(tmp_path,z));assert c==1 and any('sequence/elapsed' in p for p in x['problems'])
def test_bad_artifact_digest_fails(tmp_path):
 z=good();z[1]['artifact_references']=[{'path':'x','sha256':'bad'}];x,c=r.validate(write(tmp_path,z));assert c==1 and any('artifact reference malformed' in p for p in x['problems'])
def test_missing_file_fails(tmp_path):
 x,c=r.validate(tmp_path/'none');assert c==1 and x['problems']==['events file absent']
