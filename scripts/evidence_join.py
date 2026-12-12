#!/usr/bin/env python3
"""Build and validate consumer evidence-join/v0 artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

try:
 from scripts.evidence_containment import pin_read_problems, strict_relpath
except ModuleNotFoundError:
 from evidence_containment import pin_read_problems, strict_relpath
TOP={"schema","join_id","created_at","subjects","artifacts","edges","unresolved","boundary"}
SUB={"subject_id","kind","identity"}
ART={"artifact_id","kind","path","sha256","byte_count","origin","schema","captured_at","digest_status"}
EDGE={"edge_id","from_artifact","to_artifact","subject","edge_kind","taxonomy","establishment","evidence","notes","consumer_opt_in"}
UNRES={"subject","artifact_pair","reason","required_evidence","blocking"}
ART_KINDS={"execution_log","proof_certificate","native_bundle","audit","migration_execution","other"}
EDGE_KINDS={"content_identity","independent_recomputation","proof_certificate_binding","finite_execution_observation","producer_declared_correspondence","assumed_correspondence","audit_finding_reference","migration_candidate_reference","unsupported","not_established"}
EST={"established","not_established","producer_declared","assumed","unsupported"}
TAX={"content_identity","semantic_equality","translation_validation","finite_observation","producer_declared","assumed_correspondence","unsupported"}

def sha(p): b=p.read_bytes(); return hashlib.sha256(b).hexdigest(),len(b)
def exact(obj,keys,label,problems):
    if not isinstance(obj,dict) or set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
    return True

def artifact_read_closure(root,rel):
    """Canonical pre-read closure for one artifact pin path: strict lexical
    relpath plus pin_read_problems carrier closure (symlink/non-regular/
    parent/escape refusal). Returns the problem list — non-empty means the
    target must never be opened. Absence yields no closure problem here;
    absence is the caller's ordinary evidence semantics."""
    if not isinstance(rel,str): return ['artifact pin path is not a string']
    if strict_relpath(rel) is None: return ['artifact pin path is not a strict contained POSIX relpath']
    return pin_read_problems(root,rel)

def artifact(path,kind,artifact_id,schema):
    # Builder mode: artifact() reads vendored evidence bytes to compute the
    # pin triples baked into generated join artifacts. The read is closed the
    # same way as validator mode — a symlinked/non-regular carrier hard-stops
    # the build with zero bytes read rather than pinning outside bytes.
    closure=artifact_read_closure(Path('.'),path)
    if closure: raise ValueError('builder artifact read closure — zero bytes read: '+'; '.join(closure[:3]))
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
            # Validator mode: the artifact pin path is document-controlled
            # input resolved lexically inside root — never .resolve()-erased.
            # Closure failure (non-string/absolute/traversal/backslash/dot,
            # symlinked parent or target, non-regular carrier, escape) means
            # the entry is never opened; the surface stays the legacy
            # ordinary validation problem.
            closure=artifact_read_closure(root,a["path"])
            if isinstance(a["path"],str) and not closure:
                missing = not (root/a["path"]).is_file()
            else:
                missing = True
            if closure or missing:
                problems.append(f"artifacts[{i}]: missing or unsafe path")
            else:
                h,n=sha(root/a["path"])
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
        if e["taxonomy"] not in TAX: problems.append(f"edges[{i}]: unknown taxonomy")
        if e["establishment"] not in EST: problems.append(f"edges[{i}]: unknown establishment")
        if e["taxonomy"] in {"semantic_equality","translation_validation"}: problems.append(f"edges[{i}]: semantic equality/translation validation taxonomy requires separate explicit evidence lane")
        if e["edge_kind"]=="independent_recomputation" and e["taxonomy"]!="finite_observation": problems.append(f"edges[{i}]: independent recomputation taxonomy mismatch")
        if e["edge_kind"] in {"producer_declared_correspondence","audit_finding_reference","migration_candidate_reference"} and e["taxonomy"]!="producer_declared": problems.append(f"edges[{i}]: producer-declared taxonomy mismatch")
        if e["edge_kind"]=="assumed_correspondence" and e["taxonomy"]!="assumed_correspondence": problems.append(f"edges[{i}]: assumed taxonomy mismatch")
        if e["edge_kind"] in {"unsupported","proof_certificate_binding"} and e["establishment"] in {"unsupported","not_established"} and e["taxonomy"]!="unsupported": problems.append(f"edges[{i}]: unsupported taxonomy mismatch")
        for key in ["from_artifact","to_artifact"]:
            if e[key] is not None and e[key] not in artids: problems.append(f"edges[{i}]: missing {key} reference")
        if e["subject"] is not None and e["subject"] not in subids: problems.append(f"edges[{i}]: missing subject reference")
        if not isinstance(e["evidence"],list) or any(x not in artids for x in e["evidence"] if isinstance(x,str)): problems.append(f"edges[{i}]: bad evidence references")
        if e["edge_kind"]=="assumed_correspondence" and e["consumer_opt_in"] is not True: problems.append(f"edges[{i}]: assumed correspondence lacks consumer opt-in")
    for i,u in enumerate(doc["unresolved"]):
        if exact(u,UNRES,f"unresolved[{i}]",problems):
            if u["subject"] is not None and u["subject"] not in subids: problems.append(f"unresolved[{i}]: missing subject")
            if not isinstance(u["artifact_pair"],list) or len(u["artifact_pair"])!=2 or any(x not in artids for x in u["artifact_pair"]): problems.append(f"unresolved[{i}]: bad artifact pair")
    return out(problems,doc)

