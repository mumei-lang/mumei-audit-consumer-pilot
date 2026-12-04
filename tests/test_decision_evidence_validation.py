"""#100 offline consumer validation of decision evidence — fixture-only slice."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import validate_decision_evidence as vde

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "evidence" / "decision-evidence-easter3-r2"


def _bytes():
    return (
        (PACK / "external-event.fixture.json").read_bytes(),
        (PACK / "actor-policy.json").read_bytes(),
        (PACK / "decision-packet-R2.json").read_bytes(),
    )


def _valid():
    e, p, pk = _bytes()
    return vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk,
                                 open_rows={"R2"}, all_rows={"R1", "R2", "R3"})


def _mutate_event(fn):
    e, p, pk = _bytes()
    event = json.loads(e)
    fn(event)
    return json.dumps(event, indent=2).encode(), p, pk


def _sync_digest(event):
    event["event"]["body_sha256"] = hashlib.sha256(event["event"]["body"].encode()).hexdigest()


class TestPositiveFixturePath:
    def test_fixture_record_validates_as_fixture_only(self):
        out = _valid()
        assert out["status"] == "fixture_only_validated", out.get("problems")
        assert "NEVER real externally verified human authority" in out["verification_ceiling"]

    def test_fixture_never_reads_as_real_authority(self):
        out = _valid()
        assert out["status"] != "verified"
        blob = json.dumps(out).lower()
        assert '"approved": true' not in blob

    def test_digest_bindings_recomputed(self):
        out = _valid()
        e, _p, pk = _bytes()
        assert out["digest_bindings_recomputed"]["event_record_sha256"] == hashlib.sha256(e).hexdigest()
        assert out["digest_bindings_recomputed"]["packet_sha256"] == hashlib.sha256(pk).hexdigest()


class TestMissingEvidence:
    def test_no_event_is_missing_evidence_never_success(self):
        _e, p, pk = _bytes()
        out = vde.validate_vendored(event_bytes=None, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "missing_evidence"

    def test_no_policy_missing(self):
        e, _p, pk = _bytes()
        out = vde.validate_vendored(event_bytes=e, policy_bytes=None, packet_bytes=pk)
        assert out["status"] == "missing_evidence"


class TestForgeryAndStaleness:
    def test_forged_actor_fails(self):
        def m(ev):
            ev["event"]["actor"] = "SomeRandomUser"
        e, p, pk = _mutate_event(m)
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"

    def test_bot_actor_fails_even_if_allowlisted(self):
        def m(ev):
            ev["event"]["actor"] = "devin-ai-integration[bot]"
        e, p, pk = _mutate_event(m)
        # even if someone allowlists the bot, never-patterns win
        policy = json.loads(p)
        policy["authorized_actors"].append("devin-ai-integration[bot]")
        out = vde.validate_vendored(event_bytes=e, policy_bytes=json.dumps(policy).encode(), packet_bytes=pk)
        assert out["status"] == "failed"
        assert any("never" in pr for pr in out["problems"])

    def test_edited_body_digest_mismatch_fails(self):
        def m(ev):
            ev["event"]["body"] = ev["event"]["body"].replace("accept", "reject")
        e, p, pk = _mutate_event(m)  # digest NOT resynced — edit must fail
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"
        assert any("digest mismatch" in pr for pr in out["problems"])

    def test_stale_packet_binding_fails(self):
        e, p, pk = _bytes()
        packet = json.loads(pk)
        packet["rationale"] = "edited packet rationale"
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=json.dumps(packet).encode())
        assert out["status"] == "failed"
        assert any("packet binding" in pr for pr in out["problems"])

    def test_wrong_row_targeting_fails(self):
        def m(ev):
            body = json.loads(ev["event"]["body"])
            body["requirement_id"] = "R9"
            ev["event"]["body"] = json.dumps(body, indent=2)
            _sync_digest(ev)
        e, p, pk = _mutate_event(m)
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"

    def test_nonexistent_affected_row_fails(self):
        def m(ev):
            body = json.loads(ev["event"]["body"])
            body["affected_rows"] = ["R99"]
            ev["event"]["body"] = json.dumps(body, indent=2)
            _sync_digest(ev)
        e, p, pk = _mutate_event(m)
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk,
                                    all_rows={"R1", "R2"})
        assert out["status"] == "failed"
        assert any("hidden cross-row" in pr or "does not exist" in pr for pr in out["problems"])


class TestShapeAndStrictness:
    def test_duplicate_json_keys_fail(self):
        e, p, pk = _bytes()
        e.replace(b'"schema"', b'"schema2"', 1)
        # craft duplicate keys
        text = e.decode()
        dup = text.replace('"schema": "mumei-demo.external-decision-event/v0",',
                           '"schema": "mumei-demo.external-decision-event/v0",\n  "schema": "mumei-demo.external-decision-event/v0",', 1)
        out = vde.validate_vendored(event_bytes=dup.encode(), policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"
        assert any("duplicate key" in pr for pr in out["problems"])

    def test_malformed_url_fails(self):
        def m(ev):
            ev["event"]["url"] = "https://github.com/mumei-lang/mumei-demo/issues/560"
        e, p, pk = _mutate_event(m)
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"

    def test_natural_language_body_no_decision(self):
        def m(ev):
            ev["event"]["body"] = "I think we should accept R2."
            _sync_digest(ev)
        e, p, pk = _mutate_event(m)
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"
        assert any("no decision" in pr or "not strict JSON" in pr or "schema" in pr for pr in out["problems"])

    def test_laundering_vocabulary_fails(self):
        def m(ev):
            body = json.loads(ev["event"]["body"])
            body["rationale"] = "accepting because this is approved and correct implementation"
            ev["event"]["body"] = json.dumps(body, indent=2)
            _sync_digest(ev)
        e, p, pk = _mutate_event(m)
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"
        assert any("laundering" in pr for pr in out["problems"])

    def test_unknown_provenance_kind_fails(self):
        def m(ev):
            ev["record_provenance"]["kind"] = "trust-me-bro"
        e, p, pk = _mutate_event(m)
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=pk)
        assert out["status"] == "failed"

    def test_missing_packet_bytes_missing_evidence(self):
        e, p, _pk = _bytes()
        out = vde.validate_vendored(event_bytes=e, policy_bytes=p, packet_bytes=None)
        assert out["status"] == "missing_evidence"


class TestCli:
    def test_cli_fixture_zero(self, tmp_path):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_decision_evidence.py"),
             "--event", str(PACK / "external-event.fixture.json"),
             "--policy", str(PACK / "actor-policy.json"),
             "--packet", str(PACK / "decision-packet-R2.json")],
            capture_output=True, text=True, check=False,
        )
        assert proc.returncode == 0, proc.stdout[-300:]
        assert "fixture_only_validated" in proc.stdout

    def test_cli_missing_event_nonzero(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_decision_evidence.py"),
             "--policy", str(PACK / "actor-policy.json"),
             "--packet", str(PACK / "decision-packet-R2.json")],
            capture_output=True, text=True, check=False,
        )
        assert proc.returncode != 0
        assert "missing_evidence" in proc.stdout


class TestPacketBindingSource:
    """consumer-derived packet binding for retrieval-recorded events — the
    live retrieval machinery never embeds binding (retrieval-only), so the
    consumer independently derives it. Never upgraded to a producer claim."""

    REAL = PACK / "external-event.retrieval-recorded.json"
    CONSUMED = PACK / "decision-packet-R2.consumed.json"

    def _real(self):
        return vde.validate_vendored(
            event_bytes=self.REAL.read_bytes(),
            policy_bytes=(PACK / "actor-policy.json").read_bytes(),
            packet_bytes=self.CONSUMED.read_bytes(),
            open_rows={"R2"}, all_rows={"R1", "R2", "R3"},
        )

    def test_real_retrieval_recorded_validates_verified(self):
        out = self._real()
        assert out["status"] == "verified", out.get("problems")
        assert out["packet_binding_source"] == "consumer_derived"
        assert "business/domain decision record" in out["verification_ceiling"]

    def test_embedded_binding_mismatch_fails_closed(self):
        ev = json.loads(self.REAL.read_text())
        ev["packet_binding"] = {"packet_sha256": "0" * 64}
        out = vde.validate_vendored(
            event_bytes=json.dumps(ev).encode(),
            policy_bytes=(PACK / "actor-policy.json").read_bytes(),
            packet_bytes=self.CONSUMED.read_bytes(),
            open_rows={"R2"}, all_rows={"R1", "R2", "R3"},
        )
        assert out["status"] == "failed"
        assert any("packet binding digest" in p for p in out["problems"])

    def test_fixture_without_binding_fails_closed(self):
        ev = json.loads((PACK / "external-event.fixture.json").read_text())
        ev.pop("packet_binding", None)
        out = vde.validate_vendored(
            event_bytes=json.dumps(ev).encode(),
            policy_bytes=(PACK / "actor-policy.json").read_bytes(),
            packet_bytes=(PACK / "decision-packet-R2.json").read_bytes(),
            open_rows={"R2"}, all_rows={"R1", "R2", "R3"},
        )
        assert out["status"] == "failed"
        assert any("packet binding absent" in p for p in out["problems"])

    def test_fixture_cap_unchanged_with_embedded_binding(self):
        out = _valid()
        assert out["status"] == "fixture_only_validated"
        assert out["packet_binding_source"] == "producer_embedded"
