# shop26 plan v3: the agent learns what copy jokers are worth (order, value, buying) — DRAFT

Round 26. Draft by the Round 26 planning thread, 19 Nov 2026. v1 (`shop26/plan_v1_superseded.md`) is superseded; v2 is
this file at commit 1bde6939e.
- **Owner decisions** (`shop26/owner_questions.md`): 0a joker order goes into training as a free scripted reorder; 0c
  the goal widens to buying, "the main priority now"; 0e-0g his own rule: he always buys Blueprint; it copies the
  strongest xMult joker, a flat +Mult joker when the xMult is weak, or a money joker such as Mail-In Rebate; which
  joker he sells depends on the board.
- **Facts:** `shop26/facts/facts.md` (F1-F7, F4b-F4d), `shop26/owner_play/audit_{sol,fable}_r1.md`.
- **Reviews:** Sol plan r1 on v1 (`advisor/shop26_plan_sol_r1.md`); built-in advisor
  (`advisor/shop26_builtin_advisor_2026-11-19.md`); council r2 on v2, both DISAGREE
  (`advisor/shop26_plan_{sol,fable}_r2.md`). Section 13 says where each must-fix went.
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
(section 6) is judged on deals where a copier is offered.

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
| C2 | Confirmation of the passing arm against plain, 30 new copies | yes | blinds verdict (the one confirmatory endpoint) |
| D | Named follow-ups, each with its own plan: copier-board training starts (Stage B's recorded games are the bank); an offer-value feature; a one-move reorder action for the agent ("move joker i leftmost", the refined option (b)); re-pointing a copier during a blind | - | not in this plan |

The owner approves this plan once. Stage gates are read by the Sol + Opus council (AGENTS.md "Autonomy") and reported
to the owner in plain language. A STOP comes back to the owner with a recommendation.

## 3. Stage B: AO2, rule K and what a copier is worth (no training)
### 3.1 The estimator's new entry point
Rule R's `Estimator` (`replacement_rule.py:257-314`) re-sorts every board into AO's order and seeds from an integer
deal and a visit count. Stage B adds, without changing R's defaults or results: (a) `scores_in_order(base, order)`,
which scores a board in a given joker order on the same draws; (b) a draw seed taken from the game state alone (a
hash of the game seed string and the count of blinds beaten), identical on the evaluation route and in the training
layer, so no visit counter and no saved state. Scores are reused only inside one firing; nothing is cached across
firings.

### 3.2 AO2 (`joker_order_rule` VERSION 2, to FREEZE)
What it is: a search over a few orders by the engine's score of the **next blind's first hand** on 32 hands sampled
from the public deck. It is not a full valuation: money (Mail-In Rebate, owner 0g), growth, repeat-hand and
round-position effects and boss rules are outside that score.
- Boards without a copier: exactly AO (Antes 3-8).
- Boards holding Blueprint or Brainstorm, in a shop of **Antes 1-8**:
  1. Candidates: AO's own order; the live order; and for each joint assignment of copy targets to the copiers on the
     board (targets resolved by sort id with the engine's chain rules; every `blueprint_compat` joker and "nothing"),
     AO's best order under that assignment (keys S, P, M, R). Scope as AO: at most 6 jokers; Baseball Card, Dagger and
     pinned boards are no-ops.
  2. AO2 leaves AO's order only when the best candidate beats AO's order on the same 32 hands with a positive paired
     lower bound (`mean(d) - 2.33 sd(d) / sqrt(32) > 0`, R's test), **and** no copier's target in AO's order is a
     joker the estimator cannot value (R's class R: Card Sharp, Acrobat, Loyalty Card, Mystic Summit, Dusk and the
     rest of that list, `replacement_rule.py:130-132`). Otherwise AO's order stands. A scorer failure keeps AO's
     order and is counted.
  3. Logged per firing: copier and target sort ids before and after, the candidate count, both scores.
- The build's facts step counts from records, before the freeze: copier boards holding a class R joker, and copier
  boards whose only useful target is a money joker.

### 3.3 Rule K (the owner's rule 0e-0g as a scripted trade, to FREEZE)
**Eligibility** (one function, used by the scan's shadow recorder and by K): the agent's greedy NextRound in a shop;
Blueprint or Brainstorm on offer (not already held as the same key by a K buy; K never replaces or sells a copier);
R's `hidden` and `stone` gates do not apply; and either a legal direct BuyCard exists (a free slot, or a Negative
copier), or a sale candidate exists with `dollars + sell_value >= cost` (cash only, no credit; no reserve, since the
owner's $25 is "not a hard rule").
**Sale candidates:** held jokers of R's classes S and D, the jokers the estimator can value; never a copier, an
eternal or a Negative joker. This is a list of what the scorer can see, not a ranking: among candidates the estimator
chooses the sale that leaves the highest estimated score for the new board in the reorder's order (owner 0g). Ties:
the lower held index. No candidate: no trade, counted `no_sale`. With both copiers eligible: the trade with the
higher estimated score. (Whether money jokers may also be sold is owner question 2.)
**Firing:** at the **first eligible exit of a game, once per game** (an index-trade study). Preflight and execution use
R's isolated executor pattern with an optional sale (one step for a direct buy, two for sale then buy); cash, phase,
bought id, removed id and cap increments are asserted. Then the reorder, then NextRound.
**Variants:** `Kk` masks SellJoker of the bought copier's sort id for the rest of the game, in every phase where the
sale is legal (if the mask would leave no legal action it is lifted for that step and counted). `Kf` leaves the agent
free to sell it.

### 3.4 Design
- **Block:** 5,000 fresh deals x 3 copies, 922000-926999, frozen. One extension, 927000-929999, is taken if and only
  if fewer than 150 Blueprint-eligible games exist after the block (a rule on exposure counts alone, decided before
  any contrast is opened).
- **Scan:** arm `AO` with a shadow recorder: one row per exit with a copier on offer (key, cost, dollars, free slots,
  sale candidates, K-eligible) and one flag per game "a copier was held at some exit". Test: the scan equals plain AO
  on 3 deals.
- **AO2 baseline:** `AO2` is played on the union {AO game held a copier} + {AO game had a K-eligible exit}. Outside the
  union an AO2 game equals the AO game by construction (AO2 is AO without a copier); a sample of 300 other deals is
  played to prove it. K's eligible exits for the AO2 family are read from the AO2 games' own shadow rows.
- **K arms:** `KkAO2` and `KfAO2` are played on the games K-eligible in their AO2 baseline. `KkAO` (against `AO`) is
  played only if AO2 fails its gate. Each K game must equal its baseline through the pre-trade state (agent-step
  index, observation, mask, table, state hash, table RNG): prefix identity, checked for every game.
- **Unit and interval:** the eligible game (copy x deal). A contrast is the mean of paired game differences (K arm
  minus its baseline) over eligible games; the 95% interval clusters games by deal. Also printed: eligible counts per
  copy, copier and ante; the all-scan effect with unchanged games as zero; games where K was eligible but did not
  trade (they stay in the contrast).
- **Sizing tranche:** the first 1,000 deals are run through every arm first. From them the smallest V the block can
  see (80% power) is logged, for Blueprint and pooled, before the rest is read.

### 3.5 Readouts and gates
- **O2 = AO2 - AO** on games where the AO game held a copier. AO2 replaces AO (in evaluation, training, K's ranking and
  the labels) if at least 150 such games exist, O2's point estimate is at or above 0, its lower end is above -0.5
  blinds per such game, and idle copiers after the reorder fall. Otherwise AO stays, and "the reorder" below means AO.
- **V = Kk(reorder) - (reorder)**, per eligible game, read **for Blueprint and Brainstorm separately** (strata by the
  copier at the first eligible exit, a pre-trade fact). V is the effect of the forced trade plus the sale restriction
  on an agent that was never trained with a working copier: a floor for a taught agent, not its value.
  `Kf - baseline` shows the same trade with the agent free to resell; `Kk - Kf` the cost of its resale habit.
- **Gate to C1, on Blueprint:**
  - HOLD and diagnose: fewer than 40 Blueprint K trades in any lineage after the extension (too few labels).
  - STOP and return to the owner: V for Blueprint has its upper end below 0, or its point estimate at or below 0.
    The report separates trade quality (what K sold), early resale (Kf) and target support (boards AO2 cannot score).
  - Otherwise C1 runs, reported as "value confirmed" (lower end above 0) or "value not confirmed" (interval spans
    zero). A Brainstorm result never clears or blocks this gate.
- Reported beside V: exposure x V, the implied all-games effect, next to C2's half-width.

### 3.6 Labels and probe states
- Every trade of arm `Kk(reorder)` is recorded for the teacher: the real policy observation, full agent mask, action
  table and row index before the sale (label: K's SellJoker row) and after it (label: the BuyCard row); a direct buy
  is one labelled state. Sort ids and legality are checked against the stack; the bank is hashed.
- **Split by deal, frozen now:** 922000-925499 give training labels; 925500-926999 give probe states (held out from
  fitting; they do count in V). Probe deals are never used for labels, tuning, starts or any later selection.
  Expected: about 30-50 Blueprint probe states per lineage, as few as today's 13-14 if exposure is low.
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
  them. Coefficient 1.0. Minimum to launch a lineage: 40 Blueprint trades (the Stage B gate). **On for PPO updates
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
     endings shown separately); blind entries with a copier that has a live target, per 1,000 games; blinds.
  4. **Training exposure:** sampled copier acquisitions, sales and games holding a copier per 100k steps, from the
     layer's per-episode `info`, all arms.
- **Gate to C2, OT against the P copy of the same lineage, all in every lineage:**
  - (took) after update 195, the Blueprint path probability's median is at least 0.05;
  - (stayed) at +1M it is still at least 1 log10 above the same lineage's P copy;
  - (games) more Blueprint acquisitions than the same lineage's P copy;
  - (kept) pooled over the three OT copies, read when they hold at least 30 acquisitions: at most 25% of acquired
    copiers sold within one blind (reference: 50% for rule-bought Blueprints, 10% for R's other buys), and
    live-target copier entries per 1,000 games above the same lineage's P copy;
  - (no collapse) OT's copies-mean blinds not more than 0.33 below P's.
  OT against O is printed the same way (what the teacher adds to the reorder), and O against P (what the reorder
  alone does; forecast: nothing for Blueprint).
- **Routes.** All met: C2 with OT. Took, bought, not kept: copier-board training starts (stage D) are the next step.
  Took but did not stay: read training exposure first; under 100 sampled copier games per copy the reading is "too
  little experience" (again starts), otherwise the offer-value feature. Nothing took with high agreement on the
  training labels: a generalisation result, to the feature. Nothing took with low agreement: a build fault. O alone
  meets the gates: C2 with O. "Stayed" means the habit was not unlearned in 500k steps without the teacher; only
  C2's blinds say whether it pays.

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

## 6. Stage C2: confirmation (30 new copies)
- The passing arm against `P`: 5 copies per lineage per arm, **all 30 trained new** with prelisted, unused PPO and deal
  seeds, in mixed waves balanced by lineage and machine. C1's copies are not counted.
- **Primary block: deals where a copier is offered.** A fresh block (934000-938999 x 3 parents) is scanned with the
  **parent** copies (arm reorder, shadow recorder); deals K-eligible in the parent's game are the lineage's primary
  deals (the selection uses the parents only, so it is the same for both arms). Every C2 copy plays its lineage's
  primary deals and the common no-harm block 939000-939999.
- **Rule for the endpoint, fixed by a count from C1, not by an outcome:** C1's P copies play the probe-block deals
  that were K-eligible for their parent; if a copier is affordable at an exit in at least 20% of those games, C2's
  primary endpoint is blinds on the primary deals. If not (paths diverge too much for parent selection to work), C2's
  primary endpoint is blinds on the no-harm block, declared a no-harm check with no HELPS expected, and the council
  may cut C2 to 3 copies per lineage per arm by an amendment before any C2 lane trains.
- **Primary (the one confirmatory endpoint): B** = a copy's mean blinds on its primary deals under the evaluation
  reorder; copy as the unit, lineage as a block (equal weight per lineage, pooled within-cell variance, 24 df), 95%
  interval: HELPS / HURTS / NO MEASURED READING. Scope: these three parents and these blocks. The half-width on
  primary deals is not known; C1's nine copies give a first estimate, logged before C2 trains.
- **Full cohort.** A required copy that stops, is invalid, or was resumed from a checkpoint gives NO CONFIRMATORY
  READING; survivor contrasts are descriptive. A failed campaign does not trigger any follow-up by itself.
- Lane checks and checkpoints as C1. Descriptive: the no-harm block, acquisitions and holds by copier, wins
  (counts), the panel rows (A and the reorder arm), Antes 1-4 against 5+, the Obelisk line, unequal-variance and
  deal-only sensitivities.
- Routes: HELPS: the arm becomes the continuation recipe on this lineage. NO MEASURED READING with C1's gates met: the
  behaviour changed without a measured gain; the council weighs stage D. HURTS: reverted, written up.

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
- Scripted steps (reorder swaps, K's trades) are not agent actions, cost nothing, and cannot be chosen or repeated by
  the agent; the agent's own step cap is unchanged.
- "Buys copiers then sells them" would pass a buy count: the C1 gate has the (kept) line for it.
- A teacher that makes the agent buy copiers everywhere would pass a probe: the weak-board control shows it.
- Blinds from blind rows match runs.csv; no game above 24; every win has 24; an engine win below 24 is traced.

## 9. Build and tests (the minimum, once at the final code; `blast-radius` before, `tdd`, `review-diff` after)
- **Stage B build** (no `native/`, no observation change): the estimator entry point; AO2 beside AO v1; rule K with
  its eligibility function, executor path, `Kk` mask hook and arms; the scan's shadow recorder; an explicit-deal
  runner with a restart-pinned manifest; the label recorder; `scripts/shop26_check.py`. Tests: R's results unchanged
  by the new entry point (recorded firings); AO2 equals AO on boards without a copier; the owner's boards (Blueprint
  with Cavendish x3 sits left of it at the right end; with Ramen x1.3 it copies the +Mult joker; a Baron board; and
  Blueprint + Acrobat + Joker, where Blueprint stays on Acrobat); K's executor on fixtures (free slot, full board,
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

## 10. Machines, time and disk (estimates; shop25 holds both machines now and nothing here starts before it ends)
Workers from `scripts/machine.py`; the Mac under the power rule. The estimator costs a median 0.24 s per attempted
exit in rule R's records (p90 0.40 s; Sol r2's recount of `data/shop21_rao_952000/.../rao_log.csv`), so every line with
K or AO2 is re-measured at the smoke and has a stated budget.
| Step | Work | Mac (W=12, 3 lanes) | Disk (per-game files and merged, until finalized) |
|---|---|---|---|
| B scan, arm AO | 15,000 games | about 1.7 h (shop19: 24,000 in 2 h 52 min) | about 2.5 GB |
| B replays | AO2 on the union and 300 control deals; 2 K arms on eligible games (a few thousand games in all) | about 1-2 h, budget 4 h | under 1 GB |
| C1 training | 9 lanes, 3 waves | about 1.5 h, more if copier boards become common | 9 x about 60 MB |
| C1 evaluation and probes | 9,000 games + probes | about 1.2 h | about 1.5 GB |
| C2 scan and training | 15,000 parent games; 30 lanes, 10 waves | about 1.7 h + 4-5 h | 2.5 GB + 30 x about 60 MB |
| C2 evaluation + panel | primary deals + 30,000 no-harm + 18,000 panel games | about 6-7 h | about 8 GB |
Linux (W=8, one lane at a time) is the fallback, roughly two to three times as long for training; a stage is not split
across machines without the identity check. Job copies `jobs/shop26/{build,run}` about 3.7 GB each. Build time: Stage
B about one and a half days of agent work, Stage C about two. Close-out per protocol step 7.

## 11. Deals
Stage B 922000-926999 (labels 922000-925499; probes 925500-926999; extension 927000-929999); C1 evaluation
971000-971999; smoke 972000-972009; tests 972010-972029; C2 parent scan 934000-938999; C2 no-harm block
939000-939999. All unseen (`handoff.md`, "Deals spent by shop22" and "Deals reserved by shop25"); none near shop25's
963000-965249. Reserved from this freeze on; smoke, tests and debugging stay inside their own ranges.

## 12. Risks
- Stage B may show a copier is worth little to this agent as it plays today. Then no training is spent, by design.
- AO2 scores only the next hand: money, growth and round-position targets are outside it; the class R guard keeps
  AO's order there. The owner's Mail-In Rebate case (0g) is not served.
- K may sell only jokers the scorer can value, so on some boards it passes a trade the owner would make.
- The teacher has few labels (a few hundred rows per lineage, each reused about 100 times); it may fit them without
  generalising. Agreement on training labels and the held-out probe separate the two.
- Probe states are few for Blueprint (about 30-50 per lineage).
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
Should-fixes taken: label and probe counts stated; exposure wording; stage D names training starts; `KfAO` cut;
K's one-step path; joint targets for two copiers; the hypothesis wording; cost re-measured. The facts ledger's deal
proposal (F6e) is superseded by section 11.
