import copy,json,tempfile
from pathlib import Path
import scripts.validate_specimen1713_recheck as v
ROOT=Path(__file__).resolve().parents[1];A=ROOT/'metrics/specimen-1713-recheck/v0.json'
def metric():return json.loads(A.read_text())
def validate(x):return v.validate(ROOT,A.parent/'tmp.json') if False else v.validate(ROOT,A)
def mutation(key,value):
 x=metric();x['inventory'][key]=value
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'mutation.json';p.write_text(json.dumps(x,sort_keys=True));return v.validate(ROOT,p)
def test_golden_verified():assert validate(metric())['outcome']=='verified'
def test_115_internal_entries():assert metric()['inventory']['internal_entries']==115
def test_16_specimens():assert metric()['inventory']['specimen_count']==16 and len(metric()['rows'])==16
def test_total_50_of_171():assert (metric()['inventory']['detected_total'],metric()['inventory']['defect_total'])==(50,171)
def test_go02_row():assert metric()['rows']['go-02-logscan-cli']['detected']==4 and metric()['rows']['go-02-logscan-cli']['total']==10 and metric()['rows']['go-02-logscan-cli']['fixed_false_alarms']==0
def test_sol01_fixed_false_alarm():assert metric()['rows']['sol-01-token-vault']['fixed_false_alarms']==1
def test_all_rows_recompute():assert all(r['counts_recompute'] and r['fixed_counts_recompute'] and r['audit_exit_zero'] for r in metric()['rows'].values())
def test_runlog_and_table():assert metric()['inventory']['runlog_match'] and metric()['inventory']['table_match']
def test_detected_total_mutation_rejected():assert mutation('detected_total',49)['outcome']=='not_established'
def test_internal_entries_mutation_rejected():assert mutation('internal_entries',114)['outcome']=='not_established'
def test_table_match_mutation_rejected():assert mutation('table_match',False)['outcome']=='not_established'
def test_runlog_match_mutation_rejected():assert mutation('runlog_match',False)['outcome']=='not_established'