def inventory(doc):
    edges=doc.get("edges",[]) if isinstance(doc,dict) else []
    unresolved=doc.get("unresolved",[]) if isinstance(doc,dict) else []
    counts={x:sum(1 for e in edges if isinstance(e,dict) and e.get("establishment")==x) for x in sorted(EST)}
    blocking=sum(1 for u in unresolved if isinstance(u,dict) and u.get("blocking") is True)
    denom=len(edges)+len(unresolved)
    counts.update({"edges":len(edges),"unresolved":len(unresolved),"blocking_unresolved":blocking,"blocking_unresolved_rate":blocking/denom if denom else None})
    return counts

def out(problems,doc=None): return {"schema":"mumei-audit-consumer-pilot.evidence-join-validation/v0","outcome":"verified" if not problems else "not_established","problems":problems,"inventory":inventory(doc or {}),"boundary":"evidence linkage structure only; never correctness or semantic equivalence"}

def build_examples(root=Path('.')):
    joins=[]
    native=[artifact('evidence/native-object-acceptance/bundle/proof-cert.json','proof_certificate','proof-cert','unversioned-proof-cert'),artifact('evidence/native-object-acceptance/bundle/native-bundle.json','native_bundle','native-bundle','mumei.native-module-bundle/v2')]
    joins.append({"schema":"mumei-audit-consumer-pilot.evidence-join/v0","join_id":"native-object-acceptance-v0","created_at":"2026-12-05T00:00:00Z","subjects":[],"artifacts":native,"edges":[{"edge_id":"e1","from_artifact":"proof-cert","to_artifact":"native-bundle","subject":None,"edge_kind":"proof_certificate_binding","taxonomy":"unsupported","establishment":"not_established","evidence":["proof-cert","native-bundle"],"notes":"artifact bytes are digest-pinned, but no execution-log or atom-to-object join key establishes the chain edge","consumer_opt_in":False}],"unresolved":[{"subject":None,"artifact_pair":["proof-cert","native-bundle"],"reason":"complete execution-log/certificate/native join key absent","required_evidence":["execution log bytes","certificate atom to native object join key"],"blocking":True}],"boundary":"evidence linkage only"})
    auditp='evidence/t7-third-execution/raw/audit-artifact/audit.json'; migp='evidence/t7-third-execution/raw/audit-artifact/migration-execution/migration_execution.json'
    migart=[artifact(auditp,'audit','audit','unversioned-audit'),artifact(migp,'migration_execution','migration-execution','mumei.migration-execution/v1')]
    joins.append({"schema":"mumei-audit-consumer-pilot.evidence-join/v0","join_id":"t7-third-audit-migration-v0","created_at":"2026-12-05T00:00:00Z","subjects":[],"artifacts":migart,"edges":[{"edge_id":"e1","from_artifact":"migration-execution","to_artifact":"audit","subject":None,"edge_kind":"audit_finding_reference","taxonomy":"producer_declared","establishment":"producer_declared","evidence":["migration-execution"],"notes":"migration execution embeds producer-declared audit summary; this is not independent recomputation","consumer_opt_in":False}],"unresolved":[{"subject":None,"artifact_pair":["audit","migration-execution"],"reason":"execution log and certificate chain absent from this artifact pair","required_evidence":["execution log bytes","proof certificate bytes","explicit chain join key"],"blocking":True}],"boundary":"evidence linkage only"})
    return joins

