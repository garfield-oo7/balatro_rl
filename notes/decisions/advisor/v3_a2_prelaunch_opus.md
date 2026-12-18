# A2 council step 3 (pre-launch check): Claude Opus 5.5, effort high, 14 Dec 2026

Saved by the coordinator from the delegate's final message (wording kept, lightly shortened). Reviewed 421a47e1 and
the job copy at 122e562e. Coordinator's checks: `notes/decisions/v3/ablation_a2/council.md`.

## Verdicts
1. **Step-1 blockers fixed, no new bug: yes.** Re-checked every row of `council.md` against the scripts, including all four of my own step-1 findings. Nothing in the rewrite would cost a night.
2. **Job copy and native build: right.** Head 122e562e, clean tree, the only symlink is `.venvs`. `py-v3a2`'s `.pth` points only at `jobs/v3a2/run/native/python`, module 2b80ad25…; `py-v3` still loads d8ebfb0f… from `jobs/v3`. Nothing points into another job.
3. **Anything left that would cost night 1 or night 2: no script problem.** Outside the scripts: AC power (battery 86% when checked), the lid open, and the smoke's timing.
4. **Smoke pass criteria: not enough as written in `night_plan.md` step 7.** The smoke that actually ran went further and covers the gaps, if it was approved.

## Blockers
None.

## Other findings
1. **The smoke has already run, in daytime, on battery** (logs from 16:57-17:00 SGT). If the owner approved it, record the approval and the `pmset` line in a B3 row of `launch_log.tsv`; if not, tell them. Its 601-632 steps/s is one copy on battery and says nothing about the budget; gate A6 measures that.
2. **Step 7's wording and pass criteria (`night_plan.md:74-77`).** "`recipe_args 1` with `--run-name v3a2_smoke`" reads as appending the name, which leaves `--run-name v3_0_short_s1 ` in the arguments and matches `COPY` (confirmed with harmless test processes). The coordinator's actual command replaces the name, which is right; step 7 should say "replace". The smoke that ran already covered what the criteria should add, and all passed: a stop-and-resume leg (resume from `ppo_49152` passed the replay check on the new module); the supervisor's own `ledger` and `verified` functions on the real `artifacts.jsonl` (all five files verified, including `tail -1` on the duplicate `final.zip` lines); `hb.sh` and gate parsing on real log lines; zero Tracebacks. The resumed `final.zip` sha256 differs from the straight run's (expected: zip timestamps, replay drift).
3. **One change from Ablation A's proven plist (`install_night.sh:26`).** The launchd program is now `/usr/bin/caffeinate -i /bin/bash …` instead of `/bin/bash`. I could not verify that `ProcessType Interactive` still reaches the copies through the extra layer. If it does not, throughput falls toward the roughly 500 steps/s seen under Standard. Gate A6 will show it.

## What I checked
Ran: `night_times` for both nights under /bin/bash 3.2 (install from 08:00, open 23:00, last start 07:30, backstop 07:50 SGT from the IST clock); `kill -TERM -- -PGID` and `${a[*]: -4}`; the `pgrep -f` pattern on test processes; module sha256 and `.pth` targets; job copy head, status, symlinks and size (1.6 GB now, about 5.5 GB expected at the end); `launchctl list` (no old A job loaded); the supervisor's ledger functions and log greps on the real smoke output. Read: all eleven scripts and the dry-run output; the trainer code (`stop_deadline`, `boundary_callback`, `save_bundle` then `ledger_bundle`, `save_final`, `run_dir`, `V3_RESUME_VARYING`, pruning with `--keep-ckpt-every` 1M so the 5-25M curve checkpoints survive; no SIGTERM handler, so a guard or backstop kill leaves no Traceback); Ablation A's plist and launch line. Could not check: which test was skipped; bootout then bootstrap the morning after; whether `ProcessType` reaches the copies through `caffeinate`; lid behaviour.

## Score: 9/10
Would rise to 10 with the owner's confirmation of the daytime smoke in a B3 row, step 7 reworded to "replace the run name" with the four extra checks, and AC power at install.
