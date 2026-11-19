# shop26 plan v2: the agent learns what copy jokers are worth (order, value, buying) — DRAFT

Round 26. Draft by the Round 26 planning thread, 19 Nov 2026. v1 (`shop26/plan_v1_superseded.md`: AO in training alone,
15 vs 15 copies) is superseded.
- **Owner decisions** (`shop26/owner_questions.md`): 0a joker order goes into training as a free scripted reorder; 0c
  the goal widens to buying, "the main priority now"; 0e-0g his own rule: he always buys Blueprint; it copies the
  strongest xMult joker, or a flat +Mult joker when the xMult is weak, or a money joker such as Mail-In Rebate; which
  joker he sells depends on the board.
- **Facts:** `shop26/facts/facts.md` (F1-F7, F4b-F4d), `shop26/owner_play/audit_{sol,fable}_r1.md`.
- **Reviews so far:** Sol plan r1 on v1, DISAGREE, 7 must-fix (`advisor/shop26_plan_sol_r1.md`; section 12 says where
  each went); built-in advisor (`advisor/shop26_builtin_advisor_2026-11-19.md`).
- **Never a reward term.** Everything here is a scripted step of the environment, a test-time rule, or teacher labels.

## 1. What went wrong (post-mortem) and the question
**Post-mortem.** After run01's stall the agent's joker moves were masked. In shop07 a fixed reorder rule (AO) was added
at evaluation only, because it was cheap and read +0.31 blinds. Its side effect on learning was never counted: in every
training game a bought joker sat at the right end, so a Blueprint copied nothing, and the agent learned that Blueprint
is a weak card. Evidence:
- The shop13c line buys Blueprint 0-2 times per 1,000 games (F4).
- With Blueprint affordable and a slot free, it ranks the buy about 3,000 times below its best action; by the late
  sell-then-buy route it would try the move about 0.03 times in a +1M continuation (F4b). It does chain a sale and a
  buy for jokers it wants (Ice Cream at 92% of late offers, `improvements.md:97-99`), so the mechanics are not the
  obstacle; the valuation is.
- When rule R bought it a Blueprint and AO placed it, the agent sold 19 of 28 (14 at the next shop), against 38% (10%)
  for R's other buys (`advisor/shop26_builtin_advisor_2026-11-19.md`).
- AO itself is half blind: 68 of the engine's 121 copyable jokers are outside its value table, and nearly every copier
  that still copies nothing after AO sits on a board with such a joker (F4d). The owner's targets Baron and Mail-In
  Rebate are among them.

**Question.** Can the agent be brought to buy, keep and use copy jokers by (1) a reorder that sees every copy target,
run in training and evaluation alike, and (2) a teacher that shows the sale-then-buy the owner makes; and does it then
beat more blinds?

**Why it matters for the win rate.** The owner calls Blueprint one of the strongest cards: beside a x3 joker it makes
x9. Games end at the Ante 5-6 bosses for lack of score. Stage B measures what a copier is worth to this agent before
any training is spent on it.

