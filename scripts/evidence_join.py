#!/usr/bin/env python3
"""Build and validate consumer evidence-join/v0 artifacts."""
import argparse,hashlib,json
from pathlib import Path
TOP={"schema","join_id","created_at","subjects","artifacts","edges","unresolved","boundary"}
SUB={"subject_id","kind","identity"}
ART={"artifact_id","kind","path","sha256","byte_count","origin","schema","captured_at","digest_status"}
EDGE={"edge_id","from_artifact","to_artifact","subject","edge_kind","establishment","evidence","notes","consumer_opt_in"}
UNRES={"subject","artifact_pair","reason","required_evidence","blocking"}
ART_KINDS={"execution_log","proof_certificate","native_bundle","audit","migration_execution","other"}
EDGE_KINDS={"content_identity","independent_recomputation","proof_certificate_binding","finite_execution_observation","producer_declared_correspondence","assumed_correspondence","audit_finding_reference","migration_candidate_reference","unsupported","not_established"}
EST={"established","not_established","producer_declared","assumed","unsupported"}

def sha(p): b=p.read_bytes(); return hashlib.sha256(b).hexdigest(),len(b)
def exact(obj,keys,label,problems):
    if not isinstance(obj,dict) or set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
    return True

def artifact(path,kind,artifact_id,schema):
    p=Path(path); h,n=sha(p)
    return {"artifact_id":artifact_id,"kind":kind,"path":str(path),"sha256":h,"byte_count":n,"origin":"consumer-held","schema":schema,"captured_at":"2026-12-05T00:00:00Z","digest_status":"pinned"}

def validate(doc,root=Path('.')):
    problems=[]
    if not exact(doc,TOP,"root",problems): return out(problems)
    if doc["schema"]!="mumei-audit-consumer-pilot.evidence-join/v0": problems.append("schema mismatch")
    if doc["boundary"]!="evidence linkage only": problems.append("boundary mismatch")
    if not all(isinstance(doc[k],list) for k in ["subjects","artifacts","edges","unresolved"]): problems.append("subjects/artifacts/edges/unresolved: lists required")
    if problems: return out(problems)
    artids=set()
    for i,a in enumerate(doc["artifacts"]):
        if not exact(a,ART,f"artifacts[{i}]",problems): continue
        if a["artifact_id"] in artids: problems.append(f"artifacts[{i}]: duplicate artifact_id")
        artids.add(a["artifact_id"])
        if a["kind"] not in ART_KINDS: problems.append(f"artifacts[{i}]: unknown kind")
        if a["digest_status"]=="pinned":
            p=(root/a["path"]).resolve()
            if ".." in Path(a["path"]).parts or not p.is_file(): problems.append(f"artifacts[{i}]: missing or unsafe path")
            else:
                h,n=sha(p)
                if h!=a["sha256"] or n!=a["byte_count"]: problems.append(f"artifacts[{i}]: digest or byte count mismatch")
        elif a["digest_status"]!="not_available": problems.append(f"artifacts[{i}]: unknown digest_status")
    subids=set()
    for i,s in enumerate(doc["subjects"]):
        if exact(s,SUB,f"subjects[{i}]",problems):
            if s["subject_id"] in subids: problems.append(f"subjects[{i}]: duplicate subject_id")
            subids.add(s["subject_id"])
    for i,e in enumerate(doc["edges"]):
        if not exact(e,EDGE,f"edges[{i}]",problems): continue
        if e["edge_kind"] not in EDGE_KINDS: problems.append(f"edges[{i}]: unknown edge_kind")
        if e["establishment"] not in EST: problems.append(f"edges[{i}]: unknown establishment")
        for key in ["from_artifact","to_artifact"]:
            if e[key] is not None and e[key] not in artids: problems.append(f"edges[{i}]: missing {key} reference")
        if e["subject"] is not None and e["subject"] not in subids: problems.append(f"edges[{i}]: missing subject reference")
        if not isinstance(e["evidence"],list) or any(x not in artids for x in e["evidence"] if isinstance(x,str)): problems.append(f"edges[{i}]: bad evidence references")
        if e["edge_kind"]=="assumed_correspondence" and e["consumer_opt_in"] is not True: problems.append(f"edges[{i}]: assumed correspondence lacks consumer opt-in")
    for i,u in enumerate(doc["unresolved"]):
        if exact(u,UNRES,f"unresolved[{i}]",problems):
            if u["subject"] is not None and u["subject"] not in subids: problems.append(f"unresolved[{i}]: missing subject")
            if not isinstance(u["artifact_pair"],list) or len(u["artifact_pair"])!=2 or any(x not in artids for x in u["artifact_pair"]): problems.append(f"unresolved[{i}]: bad artifact pair")
    return out(problems)

