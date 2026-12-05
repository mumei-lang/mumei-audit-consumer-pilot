#!/usr/bin/env python3
"""Capture GitHub Actions weekly-lane run metadata into the observation layout.

This is capture machinery only. It does not execute or score a weekly lane.
"""
import argparse, base64, hashlib, json, subprocess
from datetime import datetime, timezone
from pathlib import Path

def gh_json(args):
    return json.loads(subprocess.check_output(["gh","api",*args],text=True))

def write_json(root,name,obj):
    p=root/name; p.write_text(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n"); return p

def manifest(root,observation_id):
    files=[]
    for p in sorted(root.glob("*.json")):
        if p.name=="capture-manifest.json": continue
        b=p.read_bytes(); files.append({"path":p.name,"sha256":hashlib.sha256(b).hexdigest(),"byte_count":len(b)})
    obj={"schema":"mumei-audit-consumer-pilot.weekly-observation-capture/v0","observation_id":observation_id,"captured_at":datetime.now(timezone.utc).isoformat(),"files":files}
    write_json(root,"capture-manifest.json",obj)

def capture(repo,run_id,out):
    out.mkdir(parents=True,exist_ok=True)
    run=gh_json([f"repos/{repo}/actions/runs/{run_id}"])
    jobs=gh_json([f"repos/{repo}/actions/runs/{run_id}/jobs"])
    normalized={"run_id":run_id,"name":run.get("name"),"path":run.get("path"),"head_sha":run.get("head_sha"),"event":run.get("event"),"status":run.get("status"),"conclusion":run.get("conclusion"),"created_at":run.get("created_at"),"updated_at":run.get("updated_at"),"html_url":run.get("html_url")}
    write_json(out,"workflow-run.json",normalized)
    write_json(out,"jobs.json",{"jobs":[{"id":j.get("id"),"name":j.get("name"),"status":j.get("status"),"conclusion":j.get("conclusion"),"started_at":j.get("started_at"),"completed_at":j.get("completed_at")} for j in jobs.get("jobs",[])]})
    path=run.get("path"); sha=run.get("head_sha")
    if path and sha:
        content=gh_json([f"repos/{repo}/contents/{path}?ref={sha}"])
        raw=base64.b64decode(content.get("content",""))
        (out/"workflow.yml").write_bytes(raw)
    artifacts=gh_json([f"repos/{repo}/actions/runs/{run_id}/artifacts"])
    write_json(out,"artifact-inventory.json",{"artifacts":[{"id":x.get("id"),"name":x.get("name"),"size_in_bytes":x.get("size_in_bytes"),"expired":x.get("expired")} for x in artifacts.get("artifacts",[])],"note":"artifact bytes are not downloaded by this metadata collector"})

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("repo"); ap.add_argument("run_id",type=int); ap.add_argument("out",type=Path); ap.add_argument("--observation-id",required=True); a=ap.parse_args()
    capture(a.repo,a.run_id,a.out); manifest(a.out,a.observation_id)

if __name__=="__main__": main()
