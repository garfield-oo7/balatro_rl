# Brief: verify the applied `main` clean-up before it is pushed (17 Dec 2026)

You are one of two independent reviewers (Gemini 4 Neon and GPT-6.3-Astra, effort high). The owner approved every
recommendation of the proposal on 17 Dec 2026 at about 23:40 SGT and asked that both of you verify the whole work
before it is pushed and before the thread reports it done. Report **blockers only**: a problem that would remove
something current or planned work needs, break the recorded results, make `main` differ from what the owner
approved, or lose a commit or a branch that has no other copy.

## What the owner approved

The proposal is `notes/decisions/disk/main_cleanup/README.md` (written before approval; it still reads "proposal").

1. Batch 1a: remove the 172 paths in `remove-1a.txt`.
2. Batch 1b: remove the 12 paths in `remove-1b.txt` and their 40 rows in
   `notes/decisions/data_csv_gz/reader_audit.tsv`, plus the separate fix: add the one row for
   `scripts/branch_inventory.py`.
3. Batch 1c (`remove-1c.txt`): **deferred**, nothing of it is removed.
4. Text: apply `proposed_text/{AGENTS,README,campaign_protocol,handoff,index}.patch` and remove `requirements.txt`
   (`proposed_text/remove_with_text.txt`).
5. Branches: `main` becomes the only trunk (sequence in the README).
6. The second pass (73 files plus 1c) is later work, after `a2-two-step-tarot` merges. Not done here.
7. Keep `site/project_overview.html` and `site/step1_simulator.html`.
8. The stale worktree `wt-a2` stays until a2 merges.

## What was done (local only, nothing pushed)

Worktree `/Users/garfield007/.t3/worktrees/balatro_rl/main-cleanup-7a393836c3df22e7`, branch `main-cleanup`.

- Local annotated tag `archive/main-pre-cleanup-2026-12-17` on the `main` tip 2bd9b28b.
- `515322f2` allowlist fix; `61a54feb` batch 1a; `a6d8d3e5` batch 1b with its 40 rows; `f5c22758` the five text
  patches and `requirements.txt` removed.
- `8587f40f` a plain merge of `origin/jackdaw-rust-upgrade` (b751e99e): it brings 12 files under
  `notes/decisions/disk/mac_cleanup/`.
- `286ca01f` `proposed_text/branch_tools_after_topology.patch` applied (`branch_inventory.py`, `branch_prune.py`).
- Check results: `checks.md`, section "Applied".

## The plan once both of you pass it

The steps, in order:

1. Check that the home checkout `~/personal_projects/balatro_rl` is clean and idle. It is on `jackdaw-rust-upgrade`
   at b751e99e. Its loaded launchd jobs run from `jobs/<x>/`, which git ignores, and none of them is running.
2. In the home checkout, run `git switch main`. Local `main` equals `origin/main` 2bd9b28b.
3. Run `git merge --no-ff main-cleanup` to make the merge commit.
4. Check that `git diff main-cleanup main` is empty.
5. Run `git push origin main`.
6. Check that `origin/main` contains b751e99e.
7. Create the annotated tag `archive/jackdaw-rust-upgrade` on b751e99e.
8. Run `git push origin archive/main-pre-cleanup-2026-12-17 archive/jackdaw-rust-upgrade`.
9. Check with `git ls-remote --tags origin 'archive/main-pre*' 'archive/jackdaw-rust-upgrade*'` that each `^{}` line
   peels to the right commit.
10. Delete the remote branch with
    `git push --force-with-lease=jackdaw-rust-upgrade:b751e99e origin :jackdaw-rust-upgrade`.
11. Delete the local branch with `git branch -d jackdaw-rust-upgrade`.
12. Delete the four local `proposal/main-cleanup-*` tags.
13. Turn the README and `checks.md` into the record, commit it on `main` and push.

## Questions

1. **Exact lists.** Run `git diff --name-status main main-cleanup` and check that the deletions are exactly
   `remove-1a.txt` ∪ `remove-1b.txt` ∪ `requirements.txt` (185 paths). Check that nothing in `remove-1c.txt` is
   removed. Check that nothing under `native/`, none of the 12 `V2_SOURCES` files (`scripts/public_view.py`), nothing
   under `jobs/` and no `data/` file changed.
2. **The tested trees.** Check that `git diff proposal/main-cleanup-11db0fa 286ca01f -- scripts tests
   notes/decisions/data_csv_gz` shows only the two branch-tool files. Check that each text file at f5c22758 equals
   its patch applied to 3262c92b.
3. **The merge.** Check that the merge of `jackdaw-rust-upgrade` brought only its 12 `mac_cleanup` files and
   dropped nothing from `main`. Check that every commit of `origin/jackdaw-rust-upgrade` is an ancestor of
   `main-cleanup`.
4. **a2.** `a2-two-step-tarot` is at 2262b705 locally and 680be479 on origin. Check that the result still merges
   cleanly with it (`git merge-tree --write-tree main-cleanup a2-two-step-tarot`). Check that nothing a2 adds or
   changes is removed, and that nothing a2 imports at module level is removed.
5. **The push plan.** Is any step unsafe or out of order? Could any step lose a commit, a branch with no other copy,
   or a file in the home checkout?
6. **Checks.** Do the results in `checks.md` "Applied" support the claims made there?

## Limits

- Read-only. The only file you may create is your review file. Run no git command that changes anything: no
  checkout, switch, merge, commit, tag, push, fetch, stash or worktree. `git merge-tree` is fine.
- Use at most 2 cores, and run no test suites.
- Read one ref at a time. Never `git grep` across all refs.
- Do not touch `~/personal_projects/balatro_rl` beyond reading `git -C ... status` and `log`.
- Write your review to `notes/decisions/advisor/main_cleanup_applied_<neon|astra>.md`.
  - Start with a verdict line: `PASS` or `BLOCKERS`.
  - Give each blocker with file:line or command evidence and a concrete fix.
  - End with a short "checked and fine" list.
