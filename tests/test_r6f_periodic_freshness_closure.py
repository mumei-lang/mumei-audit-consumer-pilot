"""R6f closure tests: validate_periodic_freshness read/write containment.

Covers the extracted-artifact-root read side (whole-tree zero-byte gate for
validate/pin_artifacts) and the capture-record write side (atomic replace,
target/parent symlink closure, non-regular refusal)."""
import json
import os
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import validate_periodic_freshness as v

START='2026-12-05T14:59:00Z'

def meta(created='2026-12-05T15:00:00Z',conclusion='success'):
 return {'databaseId':1,'status':'completed','conclusion':conclusion,'createdAt':created,'updatedAt':created,'url':'https://example.invalid/run'}

def build_tree(base):
 root=base/'artifact';root.mkdir(parents=True)
 (root/'x.stdout.json').write_text('{"status":"success"}\n')
 (root/'x.stderr.log').write_text('')
 idx={'entries':[{'id':'a','mm':'m.mm','exit_code':0,'status':'success','stdout':'periodic-verification/x.stdout.json','stderr':'periodic-verification/x.stderr.log'}]}
 (root/'index.json').write_text(json.dumps(idx))
 return root

class ReadCounter:
 """Nonvacuity spy: counts read_bytes/read_text calls per resolved path."""
 def __init__(self,monkeypatch):
  self.records=[]
  real_rb=Path.read_bytes;real_rt=Path.read_text
  def rb(path,*a,**k):
   self.records.append(str(path));return real_rb(path,*a,**k)
  def rt(path,*a,**k):
   self.records.append(str(path));return real_rt(path,*a,**k)
  monkeypatch.setattr(Path,'read_bytes',rb)
  monkeypatch.setattr(Path,'read_text',rt)
 def count(self,target):
  return sum(1 for r in self.records if str(target) in r)

def victim_file(base,content=b'victim-bytes-outside-tree'):
 victim=base/'outside-victim';victim.write_bytes(content);return victim

# --- read side: symlink victim zero-read ---

def test_index_symlink_victim_zero_read(tmp_path,monkeypatch):
 root=build_tree(tmp_path)
 victim=victim_file(tmp_path,json.dumps({'entries':[]}).encode())
 (root/'index.json').unlink();(root/'index.json').symlink_to(victim)
 before=victim.read_bytes()
 counter=ReadCounter(monkeypatch)
 r,c=v.validate(meta(),root,START)
 assert c==1 and r['outcome']=='not_established'
 assert any('contamination' in x for x in r['problems'])
 assert counter.count('outside-victim')==0
 with open(victim,'rb') as handle:assert handle.read()==before

def test_stdout_symlink_victim_zero_read(tmp_path,monkeypatch):
 root=build_tree(tmp_path)
 victim=victim_file(tmp_path)
 (root/'x.stdout.json').unlink();(root/'x.stdout.json').symlink_to(victim)
 counter=ReadCounter(monkeypatch)
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('contamination' in x for x in r['problems'])
 assert counter.count('outside-victim')==0

def test_pin_artifacts_symlink_victim_zero_read(tmp_path,monkeypatch):
 root=build_tree(tmp_path)
 victim=victim_file(tmp_path)
 (root/'x.stderr.log').unlink();(root/'x.stderr.log').symlink_to(victim)
 counter=ReadCounter(monkeypatch)
 with pytest.raises(ValueError,match='contamination'):
  v.pin_artifacts(root)
 assert counter.count('outside-victim')==0

def test_pin_artifacts_byte_identical_victim_never_pinned(tmp_path):
 root=build_tree(tmp_path)
 content=(root/'x.stdout.json').read_bytes()
 victim=tmp_path/'twin-victim';victim.write_bytes(content)
 (root/'x.stdout.json').unlink();(root/'x.stdout.json').symlink_to(victim)
 with pytest.raises(ValueError):
  v.pin_artifacts(root)
 assert victim.read_bytes()==content

def test_nested_symlinked_file_closed(tmp_path):
 root=build_tree(tmp_path)
 sub=root/'sub';sub.mkdir();(sub/'inner.txt').write_text('x')
 victim=victim_file(tmp_path)
 (sub/'inner.txt').unlink();(sub/'inner.txt').symlink_to(victim)
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('contamination' in x for x in r['problems'])

def test_symlinked_directory_inside_tree_closed(tmp_path):
 root=build_tree(tmp_path)
 outside=tmp_path/'outside-dir';outside.mkdir();(outside/'f').write_text('x')
 (root/'linkdir').symlink_to(outside,target_is_directory=True)
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('contamination' in x for x in r['problems'])
 with pytest.raises(ValueError):
  v.pin_artifacts(root)