def out(problems): return {"schema":"mumei-audit-consumer-pilot.evidence-join-validation/v0","outcome":"verified" if not problems else "not_established","problems":problems,"boundary":"evidence linkage structure only; never correctness or semantic equivalence"}

def build_examples(root=Path('.')):
    joins=[]
    native=[artifact('evidence/native-object-acceptance/bundle/proof-cert.json','proof_certificate','proof-cert','unversioned-proof-cert'),artifact('evidence/native-object-acceptance/bundle/native-bundle.json','native_bundle','native-bundle','mumei.native-module-bundle/v2')]
    joins.append({"schema":"mumei-audit-consumer-pilot.evidence-join/v0","join_id":"native-object-acceptance-v0","created_at":"2026-12-05T00:00:00Z","subjects":[],"artifacts":native,"edges":[{"edge_id":"e1","from_artifact":"proof-cert","to_artifact":"native-bundle","subject":None,"edge_kind":"proof_certificate_binding","establishment":"not_established","evidence":["proof-cert","native-bundle"],"notes":"artifact bytes are digest-pinned, but no execution-log or atom-to-object join key establishes the chain edge","consumer_opt_in":False}],"unresolved":[{"subject":None,"artifact_pair":["proof-cert","native-bundle"],"reason":"complete execution-log/certificate/native join key absent","required_evidence":["execution log bytes","certificate atom to native object join key"],"blocking":True}],"boundary":"evidence linkage only"})
    auditp='evidence/t7-third-execution/raw/audit-artifact/audit.json'; migp='evidence/t7-third-execution/raw/audit-artifact/migration-execution/migration_execution.json'
    migart=[artifact(auditp,'audit','audit','unversioned-audit'),artifact(migp,'migration_execution','migration-execution','mumei.migration-execution/v1')]
    joins.append({"schema":"mumei-audit-consumer-pilot.evidence-join/v0","join_id":"t7-third-audit-migration-v0","created_at":"2026-12-05T00:00:00Z","subjects":[],"artifacts":migart,"edges":[{"edge_id":"e1","from_artifact":"migration-execution","to_artifact":"audit","subject":None,"edge_kind":"audit_finding_reference","establishment":"producer_declared","evidence":["migration-execution"],"notes":"migration execution embeds producer-declared audit summary; this is not independent recomputation","consumer_opt_in":False}],"unresolved":[{"subject":None,"artifact_pair":["audit","migration-execution"],"reason":"execution log and certificate chain absent from this artifact pair","required_evidence":["execution log bytes","proof certificate bytes","explicit chain join key"],"blocking":True}],"boundary":"evidence linkage only"})
    return joins

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('mode',choices=['validate','build-examples']); ap.add_argument('path',nargs='?',type=Path); a=ap.parse_args()
    if a.mode=='validate': print(json.dumps(validate(json.loads(a.path.read_text()),a.path.parent),sort_keys=True))
    else:
        outdir=Path('evidence/evidence-join'); outdir.mkdir(parents=True,exist_ok=True)
        for j in build_examples(): (outdir/f"{j['join_id']}.json").write_text(json.dumps(j,sort_keys=True,indent=2)+"\n")
        print(json.dumps({'written':len(build_examples())},sort_keys=True))
if __name__=='__main__': main()
