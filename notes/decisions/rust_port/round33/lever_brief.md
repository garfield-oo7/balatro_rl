# Round 33 choice-of-lever council: brief (round 1, both seats)

Written 26 Nov 2026 (about 02:15 SGT) by the Round 33 thread. Both seats (Sol: gpt-6.2-sol, high effort, normal
speed; Opus: claude-opus-5-5, high) get this same file and work independently. AGENTS.md "Autonomy": the council
passes when both seats AGREE with no open objection, at most 3 rounds; after that the more conservative text is taken
and logged.

Repository root for every relative path below: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3`
(branch `round33`, which holds everything on `round32`). shop26 Stage C's files are on the branch
`shop26-stageC-build`, **not merged yet** (the merge comes after this council). Read them at the pinned commit from
the root above: `git show 2c897faea:<path>` (do not read the `shop26c-run` worktree; its thread may still be writing).

## The goal and where we are

The aim is an agent that wins Balatro, Red Deck, White Stake (a win = beating the Ante 8 Boss, 24 blinds). The
headline is the panel win rate on the fixed 300-deal panel (100000-100299, three copies, 900 games).

Two agents matter here:
- **The baseline, LHF2RR78AOa4**: the three fixed shop13c finals (obs v2, greedy) plus scripted test-time rules: LH v2
  hand play from Ante 4 (LHF at the face-down bosses), R/RR/RR78 score-checked joker trades and rerolls at the shop
  exit in Antes 4-8, AO joker reorder. The network still makes every buy, pack and sale decision; R/RR only trade and
  reroll when a whole-board score check passes. Wins 28 of 900 on the panel (3.1%) and 105 of 3,000 on 980000-980999.
- **The learned agent on its own (AO1C)**: shop13c continued +1M steps (Stage C's P arm, 15 copies), playing its own
  shop and its own hands, plus AO1. 560 wins in 30,000 games (1.87%), about 14.6 blinds per game (Stage C C2-O).
  This is not comparable with the baseline's numbers (different hand play, no R/RR).

**Round 32 (just closed, entry 73 `round32-shop-records`)**: a facts pass on the baseline's shop records. Phase 1
gated 26 rules; Phase 2 replayed the first decision of eight late rules. Result: **all eight late rules unresolved
("unvalidated horizon")**, no win-rate estimate, no ranking, no pilot. Five of six target cells could not validate at
the frozen allocation (a fact knowable before the freeze and never checked); the Ante 8 Boss could and missed on
missing-draw width (AUC lower bound 0.640 vs the 0.70 gate). Cost: about 400 commits and 46 advisor reports.

**shop26 Stage C (closed, entry 72 `shop26-stageC-training`, on `shop26-stageC-build`)**: AO1 inside training (O)
UNRESOLVED (B_O -0.030 blinds, 95% CI [-0.181, +0.122], 15 against 15 copies); the copier teacher (OT) changed buying
but did not take; the realised copy sd is 0.201 blinds, so 15 against 15 copies detects about 0.21 blinds at 80%
power.

## The question

**What should Round 33 be?** Pick one lever (or one cheap first step toward a lever) with the best plausible effect on
the panel win rate per unit of cost, and say how its first step could rule it out cheaply.

The owner asked (25 Nov 2026) to **"give the agentic shop a better try; I think we have very few tries for that right
now"**. Treat that as real weight for learned-shop levers (training changes to the network's shop decisions), not as
an exclusion of scripted rules. Count for yourself how many past rounds trained the shop itself versus hand play,
noise or test-time rules (README results rows shop01-shop26; entries 40-72).

### Candidates on the table (hypotheses, not findings)

1. **Stage C's recommendation: teach the learned shop score-checked upgrades from rules R and RR**
   (`git show 2c897faea:notes/decisions/rust_port/shop26/stageC/closeout/next_step_proposal.md`, candidate 1). First a
   no-training same-state check: how often R/RR's score check passes at the learned agent's own shop exits in Antes 4-6
   where the agent made no trade.
   - **A fact the handoff got wrong; check it.** The handoff called Round 32's shop records "the natural input" to that
     check. They are not: Round 32 recorded the *baseline*, where R/RR/RR78 already ran at Antes 4-8 shop exits, so
     passing R/RR trades left untaken at those exits are near zero by construction (RR stops when R finds no passing
     trade after its rerolls, or at its cap or floor; `scripts/rust_scripted_shop.py` `rr_step`). The learned agent's
     records are Stage C's C2-O games (60,000 AO1C games; Linux copy
     `/home/lostcase/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m{1..4}/`: `results.json`, `manifest.json`, per-game
     `ckpt/*.jsonl` with recorder streams blinds, hands, game_end and shop counts). They hold **no saved shop states**.
     A same-state check therefore needs either a deterministic greedy replay of each copy on its deals up to the shop
     exit, or a fresh capture with R/RR's check run in shadow (log what it would do, never act). Say which, and how its
     identity is checked cheaply. Arm `RAO` (R with the network's own hand play, shop21 Stage A) already exists.
2. **Other learned-shop levers.** Examples, none endorsed: train the shop head with the scripted hand player in the
   loop (so shop learning sees late-game value it currently cannot reach); a teacher from RR78 or from the owner's own
   shop habits (`notes/design_ideas.md`; features or teachers, never reward terms); fix the cash hoard (C2-O median
   entering-shop cash $76 at Ante 5, $153 at Ante 8, interest capped at $5 a round, no voucher ever redeemed) through
   what the network sees or can do, not through reward.
3. **A repaired copier teacher (OT v2)**: Stage C does not recommend it as a blinds lever (low exposure).
4. **Scripted rules or a narrower facts step from Round 32's Phase 1 records.** Allowed, but Round 32's Phase 2
   readouts are not evidence (see the reporting rule below).
5. **Something else**, with the evidence.

## What each seat must give

1. **Recommendation and hypothesis** in one or two sentences.
2. **The route to the headline win rate.** Which agent is trained (if any), in which stack it is evaluated, against
   which control. A teacher that only teaches the network what RR78 already does at test time adds nothing to
   LHF2RR78AOa4; say how your lever can beat the baseline, or why a learned-only comparison (AO1C vs AO1C) is still the
   right first step toward it.
3. **Feasibility before anything is built** (process note rule 1, below):
   - the exposure count (how many games or decisions the lever can touch, from existing records where possible;
     recompute, do not copy);
   - a **numeric kill threshold stated now** for the cheap first step (Stage C's "if they are rare" has no number);
   - the detectable effect with copies as the unit (sd 0.201 blinds per copy mean for AO1C copies; baseline copies are
     fixed, so their unit is the deal), and whether the lever's plausible effect clears it;
   - for any same-state or replay design: the minimum label support per target and the best attainable bound at the
     planned allocation, before any freeze.
4. **The cheapest first step that could rule the lever out**, its cost in Mac and Linux hours and disk (measured
   where possible: Round 32 Phase 1 replayed 1,655 baseline games in 5.09 active Mac hours at W=10; C2-O evaluation
   played 60,000 AO1C games in four shards; Stage C trained 30 lanes of +1M steps on the Mac in about 5.7 h of wall
   time), and the result that would stop it.
5. **What comes after**: if the first step passes, the shape of the experiment (copies, deals, verdict rule, cost).
6. **Alternatives ranked** with one line each; **open risks**.

## Hard constraints

- **Sol's reporting rule (Round 32):** no Round 32 per-cell change or W number is evidence for a strategy, a win-rate
  change or a rule preference. Phase 1 exposure counts are facts; Phase 2 readouts are diagnostics only.
- **Joker reorder never drops**: every arm keeps AO or a better version. AO1 and AO2 stay out of the baseline until
  their own test (Stage C prereg section 10).
- **Never a reward term.**
- **Process note rules** (`rust_port/round32/closeout/process_note.md`): (1) feasibility is the first design gate;
  if no target can pass, do not build; (2) spend review where an outcome can move (one review round and named probes
  for low-impact malformed-input cases); (3) amendments only for cases that can occur; (4) one child for a red test
  plus a fix under 10 lines; (5) pin a stable host identifier.
- **Deals.** Recheck in the campaign log (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`) rather than trusting
  this list: 980000-980999 spent (Rounds 29-32; facts only from now on). 981000-982499 reserved for Round 29
  (unplayed). 983000-985999 and 953000-955999 released unplayed by Round 30, still refused by
  `scripts/rust_scripted_shop.py` outside the Round 30/31 routes. Stage C (prereg section 8,
  `git show 2c897faea:notes/decisions/rust_port/shop26/stageC_prereg.md`) spent 971000-971999, 973000-973999,
  934000-939999, 974000-974999, 922000-926999 (incl. probe 925500-926999); 927000-929999 unspent; 944000-949999 held
  for the AO2-vs-AO test. A facts step uses spent deals only; a verdict uses fresh ones.
- **LHF admission:** pinned code admits LHF only on the Round 29-32 routes; a new route needs its own admission.
- **Machines:** the Mac (15 cores, 24 GB) when idle and on charge; Linux (8 cores, 14 GB) for checks and fallback.

## Read before proposing

- `notes/decisions/handoff.md` (top section).
- Round 32: `rust_port/round32/facts/phase2_result/facts.md` (with section 6), `rust_port/advisor/round32_phase2_result_sol.md`,
  `rust_port/round32/results/phase2_rule_table.md`, `rust_port/round32/closeout/process_note.md`,
  `rust_port/round32/lever_decision.md`, entry 73 in `site/lab_notebook.html` (anchor `round32-shop-records`), the
  Phase 1 table `rust_port/round32/results/phase1_table_v2.tsv`.
- Stage C (via `git show 2c897faea:`): `notes/decisions/rust_port/shop26/stageC/closeout/{next_step_proposal.md,failure_facts.txt,trail_audit.md}`,
  `.../stageC/c1/c1_result.md`, `.../stageC/c2o/c2o_result.md`, entry 72 (`site/lab_notebook.html`, anchor
  `shop26-stageC-training`).
- Earlier R/RR and learned-shop rounds: README rows shop01-shop26 and Rounds 24-31; entries 61 (shop21, R), 64
  (shop25, RR), 65 (shop26 Stage B); `notes/design_ideas.md`.
- Code you may cite: `scripts/rust_scripted_shop.py` (`ARMS`, `rr_step`, `replacement_rule` use), `scripts/rust_shop_panel.py`,
  `scripts/train_ppo_baseline.py`, the Stage C teacher code on `2c897faea`.

## Your limits

Read-only: no code edits, no commits, no games, no training, no Mac access. Small diagnostics on existing records are
welcome (at most 2 cores, a few minutes each; `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python` or `python3`).
Write scratch files only under `/tmp/round33_lever_<seat>/`.

## Output

One Markdown note, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_lever_sol_r1.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3/notes/decisions/rust_port/advisor/round33_lever_opus_r1.md`

Plain language (the owner is learning RL). Cite file paths for every number; mark which you recomputed. Sections:
recommendation; route to the win rate; feasibility (with the kill threshold); first step and cost; what comes after;
alternatives ranked; open risks. End with exactly one line `LEVER: <one sentence naming Round 33's lever and its first
step>`, then one line `KILL: <the numeric result of the first step that stops the lever>`.

Round 1 has no proposal to agree with, so no VERDICT line this round. Round 2 will put a synthesis to both seats for
AGREE or DISAGREE.
