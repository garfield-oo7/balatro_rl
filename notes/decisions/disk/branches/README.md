# Branch cleanup (17 Dec 2026)

Status: **done, 17 Dec 2026, 19:49-20:24 SGT.** The owner approved every recommendation ("agree with all your
recommendations, proceed"). Origin went from 80 branches to 7, with 20 archive tags. Results and checks are at the end.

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

The inventory's `class` column says `stale-unmerged` for all 21 unmerged branches; the split into off-direction and
unknown is in `direction_2026-12-17.tsv`.

| Class | Count | Meaning | Proposal |
|---|---|---|---|
| keep | 8 | `main`, `jackdaw-rust-upgrade`, and branches checked out in a worktree or used by an unsettled T3 thread | untouched |
| merged | 51 | every commit is on `origin/main` or `origin/jackdaw-rust-upgrade` | delete (batches 1 and 2) |
| off-direction | 12 | unmerged, not cited on `main`: Linux rescue refs, Round 34 (closed by D5), the move-to-Mac record | `archive/<branch>` tag, then delete (batch 3a) |
| unknown | 9 | unmerged, and `main` cites their commits by SHA (8), or holds an owner rule that never reached `main` (`linux-rescue/main`) | 8 look off-direction: tag, then delete (batch 3b, the owner decides separately). `v3-skip-census` is v3 work: merged into `main` (2eb60849), then deleted (batch 4) |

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

With a shell variable, write `"${tip}:refs/heads/<branch>"` with braces. In zsh, `$tip:refs/...` is read as the `:r`
modifier even inside double quotes (it turns into `<tip>efs/...`); this broke one push during the run.

## Memory: what the cleanup does and does not fix

One tree's notes and data on `main` is about 633 MB (`git ls-tree -l`). A grep over every branch reads roughly that
per ref: 633 MB x 91 refs is about 57 GB, close to the 55 GB the 13:14 search read. After the cleanup 15 branch refs
remain (7 on origin, 8 local), plus 20 archive tags that a search over all refs would also read. A search over the
branches alone would still read roughly 9-10 GB (estimate, not measured). The cleanup shrinks the cost but does not
remove it. A search across history should run on one ref at a time or on metadata (`git log -S` on one branch,
`for-each-ref`, `rev-list`).

## For the main cleanup (the owner's next step, not done here)

Noticed during the branch cleanup, not acted on:
- `scripts/round30_block_check.py` and `scripts/round30_block_rescan.py` run `git grep` over every local and
  remote-tracking ref: the same pattern that ran the Mac out of memory. Round 30 is closed; they can go.
- `AGENTS.md` on `main` still has "Joker reorder: never drop it". `notes/decisions/v3/decisions.md` on
  `a2-two-step-tarot` retires AO for new work (16 Dec rows "AO and arm J" and "No scripted play anywhere"), so `main`
  is behind the current rules until a2 lands.
- The review rule: `main`'s `AGENTS.md` names Opus 5.5 or Neon, while the owner's 12 Dec change (Astra runs the
  reviews) exists only on the `archive/linux-rescue/main` tag.
- `scripts/` on `main` has 213 files (two of them this cleanup's). 51 are `round24`-`round34` scripts, and about 20
  are scripted-play rules, teachers or AO checks (`rust_scripted_shop.py`, `scripted_shop.py`,
  `lookahead_hand_rule.py`, `lookahead_shop_panel.py`, `ao_check.py`, `*_rule.py`, `*_teacher.py`), all for retired
  directions. `scripts/round32_phase1.py` names a deleted branch in an error message.
- Notes on `main` cite commits that only the archived branches hold (`ops-audit`'s 76f9fa441 "on branch ops-audit",
  `backup-2026-11-08`). They resolve through `archive/<branch>` tags. A one-line pointer in those notes would help.
- Two branches still need the finished-worktree check: `worktree-agent-a79def2b3832c6158` (no upstream; its 23
  commits are inside `origin/a2-two-step-tarot` and `origin/v3.1-build`) and `v3-a2` (see Close-out).

## Results

Final state, 17 Dec 20:24 SGT:

| | Before | After |
|---|---|---|
| Branches on origin | 80 | 7 |
| Local branches | 11 | 8 (`exp/run04-run05-5M`, `v3-night2` and `t3/prune-git-branches` removed) |
| Tags on origin | 0 | 20 annotated `archive/<branch>` tags |
| `main` | 3de27001 | c90b0aac and later: merges of `v3-skip-census` (2eb60849) and of this record (c90b0aac) |

| Batch | Branches | What happened | Checks |
|---|---|---|---|
| 1 | 5 merged | deleted | all six passed |
| 2 | 46 merged on origin, 1 local | deleted | all six passed |
| 3a | 12 unmerged, off-direction | tagged, tags confirmed on origin, deleted | all six passed |
| 3b | 8 unmerged, cited or unlanded rule | tagged, tags confirmed on origin, deleted | all six passed |
| 4 | `v3-skip-census` | merged into `main` first (pinned to the old tip), then deleted | all six passed |
| 5 | `v3-night2` (finished worktree) | worktree and local branch removed by hand, origin branch by the script | all six passed |
| - | `t3/prune-git-branches` (this record) | merged into `main` (c90b0aac); origin branch deleted pinned to its tip; worktree and local branch removed last | checked by the reviews below |

`prune_log.tsv` has one row per removed ref: 74 from `branch_prune.py` (73 on origin, 1 local) and 3 added by hand
(`v3-night2` local; `t3/prune-git-branches` on origin and local).

Restore: every removed tip is an ancestor of `origin/main` (54 rows, and `t3/prune-git-branches`) or equals the peeled
commit of its `archive/<branch>` tag (20 rows).

**Independent checks.**
- After batch 4: three read-only agents (restorability, nothing in use broke, records) found nothing lost or broken.
  They caught a stale README and an uncommitted log, fixed then.
- After the close-out: the same three lenses again, plus GPT-6.3 Astra and Gemini 4 Neon reviewing separately (owner's
  request). No blockers from any of them. They found stale numbers in this section and the unlogged `v3-night2` local
  delete; both are fixed here. Astra and Neon found edge cases in `branch_prune.py` for reuse (none triggered
  here): it accepted an existing lightweight or wrong local tag, deleted local branches without pinning the tip,
  skipped the tag check for an already-deleted branch on a rerun, and its durable-branch check compared short ref
  names. All four are fixed and rehearsed on the local copy of origin: a lightweight tag and a missing tag each
  make the batch refuse.
- Outside the cleanup, found by the checks: local `a2-two-step-tarot` is 31 commits ahead of origin, so its newest
  work exists only on this Mac until that thread pushes.

### Close-out (owner: "ok do that", about 20:15 SGT)

- **Batch 5, `v3-night2`.** It passed the finished-worktree rule: its tip is on `main`, its checkout (an old session's
  scratch folder under `/private/tmp`) had only `__pycache__`, nothing had it open, and its owning thread (the Mac
  home thread) was settled first.
- **This record is on `main`** (c90b0aac, a plain merge of `t3/prune-git-branches`), so the README path named in the
  archive tags exists there. Its origin branch was then deleted; its worktree and local branch are removed after this
  final commit lands on `main`.
- **The local `main` ref** pointed at 16 Oct (9ef99c07); it was fast-forwarded to `origin/main`.
- **Still on origin (7):** `main`, `jackdaw-rust-upgrade`, `a2-two-step-tarot`, `v3.1-build`, plus three that fail
  the finished-worktree rule's first condition and stay until their commits land:
  - `v3-a2`: 2 commits not on `main` (the A2 recipe test, skip tags in `v3_eval`). Both are inside
    `a2-two-step-tarot`, so it can go once that branch merges into `main`. Its checkout is in an old session's
    scratch folder under `/private/tmp`.
  - `v3-a2-run`: 2 commits on no other branch (README and lab-notebook links to the private claude.ai pages, 15 Dec).
  - `v3-skip-watch`: 2 commits on no other branch (the skip watch of A2's blind skips, 15 Dec).
  Their threads (A2 build, skip-tag watch) are finished but not settled.
