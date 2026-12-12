#!/usr/bin/env python3
"""Cross-check consumer schema literals against a digest-pinned producer registry."""
import argparse,hashlib,json,os,re,stat as _stat
from pathlib import Path
try:
 import evidence_containment as ec
except ImportError:
 import sys as _sysc
 _sysc.path.insert(0,str(Path(__file__).resolve().parent))
 import evidence_containment as ec
SCHEMA="mumei-audit-consumer-pilot.schema-registry-crosscheck/v0"
OUT_SCHEMA="mumei-audit-consumer-pilot.schema-registry-crosscheck-validation/v0"
TOP={"schema","profile_version","producer_repository","producer_commit","producer_registry_path","vendored_registry","vendored_registry_sha256","vendored_registry_byte_count","scan_roots","scan_suffixes","test_surface_policy","missing_entry_policy","boundary"}
REG_TOP={"schema","phase","entries"}
REG_ENTRY={"id","layout_spec","layout_spec_sha256","owner","registered_at_commit","status"}
SCHEMA_RE=re.compile(r"(?<![A-Za-z0-9_.-])mumei-demo\.[a-zA-Z0-9._-]+/v[0-9]+(?![A-Za-z0-9._-])")
def strict(path,problems,label):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out:raise ValueError("duplicate")
   out[k]=v
  return out
 try:return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception:problems.append(f"{label}: unreadable strict json");return None
def scan_root_problems(repo,root):
 """Lexical + symlink/nonregular closure for one scan root directory.

 Scan roots are source trees, not closed evidence pin bundles, so no
 whole-repo gate applies — but the root binding itself is lexical, a
 symlinked root or parent component is never followed, and a non-directory
 root is rejected. Absent roots yield no problem: legacy semantics skip
 them silently."""
 if not isinstance(root,str) or ec.strict_relpath(root) is None:
  return [f"scan root is not a strict contained POSIX relpath: {root!r}"]
 parts=root.split("/")
 for depth in range(1,len(parts)):
  if (repo/"/".join(parts[:depth])).is_symlink():
   return [f"scan root parent component is a symlink — never followed: {root!r}"]
 base=repo/root
 if base.is_symlink():
  return [f"scan root is a symlink — never followed: {root!r}"]
 try:st=os.lstat(base)
 except OSError:return []
 if not _stat.S_ISDIR(st.st_mode):
  return [f"scan root is not a regular directory: {root!r}"]
 return []
def scan(repo,roots,suffixes,problems):
 """No-follow scan: symlinked dirs/files inside scan roots are reported
 fail-closed and never followed or read; scan/stat/read errors are
 fail-closed problems rather than silent skips."""
 refs={}
 for root in roots:
  srp=scan_root_problems(repo,root)
  if srp:problems.extend(srp);continue
  base=repo/root
  if not base.is_dir():continue
  def onerror(err,problems=problems,repo=repo):
   problems.append(f"scan error fail-closed: {err}")
  for dirpath,dirnames,filenames in os.walk(base,followlinks=False,onerror=onerror):
   keep=[]
   for name in dirnames:
    c=Path(dirpath)/name
    if c.is_symlink():problems.append(f"scan symlinked directory not followed: {c.relative_to(repo)}")
    else:keep.append(name)
   dirnames[:]=keep
   for name in filenames:
    c=Path(dirpath)/name
    try:st=os.lstat(c)
    except OSError:problems.append(f"scan stat error fail-closed: {c.relative_to(repo)}");continue
    if _stat.S_ISLNK(st.st_mode):problems.append(f"scan symlinked file not followed: {c.relative_to(repo)}");continue
    if not _stat.S_ISREG(st.st_mode):problems.append(f"scan non-regular file never opened: {c.relative_to(repo)}");continue
    if c.suffix not in suffixes or "__pycache__" in c.parts:continue
    try:text=c.read_text(errors="ignore")
    except Exception:problems.append(f"scan read error fail-closed: {c.relative_to(repo)}");continue
    rel=str(c.relative_to(repo))
    for schema in sorted(set(SCHEMA_RE.findall(text))):refs.setdefault(schema,set()).add(rel)
 return {k:sorted(v) for k,v in sorted(refs.items())}
def validate(repo,profile_path):
 problems=[];profile=strict(profile_path,problems,"profile")
 entries=[];inventory={"schema_literals":0,"registered":0,"integration_gaps":0,"test_surface_only":0}
 if not isinstance(profile,dict):return out(problems,entries,inventory,"not_established")
 if set(profile)!=TOP:problems.append("profile exact keys violation")
 if profile.get("schema")!=SCHEMA:problems.append("profile schema mismatch")
 reg_rel=profile.get("vendored_registry","")
 rp=ec.pin_read_problems(repo,reg_rel) if isinstance(reg_rel,str) else ["vendored registry path is not a string"]
 if rp:
  problems.extend(rp);data=None;registry=None
 else:
  reg_path=repo/reg_rel
  data=reg_path.read_bytes() if reg_path.is_file() else None
  if data is None:problems.append("vendored registry bytes missing");registry=None
 if data is not None:
  if hashlib.sha256(data).hexdigest()!=profile.get("vendored_registry_sha256") or len(data)!=profile.get("vendored_registry_byte_count"):problems.append("vendored registry digest or byte count mismatch")
  registry=strict(reg_path,problems,"vendored registry")
 ids=set()
 if isinstance(registry,dict):
  if set(registry)!=REG_TOP:problems.append("producer registry exact keys violation")
  if registry.get("schema")!="mumei-demo.schema-registry/v0":problems.append("producer registry schema mismatch")
  if not isinstance(registry.get("entries"),list):problems.append("producer registry entries malformed")
  else:
   for i,e in enumerate(registry["entries"]):
    if not isinstance(e,dict) or set(e)!=REG_ENTRY:problems.append(f"producer registry entries[{i}] exact keys violation");continue
    if e["id"] in ids:problems.append(f"producer registry duplicate id {e['id']}")
    ids.add(e["id"])
    if e["status"] not in {"active","deprecated","frozen"}:problems.append(f"producer registry entries[{i}] unknown status")
 refs=scan(repo,profile.get("scan_roots",[]),set(profile.get("scan_suffixes",[])),problems)
 inventory["schema_literals"]=len(refs)
 for schema,paths in refs.items():
  if schema in ids:
   classification="registered";inventory["registered"]+=1
  elif all(p.startswith("tests/") for p in paths):
   classification="test_surface_only_not_integration_gap";inventory["test_surface_only"]+=1
  else:
   classification="integration_gap";inventory["integration_gaps"]+=1
  entries.append({"schema_literal":schema,"classification":classification,"reference_paths":paths})
 state="established" if not problems and inventory["integration_gaps"]==0 else "not_established"
 return out(problems,entries,inventory,state)
def out(problems,entries,inventory,state):
 return {"schema":OUT_SCHEMA,"outcome":"verified" if not problems else "not_established","integration_state":state,"problems":problems,"inventory":inventory,"entries":entries,"boundary":"schema-registry cross-reference inventory only; never schema correctness, producer registry completeness, consumer correctness, adequacy, approval, semantic equivalence, measurement truth, or outcome-quality evidence"}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("repo",type=Path);ap.add_argument("profile",type=Path);a=ap.parse_args();print(json.dumps(validate(a.repo,a.profile),sort_keys=True))
if __name__=="__main__":main()
