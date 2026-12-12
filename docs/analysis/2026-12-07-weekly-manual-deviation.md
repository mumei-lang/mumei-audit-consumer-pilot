# 2026-12-07 execution-chain manual deviation record

## Boundary

This document records the maintainer-directed manual `workflow_dispatch` run as a deviation from the pre-registered weekly schedule observation. It is structural process evidence only. It does **not** count as the 2026-12-07 weekly schedule observation, does **not** weaken or bypass the weekly validator's `event == "schedule"` requirement, and does **not** unblock T7 sixth replication. It is not evidence of lane correctness, reliability, adequacy, detection, approval, productivity, or outcome quality.

The weekly schedule-only window remains governed by the original pre-registration: a completed `event == "schedule"` run created at or after `2026-12-07T05:17:00Z` and before `2026-12-08T05:17:00Z` is still required. If no such run exists by the end of that window, the weekly observation is recorded as `not_established`; this manual deviation is not a substitute.

## Run facts

- Repository: `mumei-lang/mumei-demo`
- Workflow: `.github/workflows/execution-chain-lane.yml`
- Run id: `47836859673`
- Run URL: `https://github.com/mumei-lang/mumei-demo/actions/runs/47836859673`
- Event: `workflow_dispatch`
- Status/conclusion: `completed` / `success`
- Created at: `2026-12-07T14:00:47Z`
- Completed/update time recorded at capture: `2026-12-07T14:04:12Z`
- Head SHA: `0407a371190eae98480ab16edec9c5946827171b`
- Job facts recorded structurally: one `lane` job, `completed` / `success`

## Capture and validation

Capture root: `evidence/weekly-lane-deviations/2026-12-07-execution-chain-manual/`

The capture was created with the existing capture machinery and a separate manual-deviation record. Structural validation returned outcome `verified` with no problems. The validator intentionally requires the workflow event to be exactly `workflow_dispatch`; the separate weekly validator still requires `schedule` and is unchanged.

## Raw artifact digest pins

| artifact | sha256 | bytes |
|---|---:|---:|
| capture manifest `capture-manifest.json` | `905fd91baccf794cd02594aa035f4c832f7cdd2fb856f423b766619252bbee20` | 1361 |
| workflow metadata `workflow-run.json` | `d707a2a7604d7c41f186204daf286eaf4a047b729a7712893cda59f87c5c0371` | 474 |
| jobs metadata `jobs.json` | `ccc58af1a9d660499c2744a139c2bb64dd24d38e4784b473429cbf57719fb3f9` | 163 |
| deviation pre-record `deviation-record.json` | `5ed17d2b7e203d62d41066f6b991e2f3fc0b7280cb6c50d9d39cfdb620d75b80` | 1049 |
| workflow source `workflow.yml` | `2739c0109e1a2cf91e042818f1b1b1f00655f8a41ff2a935da4fb46c43068774` | 5278 |
| artifact inventory `artifact-inventory.json` | `95ac3c857fd2c100979923e78c037178cc35506f6d8170c663fd2721214bd1c4` | 459 |
| artifact zip `artifacts/16067348968-execution-chain-lane-evidence.zip` | `ecdbc480b1a2f227e8f2d0b7b732fbdfb4329dffd722605666e954edc83df95c` | 1523 |
| artifact structural inventory `artifact-inventories/16067348968-execution-chain-lane-evidence.json` | `b94dac13bac34f7db1e2ddbc8e007c817e807813c9a3d56f2325391e6d2b5b9e` | 972 |
| log capture `logs.zip` | `2538623e84767f897c0f8c5b713d5ddcf99e01ee4c02050b92f1714c66204c03` | 47039 |
| log capture record `logs-capture.json` | `eed143b0f587ed09b6188bcfbfb2bd2f8c44689a1af5fc5f8366bf74f2f41f97` | 227 |
| validation output `evidence/weekly-lane-deviations/2026-12-07-execution-chain-manual-validation.json` | `4c9f948c2dc276f21daa3a2c9d67b71fb0bc247924b5f967b46fcfef6c690781` | 404 |

## Artifact zip structural inventory

The zip was not extracted and its file contents were not interpreted. Structural entries recorded in the validated inventory are:

| zip member | sha256 | uncompressed bytes |
|---|---:|---:|
| `home/runner/work/mumei-demo/mumei-demo/mumei-demo/execution-chain-lane/execution-log.jsonl` | `9d96ea40d9d3c29263301c784939cf9a0e1c2505db26bbd8b3f8208053695776` | 2739 |
| `home/runner/work/mumei-demo/mumei-demo/mumei-demo/execution-chain-lane/ledger.jsonl` | `831080031330ab0774ff9bb04f3695b433a2cdef66877750b77fa90b26b97a7c` | 422 |
| `tmp/lane-cost.txt` | `084b11927fdd33a45b037b85c22d7a243585625752b4d0f5258faff307dc7f8d` | 35 |

## Machinery digest pins

| file | sha256 | bytes |
|---|---:|---:|
| `scripts/capture_weekly_lane_observation.py` | `2e1bc5530bc7506b084b25fb203b033ab2f115ccdcb6809f40f24d409029dde8` | 7082 |
| `scripts/validate_weekly_manual_deviation.py` | `ed48ceef637f6b9d863f5f2a54e38e210a88646bf40e2dba2a6ac6c00b147759` | 10104 |
| `tests/test_weekly_manual_deviation.py` | `3f33b8be26adb11e1d9facdf589c6cdebc7ebc8a202d91fbe3208a60ec36972e` | 8811 |

## Interpretation

The deviation record establishes only that the manually dispatched run was captured and structurally validated as an explicit `workflow_dispatch` deviation. It does not establish the weekly schedule observation. Weekly schedule waiting continues independently until the pre-registered window closes.

## Addendum 2026-12-12: validator containment migration re-pin

`scripts/validate_weekly_manual_deviation.py` was migrated in the R3b-capture
containment batch (whole-tree gate before first byte read, lexical capture-root
binding, per-read pin closure). This is a containment hardening change only:
no measurement raw evidence, capture, verdict, or boundary was modified, and
validation output for the committed evidence is byte-identical. The historical
digest-pin table above remains byte-immutable; validation of the historical
deviation capture remains accepted because the exact pre-migration digest is a
truthful machinery-version binding for evidence genuinely captured with that
version.

Current post-migration pin:

| artifact | sha256 | bytes |
| --- | --- | ---: |
| `scripts/validate_weekly_manual_deviation.py` | `94646916c3557a44e901dd21d615c7bc11300d69c2e0873631ecfbe944d68d1a` | 10769 |
