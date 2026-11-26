# AGENTS.md

Guide for any coding agent working in this repository: what the project is for, how to get it
running, what happens after every experiment, and which skill to reach for. Details that
change often (file layout, CSV columns, conventions) live in `README.md`, the lab notebook and
the code's docstrings; read those when you need them rather than expecting them here.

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
   fix. Explain a term on first use or link it to the
   primer (`01_rl_primer.md`, published at the link in `README.md`).

   **Questions for the owner go first.** When a reply needs the owner's decision or input, open
   it with a section headed "Decision needed" holding each question as one short line, with its
   options and your recommendation. The reasons come underneath, under their own heading; the
   rest of the reply (results, progress) follows after that.
   Every reply that is still waiting on the owner repeats the open questions in full, including short
   status replies and heartbeat check-ins. Never write "see Decision needed above": the owner should not
   have to scroll up to find what is being asked.
2. **One honest, reproducible result.** Numbers come from the fixed evaluation panel with
   confidence intervals and multiple training seeds, never from a single lucky copy. An
   agent that beats more blinds because it found a loophole (stalling, reward hacking) is a
   failure to write up, not a result.
3. **Reusable pieces for the Balatro RL community**: wrappers, evaluation tooling, bug
   reports and fixes upstream (jackdaw, balatrobot, sb3-contrib), and clear write-ups.

Training runs in the `jackdaw` simulator with MaskablePPO; the real game (via balatrobot) is
for validation later. Problem levels: **L1** hand play only, **L2** antes with a scripted shop,
**L3** the full run including the economy. The agents now play the full run with their own
shop (L3: shop02 and shop03 on the Rust engine, entry 43). Wins are still rare, about 1% of
panel games, and the agent's own shop now wins about as often as the scripted shop C: shop03
won 8 of 900 own-shop games on 6 deals (100060, 100065, 100154, 100230, 100236, 100261),
shop03 + C 10 of 900 (`notes/decisions/rust_port/first_campaign/results/per_ante.txt`).
A steady win rate needs a better learned shop and economy.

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

Two machines share the work, and both run everything on the CPU and give the same numbers.
**Machine policy (owner, 26 Nov 2026; replaces 18 and 21 Nov).** Counted games run on the **MacBook** (15 cores,
24 GB) first: it plays a late game about 3 times faster than the Linux box at W=8 (`round28/facts/data_facts.md`).
The **Linux box** (8 cores, 14 GB, a GPU the project does not use) does builds, tests, reviews and small identity
fixtures. It plays counted games only where the frozen plan qualifies it in advance: the plan names the stage, its
identity check, and a forecast that beats waiting for the Mac. Otherwise the job waits for the Mac. A plan frozen
before 26 Nov keeps its machines unless amended. Before a Mac launch, check the Mac is free (`ssh mac uptime`, no
project job running) and on charge (the power rule below). One frozen, independent job stays ready for the Mac while
code is built (campaign protocol step 3, "Mac job queue").

**MacBook power rule (owner, 18 Nov 2026).** Training and evaluation jobs run on the MacBook only when it is on
charge, or with the owner's permission:
1. Before each Mac launch, run `ssh mac 'pmset -g batt'`. If it says `Now drawing from 'AC Power'`, launch, and put
   the line in the launch log row.
2. If the Mac is on battery, ask the owner in the thread whether to run there, and start a 5-minute timer that wakes
   the thread (a background `sleep 300` with `run_in_background`).
3. If the owner says yes, launch on the Mac. If the owner says no, or has not answered when the timer fires, run the
   work on the Linux box when the frozen plan qualifies Linux for it, and otherwise wait for AC power. Log which
   happened.
Small checks that are not training or evaluation (`git pull`, `pmset`, `ls`, sha256 lists) need no power check.

