# Consumer re-check of human decision packets (consumer-pilot#82)

`scripts/recheck_decision_packets.py` independently verifies the vendored human
decision packets produced by mumei-demo#543 (`evidence/decision-packets/`,
pinned at producer commit `f765813f`). The packets are producer-side review
preparation. **Packet validity is review readiness only — never human approval.**
No human decision exists for any of these rows, and nothing in this lane
records, implies, or approximates one.

## What the consumer independently verifies (fail-closed, untrusted bytes)

- vendored bytes match the sha256 pins in `PINNED_SOURCE.json` — tampering or
  staleness is detected at the integrity boundary before any content check
- packet schema is exactly `mumei-demo.human-decision-packet/v0` — stale or
  silently migrated schemas are rejected
- every digest-bound reference resolves inside the bundle and its sha256 is
  independently recomputed against the vendored bytes — producer digest text is
  never trusted
- coverage is exact: exactly one packet per open `needs_review`/`unformalized`
  row (11 rows across the three lanes), no packet for any closed row, no
  unpinned stray files
- `state` is exactly `pending_human_decision`; fabricated decision keys
  (`decision_record`, `approval`, `signoff`, …) and approval/adequacy/
  correctness vocabulary in the machine status surface are rejected
- alternatives are exactly the canonical five with consequences
- absent references require explicit absence reasons — evidence absence is
  never zero, never strength; absent *required* references (including
  validation evidence) fail closed

The harness is an independent reimplementation — it does not import or execute
producer validation code.

## What is not established

- **not_established**: semantic verification of the referenced validation
  artifacts is not re-performed here. Where independent consumer lanes exist
  (reqlinked-validation recheck), they cover that layer; this lane verifies
  digest binding and structural honesty only.
- **not_established**: no human decision exists or is implied. The decision
  itself is out of scope, by design.
- Packet Markdown files are vendored for inspection but only machine-readable
  packets are verified.
