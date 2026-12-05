from pathlib import Path

W=Path(__file__).resolve().parents[1]/'.github/workflows/mumei-post-adoption-periodic.yml'
def test_periodic_lane_has_schedule_push_and_retention():
 t=W.read_text();assert 'schedule:' in t and 'cron:' in t and 'push:' in t and 'workflow_dispatch:' in t and 'actions/upload-artifact@v4' in t and 'retention-days:' in t
def test_periodic_lane_freshly_verifies_and_never_claims_equivalence():
 t=W.read_text();assert "'verify', mm, '--json'" in t and 'never host semantic-equivalence' in t and 'status != \'success\'' in t
def test_periodic_lane_checks_host_drift():
 t=W.read_text();assert 'sha256_at_adoption' in t and 'host source drift detected' in t