Before a run or a panel, print `scripts/machine.py` and size `--workers` and concurrency from
it: on the Linux box one training run already fills the cores, so seeds run one after the
other, and 12 panel workers swapped. **When one panel is split into processes that run side by side, give each
process games in proportion to its workers, so all of them finish together** (owner, 25 Nov 2026). Example: 60,000
games on the Mac's 15 workers as 4 + 4 + 4 + 3 workers is 16,000 + 16,000 + 16,000 + 12,000 games. Shop26 Stage C2-O
split them 16,000 / 16,000 / 14,000 / 14,000, and its 3-worker batch finished last. Code, data and notes move through git (commit, push,
pull). Files git cannot carry (models, raw results) move over ssh with rsync from an explicit file list, never a
whole-folder or deleting sync, and are checked by sha256 on arrival. No bundles. Never copy a Python setup between
machines. Details and measurements: `README.md` "Python environment and
the two machines" and `notes/decisions/linux_dev_box_audit.md`.

## Storage and housekeeping (owner, 17-18 Nov 2026)

Decided in the disk-space review (`notes/decisions/disk/`: reviews, `synthesis.md`, each step's path list and
manifest). It found the same data copied many times over in throwaway folders and git bundles on the Mac. The rules
that came out of it:
- **One home, same path on both machines:** `~/personal_projects/balatro_rl`. The old Mac folder `~/jru` is retired;
  nothing new goes there. On Linux, work happens in T3 worktrees of that repository; the main checkout stays on `main`
  and serves `site/` (`balatro-site.service`, system Python, 127.0.0.1:8090, tailnet http :8080).
- **Branches:** `jackdaw-rust-upgrade` was merged into `main` on 18 Nov 2026. Work still lands on
  `jackdaw-rust-upgrade`; merge it into `main` (a plain merge, never a rewrite) when `main` should catch up.
- **Engine:** the Rust engine only. The Python engine is retired; its setups are gone, and the rebuild recipe for
  re-checking an old result is `notes/decisions/disk/python_engine/README.md`. Tests that need it skip with a reason.
- **Job copies:** `jobs/<experiment>/{build,run}` inside the home, made as APFS clones of a committed, pushed head
  (recipe: `notes/decisions/disk/move_home.md`). Never `git clone` of a bundle, never a new folder elsewhere. Models come
  in by explicit copy with sha256, never the whole `runs/`.
- **Checkpoints:** train with `--keep-ckpt 2` (newest two, one per million steps, recovery sources), plus
  `--keep-ckpt-at STEP...` for checkpoints the plan names. Leaving the flag out keeps everything, as before.
- **Finished panels:** `scripts/finalize_panel.py OUT` compresses `results.json` and `ckpt/*.jsonl` with a
  verified read-back; `rust_shop_panel.py --record-from` reads the `.gz`.
- **Close-out storage step** (`notes/campaign_protocol.md` step 7): compress panels at their source before any
  transfer, verify the copy on the other machine, and only then, with the owner's approval of the path list,
  finalize (which removes the plain files); write
  `notes/decisions/<experiment>/retention.md`, copy what git cannot carry to the other machine, move kept files to
  `archive/<experiment>/`, remove the job copies, print `scripts/disk_report.py`. Pre-registrations estimate disk use.
- **Archive:** `archive/` in the home (git-ignored) holds closed experiments. `archive/jru/<old path>` holds what was
  kept from `~/jru` (models, finals, raw results, logs; `notes/decisions/disk/step*_manifest.tsv.gz` give every file's
  sha256 and where its other copy lives). The shop13c finals are `archive/jru/shop20_work/run/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`.
- **Second copies:** models and raw results that existed on one machine only were copied to the other's
  `~/balatro_backup/from_mac/` or `from_linux/` (sha256 lists in `notes/decisions/disk/backup/`). Before removing any
  model or raw file, find its other copy in those lists and re-hash that copy on the day (the lists are snapshots),
  so a last copy is never removed.
- **Linux worktrees (owner, 26 Nov 2026):** at most the coordinator's tree plus two scratch worktrees per active
  experiment. Each new worktree costs about 4 GB on ext4 (a full `data/` copy) until the gzipped CSVs land on its
  branch. Reuse a tree where it is safe; a third scratch tree needs a logged reason (concurrent edits that must stay
  apart). Finished trees go on the close-out path list.
- **Clean-up approvals:** anything that removes files goes to the owner first with its path list.

## Tests and reviews: the minimum, then run (owner, 14 Nov 2026; trial rules 26 Nov 2026)

