import json,shutil
from pathlib import Path
import scripts.validate_antecedent_vacuity_recheck as v
ROOT=Path(__file__).resolve().parents[1]
def test_valid():x=v.validate(ROOT,ROOT/'metrics/antecedent-vacuity-recheck/v0.json');assert x['outcome']=='verified' and x['inventory']['rounds']==5
def test_false_positive_cases():x=v.validate(ROOT,ROOT/'metrics/antecedent-vacuity-recheck/v0.json');assert x['inventory']['false_positive_cases']==['GO01-D02','GO01-D03','GO01-D07','GO02-D03']
def test_survivor_total():x=v.validate(ROOT,ROOT/'metrics/antecedent-vacuity-recheck/v0.json');assert x['inventory']['total_antecedent_survived']==24
def test_mutation(tmp_path):
 w=tmp_path/'r';shutil.copytree(ROOT/'evidence/antecedent-vacuity-recheck',w/'evidence/antecedent-vacuity-recheck');x=json.loads((ROOT/'metrics/antecedent-vacuity-recheck/v0.json').read_text());x['rounds']['3']['known_cases']['PY03-D05']['survived']=1;o=w/'metrics/antecedent-vacuity-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x));assert v.validate(w,o/'v0.json')['problems']
def test_bool_type(tmp_path):
 w=tmp_path/'r';shutil.copytree(ROOT/'evidence/antecedent-vacuity-recheck',w/'evidence/antecedent-vacuity-recheck');x=json.loads((ROOT/'metrics/antecedent-vacuity-recheck/v0.json').read_text());x['rounds']['1']['bytes']=True;o=w/'metrics/antecedent-vacuity-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x));assert v.validate(w,o/'v0.json')['problems']
def test_duplicate_key(tmp_path):
 w=tmp_path/'r';shutil.copytree(ROOT/'evidence/antecedent-vacuity-recheck',w/'evidence/antecedent-vacuity-recheck');o=w/'metrics/antecedent-vacuity-recheck';o.mkdir(parents=True);(o/'v0.json').write_text('{"schema":1,"schema":2}');assert v.validate(w,o/'v0.json')['problems']
def test_missing_file(tmp_path):
 w=tmp_path/'r';shutil.copytree(ROOT/'evidence/antecedent-vacuity-recheck',w/'evidence/antecedent-vacuity-recheck');(w/'evidence/antecedent-vacuity-recheck/round1-armB.json').unlink();x=json.loads((ROOT/'metrics/antecedent-vacuity-recheck/v0.json').read_text());o=w/'metrics/antecedent-vacuity-recheck';o.mkdir(parents=True);(o/'v0.json').write_text(json.dumps(x));assert v.validate(w,o/'v0.json')['problems']
def test_pinlist():r=ROOT/'evidence/antecedent-vacuity-recheck';a={str(p.relative_to(r)) for p in r.rglob('*') if p.is_file() and p.name!='CONSUMER_PINLIST.sha256'};l={x.split(maxsplit=2)[2] for x in (r/'CONSUMER_PINLIST.sha256').read_text().splitlines()};assert a==l
