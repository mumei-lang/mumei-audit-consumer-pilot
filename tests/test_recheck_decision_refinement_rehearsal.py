import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import recheck_decision_refinement_rehearsal as reader  # noqa: E402


def test_committed_rehearsal_cli():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / f"{reader.__name__}.py"), str(ROOT)],
                          capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    result = json.loads(proc.stdout)
    assert result["outcome"] == "verified" and result["problems"] == []
    assert result["producer_commit"] == reader.COMMIT
    assert "No human decision, human_approved, production acceptance" in result["boundary"]
    assert "auto_provisional is never promoted" in result["boundary"]


@pytest.fixture
def bundle(tmp_path):
    return shutil.copytree(ROOT / reader.BUNDLE, tmp_path / reader.BUNDLE)


@pytest.mark.parametrize("change,problem", [
    ("missing", "required entry missing"),
    ("symlink", "symlink"),
    ("unpinned", "source blob digest or size mismatch"),
    ("repinned", "source pin differs from consumer reference"),
])
def test_bundle_rejects_missing_unsafe_or_changed_bytes(bundle, tmp_path, change, problem):
    path = bundle / "rehearsal.json"
    if change == "missing":
        path.unlink()
    elif change == "symlink":
        path.unlink()
        path.symlink_to(ROOT / reader.BUNDLE / path.name)
    else:
        data = path.read_bytes() + b" "
        path.write_bytes(data)
        if change == "repinned":
            pin_path = bundle / reader.PIN
            pin = json.loads(pin_path.read_bytes())
            row = next(row for row in pin["files"] if row["path"] == path.name)
            row.update(sha256=reader.digest(data), bytes=len(data))
            pin_path.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n")
    result = reader.validate(tmp_path)
    assert result["outcome"] == "not_established"
    assert problem in result["problems"][0]


@pytest.mark.parametrize("name,change,problem", [
    ("rehearsal.json", lambda d: d.update(human_approved=True), "unexpected key set"),
    ("rehearsal.json", lambda d: d.update(authority_class="human-external"), "authority boundary mismatch"),
    ("rehearsal.json", lambda d: d.update(report_only=1), "authority boundary mismatch"),
    ("rehearsal.json", lambda d: d["readiness_diff"].update(after_open_rows=["R2"]), "recomputation"),
    ("rehearsal.json", lambda d: d["cross_row_effects"].clear(), "recomputation"),
    ("rehearsal.json", lambda d: d["revalidation"].update(spec_sha256="0" * 64), "spec binding mismatch"),
    ("requirements.after.json", lambda d: d["requirements"][0].update(status="formalized"),
     "copied requirements diverge"),
    ("synthetic-decision.json", lambda d: d.update(row="R1"), "synthetic decision mismatch"),
    ("packet.json", lambda d: d.update(current_status="formalized"), "packet binding mismatch"),
])
def test_consistency_check_independently_rejects_changes(name, change, problem):
    files = reader.read_bundle(ROOT / reader.BUNDLE)
    obj = json.loads(files[name])
    change(obj)
    files[name] = json.dumps(obj).encode()
    with pytest.raises(ValueError, match=problem):
        reader.check_rehearsal(files)


@pytest.mark.parametrize("raw", [b'{"row": "R1", "row": "R2"}', b'{"number": NaN}', b'{"number": 1e999}', b"\xff"])
def test_strict_report_json(raw):
    files = reader.read_bundle(ROOT / reader.BUNDLE)
    files["rehearsal.json"] = raw
    with pytest.raises(ValueError, match="invalid strict JSON"):
        reader.check_rehearsal(files)
