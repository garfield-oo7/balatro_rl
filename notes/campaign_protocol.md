# Campaign protocol: how an experiment runs, thread to thread

The working method of the run09/run10 campaign (notes/decisions/run09_campaign.tsv), written down so any agent,
Claude Code or Codex, runs an experiment the same way. One **experiment** (a pre-registered recipe and its seeds,
e.g. run10, teacher01) gets one **thread**. The files carry the state between threads; the conversation does not.

## Steps

### 1. Pick up
1. Read `notes/decisions/handoff.md`, then the last 30 rows of the campaign log it names, then the experiment's
   pre-registration. Run `git log --oneline -15` and `systemctl --user list-units 'run*' 'balatro*' --no-pager`.
2. Check the box against the handoff: what is training (`pgrep -af train_ppo_baseline`), how far each run's log
   has got, what finished. `uptime -s` after any gap: a reboot kills every job (step 5).
3. Write the log's `start` row (show-me-your-work skill). **Done when** the state you see matches the handoff, or
   each difference has its own log row.

### 2. Pre-register before anything trains
Question, hypothesis, recipe (one change from a named baseline), primary verdict rule with its pairing, secondary
readouts, stop rules, monitoring, expected cost measured on this box, and **expected disk use** (job copies, the
checkpoints each run keeps under `--keep-ckpt`, games x recorder output; `scripts/disk_report.py` measures), and **which
machine plays each counted stage** (Mac first; a Linux stage needs its identity check and a forecast that beats waiting
for the Mac, AGENTS.md "Machine policy"). Draft it, the Sol + Opus council approves it (AGENTS.md "Autonomy"; the owner's
reserved decisions stay with the owner), then **freeze**: the council verdict, sha256 and commit in a log row. Every later change is a dated **amendment** row, written before it takes effect.
Seeds are never dropped or replaced quietly; a stopped seed is reported and counts against robustness.

### 3. Launch
- Work in `jobs/<experiment>/` inside the project home, never in a new folder elsewhere: one build copy and one run
  copy per experiment, made as APFS clones of a committed, pushed head (recipe: `notes/decisions/disk/move_home.md`),
  never `git clone` of a bundle. Models come in by explicit copy with their sha256, never the whole `runs/`.
- Training: pass `--keep-ckpt 2` (the newest two checkpoints plus one per million steps) unless the plan names
  other checkpoints to keep.
- **Machines** (AGENTS.md "Machine policy"): counted games on the Mac first, on Linux only where the frozen plan
  qualifies it. Mac launches follow the power rule: AC power, or the owner's permission; without an answer within
  5 minutes, a Linux-qualified job moves to Linux and any other job waits for AC.
- **Preflight** before every training or evaluation launch: `scripts/preflight.py EXPECT.json` on the machine that
  will play. The expectation file is frozen beside the plan and names every input (the script's docstring has the
  keys): job copy, `kind`, the absolute interpreter, its engine wheel sha256 and every package version the plan pins for that machine, host, pins for every model and the
  native module, the models (each with its training `manifest.json`), notes, workers, output, free disk, and on the Mac
  `mac_power`. Paste its summary line into the launch row. A FAIL line names the path and the expected value: fix
  the setup, never the expectation file. Two recoveries change the file, each by a logged amendment row first:
  host drift (write a fresh write-once record under the new host name, the record the launcher will also use, and
  point `host_from` at it in place of any `host`) and a battery launch the owner allowed (`mac_power`
  `"owner:<ts of the owner's row>"`). A plan that qualifies a Linux fallback freezes one expectation file per machine,
  each beside its pinned launch command.
- **Mac job queue** (owner, 26 Nov 2026, on trial): while code is built, the coordinator keeps one job ready for the
  Mac. It qualifies only when it is approved and frozen, independent of results still pending (an approved
  replication or baseline panel with its own deals and output path, for example), and fits the window or has an
  approved resume path. The coordinator of the experiment that owns the job takes the claim: a `claim` row in the
  campaign log (job, machine, expected hours, pinned command), committed and pushed before launch. Before claiming,
  pull and check that the Mac has no open claim (a `claim` row with no later `release` row for it) and no project job
  running; otherwise do not launch. Run the power check and preflight, and arm a finish wake for the thread (a
  Monitor or a `run_in_background` job on its exit file). Write the `release` row when the job ends, or as soon as
  a refused or cancelled launch is confirmed to have started nothing. Production jobs
  take the Mac first. When nothing qualifies, the Mac stays idle.
