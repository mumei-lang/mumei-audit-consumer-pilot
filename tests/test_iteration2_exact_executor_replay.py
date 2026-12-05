import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import replay_iteration2_exact_executor as r


def test_proven_classification():
 assert r.classify({'status':'success','diagnostics':[]},0)['outcome']=='proven'


def test_refuted_requires_refutation_shaped_diagnostics():
 d={'status':'failed','unverifiable':0,'infra_errors':0,'diagnostics':[{'severity':'error','atom':'a','code':'verify','message':'Verification Error: Postcondition failed'}]}
 assert r.classify(d,1)['outcome']=='refuted'


def test_non_refutation_error_is_not_refuted():
 d={'status':'failed','unverifiable':0,'infra_errors':0,'diagnostics':[{'severity':'error','atom':'a','code':'type','message':'type mismatch'}]}
 out=r.classify(d,1)
 assert out['outcome']=='inconclusive' and out['failure_kind']=='inconclusive'


def test_unknown_function_maps_to_unsupported():
 d={'status':'failed','unverifiable':0,'infra_errors':0,'diagnostics':[{'severity':'error','atom':'a','code':'input_error','message':'Unknown function f'}]}
 out=r.classify(d,1)
 assert out['failure_kind']=='unsupported'


def test_unverifiable_maps_to_unsupported():
 out=r.classify({'status':'failed','unverifiable':1,'infra_errors':0,'diagnostics':[]},1)
 assert out['failure_kind']=='unsupported'


def test_infra_error_maps_to_environment_failure():
 out=r.classify({'status':'failed','unverifiable':0,'infra_errors':1,'diagnostics':[]},1)
 assert out['failure_kind']=='environment_failure'


def test_no_json_matches_producer_shape():
 assert r.classify(None,17)=={'outcome':'inconclusive','status':'no-json (exit 17)','failure_kind':'environment_failure','diagnostics':[]}


def test_diagnostic_truncation_and_severity_filter():
 d={'status':'failed','unverifiable':0,'infra_errors':0,'diagnostics':[{'severity':'error','atom':'a','code':'x','message':'Verification Error: Postcondition '+'x'*400},{'severity':'warning','message':'Verification Error: Postcondition ignored'}]}
 out=r.classify(d,1)
 assert len(out['diagnostics'])==1 and len(out['diagnostics'][0]['message'])==300 and out['outcome']=='refuted'


def test_diff_classes():
 assert r.diff_class({'a':1},{'a':1})['class']=='equal'
 assert r.diff_class({'outcome':'refuted'},{'outcome':'inconclusive'})['class']=='semantic-outcome-difference'
 assert r.diff_class({'status':'x'},{'status':'y'})['class']=='transcript-payload-difference'
 assert r.diff_class({'budget_seconds':1},{'budget_seconds':2})['class']=='envelope-or-budget-difference'


def test_round4_v1_replay_result_verified():
 p=Path('evidence/iteration2-real-bundles/round4/consumer_verification/exact-executor-replay-v1-result.json')
 d=json.loads(p.read_text())
 assert d['schema']==r.SCHEMA and d['outcome']=='verified'
 assert (d['rows'],d['verified'],d['problems'],d['mismatch_details'],d['z3_unpinned'])==(34,34,[],[],[])


def test_round4_reconstruction_manifest_digest_complete():
 p=Path('evidence/iteration2-real-bundles/round4/consumer_verification/exact-executor-replay-v1-reconstruction-manifest.json')
 d=json.loads(p.read_text())
 paths={x['path'] for x in d['files']}
 assert 'executor/mumei' in paths and 'z3-runtime/lib/libz3.so.4' in paths and len(paths)==34
 assert len({x for x in paths if x.startswith('ports/')})==30
 assert d['result']['file']=='exact-executor-replay-v1-result.json'
