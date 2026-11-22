# Round 30 choice-of-lever council: brief (round 1, both seats)

Written 23 Nov 2026 by the Round 30 thread. Both seats (Sol: gpt-6.2-sol, xhigh, priority; Opus: claude-opus-5-5,
high) get this same file and work independently. AGENTS.md "Autonomy": the council passes when both seats AGREE with
no open objection, at most 3 rounds; after that the more conservative option is taken.

Repository root for every relative path below: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes` (branch
`round30`, head of `jackdaw-rust-upgrade` plus this brief). Git-ignored raw data lives in the home checkout
`/home/lostcase/personal_projects/balatro_rl/archive/` (for example `archive/round29/`).

## The goal and where we are

The project's aim is an agent that wins Balatro, Red Deck, White Stake (a win = beating the Ante 8 Boss, 24 blinds).
The headline is the panel win rate on the fixed 300-deal panel (100000-100299, three training copies, 900 games).
The bar to move on to Blue Deck is a 50% panel win rate in two evaluations in a row. The current reference,
**LHF2RR78AOa4** (the three fixed shop13c finals, observation v2, greedy, plus scripted test-time rules: LH v2 hand
play from Ante 4 including the face-down bosses, R/RR/RR78 score-checked shop trades and rerolls, AO joker reorder),
wins **28 of 900 (3.1%)** on the panel. Round 29 (LHF) raised blinds by +0.153 per deal [+0.108, +0.197] on 1,000
fresh deals, but its win effect is unresolved: 105 vs 104 wins in 3,000 paired games, 8 gained / 7 lost, win difference
+0.0003 [-0.0022, +0.0029] per game. The last several rounds each added blinds through a scripted test-time rule;
the panel win rate has moved from 22 to 28 of 900 across Rounds 27-29.

## The question

**Which single next experiment (Round 30) is most likely to raise the win rate from LHF2RR78AOa4, and can its effect
be measured at an affordable cost?** Blinds stay the progress metric while wins are rare, but rank candidates by their
plausible effect on wins.

For your recommended lever and for each serious alternative, give:
1. the hypothesis, in one or two sentences, and how it moves the win rate;
2. a forecast in wins (points of win rate), not only in blinds, with the reasoning and the data it rests on;
3. the share of games the lever can act on (exposure), measured from existing records where possible;
4. the primary measure and its pairing, and the deals and Mac hours needed to resolve a realistic effect. For scale:
   Round 29's 1,000 deals (3,000 paired games) read wins to about +/-0.25 points. Flag any lever whose plausible
   win effect is below what a feasible block can see, and say what it would be judged on instead;
5. the facts that must be gathered (no games, or a small pilot) before a plan can be written, and a stop rule;
6. how it relates to the shop26 Stage C thread (below), so the two do not duplicate or collide.

You may also argue that the next round should not be another scripted test-time rule (for example a facts pass, a
learning lever, or a measurement of the honesty of our own wrapper and scripted layers). Say so plainly if you think
that, with reasons.

## Hypothesis to test, not a finding

Entry 68 and the Opus verdict note put forward: **"deck strength at Antes 7-8 limits wins."** Treat it as a
hypothesis. The deaths show where games end, not why. If you rely on it, say what evidence would confirm or refute it
and whether that evidence already exists in the records.

## Candidates (neutral list; add others)

- A stronger deck by Ante 7 (the shop and economy).
- A boss-aware check at Ante 8 (Amber Acorn, Violet Vessel and Crimson Heart end most Ante 8 losses).
- A House refinement in LHF (its largest cost cell).
- A learning or training lever (imitation of the scripted rules, a teacher, or another training change).
- A no-games facts pass first, on why Ante 7-8 games die, from the existing Round 29 outs; or the audit's P1
  reachability readout of our wrapper and scripted layers.
- The audit's P5 (a faster LH with analytic draw odds and a value for unused hands) or P6 (LHF's sampling model).
- Something else, with reasons.

## Read before proposing

Point at the files; recompute numbers you rely on rather than copying them.
- `notes/decisions/handoff.md`, top section ("Current: Round 29 ... next is a choice-of-lever council for Round 30").
- Lab notebook entry 68, `site/lab_notebook.html` (anchor `round29-lhf-face-down-bosses`): failure analysis, losses
  by ante, Ante 8 bosses, the seven lost and eight gained wins, "What this suggests next".
- `notes/decisions/rust_port/advisor/round29_verdict_opus_r1.md`, Q3 (first F fight table, where the carried games
  end, 14% vs 31% wins at Ante 8).
- `data/round29_lhf_980000/pairs.csv` (3,000 pairs; `scripts/round29_record.py check` reproduces the readout) and
  `notes/decisions/rust_port/round29/stageB/readoutB.json`.
- Raw Stage B outs and panel outputs: `/home/lostcase/personal_projects/balatro_rl/archive/round29/` (per-game
  checkpoints with blind, hand, shop and AO streams; see `notes/decisions/rust_port/round29/retention.md` for the
  layout). Earlier recorded blocks: `data/round27_rr78_966000/`, `data/round28_b1_stage1/`, and the panel rows in
  `data/jackdaw_0.2.3/` (`shop_baseline/*/runs.csv`, `eval_summary.csv`).
- The previous lever council: `notes/decisions/rust_port/advisor/next_after_round27_{sol,opus}_r{1,2}.md`, and
  `next_after_shop25_{sol,opus}_r1.md`.
- **Earlier negatives you must account for.** A proposal close to one of these must say what differs:
  - shop22 (RB, R scored against the coming boss): stopped on low exposure, 24 of 450 games differed; Water, Needle
    and Wall invisible to a one-hand score (README row "shop22"; `notes/decisions/rust_port/shop22/`).
  - Round 24 (clear-the-target shop scorer facts): reading "little to act on" (`notes/decisions/rust_port/round24/`;
    handoff section "Round 24").
  - Round 28 (B1, a $0 floor at the last shop before the Ante 8 Boss): pilot stop, net +1 flip in 388 pairs; median
    boss-entry cash $27 -> $3, boss outcome changed in 3 games (`notes/decisions/rust_port/round28/`,
    `advisor/round28_result_{sol,opus}_r1.md`, entry 67).
  - The training-side results: shop12 and shop18 teacher passes (no measured reading), shop18d - shop18c +0.252
    (training luck is large), README results table rows shop12-shop19.
- `notes/decisions/external/taggarttufte_audit.md`, section 5 (proposals P1-P10) and section 0.
- `notes/design_ideas.md` (the owner's own play; ideas from it may be features, teachers or baselines, never reward
  terms).
- `README.md` results table (rows shop17 onward) and `AGENTS.md` (goals, glossary, rules below).
- shop26 Stage C draft: `/home/lostcase/.t3/worktrees/balatro_rl/shop26-stageC-f8e822f7e1c468e4/notes/decisions/rust_port/shop26/stageC_prereg.md`
  (branch `shop26-stageC`; a draft, not frozen; copy jokers Blueprint/Brainstorm, a copier teacher, and the AO2-vs-AO
  baseline test LHF2RR78AOa4 vs LHF2RR78AO2a4; waits on an owner answer). Stage B result: entry 65, README row
  "shop26 Stage B".
- The campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (last 100 rows) for spent and reserved deal
  blocks and measured costs per game on the Mac.

## Hard constraints

- **Joker reorder never drops** (AGENTS.md "Joker reorder: never drop it"): every arm keeps AO or a better version.
- **AO2 stays out of the baseline** until its dedicated AO2-vs-AO test (planned in shop26 Stage C).
- **Never a reward term.** Strategy ideas go in as features, teachers, baselines or test-time rules.
- **LHF admission.** The pinned code admits LHF only on the Round 29 routes; every candidate that evaluates
  LHF2RR78AOa4 or a variant on fresh deals needs its own admission in its own plan (a build cost to count).
- **Deals:** 980000-982499 stay reserved for Round 29 (980000-980999 played; the rest unplayed but not free). Never
  reuse spent deals for a verdict.
- **One change from the named baseline**, paired by deal, with pre-registration before any game (campaign protocol
  step 2).
- **Machines:** the Mac (15 cores, 24 GB) when idle and on charge plays a late game about 3 times faster than the
  Linux box; Linux for identity checks and as fallback. Round 29 measured about 96-117 worker-seconds per game on the
  Mac at 12 workers.
- shop26 Stage C is a separate thread on the same three copies. Say how your lever relates to it.

## Your limits

Read-only: no code edits, no commits, no games, no training. Small diagnostics on existing records are welcome (at
most 2 cores, a few minutes each; use `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python` or system `python3`).
Write scratch files only under `/tmp/round30_lever_<seat>/`. Do not touch the home checkout
`/home/lostcase/personal_projects/balatro_rl` other than reading `archive/`.

## Output

One Markdown note, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round30_lever_sol_r1.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round30_lever_opus_r1.md`

Plain language (the owner is learning RL). Cite file paths (with line numbers where useful) for every number. Mark
which numbers you recomputed and which you took from a file. Sections: recommendation; hypothesis and scope; forecast
and exposure; measure and cost; facts and stop rules before a plan; relation to shop26 Stage C; alternatives ranked;
open risks. End with exactly one line starting `RECOMMENDATION:` naming the Round 30 lever in one sentence.
