# links_not_established final state — consumer trust report v1

Date: 2026-12-06. Scope: trust stratification and evidence-linkage inventory only; never correctness, measurement truth, approval, semantic equivalence, or outcome-quality evidence.

## Raw artifact digest pins

| artifact | sha256 | bytes |
|---|---|---:|
| consumer trust report v1 | `061bda115d3fa7c75cd0444f3e8be0c5eeafba76654a266ac6eaa31efecca7ea` | 33747 |
| execution-log chain re-check | `d21ad1b988740a6e6183442a7a7b971bf29b66970fb193c2a606eed077aa634d` | 7943 |
| replay sidecar re-check | `2bda8b9f177ec6409953daf9fbb6e286a3cea3fd7f0d6d689c80a25aa839c981` | 9157 |
| round7 byte-import re-check | `e61229821ef66d99f4b47392386393ac8c2418720d999140d0fb3b99b0a2349d` | 4065 |

## Final state

The original corpus contains 10 blocking `links_not_established` entries. After the #761/#769/#771 producer evidence completion and consumer re-checks, the final consumer state is:

| class | original links | final consumer state | current gaps |
|---|---:|---|---:|
| execution-log causal chain | 5 | resolved at post-hoc chain-linkage level | 0 |
| exact-executor replay environment | 5 | narrowed, but gap remains | 5 |
| total | 10 | 5 resolved at the stated limited level / 5 still open | 5 |

This is not a claim that original raw execution-log capture exists. The execution-log resolution means only that consumer-independent recomputation supports normalized post-hoc chain-of-custody linkage. `llm_request_id` was never captured and remains unrecoverable. Round7 producer-side byte distribution is now closed except for the synthetic freeze-input marker, but that does not convert post-hoc assembly into original capture.

The five replay links remain current gaps. Rounds 4-6 reconstruction reports are byte-pinned and their counts independently match, and round7 input bytes are now byte-complete in the validated chain artifacts; however fresh exact-executor re-execution is still not established because complete replay sidecar bytes, executor bytes, and a digest-pinned invocation environment are absent. No link is marked fully closed without residual boundary.
