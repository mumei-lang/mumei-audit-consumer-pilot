import json
from pathlib import Path
from scripts.validate_consumer_trust_report import validate
A=Path('metrics/consumer-trust-report/v0.json')
def load():return json.loads(A.read_text())
def check(d):return validate(Path('.'),A) if d is None else validate_doc(d)
def validate_doc(d):
 import tempfile
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['independent_recomputation']==38;assert r['inventory']['links_not_established']==10
def test_schema_mutation_fails():
 d=load();d['schema']='wrong';assert validate_doc(d)['outcome']=='not_established'
def test_matrix_pin_mutation_fails():
 d=load();d['source_matrix']['sha256']='0'*64;assert validate_doc(d)['outcome']=='not_established'
def test_independent_entry_mutation_fails():
 d=load();d['independent_recomputation'][0]['edge_id']='mutated';assert validate_doc(d)['outcome']=='not_established'
def test_links_mutation_fails():
 d=load();d['links_not_established'][0]['blocking']=False;assert validate_doc(d)['outcome']=='not_established'
def test_policy_acceptance_without_opt_in_fails():
 d=load();d['assumed_correspondence_policy']['accepted_without_consumer_opt_in']=True;assert validate_doc(d)['outcome']=='not_established'
def test_semantic_taxonomy_leakage_fails():
 d=load();d['independent_recomputation'][0]['taxonomy']='semantic_equality';assert validate_doc(d)['outcome']=='not_established'
def test_translation_taxonomy_leakage_fails():
 d=load();d['independent_recomputation'][0]['taxonomy']='translation_validation';assert validate_doc(d)['outcome']=='not_established'
def test_inventory_mutation_fails():
 d=load();d['inventory']['independent_recomputation']=0;assert validate_doc(d)['outcome']=='not_established'
def test_exact_keys_mutation_fails():
 d=load();d['extra']=1;assert validate_doc(d)['outcome']=='not_established'
def test_report_separates_required_categories():
 d=load();assert isinstance(d['independent_recomputation'],list);assert isinstance(d['producer_declaration'],list);assert isinstance(d['not_established'],list);assert isinstance(d['links_not_established'],list)
def test_no_semantic_or_translation_claims_in_verified_recomputation():
 d=load();assert not any(x['taxonomy'] in {'semantic_equality','translation_validation'} for x in d['independent_recomputation'])