def test_root_itself_symlink_closed(tmp_path):
 real=build_tree(tmp_path)
 link=tmp_path/'rootlink';link.symlink_to(real,target_is_directory=True)
 r,c=v.validate(meta(),link,START)
 assert c==1 and any('contamination' in x for x in r['problems'])

# --- FIFO / non-regular no-hang ---

def test_fifo_no_hang_validate(tmp_path):
 root=build_tree(tmp_path)
 os.mkfifo(root/'x.stdout.json'.replace('x.stdout.json','fifo-trap'))
 done=[]
 def run():
  r,c=v.validate(meta(),root,START);done.append((r,c))
 t=threading.Thread(target=run,daemon=True);t.start();t.join(timeout=10)
 assert not t.is_alive(),'validate hung on FIFO'
 assert done[0][1]==1 and any('contamination' in x for x in done[0][0]['problems'])

def test_fifo_no_hang_pin(tmp_path):
 root=build_tree(tmp_path)
 os.mkfifo(root/'fifo-trap')
 done=[]
 def run():
  try:v.pin_artifacts(root);done.append('no-raise')
  except ValueError:done.append('raised')
 t=threading.Thread(target=run,daemon=True);t.start();t.join(timeout=10)
 assert not t.is_alive(),'pin_artifacts hung on FIFO'
 assert done==['raised']

def test_fifo_replacing_stdout_closed(tmp_path):
 root=build_tree(tmp_path)
 (root/'x.stdout.json').unlink();os.mkfifo(root/'x.stdout.json')
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('contamination' in x for x in r['problems'])

# --- ordinary absent semantics preserved (no over-hard-stop) ---

def test_absent_root_ordinary_semantics(tmp_path):
 r,c=v.validate(meta(),tmp_path/'absent-root',START)
 assert c==1 and any('artifact index absent or invalid' in x for x in r['problems'])
 assert not any('contamination' in x for x in r['problems'])

def test_absent_stdout_bytes_ordinary(tmp_path):
 root=build_tree(tmp_path)
 (root/'x.stdout.json').unlink()
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('bytes absent' in x for x in r['problems'])
 assert not any('contamination' in x for x in r['problems'])

def test_absent_index_ordinary(tmp_path):
 root=build_tree(tmp_path)
 (root/'index.json').unlink()
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('artifact index absent or invalid' in x for x in r['problems'])
 assert not any('contamination' in x for x in r['problems'])

def test_malformed_index_ordinary(tmp_path):
 root=build_tree(tmp_path)
 (root/'index.json').write_text('not json{')
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('artifact index absent or invalid' in x for x in r['problems'])

def test_empty_entries_ordinary(tmp_path):
 root=build_tree(tmp_path)
 (root/'index.json').write_text(json.dumps({'entries':[]}))
 r,c=v.validate(meta(),root,START)
 assert c==1 and any('entries absent' in x for x in r['problems'])

# --- sibling isolation / clean nonvacuity ---

def test_sibling_unrelated_contamination_no_effect(tmp_path):
 root=build_tree(tmp_path)
 sibling=tmp_path/'unrelated';sibling.mkdir()
 victim=victim_file(tmp_path)
 (sibling/'link').symlink_to(victim)
 r,c=v.validate(meta(),root,START)
 assert c==0 and r['outcome']=='verified'

def test_clean_nonvacuity_real_reads(tmp_path,monkeypatch):
 root=build_tree(tmp_path)
 counter=ReadCounter(monkeypatch)
 r,c=v.validate(meta(),root,START)
 assert c==0 and r['outcome']=='verified'
 assert len(counter.records)>0

def test_clean_pin_nonvacuity(tmp_path):
 root=build_tree(tmp_path)
 pins=v.pin_artifacts(root)
 assert len(pins)==3
 assert all(p['byte_count']>=0 and len(p['sha256'])==64 for p in pins)
 names={p['path'] for p in pins}
 assert names=={'index.json','x.stderr.log','x.stdout.json'}

def test_clean_validate_stale_and_failure_semantics_intact(tmp_path):
 root=build_tree(tmp_path)
 r,c=v.validate(meta('2026-12-05T14:00:00Z'),root,START)
 assert c==1 and any('stale' in x for x in r['problems'])
 r,c=v.validate(meta(conclusion='failure'),root,START)
 assert c==1
 r,c=v.validate(meta(),root,'not-a-time')
 assert c==1 and any('malformed' in x for x in r['problems'])

# --- write side ---

def test_write_clean_byte_exact_content(tmp_path):
 target=tmp_path/'out'/'capture.json'
 blob=json.dumps({'a':1,'b':[2,3]},indent=2,sort_keys=True)+'\n'
 v.write_capture_record(target,blob)
 assert target.read_text()==blob

