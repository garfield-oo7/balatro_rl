# Independent re-check (blockers only): `main` clean-up proposal (17 Dec 2026)

Reviewer: Gemini 4 Neon (read-only). Checked requested commit `335a7576` and current `main-cleanup` `HEAD` `bea76c71` (landed during this re-check with fixes for Astra's re-check notes), against `a2-two-step-tarot` (`680be479`), `jackdaw-rust-upgrade` (`b751e99e`), and proposal tags `11db0fa0` / `f721e53f` / `97f4f3f7` / `cc0f4660`.

Verdict at `bea76c71`: **PASS — 0 blockers.** Every earlier blocker from Neon (1–6) and Astra (1–4, plus Astra's re-check blocker) is resolved, and the fixes add no new blocker. (At `335a7576` alone, three items—the home checkout switch in `README.md`, the pre-merge AO scope clause in `AGENTS.patch`, and the merge-time `Setup` reminder in `handoff.patch`—were still open; `bea76c71` closed all three.)

All six patches under `notes/decisions/disk/main_cleanup/proposed_text/` pass `git apply --check` on `bea76c71` (and `335a7576`); `AGENTS.patch` and `README.patch` three-way merge cleanly (`git merge-file` exit 0) with `a2-two-step-tarot`; `branch_tools_after_topology.patch` parses cleanly and keeps `scripts/branch_inventory.py:31` (`TEXT_GLOBS`) unchanged for `reader_audit.tsv`.

---

## Neon's earlier blockers (`main_cleanup_review_neon.md`)

1. **`AGENTS.patch`: missing file citation, A2 AO1 disclosure, and broken heading cross-reference** — **resolved.**
   - `notes/decisions/disk/main_cleanup/proposed_text/AGENTS.patch:13-20`: explicitly discloses that up to 16 Dec agents used scripted reorder AO1 at shop exits, labels A2 as trained/scored with AO1 on jackdaw 0.2.3 (408/3,000 V3_DEV, 13.6%), qualifies `notes/decisions/v3/ablation_a2/readout.md` as `(on a2-two-step-tarot until it merges)`, and contrasts it with the No-AO baseline on jackdaw 1.3.0.
   - `AGENTS.patch:31-36`: removes the broken cross-reference to `README.md "Python environment and the two machines"` and the ssh/rsync copy rule.
   - `AGENTS.patch:77-78`: updates `AGENTS.md:188` from `systemd launches` to `launchd launches`.

2. **`campaign_protocol.patch`: broken Linux/systemd commands and rules contradicting `AGENTS.patch` and 13/17 Dec decisions** — **resolved.**
   - `notes/decisions/disk/main_cleanup/proposed_text/campaign_protocol.patch:7-11`: replaces `systemctl --user list-units ...` with `launchctl list | grep balatro` and `uptime -s` with `sysctl -n kern.boottime`.
   - `campaign_protocol.patch:25-28,37`: switches launch/monitoring to `launchd` (`jobs/v3a2/supervisor_v3a2.sh`, verified present) and `scripts/v3_eval.py`.
   - `campaign_protocol.patch:45-46`: aligns step 6 review rule with `AGENTS.patch:86-87` (Gemini 4 Neon and GPT-6.3-Astra, blockers only).
   - `campaign_protocol.patch:54-55`: removes the ssh copy to the other machine from step 7.
   - `campaign_protocol.patch:63-66`: replaces `"campaign_lau""nch.sh"` (removed by `remove-1a.txt`) with `"train_ppo_""baseline"` and deletes the `systemd-run` cgroup pitfall.

3. **`README.patch`: retired Linux tailnet server presented as live; Linux/both-machines text on line 133** — **resolved.**
   - `notes/decisions/disk/main_cleanup/proposed_text/README.patch:13-14,22-32`: replaces the 24 Oct tailnet live-copy block (`http://lostcase.taile462c1.ts.net:8080/`, `balatro-site`, `systemctl`) with the 15 Dec private claude.ai artifact note (`notes/decisions/v3/decisions.md`) and records that the Linux tailnet copies stopped on 13 Dec 2026.
   - `README.patch:40-41`: removes the Linux `--subproc` and "on both machines" clauses from `README.md:133`.

4. **`notes/decisions/handoff.md` actively misleading; secondary `site/index.html` and `README.md:14` stale pointers** — **resolved.**
   - `notes/decisions/disk/main_cleanup/proposed_text/handoff.patch:4-26`: replaces the 27 Nov header with 17 Dec 2026, prepends `## Current` marking Round 33/34 historical, points to `notes/decisions/v3/decisions.md` (noting newest rows are on `a2-two-step-tarot`), states the 17 Dec owner order (branch clean-up → `main` clean-up → performance pass with Neon → No-AO baseline, launch waiting on owner), retains `jobs/v3a2` through baseline close-out, and links `notes/decisions/v3/two_step_tarot/build_plan.md` on a2.
   - `notes/decisions/disk/main_cleanup/proposed_text/index.patch:7-8`: removes the Linux/Tailscale serving claim from `site/index.html:5`.
   - `notes/decisions/disk/main_cleanup/proposed_text/README.patch:7-8`: labels `site/project_overview.html` in `README.md:14` as historical (October 2026 plan; current state in `notes/decisions/handoff.md`).

5. **Retiring `origin/jackdaw-rust-upgrade` breaks `scripts/branch_inventory.py` and `scripts/branch_prune.py`, and omits the home-checkout switch** — **resolved** (scripts fixed in `335a7576`; home-checkout switch added in `bea76c71`).
   - `notes/decisions/disk/main_cleanup/proposed_text/branch_tools_after_topology.patch:19-20,27-29,36-37`: sets `DURABLE = ("main",)` and drops the `ahead_jru` query and column in `scripts/branch_inventory.py`; zero live `jackdaw-rust-upgrade` code refs remain.
   - `branch_tools_after_topology.patch:56-59`: sets `DURABLE = ("refs/remotes/origin/main",)` and removes `"jackdaw-rust-upgrade"` from `PROTECTED` in `scripts/branch_prune.py`, keeping worktree protection (`scripts/branch_prune.py:71-73`).
   - `notes/decisions/disk/main_cleanup/README.md:18-24` (added in `bea76c71`): gives the exact 6-step order including checking `~/personal_projects/balatro_rl` is clean and idle (`git status`, `lsof +D`), switching it from `jackdaw-rust-upgrade` (`b751e99e`, confirmed still checked out) to `main` and fast-forwarding it (step 4), applying `branch_tools_after_topology.patch` on `main` (step 5), and deleting remote (`--force-with-lease=jackdaw-rust-upgrade:b751e99e`) then local (`git branch -d`) (step 6).

6. **`notes/decisions/disk/main_cleanup/README.md` stale pre-split counts** — **resolved.**
   - `notes/decisions/disk/main_cleanup/README.md:11-16,39-42`: matches the exact verified counts—`remove-1a.txt` 172 (71 scripts, 101 tests), `remove-1b.txt` 12 (4 scripts, 8 tests, `reader_audit.tsv` −40/+1 rows), `remove-1c.txt` 60 (deferred), `decisions.tsv` `second-pass` 73—and marks `dry_run_pytest.txt` superseded by `checks.md:8-14`.

---

## Astra's earlier blockers (`main_cleanup_review_astra.md` and `main_cleanup_recheck_astra.md`)

1. **Approval summary describes a different deletion** — **resolved.**
   - Same evidence as Neon 6: `notes/decisions/disk/main_cleanup/README.md:11-14,39-42` and `checks.md:8-14` match `11db0fa0` (1a 172 + 1b 12 + audit −40/+1), defer 1c (60), and separate `dry_run_pytest.txt`.

2. **A2 attribution and post-merge setup (`py-rust023` vs `py-j130` / `py-v3noao`)** — **resolved** (`README.patch` updated in `335a7576`; merge-time `Setup` reminder added in `bea76c71`).
   - `AGENTS.patch:13-20` labels A2 as AO1 on jackdaw 0.2.3, qualifies the readout branch, and distinguishes the No-AO baseline on 1.3.0.
   - `README.patch:63,74-75` removes the hardcoded `py-rust023` test command and defers to `AGENTS.md "Setup"` (which remains `py-rust023` on pre-merge 0.2.3 `main`).
   - `handoff.patch:19-21` (added in `bea76c71`) explicitly instructs updating `AGENTS.md "Setup"` on merge of `a2-two-step-tarot` to `py-j130` (tests) and `py-v3noao` (job). Both shared-file patches (`AGENTS.patch`, `README.patch`) are disjoint from a2's edits and verified clean under three-way merge (`checks.md:16`).

3. **Closed campaign and storage instructions (`campaign_protocol.md` and `handoff.md`, keeping `jobs/v3a2`)** — **resolved.**
   - Same evidence as Neon 2 and Neon 4; `handoff.patch:17-18` explicitly retains `jobs/v3a2` through No-AO baseline close-out.

4. **Branch tools and retirement sequence** — **resolved** (`bea76c71`).
   - Same evidence as Neon 5: `branch_tools_after_topology.patch:19-20,27-29,36-37,56-59` and `notes/decisions/disk/main_cleanup/README.md:18-24`.

5. **Astra re-check new blocker (`main_cleanup_recheck_astra.md:25`: pre-merge `AGENTS.md` AO contradiction)** — **resolved** (`bea76c71`).
   - `AGENTS.patch:17-19` now explicitly states that from 16 Dec every new arm, baseline and evaluation route runs without AO, and that any instruction in `AGENTS.md` or the notes keeping AO applies only to runs before 16 Dec 2026, without conflicting with `a2-two-step-tarot:AGENTS.md:152-169`.

---

## New blockers introduced by the fixes

None.
