# Branch cleanup (17 Dec 2026)

Status: **plan, waiting for the owner's approval of the exact list.** Nothing is deleted yet.

## Why

At 13:14 SGT on 17 Dec, a sub-agent ran `git grep` across all 91 branches at once. It read about 55 GB, used about
9 cores and pushed macOS to its memory limit. The owner did not ask for a rule against such searches. They pointed
out that nobody weighed the memory cost, and that 91 branches is bloat. The goal is to keep only the branches the
project needs, in a controlled, reversible, staged run.

The gain is clarity, not disk space. The 21 unmerged branches hold 19.3 MB of the repository's 706 MB pack (measured
with `git rev-list --objects` and `git cat-file --batch-check`). The archive tags keep those objects, so GitHub frees
none of them. A search over every branch now costs roughly in proportion to the number of refs (inferred, not
measured).

## Files

| File | What it holds |
|---|---|
| `inventory_2026-12-17.tsv` | One row per branch, local and on origin: tip SHA, date (SGT), author, commits not on `main` or `jackdaw-rust-upgrade`, worktree, the files on `main` that name it or cite its commits, and its class. Made by `scripts/branch_inventory.py`. **This is the restore list: every tip SHA is in it.** |
| `direction_2026-12-17.tsv` | The 21 branches with unmerged commits: what each holds, whether it fits the project's direction, whether `main` cites its commits, and the proposal. Written by hand from the commits and notes. |
| `batches_2026-12-17.tsv` | The plan: batch, branch, tip, action (`delete` or `tag+delete`), and where it restores from. `scripts/branch_prune.py` reads it. |
| `prune_log.tsv` | Written by `scripts/branch_prune.py --apply`: one row per branch per run. |

## Classes (origin, 80 branches)

| Class | Count | Meaning | Proposal |
|---|---|---|---|
| keep | 8 | `main`, `jackdaw-rust-upgrade`, and branches checked out in a worktree or used by an unsettled T3 thread | untouched |
| merged | 51 | every commit is on `origin/main` or `origin/jackdaw-rust-upgrade` | delete (batches 1 and 2) |
| off-direction | 12 | unmerged, not cited on `main`: Linux rescue refs, Round 34 (closed by D5), the move-to-Mac record | `archive/<branch>` tag, then delete (batch 3a) |
| unknown | 9 | unmerged, and `main` cites their commits by SHA (8), or holds an owner rule that never reached `main` (`linux-rescue/main`) | 8 look off-direction: tag, then delete (batch 3b, the owner decides separately). `v3-skip-census` is v3 work: land it on `main` first (held) |

Local branches: 10 keep, 1 merged (`exp/run04-run05-5M`, in batch 2). No tags existed before this cleanup.

## How each batch runs

```bash
python3 scripts/branch_prune.py 1            # dry run: checks, then git push --dry-run
python3 scripts/branch_prune.py 1 --apply    # delete, verify, log
```

Before it deletes anything, the script refuses the batch if a branch is protected (`main`, `jackdaw-rust-upgrade`,
`a2-two-step-tarot`, any worktree branch), if a branch moved since the inventory, or if its tip is not restorable.
It pushes the archive tags first and checks them on origin. Each remote delete is pinned to the recorded tip with
`--force-with-lease`, and a batch is one atomic push. Afterwards it checks: the batch's branches are gone, every
other branch is unchanged (or fast-forwarded by another thread), the durable branches and worktree branches are
unchanged, `a2-two-step-tarot` still tracks origin, and every deleted tip is restorable.

Rehearsal, 17 Dec: batches 1, 2 and 3 (3 was later split into 3a and 3b) ran with `--apply` on a local copy of origin (a bare repository sharing this
repository's objects). All checks passed, a rerun of batch 1 found nothing to do, `round34-run` came back from its
tag and `v3-build` from its SHA at the recorded tips, and a branch moved on purpose made the script refuse its batch.

## How to restore a deleted branch

Take the tip from `inventory_2026-12-17.tsv` (column `tip`) or `batches_2026-12-17.tsv`.

```bash
# merged branch (action "delete"): the commit is on main or jackdaw-rust-upgrade
git push origin "<tip>:refs/heads/<branch>"

# archived branch (action "tag+delete")
git push origin "archive/<branch>^{commit}:refs/heads/<branch>"
```

In zsh, quote the refspec. An unquoted `$tip:refs/...` is read as the zsh `:r` modifier.

## Memory: what the cleanup does and does not fix

One tree's notes and data on `main` is about 633 MB (`git ls-tree -l`). A grep over every branch reads roughly that
per ref: 633 MB x 91 refs is about 57 GB, close to the 55 GB the 13:14 search read. After the cleanup about 18 refs
remain (8 on origin, 10 local), so the same search would still read roughly 11 GB (estimate, not measured). The
cleanup shrinks the cost but does not remove it. A search across history should run on one ref at a time or on
metadata (`git log -S` on one branch, `for-each-ref`, `rev-list`).

## For the main cleanup (the owner's next step, not done here)

Noticed while building this plan, not acted on:
- `AGENTS.md` on `main` still has "Joker reorder: never drop it". `notes/decisions/v3/decisions.md` on
  `a2-two-step-tarot` retires AO for new work (16 Dec rows "AO and arm J" and "No scripted play anywhere"), so `main`
  is behind the current rules until a2 lands.
- The review rule: `main`'s `AGENTS.md` names Opus 5.5 or Neon, while the owner's 12 Dec change (Astra runs the
  reviews) exists only on `linux-rescue/main`.
- `scripts/` on `main` has 211 files. 51 are `round24`-`round34` scripts, and about 20 are scripted-play rules,
  teachers or AO checks (`rust_scripted_shop.py`, `scripted_shop.py`, `lookahead_hand_rule.py`,
  `lookahead_shop_panel.py`, `ao_check.py`, `*_rule.py`, `*_teacher.py`), all for retired directions.
- Notes on `main` cite commits that only these branches hold (`ops-audit`'s 76f9fa441 "on branch ops-audit",
  `backup-2026-11-08`). After batch 3b they resolve through `archive/<branch>` tags. A one-line pointer in those notes
  would help.
- The local `main` ref on this Mac points at 16 Oct (9ef99c07). GitHub's `main` is current. A fast-forward fixes it.
- Three branches need the finished-worktree check: `worktree-agent-a79def2b3832c6158` (23 commits only on this Mac,
  no upstream), and `v3-a2` and `v3-night2`, checked out in an old session's scratch folder under `/private/tmp`.

## Results

Filled in after each approved batch: before and after counts, and the `prune_log.tsv` rows.
