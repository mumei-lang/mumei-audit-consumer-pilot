import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import assess_semantic_copy_spec_alignment as a

def test_assessment_reports_current_divergence():
 r=a.assess();assert r['outcome']=='diverged' and r['requires_resolution_before_round6_measurement'] is True

def test_no_producer_execution_claimed():
 r=a.assess();assert 'specification alignment diagnostic only' in r['boundary'] and 'measurement outcome' in r['boundary']

def test_identifier_merge_divergence_is_explicit():
 rows={x['name']:x for x in a.assess()['case_rows']};r=rows['whitespace merges identifiers under producer spec'];assert r['producer_expected']=='whitespace-normalized' and r['consumer_actual']=='other'

def test_alpha_target_divergence_is_explicit():
 rows={x['name']:x for x in a.assess()['case_rows']};r=rows['alpha renamed baseline copy'];assert r['producer_expected']=='alpha-renamed-semantic-copy' and r['consumer_actual']=='other'

def test_common_negative_cases_remain_aligned():
 rows={x['name']:x for x in a.assess()['case_rows']};assert rows['numeric literal difference']['consumer_actual']=='other';assert rows['keyword difference']['consumer_actual']=='other'
