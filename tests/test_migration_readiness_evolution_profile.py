import json
from pathlib import Path
from scripts.validate_migration_readiness_evolution_profile import validate
A=Path('profiles/migration-readiness-evolution/v0.json')
def load():return json.loads(A.read_text())
def mutate(d):
 import tempfile
 with tempfile.NamedTemporaryFile('w',suffix='.json') as f:json.dump(d,f);f.flush();return validate(Path('.'),Path(f.name))
def test_committed():
 r=validate(Path('.'),A);assert r['outcome']=='verified',r['problems'];assert r['inventory']['unlink_class_count']==4
def test_schema_mutation_fails():
 d=load();d['schema']='wrong';assert mutate(d)['outcome']=='not_established'
def test_added_key_mutation_fails():
 d=load();d['added_top_level_keys']=['slice_evidence'];assert mutate(d)['outcome']=='not_established'
def test_unlink_vocabulary_collapse_fails():
 d=load();d['unlink_classification_by_status']['formalized']=d['unlink_classification_by_status']['rejected'];assert mutate(d)['outcome']=='not_established'
def test_unknown_unlink_mutation_fails():
 d=load();d['unknown_unlink_classification']='resolved';assert mutate(d)['outcome']=='not_established'
def test_slice_note_boundary_mutation_fails():
 d=load();d['slice_evidence_notes']['proof_certificate_present']='proof certificate verified';assert mutate(d)['outcome']=='not_established'
def test_exact_keys_mutation_fails():
 d=load();d['extra']=1;assert mutate(d)['outcome']=='not_established'
def test_boundary_mutation_fails():
 d=load();d['boundary']='compatibility only';assert mutate(d)['outcome']=='not_established'
