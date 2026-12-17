# Main clean-up recheck at 335a7576

**Blocked.** The merged setup still selects jackdaw 0.2.3, and the branch retirement still omits the home checkout switch. The new No-AO instruction conflicts with the rules on pre-merge main.

Paths to proposal files below are relative to `notes/decisions/disk/main_cleanup/`. Patch names are in `proposed_text/`. A2 branch references use `a2-two-step-tarot` at `680be479`. All six patches passed `git apply --check`. Every hunk also matched both trial trees, `11db0fa0` and `97f4f3f7`.

## Astra

1. **Approval lists** (resolved). `README.md:11-13,30-34` separates the old dry run and defers 1c. The 172 and 12 paths exactly match the deletions in `11db0fa0` against main. The audit diff removes 40 rows and adds one. Only `f721e53f` adds the 60 deferred deletions to that selection. `checks.md:8-14` gives both comparisons.
2. **A2 attribution and merged setup** (not resolved). `AGENTS.patch:14-18` fixes the history. But `README.patch:45,63,74-75` directs readers to the docstrings and Setup. On the A2 branch, `scripts/v3_eval.py:14-16` and `AGENTS.md:49-59` both select `py-rust023`. Neither patch changes those commands. The baseline requires 1.3.0 and rejects 0.2.3 (`notes/decisions/v3/noao_baseline/night_plan.md:83-96`). Name `py-rust023` only for 0.2.3, `py-j130` for 1.3.0 tests and `py-v3noao` for the job, as in the A2 branch's `requirements-rust.txt:1-4` and `notes/decisions/v3/noao_baseline/make_job_copy.md:14-16`. Stage the two shared document edits at merge or explicitly exempt their disjoint hunks from `review_brief.md:20-21`.
3. **Campaign and storage** (resolved). `handoff.patch:8-23` marks Round 34 historical, requires fresh launch approval and retains `jobs/v3a2` through baseline close-out. `campaign_protocol.patch:8-11,25-28,46,53-56` and `AGENTS.patch:33,59,85` replace Linux operations, the old review pair and off-Mac copying.
4. **Branch tools and retirement** (not resolved). `branch_tools_after_topology.patch:19-21,27-29,36-37,56-59` fixes both tools. The sequence in `README.md:15-19` still omits switching the home checkout. I confirmed it still holds `jackdaw-rust-upgrade` at `b751e99e`, as recorded in `notes/decisions/disk/branches/inventory_2026-12-17.tsv:10,19`. The retained guard in `scripts/branch_prune.py:55-57,71-73` refuses that branch. After the plain merge and remote containment check, push the annotated archive tag and verify its peeled remote tip. Check that home is clean and idle, switch it to main and fast-forward it. Then delete the approved remote ref with a lease on the recorded tip and the local branch with `git branch -d`.

## Neon

1. **A2 disclosure and cross-references** (resolved). `AGENTS.patch:14-18,29-34,75-76` names AO1, 0.2.3 and the readout branch, removes the stale heading reference and names launchd.
2. **Campaign protocol** (resolved). `campaign_protocol.patch:7-11,19-28,36-37,45-46,53-56,63-66` replaces the Linux checks and launcher, names both reviewers and drops the SSH copy.
3. **Linux publication and training claims** (resolved). `README.patch:14,22-32,40-41` identifies private publication, retires the tailnet service and drops the two-machine claim.
4. **Live handoff and site** (resolved). `handoff.patch:8-23`, `index.patch:7-8` and `README.patch:7-8` identify the active plan, remove the Linux claim and date the old overview.
5. **Home checkout and branch tools** (not resolved). Same missing switch as Astra 4. `README.md:15` still goes straight from tagging to retirement despite `scripts/branch_prune.py:71-73`.
6. **Approval counts** (resolved). `README.md:11-13,31` and `checks.md:8-14` match the current lists and separate the old run. The recorded comparisons show no new failing test.

## New blocker

**Pre-merge main gives opposite orders for new baselines.** `AGENTS.patch:17-18` retires scripted play, while the untouched `AGENTS.md:152-157,205-208` still mandates AO for every baseline and preserves the exception. Following that rule changes the approved experiment. The A2 branch's `notes/decisions/v3/noao_baseline/hypothesis.md:9-15` requires purchase order only. Apply the shared document changes with the A2 merge, or state in the new paragraph that the older AO instructions below apply only to historical runs and all new work must use the A2 branch's rules until merge (`AGENTS.md:152-169` on that branch).
