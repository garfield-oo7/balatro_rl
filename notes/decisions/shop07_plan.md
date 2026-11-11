# shop07 plan: a scripted joker-order rule (no training), plus a late hand-play measurement

Written 11 Nov 2026 by the shop07 questions thread (mcp:c3624158). Inputs: facts `notes/decisions/shop07_facts.md` (Sol facts
r1 OBJECT fixed, r2 AGREE); owner answers `notes/decisions/owner_questions.md` round 8; owner ideas
`notes/design_ideas.md` "Joker order (owner, round 8)". Reviews: Sol plan r1 OBJECT (`advisor/rust_port/shop07_plan_sol_r1.md`;
this version answers it, section 11). Status: **draft for the Sol plan council, then the owner's approval. Nothing is
built or run before the owner approves.**

## 1. Question and hypothesis
- **AO (primary):** does putting the agent's jokers in a better order when it leaves a shop (Antes 3-8) let the shop04c
  finals beat more blinds on the 300 panel deals? Hypothesis: yes, by a small amount. On late boards holding both kinds,
  an xMult joker sits left of a +Mult joker 50% of the time (key-only proxy, facts section 3), and Blueprint / Brainstorm
  sometimes copy nothing useful. The result measures **this rule** plus the policy's reaction to the new order. It does
  not measure the most order could be worth, nor what learned reordering could reach (facts section 6).
- **LH (side measurement, descriptive):** what happens when a fixed scripted lookahead plays the hands from Ante 5 on
  while the agent keeps its own shop? It measures this lookahead plus the network's reaction, not whether hand play or
  board strength is the sole limit (a null can mean a weak heuristic). No training follows from it directly.

Why it moves toward wins: about 60% of games end at Antes 5-6 with full boards, about $68 unspent and losing blinds at
0.65-0.85 of the target (facts sections 1-4). Order is a free gain if it helps; LH informs where the next pass aims.

## 2. Start models, deals, machines (defaults, owner-settled)
- shop04c_s1..s3 finals (`runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip` on the Mac; hashes in
  `rust_port/shop05/start_models.sha256`), greedy, panel deals 100000-100299, the shop06 harness
  (`scripts/rust_shop_panel.py`, `scripts/rust_scripted_shop.py`), the blind recorder on in every arm.
