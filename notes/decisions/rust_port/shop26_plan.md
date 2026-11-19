# shop26 plan v4.1: the agent learns what copy jokers are worth (order, value, buying) — APPROVED by the owner, 19 Nov 2026 17:30 SGT (all stages; `shop26/owner_questions.md` round 1); v4.1 = v4 plus the freeze council's round-1 text (section 13); not yet frozen

Round 26. Draft by the Round 26 planning thread, 19 Nov 2026. v1 (`shop26/plan_v1_superseded.md`) is superseded; v2 and v3
are this file at commits 1bde6939e and fddec741f.
- **Owner decisions** (`shop26/owner_questions.md`): 0a joker order goes into training as a free scripted reorder; 0c
  the goal widens to buying, "the main priority now"; 0e-0g his own rule: he always buys Blueprint; it copies the
  strongest xMult joker, a flat +Mult joker when the xMult is weak, or a money joker such as Mail-In Rebate; which
  joker he sells depends on the board.
- **Facts:** `shop26/facts/facts.md` (F1-F7, F4b-F4d), `shop26/owner_play/audit_{sol,fable}_r1.md`.
- **Reviews:** Sol plan r1 on v1 (`advisor/shop26_plan_sol_r1.md`); built-in advisor
  (`advisor/shop26_builtin_advisor_2026-11-19.md`); council r2 on v2, both DISAGREE
  (`advisor/shop26_plan_{sol,fable}_r2.md`); council r3 on v3 (`advisor/shop26_plan_{sol,fable}_r3.md`). Section 13
  says where each must-fix went.
- **Never a reward term.** Everything here is a scripted step of the environment, a test-time rule, or teacher labels.

## 1. What went wrong (post-mortem), the hypothesis and the question
**Post-mortem.** After run01's stall the agent's joker moves were masked. In shop07 a fixed reorder rule (AO) was added
at evaluation only, because it was cheap and read +0.31 blinds. Its side effect on learning was never examined: in
every training game a bought joker sat at the right end, where a Blueprint copies nothing.

**Hypothesis** (what this campaign tests, not yet a fact): the agent therefore learned that copy jokers are worth
little. What the records show:
- The shop13c line buys Blueprint 0-2 times per 1,000 games (F4).
- At 41 late exits with Blueprint affordable, with a slot free it ranks the buy about 3,000 times below its best
  action; by that sell-then-buy route it would try the move about 0.03 times in a +1M continuation (F4b). Free-slot
  and Ante 1-3 offers are less well measured. It does chain a sale and a buy for jokers it wants (Ice Cream at 92% of
  late offers, `improvements.md:97-99`), so the mechanics are not the obstacle.
- When rule R bought it a Blueprint and AO placed it, the agent sold 19 of 28 (14 at the next shop), against 38% (10%)
  for R's other buys.
- AO is half blind: 68 of the engine's 121 copyable jokers are outside its value table, and nearly every copier that
  still copies nothing after AO sits on a board with such a joker (F4d). Baron and Mail-In Rebate are among them.
These motivate the hypothesis; they do not separate undervaluation from offer access or slot pressure.

**Question.** Can the agent be brought to buy, keep and use copy jokers by (1) a reorder that sees more copy targets,
run in training and evaluation alike, and (2) a teacher that shows the sale-then-buy the owner makes; and does it then
beat more blinds?

