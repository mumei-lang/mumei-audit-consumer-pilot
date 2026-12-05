"""consumer-owned exact executor replay for round-4 v0 sidecar — all measured rows.

logic mirrors the round-3 one-row canary: candidate substitution into source ports,
rendered digest agreement, exact normalized verifier transcript comparison.
never correctness/adequacy/approval/semantic-equivalence evidence.
"""
import json, re, subprocess, sys, tempfile, os, hashlib
from pathlib import Path

bundle = Path(sys.argv[1]).resolve(); sc = Path(sys.argv[2]).resolve()
def sha(b): return hashlib.sha256(b).hexdigest()
def load(p): return json.loads(Path(p).read_text())

def substitute(text, atom, req, ens):
    m = re.search(rf'^(?:trusted\s+)?atom\s+{re.escape(atom)}\s*\(', text, re.M)
    if not m: return None
    b = text.find('body:', m.start())
    header = text[m.start():b]
    rm = re.search(r'^([ \t]*requires:[ \t]*)([\s\S]*?);[ \t]*(?=\n)', header, re.M)
    em = re.search(r'^([ \t]*ensures:[ \t]*)([\s\S]*?);[ \t]*(?=\n)', header, re.M)
    if b < 0 or not rm or not em or rm.end(2) > em.start(2): return None
    nh = header[:rm.start(2)] + req + header[rm.end(2):em.start(2)] + ens + header[em.end(2):]
    return text[:m.start()] + nh + text[b:]

def verify(binary, text):
    with tempfile.TemporaryDirectory(prefix='it2-r4-') as td:
        p = Path(td) / 'case.mm'; p.write_text(text)
        env = {'PATH': '/usr/bin:/bin', 'LD_LIBRARY_PATH': str(sc / 'z3-runtime' / 'lib')}
        try:
            proc = subprocess.run([str(binary), 'verify', '--json', 'case.mm'], cwd=td, capture_output=True, text=True, timeout=120, env=env)
        except (OSError, subprocess.TimeoutExpired) as e:
            return {'outcome': 'inconclusive', 'status': f'environment failure: {type(e).__name__}', 'diagnostics': [], 'budget_seconds': 120}, None
        try:
            doc = json.loads(proc.stdout[proc.stdout.index('{'):]) if '{' in proc.stdout else None
        except json.JSONDecodeError:
            doc = None
        diags = [] if not isinstance(doc, dict) else [
            {'atom': d.get('atom', ''), 'code': d.get('code', ''), 'message': str(d.get('message', ''))[:300]}
            for d in doc.get('diagnostics', []) if d.get('severity', 'error') == 'error']
        status = str((doc or {}).get('status', ''))
        z3v = (doc or {}).get('z3_version')
        if status == 'success' and proc.returncode == 0: outcome = 'proven'
        elif status == 'failed' and diags: outcome = 'refuted'
        else: outcome = 'inconclusive'
        out = {'outcome': outcome, 'status': status, 'diagnostics': diags, 'budget_seconds': 120}
        if outcome == 'inconclusive':
            out['failure_kind'] = 'environment_failure' if (doc or {}).get('infra_errors') else 'inconclusive'
        return out, z3v

man = load(sc / 'sidecar_manifest.json')
binary = (sc / man['executor']['file']).resolve()
rows = []
for report in ('training', 'confirmatory', 'held_out', 'auxiliary'):
    rows.extend(load(bundle / f'report.{report}.json')['rows'])

results = {'rows': 0, 'verified': 0, 'problems': [], 'z3_unpinned': []}
for row in rows:
    cid = row['cohort_key']['id']; run = row['cohort_key']['run']
    key = f'{cid}/run{run}'
    pe = (man.get('ports') or {}).get(key)
    if pe is None:
        results['problems'].append(f'{key}: port entry absent'); continue
    cand = load(bundle / 'candidates' / cid / f'run{run}.json')
    ev = load(bundle / 'iteration2' / 'row-evidence' / cid / f'run{run}')
    rowprobs = []
    for variant in ('buggy', 'fixed'):
        pp = sc / pe['sidecar_files'][variant]
        rendered = substitute(pp.read_text(), cand['atom'], cand['requires'], cand['ensures'])
        if rendered is None:
            rowprobs.append(f'{key}/{variant}: substitution failed'); continue
        if sha(rendered.encode()) != ev[f'rendered_{variant}_sha256']:
            rowprobs.append(f'{key}/{variant}: rendered digest mismatch')
        got, z3v = verify(binary, rendered)
        if z3v is not None and z3v != '4.14.1.0':
            results['z3_unpinned'].append(f'{key}/{variant}: {z3v}')
        expected = ev[f'{variant}_verify_raw']
        if got != expected:
            rowprobs.append(f'{key}/{variant}: transcript mismatch')
    results['rows'] += 1
    if not rowprobs:
        results['verified'] += 1
    else:
        results['problems'].extend(rowprobs)
print(json.dumps(results, indent=1))
