import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import replay_iteration2_multi_row as m

ROOT=Path(__file__).resolve().parents[1]
def test_round2_current_bundle_has_twenty_measured_rows():
 assert len(m.measured_rows(ROOT/'evidence/iteration2-real-bundles/round2'))==20
def test_missing_sidecar_coverage_is_missing_evidence(tmp_path):
 # one-entry synthetic sidecar shape is intentionally absent here: no manifest means all rows missing/not established
 result,code=m.replay(ROOT/'evidence/iteration2-real-bundles/round2',tmp_path)
 assert code==1 and result['outcome']=='not_established'
 assert any('coverage:' in p or 'sidecar:' in p for p in result['problems'])
def test_measure_row_inventory_stable():
 rows=m.measured_rows(ROOT/'evidence/iteration2-real-bundles/round2')
 assert ('PY05-D01',1) in rows and ('TS03-D09',3) in rows
