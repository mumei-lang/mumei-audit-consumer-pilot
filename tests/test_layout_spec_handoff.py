import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_layout_spec_handoff as validator  # noqa: E402

COMMIT = "238a1576c6ef3b8a1a5b6a45fb01575c993c7121"
BUNDLE = Path("evidence/schema-registry/layout-spec-handoff") / COMMIT
PROFILE = Path("profiles/layout-spec-compatibility/v0.json")
REGISTRY, MANIFEST, PIN = "schemas/registry.json", "schemas/layout-spec-manifest.json", "PINNED_SOURCE.json"
COPY = "mumei-demo.iteration2-semantic-copy-measurement/v0"
SELF = "mumei-demo.layout-spec-manifest/v0"
COPY_SPEC = "docs/iteration2/semantic_copy_canonical_spec.md"
SELF_SPEC = "docs/schemas/layout-spec-manifest-v0.md"
OTHER = "mumei-demo.unpinned-test/v0"
NEW_SPECS = {
    "mumei-demo.lane-c-cache-policy/v0": "docs/schemas/lane-c-cache-policy-v0.md",
    "mumei-demo.lane-c-llm-provenance-binding/v1": "docs/schemas/lane-c-llm-provenance-binding-v1.md",
    "mumei-demo.openrouter-preflight/v0": "docs/schemas/openrouter-preflight-v0.md",
    "mumei-demo.oss-positive-control-target-manifest/v0": "docs/schemas/oss-positive-control-target-manifest-v0.md",
    "mumei-demo.oss-positive-control-target-manifest/v1": "docs/schemas/oss-positive-control-target-manifest-v1.md",
    "mumei-demo.iteration2-candidate-manifest/v0": "docs/schemas/iteration2-candidate-manifest-v0.md",
    "mumei-demo.iteration2-candidate/v1": "docs/schemas/iteration2-candidate-v1.md",
    "mumei-demo.iteration2-classification/v2": "docs/schemas/iteration2-classification-v2.md",
    "mumei-demo.iteration2-evaluation-plan/v2": "docs/schemas/iteration2-evaluation-plan-v2.md",
    "mumei-demo.iteration2-generation-evidence/v0": "docs/schemas/iteration2-generation-evidence-v0.md",
    "mumei-demo.iteration2-generation-policy/v0": "docs/schemas/iteration2-generation-policy-v0.md",
    "mumei-demo.iteration2-generation-refusals/v0": "docs/schemas/iteration2-generation-refusals-v0.md",
    "mumei-demo.baseline-witness-retention-evaluation/v0": "docs/schemas/baseline-witness-retention-evaluation-v0.md",
    "mumei-demo.iteration2-invalidation-record/v0": "docs/schemas/iteration2-invalidation-record-v0.md",
    "mumei-demo.iteration2-measurement-manifest/v0": "docs/schemas/iteration2-measurement-manifest-v0.md",
    "mumei-demo.iteration2-measurement-report/v1": "docs/schemas/iteration2-measurement-report-v1.md",
    "mumei-demo.iteration2-replay-sidecar/v0": "docs/schemas/iteration2-replay-sidecar-v0.md",
    "mumei-demo.iteration2-row-evidence/v0": "docs/schemas/iteration2-row-evidence-v0.md",
    "mumei-demo.replacement-implementation-recheck/v0": "docs/schemas/replacement-recheck-family.md",
    "mumei-demo.replay-sidecar-reconstruction/v0": "docs/schemas/replay-sidecar-reconstruction-v0.md",
    "mumei-demo.replay-witness-evaluation/v0": "docs/schemas/iteration2-machinery-family.md",
    "mumei-demo.replay-witness-evaluation/v1": "docs/schemas/iteration2-machinery-family.md",
    "mumei-demo.migration-readiness/v0": "docs/schemas/migration-readiness-v0.md",
    "mumei-demo.migration-trust-report/v0": "docs/schemas/migration-family-d7.md",
    "mumei-demo.payment-readiness/v0": "docs/schemas/migration-family-d7.md",
    "mumei-demo.requirement-traceability-slice/v0": "docs/schemas/requirement-traceability-slice-v0.md",
    "mumei-demo.easter3-mutation-controls/v0": "docs/schemas/ymd2ord-evidence-family-v0.md",
    "mumei-demo.ymd2ord-mutation-controls/v0": "docs/schemas/ymd2ord-evidence-family-v0.md",
    "mumei-demo.decision-actor-policy/v0": "docs/schemas/decision-actor-policy-v0.md",
    "mumei-demo.external-decision-event/v0": "docs/schemas/external-decision-event-v0.md",
    "mumei-demo.human-decision-application/v0": "docs/schemas/human-decision-application-v0.md",
    "mumei-demo.human-decision-packet/v0": "docs/schemas/human-decision-packet-v0.md",
    "mumei-demo.human-decision-command/v0": "docs/schemas/human-decision-command.md",
    "mumei-demo.human-decision-command/v1": "docs/schemas/human-decision-command.md",
    "mumei-demo.human-decision-command/v2": "docs/schemas/human-decision-command.md",
    "mumei-demo.execution-log-chain/v0": "docs/schemas/execution-log-chain-v0.md",
    "mumei-demo.ymd2ord-agent-spec-quality/v0": "docs/schemas/ymd2ord-evidence-family-v0.md",
    "mumei-demo.easter3-evidence-pack/v0": "docs/schemas/lane-evidence-pack-family-v0.md",
    "mumei-demo.payment-ledger-evidence-pack/v0": "docs/schemas/lane-evidence-pack-family-v0.md",
    "mumei-demo.negative-domain-mutation-sensitivity/v0": "docs/schemas/negative-domain-mutation-sensitivity-v0.md",
    "mumei-demo.decision-refinement-rehearsal/v0": "docs/schemas/decision-refinement-rehearsal-v0.md",
    "mumei-demo.human-decision-ingestion/v0": "docs/schemas/human-decision-ingestion-v0.md",
}