- Control: arm A (the agent's own shop, unchanged), replayed with the recorder for all three copies (gate G0).
- Everything runs on the Mac (`~/jru/wt_launch`); the Linux box gets git and file edits only. Size workers from
  `scripts/machine.py` on the Mac. No training. No reward terms.

## 3. The order rule (arm AO), frozen in the pre-registration
**When.** In a `shop` phase of Antes 3-8, when the agent's greedy choice is NextRound (leave the shop), the rule moves
jokers into the target order, then executes that same NextRound (the original leave-shop intent; no new policy
decision, no second firing). Pack openings and blinds are untouched; Antes 1-2 are left alone.

**Scope: when the rule does nothing.** A firing is a **no-op** (no swaps, reason counted and reported per copy) when the
board has: fewer than 2 jokers; more than 6 jokers (Negative editions can raise the slot count); any pinned joker
(engine `action.rs:395-416` refuses swaps across it; pinned jokers are not expected at White Stake); a Ceremonial
Dagger (its sliced chain, `joker/batch_d.rs:99-136`, is a survival rule this surrogate does not model; on 9 of 2,700
Ante 3-8 G1 boards); or Baseball Card, held or reachable by a copy (its x1.5 is an OtherJoker effect at every
Uncommon's slot, also from copies, `scoring.rs:549-570`, `joker/batch_c.rs:473-481`; on 54 of 2,700 boards). This is a
narrower rule than the owner's default: Dagger and Baseball boards are left alone (stated in the approval request).
Otherwise, with no pinned joker, every ordering is reachable by adjacent swaps.

**Target order: one total, deterministic choice** among all n! orderings (n <= 6, at most 720) of the board, compared by
these keys in order (lexicographic):
1. **Highest score surrogate S** (below). Exact comparison: S is computed in exact rationals (Python `fractions`) from
   the frozen values; candidates are enumerated in lexicographic order of current indices, and only candidates whose S
   equals the global maximum go on to key 2.
2. **Owner's Polychrome preference P** (lower is better): the sum of the positions (0 = leftmost) of the Polychrome
   jokers that are not copy jokers. Among orderings with the maximum S this moves Polychrome jokers left; among pure
   multipliers this costs nothing ("score first", section 10 Q3).
3. **Fewest moves M**: the Kendall distance (adjacent swaps) from the current order.
4. **Rank tuple R**: the tuple of each joker's current index, read in the new order; the lexicographically smallest
   wins (a total order on permutations; ids are only used to track jokers).
The current order is always a candidate (no constraint removes it in the default), so a board already best by keys 1-4 gets no swaps. Jokers may move under any
key; key 3 keeps moves to those keys 1-2 ask for.

**The score surrogate S** (main scoring stage only; frozen with a value table and tests). Start at mult 4; walk the
board left to right: a Holographic edition adds +10 before its joker; the joker's main effect applies (+Mult adds its
current value, xMult multiplies by its current value); a Polychrome edition multiplies by 1.5 after its joker.
Blueprint applies the main effect of the joker directly to its right, Brainstorm that of the leftmost joker, each at its
own position, only when the resolved target is `blueprint_compat` (`centers.json`), resolving chains as the engine does
(`joker/mod.rs:299-321`); a chain that loops or ends on a non-copyable joker copies nothing. Engine tests check the copy
and chain cases and that S ranks a set of hand-built boards in the same order as the engine scorer on a fixed hand.
Values: the joker's current value read from its `ability` (grown values included) by a per-key table the build thread
freezes with tests; a joker the table cannot read uses a class default (xMult 1.5, +Mult 4), counted and reported.
Conditional jokers (e.g. The Duo) are valued as if they trigger. **Out of scope, stated as limitations:** per-card and
held-in-hand stages (e.g. Photograph and Smiley Face, applied in joker order, `scoring.rs:349-413`; Baron), chips,
money, debuffs.

**Owner answers (section 10): the plan specifies only the default** (Sol plan r3.1-r3.2 found the offered alternatives
under-specified): Q1 both readings (copy jokers may break the +Mult-before-xMult order; a Polychrome copy joker goes
where it copies best; S places copies, P excludes copy jokers); Q2 option B (key 1 as written); Q3 score first (keys
1-2 as written). Choosing any other variant is a written plan amendment with its own Sol review before the freeze; the
build thread does not invent one.

**How it moves jokers.** Through ordinary engine swap actions (types 15/16) as a scripted controller step, at most
n(n-1)/2 swaps per firing (10 for 5 jokers, 15 for 6). Executor rules (acceptance-tested): re-read the action table
after every swap and choose the swap by the moving joker's instance id; check each swap against the engine's legal set
(the agent's swaps stay masked; the driver's `assert mask[a]` gets an exception for the rule's own swaps only); a
refused swap stops the run (section 4). `RunWrapper.scripted = True` around the swaps and restored in `finally` before
the NextRound, so the swaps are not agent steps and NextRound is. NextRound is re-resolved from the final action table
(not its original index) and executed without another policy call. **The swaps must not consume the agent cap or the
600-step cap**: the build proves this or extends the cap by exactly the scripted step count, and logs engine steps,
scripted swaps and agent steps separately per game. Cases tested: 0, 1, 5, 6 and 7 jokers, duplicates of one key,
pinned, Dagger and Baseball boards (no-ops), already-best boards (no swaps), the copy counterexamples of Sol plan r1.1,
each owner contingency variant.

**Identity.** Its own entry in `rust_shop_panel.identity()` (rule version, value table hash), the pattern AF and AM use.

## 4. Gates and verdict (owner round 8 Q2 A), frozen before any AO result
Decision procedure, in this order; a later step is read only if every earlier one passes:
1. **G0, identity and recorded control:** with the rule's code present and switched off, replay arm A with the recorder
   on all 300 deals for all three copies. Each copy must match the recorded `shop04c_sK` rows deal for deal (blinds,
   outcome, steps, wins) and copy 1 must match the G1 folder in `runs.csv`, `events.csv`, `hand_events.csv`,
   `blinds.csv`, `hands.csv`, `game_end.csv` (every non-timing column). These replays are the control rows. A G0
   failure is an INVALID RUN (step 2's handling).
2. **Validity of AO:** 0 refused swaps, 0 rule assertion failures, every firing ends in the target order (asserted
   live), 0 dead ends, agent `masked_taken` 0, and 0 AO games truncated at a step cap (logged engine / scripted / agent
   steps; any truncation is an invalid run, not a result). **Completeness:** 300 unique deals per copy in both arms.
   Any failure: **INVALID RUN**: stop, keep every file, no HURTS / NO MEASURED READING / HELPS. A rerun needs a written
   amendment, a Sol review and a new cache identity; no game is dropped and correctness is not redefined after a CI is
   seen.
3. **Exposure:** at least 30 distinct games per copy where a firing changed the relative order of the board (by
   persistent instance ids, so duplicates of one key count correctly). Below that on any copy: INADEQUATE EXPOSURE,
   statistics descriptive, no verdict.
4. **Primary:** AO minus A, blinds beaten per game, paired by deal; per deal the mean of the three copies' differences,
   then mean +/- 1.96 x sd / sqrt(300) (the shop06 formula; `logs/shop01c_primary.py` with
   `--data data/jackdaw_0.2.3/per_seed.csv` and the AO arm, suffix and A base names given explicitly; the full
   command is frozen in the pre-registration, since the tool's defaults name old arms). Wording from the shop06 pre-registration (lines 99-104):
   - **HELPS:** exposure met on all three copies, all three pairs present, CI above 0, review clean -> write up; bring
     the next step to the owner (learned reordering and/or the rule in every later arm).
   - **HURTS:** CI below 0 -> drop the rule; write up.
   - **NO MEASURED READING:** CI includes 0 -> stop; write up; report to the owner (learned reordering only if the owner
     still wants it for Blueprint).
   - The interval is over these 300 deals for these three copies, not future copies. No other rule is tried on the panel
     in this pass, and the rule is not changed after results.
- **Secondary readouts (descriptive):** firings and swaps per game by ante; surrogate value before and after; copy
  jokers' targets before and after; no-op firings by reason (fewer than 2 / more than 6 jokers, pinned, Dagger,
  Baseball); per-ante pass rates; wins (same deals or not); chips/target of the first
  blind after a changing firing.

## 5. LH, late hand play (owner round 8 Q4 B), descriptive
- **Routing.** At every `selecting_hand` decision from Ante 5 on, the network decides first, as in arm A. If its choice
  is a PlayHand or Discard, the lookahead replaces it with its own PlayHand or Discard; any other choice (a consumable,
  a joker sale) is executed as the network chose. Those steps count as agent steps, as in arm A. Antes 1-4 and every
  shop and pack decision are the network's.
- **Lookahead configuration** (frozen before the pilot): `rust_baselines.ScriptedPlayer("lookahead")`, draws 8, depth 2,
  with an LH-specific scoring context: the **honest view** (no face-down or counter peeking; `rust_score.py:310-313`)
  **and an independent preview random stream** on every search node, seeded from (deal, decision index), never copied
  from the live game's future rolls (`rust_score.py:44-53, 102-124`). `HandState`'s raw hand/deck read (`rust_baselines.py:378-388`)
  is limited to what a player can see (hand, deck composition, not deck order). Arm A and the network's own observation
  are not changed. The full LH configuration goes into the cache identity.
- **Acceptance (LH0):** live game state and random streams unchanged by every lookahead call (isolation check); preview
  draws independent of the live future (a test that changes the live future rolls leaves the choice unchanged);
  **no hidden information**: the choice is unchanged when the hidden deck order is permuted or face-down cards' identities
  are changed (the lookahead reads the deck as its visible composition in a canonical order, rank then suit then
  enhancement, then seal, edition and every other visible scoring attribute, so `Lookahead.draw`, `rust_baselines.py:314-325`, cannot depend on deck order; unknown cards are treated
  as unknown, through a deterministic unknown-card representation the build freezes and the freeze review checks), at both the search input and the scoring path, with legal hand indices preserved; deterministic seeding of hypothetical draws and score
  previews from (deal, decision index), independent of chunk, worker and resume order; Antes 1-4 of every LH game
  identical to arm A's. All of this is in the LH cache identity.
- **Timing gate (owner: "run only if it fits a Mac evening"):** after the freeze, one pilot batch of the 20 non-panel
  deals 900000-900019 on copy shop04c_s1 with the frozen configuration and W workers, W = the number `machine.py` gives
  for the full run, frozen at the pilot. Timed: the batch's elapsed wall time T, from launch to the last game's end,
  startup included. Projection = 45 x T (900 games are 45 such batches; startup is counted 45 times, which is
  conservative; parallelism enters once, through T). If the projection is at most 4 hours, LH runs on the panel with W
  workers; otherwise the projection goes to the owner, no run. If W cannot be used at run time, the pilot is repeated
  at the new W. Pilot games are never rows; only T is read; a change after it needs an amendment and a Sol review.
- **Readout (descriptive):** LH minus A per copy and the copies-mean with a 95% interval. Rescue: the denominator is the
  fixed set of arm A's losing blinds at Antes 5-8 with chips >= 0.80 of target, matched by copy, deal and blind index;
  for each, LH either cleared that blind, lost it, or never reached it (reported as a separate count, not dropped);
  separately the share of those deals LH wins. Discards used per late blind. Later blinds are affected by earlier
  divergence; said so.

## 6. Build steps (the build thread)
0. Pick up (campaign protocol step 1): start row, Mac state, `git log`. Blast-radius check (skill `blast-radius`) on the
   panel loop's assert exception, `RunWrapper.scripted` and the step caps, the arm table and cache identity, the
   recorder with a rule that changes order (it reads the board at blind entry, `blind_recorder.py:105-169`).
1. `scripts/joker_order_rule.py`: surrogate, ordering search, executor, value table, config and version; tests first
   (`tdd`) including the engine-checked copy chains and every case in section 3.
2. Arm AO in `rust_scripted_shop.py` / `rust_shop_panel.py`; G0 on 20 non-panel deals first.
3. Arm LH (routing, scoring context, independent previews) and LH0.
4. Code review: `review-diff`, then a fresh Sol code review (until AGREE, at most 3 rounds).
5. Pre-registration `notes/decisions/rust_port/shop07/preregistration.md` (sections 3-5 as frozen text, commands, outputs),
   Sol freeze review, sha256 + commit. Then the LH timing pilot (non-panel, timing only). No panel game before the freeze.
6. Runs (a run thread watches them): G0, AO x 3 copies, LH x 3 if the timing gate passed. All on the Mac.
7. Results: verdict per section 4, Sol results review, lab-notebook entry 47, README row, results page, publish both
   URLs, handoff, then a questions thread for the next pass (round 9).

## 7. Cost (Mac)
- Build and tests: agent time, a few hours. AO panels: 3 x 300 deals, about 7 minutes with the recorder (shop06 AF 436 s
  wall), plus about 7 minutes for G0. The rule's search over up to 720 orderings per firing is small next to a game. LH:
  set by the timing gate (at most 4 hours or it asks).
- Data: about 20 MB raw per recorder row in git (owner round 8 Q5: keep in git; revisit before any push).

## 8. Not in this pass (recorded)
- Learned reordering (round 7 Q6): after AO's result, back to the owner. Its known needs: swap descriptions in the shop
  rows, checkpoint migration with two gates (old mask: same logits and actions; new mask: measure changed decisions,
  swap probability, ties), a shop-only option in both masks, a per-visit cap, duplicate neighbour encodings, the 32-row
  cap (facts section 6).
- In-blind copy switching (owner's Mail-In Rebate example): needs swaps during hand play; later pass.
- Branching sell-and-buy vs keep test (Sol results r1.6): needs clone replay proof and a randomness coupling design.
- Moving recorder data out of git.

## 9. Risks
- The rule changes what the policy sees in the next blind; a drop can come from the policy's reaction, not the order.
  Secondary readout: first blind after a changing firing.
- The surrogate ignores per-card stages, chips, money and conditions; it can pick an order the real game scores lower.
  The secondary "surrogate before/after" and the primary together show whether that matters.
- Value-table errors: per-key tests; unreadable values counted and reported.
- LH slowness: the timing gate.

## 10. Owner follow-ups (asked with round 8). The plan implements the recommendations (1 both, 2 B, 3 A); any other answer is a plan amendment with a Sol review
1. **What "loosen this rule when it is on Brainstorm or Blueprint" covers.** (i) copy jokers may break the
   +Mult-before-xMult order to copy the best joker; (ii) a Polychrome edition on Blueprint / Brainstorm does not pull it
   to the front. Recommendation: both (the default). Reading (ii) only: section 3 contingency.
2. **Brainstorm layout.** A. Always the best copyable joker leftmost. B. Whichever layout scores higher (the surrogate).
   Recommendation: B (example: two +15 jokers and an x3, base mult 4: 147 with Brainstorm copying a +15 vs 126 with the
   x3 leftmost; hand arithmetic, the build checks it with the engine scorer).
3. **Score first or Polychrome first.** Among pure xMult jokers the Polychrome-first order never changes the score.
   Where it would (mixed boards), A. score first: Polychrome jokers go left only among equal-scoring orders; B.
   Polychrome first even when the surrogate score drops. Recommendation: A.
4. **Narrower than the default** (for information): the rule leaves boards with Ceremonial Dagger or Baseball Card alone
   (9 and 54 of 2,700 late boards in copy 1's games), because their effects (Dagger's sacrifice chain; Baseball's x1.5 at
   every Uncommon joker, also through copies) are not modelled. Pinned jokers and boards above 6 jokers are also left
   alone.

## 11. Sol plan findings and where they are answered
- r1: 1 (infeasible constraints) -> section 3, one lexicographic choice; 2 (Dagger) -> Dagger boards are no-ops; 3
  (sensitivity, mixed effects) -> surrogate S, per-card stages out of scope; 4 (LH) -> section 5; 5 (pilot) -> section 5;
  6 (validity order) -> section 4 steps 1-3; 7 (executor, G0 fields) -> section 3, section 4 step 1; 8 (formula, LH
  wording) -> section 4 step 4, section 5.
- r2: 1 (reachable orders, n > 6) -> no-op scope (pinned, n > 6); with no pinned joker every order is reachable; 2
  (Dagger feeds) -> Dagger boards are no-ops, no adjacency proxy; 3 (Baseball OtherJoker, copies) -> Baseball boards,
  held or copy-reachable, are no-ops; 4 (tie keys, contingencies) -> keys P, M, R defined exactly; the stay-put promise
  removed; each owner answer has a fixed variant; score-first vs Polychrome-first asked (section 10 Q3); 5 (projection)
  -> 45 x T, parallelism once, W frozen; 6 (LH hidden information, seeding) -> LH0; 7 (NextRound re-resolved, primary
  command, G0 invalid, rescue denominator) -> sections 3, 4, 5.
- r3 (final round, OBJECT; to the owner with the plan): 1-2 (the offered alternatives Q1 (ii)-only, Q2 A and Q3
  Polychrome-first were not total, and Polychrome-first would also move Polychrome jokers ahead of ordinary +Mult
  jokers) -> withdrawn; the plan specifies only the default (section 3 "Owner answers"); another choice is an amendment
  with a Sol review. 3 (tolerance not transitive) -> exact rationals, global maximum first. 4 (LH canonical key,
  unknown cards) -> LH0 wording; settled at build and freeze.
