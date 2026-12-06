import copy
from pathlib import Path
import scripts.validate_benchmark_baseline_precheck as benchmark
import scripts.validate_lane_c_llm_remeasurement_recheck as lane_c
import scripts.validate_llm_contract_remeasurement_recheck as llm_contract
import scripts.validate_execution_log_chain_recheck as execution_log
import scripts.validate_human_lane_wiring_recheck as human_lane
import scripts.validate_round7_byte_import_recheck as round7
import scripts.validate_replay_sidecar_recheck as replay
ROOT=Path(__file__).resolve().parents[1]
def duplicated(d):
 x=copy.deepcopy(d);x['files'].append(copy.deepcopy(x['files'][0]));return x
def patch_loader(monkeypatch,module,name,target=None):
 original=getattr(module,name)
 def wrapped(p):
  d=original(p)
  if p.name=='PINNED_SOURCE.json' and (target is None or target in str(p)):return duplicated(d)
  return d
 monkeypatch.setattr(module,name,wrapped)
def check(module,metric):
 return module.validate(ROOT,ROOT/'metrics'/metric/'v0.json')['outcome']=='not_established'
def test_benchmark_duplicate_pinned_source_rejected(monkeypatch):
 patch_loader(monkeypatch,benchmark,'strict');assert check(benchmark,'benchmark-baseline-precheck')
def test_lane_c_duplicate_pinned_source_rejected(monkeypatch):
 patch_loader(monkeypatch,lane_c,'strict');assert check(lane_c,'lane-c-llm-remeasurement-recheck')
def test_llm_contract_duplicate_pinned_source_rejected(monkeypatch):
 patch_loader(monkeypatch,llm_contract,'strict');assert check(llm_contract,'llm-contract-remeasurement-recheck')
def test_execution_log_duplicate_pinned_source_rejected(monkeypatch):
 patch_loader(monkeypatch,execution_log,'js');assert check(execution_log,'execution-log-chain-recheck')
def test_execution_log_bundle_duplicate_rejected(monkeypatch):
 patch_loader(monkeypatch,execution_log,'js','iteration2-real-bundles');assert check(execution_log,'execution-log-chain-recheck')
def test_human_lane_duplicate_pinned_source_rejected(monkeypatch):
 patch_loader(monkeypatch,human_lane,'js');assert check(human_lane,'human-lane-wiring-recheck')
def test_round7_duplicate_pinned_source_rejected(monkeypatch):
 patch_loader(monkeypatch,round7,'js');assert check(round7,'round7-byte-import-recheck')
def test_replay_bundle_duplicate_pinned_source_rejected(monkeypatch):
 patch_loader(monkeypatch,replay,'js','iteration2-real-bundles/round4/PINNED_SOURCE.json');assert check(replay,'replay-sidecar-recheck')
