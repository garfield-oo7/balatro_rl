# Ablation A2: brief for the A2 thread (14 Dec 2026, 16:20 SGT, from the Mac home thread)

## Owner's instructions (14 Dec)

- "go ahead with A2, makes sense to me now ... build it out and let me know once this is done."
- "use the council at every step and open a new thread for this."

So this thread builds, launches and reads out Ablation A2, with a **council at every step**: GPT-6.3 Astra (codex
`gpt-6.3-astra`, reasoningEffort high), Claude Opus 5.5 (claudeAgent `claude-opus-5-5`, effort high) and Gemini 4
Neon (antigravity `gemini-4-neon`, thought_level high; Neon only, never another Gemini model; if Neon is unavailable,
drop the seat and say so). Run it as the tstack council skill says (github.com/t3dotgg/tstack `skills/council/SKILL.md`;
a copy was used in night 2): `orchestrator_capabilities` once, then three `delegate_task` calls in parallel, read-only,
role review; check each finding against the code or data as it arrives; no edits while a delegate reviews the same
checkout; save each answer to `notes/decisions/advisor/v3_a2_<step>_<model>.md` with local paths shortened (no
`/Users/<name>` in committed files); record a score per delegate per round; fight scope creep. Steps that need a
council: (1) this plan and the launch infrastructure, (2) the evaluator and recipe diff, (3) the pre-launch check
(tests, smoke, job copy, module), (4) after each night, (5) the readout.

## What A2 is and why

v3.0 (30M steps, gamma 0.998, GAE lambda 0.98, v3 reward) won 8.3% of V3_DEV games. Ablation A (gamma 0.99, lambda
0.95, legacy reward) won 11.6%, 3 of 3 copies higher, but it changed five things at once, and the legacy reward
brings three problems: softlock-as-loss applies only under the v3 reward, the legacy reward pays again for blinds
replayed after Hieroglyph/Petroglyph (A bought Hieroglyph in about 30% of games), and it punishes skipping. A2 =
v3.0's recipe with only `--gamma 0.99 --gae-lambda 0.95`, v3 reward unchanged, on current `main` (softlock-as-loss,
visit-cap fix). Hypothesis and reading: `notes/decisions/v3/ablation_a/readout_draft.md` section "Next pass"; write
A2's own one-page `hypothesis.md` here before launch (exploratory rule: pooled V3_DEV win rate within about 1 point
of A and 2-3 points above v3.0's 8.3% with 2 of 3 copies higher -> v3.1 takes gamma 0.99 / lambda 0.95 with the v3
reward; near v3.0 -> the legacy-reward package carried the gain). A2's Hieroglyph rate and skip tags are readouts.

Read first: `AGENTS.md`; `notes/campaign_protocol.md`; `notes/decisions/v3/ablation_a/` (hypothesis.md,
readout_draft.md, morning_prep.md, paired.py, curve_table.md); `notes/decisions/advisor/v3_curves_council_*.md`;
`notes/decisions/v3/night2_launch_log.tsv`; `notes/decisions/v3/decisions.md`; `notes/minimum_tests.md`.

## Already in progress (from the home thread)

- **Evaluator and recipe change**, branch `v3-a2` (from origin/main 5fad5af3), written by a subagent of the home
  thread: `scripts/v3_eval.py` records per game the tag taken at each SkipBlind (`skips`: ante, slot, tag) and the
  vouchers redeemed by key; the readout adds `mean_blinds_distinct` (distinct ante/slot pairs beaten; the wrapper's
  blind counter counts Hieroglyph replays twice), `SkipBlind/<tag>` and `RedeemVoucher/<key>` per game, and
  `win_rate_by_skips`; `tests/test_v3_trainer.py` gains `ABLATION_A2` (run name `v3_0_short`). The home thread pushes
  `v3-a2` and messages this thread when it is ready. Your step 2 is the council on that diff; then merge it.