**Size, stated plainly.** A copier can act only in games where one is offered: a small share of games (to be measured
by Stage B's scan; a rough 5-8%, taken from leftover offers in a different arm, so uncertain). If a kept copier adds V
blinds in such a game, the gain over all games is about that share times V: about 0.03-0.10 blinds for V between 0.5
and 1.2. That is below what a 15-copy comparison on ordinary deals can see (half-width 0.11). So the confirmation
(section 6) is judged on deals where the parent agent is offered a Blueprint it can buy, and it runs only if such
deals are common enough and the comparison can be precise enough.

**Forecast before data.** Stage B: unknown; the owner's five wins held a copier in two and Blueprint in none, and part
of his value came from re-pointing the copier during a blind, which this plan does not give the agent. Stage C1: the
teacher will probably raise the buy probability while it is on (shop18's teaching took). With only three copies per
arm, C1 cannot measure a change in blinds; it reads behaviour.

## 2. Stages and gates (each stage runs only if the one before allows it)
| Stage | What | Training? | Decides |
|---|---|---|---|
| A | Facts from records (done: F4, F4b, F4c, F4d) | no | the redesign |
| B | Test-time, fixed shop13c finals: **AO2** (a reorder that scores copier targets with the engine) and rule **K** (the owner's "buy the copier" as a scripted trade) | no | what a kept copier adds for this agent; whether AO2 replaces AO; the teacher's labels |
| C1 | Three training arms, 3 copies each, +1M: plain, reorder in training, reorder in training + copier teacher | yes | whether the agent's own buying and keeping change |
| C2 | Confirmation of the passing arm against plain, 30 new copies, on deals with a Blueprint opportunity; runs only if two screens pass (section 6) | yes | blinds verdict (the one confirmatory endpoint) |
| D | Named follow-ups, each with its own plan: copier-board training starts (Stage B's recorded games are the bank); an offer-value feature; a one-move reorder action for the agent ("move joker i leftmost", the refined option (b)); re-pointing a copier during a blind | - | not in this plan |

The owner approves this plan once. Stage gates are read by the Sol + Opus council (AGENTS.md "Autonomy") and reported
to the owner in plain language. A STOP comes back to the owner with a recommendation.

## 3. Stage B: AO2, rule K and what a copier is worth (no training)
### 3.1 The estimator's new entry point
Rule R's `Estimator` (`replacement_rule.py:257-314`) re-sorts every board into AO's order and seeds from an integer
deal and a visit count. Stage B adds, without changing R's defaults or results: (a) `scores_in_order(base, order)`,
which scores a board in a given joker order on the same draws; (b) a draw seed taken from the game state alone (a
sha256 of the game seed string and the count of blinds beaten, never Python's per-process `hash()`), identical on the evaluation route and in the training
layer, so no visit counter and no saved state. Scores are reused only inside one firing; nothing is cached across
firings.

### 3.2 AO2 (`joker_order_rule` VERSION 2, to FREEZE)
What it is: a search over a few orders by the engine's score of the **next blind's first hand** on 32 hands sampled
from the public deck. It is not a full valuation: money (Mail-In Rebate, owner 0g), growth, repeat-hand and
round-position effects and boss rules are outside that score.
- **Baseline order:** the order the evaluation AO arm would actually play at this exit. In Antes 1-2, or when AO would
  do nothing, that is the live order. On boards without a copier and on excluded boards (Baseball Card, Dagger,
  pinned, more than 6 jokers) AO2 makes exactly AO's decision.
- **Boards holding Blueprint or Brainstorm, in a shop of Antes 1-8:**
  1. One pinned engine-compatible resolver gives the joint copy targets of all copiers (by sort id; chains, loops and
     "no target" as the engine resolves them).
  2. **Protection, applied before any scoring:** from either the live or the baseline order, any existing target whose
     effect the first-hand scorer cannot value is preserved: round-position jokers (R's class R: Card Sharp, Acrobat,
     Loyalty Card, Mystic Summit, Dusk and the rest of that list, `replacement_rule.py:130-132`), money, utility and
     growth jokers. If AO itself would move a copier off a protected live target, AO2 keeps the live order on that
     board.
  3. Candidates: the baseline order; the live order; and, for each joint assignment of targets, AO's best order
     under that assignment (keys S, P, M, R). They are scored with `scores_in_order` on a neutral first-hand
     snapshot (a fresh round's hand-history fields) and shared draws.
  4. AO2 leaves the baseline only when the best candidate beats it on the same 32 hands with a positive paired margin
     (`mean(d) - 2.33 sd(d) / sqrt(32) > 0`; a search threshold, not a calibrated interval). Ties and every failed
     test keep the baseline. An unsupported scorer state uses the protected fallback and is logged with its reason.
  5. Logged per firing: copier and target sort ids before and after, compatible targets, which effects contributed to
     the sampled score, the candidate count, both scores, support and refusal.
- Idle-copier rates for AO and AO2 are computed with the same resolver on the same pre-exit AO boards, with a common
  denominator.
- The build's facts step counts from records, before the freeze: copier boards holding a protected joker, and copier
  boards whose only useful target is a money joker.

### 3.3 Rule K (the owner's rule 0e-0g as a scripted trade, to FREEZE)
At the agent's first greedy shop NextRound of a game with an eligible offer, **once per game** (an index-trade study):
- K considers Blueprint and Brainstorm on offer, a naturally offered duplicate included. K never sells a held copier.
  R's `hidden` and `stone` guards apply.
- **Paths, one shared legality and cash test.** Direct buy: the offer's BuyCard row is legal and the price is zero or
  cash covers it (cash only, no credit; a Negative copier is bought this way when legal). Otherwise a sale-funded buy:
  only legal sales of jokers in R's classes S and D that are not Eternal, not Negative and not copiers; cash after the
  sale must cover the price, and capacity and BuyCard legality must hold in an isolated preflight, the offer resolved
  by sort id. An offer with neither path is ineligible and its reason is logged. The scan's shadow recorder uses this
  same test, without scoring or stepping the live game.
- **Choice.** Feasible trades are ranked by the estimated score of the post-trade board in the selected reorder's
  order, then by the lower held index among sales, then by shop slot. At most one trade, before the reorder and
  NextRound. If ranking is needed and supported scoring selects no trade, a no-trade is logged and K does not move on
  to a later exit.
- **Execution.** R's isolated executor pattern with an optional sale (one step for a direct buy, two for sale then
  buy); ids, cash, phase and counters are asserted in the live executor; the sold joker's class is recorded.
- The sale filter is a list of what the scorer can value, not a ranking of jokers (owner 0g: the sale depends on the
  board, and among candidates the board comparison decides). Money jokers stay outside this experiment's sale rule.
- **Variants:** `Kk` masks SellJoker of the bought copier's sort id for the rest of the game, in every phase where the
  sale is legal; if the mask would leave no legal action it is lifted for that step; the engine's forced removals
  apply; both are reported. `Kf` leaves the agent free to sell it.

### 3.4 Design
- **Block:** 5,000 fresh deals x 3 copies, 922000-926999, frozen. Replay lists are keyed by reorder family (AO or AO2),
  lineage and deal.
- **Scan:** arm `AO` with a shadow recorder: one row per exit with a copier on offer (key, cost, dollars, free slots,
  sale candidates, K-eligible by 3.3's test, the reason when not) and one flag per game "a copier was held at some
  shop exit of Antes 1-8". Test: the scan equals plain AO on 3 deals.
- **AO2 baseline:** `AO2` is played on the union {AO game held a copier} + {AO game had a K-eligible exit}. Outside the
  union an AO2 game equals the AO game by construction; a sample of 300 other deals is played to prove it. K's
  eligible exits for the AO2 family are read from the AO2 games' own shadow rows.
- **Strata, fixed before scoring:** in each baseline the first eligible exit of a game is classed Blueprint only,
  Brainstorm only, or both, from the eligible offers. Every eligible game stays in its stratum even if K makes no
  trade. **The Blueprint-only stratum gates C1.** Brainstorm-only, both and pooled are reported separately, with the
  all-scan effect (proven unchanged rows as zero).
- **K arms (freeze council r1, P1):** both reorder baselines run first, then the extension and O2 gates. In production
  only the selected family's two K variants run: `KkAO2` and `KfAO2` against `AO2` if AO2 passes, otherwise `KkAO` and
  `KfAO` against `AO`, each on its own baseline's eligible games. The two variants execute the same index trade before
  their sale permissions diverge. Both families are built and fixture-tested. Each K game must equal its baseline through the pre-trade state (agent-step index,
  observation, mask, table, state hash, table RNG): prefix identity, checked for every game.
- **Unit and interval:** the eligible game, paired by lineage and deal; a contrast is the mean of paired differences;
  the 95% interval clusters by deal.
- **One extension, by counts alone:** before any contrast is opened, the two baseline scans' counts decide: the
  reserved block 927000-929999 is added if either family has fewer than 150 Blueprint-only eligible games in total,
  or any lineage has fewer than 40 in its fitting range (3.6).
- **Sizing tranche:** the selected family's K arms play its eligible games of 922000-922999 first. Only a sizing
  summary is published (counts and the spread of the paired differences, never their mean), with the planning
  estimate of the smallest V the block can see at 80% power, before the remaining K outcomes are read. It changes
  neither the extension decision nor any gate.

### 3.5 Readouts and gates
- **O2 = AO2 - AO** on games where the AO game held a copier. AO2 replaces AO (in evaluation, training, K's ranking and
  the labels) if at least 150 such games exist, O2's point estimate is at or above 0, its lower end is above -0.5
  blinds per such game, and idle copiers fall (3.2's common count). Otherwise AO stays, and "the reorder" below means
  AO. One reorder is used for everything after this point. If AO stays, a copier K buys in Antes 1-2 is
  not ordered until Ante 3; V's report names this limit.
- **What the K contrasts are.** `Kk - baseline` (**V**) estimates the effect of the scripted trade plus the sale
  restriction on the fixed agents. `Kf - baseline` estimates the trade under the agent's ordinary resale. `Kk - Kf`
  estimates the effect of the sale restriction after that trade, later changes in play included. None of them bounds
  the effect of teaching: a forced late buy costs cash and a joker, and the agent was never trained with a working
  copier.
- **Gate to C1, on the Blueprint-only stratum, in this order:**
  1. Coverage (3.6). Missing after the one extension: HOLD for insufficient data.
  2. V for Blueprint at or below zero (point estimate): STOP this pilot under the spending rule fixed here, and
     return to the owner with the interval, what K sold, resale under Kf, and the unsupported-target breakdown. If the
     interval still includes a worthwhile gain, the report says the benefit of teaching is unresolved.
  3. Otherwise C1 runs, reported as "value confirmed" (lower end above 0) or "value not confirmed" (interval spans
     zero). A Brainstorm result never clears or blocks this gate.
- Reported beside V: each stratum's implied all-scan contribution (its share of the scan times its V) and the actual
  all-scan contrast, next to the half-width of an ordinary-deal comparison (0.11 at 15 copies per arm, F6b).

### 3.6 Labels and probe states
- Every trade of arm `Kk(reorder)` is recorded for the teacher: the real policy observation, full agent mask, action
  table and row index before the sale (label: K's SellJoker row) and after it (label: the BuyCard row); a direct buy
  is one labelled state. Labels are saved only for rows legal in the full policy mask; sort ids are checked against
  the stack; the bank is hashed.
- **Split by deal, frozen now:** 922000-925499 and, if the extension is taken, 927000-929999 give fitting labels;
  925500-926999 give probe states, held out from fitting and tuning (probe games do count in the Stage B contrasts
  and gates). Probe deals are never used for labels, tuning, starts, or the choice of labels or
  checkpoints; they are the held-out states the C1 gate is read on. All nine C1 copies play their own lineage's
  parent-selected subset of the probe block, under the evaluation reorder, for the counts and deal variability of
  section 6.
- **Coverage, per lineage, before C1:** at least 40 executed Blueprint trades in the fitting bank, of which at least 20
  full-board sale-and-buy pairs; at least 10 evaluable full-board Blueprint probe paths. Probe labels and trades that
  fail the full-mask checks do not count toward the fitting minimum. Coverage is reported by copier, decision type,
  board type and target.
- For each probe state the alternate legal sales are saved, so the all-sale P(acquire) of F4b can be computed.

## 4. Stage C1: do the agent's own buying and keeping change? (training, 3 copies per arm)
- **Start:** shop13c_s1-s3 finals (sha256 164f0d2c / e0a25f7e / 68de30e4). **Recipe:** shop19 F's flags, +1,000,000
  steps, `--reseed`, fresh training deals, n_envs 5 (`shop19_plan.md` section 2). One copy per lineage per arm; the 9
  lanes run in three waves, each wave holding one lineage's P, O and OT, on one machine.
- **Arms:** `P` plain. `O` adds `--ao-train` (section 5). `OT` = O plus the copier teacher.
- **Copier teacher** (a loss, never a reward): after each PPO update, one imitation step on shop labels of the copy's
  own lineage: masked cross-entropy of the labelled row over the state's full agent mask, so NextRound, Reroll and
  every other legal action compete. A new shop loader (not `lh_teacher`'s hand loader): batch `min(256, n)` drawn
  without replacement in a fixed seeded order; every batch holds Blueprint sale and buy rows when the lineage has
  them. Coefficient 1.0. Minimum to launch a lineage: the coverage of 3.6. **On for PPO updates
  1-195 (the first 499,200 steps), off afterwards**; a probe checkpoint is saved right after update 195, and
  `final.zip` gives the +1M reading. Logged per update: teacher loss, KL of the teacher step, agreement on the
  training labels.
- **Lane checks, the same in all three arms** (`scripts/shop19_mac_lanes.sh` pattern): stops are the module pin, the
  rollout size (2,560) on every milestone and on final.zip, the trunk gate against the start model, and update health
  in the first 500k. S1-S3 (training blinds, steps per episode, truncations against the run's own early window) are
  **readouts**, because the reorder and the teacher change them. `--keep-ckpt 2 --keep-ckpt-at` names parent step +
  250k, + 499,200, + 500k, + 750k as absolute steps. A fired stop ends that copy only; it is reported, never replaced.
  An interrupted lane restarts from its parent with the same seeds (no checkpoint resume).
- **Readouts per copy** (after update 195 and at +1M unless noted):
  1. **Probe, the whole path:** on held-out full-board probe states, median log10 of
     P(K's sale) x P(buy the copier after K's sale), and of the all-sale P(acquire); direct-buy states separately; by
     copier. Reference (F4c, slot-free only): plain copies about -1.8 to -3.8 for Blueprint, within-lineage sd 0.44.
  2. **Weak-board control:** on probe-block exits with a copier on offer where K did not trade and on a small fixture
     set (a rich Baron board, a weak-xMult board, a Mail-In Rebate board marked unsupported, a no-target board): the
     same probabilities, to see whether a rise is contextual or indiscriminate.
  3. **Games at +1M:** arm (reorder), greedy, 1,000 fresh deals (971000-971999) per copy: acquisitions per 1,000 games
     by copier (shop buys and pack picks, Antes 1-8); of acquired copiers, the share sold within one blind (game
     endings shown separately); blind entries holding a copier, and those where it has a live target, per 1,000 games
     and by copier (the denominator and numerator of the (kept) line's live-target share); blinds.
  4. **Screen games for section 6:** every C1 copy plays, under the evaluation reorder, the probe-block deals
     (925500-926999) that the parent rule of section 6 selects for its lineage. Recorded per game: whether the copy
     had a legal cash-funded Blueprint opportunity (a buy before the exit included), and blinds. The number of such
     deals per lineage is printed beside the 20% share; it is expected to be a few dozen, so the share is coarse.
  5. **Training exposure:** sampled copier acquisitions, sales and games holding a copier per 100k steps, from the
     layer's per-episode `info`, all arms; by arm, lineage and copier, with the absolute count of Blueprint-holding
     training games over the full budget (the 100-game routing rule below).
  6. **Blueprint trace** (freeze council r1): in evaluation each Blueprint acquisition is followed by sort id to the
     next blind entry: how many reach it with a live target, how many are sold first, and how many games end before
     it.
- **Gate to C2** (P, O and OT are evaluated with the same reorder; a candidate arm is compared with the P copy of
  the same lineage):
  - (took) at update 195, each candidate copy's median P(K's Blueprint sale, then the Blueprint buy) on the frozen
    full-board probe states is at least 0.05;
  - (stayed) at the final checkpoint it is at least 0.01 and at least ten times the matched P copy's value;
  - (games) each candidate lineage acquires more Blueprints (shop buys and pack picks) and reaches more blind entries
    with a live-target Blueprint per 1,000 games than its matched P copy;
  - (kept) read on **Blueprint alone**, within each candidate arm, pooled over its three copies; Brainstorm is printed
    beside it and never clears or blocks the line. At least 30 Blueprint acquisitions in the arm; at most 25% of them
    sold within one blind (reference: 50% for rule-bought Blueprints, 10% for R's other buys); and at least half of the
    blind entries that hold a Blueprint hold it with a live target. **One extra block, one count rule** (freeze council
    r1, P2): Blueprint acquisitions are counted separately over the three O copies and over the three OT copies on
    971000-971999. If either count is below 30, all nine copies play the one extra block 973000-973999, decided by
    those counts alone, before any resale share or other behaviour readout is opened, and (games) and (kept) are read
    on the two blocks together for both candidate arms and their matched P copies. Games that end before another blind
    are reported separately;
  - (no collapse) pooled across lineages, mean blinds at most 0.33 below P's.
  The all-sale and direct-buy probes and Brainstorm's numbers are printed beside these. The thresholds screen
  behaviour; the effect on blinds is measured in C2.
- **Routes.** An arm with missing probe coverage, or with fewer than 30 Blueprint acquisitions after the allowed
  extra block, is HOLD for insufficient evidence and cannot advance; the council reads its Blueprint training exposure
  first, then names the route (copier-board training starts, stage D). OT is preferred when it passes every line; O
  may advance only if it passes the same lines; either arm's advance is subject to section 6's two screens. All met
  for the advancing arm: C2. Acquisitions rise without useful holds: copier-board training starts (stage D). Took but
  did not stay: under 100 sampled games holding a Blueprint per copy in training the reading is "too little
  experience" (starts), otherwise the offer-value feature. Did not take: first the implementation and the achieved
  agreement on the fitting labels; low agreement with a valid implementation is a failure of this recipe to fit the
  labels; high agreement with a low probe is a failure to generalise (the feature). O against P and OT against O are
  reported. "Stayed" means the habit was not unlearned in 500k steps without the teacher; it does not show that the
  reward reinforced it. Any combination not listed here: no C2; the council names the route and reports it to the
  owner.

## 5. The training reorder layer (to FREEZE)
- **Native scripted step** `step_one_scripted(i, a)`: the same stack as `step` (observation work, ObsCompat with the
  swap's action type, hand memo, shop-row counts), except no step cost, no agent-step or action-count increment, and no
  use of the 600-step cap; SwapJokersLeft in a shop only; fails closed, with replay context, on an illegal, unported,
  rewarded or episode-ending step. Remaining budget and policy-visible counters agree with the evaluation route.
- **Layer** `scripts/joker_order_layer.py` (`VecEnvWrapper`): the action batch is queued in `step_async`; in
  `step_wait`, before the vector's batch step, each env whose sampled action is NextRound in a shop in scope gets the
  reorder's target from `joker_order_rule` (imported, never copied; for AO2 the estimator call of 3.1 on the env's
  snapshot, seeded from the game state) and its swaps, with evaluation's guards (scope, face-down, entry by sort id in
  the base table, moved id, final permutation). NextRound then runs at its original index under the original mask.
  PPO stores only the NextRound it sampled. A reset between the two calls discards the queued batch. Eligible
  NextRounds and firings are counted one to one. The layer keeps no state across steps.
- Per-episode readouts in `info`, reset at vector reset and at each autoreset; the manifest records the layer, the rule
  version and the module hashes; the first deal names played by each env are logged.

## 6. Stage C2: confirmation on Blueprint opportunities (30 new copies), run only if it can answer the question
- **The benefit test is conditional on parent-selected Blueprint opportunities.** The three frozen parents scan a fresh
  block (934000-938999) under the chosen reorder with the shadow recorder. For each lineage the deals where the
  parent's first eligible K exit is Blueprint only are frozen as that lineage's list (the selection uses the parents
  only, so it is the same for both arms). Both arms play their lineage's list in full, whatever their own offers,
  buys or survival. The result is a continuation effect on these three parent-selected blocks; the panel and the
  ordinary block 939000-939999 are descriptive in this design.
- **Two screens before any C2 lane trains.** (1) Overlap: in C1, on the probe-block deals selected by the same parent
  rule, the P copy of every lineage has a legal cash-funded Blueprint opportunity (a qualifying buy before the exit
  included) in at least 20% of games. (2) Precision: the smallest conditional gain worth the campaign is fixed by the council
  after Stage B and before any C1 readout is opened (planning value, this thread's own choice: +0.30 blinds per
  parent-selected deal); the design needs a credible path to 80% power at that gain, judged from
  C1's deal variability and a conservative range for training-copy variability (C1 has one copy per cell, so it gives
  no within-cell variance). **Before any C1 readout the council also freezes the power method** (freeze council r1):
  the formula, the conservative range for the training-copy sd, how C1's deal variability enters, and how an earlier
  qualifying cash-funded Blueprint buy counts in the overlap screen. The council records both screens, the deal lists, the endpoint, the analysis and the
  cohort in an amendment before any C2 training or readout.
- **Cohort:** the passing arm against `P`, 5 copies per lineage per arm, all 30 trained new with prelisted, unused PPO
  and deal seeds, in mixed waves balanced by lineage and machine. C1's copies are not counted.
- **Primary (the one confirmatory endpoint): B** = the equal-lineage difference in mean blinds on the lineage lists,
  copies as the unit, pooled within-cell variance, 24 residual df, 95% interval. HELPS: lower end above zero. HURTS:
  upper end below zero **and** the ordinary block's point estimate also below zero (parent selection may favour
  continuations that stay closer to the parent; its direction and size have not been measured; this is the ordinary
  block's one use in a verdict rule, and it can only withhold a HURTS call).
  Otherwise inconclusive. A HELPS result supports the recipe on the studied lineages; it does not
  establish an all-games or panel win-rate gain.
- **If a screen fails,** C2 does not run as a benefit test. An ordinary-deal harm check may run only under an amendment
  before C2 that fixes a meaningful loss margin, the sample size that margin needs, and an interval rule that can
  exclude that loss; otherwise ordinary-deal readouts stay descriptive, and the campaign reports C1's behaviour result
  with no blinds claim.
- **Full cohort.** A required copy that stops, is invalid, or was resumed from a checkpoint gives NO CONFIRMATORY
  READING; survivor contrasts are descriptive. A failed campaign does not trigger any follow-up by itself.
- Lane checks and checkpoints as C1. Descriptive: the ordinary block, acquisitions and holds by copier, wins
  (counts), the panel rows (A and the reorder arm), Antes 1-4 against 5+, the Obelisk line, unequal-variance and
  deal-only sensitivities; all reported before any recommendation to promote the recipe.

## 7. Validity
Minimum list (`notes/minimum_tests.md`): models and module pinned; each expected cell and deal present once; no masked
action taken, no dead end, no truncation; identities as pinned. Stage B: prefix identity for every K game;
`engine_steps = agent_steps + rule steps`; K's trades leave dollars as computed; the estimator's isolation asserts (as
R). Stage C: implementation failures (wrong scope, bad read, illegal swap, cap or done violation, accounting error)
are faults that stop a lane; low exposure in a correctly run copy is a result. Training deals are `TRAIN...` strings
and each env's first seeded reset is checked against every evaluation, label and probe block. `shop26_check.py`
(shop19_check's pattern) binds every readout to the validated cells, the sparse replay lists, the label bank hash,
the saved checkpoints and the evaluator identities.

## 8. Loophole review
- No reward is added anywhere. The teacher is a loss on labelled states, off for the second half.
- Scripted steps (reorder swaps, K's trades) are not agent actions, carry no agent-step cost, and cannot be chosen or
  repeated by the agent; a trade still pays the shop price after any sale proceeds; the agent's own step cap is
  unchanged.
- "Buys copiers then sells them" would pass a buy count: the C1 gate has the (kept) line for it.
- A teacher that makes the agent buy copiers everywhere would pass a probe: the weak-board control shows it.
- Blinds from blind rows match runs.csv; no game above 24; every win has 24; an engine win below 24 is traced.

## 9. Build and tests (the minimum, once at the final code; `blast-radius` before, `tdd`, `review-diff` after)
- **Stage B build** (no `native/`, no observation change): the estimator entry point; AO2 beside AO v1; rule K with
  its shared eligibility test, executor path, `Kk` mask hook and arms for both reorder families; the scan's shadow recorder; an explicit-deal
  runner with a restart-pinned manifest; the label recorder; `scripts/shop26_check.py`. Tests: R's results unchanged
  by the new entry point (recorded firings); AO2 equals AO on boards without a copier; the owner's boards (Blueprint
  with Cavendish x3 sits left of it at the right end; with Ramen x1.3 it copies the +Mult joker; a Baron board; and
  Blueprint + Acrobat + Joker, where Blueprint stays on Acrobat; a Blueprint already copying Mail-In Rebate keeps the
  live order; an Ante 1 copier board is compared with the live order); K's executor on fixtures (free slot, full board,
  Negative copier, no candidate, a board with Acrobat and a plain Joker sells the Joker); the scan equals AO; prefix
  identity; one smoke on 10 deals plus one known scorer-firing fixture, with worker-seconds per estimator call.
- **Stage C build** (`native/` changes: golden records and the clean-clone regression): the scripted step, the layer,
  the shop teacher, `--ao-train`, the probe tool, lanes. Tests: flag off leaves the trainer's arguments, manifest and
  golden records unchanged; the whole reorder-plus-NextRound transition equals the Python evaluation route on the same
  live state (game hash, next observation with shop rows, table, mask, reward, counters), including a multi-swap exit
  at charged step 599, the cap on the 600th agent decision, a second env finishing normally, a reset between
  `step_async` and `step_wait`, and the table RNG through the first later table that draws (a shop with consumables
  included; an unexplained mismatch blocks launch); one copier board where AO2 differs from AO, scored from the native
  snapshot, with `classify` identical on both routes and 0 unreadable; the teacher's masked loss and gradients on a
  sale label and a buy label, and no teacher step after update 195; one smoke of an OT lane (50k steps, reporting
  steps/s once copier boards are common) and of the evaluation.

**For the build freeze** (Sol r3's should-fixes; the build thread pins them and the freeze review checks them): the
engine compatibility source, public-pool canonical order, seed serialisation, candidate tie-break and how score
contributions are attributed; support and refusal rates beside the idle and target counts; the legal and counter
checks on the sale and buy path; the alternate-sale replay; the teacher's batch composition and coverage floors by
decision type; rollout and sidecar health windows, the teacher's KL logged on rollout states and how it is used; the
probe checkpoint bound to the completed update count (the final ZIP may pass +1M by part of a rollout); acquisition
and sale events recorded for P by the same instrumentation as O and OT; numeric initial deal seeds logged; estimator
draws keyed by the public seed and independent of the hidden deck order. From Fable r3: C1's PPO and deal-stream
seeds prelisted and unused by shop19; the probe checkpoint may be the +500k milestone file if its sidecar shows 195
updates trained (S9); the lane script's `stop_sK` pass files changed for all three arms alike (S11).

## 10. Machines, time and disk (estimates; shop25 holds both machines now and nothing here starts before it ends)
Workers from `scripts/machine.py`; the Mac under the power rule. The estimator costs a median 0.24 s per attempted
exit in rule R's records (p90 0.40 s; Sol r2's recount of `data/shop21_rao_952000/.../rao_log.csv`), so every line with
K or AO2 is re-measured at the smoke and has a stated budget.
| Step | Work | Mac (W=12, 3 lanes) | Disk (per-game files and merged, until finalized) |
|---|---|---|---|
| B scan, arm AO | 15,000 games | about 1.7 h (shop19: 24,000 in 2 h 52 min) | about 2.5 GB |
| B replays | AO2 on the union and 300 control deals; 2 K arms on eligible games (a few thousand games in all); the extension block and the AO-family K arms if needed | about 1-2 h, budget 4 h (6 h with the extension) | under 1 GB |
| C1 training | 9 lanes, 3 waves | about 1.5 h, more if copier boards become common | 9 x about 60 MB |
| C1 evaluation and probes | 9,000 games + probes | about 1.2 h | about 1.5 GB |
| C1 screen games for section 6 | the parent-selected probe-block deals x 9 copies (under 1,000 games expected) | minutes | under 0.2 GB |
| C1 extra block, only if under 30 Blueprint acquisitions | 9,000 games | about 1.2 h | about 1.5 GB |
| C2 scan and training | 15,000 parent games; 30 lanes, 10 waves | about 1.7 h + 4-5 h | 2.5 GB + 30 x about 60 MB |
| C2 evaluation + panel | primary deals + 30,000 ordinary-block + 18,000 panel games | about 6-7 h | about 8 GB |
Linux (W=8, one lane at a time) is the fallback, roughly two to three times as long for training; a stage is not split
across machines without the identity check. Job copies `jobs/shop26/{build,run}` about 3.7 GB each. Build time: Stage
B about one and a half days of agent work, Stage C about two. Close-out per protocol step 7.

## 11. Deals
Stage B 922000-926999 (labels 922000-925499; probes 925500-926999; extension 927000-929999); C1 evaluation
971000-971999; C1 extra block for the (kept) line 973000-973999; smoke 972000-972009; tests 972010-972029; C2 parent scan 934000-938999; C2 ordinary block
939000-939999 (descriptive). All unseen (`handoff.md`, "Deals spent by shop22" and "Deals reserved by shop25"); none near shop25's
963000-965249. Reserved from this freeze on; smoke, tests and debugging stay inside their own ranges.

## 12. Risks
- Stage B may show a copier is worth little to this agent as it plays today. Then no training is spent, by design.
- AO2 scores only the next blind's first hand: money, growth and round-position targets are outside it. AO2 keeps a
  copier on such a target when it is already there, but never seeks one. The owner's Mail-In Rebate use (0g) and his
  re-pointing of a copier during a blind are outside this training pass.
- K may sell only jokers the scorer can value, so on some boards it passes a trade the owner would make.
- The teacher has few labels (a few hundred rows per lineage, each reused about 100 times); it may fit them without
  generalising. Agreement on training labels and the held-out probe separate the two.
- Probe states are few for Blueprint (about 30-50 per lineage).
- If Blueprint is eligible in about 1% of games, 3,000 games hold about 30 chances, so the (kept) line's 30
  acquisitions may be out of reach even with the extra block. C1 then ends as HOLD, "too few Blueprints seen", and C2
  does not run.
- Estimator calls inside the training loop slow copier boards; the smoke measures an OT lane after the teacher took.

## 13. Where the reviews' must-fixes went
**Sol r1 (v1):** 1 sections 5, 9. 2 no historical controls. 3 sections 4, 6 (full cohort, lane checks, checkpoints).
4 acquisitions count buys and picks; exposure is defined on recorded exits (3.4). 5 section 7; AO2 logs sort ids. 6 one
confirmatory endpoint; gates fixed here. 7 section 10; `shop26_check.py`.
**Sol r2 (v2):** 1 section 3.4 (own baselines, union, prefix identity, unit, clustering, extension rule). 2 sections
3.1-3.3 (order-preserving scoring, state seed, joint targets, K's eligibility, executor, mask hook; no board cache).
3 section 3.5 (Blueprint gate, AO2's harm tolerance and exposure). 4 sections 3.6, 4 (teacher, loader, split, path
probe, kept line, routes, wording). 5 section 6 (30 new copies), section 4 (lane checks, checkpoints), section 7.
**Fable r2 (v2):** 1 section 3.2 (paired margin, class R guard, state seed), 5. 2 section 3.3 (classes S and D, open
cases). 3 section 3.4. 4 sections 1 (size), 3.5 (three-outcome gate), 6 (primary deals where a copier is offered).
5 section 4 (kept, same-lineage stayed, training exposure, wording). 6 section 4 (lane checks, checkpoints).
**Sol r3 (v3):** M1 section 3.2 (baseline is the order AO plays, protected targets, neutral snapshot, common idle
count). M2 sections 3.3, 3.6 (one legality and cash test, ranking, full-mask labels, money jokers outside the sale
rule). M3 sections 3.4-3.6 (strata, extension rule, extension deals feed labels, coverage in the fitting bank). M4
sections 3.4, 3.5 (AO-family K arms; what the contrasts mean). M5 section 4 (Blueprint-specific gate, HOLD, routes).
M6 section 6 (parent-selected Blueprint deals, two screens, harm check only under an amendment).
**Fable r3 (v3):** 1 section 4 ((kept) on Blueprint alone with the live-target share, the extra block 973000-973999,
routes), sections 10, 11. Should-fixes S1-S8, S10, S12, S13 are covered by Sol r3's text or taken here (sha256 seed,
the HURTS guard, the probe-deal wording, the Antes 1-8 flag); S9 and S11 go to the build freeze. Where the two seats
differ the stricter text stands: the extension's deals all feed fitting labels (Sol M3) and no 70/30 split of the
extension (Fable S2); the final probe floor is 0.01 (Sol M5), above Fable's 0.005; the HURTS guard (Fable S5) is added to Sol M6's verdict
text. The fixes are applied in substance, and Fable's (kept) text is reworded (candidate copies; HOLD in place of
"not met"). Neither seat has read v4: the build thread's freeze council checks v4 against both r3 files.
Should-fixes taken: label and probe counts stated; exposure wording; stage D names training starts;
K's one-step path; joint targets for two copiers; the hypothesis wording; cost re-measured. The facts ledger's deal
proposal (F6e) is superseded by section 11.
**Freeze council r1 (v4 -> v4.1, build thread, 19 Nov):** Sol (`advisor/shop26_freeze_sol_r1.md`) P1 section 3.4
(selected family's K arms only; tranche publishes no mean), P2 section 4 (one count rule for the extra block, per-arm
(kept), routes, readouts 5-6), S5 section 6 (selection-tilt wording), S6 section 3.6 (probe wording); Opus
(`advisor/shop26_freeze_opus_r1.md`) SF1 section 6 (power method frozen before C1 readouts), SF2 section 3.6, routes
order. Stage B pins (Sol B1-B5, Opus FM1-FM4) are in `shop26/stageB_prereg.md`.
