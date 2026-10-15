# AGENTS.md

Guide for any coding agent working in this repository. `CLAUDE.md` imports this file; keep
project knowledge here, in one place.

## What this project is

A reinforcement-learning agent for the card game Balatro, built as a **learning project**:
the owner is new to RL and wants to learn RL and Balatro strategy while producing one honest,
reproducible result and reusable pieces for the Balatro RL community. Explaining *why* is part
of every change, not an afterthought. Current state: Level 1 (hand play, scripted-free shop)
on the Red Deck at White Stake, trained in the `jackdaw` simulator with MaskablePPO. Best
model so far, run03, beats 3.44 ± 0.35 blinds per run on the 300-seed panel; no run has won a
game (Ante 8) yet, and none is expected to until the shop is learned.

Problem levels used throughout: **L1** hand play only (play/discard, shop ignored),
**L2** one or more antes with a scripted shop, **L3** the full run including the economy.

## Setup and commands

Python 3.13 virtual environment at `.balatro/` (created with `uv`; packages pinned in
`requirements.txt`). Always run project code with `.balatro/bin/python`; nothing is installed
globally.

```bash
uv venv .balatro --python 3.13 && uv pip install --python .balatro/bin/python -r requirements.txt
.balatro/bin/python scripts/sim_smoke.py 20                                    # simulator alive? prints steps/s
.balatro/bin/python -m pytest -q                                               # tests
.balatro/bin/python scripts/train_ppo_baseline.py --timesteps 1000000 --n-envs 8 --seed 0 --run-name <name>
.balatro/bin/python scripts/evaluate.py --seeds 300 --model runs/<name>/final.zip
.balatro/bin/python scripts/export_tb_curves.py <name> [...]                   # TensorBoard scalars -> data/training_curves.csv
.balatro/bin/python scripts/build_results_page.py                              # regenerate site/results_dashboard.html
.balatro/bin/tensorboard --logdir runs                                          # http://localhost:6006
```

A 1M-step run takes ~7 minutes, a 5M-step run ~33 minutes, at ~2,300–2,500 steps/s with 8
envs on the owner's Apple Silicon MacBook. Launch anything over 2 minutes in the background
with output to `runs_<name>.log` and check the log; `--resume runs/<name>/ckpt/<file>.zip`
continues a run up to `--timesteps` total in the same folder.

Stack versions that matter: jackdaw @ e66de78 (git HEAD, package name `jackdaw`, repo
`TylerFlar/jackdaw-balatro`), stable-baselines3 2.9.0, sb3-contrib 2.9.0, gymnasium 1.4.0,
torch 2.14.1, balatrobot 1.5.2. Details and the install gotchas in `notes/phase0_log.md`.

## Repository map

| Path | What it is |
|---|---|
| `README.md` | Index, published links, results table, direct answers to the owner's original questions |
| `01_rl_primer.md` (+ `.pdf`, `site/rl_primer.html`) | RL from zero, each concept mapped to Balatro. §8 is the experiment loop; §12 maps concepts to projects |
| `02_research_survey.md`, `03_github_projects.md`, `04_game_interface_and_platforms.md` | Research digests: papers, ~45 repos, how to connect to the real game |
| `05_recommended_roadmap.md` | Phases 0–4 with exit criteria, timeline, how to contribute upstream |
| `scripts/balatro_wrappers.py` | `make_base_env`, `RunWrapper`, `make_env`: the env every script uses |
| `scripts/train_ppo_baseline.py` | MaskablePPO training; `BalatroStatsCallback` logs `balatro/*` scalars; checkpoints in `runs/<name>/ckpt/`, model at `runs/<name>/final.zip` |
| `scripts/evaluate.py` | Fixed-seed panel evaluation, `run_panel(policy, n_seeds, seed_offset, label)` |
| `scripts/export_tb_curves.py`, `scripts/build_results_page.py` | Data export and the generated results page |
| `scripts/sim_smoke.py` | Random agent; the "is the simulator working" check |
| `tests/` | pytest; currently the dead-end regression test for `RunWrapper` |
| `data/*.csv` | **Single source of truth for every published number** (see Data) |
| `site/*.html` | Explainer pages (primer, project map, first step, lab notebook, results page); same design tokens in each |
| `notes/phase0_log.md` | Environment facts, speeds, gotchas, Phase 0 TODOs (real-game bridge not done) |
| `notes/design_ideas.md` | Owner's play experience turned into agent design (oracle hand play, economy, joker synergy) |
| `notes/decisions/*.tsv` | Decision trail for experiment campaigns (`show-me-your-work` format) |
| `notes/upstream/` | Bug report drafts with runnable reproductions for jackdaw and sb3-contrib; not yet filed |
| `notes/skills_review.md` | Why each of the 28 skills in `.claude/skills/` was adopted or adapted, and proposed next skills |
| `runs/`, `runs_*.log` | Models, checkpoints, TensorBoard logs; git-ignored, never committed |