- Size from `scripts/machine.py`. One run normally fills the Linux box; run two side by side only when measured
  CPU says the run is lockstep-bound (run10: about 2 of 8 cores busy), as an infrastructure amendment.
- Launch every long job (training, panels, readouts) so that T3 or agent restarts cannot kill it. On Linux, a
  **systemd user unit** (`systemd-run --user --unit=NAME --same-dir ...`). On the Mac, `nohup caffeinate -i ...` with
  an exit-code file (example: `notes/decisions/rust_port/round32/p2_launch_runbook.md`). Both get the same preflight
  and a finish wake. Give a panel `--out` so it resumes per game.
- Seed queues: `scripts/run10_lanes.sh` is the pattern (skip if `final.zip` exists, `mkdir` lock per seed).
- Evaluate each seed when it finishes with a queue unit, on the frozen plan's evaluation route, whose arms keep the
  joker reorder (AO or AO2, AGENTS.md "Joker reorder"). `logs/run10_eval_queue.sh` shows the queue pattern only; its
  arms A and C are legacy arms kept for re-checking old results.
- Arm a **heartbeat** before the first unit starts: a T3 `schedule_task` bound to this thread
  (`bindToCurrentThread: true`, interval about 2 h). Its prompt says: check the units, logs and campaign log; take the
  next protocol step; end the turn at once if nothing changed. Log its id. An agent-side wait stops after 2 hours
  and nothing wakes the thread when a unit ends: ft01 sat idle for 39 hours with its results unread.

### 4. Monitor
- Pre-registered stop rules at their steps (KL and clip in the first 500k, blinds at 1M). When one fires: stop the
  seed, keep its folder renamed `*_stopped_<step>`, diagnose, and bring the owner a recommendation.
- Early-warning signs at 300k (monitoring only, not stop rules): pack openings above 2% of actions, rerolls under
  1%, card buys under 4%, or training blinds under half of a healthy seed's.
- Agent-side waits time out after 2 hours; let systemd units do the work and the heartbeat (step 3) wake the thread.

### 5. Recover
A reboot kills all units. Resume each unfinished seed from its last 50k checkpoint with `--resume` into the same
run name (log to `logs/<run>.resume.log`), restart the queues, and log a crash amendment with the steps lost. The
amendment names the resume expectation file for preflight: the frozen one with `resume` set to the launcher's
receipt in the output folder.

### 6. After every finished training run and every finished evaluation: the advisor round
1. Log the result (numbers from the data CSVs or logs, with their source) and commit data plus log together.
   When an arm or a pre-registered verdict finishes, or at the latest once a day while results arrive, also write
   the lab-notebook entry and rebuild the results page (AGENTS.md "After every training run"); interim entries
   are fine and say they are interim. The notebook is the owner's view; the log is the agents'.
2. Send it to the **advisor**: a fresh GPT-6.2-Sol reviewer that did not do the work (owner, 9 Nov 2026): T3
   `delegate_task` with providerInstanceId `codex`, model `gpt-6.2-sol`, reasoningEffort high, normal speed, no
   serviceTier priority (owner, 24 Nov 2026); a new `delegate_task` per round, carrying the earlier findings. Brief it with
   file paths, the question, its limits (no code edits, no runs, at most 2 cores of small diagnostics) and an
   output path `notes/decisions/advisor/<topic>.md`.
3. Check every claim the advisor makes against the data before relaying it; a wrong claim, including your own
   earlier one, gets a superseding log row.
4. Report to the owner and plan next steps from the advisor's input. A plan change that touches the experiment
   (seeds, recipe, verdict rule, stopping) is an amendment: the Sol + Opus council approves it and its log row is
   written before it takes effect (AGENTS.md "Autonomy"). Only the owner's reserved decisions go to the owner, as one
   round of questions.

### 7. Close the experiment
Delete the heartbeat (`delete_scheduled_task`): it wakes this thread only, so the next thread arms its own. Verdict
per the frozen rule; then AGENTS.md "After every training run" (data rows, results page, notebook entry,
README row, failure analysis, next hypothesis); the show-me-your-work audit and independent trail review with an
"Attention" section. Then the **storage step**, in this order:
1. Write `notes/decisions/<experiment>/retention.md`: finals, milestones, raw records, their sha256, where each
   lives, and the exact paths to finalize, move and remove. Check the second-copy lists (AGENTS.md "Second copies").
