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