## The environment and its traps

`make_base_env` builds `BalatroGymnasiumEnv(adapter_factory=DirectAdapter, back_keys=["b_red"],
stakes=[1], max_steps, seed_prefix, reward_shaping)`: Dict observation, `Discrete(500)` action
space with `action_masks()`, jackdaw's 21 action types compiled into a per-step action table.
`RunWrapper` (always use it; `--raw` exists only to reproduce run01) changes four things, each
the fix for a failure that actually happened:

1. **Idle actions are masked.** Sort/swap actions (types 15–20) are always legal and change
   nothing; run01 learned to press SortHandRank forever (1,243 steps per episode, 0 blinds).
2. **Our reward table**: +1 per blind beaten, +1 per new ante, +10 win, −1 loss, −0.02 per
   step. jackdaw's shaped table makes stalling cheaper than losing; ours makes an infinite
   stall (−2 discounted at γ 0.99) strictly worse than losing. Reward terms encode the
   objective only; strategy ideas (straights, economy jokers) go in as features, teachers,
   or baselines, never as reward (see `notes/design_ideas.md`).
3. **Honest metrics.** jackdaw's `balatro/rounds_beaten` counts rounds *reached* (incremented
   at blind select) and only with `reward_shaping=True`; "1.0" meant "beat nothing".
   `RunWrapper` counts blinds actually beaten from `raw_state` and reports
   `run/blinds_beaten`, `run/ante`, `run/won` at episode end. In TensorBoard this is logged
   under the legacy name `balatro/mean_rounds_beaten`; the CSV calls it `mean_blinds_beaten`.
4. **Dead ends end the episode as truncated.** jackdaw can enumerate zero legal actions
   mid-episode (seen under The Hook with an empty hand); sb3-contrib masks with −1e8, not
   −inf, so an all-false mask becomes a uniform draw and `step()` raises `IndexError`.
   `RunWrapper` returns truncated with a `run/dead_end` record; training logs them to
   `runs/<name>/dead_ends.jsonl` and `balatro/dead_ends`.

More facts you will otherwise rediscover:

- Each parallel env needs its own `seed_prefix` (`TRAIN{index}`); episode seeds are
  `f"{seed_prefix}_{episode_count}"`, so shared prefixes play identical runs.
- Raw game state: `env._inner._adapter.raw_state`; ante at `raw_state["round_resets"]["ante"]`;
  phase strings `blind_select`, `selecting_hand`, `game_over`.
- The SB3 observation truncates to 8 hand cards, 5 jokers, 2 consumables (`balatro_spec.py`
  max counts) although the engine models growing slots (Negative jokers, vouchers). Fine for
  L1; L2+ needs raised caps or a set encoder. Figures in `notes/phase0_log.md`.
- `BalatroGymnasiumEnv()` without `adapter_factory=DirectAdapter` fails.
- Episode length is capped by `--max-steps` (600); run01 used 2000, which is why its steps
  per episode are not comparable.

## Experiment protocol

Every training run follows the same loop, and a run that skips a step is not reportable:

