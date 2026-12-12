# 2026-12-07 execution-chain weekly first observation

## Boundary

This document records the first pre-registered weekly `schedule`-event observation capture. It is process evidence only. It is not evidence of lane correctness, reliability, adequacy, detection, approval, productivity, or outcome quality. The manual `workflow_dispatch` run captured separately under `evidence/weekly-lane-deviations/` was not used for this observation or for the T7 sixth gate.

## Run selection and facts

Selection used the pre-registered rule: the first row whose `created_at` was at or after `2026-12-07T05:17:00Z` and whose status was `completed`. The selected run is:

- Repository: `mumei-lang/mumei-demo`
- Workflow: `.github/workflows/execution-chain-lane.yml`
- Run id: `47873107772`
- Run URL: `https://github.com/mumei-lang/mumei-demo/actions/runs/47873107772`
- Event: `schedule`
- Status/conclusion: `completed` / `success`
- Created at: `2026-12-07T16:58:59Z`
- Updated at capture: `2026-12-07T17:01:57Z`
- Head SHA: `8eac900548f979a5c08b8d174bf53872c1dbdfea`
- Job facts recorded structurally: one `lane` job, `completed` / `success`

The run was created within the pre-registered window `2026-12-07T05:17:00Z` inclusive through `2026-12-08T05:17:00Z` exclusive.

## Capture and validation

Capture root: `evidence/weekly-lane-observations/2026-12-07-execution-chain-first/`

The v1 pre-registration was written before capture byte interpretation and binds the run id, capture root, capture script digest, and validation script digest. Pre-scoring structural validation returned outcome `verified` with no problems. After scoring, the capture manifest was regenerated with `--manifest-only`; final validation returned outcome `verified` with no problems.

Because the structural capture was valid before interpretation, scoring classified the lane as `observed_success` under the pre-registered rubric: the run completed and the captured required job succeeded. This classification is only the weekly process-observation rubric label defined in advance.

## Raw artifact digest pins

| artifact | sha256 | bytes |
|---|---:|---:|
| capture manifest `capture-manifest.json` | `e166d6122441c8c7890dabf8248bd9db612d8a21e38ac8f406a25abfa72aed67` | 1477 |
| workflow metadata `workflow-run.json` | `80eb1c5217c1726bab76bb002e3580b2d2a6d57d321868cd41918d3746e25b3a` | 465 |
| jobs metadata `jobs.json` | `de6936666555cf2c71ab31d1be2b2b0927f0259d870103e4af44db68936652c6` | 163 |
| pre-registration `pre-registration.json` | `7fc1f0e40e447ecf1a140cb70aac218f4d3e19da2c6b0c551cb3798c247ede3c` | 1109 |
| scoring `scoring.json` | `b7febe8849cd1a037f51de2afc9dc5816e2f52ffaf44d478d4cc28652fc951f0` | 760 |
| workflow source `workflow.yml` | `2739c0109e1a2cf91e042818f1b1b1f00655f8a41ff2a935da4fb46c43068774` | 5278 |
| artifact inventory `artifact-inventory.json` | `44e5bdd48db845be06d93287a3b46371cf7353c8a0e91d86839d9be6b4274d63` | 459 |
| artifact zip `artifacts/16083377169-execution-chain-lane-evidence.zip` | `c901792607b44e2743bb3b395ff0c1e4ed85fc82790912ab76b7a6c111e073e1` | 1719 |
| artifact structural inventory `artifact-inventories/16083377169-execution-chain-lane-evidence.json` | `1390ea606b8d669af99de761b9a68605222f9967cd5695f17ddcf5e215287835` | 972 |
| log capture `logs.zip` | `5da7944a77b33ce682abb2cf50a642ed24186eccbb3e9aa9b8af224582b334d0` | 47274 |
| log capture record `logs-capture.json` | `91ad93f5718616c76370566606229a9633705dd3084bacdc5d672f9a8e920e08` | 227 |
| pre-scoring validation output `evidence/weekly-lane-observations/2026-12-07-execution-chain-first-pre-scoring-validation.json` | `c039f56f1bf39bd2638c312b43dc8080c11ce53783ea18c0f99aee20588ac158` | 314 |
| final validation output `evidence/weekly-lane-observations/2026-12-07-execution-chain-first-validation.json` | `9d51d7a88c80dd1c9712673b931d5216626c5b5169e27ba6d13375ce94488c5b` | 316 |

## Artifact zip structural inventory

The zip was not extracted and its file contents were not interpreted. Structural entries recorded in the validated inventory are:

| zip member | sha256 | uncompressed bytes |
|---|---:|---:|
| `home/runner/work/mumei-demo/mumei-demo/mumei-demo/execution-chain-lane/execution-log.jsonl` | `6bbdb52042766ac4ed5f30f855cf418e7f18cf7a2a0c45a2614800781a4f56fc` | 4137 |
| `home/runner/work/mumei-demo/mumei-demo/mumei-demo/execution-chain-lane/ledger.jsonl` | `eda563fb8889d934604b40762c409818e042cb8b0ea5efbce31eb5c3f2c09329` | 633 |
| `tmp/lane-cost.txt` | `3e4b341ed64bb58430c5bb1118013413c2cdee599063804950d374c3a1753bce` | 35 |

## Machinery digest pins

| file | sha256 | bytes |
|---|---:|---:|
| `scripts/capture_weekly_lane_observation.py` | `2e1bc5530bc7506b084b25fb203b033ab2f115ccdcb6809f40f24d409029dde8` | 7082 |
| `scripts/validate_weekly_lane_observation.py` | `7d96d466054e41dd1501926da056c784eb4c02f392f19713a6bf8b4862c1fe1b` | 14279 |
| `tests/test_weekly_lane_observation.py` | `0e47e4f08c6e63dd796e15c2358a32c6856eb81d885e76c02009d56e0c1733c6` | 16378 |

## T7 gate consequence

The pre-registered weekly first observation now exists and final structural validation returned `verified`. This satisfies only the weekly-capture portion of the T7 sixth gate. It does not itself execute, validate, or establish any T7 replication result.

## Addendum 2026-12-12: validator containment migration re-pin

`scripts/validate_weekly_lane_observation.py` was migrated in the R3b-capture
containment batch (whole-tree gate before first byte read, lexical capture-root
binding, per-read pin closure). This is a containment hardening change only:
no measurement raw evidence, capture, verdict, or boundary was modified, and
validation output for the committed evidence is byte-identical. The historical
digest-pin table above remains byte-immutable; validation of the historical
capture remains accepted because the exact pre-migration digest is a truthful
machinery-version binding for evidence genuinely captured with that version.

Current post-migration pin:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `scripts/validate_weekly_lane_observation.py` | `4f71a15a57928769cabd23e6f2de5bd91aac28b4e8a9753089688864d8a4bcd0` | 15373 |