The owner judged the testing over-engineered: too many layers, and the same smokes and regressions rerun after every
small fix. Rules:
- Keep one short standing list of critical checks, `notes/minimum_tests.md`, and run that. Add to it rarely and only
  for a failure that really happened.
- While fixing, run the tests of the files you changed. At the final code run one suite of the changed paths, with
  the platform-dependent checks on the machine that will play.
- **One real-job smoke per changed launch path**, at the final code. Its receipt carries over to a later change only
  when that change is shown to sit outside the code, inputs, config, host environment and output path the smoke ran.
  A new or changed runtime path gets its own smoke. A docs-only or offline-analysis pass reuses the frozen game path's
  valid receipt and checks the analysis on retained inputs. Smoke deals stay outside the counted panel.
- No clean-clone regression unless `native/` or the observation code changed in the pass.
- **Code review: at most 3 rounds** (the fresh Sol reviewer, "The advisor"). The first brief states the acceptance
  properties; each blocking finding names a probe that reproduces it; one fixer closes the whole list against those
  probes. At round 3, a mechanical fix is accepted by its named probe, with a logged final acceptance. A judgment or
  integrity blocker at round 3 stops the stage, which shrinks under a new freeze. Verdict reviews stay independent.
- Do not start training at the end of a machine window because the window allows it: start as soon as the minimum list
  passes and the approved plan's gates are met.
- If the same tests keep being rerun, stop and find out why (a plan that asks for too much, review rounds that each
  change code), write it down, and fix the process rather than run again.
- **Trial and measurement.** The rules dated 26 Nov (this section's smoke, suite and review rules and the Mac job
  queue) are on trial for two passes: Round 33 Step 1 (told on 26 Nov; where its frozen plan differs, the plan
  wins) and the next pass after it. `scripts/preflight.py` is a standing check from 26 Nov (`notes/minimum_tests.md`).
  The two trial passes log the time rows in campaign protocol "Time log".
  The thread that closes the second pass compares them with `notes/decisions/ops_audit/time_audit.md` in
  `notes/decisions/ops_audit/trial_review.md` and brings it to the owner.

## Joker reorder: never drop it (owner, 22 Nov 2026)

The scripted joker reorder at the shop exit (AO, flag `ao=True` in `scripts/rust_scripted_shop.py` `ARMS`) is worth
+0.31 blinds per game (lab notebook entry 47). Every baseline, treatment and evaluation route keeps it, as AO or a
better version such as AO2 (`ao2=True`). Rules:
- A new arm sets `ao` or `ao2`. Only the owner can waive this for an arm, with explicit sign-off. The council cannot.
- The arms without a reorder are the 16 legacy arms in `scripts/ao_check.py` `LEGACY_NO_REORDER_ARMS`: A, B, C and
  the other arms from before AO, plus LH, LH2 and OH, which tested a rule on its own. They exist only to re-check old
  results. Adding to that set needs the owner's sign-off.
- `tests/test_ao_rule.py` fails when an arm outside the legacy set lacks `ao` and `ao2`, when the legacy set changes,
  or when a route constant (`ROUND27_ARMS`, `ROUND28_ARMS`, `ROUND29_ARMS`, `ROUND29_ROUTE_ARMS` and the others it
  scans) names an arm without a reorder.
- `scripts/ao_check.py OUT` fails a finished panel output when an arm has no `ao_log` stream or no reorder event (a
  logged firing with `changed` 1) in all its games. `scripts/finalize_panel.py` runs the same check and refuses to
  finalize such an output unless the arm is a legacy arm.
- Swapping AO2 into a baseline needs its own AO2 vs AO test first.

## After every training run

1. Evaluate on the shared panel (same seeds, same mode as every earlier agent) and record the
   rows in `data/` with the export scripts; the CSVs are the only place numbers live.
2. Rebuild the results page (`scripts/build_results_page.py`), republish it and the lab
   notebook, and **give the owner the published URLs** so they can open the results in a
   browser themselves. The URLs are in `README.md`.
3. Write the lab-notebook entry: command, what was observed, what it does and does not mean,
   which primer section explains it. Update the README results table.
