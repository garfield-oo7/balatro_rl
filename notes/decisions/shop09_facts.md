# shop09 facts: what the round after shop08 rests on (round 10)

Written 12 Nov 2026 by the questions thread for the pass after shop08. Git and file reads, awk over committed CSVs on
the Linux box only; no Python, training or panel games. `D/` = `data/jackdaw_0.2.3/shop_baseline/`; `R/` =
`notes/decisions/rust_port/shop08/results/eval/`. Counts are greedy panel play, AO on, copies 1 / 2 / 3, unless stated.

## 0. Where shop08 left things

- Verdict NO MEASURED READING: shop08r+AO minus shop08c+AO = -0.040 [-0.345, +0.265]; copies +0.41 / -0.35 / -0.18
  (`R/verdict.txt:1-7`, `R/readouts.txt:26`). Without AO: -0.029 [-0.317, +0.259] (`R/readouts.txt:29`). AO added +0.30 to
  the treatment and +0.31 to the control; interaction -0.011 [-0.128, +0.105] (`R/readouts.txt:27-30`).
- Plain +1M continuation against the recorded shop04c+AO: +0.166 [-0.159, +0.490] (`R/readouts.txt:32`). One more
  million steps gave no measured gain.
- Wins with AO: treatment 16 of 900, control 12 of 900 (`R/RESULTS.md`, "Means per cell").
- Entry 48's proposal (main `site/lab_notebook.html:1736-1737`, not a decision): read the cap-hit and undo traces first,
  with no training. If they show undirected churn, a later pass could give each swap row a feature that scores the board
  after the move (for example AO's S), as a feature, not a reward, with AO on at evaluation. No higher cap.
- The owner's shop08 approval: "start with 10, increase it later on if required" (`owner_questions.md:377`). A raise
  is a later-pass change, read from the cap-hit and undo logs.

## 1. The trace read entry 48 asked for (done here with awk; no training)

Source: `D/shop08r_sK+shopAO/swaps.csv` (one row per agent swap) and `visits.csv` (columns from
`scripts/shop_swap_rule.py:235-236`; `acquisition_changes` = joker additions and removals during the visit,
`net_reorder` = the jokers kept through the visit leave in a different order, `:217-231`).

**1a. Every undo is in a cap-hit visit, and every cap-hit visit ends in a two-state loop.**

| | s1 | s2 | s3 |
|---|---|---|---|
| Visits with swaps, below the cap: visits / swaps / undos | 246 / 473 / 0 | 159 / 275 / 0 | 46 / 88 / 0 |
| Cap-hit visits: visits / swaps / undos | 67 / 670 / 470 | 22 / 220 / 163 | 9 / 90 / 60 |
| Cap-hit visits: mean one-way swaps before the first undo | 2.99 | 2.59 | 2.22 |
| Cap-hit visits whose undos involve more than one pair | 0 | 0 | 0 |
| Cap-hit visits by ante (A2-A8) | 2,5,12,17,15,10,6 | 1,1,10,6,3,1,0 | 0,2,1,3,3,0,0 |

Once the first undo happens, every later swap in that visit is an undo of the same pair until the cap (swaps =
one-way + undos holds exactly: 67 x 2.99 + 470 = 670). Example: deal 100004, Ante 5, visit 14 (`D/shop08r_s1+shopAO/swaps.csv`,
rows for seed 100004 at steps 108-117): one move, then Left at the same index nine times, exchanging sort_ids 58 and 93 back and forth;
`visits.csv` records net_reorder 0 for that visit.

**1b. Why a loop can only end at the cap.** An undo is the same Left(j) taken twice: Left(j) is its own inverse
(`scripts/shop_swap_rule.py:23-24`; `shop08_plan.md:81-84`). The swap row describes only the moving joker, its
slot and key (`shop08_plan.md:128-137`), with no neighbour block (`:143-147`). Nothing in the row or the mask shows how
many swaps the visit has used or what the last action was (the counter lives in the wrapper and only masks at 10:
`scripts/balatro_wrappers.py:236-244, 280-290`). The policy has no memory, and greedy play takes the top action each
time. If the head ranks "move the right-hand joker of this pair left" first in both orders of the pair, greedy play
alternates until the mask closes. Sampled training play breaks such loops by chance, which fits the lower training undo
shares (20 / 13 / 7%; not a matched comparison, `R/readouts.txt` and `R/RESULTS.md`).
So the loop is a property of a memoryless greedy policy with no counter. It shows the head does not judge the board after
the move. It is not evidence that a larger cap would help: a larger cap only makes the loop longer.

**1c. Were the kept moves directed?** With AO on, AO usually ordered the board at the previous exit (Antes 3-8), so a
visit with no joker bought or sold usually enters in an order AO scores highest. Not always: in visits with neither
swaps nor buys AO still raised S at 1% of exits (scaling jokers change S between visits; Ante 3's first visit follows
no AO exit). AO-fired exits from `ao_firings.csv` (`changed`, `s_before`, `s_after`), joined on deal and visit to
`visits.csv` (visit = row number within the deal; all firings matched):

| AO at exit: changed with S raised / changed at equal S (tie-break) / AO-fired exits | s1 | s2 | s3 |
|---|---|---|---|
| No agent swap, no acquisition | 21 / 1 / 1796 | 17 / 0 / 1709 | 20 / 0 / 1831 |
| Agent net reorder, no acquisition | 10 / 5 / 122 | 13 / 4 / 106 | 0 / 0 / 20 |
| No agent swap, with acquisition | 124 / 7 / 912 | 106 / 5 / 854 | 126 / 7 / 1056 |
| Agent net reorder, with acquisition | 11 / 2 / 87 | 8 / 0 / 35 | 5 / 0 / 20 |

AO never lowered S. Reading: in visits without buys or sales, the agent's net reorders left an order with a lower S
than AO's best at 8% / 12% / 0% of exits, against about 1% without agent swaps; the rest were already at AO's best S.
By AO's yardstick the kept moves did not raise S, and with AO on they had nothing to add in Antes 3-8; a few lowered
it, and AO repaired those. Whether the moves were directed with AO off (Antes 1-2, the r_off cells) needs S computed from
the boards: the swaps.csv boards are sort_ids only, so that read needs a replay on the Mac (not done). The r_off minus
c_off contrast is -0.029 [-0.317, +0.259] (`R/readouts.txt:29`).

**1d. Not read here.** Nearby buys and sales around cap visits beyond the counts above; whether the looping pair is a
tie under S. Neither changes 1a-1c.

## 2. How the agent fails (unchanged across shop06-shop08)

- Lost blinds (`D/shop08{c,r}_sK+shopAO/blinds.csv`, outcome not beaten; Sol close-out r2 finding 1 reproduces these):
  each copy loses one blind in 293-297 of 300 games, always with no hands left, at a mean 0.68-0.71 of the target;
  233-262 with at least five jokers; 180-196 on a Boss (about 60%).
- Money at the loss (awk, lost blinds, column `dollars_end`, all six AO cells): mean $60 / $65 / $64 (control) and
  $65 / $80 / $73 (treatment); at least $25 in 245-268 of about 295, at least $50 in 186-240. Interest stops at $25
  (`shop07_facts.md:86`).
- Shop money and spending per visit (control s1, `visits.csv`): money in $49 / $67 / $80 / $98 / $109 at Antes 4-8;
  rerolls 0.5-1.3 per visit; joker buys fall from 0.40 to 0.21 per visit; planet buys 0.08-0.28 per visit; packs opened
  0.00-0.06 per visit from Ante 3 on (0.00 at Ante 8). Offers are not logged, so these have no denominator.
- Hand mix, Antes 5-8 (shop07 G1, `shop07_facts.md` section 2): Pair 32-34%, High Card 17-28%, Two Pair 20-30% in
  beaten and lost blinds alike; each type scores far less per hand in lost blinds (Pair 0.42 vs 0.19 of the target).
  Losses keep 1.3-2.1 discards on average (awk, `discards_left`, shop08 cells).

## 3. What has already been tried against these failures

| Lever | Pass | Result |
|---|---|---|
| Spend idle money (forced rerolls / no exit while >= $25 after a reroll, Antes 4-7) | shop05 AM (AR descriptive) | no measured reading +0.03 [-0.14, +0.20]; AR +0.20 [+0.03, +0.37], decides nothing (README row shop05) |
| Buy better jokers (offers check) | shop04 | the agent bought 86-92% of the upgrades shop C would buy; scored shop not triggered (`owner_questions.md:170`) |
| Ban Popcorn / Ice Cream late | shop06 | HURTS -0.29 [-0.40, -0.19] (README row shop06) |
| Spectral nudge + pack rules | shop04s | no measured reading +0.10 [-0.17, +0.38] (README row shop04) |
| Joker order rule at shop exit (AO) | shop07 | HELPS +0.31 [+0.21, +0.42] |
| Lookahead hand play from Ante 5 (LH, honest view) | shop07 | +0.346 [+0.233, +0.458], descriptive; LH minus AO +0.034 [-0.119, +0.188], not pre-registered (`rust_port/shop07/results/lh_readout.txt`) |
| Learned reordering | shop08 | no measured reading (section 0) |
| More training (+1M plain) | shop08c | +0.17 [-0.16, +0.49] vs shop04c, both with AO |

Not tried: LH and AO together (no LH+AO arm exists; LH was measured without AO); late-game training starts (episodes
begin from saved Ante 4-7 states; offered in round 5 Q1 C, never chosen; build cost never estimated); hand play taught
from LH (shop08 facts section 4: labels about 57 CPU-h, 6-9.5 h wall; earlier pre-Rust lookahead clones teacher01,
slot01, gapw01 were all below PPO + C, `shop08_facts.md:201-202, 243`).

## 4. The win ceiling of every policy we have

| Policy (900 panel games unless stated) | Wins |
|---|---|
| shop04c own shop (A) | 8 |
| shop04c + AO | 10 |
| shop04c + LH (no AO) | 9 (2 / 4 / 3, `lh_readout.txt`) |
| shop03 + scripted shop C | 10 (AGENTS.md) |
| shop08c + AO / shop08r + AO | 12 / 16 |

No in-house policy, learned or scripted, wins more than about 2%. The goal is a win (24 blinds); the agents average
about 14-15 blinds. Recent passes move about +0.3 blinds when they move anything. A teacher built from these rules
cannot reach the 50% Blue Deck bar on its own.

## 5. Resolution of the two kinds of comparison

- Test-time rule on the same models, paired by deal: half-width about 0.11 (AO +0.311 +/- 0.106; LH +/- 0.113).
- Two independently trained arms, paired by deal: half-width about 0.31 (shop08 primary +/- 0.305; per-deal sd of the
  copy-mean difference 2.70, Sol eval r1 finding 3). The copies disagree in sign.
- So a training pass whose true gain is below about 0.3 blinds will very likely come back NO MEASURED READING again.
  Five copies per arm would narrow it to roughly 0.24 (sqrt(3/5) scaling, an estimate); a 600-deal panel to roughly
  0.22 (it changes the fixed panel; earlier agents are not paired on the new deals).
- Where copies come from: every Rust-era copy K continues one lineage, ft01_sK (pre-Rust hand play) -> shop01/shop01b
  (DAgger clone of shop C) -> shop02 -> shop03 -> shop04c -> shop08c (README rows shop01-shop04, shop08). Copies 4 and 5
  would need either new lineages rebuilt from ft01 (pre-Rust DAgger tooling, not ported: `shop08_facts.md:176-184`) or
  extra training seeds branched from the same three parents (cheap, but not independent copies). Neither is costed.

## 6. Open items from earlier rounds

- **Honest observation (never asked of the owner).** The network's hand previews see hidden card identities and live
  future rolls (Sol code r1 finding 1, `shop08_facts.md:235-236`); LH uses a sanitised view. Every result so far carries
  this caveat. AGENTS.md: a win through a loophole is a failure; the Blue Deck bar says neither evaluation may win through
  a loophole. The fix's build size is not estimated. `grep honest owner_questions.md` finds only the LH fact (line 332).
- **Training permission.** Round 9 Q2 allowed training "in the next pass" (shop08). It does not cover the next one.
- **In-blind copy switching** (`design_ideas.md:121-126`): needs swaps during hand play; after shop reordering. With
  reordering parked it stays parked.
- **Owner's late buys** (Constellation, Campfire, Baseball Card, Gros Michel; `design_ideas.md:104-119`): candidate
  rules or features, unused since shop06.
- **Branching sell-and-buy test** (round 8 Q4 C): deferred; needs a clone-replay proof.
- **Monitoring**: OpenBooster share above the 2% line at five shop08 checkpoints (campaign rows 2026-11-12T07:46:34Z,
  08:09:51Z): a warning, not a stop rule.
- Not ours: the jackdaw #49 upstream fix (thread "jackdaw #49 fix", mcp:5a294d7d).

## 7. Costs on the Mac (from earlier passes)

- Two-arm training pass, 3 + 3 copies x 1M steps, with gates: about 1 h 5 min (`shop08_facts.md:243`; shop08 trained
  07:20-08:03Z).
- 12-cell panel with the recorder (A and AO, six models): about 22 min (`R/RESULTS.md`, 08:10-08:32Z).
- LH on 900 games: 2.6-4.3 h with the Mac busy (round 9 facts; pilot 340 s per 20 games at W=10).
- An LH+AO arm does not exist. Arms are flag sets (`scripts/rust_scripted_shop.py:46, 68-69`: `AO` = `ao=True`, `LH` =
  `lh=True`), and the player reads both flags (`:477-480`), so a combined arm is a small build: an `ARMS` entry, tests
  that the two rules do not interfere (AO at shop exits, LH in hands from Ante 5), a pre-registration and a Sol review.
  Its run costs about LH's (estimate).
- **On the shop04c finals the other three cells of a 2x2 are already recorded**: arm A (`shop04c_sK+ownshopG0`),
  AO (`shop04c_sK+shopAO`), LH (`shop04c_sK+shopLH`) in `D/`. One new LH+AO cell there gives LH+AO minus AO, LH+AO minus
  LH and the LH x AO interaction. On the shop08c finals only A and AO are recorded (`D/shop08c_sK+{ownshop,shopAO}`), so
  the same readout would also need a new LH cell (a second 2.6-4.3 h run).
- Late-game starts, honest observation, LH teacher labels: build or label cost not measured (labels about 6-9.5 h wall,
  section 3).

## 8. Addendum, 13 Nov 2026: the hidden-information audit (owner round 10 Q6 = fix first)

Correction to section 6 and to round 10 Q6's wording. The network of the shop04c line does **not** see the "legacy
previews of hidden card identities and live future rolls". It uses the honest observation (run07 + run10's discard menu)
on both routes; the legacy path belongs to run05r/run06. Sol code r1 finding 1 (shop07), Sol facts r1 finding 9 (shop08),
`shop08_plan.md:48-51`, entry 48's caveat and section 6 above repeated the wrong claim. Source: fresh GPT-6.1-Sol audit
`advisor/rust_port/shop09_honesty_audit_sol_r1.md` (static, read-only) findings 6-7.

The same audit found five other channels where the observation depends on information a player does not have, all on
**both** routes (training: native Rust; evaluation: Python on the official wheel), and one suspected channel:

| # | Leak | When it can matter | Spot-checked here |
|---|---|---|---|
| 1 | The discard menu's simulated draws index the real, shuffled draw pile with a seed built from public state, so its two channels (`menu_discard`, `menu_discard_ratio`) are a function of the hidden deck order | every eligible discard decision (short of the target, discards left, no face-down card in hand) | yes: `scripts/discard_menu.py:58-61, 105, 109, 119-120` |
| 2 | Under Amber Acorn (Ante 8 boss) jokers are flipped and shuffled; the play-score previews still use the real hidden order | Ante 8 boss, order-sensitive boards (Blueprint/Brainstorm, +Mult vs xMult) | no (audit: native `bounds.rs:88-116`, `rust_score.py:540-570`) |
| 3 | Rank/suit tallies and flush/straight outs count the exact draw pile, which tells which cards were dealt face down (a player's deck view counts face-down-dealt cards as still remaining) | after The Wheel, The House, The Mark, The Fish deal cards face down | yes: `scripts/honest_view.py:130-131` passes `_game(live).deck`; installed-game Lua cited by the audit not re-read |
| 4 | The discard-pile histogram (`global[159:211]`) records the rank/suit of every discarded card, including face-down ones never seen | discarding face-down cards under the same four bosses | yes: `jackdaw-env/src/observation.rs:760-767` (no facing check) |
| 5 | Stone cards: their hidden original rank/suit is encoded (card rows, tallies, combos, shop/pack rows) | Marble Joker, Stone cards from Standard packs | yes: `observation.rs:865-885` writes base fields for every face-up card, Stone included |
| S9 | Suspected: on seeded (panel) resets the action-table subsampling generator is seeded by the deal seed, which could fingerprint the deal in oversized hands (more than 8 cards) | evaluation only; hands above 8 cards | no; needs a runtime check |

How much the trained policies exploit these channels is not measured (the audit is static). Leak 1 is the frequent
one; leaks 2-5 need particular bosses or cards. Fixes proposed by the audit: sample the discard simulation from a
canonical public inventory (1); a sentinel for every score-derived channel while jokers are hidden (2); a public
unknown-card pool shared by tallies, outs and the discard simulator (3); a histogram of known discards only (4); Stone
treated as rankless/suitless at every public-card boundary (5); a table RNG independent of the deal seed, if S9 is upheld.
