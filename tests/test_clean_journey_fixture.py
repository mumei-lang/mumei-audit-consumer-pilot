import json
from pathlib import Path
from scripts.validate_clean_journey_fixture import validate

ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/"fixtures/t7-fifth-real-compat/fixture.json"

def load(): return json.loads(FIXTURE.read_text())

def test_committed_fixture_verified():
 r=validate(ROOT,FIXTURE); assert r["outcome"]=="verified",r

def variant(tmp_path,fn):
 obj=load(); fn(obj); p=tmp_path/"fixture.json"; p.write_text(json.dumps(obj)+"\n"); return validate(ROOT,p)

def test_real_compat_cannot_be_clean(tmp_path):
 r=variant(tmp_path,lambda o:o.update(cleanliness="clean")); assert r["outcome"]=="not_established"

def test_exact_keys_enforced(tmp_path):
 r=variant(tmp_path,lambda o:o.update(extra=True)); assert any("exact keys" in x for x in r["problems"])

def test_unknown_family_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o.update(fixture_family="clean")); assert any("unknown fixture_family" in x for x in r["problems"])

def test_unknown_criterion_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o["established_criteria"].append("C9")); assert any("unknown criterion" in x for x in r["problems"])

def test_criterion_overlap_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o["not_measurable_criteria"].append("C1")); assert any("overlap" in x for x in r["problems"])

def test_unknown_deviation_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o["declared_deviations"].append("hidden")); assert any("unknown declared deviation" in x for x in r["problems"])

def test_required_record_removed_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o.update(required_records=[])); assert any("required_records must match" in x for x in r["problems"])

def test_noise_established_mismatch_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o["established_criteria"].remove("C1")); assert any("C1" in x for x in r["problems"])

def test_noise_not_measurable_mismatch_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o.update(not_measurable_criteria=[])); assert any("criteria coverage" in x for x in r["problems"])

def test_boundary_required(tmp_path):
 r=variant(tmp_path,lambda o:o.update(boundary="fixture")); assert any("boundary" in x for x in r["problems"])

def test_source_execution_mismatch_rejected(tmp_path):
 r=variant(tmp_path,lambda o:o.update(source_execution="t7-fourth")); assert any("source_execution" in x for x in r["problems"])
