#!/usr/bin/env python3
"""Optional thin acquisition step for the payment-ledger evidence pack.

Network fetching lives outside the verifier core. The re-check harness never
requires this script: vendored bytes plus their sha256 pins are the integrity
boundary, and a tampered download fails the digest check rather than passing
silently.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

FILES = [
    "evidence/pack.json",
    "requirements.json",
    "mutation_controls.json",
    "agent_traceability.json",
    "spec_validation_current.json",
    "mumei/payment_ledger.mm",
    "template_split_cents_provenance.mm",
    "README.md",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evidence/payment-ledger-pack"))
    args = parser.parse_args()
    pin = json.loads((args.output / "PINNED_SOURCE.json").read_text())
    revision = pin["producer_revision"]
    prefix = pin["producer_paths_prefix"]
    base = f"https://raw.githubusercontent.com/mumei-lang/mumei-demo/{revision}/{prefix}"
    for relative in FILES:
        url = base + relative
        target = args.output / Path(relative).name
        with urllib.request.urlopen(url, timeout=30) as response:
            target.write_bytes(response.read())
        print(f"fetched {relative}")
    print("re-run scripts/recheck_payment_ledger_pack.py to validate the fetched bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