def optional_present(root,rel):
    """Inclusion test for optional fixed builder artifact candidates. The
    candidate path itself is compile-time fixed — only its presence is
    optional. A present-but-contaminated candidate (FIFO/socket/device,
    dangling or victim symlink, non-regular carrier) is NEVER ordinary
    absence: skipping it would silently downgrade the evidence composition
    from the fixed set to a smaller one. Closure therefore runs before the
    existence test — non-empty closure hard-stops the build; closure-empty
    true absence remains the ordinary skip."""
    closure=artifact_read_closure(Path(root),rel)
    if closure:
        raise ValueError('builder optional artifact closure — zero silent downgrade: '+'; '.join(closure[:3]))
    return (Path(root)/rel).is_file()

def build_round7_real(root=Path('.')):
    joins=[]
    shared=artifact('evidence/iteration2-real-bundles/round7/round7-measurement-report.md','other','shared-measurement-report','unversioned-markdown-report')
    for lane in ('protection','naturalistic'):
        base=Path('evidence/iteration2-real-bundles/round7')/lane
        arts=[artifact(str(base/'plan.json'),'other','plan','mumei-demo.iteration2-evaluation-plan/v2'),artifact(str(base/'generation_evidence.json'),'other','generation-evidence','mumei-demo.iteration2-generation-evidence/v0'),artifact(str(base/'candidates/manifest.json'),'other','candidates-manifest','mumei-demo.iteration2-candidate-manifest/v0'),shared]
        for name in ('stage0-result.json','stage1-result.json','stage2-result.json','stage3-result.json','stage5-result.json','exact-executor-replay-result.json'):
            arts.append(artifact(str(base/'consumer_verification'/name),'other',name[:-5],'consumer-validation-result'))
        reports=[]
        for cohort in ('training','held_out','auxiliary','confirmatory'):
            rp=base/f'report.{cohort}.json'
            if optional_present(root,str(rp)):
                aid=f'report-{cohort}' ; arts.append(artifact(str(rp),'other',aid,'mumei-demo.iteration2-measurement-report/v1'));reports.append((aid,cohort))
        edges=[
          {"edge_id":"e-plan-manifest","from_artifact":"plan","to_artifact":"candidates-manifest","subject":"lane","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":["plan","candidates-manifest","stage1-result"],"notes":"stage1 replays refusal-aware exact lane coverage from vendored bytes; structural linkage only","consumer_opt_in":False},
          {"edge_id":"e-generation-manifest","from_artifact":"generation-evidence","to_artifact":"candidates-manifest","subject":"lane","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":["generation-evidence","candidates-manifest","stage1-result"],"notes":"stage1 rechecks generation/manifest digest and coverage structure, never candidate quality","consumer_opt_in":False}
        ]
        for aid,cohort in reports:
            edges.append({"edge_id":f"e-manifest-{cohort}","from_artifact":"candidates-manifest","to_artifact":aid,"subject":"lane","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":["candidates-manifest",aid,"stage3-result"],"notes":"stage3 reconstructs digest-pinned report rows mechanically; no correctness claim","consumer_opt_in":False})
            edges.append({"edge_id":f"e-{cohort}-shared-report","from_artifact":aid,"to_artifact":"shared-measurement-report","subject":"lane","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":[aid,"shared-measurement-report","stage5-result"],"notes":"stage5 checks lane-scoped markdown distribution/retention/refusal statements against rows","consumer_opt_in":False})
        unresolved=[
          {"subject":"lane","artifact_pair":["candidates-manifest","exact-executor-replay-result"],"reason":"fresh exact-executor replay cannot be re-executed from consumer-vendored bytes because replay sidecar and executor bytes are absent","required_evidence":["replay sidecar bytes","executor bytes","digest-pinned invocation environment"],"blocking":True},
          {"subject":"lane","artifact_pair":["generation-evidence","shared-measurement-report"],"reason":"no execution-log stream joins generation/measurement artifacts as a complete causal evidence chain","required_evidence":["execution log bytes","explicit event-to-artifact join keys"],"blocking":True}
        ]
        joins.append({"schema":"mumei-audit-consumer-pilot.evidence-join/v0","join_id":f"round7-{lane}-real-v0","created_at":"2026-12-06T00:00:00Z","subjects":[{"subject_id":"lane","kind":"measurement_lane","identity":f"round-7 {lane}"}],"artifacts":arts,"edges":edges,"unresolved":unresolved,"boundary":"evidence linkage only"})
    return joins

