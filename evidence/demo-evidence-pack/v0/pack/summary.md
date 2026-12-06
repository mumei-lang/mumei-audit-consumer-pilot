# Mumei CI evidence pack

Deterministic audit reference run; no LLM credentials are used.

## Result

| Item | Value |
|---|---|
| Audit status | `refuted` |
| Audit exit code | 0 |
| Fail-on policy | `high-confidence` |
| Code findings | 1 |
| Spec/model findings | 0 |
| Baseline states | 1 suppressed, 1 new |
| Migration candidates | 1 |
| Migration execution | `emitted_by_audit_cli` |
| Reference `.mm` certificate | `reference.proof.json` |

## Artifact map

- `audit.json`: normalized current-CLI audit JSON with fixed keys.
- `audit.sarif`: SARIF emitted by the upstream audit CLI; the demo does not fabricate SARIF.
- `audit-baseline.json`: refreshed finding-fingerprint baseline; CI policy only, not evidence.
- `migration_plan.json`: prioritized human-review migration plan derived from `migration_hints`.
- `migration_execution.json`: upstream-generated migration execution evidence when supported; never host semantic-equivalence proof.
- `reference.proof.json`: proof certificate for the reviewed reference `.mm` contract only.
- `github-actions-mumei-audit.yml`: copyable reference workflow.

## Evidence boundary

The audit report and SARIF rendering identify review and migration work. The reference certificate proves the standalone `.mm` contract. Neither artifact yet proves semantic equivalence between the Python implementation and the `.mm` contract.

`audit-baseline.json` is a `ci_policy` artifact: it suppresses reviewed findings for CI policy decisions and must not be treated as audit evidence or proof acceptance. `native_bundle` and `adapter_observation` are empty roles in `artifact_roles`; neither audit findings nor migration scaffolds may be relabeled as those evidence classes.
