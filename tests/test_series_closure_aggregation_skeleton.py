from pathlib import Path
import json
def test_skeleton_records_inventory_and_boundary():
 t=Path('docs/analysis/2026-12-06-series-closure-aggregation-skeleton.md').read_text()
 for s in ['38 independent-recomputation','10 blocking links','[4,4,3]','[5,4,4]','not correctness','execution-log bytes']:assert s in t
 m=json.loads(Path('metrics/evidence-join-longitudinal/v0.json').read_text());assert len(m['rows'])==9;assert sum(r['blocking_unresolved'] for r in m['rows'])==10
