# Main cleanup review at 878af117

## Blockers

1. **The approval summary describes a different deletion.** In `notes/decisions/disk/main_cleanup/`,
   `README.md:14-21,27-31` asks for 235 files under `remove-now` and 11 more in 1b. There is no
   `remove-now` class in the current table. `review_brief.md:25-28,43-44` defers 1c and identifies that
   test run as an earlier selection. The distinction matters for path-list approval (`AGENTS.md:137`).
   Replace the summary with links to the exact lists in `11db0fa0` (172 in 1a and 12 in 1b), list the
   audit edit with 1b, and exclude the 60 files in 1c. Label the earlier run separately.

2. **The proposal misattributes A2's result and points to the wrong setup after the merge.**
   `proposed_text/AGENTS.patch:13-15` says the network made every decision from the v3 reset onward.
   A2 used scripted joker ordering in training and evaluation (`a2-two-step-tarot`, here called `a2`,
   `notes/decisions/v3/ablation_a2/readout.md:3-6` and `notes/decisions/v3/decisions.md:41-42,56`).
   Its cited readout is absent on pre-merge main. `proposed_text/README.patch:25,36-37` directs tests to
   `py-rust023` while a2's `requirements-rust.txt:1-5` installs 1.3.0. The old engine fails the baseline
   checks (a2 `notes/decisions/v3/noao_baseline/night_plan.md:93-96`). Label A2 as AO1 on 0.2.3,
   qualify the readout path by branch until merged, and distinguish the new No-AO baseline on 1.3.0.
   Point the merged setup and test instructions to `py-j130` and the job to `py-v3noao`. Since a2 edits
   both documents, defer those edits until merge or explicitly exempt the disjoint documentation hunks
   from `review_brief.md:20-21`.

3. **The next thread still gets the closed campaign and the wrong storage instructions.**
   `notes/campaign_protocol.md:9-14,60-63,73-76` still sends it to `systemctl`, an Opus-or-Neon review
   and an SSH copy before job removal. `notes/decisions/handoff.md:3,30-32` sends it to a Round 34
   Sol council. The patch changes only launch and monitoring (`proposed_text/campaign_protocol.patch:3,20`).
   Replace the active handoff with a pointer to a2 `notes/decisions/v3/decisions.md:65,69-71` and mark
   the old handoff historical. Use launchd checks, the Neon and Astra checkpoint reviews, and Mac-only
   retention (decision line 31). Explicitly keep `jobs/v3a2` through baseline close-out. Its models and
   evaluation are inputs to the baseline (a2 `notes/decisions/v3/noao_baseline/make_job_copy.md:20-22`).

4. **Retiring the branch breaks the retained branch tools.** `review_brief.md:36-37` retires
   `jackdaw-rust-upgrade`. After pruning its remote ref, `scripts/branch_inventory.py:27-28,35-36,116-118`
   aborts on an unknown revision. `scripts/branch_prune.py:30-31,71-73` refuses to retire the branch
   itself, and its next applied batch would fail verification *after* deletion because it requires both
   remote heads (`:123-140,149-151,169-170`). Make main the sole durable ref and remove the hard-coded
   `ahead_jru` query before reuse, or explicitly retire both commands as historical records. For this
   transition, switch the clean home checkout off the old branch onto main, merge the old tip, push,
   verify that origin/main contains that tip and the remote archive tag resolves to it, then retire the
   approved refs. Keep the worktree protection.

## Checked and fine

- The deletion sets match the lists in both trial commits. No 1a or 1b dependency surfaced in v3, the
  A2 launch scripts, the No-AO checks, the planned move tests, the fingerprint inputs or the data READMEs.
  The CSV audit found no new or stale rows and no missing frozen paths in `11db0fa0` or `97f4f3f7`.
- Keep the recorded data, logs, notes and site. Historical commands do name removed scripts, including
  `site/lab_notebook.html:544,1579` and `notes/decisions/data_csv_gz/trial/readers_before_after.sh:13`.
  Publish the promised pre-cleanup tag and point readers to it beside `README.md:126` so they can find
  the original code without editing the notebook.
- All patch contexts matched both main and a2. The home checkout was clean on `b751e99e`, matching its
  remote-tracking ref. Its unique changes only add Mac cleanup records. A plain merge preserves them.
  I ran no training, evaluation, smoke or test suite.
