import json
from pathlib import Path
from scripts.validate_round7_lane_evidence import validate

def sha(ch): return ch*64

def fixture(root):
 lanes=[
  {"lane_id":"protection","measurement_label":"instruction_compliance","guidance_sha256":sha('a'),"row_count":2},
  {"lane_id":"measurement","measurement_label":"natural_tendency","guidance_sha256":sha('b'),"row_count":2}]
 rows=[]
 for lane in lanes:
  rows += [{"lane_id":lane["lane_id"],"row_id":f"PY01-D01/run{i}"} for i in range(1,3)]
 plan={"schema":"mumei-audit-consumer-pilot.round7-lane-plan/v0","lanes":lanes,"rows":rows}
 mrows=[]
 for row in rows:
  adopted=not (row["lane_id"]=="measurement" and row["row_id"].endswith("run2"))
  mrows.append({"lane_id":row["lane_id"],"row_id":row["row_id"],"status":"adopted" if adopted else "generation_refused","candidate_sha256":sha('c') if adopted else None})
 manifest={"schema":"mumei-audit-consumer-pilot.round7-lane-manifest/v0","rows":mrows}
 report={"schema":"mumei-audit-consumer-pilot.round7-lane-report/v0","lane_results":[
  {"lane_id":"protection","measurement_label":"instruction_compliance","adopted_count":2,"generation_refused_count":0,"measured_count":2,"denominator":2,"tier_counts":{"none":2}},
  {"lane_id":"measurement","measurement_label":"natural_tendency","adopted_count":1,"generation_refused_count":1,"measured_count":1,"denominator":2,"tier_counts":{"none":1}}],"pooled_estimand":None}
 for name,obj in [("lane-plan.json",plan),("lane-manifest.json",manifest),("lane-report.json",report)]: (root/name).write_text(json.dumps(obj)+"\n")
 return plan,manifest,report

def mutate(root,name,fn):
 p=root/name; obj=json.loads(p.read_text()); fn(obj); p.write_text(json.dumps(obj)+"\n")

def test_valid_fixture_verified(tmp_path):
 fixture(tmp_path); r=validate(tmp_path); assert r["outcome"]=="verified",r

def test_missing_lane_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-plan.json",lambda o:o["lanes"].pop())
 assert validate(tmp_path)["outcome"]=="not_established"

def test_unknown_lane_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-plan.json",lambda o:o["lanes"][0].update(lane_id="auxiliary"))
 assert any("unknown lane_id" in x for x in validate(tmp_path)["problems"])

def test_lane_measurement_label_mismatch_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-plan.json",lambda o:o["lanes"][0].update(measurement_label="natural_tendency"))
 assert any("measurement_label" in x for x in validate(tmp_path)["problems"])

def test_row_collision_across_lanes_accepted_when_lane_qualified(tmp_path):
 fixture(tmp_path)
 # The same row_id may occur in both lanes only because every row carries explicit lane identity.
 assert validate(tmp_path)["outcome"]=="verified"

def test_missing_lane_identity_rejected(tmp_path):
 fixture(tmp_path)
 def drop(o):
  for row in o["rows"]: row.pop("lane_id")
 mutate(tmp_path,"lane-plan.json",drop)
 assert any("exact keys" in x for x in validate(tmp_path)["problems"])

def test_missing_manifest_row_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-manifest.json",lambda o:o["rows"].pop())
 assert any("exact coverage mismatch" in x for x in validate(tmp_path)["problems"])

def test_duplicate_manifest_row_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-manifest.json",lambda o:o["rows"].append(dict(o["rows"][0])))
 assert any("duplicate lane-qualified row" in x for x in validate(tmp_path)["problems"])

def test_outside_plan_row_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-manifest.json",lambda o:o["rows"][0].update(row_id="PY99-D99/run9"))
 assert any("outside frozen plan" in x for x in validate(tmp_path)["problems"])

def test_refused_row_with_candidate_rejected(tmp_path):
 fixture(tmp_path)
 def change(o):
  for row in o["rows"]:
   if row["status"]=="generation_refused": row["candidate_sha256"]=sha('d')
 mutate(tmp_path,"lane-manifest.json",change)
 assert any("refused row" in x for x in validate(tmp_path)["problems"])

def test_adopted_row_without_digest_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-manifest.json",lambda o:o["rows"][0].update(candidate_sha256=None))
 assert any("adopted row requires" in x for x in validate(tmp_path)["problems"])

def test_unpre_registered_pooled_estimand_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-report.json",lambda o:o.update(pooled_estimand={"pre_registered":False,"label":"aggregate"}))
 assert any("pooled estimand" in x for x in validate(tmp_path)["problems"])

def test_report_count_mismatch_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-report.json",lambda o:o["lane_results"][0].update(adopted_count=1))
 assert any("counts do not match" in x for x in validate(tmp_path)["problems"])

def test_report_denominator_mismatch_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-report.json",lambda o:o["lane_results"][0].update(denominator=87))
 assert any("denominator" in x for x in validate(tmp_path)["problems"])

def test_report_label_mismatch_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-report.json",lambda o:o["lane_results"][0].update(measurement_label="natural_tendency"))
 assert any("measurement label" in x for x in validate(tmp_path)["problems"])

def test_measured_count_over_adopted_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-report.json",lambda o:o["lane_results"][0].update(measured_count=3))
 assert any("measured_count exceeds" in x for x in validate(tmp_path)["problems"])

def test_duplicate_report_lane_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-report.json",lambda o:o["lane_results"][1].update(lane_id="protection"))
 assert any("duplicate lane section" in x or "exactly once" in x for x in validate(tmp_path)["problems"])

def test_exact_keys_rejected(tmp_path):
 fixture(tmp_path); mutate(tmp_path,"lane-report.json",lambda o:o.update(global_denominator=4))
 assert any("exact keys" in x for x in validate(tmp_path)["problems"])

def test_strict_json_duplicate_key_rejected(tmp_path):
 fixture(tmp_path); (tmp_path/"lane-plan.json").write_text('{"schema":"x","schema":"x","lanes":[],"rows":[]}')
 assert validate(tmp_path)["outcome"]=="not_established"