2. **Compress at the source, before any transfer**, keeping the plain files: `raw_files.gzip_verified` on each
   panel's `results.json` and `ckpt/*.jsonl`, on the machine that played it, writes a `.gz` beside each and checks it
   reads back to the same bytes. It removes nothing.
3. Copy what git cannot carry to the other machine over ssh (explicit file list): the `.gz` files with the panel's
   `manifest.json` and a sha256 list of the bytes sent. On arrival check the bytes and each file's decompressed sha256
   against the retention inventory. A plain transfer happens only for recovery, and is logged.
4. The owner approves the path list (AGENTS.md "Clean-up approvals").
5. With the second copy verified in step 3 and the approval in hand, list the files the finalizer would take in
   each approved `--out` (`results.json`, `ckpt/*.jsonl`) and compare them, path and sha256, with the approved
   inventory and the verified copies. On any difference, hold that folder and log it. Otherwise run
   `scripts/finalize_panel.py` on it at the source: it reuses the matching `.gz`, writes `finalized.json` (each file's sha256 before and
   after), syncs, then removes the plain files. Copy `finalized.json` to the other machine too. A panel format the
   finalizer does not take keeps its plain files until the plan names a verified route.
6. Move the kept files to `archive/<experiment>/`, remove the approved `jobs/<experiment>/` copies, and print
   `scripts/disk_report.py` into the close-out row.
**Done when** all of that is committed and the handoff (step 8) is written.

### 8. Hand off to the next thread
1. Rewrite `notes/decisions/handoff.md` (template below) and commit it.
2. Name the ready Mac job in the handoff (step 3 "Mac job queue"), or write "none qualifies".
3. Launch the next thread with T3 `t3_thread_launch`, workspace `{"type":"root"}`, title the experiment's name,
   message: "Follow notes/campaign_protocol.md; start at notes/decisions/handoff.md." Hand off mid-experiment the
   same way when a thread's context grows long.
4. This thread stops acting on the experiment once the new thread is launched: one thread owns the box at a time.

## Reference

**Reporting to the owner.** Times in SGT (UTC+8); the log stays in UTC. Plain language, the owner is learning RL:
explain a term on first use. A reply that needs a decision opens with "Decision needed" (AGENTS.md, Goals 1);
otherwise lead with the result. Numbers in small tables. Push to GitHub only when asked.

**Time log** (owner, 26 Nov 2026, for the two trial passes in AGENTS.md "Tests and reviews"). Write a campaign log row
with phase `time` for each of these events, `ts` = when it happened (UTC), `decision` = the event name, `evidence` =
the command or log path, `result` = the outcome and, for an end event, the seconds since its start:
`build-start`, `build-end`, `test` (one row per suite or smoke run, with its runtime), `review-request`,
`review-result`, `launch-attempt` (with the preflight summary), `launch-result` (started or refused, seconds since
the attempt), `machine-wait-start`, `machine-wait-end` (which machine, and what it waited for), `first-counted-game`,
`job-end` (the last counted game, or why the job stopped). The trial review reads these rows against
`notes/decisions/ops_audit/time_audit.md`.

**Pitfalls seen in this campaign.**
- `pkill -f` and `pgrep -f` match the agent's own shell when the pattern appears in its command text: split the
  pattern (`"campaign_lau""nch.sh"`) and never kill by a pattern the current command contains.
- A unit started with `systemd-run` and stopped kills its whole cgroup, trainer included; pause a launcher's shell
  with `kill -STOP <pid>` instead when only the launcher must stop.
- A running bash script reads its file lazily: replace a launcher with write-new-then-`mv`, never edit in place.
- A file-pattern check that greps a log before the log exists prints an error, not a zero.

**Handoff template** (`notes/decisions/handoff.md`):
experiment and its pre-registration path; campaign log path; the heartbeat (scheduled task id, or "deleted"); what
is running (units, runs, steps, expected end in SGT); the ready Mac job or "none qualifies"; what finished, with results and log rows; open decisions waiting on the owner; next steps in order;
standing owner instructions in force (e.g. the advisor round); anything unusual on the box.
