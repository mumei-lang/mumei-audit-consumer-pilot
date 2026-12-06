#!/usr/bin/env python3
"""Capture GitHub Actions weekly-lane run metadata into the observation layout.

This is capture machinery only. It does not execute or score a weekly lane.
"""
import argparse, base64, hashlib, json, subprocess, zipfile, io, stat
from datetime import datetime, timezone
from pathlib import Path

def gh_json(args):
    return json.loads(subprocess.check_output(["gh","api",*args],text=True))

def gh_bytes(args):
    return subprocess.check_output(["gh","api",*args],stderr=subprocess.DEVNULL)

def write_json(root,name,obj):
    p=root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n"); return p

def manifest(root,observation_id):
    files=[]
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        if p.name=="capture-manifest.json": continue
        b=p.read_bytes(); files.append({"path":str(p.relative_to(root)),"sha256":hashlib.sha256(b).hexdigest(),"byte_count":len(b)})
    obj={"schema":"mumei-audit-consumer-pilot.weekly-observation-capture/v0","observation_id":observation_id,"captured_at":datetime.now(timezone.utc).isoformat(),"files":files}
    write_json(root,"capture-manifest.json",obj)

MAX_ZIP_ENTRY_BYTES=64*1024*1024
MAX_ZIP_TOTAL_BYTES=256*1024*1024

def zip_inventory(root,rel,blob):
    problems=[]; entries=[]; total_uncompressed=0
    try:
        z=zipfile.ZipFile(io.BytesIO(blob))
        seen=set()
        for info in z.infolist():
            name=info.filename; mode=(info.external_attr>>16)&0xffff
            bad=[]
            if name in seen: bad.append("duplicate_name")
            seen.add(name)
            if name.startswith("/") or ".." in Path(name).parts or "\\" in name or (len(name)>1 and name[1]==":"): bad.append("unsafe_path")
            if stat.S_ISLNK(mode): bad.append("symlink")
            entry_sha=None; entry_bytes=0
            if not bad:
                if info.file_size>MAX_ZIP_ENTRY_BYTES or total_uncompressed+info.file_size>MAX_ZIP_TOTAL_BYTES:
                    bad.append("uncompressed_size_cap_exceeded")
                else:
                    h=hashlib.sha256()
                    try:
                        with z.open(info) as src:
                            while True:
                                chunk=src.read(1024*1024)
                                if not chunk: break
                                entry_bytes+=len(chunk); h.update(chunk)
                        entry_sha=h.hexdigest(); total_uncompressed+=entry_bytes
                    except (zipfile.BadZipFile,RuntimeError,OSError,EOFError):
                        bad.append("entry_unreadable")
            entries.append({"name":name,"compressed_size":info.compress_size,"uncompressed_size":info.file_size,"crc32":f"{info.CRC:08x}","sha256":entry_sha,"byte_count":entry_bytes,"problems":bad})
            problems.extend(f"{name}: {x}" for x in bad)
    except Exception as exc:
        return {"schema":"mumei-audit-consumer-pilot.weekly-artifact-zip-inventory/v0","artifact_path":rel,"classification":"structural_inventory_only","valid":False,"problems":[f"zip unreadable: {exc.__class__.__name__}"],"entries":[]}
    return {"schema":"mumei-audit-consumer-pilot.weekly-artifact-zip-inventory/v0","artifact_path":rel,"classification":"structural_inventory_only","valid":not problems,"problems":problems,"entries":entries}

def capture(repo,run_id,out):
    out.mkdir(parents=True,exist_ok=True)
    run=gh_json([f"repos/{repo}/actions/runs/{run_id}"])
    if run.get("id") != run_id:
        raise ValueError("workflow run id provenance mismatch")
    jobs=gh_json([f"repos/{repo}/actions/runs/{run_id}/jobs"])
    normalized={"repository":repo,"run_id":run.get("id"),"workflow_id":run.get("workflow_id"),"run_number":run.get("run_number"),"run_attempt":run.get("run_attempt"),"name":run.get("name"),"path":run.get("path"),"head_sha":run.get("head_sha"),"event":run.get("event"),"status":run.get("status"),"conclusion":run.get("conclusion"),"created_at":run.get("created_at"),"updated_at":run.get("updated_at"),"html_url":run.get("html_url")}
    write_json(out,"workflow-run.json",normalized)
    write_json(out,"jobs.json",{"jobs":[{"id":j.get("id"),"name":j.get("name"),"status":j.get("status"),"conclusion":j.get("conclusion"),"started_at":j.get("started_at"),"completed_at":j.get("completed_at")} for j in jobs.get("jobs",[])]})
    path=run.get("path"); sha=run.get("head_sha")
    if not path or not sha:
        raise ValueError("workflow path or head sha missing; cannot pin workflow bytes")
    content=gh_json([f"repos/{repo}/contents/{path}?ref={sha}"])
    raw=base64.b64decode(content.get("content",""))
    (out/"workflow.yml").write_bytes(raw)
    artifacts=gh_json([f"repos/{repo}/actions/runs/{run_id}/artifacts"])
    entries=[]
    for x in artifacts.get("artifacts",[]):
        entry={"id":x.get("id"),"name":x.get("name"),"size_in_bytes":x.get("size_in_bytes"),"expired":x.get("expired")}
        if x.get("id") and not x.get("expired"):
            try:
                blob=gh_bytes([f"repos/{repo}/actions/artifacts/{x.get('id')}/zip"])
                safe=''.join(c if c.isalnum() or c in '._-' else '-' for c in str(x.get('name') or 'artifact'))
                rel=f"artifacts/{x.get('id')}-{safe}.zip"
                target=out/rel; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(blob)
                entry.update({"path":rel,"sha256":hashlib.sha256(blob).hexdigest(),"byte_count":len(blob)})
                inv=zip_inventory(out,rel,blob)
                invrel=f"artifact-inventories/{x.get('id')}-{safe}.json"
                write_json(out,invrel,inv)
                entry["inventory_path"]=invrel
            except (subprocess.CalledProcessError,OSError):
                entry["download_error"]="artifact zip unavailable"
        entries.append(entry)
    write_json(out,"artifact-inventory.json",{"artifacts":entries,"note":"non-expired artifact zip bytes are digest-pinned when downloadable; zips are never extracted"})
    try:
        logs=gh_bytes([f"repos/{repo}/actions/runs/{run_id}/logs"])
        (out/"logs.zip").write_bytes(logs)
        write_json(out,"logs-capture.json",{"schema":"mumei-audit-consumer-pilot.weekly-log-capture/v0","run_id":run_id,"captured_at":datetime.now(timezone.utc).isoformat(),"sha256":hashlib.sha256(logs).hexdigest(),"byte_count":len(logs)})
    except (subprocess.CalledProcessError,OSError):
        write_json(out,"logs-capture.json",{"schema":"mumei-audit-consumer-pilot.weekly-log-capture/v0","run_id":run_id,"captured_at":datetime.now(timezone.utc).isoformat(),"capture_problem":"log bytes unavailable"})

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("repo"); ap.add_argument("run_id",type=int); ap.add_argument("out",type=Path); ap.add_argument("--observation-id",required=True); ap.add_argument("--manifest-only",action="store_true"); a=ap.parse_args()
    if not a.manifest_only: capture(a.repo,a.run_id,a.out)
    manifest(a.out,a.observation_id)

if __name__=="__main__": main()
