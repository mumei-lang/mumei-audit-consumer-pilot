#!/usr/bin/env python3
"""Optional thin acquisition step for the `_ymd2ord` evidence pack.

Network fetching lives outside the verifier core: this script downloads
the pinned artifacts from the recorded producer revision into the
evidence directory. The re-check harness never requires it — vendored
bytes plus their sha256 pins are the integrity boundary, and a tampered
download fails the digest check rather than passing silently.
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
    "mumei/ymd2ord.mm",
    "generated_weak_true_true.mm",
    "agent_traceability.json",
    "agent_traceability_before_epoch_refinement.json",
    "epoch_ordinal_refinement_review.json",
    "spec_validation_before_epoch_refinement.json",
    "spec_validation_after_epoch_refinement.json",
    "README.md",
]

# Pinned evidence inputs outside the scenario prefix: (repo-relative path, vendored basename).
# The producer script is vendored as pinned bytes whose integrity the re-check validates —
# never executed by this consumer.
EXTRA_FILES = [
    ("scripts/agent_spec_quality_ymd2ord.py", "agent_spec_quality_ymd2ord.py"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("evidence/ymd2ord-pack"))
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
    root_base = f"https://raw.githubusercontent.com/mumei-lang/mumei-demo/{revision}/"
    for repo_path, basename in EXTRA_FILES:
        url = root_base + repo_path
        target = args.output / basename
        with urllib.request.urlopen(url, timeout=30) as response:
            target.write_bytes(response.read())
        print(f"fetched {repo_path}")
    print("re-run scripts/recheck_ymd2ord_pack.py to validate the fetched bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
