#!/usr/bin/env python3
import argparse
import hashlib
import io
import json
import tarfile
import zipfile
from pathlib import Path

try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
S='mumei-audit-consumer-pilot.fresh-consumer-recheck/v0';R=Path('evidence/fresh-consumer-recheck')
def strict_bytes(b):
 def h(xs):
  d={}
  for k,v in xs:
   if k in d:raise ValueError('duplicate key')
   d[k]=v
  return d
 return json.loads(b.decode(),object_pairs_hook=h)
def strict(p):return strict_bytes(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def exact(a,b):
 if type(a) is not type(b):return False
 if isinstance(a,dict):return a.keys()==b.keys() and all(exact(a[k],b[k]) for k in a)
 if isinstance(a,list):return len(a)==len(b) and all(exact(x,y) for x,y in zip(a,b))
 return a==b
def added_file(patch,path):
 lines=patch.decode(errors='replace').splitlines();out=[];on=False
 for line in lines:
  if line.startswith('diff --git '):on=False
  if line==f'diff --git a/{path} b/{path}':on=True;continue
  if on and line.startswith('+++ b/'):continue
  if on and line.startswith('+'):out.append(line[1:])
 return ('\n'.join(out)+'\n').encode() if out else b''
def compute(repo):
 root=repo/R;problems=[]
 ec.consumer_pinlist_verify(root,problems)
 p781=(root/'demo-781.patch').read_bytes();p784=(root/'demo-784.patch').read_bytes();doc=(root/'2026-12-06-fresh-consumer-pull-request-timing-sandbox-3.md').read_bytes();files={};names=[]
 with tarfile.open(root/'fresh-consumer-capture.tar.gz','r:gz') as t:
  for m in t:
   # tar member names are untrusted carriers: traversal/absolute/non-normalized
   # members never key evidence even in-memory — the archive is digest-pinned
   # but member paths are consumed as lookup keys and must bind exactly
   if ec.strict_relpath(m.name) is None:
    problems.append('tar member path is not a confined POSIX relative normalized path: '+repr(m.name))
    continue
   if m.isfile():names.append(m.name);files[m.name]=t.extractfile(m).read()
 base='2026-12-06-fresh-consumer-pull-request-timing-sandbox-3/'
 def j(n):return strict_bytes(files[base+n])
 pins=j('pins.json');timeline=j('timeline.json');run=j('run.json');pr=j('pr.json');jobs=j('jobs.json')[0]['jobs'];arts=j('artifacts.json');checker=j('checker.json');runsearch=j('run-search.json')
 pinok={};missing=[]
 for rel,meta in pins.items():
  b=files.get(base+rel)
  if b is None:missing.append(rel);pinok[rel]=False
  else:pinok[rel]=sha(b)==meta['sha256'] and len(b)==meta['bytes']
 zbytes=files[base+'artifact.zip'];z=zipfile.ZipFile(io.BytesIO(zbytes));zipmatch=[];zdup=len(z.namelist())==len(set(z.namelist()))
 for n in z.namelist():
  q=base+'downloaded/'+n;zipmatch.append(q in files and z.read(n)==files[q])
 events=['clone-start','clone-completed','seed-commit-start','seed-commit-completed','seed-push-start','seed-push-completed','template-copy-start','template-copy-completed','template-commit-start','template-commit-completed','template-push-start','template-push-completed','pr-create-start','pr-create-completed','run-discovery-start','run-discovery-completed','run-watch-start','run-watch-completed','run-metadata-start','run-metadata-completed','artifact-download-start','artifact-download-completed','checker-start','checker-completed'];base_ns=timeline[0]['monotonic_ns'] if timeline else 0
 measure=added_file(p781,'docs/analysis/2026-12-06-fresh-consumer-pull-request-timing-preregistration-v2/measure.sh');artifact=arts['artifacts'][0];dt=' '.join(doc.decode(errors='replace').split())
 checks={'patch781_digest':sha(p781)=='1f15c02b4e342faa1a2f5e1067b285d6f1e5e528d4a1748cba2751740ec7a2b4','patch781_bytes':len(p781)==29307,'patch784_digest':sha(p784)=='a7f6bad3d56d69c38d9cad9b46bd9971fe90aa26262a4c356f4c7a2ddd8b574b','patch784_bytes':len(p784)==183007,'doc_digest':sha(doc)=='b5b8c26ab6000527fee434bea16a6ddb6f005d684525ebae5b812f3c085346c3','archive_exact_file_count':len(files)==54,'archive_no_duplicate_names':len(names)==len(set(names)),'pins_digest':sha(files[base+'pins.json'])=='c8f7d8c21af142bc6bf4e404ce3d691b9f35cf9ca8208c059c007d43c9b8ee0f','pins_count_52':len(pins)==52,'all_capture_pins_match':not missing and all(pinok.values()),'measure_script_exact':sha(measure)=='c41a1a12cc4e07ca6450b29cd6a55f25cc962ba3ad21103d3841dabbb79b944d' and len(measure)==5675,'measure_digest_in_result_doc':'c41a1a12cc4e07ca6450b29cd6a55f25cc962ba3ad21103d3841dabbb79b944d' in dt,'artifact_original_digest_consistent':pins['artifact.zip']['original']['sha256']==artifact['digest'].removeprefix('sha256:') and pins['artifact.zip']['original']['bytes']==artifact['size_in_bytes'],'artifact_zip_published_exact':sha(zbytes)==pins['artifact.zip']['sha256'] and len(zbytes)==pins['artifact.zip']['bytes'],'zip_exact_8_members':len(z.namelist())==8 and zdup,'zip_matches_downloaded_bytes':all(zipmatch),'timeline_exact_24_events':len(timeline)==24 and [x['event'] for x in timeline]==events,'timeline_elapsed_arithmetic_exact':all(x['elapsed_ns']==x['monotonic_ns']-base_ns for x in timeline),'timeline_monotonic':all(timeline[i]['monotonic_ns']<=timeline[i+1]['monotonic_ns'] for i in range(len(timeline)-1)),'final_timing_exact':timeline[-1]['event']=='checker-completed' and timeline[-1]['elapsed_ns']==46957734782 and round(timeline[-1]['elapsed_ns']/1e9,3)==46.958,'target_met':timeline[-1]['elapsed_ns']<600_000_000_000,'run_linkage_exact':run['id']==47650851940 and run['event']=='pull_request' and run['run_attempt']==1 and run['status']=='completed' and run['conclusion']=='success' and run['head_sha']=='a22d49bbbd14f271064b3f81fbe1aa8e44621123','pr_linkage_exact':pr['number']==1 and pr['head']['sha']==run['head_sha'] and pr['base']['sha']=='850378c1aa84643a64763b036f5285f2a1a77c5c','jobs_exact':[(x['name'],x['conclusion'],x['started_at'],x['completed_at']) for x in jobs]==[('audit','success','2026-12-06T12:43:17Z','2026-12-06T12:43:35Z'),('verify-downloaded-evidence','success','2026-12-06T12:43:38Z','2026-12-06T12:43:46Z')],'run_search_single_pull_request':runsearch['total_count']==1 and runsearch['workflow_runs'][0]['id']==run['id'] and runsearch['workflow_runs'][0]['event']=='pull_request','checker_exact':checker=={'sarif_results':0,'sarif_runs':1,'status':'validated'},'preclock_probe_exact':'exit=0' in files[base+'pre-clock/probe.log'].decode(errors='replace') and strict_bytes(files[base+'pre-clock/post-probe-repo.json'])=={'default_branch':'main','full_name':'mumei-lang/mumei-fresh-consumer-sandbox-3','size':0,'visibility':'public'},'result_doc_timing_claim':'validated` after 46.958 seconds' in dt and 'workflow_dispatch' in dt}
 if not all(checks.values()):problems.append('fresh consumer evidence recomputation mismatch')
 result={'schema':S,'producer_patches':{'781':{'merge_commit':'5b575fb0d73e5929222c8eb4a1f15fa545e5f416','sha256':sha(p781),'bytes':len(p781)},'784':{'merge_commit':'b3b230067bc45eaa2e854d00fc11ab6ef17c35c2','sha256':sha(p784),'bytes':len(p784)}},'checks':checks,'timing':{'final_event':timeline[-1]['event'],'elapsed_ns':timeline[-1]['elapsed_ns'],'elapsed_seconds_rounded':round(timeline[-1]['elapsed_ns']/1e9,3),'event_count':len(timeline)},'inventory':{'file_count':len(files),'pin_count':len(pins),'zip_members':len(z.namelist()),'job_count':len(jobs)},'boundary':'independent byte/pin/timeline/join recomputation only; one pull_request-triggered hosted observation is never a latency guarantee, implementation correctness, audit correctness, deployment readiness beyond its narrow pre-registered procedure, productivity, or outcome-quality evidence'}
 return problems,result
def validate(repo,artifact):
 try:d=strict(artifact)
 except Exception:return {'outcome':'not_established','problems':['strict json unreadable']}
 try:ip,e=compute(repo)
 except Exception as x:return {'outcome':'not_established','problems':['vendored evidence unreadable: '+type(x).__name__]}
 pr=list(ip)
 if not exact(d,e):pr.append('independent recomputation mismatch')
 return {'schema':'mumei-audit-consumer-pilot.fresh-consumer-recheck-validation/v0','outcome':'verified' if not pr else 'not_established','problems':pr,'inventory':{'checks':sum(e['checks'].values()),'file_count':e['inventory']['file_count'],'pin_count':e['inventory']['pin_count']},'boundary':e['boundary']}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('repo',type=Path);ap.add_argument('artifact',type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.artifact),sort_keys=True))
if __name__=='__main__':main()
