PASS

I rechecked the proposed push of `main-cleanup` at `3a83b9be` against `main` at `2bd9b28b`.

1. **Token exposure at step 5 is resolved.** Neither the token value nor any recorded host ID is present. The literal name check has two matches. Only `3a83b9be` mentions the token variable, in `notes/decisions/advisor/main_cleanup_applied_astra.md:5` and `notes/decisions/disk/main_cleanup/checks.md:51`. Both describe the incident. Neither assigns a value. The host variable name is absent.

   I ran `git rev-list --reverse main..main-cleanup`, then `git ls-tree -rz <commit>` for each of the 24 commits. I read all 8,039 distinct file objects with `git cat-file --batch`. I searched the raw bytes and the decompressed contents of all 3,078 gzip objects for both names and the original values extracted in memory from the four old logs. One file named `existing.json.gz` is plain text. I scanned it as raw bytes. Its object `2a19a886` is unchanged from `main`.

2. **Loss of proposal commits at step 12 is resolved.** The revised plan drops step 12. `git for-each-ref 'refs/tags/proposal/main-cleanup-*'` shows four local tags on `11db0fa0`, `97f4f3f7`, `cc0f4660`, and `f721e53f`. `git ls-remote --tags origin 'proposal/main-cleanup-*'` returned no matches. The planned pushes name only `main` and the two archive tags.

## New blockers

None.

## Checked and fine

- I compared all 15 pairs in the rewrite table with `git cat-file commit` and `git ls-tree -rz`. Commit metadata, messages, and parent order match after mapping the IDs. Paths and modes match. Replacing only the environment dumps in memory reproduced every changed file byte for byte. `git diff --numstat 8c9daa96 caad0d4e` shows one line replaced in each of four logs. No local or remote-tracking branch contains any superseded commit.
- The seven IDs from `git rev-list main..origin/jackdaw-rust-upgrade` occur in both histories. `git rev-parse b96498c0^2` gives `b751e99e`.
- `git diff --name-status caad0d4e 3a83b9be` shows only the earlier review, `checks.md`, and `redact_env.py`. The planned step 13 handoff records the order of future work. Combine a2 with the cleaned main first, then remove AO and the scripted shop.
