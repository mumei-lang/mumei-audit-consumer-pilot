# Round-3 exact replay in consumer CI — byte supply design

Date: 2026-12-05
Status: consumer-side design analysis; not correctness, adequacy, approval, verifier-correctness, build-provenance, or semantic-equivalence evidence

## Question

Round-3 demonstrated 26/26 exact rendered-input/transcript replay under a pinned executor and Z3 runtime. The accepted evidence policy keeps those large bytes out of git. What CI design can continuously re-run that replay without weakening either the byte-integrity policy or the evidence boundary?

## Current state

The git fixture contains only reviewable metadata:

- bundle bytes and consumer verification JSON under `evidence/iteration2-real-bundles/round3/`;
- the redacted replay-sidecar manifest and result in `consumer_verification/`;
- the executor and `libz3` binary bytes deliberately absent.

The current multi-row driver is therefore correct to fail closed when executable input closure is absent. CI currently proves schema, digest, coverage, negative-space, and fixture-consistency properties; it does not continuously execute the round-3 binary replay.

This is evidence-honest but incomplete operationally: a future validator regression could make replay impossible even though the stored result still says a historical local run succeeded.

## Non-negotiable constraints

1. **No trust downgrade**: bytes must be digest- and byte-count-checked before execution. Availability of bytes is not evidence of integrity.
2. **No implicit platform claim**: replay remains Linux x86-64/glibc-specific unless independently demonstrated otherwise.
3. **No binary blobs in git**: executor and Z3 bytes stay outside normal git content.
4. **Fail closed on absence**: if bytes cannot be fetched, replay status is `missing_evidence`/`not_established`, never success.
5. **No privilege for replay**: the job must not receive secrets or write permissions merely to execute an unpinned binary. Digest pinning verifies integrity, not safety or provenance.
6. **Outcome redaction remains default**: CI logs and artifacts must not expose outcome values unless that distribution is intentionally public.

## Byte-supply options

| Option | Integrity control | Operational assessment | Evidence assessment |
|---|---|---|---|
| Devin attachment URL | URL plus independently recomputed sha256 | brittle: authentication, retention, object lifetime, and session coupling are outside the consumer repo | unsuitable as the sole CI source; acceptable for one-time handoff only |
| GitHub Actions artifact | artifact identity plus sha256 | retention-limited and workflow-run-coupled; artifacts expire and are awkward as a stable input to later workflows | unsuitable as a durable root of supply |
| GitHub Release asset | release URL plus pinned sha256/byte_count | durable within the release host, mutable only if release assets are replaced; replacement is detectable by digest mismatch but history/retention policy is not cryptographic evidence | viable low-cost option if the asset is treated as transport, not provenance |
| Content-addressed object store | object name or manifest keyed by digest plus recomputation | strongest operational fit if immutable retention is configured; public or CI-scoped access can be narrow | preferred design target |
| Git LFS / large-file commit | commit reference plus object sha | keeps bytes in repository infrastructure despite not being normal git blobs; increases clone/storage cost and weakens the current policy boundary | not recommended |
| Rebuild from source | source commit/build recipe plus output digest | avoids storing binary output only if the build is reproducible; otherwise verifies a different artifact | out of scope for exact replay unless reproducible-build evidence exists |

## Recommended design

Use a small, versioned **replay byte manifest** in git and a content-addressed external byte supply.

The manifest should pin, for each byte object:

- logical role (`executor`, `runtime-library`, `port`, `witness-input`);
- exact filename/link name needed at runtime;
- sha256 and byte_count;
- executable mode where relevant;
- target bundle/sidecar binding;
- storage object references, where the reference is a location hint rather than evidence;
- schema and explicit non-claims.

CI should resolve bytes in this order:

1. read the committed manifest;
2. fetch each object from its configured location;
3. independently recompute sha256 and byte_count;
4. fail closed on missing bytes, digest mismatch, size mismatch, gzip/tar truncation, wrong mode, or extra interpreter/runtime dependency;
5. construct runtime closure in an isolated workspace, including `libz3.so` linked as `libz3.so.4`;
6. mask or avoid system Z3 resolution, as already proven locally with the round-3 runtime-closure experiment;
7. execute replay only after all closure checks pass;
8. upload a redacted machine report, not raw outcome values.

Attachment URLs may be listed as fallback location hints for short-term operation, but the manifest must label them non-durable. CI design should not pretend that a transient authenticated URL is stable infrastructure.

## Lane shape

The replay lane should be separate from the fast offline consumer-validation lane:

- **offline lane (existing)**: validates committed fixture metadata, schemas, digests, coverage declarations, and fail-closed behavior. Required for ordinary pull requests.
- **round3-replay lane (proposed)**: fetch bytes, reconstruct closure, run 26 rows, compare exact transcripts. Triggered on replay-code/manifest changes, scheduled runs, and manual dispatch. It can be required only after durable byte storage exists.

A required lane backed by a brittle attachment URL would convert an infrastructure outage into false evidence failure. A lane that skips missing bytes silently would convert missing evidence into apparent success. Neither is acceptable.

## Security and isolation posture

The executor is an externally supplied binary even after digest agreement. Digest agreement means byte identity only. Therefore CI should run it with:

- no repository secrets;
- read-only checkout;
- network disabled or unnecessary after byte fetch;
- a fresh temporary working directory and fresh isolated `HOME` matching the measured invocation contract;
- explicit `LD_LIBRARY_PATH` limited to the reconstructed runtime closure;
- artifact redaction before upload.

These precautions reduce operational risk but do not establish build provenance or binary safety.

## Attachment-URL fragility, stated plainly

The current round-3 bytes arrived through session attachments. Those URLs are authenticated, session-connected distribution mechanisms, not durable public content-addressed storage. Depending on them in CI has several independent failure modes:

- URL expiry or retention-policy change;
- auth-context mismatch in GitHub Actions;
- attachment deletion or session cleanup;
- inability to distinguish temporary unavailability from tampering without out-of-band operational knowledge;
- hidden coupling between evidence continuity and one orchestration session.

None of these make the bytes invalid once sha256/byte_count match. They make the transport unsuitable as the only repeatable retrieval path.

## Minimum implementation increment

A first implementable increment is intentionally narrow:

1. add a committed round-3 replay byte manifest schema;
2. add a resolver that fetches objects and verifies digest/byte_count before any execution;
3. add a CI workflow that runs the resolver and fails closed if byte supply is absent;
4. initially mark the workflow manual/scheduled rather than pull-request-required;
5. migrate byte storage to an immutable content-addressed location before considering the lane required;
6. persist only redacted replay reports and input/output digests as CI artifacts.

## Acceptance boundary

A green replay lane would mean only that the pinned bytes currently reproduce the recorded rendered-input digests and raw transcripts under the pinned runtime on the declared CI platform. It would not establish measurement correctness, verifier correctness, implementation correctness, live defect detection, adequacy, approval, resolution, separation, semantic equivalence, build provenance, or cross-platform determinism.