def build_rounds456_real(root=Path('.')):
    joins=[]
    for rnd in (4,5,6):
        base=Path(f'evidence/iteration2-real-bundles/round{rnd}')
        arts=[artifact(str(base/'plan.json'),'other','plan','mumei-demo.iteration2-evaluation-plan/v2'),artifact(str(base/'generation_evidence.json'),'other','generation-evidence','mumei-demo.iteration2-generation-evidence/v0'),artifact(str(base/'candidates/manifest.json'),'other','candidates-manifest','mumei-demo.iteration2-candidate-manifest/v0')]
        stage_candidates=('stage0-result.json','stage1-result.json','stage2-result.json','stage3-result.json','stage5-result.json','measurement-replay-stage0-result.json','measurement-replay-stage1-result.json','measurement-replay-stage2-result.json','measurement-replay-stage3-result.json','measurement-replay-stage5-result.json','exact-executor-replay-result.json','replay-sidecar-v1-manifest.json','round3-measurement-report-source.json')
        stage_ids={}
        for name in stage_candidates:
            p=base/'consumer_verification'/name
            if optional_present(root,str(p)):
                aid=name[:-5].replace('measurement-replay-','')
                stage_ids[name]=aid
                arts.append(artifact(str(p),'other',aid,'consumer-validation-result'))
        reports=[]
        for cohort in ('training','held_out','auxiliary','confirmatory'):
            rp=base/f'report.{cohort}.json'
            if optional_present(root,str(rp)):
                aid=f'report-{cohort}';arts.append(artifact(str(rp),'other',aid,'mumei-demo.iteration2-measurement-report/v1'));reports.append((aid,cohort))
        s1=stage_ids.get('stage1-result.json') or stage_ids.get('measurement-replay-stage1-result.json')
        s3=stage_ids.get('stage3-result.json') or stage_ids.get('measurement-replay-stage3-result.json')
        edges=[
          {"edge_id":"e-plan-manifest","from_artifact":"plan","to_artifact":"candidates-manifest","subject":"round","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":["plan","candidates-manifest",s1],"notes":"stage1 replays refusal-aware exact coverage from vendored bytes; structural linkage only","consumer_opt_in":False},
          {"edge_id":"e-generation-manifest","from_artifact":"generation-evidence","to_artifact":"candidates-manifest","subject":"round","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":["generation-evidence","candidates-manifest",s1],"notes":"stage1 rechecks generation/manifest digest and coverage structure, never candidate quality","consumer_opt_in":False}
        ]
        for aid,cohort in reports:
            edges.append({"edge_id":f"e-manifest-{cohort}","from_artifact":"candidates-manifest","to_artifact":aid,"subject":"round","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":["candidates-manifest",aid,s3],"notes":"stage3 reconstructs digest-pinned report rows mechanically; no correctness claim","consumer_opt_in":False})
        unresolved=[
          {"subject":"round","artifact_pair":["candidates-manifest","exact-executor-replay-result"],"reason":"fresh exact-executor replay cannot be re-executed from consumer-vendored bytes because complete replay sidecar/executor environment is absent; round-5/6 use reconstructed or post-fix pins where present rather than rewritten history","required_evidence":["complete replay sidecar bytes","executor bytes","digest-pinned invocation environment"],"blocking":True},
          {"subject":"round","artifact_pair":["generation-evidence",reports[0][0] if reports else "candidates-manifest"],"reason":"no execution-log stream joins generation/measurement artifacts as a complete causal evidence chain","required_evidence":["execution log bytes","explicit event-to-artifact join keys"],"blocking":True}
        ]
        joins.append({"schema":"mumei-audit-consumer-pilot.evidence-join/v0","join_id":f"round{rnd}-real-v0","created_at":"2026-12-06T00:00:00Z","subjects":[{"subject_id":"round","kind":"measurement_round","identity":f"round-{rnd}"}],"artifacts":arts,"edges":edges,"unresolved":unresolved,"boundary":"evidence linkage only"})
    return joins