1. **Name and hypothesis.** `runs/<name>/`; one change from a named parent run. State the
   hypothesis before launching.
2. **Launch in the background**, output to `runs_<name>.log`. Within the first 50k steps check
   the sanity signals: `balatro/mean_rounds_beaten` above the random floor (0.00), mean
   episode length well below `--max-steps`, `approx_kl` roughly 0.005–0.01, entropy falling
   gradually (not to 0 by 200k steps: that was run01's collapse). A run whose policy stalls
   is stopped and diagnosed, not left to finish.
3. **Evaluate on the fixed panel**: `--seeds 300 --seed-offset 100000` (seed ids
   100000–100299), greedy, and sampled when it adds something. Every agent uses the same
   panel, so results are paired; training never sees these seeds (training uses
   `seed_prefix` strings, evaluation uses the integer offset). The ± printed is the 95% CI
   across the panel for *that one model*.
4. **Record** a row in `data/runs.csv` and `data/eval_summary.csv`, the histogram rows in
   `data/eval_histogram.csv`, the curves via `export_tb_curves.py`, then rebuild the page.
   Save evaluator stdout under `notes/decisions/` and a decision row in the campaign TSV.
5. **Write the lab-notebook entry** (`site/lab_notebook.html`): next number, same structure
   as entries 9, 11 and 12 (files line, Command, Observed, What this does and does not mean,
   Learn with primer section references). Update the README results table.
6. **Commit** data, page, notebook, README together; `runs/` and logs stay out.

Comparisons: one trained copy is a sample, not a result. The run02 recipe at 1M steps gave
2.06, 0.79, 0.66 and 0.43 across four training seeds; the panel CI (±0.24) is several times
smaller than that spread. Compare recipes with ≥3 training seeds each and report mean ± sample
sd across seeds; a difference inside the seed spread is "no measurable difference". Compare
only runs with the same wrapper, reward table, `--max-steps` and panel, and say so in the
entry when they differ (run01 vs run02 differs in all of them).

## Data and pages

- `data/*.csv` are the only place numbers live. Pages, README tables and notebook entries
  are derived from them: regenerate `site/results_dashboard.html` with the build script,
  never edit it by hand. When a number is typed into prose, the matching CSV row is the
  source and must agree.
- CSV schemas: `runs.csv` (run, date, timesteps, n_envs, reward, idle_masked, max_steps,
  train_minutes, steps_per_sec, eval_mean_blinds_greedy, train_final_mean_blinds);
  `eval_summary.csv` (agent, mode, n_seeds, mean_blinds, blinds_ci95, mean_ante, ante_ci95,
  max_blinds, max_ante, win_rate, mean_steps, note); `eval_histogram.csv` (agent,
  blinds_beaten, seeds); `training_curves.csv` (run, step, metric, value). Extra seeds of a
  recipe are named `<run>_s<k>`.
- Explainer pages share one visual language: Chakra Petch / IBM Plex Sans / IBM Plex Mono,
  felt green, chip red, gold, with light and dark tokens on `:root`. Copy the tokens from an
  existing page rather than inventing new ones. Each page is self-contained HTML (inline
  SVG/JS, fonts from Google Fonts only).
- Published copies (private artifacts, URLs in `README.md`) are republished from this repo's
  files; the published lab notebook, project map and results page are the owner's
  follow-along view, so republish after a notebook or results change.
- `data/dashboard_page_fragment.html` is a fragment for a hosted dashboard store, not a web
  page; it is kept for reference only.

## Writing for the owner

The owner learns from every artefact. So:

- Each notebook entry says what was done, the exact command, what was observed, what it does
  and does not mean, and which primer section explains it.
- Define an RL term on first use or link it to the primer; say "blinds beaten", "ante
  reached", "training seed" and "panel seed" rather than overloaded words (round, level,
  baseline). Mistakes get a post-mortem entry (entry 7 is the model), not a silent fix.
- Plain prose, no filler; the `technical-writing` and `unslop` skills apply to every page,
  note, README edit and commit message.
