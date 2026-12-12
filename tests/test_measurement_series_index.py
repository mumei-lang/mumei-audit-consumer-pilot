import json
from pathlib import Path
from scripts.validate_measurement_series_index import validate
ROOT=Path(__file__).resolve().parents[1]; INDEX=ROOT/'series/measurement-series-index/v0.json'
def test_committed_index(): assert validate(INDEX)['outcome']=='verified',validate(INDEX)
def variant(tmp_path,fn):
 d=json.loads(INDEX.read_text());fn(d);p=tmp_path/'i.json';p.write_text(json.dumps(d));return validate(p)
def test_exact_keys(tmp_path):
 r=variant(tmp_path,lambda d:d.update(extra=1));assert any('exact keys' in x for x in r['problems'])
def test_round_count(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'].pop());assert any('exactly seven' in x or 'round ids' in x for x in r['problems'])
def test_unknown_round(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][0].update(round_id='round-9'));assert any('unknown round' in x for x in r['problems'])
def test_missing_explicit_state(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][0]['corpus'].pop('state'));assert any('explicit state' in x for x in r['problems'])
def test_bad_guidance_digest(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][5]['guidance_versions'].update(sha256='z'*64));assert any('malformed sha256' in x for x in r['problems'])
def test_round7_lane_enforced(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][6].update(lane_structure='single_lane'));assert any('split_lanes' in x for x in r['problems'])
def test_round7_cohort_enforced(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][6]['cohort_composition'].update(training=29));assert any('cohort composition' in x for x in r['problems'])
def test_duplicate_json(tmp_path):
 p=tmp_path/'i.json';p.write_text('{"schema":"x","schema":"x"}');assert any('unreadable' in x for x in validate(p)['problems'])
def test_round7_lane_entries_required(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][6].pop('lane_entries'));assert any('exact keys' in x for x in r['problems'])
def test_round7_lane_coverage_enforced(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][6]['lane_entries']['protection'].update(generation_refused_rows=59));assert any('total 87' in x for x in r['problems'])
def test_round7_lane_digest_enforced(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][6]['lane_entries']['naturalistic'].update(plan_digest='z'*64));assert any('malformed digest' in x for x in r['problems'])
def test_round7_measured_equals_adopted(tmp_path):
 r=variant(tmp_path,lambda d:d['rounds'][6]['lane_entries']['naturalistic'].update(measured_rows=59));assert any('measured rows must equal adopted' in x for x in r['problems'])

def test_cross_round_links_present_and_ordered():
 d=json.loads(INDEX.read_text());assert [(x['from_round'],x['to_round']) for x in d['cross_round_links']]==[(f'round-{i}',f'round-{i+1}') for i in range(1,7)]
 assert d['cross_round_links'][-1]['state']=='established'
def test_cross_round_deep_inventory_verified():
 r=validate(INDEX);assert r['inventory']['round67_base_rows_verified']==150;assert r['inventory']['round67_defect_ids_verified']==15
def test_cross_round_exact_keys_enforced(tmp_path):
 r=variant(tmp_path,lambda d:d['cross_round_links'][0].update(extra=1));assert any('cross_round_links[0]: exact keys' in x for x in r['problems'])
def test_cross_round_order_enforced(tmp_path):
 def fn(d):d['cross_round_links'][0],d['cross_round_links'][1]=d['cross_round_links'][1],d['cross_round_links'][0]
 r=variant(tmp_path,fn);assert any('ordered round-1' in x for x in r['problems'])
def test_cross_round_digest_chain_enforced(tmp_path):
 r=variant(tmp_path,lambda d:d['cross_round_links'][-1].update(successor_corpus_sha256='0'*64));assert any('corpus chain digests' in x for x in r['problems'])
def test_missing_cross_round_evidence_fails_closed(tmp_path):
 d=json.loads(INDEX.read_text());root=tmp_path/'series/measurement-series-index';root.mkdir(parents=True);p=root/'v0.json';p.write_text(json.dumps(d));r=validate(p);assert r['outcome']=='not_established';assert any('evidence unreadable' in x for x in r['problems'])

def test_rounds15_backfilled_states():
 d=json.loads(INDEX.read_text())
 assert all(all(d['rounds'][i][f]['state']=='established' for f in ('defect_population','cohort_composition','guidance_versions','machinery_revisions','corpus')) for i in range(5))
 assert [x['state'] for x in d['cross_round_links'][:5]]==['established']*5

def deep_variant(tmp_path,fn):
 d=json.loads(INDEX.read_text());fn(d);root=tmp_path/'series/measurement-series-index';root.mkdir(parents=True);p=root/'v0.json';p.write_text(json.dumps(d));# hardlink-copy rather than symlink: the containment closure intentionally refuses
 # symlinked evidence trees, so fixtures must replicate a real tree (0.1s, inode-shared).
 import shutil,os
 shutil.copytree(ROOT/'evidence',tmp_path/'evidence',copy_function=os.link);return validate(p)

def test_round1_deep_recompute_enforced(tmp_path):
 r=deep_variant(tmp_path,lambda d:d['rounds'][0]['defect_population'].update(row_count=27));assert any('round-1: defect population' in x for x in r['problems'])

def test_round45_relation_enforced(tmp_path):
 r=deep_variant(tmp_path,lambda d:d['cross_round_links'][3].update(defect_population_relation='expansion_machine_verified'));assert any('round-4→5' in x for x in r['problems'])