**Forecast before data.** Stage B: unknown; the owner's five wins held a copier in two and Blueprint in none, and part
of his value came from re-pointing the copier during a blind, which this plan does not give the agent. Stage C1: the
teacher will raise the buy probability while it is on (shop18's teaching "took"); whether the habit stays once the
teacher is off is the open point. Blinds at C1 (3 copies per arm) will read no measured reading.

## 2. Stages and gates (each stage runs only if the one before passes)
| Stage | What | Training? | Decides |
|---|---|---|---|
| A | Facts from records (done: F4, F4b, F4c, F4d) | no | the redesign |
| B | Test-time, fixed shop13c finals: **AO2** (reorder that sees every copy target) and rule **K** (the owner's "buy the copier" as a scripted trade) | no | whether a copier is worth blinds to this agent, and whether AO2 replaces AO |
| C1 | Three training arms, 3 copies each, +1M: plain, AO2 in training, AO2 in training + copier teacher | yes | whether the agent's own buying changes and stays changed |
| C2 | Confirmation: the arm that passed C1 against plain, 15 vs 15 copies | yes | blinds verdict (the one primary endpoint of shop26) |
| D | Named follow-ups, each with its own plan: an offer-value feature; a one-move reorder action for the agent ("move joker i leftmost", the refined option (b)); re-pointing a copier during a blind | - | not in this plan |

The owner approves this plan once. Stage gates are read by the Sol + Opus council (AGENTS.md "Autonomy") and reported
to the owner in plain language; a failed gate stops the campaign and comes back to the owner with a recommendation.

## 3. Stage B: what a copier is worth, and AO2 (no training)
**AO2** (`joker_order_rule` VERSION 2, to FREEZE in the build's pre-registration). Identical to AO on every board
without a copier. On a board holding Blueprint or Brainstorm, in a shop of **Antes 1-8**:
1. candidate orders: for each joker the copier could copy (and "copies nothing"), AO's best order under that
   constraint (keys S, P, M, R as today);
2. each candidate is scored by the engine on the same 32 hands sampled from the public deck, with rule R's estimator
   (`replacement_rule.Estimator`: no peeking, deterministic per deal and visit);
3. the candidate with the highest mean score wins; ties keep AO's choice. Baseball Card, Dagger, pinned and more than 6
   jokers stay no-ops.
Limits stated up front: the engine score counts chips and Mult of the next hand, so a copy of a money joker (Mail-In
Rebate) or of a growth joker gains nothing in it; the owner's case 0g is outside AO2. The build's facts step counts
such boards from records before the freeze.

**Rule K** (the owner's rule 0e-0g as a test-time trade, to FREEZE). At the agent's greedy NextRound in any shop where
Blueprint or Brainstorm is on offer and `dollars >= cost` (after the sale, if one is needed):
- slot free: buy it;
- board full: sell the held joker whose removal leaves the highest estimated score for the new board in AO2's order
  (the same estimator; never a hand-written ranking, per 0g), then buy;
- at most one trade per exit; no trade when the buy would leave no legal sale or the board holds an eternal-only row;
- then AO2, then NextRound. The trade is scripted (no agent step, no step cost), executed with R's executor.
Variants: **Kk** also masks the sale of a copier K bought, for the rest of the game (keep forced); **Kf** leaves the
agent free to sell it.

**Arms** (hand player and shop are the network's own; greedy): `AO`, `AO2`, `KfAO`, `KkAO`, `KkAO2`, `KfAO2`.
**Design.** A scan plays arm AO on **5,000 fresh deals x 3 copies** (922000-926999). A deal is *exposed* when a copier
is affordable at some shop exit in the AO game. Every other arm replays only the exposed deals; games are identical to
the AO game until the first firing (prefix identity checked), so unexposed deals need no replay. `AO2` is also
replayed on every deal where the AO game ever held a copier.
**Readouts** (unit: the deal, mean over the three copies, 95% interval over exposed deals; the first exposure per game
defines the firing):
- **V = KkAO2 - AO2**: blinds a kept copier adds on this agent's boards. Primary of Stage B.
- KfAO2 - AO2: the same with the agent free to sell (how much its resale habit costs); KkAO - AO (the value under
  today's AO); **O2 = AO2 - AO** on games holding a copier (AO2's own effect); all by copier (Blueprint, Brainstorm)
  and by target class (in AO's table or not).
- Counts: exposed deals per copier and ante, trades, resales within one blind, firings where AO2's order differs from
  AO's, idle copiers after AO and after AO2.
**Sizing.** Expected exposure about 5-8% of games (F4: 41 Blueprint and 21 Brainstorm final-roll offers in 1,350 games at
Antes 4-6 alone), so about 250-400 exposed deals. The per-deal sd of a paired difference is not known for this
design; the scan's first 1,000 deals give it, and the council may extend the block (927000-929999) once, before any
Stage B readout is opened.
**Gates.**
- AO2 replaces AO as the evaluation and training reorder if O2's interval is not below zero and the idle-copier
  count falls; otherwise AO stays and the campaign continues with AO.
- Stage C runs if V's lower end is above 0 for Blueprint and Brainstorm pooled. If V's interval spans zero or is
  negative, the campaign stops and comes back to the owner: a copier is then not shown to help this agent as it
  plays today, and the next candidate is the in-blind use of copiers (stage D), not more buying.
**Labels.** Every K firing in the exposed games is saved as teacher labels for Stage C: the observation and legal mask
before the sale with the SellJoker row K chose, and the observation after it with the BuyCard row (free-slot firings:
the buy alone). Deals 922000-925999 give training labels; 926000-926999 give the **held-out probe states** and are
never trained on.

## 4. Stage C1: does the agent's own buying change, and does it stay? (training, 3 copies per arm)
- **Start:** shop13c_s1-s3 finals (sha256 164f0d2c / e0a25f7e / 68de30e4). **Recipe:** shop19 F's flags, +1,000,000
  steps, `--reseed`, fresh training deals, n_envs 5 (`shop19_plan.md` section 2); one copy per lineage per arm, all 9
  lanes in three mixed waves on one machine. No historical controls are reused.
- **Arms:** `P` plain. `O` the same plus `--ao-train` (the reorder, AO2 if it passed Stage B, as a free scripted step at
  every shop exit in its evaluation scope: section 5). `OT` = O plus the copier teacher.
- **Copier teacher** (never a reward): the existing imitation step after each PPO update (`--teacher-labels`, shop12 /
  shop18) with a new target for shop rows: cross-entropy on the labelled SellJoker or BuyCard row over the legal shop
  actions, on Stage B's label states of the copy's own lineage. Coefficient and batch as shop18 (1.0, 256). **On for
  the first 500,000 steps, off for the last 500,000**, so the end state shows what the game's own reward keeps.
  Checkpoints kept at +500k and +1M (`--keep-ckpt-at`).
- **Readouts per copy, at +500k and +1M:**
  1. **Probe:** on the held-out probe states, median log10 P(buy the copier | slot free) and P(acquire), by copier
     (`shop26/facts/buy_probability/` made a tool). Controls sit at about -1.8 to -3.8 for Blueprint with a
     within-lineage sd of 0.44 (F4c).
  2. **Games:** arm AO2 (or AO), greedy, 1,000 fresh deals (971000-971999) per copy at +1M: acquisitions per 1,000
     games by copier (shop buys and pack picks, Antes 1-8), resale within one blind, blind entries with a copier that
     has a live target, blinds.
- **Gate to C2 (all in every OT copy):** (took) probe P(buy Blueprint | slot free) median at least 0.1 at +500k;
  (stayed) at +1M still at least 1 log10 above the P arm's mean; (games) more Blueprint acquisitions than every P copy;
  (no collapse) OT's copies-mean blinds not more than 0.33 below P's. Arm O is read the same way without "took":
  it shows what order alone does (forecast: nothing for Blueprint, F4b).
- **Routes.** OT passes: C2 with OT. OT took but did not stay: the reward does not back the purchase for this agent;
  report, and go to the offer-value feature (stage D), not to more teaching. Nothing took: a build fault until shown
  otherwise.

## 5. The training reorder layer (to FREEZE; unchanged from v1 except where Sol r1 item 1 applies)
- **Native scripted step** `step_one_scripted(i, a)`: the same stack as `step`, except no step cost, no agent-step or
  action-count increment, and no use of the 600-step cap; SwapJokersLeft in a shop only; fails closed on an illegal,
  unported, rewarded or episode-ending step. Policy-visible counters agree with the evaluation route.
- **Layer** `scripts/joker_order_layer.py` (`VecEnvWrapper`): the action batch is queued in `step_async`; in
  `step_wait`, before the vector's batch step, each env whose sampled action is NextRound in a shop in scope gets the
  rule's target order from `joker_order_rule` (imported, never copied) and its swaps, with evaluation's guards (scope,
  face-down, entry by sort id, base mask, moved id, final permutation). NextRound then runs at its original index.
  PPO stores only the NextRound it sampled. Eligible NextRounds and firings are counted one to one.
- Per-episode readouts in `info`, reset at each autoreset; the manifest records the layer, the rule version and the
  module hashes. No sidecar. An interrupted lane restarts from its parent with the same seeds (no checkpoint resume).

## 6. Stage C2: confirmation (15 vs 15 copies)
- The passing arm against `P`, 5 copies per lineage per arm, all 30 trained fresh in mixed waves (the 3 + 3 C1 copies
  count if their seeds were named for C2 in the freeze; otherwise 30 new).
- **Primary (the one confirmatory endpoint): B** = mean blinds under the evaluation reorder on a fresh 1,000-deal
  block (973000-973999), copy as the unit, lineage as a block, 95% interval, t(24): HELPS / HURTS / NO MEASURED
  READING. Half-width about 0.11 at s = 0.144 (shop19); +0.15 is seen about 80% of the time, less if s is larger.
- **Full cohort.** A required copy that stops, is invalid, or was resumed from a checkpoint gives NO CONFIRMATORY
  READING; survivor contrasts are descriptive. A failed campaign does not trigger any follow-up by itself.
- Secondary, descriptive: acquisitions and holds by copier, wins (counts), the panel rows (A and the reorder arm),
  Antes 1-4 against 5+, the Obelisk line, unequal-variance and deal-only sensitivities.
- Routes: HELPS: the arm becomes the continuation recipe on this lineage. NO MEASURED READING with the C1 gates met:
  the behaviour changed without a measured gain; the council weighs stage D. HURTS: reverted, written up.

## 7. Validity
Minimum list (`notes/minimum_tests.md`): models and module pinned; each evaluation cell complete, once each; no masked
action taken, no dead end, no truncation; identities as pinned. Stage B: prefix identity up to the first firing;
`engine_steps = agent_steps + rule steps`; K's trades leave dollars as computed; the estimator's isolation asserts
(as R). Stage C: implementation failures (wrong scope, bad read, illegal swap, cap or done violation, accounting
error) are faults that stop a lane; low exposure in a correctly run copy is a result, not a fault. Training deals are
`TRAIN...` strings and each env's first seeded reset is checked against every evaluation, label and probe block.

## 8. Loophole review
- No reward is added anywhere. The teacher is a loss on labelled states, switched off for the second half; whatever
  remains at +1M was kept by blinds beaten.
- Scripted steps (reorder swaps, K's trades) are not agent actions, cost nothing, and cannot be chosen or repeated by
  the agent; the agent's own step cap is unchanged.
- "Buys copiers then sells them" would pass a buy count: the gate also reads resale and live-target holds.
- Blinds from blind rows match runs.csv; no game above 24; every win has 24; an engine win below 24 is traced.

## 9. Build and tests (the minimum, once at the final code; `blast-radius` before, `tdd`, `review-diff` after)
- **Stage B build** (no `native/`, no observation change): AO2 in `joker_order_rule.py` (VERSION 2 beside VERSION 1),
  rule K and its arms in `rust_scripted_shop.ARMS`, the label recorder, `scripts/shop26_check.py`. Tests: AO2 equals AO
  on boards without a copier (recorded boards); the owner's two boards (Blueprint with Cavendish x3 goes left of it at
  the right end; with Ramen x1.3 it copies the +Mult joker; `owner_questions.md` 0f) and a Baron board; K's executor
  on fixtures (free slot, full board, unaffordable, no legal sale); null control (K with no copier offered equals
  AO2 on 3 deals); prefix identity; a 10-deal smoke with timing.
- **Stage C build** (`native/` changes: golden records and the clean-clone regression): the scripted step, the layer,
  the shop-row teacher target, `--ao-train`, the probe tool, lanes. Tests: flag off leaves the trainer's arguments,
  manifest and golden records unchanged; the whole AO-plus-NextRound transition equals the Python evaluation route
  on the same live state (game hash, next observation with shop rows, table, mask, reward, counters), including a
  multi-swap exit at charged step 599, the cap on the 600th agent decision, a second env finishing normally, and
  the table RNG after the swaps (a shop with consumables included; an unexplained mismatch blocks launch); `classify`
  gives identical jokers from the native and the evaluation snapshot with 0 unreadable; the teacher loss on a
  fixture batch moves only the labelled rows' logits upward and is exactly off after 500k; one smoke of an OT lane
  (50k) and of the evaluation.

## 10. Machines, time and disk (estimates; shop25 holds both machines now and nothing here starts before it ends)
| Step | Games or lanes | Mac (W=12, 3 lanes) | Disk |
|---|---|---|---|
| B scan, arm AO | 15,000 games | about 1.7 h (shop19: 24,000 in 2 h 52 min) | about 1.3 GB raw |
| B exposed replays, 5 arms | about 1,000-1,200 exposed games x 5 | under 1 h (K and AO2 score with the estimator) | under 0.5 GB |
| C1 training | 9 lanes, 3 waves | about 1.2-1.5 h | 9 x about 40 MB |
| C1 evaluation and probes | 9,000 games | about 1 h | about 0.8 GB raw |
| C2 training | 30 lanes, 10 waves | about 4-5 h | 30 x about 30 MB |
| C2 evaluation + panel | 30,000 + 18,000 games | about 3.4 h + 2.2 h | about 2.5 + 1.5 GB merged, the same again as per-game files until finalized |
Linux (W=8, one lane at a time) is the fallback under the usual power rule, about twice as long; a stage is not split
across machines without the identity check. Job copies `jobs/shop26/{build,run}` about 3.7 GB each. Build time: Stage B
about one day of agent work, Stage C about two. Close-out per protocol step 7; sizes re-measured at each smoke.

## 11. Deals
Stage B scan 922000-926999 (labels from 922000-925999; probe states from 926000-926999; one extension 927000-929999);
C1 evaluation 971000-971999; smoke 972000-972009; tests 972010-972029; C2 evaluation 973000-973999. All unseen
(`handoff.md`, "Deals spent by shop22" and "Deals reserved by shop25"); none near shop25's 963000-965249.

## 12. Where Sol r1's must-fixes went
1 (full transition contract): sections 5 and 9. 2 (G0 and historical controls): dropped; every control is trained in
the same waves. 3 (no survivor verdicts; lane gates under retention): section 6, `--keep-ckpt-at`. 4 (M with pack
picks; a computable offer diagnostic): acquisitions count buys and picks by copier; Stage B's exposure is defined on
recorded exits; the per-offer rate is dropped. 5 (faults against exposure; copier targets by sort id): sections 5 and
7; AO2 logs copier and target sort ids. 6 (error control, joint rule): one confirmatory endpoint (B at C2); stages
B and C1 are gates with thresholds fixed here. 7 (budget, bound records): section 10; `shop26_check.py` binds every
readout to validated records.

## 13. Risks
- Stage B may show a copier is worth little to this agent (its hand play differs from the owner's; no in-blind
  re-pointing). Then no training is spent, by design.
- AO2's engine score misses money and growth targets (0g).
- The teacher may only hold while it is on. The 500k switch-off is there to show that.
- Probe states are few for Blueprint (41 today); Stage B's scan should give several hundred.
- Estimator calls inside the training loop slow copier boards (about 0.1 s each, cached by board); the smoke measures it.