def content(path, raw):
    return {"path": path, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(value, indent=2, sort_keys=True) + "\n").encode())


def load(path):
    return json.loads(path.read_bytes())


class Handoff:
    def __init__(self, repo):
        self.repo = repo
        self.bundle = repo / BUNDLE
        self.profile = repo / PROFILE
        self.profile.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / PROFILE, self.profile)
        for path in dict.fromkeys((COPY_SPEC, SELF_SPEC, *NEW_SPECS.values())):
            target = self.bundle / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / BUNDLE / path, target)
        registry = {
            "schema": "mumei-demo.schema-registry/v0", "phase": "fixture",
            "entries": [
                self.registry_row(COPY, COPY_SPEC),
                self.registry_row(SELF, SELF_SPEC),
                self.registry_row(OTHER, None),
                *(self.registry_row(schema_id, path) for schema_id, path in NEW_SPECS.items()),
            ],
        }
        self.repair(registry)

    def registry_row(self, schema_id, path):
        return {"id": schema_id, "owner": ["scripts/example.py"], "status": "active",
                "registered_at_commit": "1" * 40, "layout_spec": path,
                "layout_spec_sha256": content(path, (self.bundle / path).read_bytes())["sha256"] if path else None}

    def pin(self):
        files = [content(p.relative_to(self.bundle).as_posix(), p.read_bytes())
                 for p in sorted(self.bundle.rglob("*")) if p.is_file() and p.name != PIN]
        dump(self.bundle / PIN, {
            "schema": "mumei-audit-consumer-pilot.layout-spec-handoff-pin/v0",
            "producer_repository": "mumei-lang/mumei-demo", "producer_commit": COMMIT, "files": files,
        })

    def repair(self, registry=None, manifest_edit=None, registry_raw=None):
        if registry is not None:
            dump(self.bundle / REGISTRY, registry)
        if registry_raw is not None:
            (self.bundle / REGISTRY).write_bytes(registry_raw)
        if registry is None:
            registry = load(self.bundle / REGISTRY)
        rows = []
        for row in sorted(registry["entries"], key=lambda row: row["id"]):
            path = row["layout_spec"]
            rows.append({
                "schema_id": row["id"], "layout_spec": path, "layout_spec_sha256": row["layout_spec_sha256"],
                "layout_spec_bytes": len((self.bundle / path).read_bytes()) if path else None,
            })
        manifest = {"schema": SELF, "registry": content(REGISTRY, (self.bundle / REGISTRY).read_bytes()),
                    "entries": rows}
        if manifest_edit:
            manifest_edit(manifest)
        dump(self.bundle / MANIFEST, manifest)
        self.pin()

    def result(self, outcome, diagnostic=None):
        result = validator.validate(self.repo)
        assert result["outcome"] == outcome, result
        if diagnostic:
            assert any(diagnostic in problem for problem in result["problems"]), result["problems"]
        if outcome != "verified":
            assert result["bindings"] == []
        return result


