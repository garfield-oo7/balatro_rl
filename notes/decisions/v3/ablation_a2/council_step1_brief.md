# Council brief, A2 step 1: the hypothesis, the launch scripts and the two-night plan (14 Dec 2026)

Council (owner, 14 Dec): GPT-6.3 Astra, Claude Opus 5.5, Gemini 4 Neon, one delegate each, read-only review.
Repository: the worktree you were started in, branch `v3-a2-run`, commit cf6a449d (or later; `git log -1`).

## Your limits

- Read-only. Do not edit, create, commit or delete any file in the repository, under `~/personal_projects/balatro_rl`
  or under `jobs/`. Do not start training, evaluation, launchd jobs or the supervisor. Do not run `dryrun.sh`,
  `install_night.sh` or `prelaunch_check.sh` (the dry run kills processes by name pattern). Reading files, logs and
  `bash -n` are fine, at most 2 cores.
- Answer as your final message in Markdown. The coordinator saves it as
  `notes/decisions/advisor/v3_a2_plan_<model>.md`.
- Report **blockers first**: a problem that would waste a night of compute, lose training state, break the
  23:00-08:00 SGT window, or make the result untrustworthy. Then other findings, at most five, ranked. No style
  notes. Say what you checked and what you could not check. Push back on scope: anything here that does not earn its
  place, say so.

## What A2 is

`notes/decisions/v3/ablation_a2/brief.md` (the owner's instructions and the context) and `hypothesis.md` (the
question, the one change, the reading rule fixed before launch). Background: `AGENTS.md` (Compute, Storage,
the joker reorder, reviews), `notes/campaign_protocol.md`, `notes/decisions/v3/ablation_a/readout_draft.md`,
`notes/decisions/v3/night2_launch_log.tsv` (night 2's kills and the launchd fix), `data/v3/v3_dev_eval.csv`.

## What to review (all in `notes/decisions/v3/ablation_a2/`)

- `night_plan.md`: the scripts, the budget, the steps before night 1, both nights' job lists.
- `env.sh`, `supervisor_v3a2.sh`, `guard_v3a2.sh`, `rss_sampler.sh`, `hb.sh`, `gate_a6.sh`, `install_night.sh`,
  `prelaunch_check.sh`. Night 2's originals for comparison: `notes/decisions/v3/ablation_a/*.sh` and `*.plist`.
- `dryrun.sh`, `fake_train.sh`, `fake_eval.sh` and their output `dryrun_2026-12-14.txt` (five scenarios).
- The trainer behaviour the scripts rely on: `scripts/v3_train.py` (`stop_deadline`, `boundary_callback`,
  `save_bundle`), `scripts/train_ppo_baseline.py` (`--stop-at`, `--resume`, `V3_RESUME_VARYING`, `--keep-ckpt`,
  `--keep-ckpt-at`, `record_artifact`), `scripts/balatro_wrappers.py` `run_dir`.
- Not yet available: branch `v3-a2` (the evaluator fields and `ABLATION_A2`); it gets its own council (step 2).

## Questions

1. **The supervisor across two nights.** Will night 1 start three fresh copies at 23:00 SGT, stop them cleanly at
   07:40 with resume bundles, and start nothing after 07:30? Will night 2 resume all three from those bundles and
   finish, then run the evaluation, curves and evaluator check? Look for races (guard stop vs resume, the stop-at exit
   vs a resume, a copy dying before its first checkpoint, `pgrep -f` patterns, process groups, launchd re-bootstrap).
2. **The hypothesis and its reading rule** (`hypothesis.md`): are the bands sound given 3 copies whose v3.0 spread
   was 6.5-11.8%? Is any confound missing that could make the A2 vs v3.0 or A2 vs A comparison wrong?
3. **The plan**: budget (two nights hold 30M only at about 556 steps/s or more), disk, the pre-launch steps (job copy
   made from a worktree plus a clone of the home `.git`; native build into a new Python setup only), the
   golden-record answer, the smoke. Anything missing that would cost a night?

## Answer format

- One line per question: your verdict.
- Blockers, each with file:line, the failure it causes, and the fix.
- Other findings (at most five).
- A score out of 10 for "ready to launch once steps 2 and 3 pass", and what would raise it.