def build_machine_tv_real(root=Path('.')):
    return build_machine_tv_specimen(root,'','producer-instruction-stream.json','f76c3bc3c2981ba7610ffb440e94f8a17b23a386f3e28bd955a9469afe2efb59','pilot-2-add')

def build_machine_tv_specimen(root,slug,filename,digest,identity):
    prefix=f'-{slug}' if slug else ''
    stream_path=f'evidence/machine-tv/{filename}'
    object_path=f'evidence/machine-tv/objects/{digest}.o'
    interface_path=f'evidence/machine-tv-instruction-stream-interface/v0{prefix}.json'
    validation_path=f'evidence/machine-tv-instruction-stream-interface/v0{prefix}-validation.json'
    arts=[artifact(stream_path,'other','machine-tv-producer-stream','machine-tv-instruction-stream/v0'),artifact(object_path,'other','machine-tv-object-bytes','compiled-object-bytes'),artifact(interface_path,'other','machine-tv-interface-record','mumei-audit-consumer-pilot.machine-tv-instruction-stream-interface/v0'),artifact(validation_path,'other','machine-tv-interface-validation','mumei-audit-consumer-pilot.machine-tv-instruction-stream-interface-validation/v0')]
    edges=[{"edge_id":"e-producer-interface","from_artifact":"machine-tv-producer-stream","to_artifact":"machine-tv-interface-validation","subject":"machine-tv-pilot","edge_kind":"independent_recomputation","taxonomy":"finite_observation","establishment":"established","evidence":["machine-tv-producer-stream","machine-tv-object-bytes","machine-tv-interface-record","machine-tv-interface-validation"],"notes":"consumer validator recomputes artifact digest, strict schema shape, contiguous byte-window reconstruction, object-bytes digest, and boundary text from vendored bytes; byte transcription structure only","consumer_opt_in":False}]
    return {"schema":"mumei-audit-consumer-pilot.evidence-join/v0","join_id":f"machine-tv-instruction-stream{prefix}-v0","created_at":"2026-12-06T00:00:00Z","subjects":[{"subject_id":"machine-tv-pilot","kind":"machine_tv_instruction_stream","identity":identity}],"artifacts":arts,"edges":edges,"unresolved":[],"boundary":"evidence linkage only"}

def build_machine_tv_multi_real(root=Path('.')):
    return [build_machine_tv_real(root),build_machine_tv_specimen(root,'mul','producer-instruction-stream-mul.json','fbd5148357fef7961eb3f8fe89f09022cb7b07a58c419dc98759d2e24aaecb6d','pilot-2-mul'),build_machine_tv_specimen(root,'max','producer-instruction-stream-max.json','7f1f5136a6124573dd12188518f72f21af5eef8a57bc0e4d3568739ab76e61c0','pilot-2-max'),build_machine_tv_specimen(root,'load','producer-instruction-stream-load.json','3e967a51dd00969b9cd17f148874276db5275bd2e927d4c5a34d6d6f528220b5','pilot-2-load')]

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('mode',choices=['validate','build-examples']); ap.add_argument('path',nargs='?',type=Path); a=ap.parse_args()
    if a.mode=='validate': print(json.dumps(validate(json.loads(a.path.read_text()),a.path.parent),sort_keys=True))
    else:
        outdir=Path('evidence/evidence-join'); outdir.mkdir(parents=True,exist_ok=True)
        js=build_examples()+build_round7_real()+build_rounds456_real()+build_machine_tv_multi_real()
        for j in js: (outdir/f"{j['join_id']}.json").write_text(json.dumps(j,sort_keys=True,indent=2)+"\n")
        print(json.dumps({'written':len(js)},sort_keys=True))
if __name__=='__main__': main()