def test_write_target_symlink_victim_untouched(tmp_path):
 victim=tmp_path/'victim.json';victim.write_text('precious')
 target=tmp_path/'capture.json';target.symlink_to(victim)
 with pytest.raises(ValueError,match='symlink'):
  v.write_capture_record(target,'replacement')
 assert victim.read_text()=='precious'
 assert target.is_symlink()

def test_write_parent_symlink_refused(tmp_path):
 realdir=tmp_path/'realdir';realdir.mkdir()
 linkdir=tmp_path/'linkdir';linkdir.symlink_to(realdir,target_is_directory=True)
 with pytest.raises(ValueError,match='parent'):
  v.write_capture_record(linkdir/'capture.json','x')
 assert not (realdir/'capture.json').exists()

def test_write_fifo_target_refused_no_hang(tmp_path):
 target=tmp_path/'fifo-target'
 os.mkfifo(target)
 done=[]
 def run():
  try:v.write_capture_record(target,'x');done.append('no-raise')
  except ValueError:done.append('raised')
 t=threading.Thread(target=run,daemon=True);t.start();t.join(timeout=10)
 assert not t.is_alive()
 assert done==['raised']

def test_write_atomic_replace_existing_regular(tmp_path):
 target=tmp_path/'capture.json'
 target.write_text('old-record-bytes')
 v.write_capture_record(target,'new-record-bytes')
 assert target.read_text()=='new-record-bytes'

def test_write_failure_leaves_no_partial(tmp_path,monkeypatch):
 target=tmp_path/'capture.json'
 target.write_text('previous-good')
 def boom(src,dst):raise OSError('simulated replace failure')
 monkeypatch.setattr(os,'replace',boom)
 with pytest.raises(OSError):
  v.write_capture_record(target,'new-bytes')
 assert target.read_text()=='previous-good'
 leftovers=[p for p in tmp_path.iterdir() if '.tmp-capture-write' in p.name]
 assert leftovers==[]

def test_write_no_partial_target_when_absent_on_failure(tmp_path,monkeypatch):
 target=tmp_path/'capture.json'
 def boom(src,dst):raise OSError('simulated')
 monkeypatch.setattr(os,'replace',boom)
 with pytest.raises(OSError):
  v.write_capture_record(target,'new-bytes')
 assert not target.exists()

def test_write_creates_parent_dirs(tmp_path):
 target=tmp_path/'deep'/'nested'/'capture.json'
 v.write_capture_record(target,'x')
 assert target.read_text()=='x'

def test_capture_write_problems_absent_target_clean(tmp_path):
 assert v.capture_write_problems(tmp_path/'newfile')==[]

def test_capture_write_problems_regular_existing_clean(tmp_path):
 target=tmp_path/'exists';target.write_text('x')
 assert v.capture_write_problems(target)==[]

# --- byte-exact regression pins (canonical serializations, environment-independent) ---

def test_validate_output_byte_exact_regression(tmp_path):
 import hashlib
 root=build_tree(tmp_path)
 r,c=v.validate(meta(),root,START)
 blob=json.dumps(r,sort_keys=True).encode()
 assert hashlib.sha256(blob).hexdigest()=='c11fe9c35fbf295ff224b7d7dd20d562d1764a176088a9426779c70167d231d2'
 assert len(blob)==339 and c==0

def test_pin_artifacts_output_byte_exact_regression(tmp_path):
 import hashlib
 root=build_tree(tmp_path)
 blob=json.dumps(v.pin_artifacts(root),sort_keys=True).encode()
 assert hashlib.sha256(blob).hexdigest()=='7b77a5a10a223fbf21e2a1f0a23dd2730f2012a29a5a780b268ab34920bdd7df'
 assert len(blob)==365

def test_capture_record_bytes_byte_exact_regression(tmp_path):
 import hashlib
 root=build_tree(tmp_path)
 r,_c=v.validate(meta(),root,START)
 rec={'schema':'mumei-audit-consumer-pilot.periodic-freshness-capture/v0','run_metadata':meta(),'validation':r,'artifact_digests':v.pin_artifacts(root),'boundary':v.BOUNDARY}
 blob=(json.dumps(rec,indent=2,sort_keys=True)+'\n').encode()
 assert hashlib.sha256(blob).hexdigest()=='3f6f173e03d7989f1c1249f398172a22ef9e0dc4831425e4eadbf8f37194119a'
 assert len(blob)==1346
 target=tmp_path/'capture.json'
 v.write_capture_record(target,json.dumps(rec,indent=2,sort_keys=True)+'\n')
 assert target.read_bytes()==blob
