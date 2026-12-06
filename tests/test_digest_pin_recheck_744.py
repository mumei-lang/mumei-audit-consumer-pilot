import json
from pathlib import Path
from scripts.validate_digest_pin_recheck_744 import validate
def test_digest_pin_recheck():
 r=validate();assert r['outcome']=='verified',r['problems'];assert r['inventory']=={'digest_pins':5,'matches':5}
def test_decomposition_doc():
 t=Path('docs/analysis/2026-12-06-links-not-established-decomposition.md').read_text();assert 'evidence missing, correctable' in t and '5/5' in t and 'no producer escalation' in t.lower()