- Figures (step-cost constants, slot caps, reward table) in a page come with the file and
  line they came from.

## Code conventions

- Python 3.13, `from __future__ import annotations`, type hints, module docstring that states
  what the script is for and its usage line. Comments explain *why* (the run that motivated
  the line), matching the density in `balatro_wrappers.py`.
- Scripts are run from the project root and import siblings via
  `sys.path.insert(0, str(Path(__file__).resolve().parent))`.
- Keep the seams: `make_base_env` → `RunWrapper` → `make_env`; the `policy(obs, mask)`
  callable in `evaluate.py`; `info["run/*"]` keys as the metric contract. A new reward or
  mask rule lives in `RunWrapper` with a docstring note numbered like the existing four.
- jackdaw internals are reached only through `RunWrapper.raw_state` and the `_action_table`
  (marked `noqa: SLF001`); a new access point is added there, not scattered.
- Tests: pytest in `tests/`, one regression test per failure that cost a run (the dead end
  is the template). Run them before a training launch that changes the wrapper.
- Boundaries validated, insides trusted: `raw_state`, CLI flags and CSV rows are checked at
  the edge; internal helpers assume valid input.

## Git

- Single branch `main`, pushed to the private GitHub repo `garfield-oo7/balatro_rl`. Commit
  when the owner asks or a protocol step says so; small, described commits (what and why,
  first line under 72 characters).
- Never commit `.balatro/`, `runs/`, `runs_*.log`, `tb/`, `__pycache__/` (all git-ignored).
- Two writers never touch the same files: a training session owns its `runs/<name>/`, its
  data rows and its notebook entry; coordinate before editing `build_results_page.py` or the
  notebook while another session is mid-campaign.

## Skills

28 skills live in `.claude/skills/` (adapted from mattpocock/skills and pstack, MIT;
attribution in `ATTRIBUTION.md`, reasons in `notes/skills_review.md`). The ones this project
reaches most: `benchmark-checklist` before reporting any number; `blast-radius` for a
wrapper, reward, mask, seed or evaluator change; `diagnosing-bugs` when a run misbehaves;
`review-diff` before a training launch on changed code; `technical-writing` and `unslop` on
every prose surface; `how` / `why` / `explain-plainly` for teaching the owner. User-invoked:
`/grill-me`, `/grill-with-docs`, `/handoff`, `/wait-what`, `/explain-plainly`, `/correct`,
`/teach`, `/retro`, `/in-your-own-words`, `/sharpen`. The `correct` skill's rule table and the
proposed project skills (`experiment`, `eval-protocol`, `read-ppo-log`, `page-numbers` lint)
are not written yet; see `notes/skills_review.md` §4.

## Devices and the real game

The owner's MacBook (Apple Silicon) is the training machine. Balatro is owned on Steam
(licence covers macOS) and as the native iOS app, which cannot be modded or read. The real
game is reached through `coder/balatrobot` (JSON-RPC over HTTP, port 12346, Lovely +
Steamodded mod); jackdaw's `BridgeAdapter(LiveBackend)` and `jackdaw validate` compare the
simulator against it. None of this is set up yet (Phase 0 TODOs in `notes/phase0_log.md`);
nothing in training depends on it.

## Glossary

- **Blind**: one of three fights per ante (Small, Big, Boss). **Blinds beaten**: the project's
  main metric, counted from game state at episode end.
- **Ante**: a set of three blinds; a run is won at Ante 8 (`run/won`). Red Deck, White Stake
  throughout.
- **Panel**: the fixed 300 evaluation seeds (offset 100000); **training seed**: the `--seed`
  that initialises the network and the `TRAIN{i}` episode streams.
- **Greedy / sampled**: argmax action vs. draw from the policy at evaluation.
- **Dead end**: a state where jackdaw offers no legal action; ends the episode as truncated.
- **Stall**: a policy that repeats idle actions until the step cap (run01).
- **Recipe**: wrapper + reward table + hyperparameters + step budget; a run is one trained
  copy of a recipe.
