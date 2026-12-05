# Digest reporting runbook

Date: 2026-12-05
Status: canonical reporting rule approved after the 2026-12-05 digest path-selection incident

## Boundary

This runbook defines evidence-report identity discipline only. It does not claim correctness, adequacy, approval, authenticity, detection, resolution, separation, semantic equivalence, lane reliability, productivity, or outcome quality. Digests prove byte identity for an exact repository/ref/path only; they do not validate the content.

## Required rule

When reporting a digest for a file that has just been merged:

1. compute from **remote bytes after merge**, never from a pre-merge local worktree or branch copy;
2. use the exact merge commit as the preferred ref;
3. report all of the following together:
   - repository;
   - exact ref (full merge commit SHA when available);
   - exact path;
   - sha256;
   - byte count;
   - git blob SHA;
4. if the report covers several files, repeat the tuple per file or pin a separately constructed manifest whose own tuple is reported the same way.

A report that omits exact ref/path or uses local pre-merge bytes is incomplete even when the sha256 happens to match.

## Canonical procedures

Git object procedure after fetching the merge commit:

```bash
git fetch origin main
git show <merge_commit_sha>:<path> | sha256sum
git show <merge_commit_sha>:<path> | wc -c
git ls-tree <merge_commit_sha> -- <path>
```

The `git ls-tree` object id is the git blob SHA. It is not interchangeable with sha256.

GitHub API procedure:

```bash
gh api 'repos/<owner>/<repo>/contents/<path>?ref=<merge_commit_sha>'
```

Decode the base64 `content` field and recompute sha256/byte count locally. Also record the API `sha` field as the git blob SHA and compare it with the API `size` field. Never trust those fields as substitutes for local recomputation.

## Mismatch triage

Before claiming content drift or demanding supersession:

1. verify repository, exact ref, and exact path;
2. verify whether a similarly named file is being compared;
3. compare git blob SHA before comparing prose;
4. recompute sha256/byte count from the exact remote bytes;
5. check whether the compared bytes came from a pre-merge branch, generated preview, attachment, or another repository;
6. only then classify as content mismatch.

If a genuine mismatch exists, preserve both tuples verbatim and use supersession-not-rewrite. Do not overwrite the incorrect report or historical artifact.

## Incident precedent

On 2026-12-05, a digest comparison selected `docs/analysis/2026-12-05-adoption-noise-modeling-design.md` instead of `docs/analysis/2026-12-05-adoption-noise-modeling-design-input.md`. The correct merged input document was 5,285 bytes with sha256 `2e95609b518dd5e972e8e8ad564de5fc49ce4ecdf9cb474bfb7a178ec298d481` and git blob sha `0171f040e1026d2cc81a40ef551e389e77dbea50` at merge commit `679776496fee9da4812eb6ee65a9129e648f4c5f`. The differing 7,118-byte file was a separate prior design document. This was a path-selection mismatch, not evidence drift.

## Non-goals

Do not use digest equality as evidence of correctness, authenticity, approval, semantic equivalence, defect absence, or outcome quality. Authenticity requires a separate signature/attestation policy.
