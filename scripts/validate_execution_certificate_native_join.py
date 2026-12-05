#!/usr/bin/env python3
"""Fail-closed validator for execution/certificate/native join bridge artifacts."""
import argparse,json
from pathlib import Path

SCHEMA="mumei-audit-consumer-pilot.execution-certificate-native-join/v0"
TOP={"schema","row_id","iteration","certificate","native","join_classes","boundary"}
ITER={"candidate_artifact_sha256","candidate_mm_sha256","frozen_plan_digest","bundle_sha256","sidecar_sha256"}
CERT={"certificate_sha256","certificate_hash_field","atom_content_hashes","source_file_sha256","z3_version"}
NATIVE={"build_id","llvm_sha256","object_sha256","evidence_fingerprint"}
CLASSES={"row-internal","certificate-source","runtime-environment","native-artifact"}

def strict(path,problems):
 def hook(pairs):
  out={}
  for k,v in pairs:
   if k in out: raise ValueError("duplicate key")
   out[k]=v
  return out
 try: return json.loads(path.read_text(),object_pairs_hook=hook)
 except Exception: problems.append("artifact unreadable strict json"); return None

def exact(obj,keys,label,problems):
 if not isinstance(obj,dict): problems.append(f"{label}: object required"); return False
 if set(obj)!=keys: problems.append(f"{label}: exact keys violation"); return False
 return True

def sha(x): return isinstance(x,str) and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def nullable_sha(x): return x is None or sha(x)
def nullable_text(x): return x is None or (isinstance(x,str) and bool(x))

def validate(path:Path):
 problems=[]; obj=strict(path,problems)
 if obj is not None and exact(obj,TOP,"artifact",problems):
  if obj["schema"]!=SCHEMA: problems.append("schema mismatch")
  if not isinstance(obj["row_id"],str) or not obj["row_id"]: problems.append("row_id required")
  iteration=obj["iteration"]; certificate=obj["certificate"]; native=obj["native"]
  if exact(iteration,ITER,"iteration",problems):
   for key in ITER:
    if not nullable_sha(iteration[key]): problems.append(f"iteration.{key}: null or lowercase sha256 required")
   if all(iteration[key] is None for key in ITER): problems.append("iteration: at least one digest must be present")
  if exact(certificate,CERT,"certificate",problems):
   if not nullable_sha(certificate["certificate_sha256"]): problems.append("certificate.certificate_sha256: null or sha256 required")
   if not nullable_text(certificate["certificate_hash_field"]): problems.append("certificate.certificate_hash_field: null or text required")
   if not isinstance(certificate["atom_content_hashes"],dict): problems.append("certificate.atom_content_hashes: object required")
   elif any(not isinstance(k,str) or not k or not isinstance(v,str) or not v for k,v in certificate["atom_content_hashes"].items()): problems.append("certificate.atom_content_hashes entries must be non-empty strings")
   if not nullable_sha(certificate["source_file_sha256"]): problems.append("certificate.source_file_sha256: null or sha256 required")
   if not nullable_text(certificate["z3_version"]): problems.append("certificate.z3_version: null or text required")
  if exact(native,NATIVE,"native",problems):
   if not nullable_text(native["build_id"]): problems.append("native.build_id: null or text required")
   for key in ("llvm_sha256","object_sha256","evidence_fingerprint"):
    if not nullable_sha(native[key]): problems.append(f"native.{key}: null or sha256 required")
  classes=obj["join_classes"]
  if not isinstance(classes,list) or not classes or any(c not in CLASSES for c in classes) or len(set(classes))!=len(classes): problems.append("join_classes: unique non-empty closed class list required")
  else:
   if "row-internal" in classes and not (isinstance(iteration,dict) and iteration.get("candidate_artifact_sha256") and (iteration.get("bundle_sha256") or iteration.get("sidecar_sha256"))): problems.append("row-internal join lacks required iteration identity keys")
   if "certificate-source" in classes and not (isinstance(iteration,dict) and isinstance(certificate,dict) and iteration.get("candidate_mm_sha256") and certificate.get("source_file_sha256")): problems.append("certificate-source join lacks source byte identity keys")
   if "runtime-environment" in classes and not (isinstance(iteration,dict) and isinstance(certificate,dict) and iteration.get("sidecar_sha256") and certificate.get("z3_version")): problems.append("runtime-environment join lacks sidecar/version identity keys")
   if "native-artifact" in classes and not (isinstance(native,dict) and (native.get("llvm_sha256") or native.get("object_sha256") or native.get("evidence_fingerprint"))): problems.append("native-artifact join lacks native identity keys")
  boundary=obj["boundary"]
  if not isinstance(boundary,str) or "join identity evidence only" not in boundary or "correctness" not in boundary: problems.append("boundary must limit artifact to join identity evidence and deny correctness evidence")
 return {"schema":"mumei-audit-consumer-pilot.execution-certificate-native-join-validation/v0","outcome":"verified" if not problems else "not_established","problems":problems,"boundary":"bridge artifact structure only; never correctness, authenticity, approval, semantic equivalence, translation correctness, defect absence, or outcome-quality evidence"}

def main():
 ap=argparse.ArgumentParser(); ap.add_argument("artifact",type=Path); a=ap.parse_args(); print(json.dumps(validate(a.artifact),sort_keys=True))
if __name__=="__main__": main()
