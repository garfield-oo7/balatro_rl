# AGENTS.md

Guide for any coding agent working in this repository: what the project is for, how to get it
running, what happens after every experiment, and which skill to reach for. Details that
change often (file layout, CSV columns, conventions) live in `README.md`, the lab notebook and
the code's docstrings; read those when you need them rather than expecting them here.

## This repository is public (owner, 23 Dec 2026)

Everything pushed to any branch can be read by anyone at once. Never commit keys, tokens, private game seeds from
`luna-notes`, or other people's personal details.

`README.md` is the short public introduction. The long results table, the scripts table, the published page links and
the Python environment notes moved to `docs/project_log.md`. Where this file or an older note says "README" for any of
those, use `docs/project_log.md`. Change `README.md` only when the headline result changes.

## Goals

**The aim is an agent that wins Balatro: Red Deck, White Stake.** A win means beating the Boss Blind of
Ante 8 (24 blinds beaten). The headline number is the panel win rate (`win_rate` in the CSVs). Blinds
beaten measure progress while wins are rare. Each experiment's hypothesis states how it moves the
project toward a higher win rate. The three goals below say how to get there.

**Next deck: Blue Deck, White Stake (one extra hand every blind).** The project moves to it once Red
Deck is won *consistently*: a win rate of at least 50% on the 300-seed panel, in two evaluations in a
row (owner, 31 Oct 2026). Both evaluations are recipes judged across their training seeds by the
usual rules, and neither may win through a loophole. When the bar is met, tell the owner first and
explain what changes for Blue Deck before training on it.

1. **The owner learns RL and Balatro strategy.** They are new to RL. Every change comes with
   the reasoning, in plain language, and a mistake gets a post-mortem rather than a silent
   fix. Ask before an experiment decision; explain a term on first use or link it to the
   primer (`01_rl_primer.md`, published at the link in `README.md`).

   **Questions for the owner go first.** When a reply needs the owner's decision or input, open
   it with a section headed "Decision needed" holding each question as one short line, with its
   options and your recommendation. The reasons come underneath, under their own heading; the
   rest of the reply (results, progress) follows after that.
   Every reply that is still waiting on the owner repeats the open questions in full, including short
   status replies and heartbeat check-ins. Never write "see Decision needed above": the owner should not
   have to scroll up to find what is being asked.

   **Post results and status in tables (owner, 25 Dec 2026).** Present experiment results,
   live training heartbeats, per-seed telemetry, side-by-side recipe comparisons, and
   performance/memory breakdowns in clean Markdown tables (consistent with the readout tables
   used across campaign threads) rather than walls of bullet points.
2. **One honest, reproducible result.** Numbers come from the fixed evaluation panel with
   confidence intervals and multiple training seeds, never from a single lucky copy. An
   agent that beats more blinds because it found a loophole (stalling, reward hacking) is a
   failure to write up, not a result.
3. **Reusable pieces for the Balatro RL community**: wrappers, evaluation tooling, bug
   reports and fixes upstream (jackdaw, balatrobot, sb3-contrib), and clear write-ups.