@pytest.fixture
def handoff(tmp_path):
    bundle = Handoff(tmp_path)
    result = bundle.result("verified")
    assert result["inventory"] == {"schemas": 45, "pinned": 44, "unpinned": 1}
    assert [row["schema_id"] for row in result["bindings"]] == [COPY, *NEW_SPECS]
    return bundle


def cli(repo):
    return subprocess.run([sys.executable, str(ROOT / "scripts/validate_layout_spec_handoff.py"), str(repo)],
                          capture_output=True, text=True, timeout=15)


def test_committed_handoff_and_cli():
    result = cli(ROOT)
    assert result.returncode == 0, result.stderr or result.stdout
    report = json.loads(result.stdout)
    assert report["outcome"] == "verified"
    assert report["producer_commit"] == COMMIT
    assert report["inventory"] == {"schemas": 150, "pinned": 150, "unpinned": 0}
    assert report["bindings"] == load(ROOT / PROFILE)["bindings"]


def test_repaired_all_producer_layers_cannot_replace_independent_digest(handoff):
    spec = handoff.bundle / COPY_SPEC
    spec.write_bytes(spec.read_bytes() + b"\n")
    registry = load(handoff.bundle / REGISTRY)
    registry["entries"][0] = handoff.registry_row(COPY, COPY_SPEC)
    handoff.repair(registry)
    result = handoff.result("not_established", "consumer binding lacks a matching pinned layout spec")
    assert result["inventory"]["schemas"] == 45

    profile = load(handoff.profile)
    profile["bindings"][0]["layout_spec_sha256"] = registry["entries"][0]["layout_spec_sha256"]
    dump(handoff.profile, profile)
    handoff.result("not_established", "profile digest differs from consumer reference")


@pytest.mark.parametrize("schema_id", NEW_SPECS)
@pytest.mark.parametrize("change", ["bytes", "path", "unpin"])
def test_repaired_new_binding_cannot_override_reviewed_layout(handoff, schema_id, change):
    path = NEW_SPECS[schema_id]
    spec = handoff.bundle / path
    sharing_ids = {key for key, value in NEW_SPECS.items() if value == path}
    shared = len(sharing_ids) > 1
    profile = load(handoff.profile)
    if shared and change == "bytes":
        # Both bindings see the altered bytes; exercise the target binding first.
        profile["bindings"].sort(key=lambda row: row["schema_id"] != schema_id)
        dump(handoff.profile, profile)
    if change == "bytes":
        spec.write_bytes(spec.read_bytes() + b"\n")
    elif change == "path":
        new_path = path.removesuffix(".md") + "-replacement.md"
        if shared:
            shutil.copyfile(spec, handoff.bundle / new_path)
        else:
            spec.rename(handoff.bundle / new_path)
        path = new_path
    else:
        if not shared:
            spec.unlink()
        path = None
    registry = load(handoff.bundle / REGISTRY)
    changed_ids = sharing_ids if change == "bytes" else {schema_id}
    assert changed_ids <= {row["id"] for row in registry["entries"]}
    for index, row in enumerate(registry["entries"]):
        if row["id"] in changed_ids:
            registry["entries"][index] = handoff.registry_row(row["id"], path)
    handoff.repair(registry)
    result = handoff.result("not_established", f"consumer binding lacks a matching pinned layout spec: {schema_id}")
    assert result["inventory"]["schemas"] == 45
    if change == "bytes":
        sha = content(path, spec.read_bytes())["sha256"]
        for row in profile["bindings"]:
            if row["schema_id"] in changed_ids:
                row["layout_spec_sha256"] = sha
        dump(handoff.profile, profile)
        handoff.result("not_established", f"profile digest differs from consumer reference: {schema_id}")


