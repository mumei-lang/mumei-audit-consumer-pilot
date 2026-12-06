# First-run false-acceptance correction consumer recheck

Date: 2026-12-06
Status: v0.7.4 readiness evidence recheck; no prompt-quality or outcome-quality verdict.

## Independent result

The consumer vendored the additive mumei-demo#782 correction document and raw patch bytes. The patch digest independently matches the producer-reported pin: sha256 `e2ea01a820067314e87af4aaac220d9eb2b4ecb80e71b4d862be915da0105e59`, 4,983 bytes, Git blob SHA `a25e286f1118fac1565ce8dfeb4a32583981acab` for `patch_digest_input = git diff --binary --full-index 3da38d96^1 3da38d96`.

From the already pinned multiround artifact bytes, all four correction-table rows recompute exactly:

| cohort | definition | faA | faB | mean diff | interval |
| --- | --- | --- | --- | ---: | --- |
| replication | bucket | [2,4,5,4,4] | [1,1,3,2,3] | 1.8 | [1.2,2.4] |
| replication | defect acceptance | identical | identical | 1.8 | [1.2,2.4] |
| first run | bucket | [2,4,3,4,3] | [2,0,2,3,2] | 1.4 | [0.4,2.8] |
| first run | defect acceptance | [2,4,3,4,3] | [3,0,2,3,2] | 1.2 | [-0.2,2.8] |

The additive correction accurately records the pre-registration definitional ambiguity and the weaker first-run corroboration. The replication rows are unchanged under both definitions.

## Domain-lint evidence-surviving correction

The original domain-lint document does not contain a SHA-256 pin for its overwritten input artifact. The correction's `not_established` marking for the evidence-surviving mean is therefore supported as evidence availability status. This is not a judgment that the original measurement was false; it is a byte-reproducibility boundary.

## Boundary

This recheck establishes byte identity and independent row recomputation only. It does not establish measurement correctness, prompt adequacy, semantic equivalence, approval, productivity, or outcome quality.
