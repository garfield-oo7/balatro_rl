# Round 31 choice-of-lever council: brief (round 1, both seats)

Written 23 Nov 2026 by the Round 30 close-out thread. Both seats (Sol: gpt-6.2-sol, xhigh, priority; Opus:
claude-opus-5-5, high) get this same file and work independently. AGENTS.md "Autonomy": the council passes when both
seats AGREE with no open objection, at most 3 rounds; after that the more conservative option is taken and logged.

Repository root for every relative path below: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes` (branch
`round30`). Git-ignored raw data lives in the home checkout `/home/lostcase/personal_projects/balatro_rl/archive/`
(`archive/round29/`, `archive/round30/`).

## The goal and where we are

The aim is an agent that wins Balatro, Red Deck, White Stake (a win = beating the Ante 8 Boss, 24 blinds). The
headline is the panel win rate on the fixed 300-deal panel (100000-100299, three training copies, 900 games). The
bar to move to Blue Deck is a 50% panel win rate in two evaluations in a row. The reference, **LHF2RR78AOa4** (the
three fixed shop13c finals, observation v2, greedy, plus scripted test-time rules: LH v2 hand play from Ante 4
including the face-down bosses, R/RR/RR78 score-checked shop trades and rerolls, AO joker reorder), wins **28 of 900
(3.1%)** on the panel. Rounds 27-29 each added blinds through a scripted test-time rule; the panel win rate moved from
22 to 28 of 900. Round 28 (B1) and Round 30 (DC) stopped early.

**Round 30 (DC), just closed** (lab notebook entry 70, anchor `round30-dc-stop`): a scripted rule that bought
Director's Cut at the first shop offering it with $35+ on entry, then paid $10 to reroll Violet Vessel, Amber Acorn
or Crimson Heart at the Ante 8 Boss. Stage A on spent deals 980000-980999 stopped on its harm rule: blinds before the
Ante 8 Boss **-0.0357 per deal [-0.0664, -0.0049]**. The reroll cannot touch those blinds, so the harm is the $10
purchase. Wins (in-sample, not deciding): 109 vs 105 of 3,000; rerolled games gained 12 / lost 1, bought-but-kept
games gained 2 / lost 9.

## The question

**Which single next experiment (Round 31) is most likely to raise the win rate from LHF2RR78AOa4, and can its effect
be measured at an affordable cost?** Blinds stay the progress metric while wins are rare, but rank candidates by their
plausible effect on wins.

For your recommended lever and each serious alternative, give:
1. the hypothesis in one or two sentences, and how it moves the win rate;
2. a forecast in points of win rate, with the reasoning and the data it rests on;
3. the exposure (share of games the lever can act on), measured from existing records where possible;
4. the primary measure, its pairing, and the deals and Mac hours needed to resolve a realistic effect. For scale:
   1,000 deals (3,000 paired games) read wins to about +/-0.25 points; Round 29 measured 96-117 worker-seconds per
   game on the Mac at 12 workers. Flag any lever whose plausible win effect is below what a feasible block can see,
   and say what it would be judged on instead;
5. the facts to gather (no games, or a small pilot) before a plan can be written, and a stop rule;
6. how it relates to the shop26 Stage C thread (below).

You may argue that the next round should not be another scripted test-time rule (a facts pass, a learning lever, or a
measurement of our own wrapper and scripted layers). Say so plainly, with reasons.

## What Round 30 adds (descriptive, post hoc; recomputed by `scripts/round30_closeout.py`)

Source: `notes/decisions/rust_port/round30/closeout/closeout_facts.json`; the readout `round30/stageA/stageA.json`;
both verdict notes `advisor/round30_verdict_{sol,opus}_r1.md` (their Failure analysis / Q3 sections).
- **Buying early cost progress (the purchase rule's whole effect before any reroll, not the $10 debit alone).** Blinds before the Ante 8 Boss, treatment minus control, by
  the ante of the $10 purchase: Ante 2 +3 (2 games), 3 -20 (94), 4 -82 (160), 5 -14 (144), 6 +2 (75), 7 +3 (48),
  8 +1 (10). 384 of 533 buys entered the shop with under $45. Buyers lost $1.24 of later interest on average; the RR
  rule rerolled less after the purchase (0.48 vs 0.52 rerolls per check). Lost blinds by the ante the treatment game
  ended: 4: 62, 5: 75, 6: 108, 7: 58, 8: 7. A cash floor does not cleanly remove the harm ($60-89 buyers -0.42 per
  game, under-$45 buyers -0.19, $90+ never diverged).
- **A late-only Director's Cut is weak:** 27 of the 52 observed rerolls pass a late-offer screen (23 followed an
  Ante 7-8 purchase, 4 other games had a late offer; cash and survival unchecked). By proportion the facts stage's
  gross +0.40 points falls to about +0.2, below the +0.3 bar; a late-only rule could reroll on other deals.
- **The reroll draw matches a replica:** all 52 logged rerolls (34 deals) equal a `get_new_boss` replica. Over all
  deals with a listed Ante 8 Boss, the replica draws another listed boss on 312 of 604 (980000-980999) and 893 of
  1,799 (983000-985999). The replica itself gives 23 listed of the 34 rerolled deals, so that concentration among the
  selected deals is unexplained (Sol trail review; campaign log correction row for line 1107).
- Wins at the Ante 8 Boss by the boss fought (control, 3,000 games): Leaf 40/71, Bell 36/58, Heart 16/74, Acorn
  10/78, Vessel 3/60.

## Hypotheses to test, not findings

- **"Deck strength at Antes 7-8 limits wins"** (entries 68-69). Round 30 adds a related, still untested one: **"cash
  and deck building at Antes 3-6 limit how far games get."** Both rest on where games end and on an exploratory
  split; neither shows why. If you rely on one, say what evidence would confirm or refute it and whether the records
  already hold it.
- Round 30's Track S (`round30/facts/trackS.md`): Ante 7 Big Blind losses lacked scoring power (best hand median 23%
  of target vs 45% for clears), entered alike in hands, discards, jokers and cash; in 146 of 154 such losses with
  discards left, LH's last-hand estimate was 0 (two steps deep, 8 draws, no discards in its rollout). The records lack
  shop offer lists and pre-action snapshots.

## Candidates (neutral list; add others)

- A stronger deck by Ante 7 through the shop and economy (for example interest-aware spending in Antes 3-6, or the
  shop decisions Track S could not see).
- LH's last-hand blind spot: a rollout that considers discards, or a value for unused hands (the audit's P5).
- A House refinement in LHF (Round 29's weakest boss cell: 23 saves, 13 new losses).
- A learning or training lever (imitation of the scripted rules, a teacher, another training change).
- A no-games facts pass first (for example recording shop offer lists and pre-action snapshots so a shop lever can be
  judged), or the audit's P1 reachability readout.
- A narrower Director's Cut, only if it first passes a fresh headroom gate that uses the observed late-offer count
  (both Round 30 verdict seats lean to another lever).
- Something else, with reasons.

## Read before proposing

Point at the files; recompute numbers you rely on rather than copying them.
- `notes/decisions/handoff.md` (top section) and lab notebook entries 68, 69 and 70 in `site/lab_notebook.html`
  (anchors `round29-lhf-face-down-bosses`, `round30-dc-facts`, `round30-dc-stop`).
- `notes/decisions/rust_port/advisor/round29_verdict_opus_r1.md` Q3; `advisor/round30_lever_{sol,opus}_r{1,2}.md`
  (the last lever council; Sol's records-study proposal lost to DC there).
- Records: `data/round29_lhf_980000/pairs.csv`; raw Round 29 Stage B outs `archive/round29/` (layout in
  `round29/retention.md`); Round 30 Stage A outs `archive/round30/from_mac/out/` (layout in `round30/retention.md`);
  `data/round27_rr78_966000/`, `data/round28_b1_stage1/`; panel rows `data/jackdaw_0.2.3/`.
- **Earlier negatives you must account for** (a close proposal says what differs): shop22 (RB, low exposure; README
  row "shop22"); Round 24 (clear-the-target scorer facts, "little to act on"); Round 28 (B1, a $0 floor before the
  Ante 8 Boss: net +1 flip in 388 pairs, boss outcome changed in 3; entry 67); Round 30 (DC: entry 70); the
  training-side rows shop12-shop19 in the README (training luck is large: shop18d - shop18c +0.252).
- `notes/decisions/external/taggarttufte_audit.md` sections 0 and 5 (P1-P10); `notes/design_ideas.md` (the owner's
  play; features, teachers or baselines, never reward terms).
- shop26 Stage C draft (a separate thread, not frozen; copy jokers Blueprint/Brainstorm, a copier teacher, and the
  AO2-vs-AO baseline test LHF2RR78AOa4 vs LHF2RR78AO2a4; council r1 waits on an owner answer):
  `/home/lostcase/.t3/worktrees/balatro_rl/shop26-stageC-f8e822f7e1c468e4/notes/decisions/rust_port/shop26/stageC_prereg.md`
  and its section 8 deal list.
- The campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (last 120 rows) for deal blocks and costs.

## Hard constraints

- **Joker reorder never drops** (AGENTS.md): every arm keeps AO or a better version. **AO2 stays out of the baseline**
  until its dedicated test (shop26 Stage C).
- **Never a reward term.**
- **LHF admission:** the pinned code admits LHF only on the Round 29 and Round 30 routes; any fresh evaluation of
  LHF2RR78AOa4 or a variant needs its own admission in its own plan (a build cost to count).
- **Deals:** 980000-980999 spent (Round 29 Stage B, Round 30 Stage A); 981000-982499 still reserved for Round 29
  (unplayed, not free). **983000-985999 and 953000-955999 were released unplayed by Round 30**; their Track D rescan and
  voucher and boss lists are on file, but `scripts/rust_scripted_shop.py` still refuses them outside Round 30's routes
  (`ROUND30_RESERVED`, `ROUND30_HELD`), so a plan that takes either block lifts that guard in its own reviewed build.
  shop26 Stage C's blocks are listed in its draft section 8. Never reuse spent deals for a verdict.
- **One change from the named baseline**, paired by deal, pre-registered before any game.
- **Machines:** the Mac (15 cores, 24 GB) when idle and on charge plays a late game about 3 times faster than Linux;
  Linux for identity checks and fallback. A Mac job pauses on battery (Round 30 lost 1 h 36 min that way).

## Your limits

Read-only: no code edits, no commits, no games, no training. Small diagnostics on existing records are welcome (at
most 2 cores, a few minutes each; `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python` or system `python3`). Write
scratch files only under `/tmp/round31_lever_<seat>/`. Do not touch the home checkout other than reading `archive/`.

## Output

One Markdown note, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round31_lever_sol_r1.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round30-notes/notes/decisions/rust_port/advisor/round31_lever_opus_r1.md`

Plain language (the owner is learning RL). Cite file paths for every number; mark which you recomputed. Sections:
recommendation; hypothesis and scope; forecast and exposure; measure and cost; facts and stop rules before a plan;
relation to shop26 Stage C; alternatives ranked; open risks. End with exactly one line starting `RECOMMENDATION:`
naming the Round 31 lever in one sentence.