def test_repaired_unpinned_consumer_target_remains_inventory_only(handoff):
    target = handoff.bundle / COPY_SPEC
    target.unlink()
    target.parent.rmdir()
    registry = load(handoff.bundle / REGISTRY)
    registry["entries"][0] = handoff.registry_row(COPY, None)
    handoff.repair(registry)
    result = handoff.result("not_established", "consumer binding lacks a matching pinned layout spec")
    assert result["inventory"] == {"schemas": 45, "pinned": 43, "unpinned": 2}
    dump(handoff.profile, {**load(handoff.profile), "bindings": []})
    handoff.result("inconclusive", "no compatibility binding")
    result = cli(handoff.repo)
    assert result.returncode == 1 and json.loads(result.stdout)["outcome"] == "inconclusive"


@pytest.mark.parametrize(("mutate", "diagnostic"), [
    (lambda m: m["entries"].pop(), "manifest ID set"),
    (lambda m: m["entries"].append(m["entries"][0]), "manifest ID set"),
    (lambda m: m["entries"].reverse(), "manifest ID set"),
    (lambda m: m["entries"][0].update(schema_id="mumei-demo.extra-test/v0"), "unexpected manifest schema ID"),
    (lambda m: m["entries"][0].update(layout_spec="docs/../escape.md"), "manifest entry differs from registry"),
    (lambda m: m["entries"][0].update(layout_spec_sha256="0"*64), "manifest entry differs from registry"),
    (lambda m: m["entries"][0].update(layout_spec_bytes=True), "manifest spec byte count mismatch"),
    (lambda m: m["entries"][0].update(layout_spec_bytes=0), "manifest spec byte count mismatch"),
    (lambda m: next(row for row in m["entries"] if row["schema_id"] == OTHER).update(layout_spec_bytes=0),
     "unpinned manifest row must be all-null"),
    (lambda m: m["entries"][0].update(extra=1), "manifest entry: unexpected key set"),
    (lambda m: m["registry"].update(sha256="0"*64), "manifest registry descriptor mismatch"),
    (lambda m: m["registry"].update(path="./schemas/registry.json"), "manifest registry descriptor mismatch"),
])
def test_manifest_semantics_with_repaired_source_pin(handoff, mutate, diagnostic):
    handoff.repair(manifest_edit=mutate)
    handoff.result("not_established", diagnostic)


@pytest.mark.parametrize(("mutate", "diagnostic"), [
    (lambda r: r["entries"].append(r["entries"][0]), "duplicate registry schema ID"),
    (lambda r: r["entries"][0].update(owner=["../outside"]), "invalid registry owners"),
    (lambda r: r["entries"][0].update(registered_at_commit="short"), "invalid registry metadata"),
    (lambda r: r["entries"][0].update(status="unknown"), "invalid registry metadata"),
    (lambda r: r["entries"][0].update(layout_spec_sha256=None), "invalid registry layout spec pin"),
    (lambda r: r["entries"][0].update(layout_spec_sha256="0"*64), "registry spec digest mismatch"),
    (lambda r: r["entries"][0].update(extra=1), "registry entry: unexpected key set"),
    (lambda r: r["entries"].pop(1), "manifest self-binding mismatch"),
])
def test_registry_semantics_with_repaired_manifest_and_source_pin(handoff, mutate, diagnostic):
    registry = load(handoff.bundle / REGISTRY)
    mutate(registry)
    handoff.repair(registry)
    handoff.result("not_established", diagnostic)


@pytest.mark.parametrize("path", [PIN, REGISTRY, MANIFEST, PROFILE])
@pytest.mark.parametrize(("bad", "diagnostic"), [
    (b'"x":1,"x":2,', "duplicate JSON key"),
    (b'"x":NaN,', "non-finite"),
    (b'"x":1.25,', "floating-point"),
    (b'"x":"\xff",', "invalid strict JSON"),
])
def test_strict_json_at_each_read_boundary(handoff, path, bad, diagnostic):
    target = handoff.repo / path if path == PROFILE else handoff.bundle / path
    raw = b"{" + bad + target.read_bytes()[1:]
    if path == REGISTRY:
        handoff.repair(load(target), registry_raw=raw)
    else:
        target.write_bytes(raw)
        if path == MANIFEST:
            handoff.pin()
    handoff.result("not_established", diagnostic)


