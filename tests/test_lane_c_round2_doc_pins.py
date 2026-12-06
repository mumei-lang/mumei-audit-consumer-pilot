import hashlib,re
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def test_lane_c_round2_doc_digest_pins_current():
 d=(R/'docs/analysis/2026-12-06-lane-c-round2-consumer-recheck.md').read_text();pin=(R/'evidence/lane-c-round2-recheck/CONSUMER_PINLIST.sha256').read_bytes();met=(R/'metrics/lane-c-round2-recheck/v0.json').read_bytes()
 assert '- pin-list sha256: `'+hashlib.sha256(pin).hexdigest()+'`' in d
 assert '- pin-list bytes: '+str(len(pin)) in d
 assert '`metrics/lane-c-round2-recheck/v0.json` sha256: `'+hashlib.sha256(met).hexdigest()+'`' in d
 assert not re.search(r'`29d4df14dae47c615d28b7f954674ef0fa4565fa12fb8d510c7280171fbad4cd`',d)
 assert 'pin-list bytes: 11290' not in d