Training runs in the `jackdaw` simulator with MaskablePPO; the real game (via balatrobot) is
for validation later. Problem levels: **L1** hand play only, **L2** antes with a scripted shop,
**L3** the full run including the economy. Since the v3 reset (12 Dec 2026) the agents play L3 with networks
trained from scratch on the Rust engine. Up to 16 Dec they made every in-game decision except the joker order at shop
exits, which the scripted reorder AO1 set; A2, the recipe the next work builds on, trained and was scored that way on
jackdaw 0.2.3 and won 408 of 3,000 V3_DEV games (13.6%; `notes/decisions/v3/ablation_a2/readout.md`, on
`a2-two-step-tarot` until it merges). From 16 Dec no script plays any part of the game (owner, "No scripted play
anywhere"): every new arm, baseline and evaluation route runs without AO, and any instruction in this file or in the
notes that keeps AO applies only to runs before 16 Dec 2026. The No-AO baseline (A2's recipe without AO, on jackdaw
1.3.0) is the next run. Earlier work (rounds 24-34, shop01-shop26,
scripted shops, teachers, lookahead play) is closed. Its results stay in `data/`, the lab notebook and
`notes/decisions/`. Its code is leaving `main` (clean-up of 17 Dec 2026, `notes/decisions/disk/main_cleanup/`); the
tree before the clean-up is the tag `archive/main-pre-cleanup-2026-12-17`.

## Setup

Home on both machines: `~/personal_projects/balatro_rl` (owner, 17 Nov 2026; `~/jru` is retired). One Python 3.13
setup, git-ignored: `.venvs/py-rust023/` (current Rust engine, `requirements-rust.txt`, jackdaw installed from the local
wheel in `.venvs/wheels/` so `engine_provenance()` reports `official: True`). Nothing is installed globally. Recipe and
checks: `notes/decisions/disk/move_home.md`. The old Python engine is retired; to re-check a pre-Rust result, rebuild
its setup from `notes/decisions/disk/python_engine/README.md`.

```bash
.venvs/py-rust023/bin/python -m pytest -q        # tests
```

Training, evaluation and page scripts are in `scripts/`; each has a usage line in its
docstring, and `README.md` has the table. Training runs take minutes to a day: launch
them in the background with output to a log file and check the log. Models, checkpoints and
TensorBoard logs under `runs/` are git-ignored and never committed.

**Compute: the MacBook at night only (owner, 12 Dec 2026; replaces the 18 and 21 Nov machine rules).** Training and
evaluation run only on the MacBook (15 cores, 24 GB), only between 23:00 and 08:00 SGT, and only after the owner
approves that night's launches (one approval per night covers the jobs listed in the request). Before each
launch, run `pmset -g batt` and put the line in the launch log row; if the Mac is on battery, say so in the
approval request. Small checks that are not training or evaluation (`git pull`, `pmset`, `ls`, sha256 lists) need no
approval.

Before a run or a panel, print `scripts/machine.py` and size `--workers` and concurrency from it. **When one panel is split into processes that run side by side, give each
process games in proportion to its workers, so all of them finish together** (owner, 25 Nov 2026). Example: 60,000
games on the Mac's 15 workers as 4 + 4 + 4 + 3 workers is 16,000 + 16,000 + 16,000 + 12,000 games. Shop26 Stage C2-O
split them 16,000 / 16,000 / 14,000 / 14,000, and its 3-worker batch finished last. Code, data and notes move through git (commit, push,
pull). Models and raw results stay on the Mac (see "Storage and housekeeping"). No bundles. The 19 Oct 2026
measurements of both machines are in `notes/decisions/linux_dev_box_audit.md`.

**The Linux dev box is retired (owner, 13 Dec 2026, final).** Everything runs natively on the MacBook: edits, tests,
builds, training, evaluation, scripts, notes and agent threads. Never start work on the Linux box, never `ssh devbox`
for project work, and never plan around it, not even as a fallback or a backup target. Its `~/balatro_backup` holds
copies made up to 13 Dec 2026 (lists in `notes/decisions/disk/backup/`); treat them as a frozen archive and write
nothing more there. The rules below that mention Linux or "both machines" describe history only.

## Storage and housekeeping (owner, 17-18 Nov 2026)

Decided in the disk-space review (`notes/decisions/disk/`: reviews, `synthesis.md`, each step's path list and
manifest). It found the same data copied many times over in throwaway folders and git bundles on the Mac. The rules
that came out of it:
- **One home:** `~/personal_projects/balatro_rl` on the MacBook. The old Mac folder `~/jru` is retired; nothing new
  goes there.
- **Branches** (owner, 17 Dec 2026): `main` is the trunk. Each piece of work runs on its own branch in a T3 worktree
  and lands on `main` by a plain merge, never a rewrite. `jackdaw-rust-upgrade` is retired as the landing branch.
- **Engine:** the Rust engine only. The Python engine is retired; its setups are gone, and the rebuild recipe for
  re-checking an old result is `notes/decisions/disk/python_engine/README.md`. Tests that need it skip with a reason.
- **Job copies:** `jobs/<experiment>/{build,run}` inside the home, made as APFS clones of a committed, pushed head
  (recipe: `notes/decisions/disk/move_home.md`). Never `git clone` of a bundle, never a new folder elsewhere. Models come
  in by explicit copy with sha256, never the whole `runs/`.
- **Checkpoints:** train with `--keep-ckpt 2` (newest two, one per million steps, recovery sources), plus
  `--keep-ckpt-at STEP...` for checkpoints the plan names. Leaving the flag out keeps everything, as before.
- **Finished panels:** `scripts/finalize_panel.py OUT` compresses `results.json` and `ckpt/*.jsonl` with a
  verified read-back; `v3_eval.py --summary-only` reads the `.gz`.
- **Per-game CSVs gzipped** (owner, 24 Nov 2026; `notes/decisions/data_csv_gz/`): every CSV in a
  `data/**/shop_baseline/<cell>/` folder is stored as `<name>.csv.gz`; the tables outside those folders stay plain.
  Code names the logical `<name>.csv` and reads and writes through `scripts/raw_files.py` (`open_text`, `exists`,
  `read_bytes`, `content_sha256`, `csv_files`, `csv_tree`, `write_csv_gz`); `tests/test_data_csv_gz.py` fails on a new
  line that bypasses it. From the Round 33 conversion on, `scripts/gzip_data_csv.py check` passes on the committed tree.
- **Close-out storage step** (`notes/campaign_protocol.md` step 7): finalize panels, write
  `notes/decisions/<experiment>/retention.md`, move kept files to
  `archive/<experiment>/`, remove the job copies, print `scripts/disk_report.py`. Pre-registrations estimate disk use.
- **Finished worktrees** (owner, 24 Nov 2026: "when a thread's work is committed, pushed, and merged or absorbed into
  another pushed branch, and no agent or job is running in it, remove its worktree with `git worktree remove` and
  delete its local branch"). Each is a full checkout. When a thread settles, or at close-out, remove its worktree once
  all of these hold:
  1. After `git fetch`, `git branch -r --contains $(git -C <path> rev-parse HEAD)` lists a durable branch: `main`,
     or the branch the hand-off names. The worktree's own branch on the remote does not count.
  2. `git -C <path> status --short` is empty, and `git -C <path> status --short --untracked-files=all
     --ignored=traditional` lists only `__pycache__/`, `.pytest_cache/` and a `.venvs` that `test -L` shows is a
     symlink. Anything else (`runs/`, `jobs/`, logs, models) goes through the retention step first, or to the owner as
     a path list.
  3. No process has its cwd or an open file in it (`lsof +D <path>`), no systemd unit, timer or scheduled task names
     its path, and the T3 thread that owns it is settled.
  Then run `git worktree remove <path>` and `git branch -d <branch>`; both refuse unmerged or dirty work, so a refusal
  means stop and check. Use T3's worktree tools when T3 made the worktree. This is the owner's standing exception to
  "Clean-up approvals" for the checkout and its local branch only; every other file removal still goes to the owner.
- **Archive:** `archive/` in the home (git-ignored) holds closed experiments. `archive/jru/<old path>` holds what was
  kept from `~/jru` (models, finals, raw results, logs; `notes/decisions/disk/step*_manifest.tsv.gz` give every file's
  sha256 and where its other copy lives). The shop13c finals are `archive/jru/shop20_work/run/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`.
- **Second copies:** models and raw results that existed on one machine only were copied to the other's
  `~/balatro_backup/from_mac/` or `from_linux/` (sha256 lists in `notes/decisions/disk/backup/`). Before removing any
  model or raw file, check those lists so a last copy is never removed.
- **Clean-up approvals:** anything that removes files goes to the owner first with its path list.

## Tests: the minimum, then run (owner, 14 Nov 2026)

The owner judged the testing over-engineered: too many layers, and the same smokes and regressions rerun after every
small fix. Rules:
- Keep one short standing list of critical checks, `notes/minimum_tests.md`, and run that. Add to it rarely and only
  for a failure that really happened.
- One smoke of the real job per pass, at the final code. Rerun it only when a fix touches what the smoke exercises.
- No clean-clone regression unless `native/` or the observation code changed in the pass.
- Do not start training at the end of a machine window because the window allows it: start as soon as the minimum list
  passes and the owner-approved plan's gates are met.
- If the same tests keep being rerun, stop and find out why (a plan that asks for too much, review rounds that each
  change code), write it down, and fix the process rather than run again.

## Joker order: the network learns it (owner, 16 Dec 2026; replaces the 22 Nov AO rule)

Owner: "There should be no scripts at all anywhere ... that dictates game being played in any way." The scripted
joker reorder at the shop exit (AO, AO1, AO2) is retired for new work. Every new arm, baseline and evaluation route
runs with no reorder, and the network orders the jokers itself through its own move actions (arm J,
`notes/decisions/v3/two_step_tarot/`).
- Results trained or evaluated with AO (every round before 16 Dec, v3.0, A, A2, v3.1, the L and S tests) stay as they
  are; their write-ups say AO was on. A comparison with one of them changes AO and the treatment together unless the
  plan adds a no-AO baseline.
- `scripts/ao_check.py`, also run by `scripts/finalize_panel.py`, checks each arm by its own rule (No-AO baseline
  build, 16 Dec). A no-reorder arm (`ao_check.NO_REORDER_ARMS`, now `V3`, the arm `scripts/v3_eval.py` plays when the
  training manifest has no joker layer) must show no AO firing and no scripted swap. An AO arm (`V3AO1` for a manifest
  with `--joker-layer ao1`, and every older AO arm) must still show that AO ran. `tests/test_ao_rule.py` freezes the AO
  arms as of 16 Dec 2026, so a new arm with `ao` or `ao2` fails.
- `scripts/v3_eval.py` scores no-reorder (V3) models only, on the native route (jackdaw 1.3.0 upgrade, unit 6.3,
  `notes/decisions/upstream/jackdaw_130/adapter_design.md`). It refuses a copy whose manifest has
  `--joker-layer ao1`, because AO is a script the native route does not run. So V3AO1 models (A2, v3.1) can no
  longer be scored on this checkout. Their old results keep their route and still read with `--summary-only`.

## After every training run

1. Evaluate on the shared panel (same seeds, same mode as every earlier agent) and record the
   rows in `data/` with the export scripts; the CSVs are the only place numbers live.
2. Rebuild the results page (`scripts/build_results_page.py`), republish it and the lab
   notebook, and **give the owner the published URLs** so they can open the results in a
   browser themselves. The URLs are in `docs/project_log.md`.
3. Write the lab-notebook entry: command, what was observed, what it does and does not mean,
   which primer section explains it. Update the results table in `docs/project_log.md`.
4. **Look at how the agent is failing** (where runs end, what it does in the shop, what the
   histogram's tail looks like, entropy and critic diagnostics) and propose the next
   experiment from that, with the hypothesis stated. Ideas rooted in the owner's own play
   (`notes/design_ideas.md`) are welcome as features, teachers or baselines, never as
   reward terms.
5. Commit data, page, notebook and README together.

## Running an experiment campaign

Each experiment (a pre-registered recipe and its seeds) runs in its own thread, Claude Code or Codex alike,
following `notes/campaign_protocol.md`: pick-up, pre-registration, launchd launches, stop rules, crash recovery,
an advisor round after every finished run and evaluation, and the hand-off to the next thread. Read it before
starting or continuing any training campaign; the current state is in `notes/decisions/handoff.md`.

**Gemini 4 Neon is the main driver; Claude and Astra are reviewers only (owner, 21 Dec 2026; replaces the 19 Nov Opus-5.5-threads rule).** Every build, fix, coding pass, and campaign thread in this project is driven by **Gemini 4 Neon** (`gemini-4-neon-high`). Do NOT use Claude (`claude-opus-5-5`) for building or writing code; Claude (`claudeAgent`) and **GPT-6.3-Astra** (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`) are for **read-only reviews** only (always routed to their native providers `claudeAgent` / `codex`, never Antigravity quota).

**No Sol reviews (owner, 12 Dec 2026; replaces the 19 Nov Sol + Opus council).** Do not use GPT-6.2-Sol as a
reviewer or council member: its reviews fixated on edge cases and pushed the project the wrong way. Reviews now follow
Gemini Neon's process (`notes/decisions/v3/ADVICE.md`): the automated invariant checks before every launch, then fresh
read-only blocker reviews (from GPT-6.3-Astra on `codex` high and/or Claude Opus 5.5 on `claudeAgent` high, reporting
blockers only — a problem that would waste a night of compute or make a result untrustworthy). A second round only when
a fix rewrites core logic. Plan decisions go to the owner. Still the owner's alone: removing or deleting any file (path
list first), launches (see Compute), and moving to Blue Deck (tell the owner first).

**Owner examples are examples (owner, 17 Dec 2026).** When the owner describes a game situation (for example a
Ceremonial Dagger play), treat it as an illustration of why the agent needs a freedom, never as a behaviour to script.
Change what the agent does or may do only when the owner says so explicitly, and even then check first that the change
adds no script and confirm it with the owner before building.

**The network learns everything (owner, 12 Dec 2026).** The v3 reset trains new networks from scratch that make every
decision themselves, joker buying included. Do not add scripts that change what the agent does in the game (lookahead
hand play, scripted rerolls or swaps, joker reordering, and the like); see "Joker order". The plan is Neon's `notes/decisions/v3/ADVICE.md`, accepted as written.

## The advisor

The **advisor** is a second, stronger model that plans, reviews and decides where the owner has delegated it. Consult
it yourself, unasked, when:
- the owner says "advisor", "consult" or "second opinion";
- a plan is ready to build, or a pre-registration or amendment is ready to freeze;
- a training run, evaluation or measurement has finished (campaign protocol step 6);
- you are unsure between options with real consequences for the experiment.

Use the **advisor tool** (https://code.claude.com/docs/en/advisor): it is on by default in every Claude Code session,
because the owner's `~/.claude/settings.json` sets `"advisorModel": "fable"`. Call it yourself at the moments above;
never ask the owner to run `/advisor`. It reads the whole conversation, so it suits quick checks mid-task. For a *fresh*
view (a review round, a verdict on your own work), use the review process in "No Sol reviews" above. Brief the
reviewer with file paths, the question, its limits (read-only, at most 2 cores of small diagnostics) and an output
path under `notes/decisions/advisor/`. Check every claim against the code or data
before you relay it.

## Fable sub-agents allowed again (owner, 19 Nov 2026)

In this project the global rule "No Fable sub-agents" (owner, 9 Nov 2026, in `~/.claude/AGENTS.md`) no longer
applies. The owner set it while Anthropic usage was running low. Fable (`claude-fable-5-2`) may run sub-agents
(Agent tool `model: fable`) and delegated threads here, the same as Opus 5.5.

## Which skill for which task

| When you are about to… | Reach for |
|---|---|
| Report, record or act on any number (steps/s, blinds per run, a comparison) | `benchmark-checklist`, then `principles` → explain-the-number |
| Change the wrapper, reward, masks, env factory, seeds or evaluator | `blast-radius` before, `review-diff` after, `tdd` for the regression test |
| Plan an experiment or a design change | `/grill-me` (or `/grill-with-docs` against the roadmap and survey), then the advisor |
| A run misbehaves: stalls, flat curve, entropy collapse, steps/s drop, eval disagrees with training | `diagnosing-bugs` |
| Run a multi-run campaign or anything the owner reviews after stepping away | `show-me-your-work` (decision trail under `notes/decisions/`) |
| Explain how jackdaw, SB3 or our scripts work; where new code should live | `how`, `codebase-design` |
| Explain why something is the way it is, a post-mortem, where a number came from | `why` |
| Teach the owner a concept or a result in plain language | `/explain-plainly`, `/wait-what`, `/teach` for a longer curriculum |
| Research a technique, a paper's numbers, another Balatro project | `research` (cited note under `notes/research/`) |
| Write or edit any prose: notebook entry, page, note, README, commit message | `technical-writing`, then `unslop` |
| Terminology drifting (round vs blind, level, baseline), a glossary or ADR edit | `domain-modeling` |
| A step only the owner can do at the keyboard (Steam, mods, macOS dialogs) | `wizard` |
| The same mistake twice | `/correct` (encode it as a rule or a check) |
| End of a long session, or before context runs out | `/handoff`; `/retro` for lessons |
| A fuzzy request or a brief for a sub-agent | `/in-your-own-words`, `/sharpen` |
| Editing a skill or this file | `writing-for-agents` |

Why each skill was adopted, and the project-specific skills still to write (`experiment`,
`eval-protocol`, `read-ppo-log`, a page-numbers lint): `notes/skills_review.md`.

## Glossary

- **Blind**: one of the three fights in an ante (Small, Big, Boss). **Blinds beaten**: the
  project's progress metric while wins are rare, counted from the game state at episode end.
- **Ante**: a set of three blinds. **Win**: beating Ante 8's Boss Blind, 24 blinds beaten. **Round**: avoid; jackdaw's
  `rounds_beaten` counts rounds *reached*, which is what misled run01's write-up.
- **Panel**: the fixed set of evaluation seeds every agent plays (300 seeds, offset 100000),
  so results are paired. **Training seed**: the `--seed` that initialises the network and the
  episode streams; training never sees panel seeds.
- **Two meanings of "seed"** (owner, 8 Nov 2026): always say which one.

  | | Training seed (agent copy) | Game seed (deal) |
  |---|---|---|
  | What it is | One trained copy of a recipe: its starting weights and its stream of training deals | One game: deck order, shops, boss blinds |
  | Typical count | 3 per recipe (seed 1, 2, 3) | about 12,000 training deals per copy at 1M steps (never reused); 300 panel deals per copy |
  | Names | `_s1`, `_s2`, `_s3` | training `TRAIN<K>x<worker>_<episode>`; panel 100000-100299 |
  | Shared between agents? | no | the panel is the same 300 deals for every agent |

  A recipe's result is 3 copies x 300 panel games = 900 evaluation games, paired by panel seed.
- **Greedy / sampled**: at evaluation, take the most probable action vs. draw from the policy.
- **Recipe**: wrapper + reward table + hyperparameters + step budget. A **run** is one trained
  copy of a recipe; copies of the same recipe differ a lot (0.43 to 2.06 blinds at 1M steps),
  so a recipe is judged on several seeds, mean ± sample sd.
- **Stall**: a policy that repeats idle actions (sort, swap) until the step cap; run01's
  failure, now masked out.
- **Reward hacking**: scoring well on the reward while doing badly in the game; the reason
  strategy ideas never go into the reward.
- **Dead end**: a state where the simulator offers no legal action; the wrapper ends the
  episode as truncated and records it for diagnosis.
- **Shaped vs sparse reward**: per-blind/ante progress terms vs. only win/loss at the end.
- **Idle action**: sort or swap actions that are always legal and change nothing.
- **L1 / L2 / L3**: hand play only / antes with a scripted shop / the full run.