@pytest.mark.parametrize(("kind", "diagnostic"), [
    ("symlink", "symlink containment"), ("fifo", "non-regular-file contamination"),
    ("extra", "bundle tree differs"), ("empty-dir", "bundle tree differs"),
    ("absent", "bundle tree differs"), ("tampered", "source digest or size mismatch"),
    ("co-pinned-extra", "source pin spec set differs"),
    ("co-pinned-absent", "source pin spec set differs"),
])
def test_missing_extra_unsafe_and_tampered_files(handoff, tmp_path, kind, diagnostic):
    target = handoff.bundle / COPY_SPEC
    if kind == "tampered":
        target.write_bytes(target.read_bytes() + b"\n")
    elif kind in ("extra", "co-pinned-extra"):
        (handoff.bundle / "docs/extra.md").write_bytes(b"extra")
        if kind == "co-pinned-extra":
            handoff.pin()
    elif kind == "empty-dir":
        (handoff.bundle / "unexpected").mkdir()
    else:
        target.unlink()
        if kind == "symlink":
            target.symlink_to(tmp_path / "outside")
        elif kind == "fifo":
            os.mkfifo(target)
        elif kind == "co-pinned-absent":
            target.parent.rmdir()
            handoff.pin()
    handoff.result("not_established", diagnostic)


@pytest.mark.parametrize(("edit", "diagnostic"), [
    (lambda p: p.update(producer_commit="0"*40), "source pin identity mismatch"),
    (lambda p: p["files"].append(p["files"][0]), "duplicate source file path"),
    (lambda p: p["files"][0].update(path="docs/../outside.md"), "invalid source file path"),
    (lambda p: p["files"][0].update(bytes=True), "invalid source file pin"),
    (lambda p: p["files"][0].update(extra=1), "source file: unexpected key set"),
])
def test_source_pin_validation(handoff, edit, diagnostic):
    path = handoff.bundle / PIN
    pin = load(path)
    edit(pin)
    dump(path, pin)
    handoff.result("not_established", diagnostic)


@pytest.mark.parametrize(("edit", "diagnostic"), [
    (lambda p: p.update(extra=1), "profile: unexpected key set"),
    (lambda p: p["bindings"].append(p["bindings"][0]), "unsupported or duplicate"),
    (lambda p: p["bindings"][0].update(schema_id=OTHER), "unsupported compatibility binding"),
    (lambda p: p["bindings"][0].update(validator="../other.py"), "unsupported compatibility binding"),
    (lambda p: p["bindings"].pop(), "missing reviewed bindings"),
    (lambda p: p["bindings"][1].update(enforced_fields=[]), "invalid compatibility scope notes (enforced_fields)"),
    (lambda p: p["bindings"][1].update(unchecked=[False]), "invalid compatibility scope notes (unchecked)"),
])
def test_compatibility_profile_is_independent_and_closed(handoff, edit, diagnostic):
    profile = load(handoff.profile)
    edit(profile)
    dump(handoff.profile, profile)
    handoff.result("not_established", diagnostic)


def test_failed_cli_exits_nonzero(handoff):
    (handoff.bundle / PIN).unlink()
    result = cli(handoff.repo)
    assert result.returncode == 1 and json.loads(result.stdout)["outcome"] == "not_established"


def test_contaminated_bundle_is_rejected_before_any_bundle_read(handoff, monkeypatch):
    (handoff.bundle / "docs/unpinned-link").symlink_to(handoff.profile)
    original_read = Path.read_bytes

    def guarded_read(path):
        assert not path.is_relative_to(handoff.bundle), f"read contaminated bundle: {path}"
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", guarded_read)
    handoff.result("not_established", "symlink containment")


def test_profile_symlink_is_rejected(handoff):
    outside = handoff.repo / "outside.json"
    handoff.profile.rename(outside)
    handoff.profile.symlink_to(outside)
    handoff.result("not_established", "symlink")