4. **Look at how the agent is failing** (where runs end, what it does in the shop, what the
   histogram's tail looks like, entropy and critic diagnostics) and propose the next
   experiment from that, with the hypothesis stated. Ideas rooted in the owner's own play
   (`notes/design_ideas.md`) are welcome as features, teachers or baselines, never as
   reward terms.
5. Commit data, page, notebook and README together.

## Running an experiment campaign

Each experiment (a pre-registered recipe and its seeds) runs in its own thread, Claude Code or Codex alike,
following `notes/campaign_protocol.md`: pick-up, pre-registration, systemd launches, stop rules, crash recovery,
an advisor round after every finished run and evaluation, and the hand-off to the next thread. Read it before
starting or continuing any training campaign; the current state is in `notes/decisions/handoff.md`.

**New threads run on Opus 5.5 at high reasoning effort (owner, 19 Nov 2026).** Every thread spun up for this project
(`t3_thread_launch`, `create_threads`, or a hand-off at protocol step 8) launches on `claude-opus-5-5` with reasoning
effort **high**, unless the owner names another model or effort for that thread. This replaces the global default of
medium effort for this project.

**Autonomy (owner, 19 Nov 2026; confirmed 26 Nov 2026): the Sol + Opus council approves.** In-scope plans,
pre-registrations, freezes, amendments, lever choice, verdict routes and the next experiment go to a council of Sol
(codex `gpt-6.2-sol`, reasoningEffort high, normal speed) and Opus (`claude-opus-5-5`, high). It passes when both AGREE
with no open objection, at most 3 rounds; log the verdict with the commit and sha256 of what it approved before the
work starts. If it still disagrees after 3 rounds, take the more conservative permitted route, or hold when no route
meets the gates, and log why. Keep going round after round toward the goal (Red Deck, White Stake wins, then the Blue
Deck bar) without stopping to ask.
**Reserved to the owner:** removing or deleting any file (path list first); moving to Blue Deck (tell the owner
first); running on the Mac on battery; waiving the joker reorder for an arm; lifting an explicit owner hold; changing
the project rules (this file, `notes/campaign_protocol.md`, `notes/minimum_tests.md`). Ask the owner only about these,
or when only the owner can answer (how they play, what they want), as one round of questions. Every other question
becomes a council brief. Report each finished step to the owner in plain language.

## The advisor

The **advisor** is a second, stronger model that plans, reviews and decides where the owner has delegated it. Consult
it yourself, unasked, when:
- the owner says "advisor", "consult" or "second opinion";
- a plan is ready to build, or a pre-registration or amendment is ready to freeze;
- a training run, evaluation or measurement has finished (campaign protocol step 6);
- you are unsure between options with real consequences for the experiment.

Use the **advisor tool** (https://code.claude.com/docs/en/advisor): it is on by default in every Claude Code session,
because the owner's `~/.claude/settings.json` sets `"advisorModel": "fable"`. Call it yourself at the moments above;
never ask the owner to run `/advisor`. It reads the whole conversation, so it suits quick checks mid-task. Use a
**fresh GPT-6.2-Sol reviewer** (owner, 9 Nov 2026; T3 `delegate_task` with providerInstanceId `codex`, model
`gpt-6.2-sol`, reasoningEffort high, normal speed, no serviceTier priority; owner, 24 Nov 2026) wherever the protocol
asks for a *fresh* advisor (councils, freezes, close-outs, independent and code reviews) and whenever there is no
advisor tool. A plan, freeze or amendment council is Sol + Opus ("Autonomy"). A code review or an independent check of a result is Sol alone:
it passes on AGREE with no open objection, at most 3 rounds ("Tests and reviews" has the round-3 handling). Brief it with file paths, the
question, its limits (read-only, at most 2 cores of small diagnostics) and an output path under
`notes/decisions/advisor/`. Check every claim against the code or data
before you relay it.

## Fable sub-agents allowed again (owner, 19 Nov 2026)

In this project the global rule "No Fable sub-agents" (owner, 9 Nov 2026, in `~/.claude/AGENTS.md`) no longer
applies. The owner set it while Anthropic usage was running low. Fable (`claude-fable-5-2`) may run sub-agents
(Agent tool `model: fable`) and delegated threads here, the same as Opus 5.5. The council stays Sol + Opus (see
"Autonomy") until the owner changes it.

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