- **Python setup** `.venvs/py-v3a2` (built 14 Dec from `uv pip freeze` of `.venvs/py-v3`; identical package list,
  no `balatro_native` yet). Build the engine into it from the A2 job copy:
  `native/fetch_jackdaw.sh ~/personal_projects/balatro_rl/archive/jru/native_obs/jd_cb107f4.bundle`, then
  `cd native && VIRTUAL_ENV=$H PATH=$H/bin:$HOME/.cargo/bin:/opt/homebrew/bin:$PATH maturin develop --release --uv`
  with `H=~/personal_projects/balatro_rl/.venvs/py-v3a2`. **Never run `maturin develop` into `.venvs/py-v3`**: it
  would repoint v3.0's and Ablation A's setup at the new engine. Record the new `_native.abi3.so` sha256.

## Launch infrastructure: reuse night 2's, adapted

Night 2's scripts are in `notes/decisions/v3/ablation_a/` and `jobs/v3a/`: `supervisor_v3a.sh` (launchd job:
resumes a dead copy from its newest checkpoint with sha256 checked against `artifacts.jsonl`, at most 4 times;
guard and RSS sampler; backstop kill; then the V3_DEV evaluation and `curves_v3a.sh`), `balatro.v3a.supervisor.plist`,
`guard_v3a.sh`, `rss_sampler.sh`, `hb.sh`, `curves_v3a.sh`, `curve_table.py`, `export_rows.py`. Lessons that must carry
over:
- **Run every long job under launchd** (`launchctl bootstrap gui/$(id -u) <plist>`), never from an agent's shell:
  on 13 Dec processes started from the agent session were killed three times without a trace.
- **`ProcessType` Interactive**, not Standard: as a Standard (daemon) job the copies ran at about 500 steps/s instead
  of 700-800.
- `KeepAlive` false, `AbandonProcessGroup` true; each copy in its own process group (`perl -e 'setpgrp(0,0); exec
  @ARGV' caffeinate -i env TZ=Asia/Singapore ...`); the Mac's clock is IST, so `--stop-at` needs `TZ=Asia/Singapore`.
- Throughput: 3 copies x (2 torch + 3 native threads) on 15 cores, 700-800 steps/s per copy.

**Two nights.** 30M steps take about 11 h, longer than the 9 h window (23:00-08:00 SGT, AGENTS.md "Compute"). Night 1:
fresh start at 23:00, `--stop-at 07:40` (resume bundle), backstop 07:50, no resume after 07:30. Night 2: resume from
the 07:40 bundles at 23:00, finish about 01:30, then the 1,000-deal V3_DEV evaluation (`--workers 12 --chunks 12`,
about 15 min), then the curve points for A2 (5, 10, 15, 20, 25M and final, first 200 deals) so A2 joins the v3.0 and A
curves. The supervisor must start the copies fresh when no checkpoint exists and resume otherwise; keep
`--keep-ckpt 2 --keep-ckpt-at 500000` (one checkpoint per million steps is kept by default, so the curve points exist).
Each night needs the owner's approval of that night's job list, with the `pmset -g batt` line in the request.
Recipe command: `ABLATION_A2` in `tests/test_v3_trainer.py` plus `--seed K --run-name v3_0_short_sK --stop-at 07:40
--keep-ckpt-at 500000`.

## Before launch (minimum tests, AGENTS.md)

Job copy `jobs/v3a2/run` = APFS clone of the pushed head (`notes/decisions/disk/move_home.md`) plus a `.venvs`
symlink; native build as above; `pytest tests/test_v3_*.py tests/test_ao_rule.py` with `.venvs/py-v3a2`; one smoke of
the real job (about 32,768 steps per copy; manifest shows reward v3, gamma 0.99, lambda 0.95, the new module sha256 and
the head), and a 10-deal `v3_eval.py` run of the smoke model showing the new fields; then gate A6 at 10 minutes into
the real launch (>= 450 steps/s per copy, overflow and subsample totals 0). Native changed since v3.0
(softlock-as-loss), so say whether the golden-record check is needed.

## After

The after-run steps in AGENTS.md: rows into `data/v3/v3_dev_eval.csv` with `export_rows.py` (recipe `v3.0-short`),
readout with the council, lab-notebook entry 77 (draft; publishing is an open owner question), README row, the
chart in `~/scratch/visuals/balatro_rl/`. Report to the owner in SGT with "Decision needed" first. Never delete files
without the owner's approval of a path list; nothing on the Linux box (retired, final).
