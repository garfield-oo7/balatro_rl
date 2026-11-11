# shop07 plan: a scripted joker-order rule (no training), plus a late hand-play measurement

Written 11 Nov 2026 by the shop07 questions thread (mcp:c3624158). Inputs: facts `notes/decisions/shop07_facts.md` (Sol facts
r1 OBJECT fixed, r2 AGREE); owner answers `notes/decisions/owner_questions.md` round 8; owner ideas
`notes/design_ideas.md` "Joker order (owner, round 8)". Status: **draft for the Sol plan council, then the owner's
approval. Nothing is built or run before the owner approves.**

## 1. Question and hypothesis
- **AO (primary):** does putting the agent's jokers in a good order when it leaves a shop (Antes 3-8) let the shop04c
  finals beat more blinds on the 300 panel deals? Hypothesis: yes, by a small amount. Today 50% of late boards that hold
  both kinds have an xMult joker left of a +Mult joker (key-only proxy, facts section 3), and Blueprint / Brainstorm
  sometimes copy nothing useful. The result measures **this rule** with the policy's reaction to the new order. It does
  not measure the most order could be worth, nor what learned reordering could reach (facts section 6).
- **LH (side measurement, descriptive):** does a scripted lookahead hand player, taking over hand play from Ante 5 while
  the agent keeps its own shop, beat more blinds? It tells whether hand play or the board limits the late game, to
  choose the pass after this one. No training follows from it directly.

Why it moves toward wins: about 60% of games end at Antes 5-6 with full boards, about $68 unspent and losing blinds at
0.65-0.85 of the target (facts sections 1-4). Order is a free gain if it helps; LH says where the next pass should aim.

## 2. Start models, deals, machines (defaults, owner-settled)
- shop04c_s1..s3 finals (`runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip` on the Mac; hashes in
  `rust_port/shop05/start_models.sha256`), greedy, panel deals 100000-100299, the shop06 harness
  (`scripts/rust_shop_panel.py`, `scripts/rust_scripted_shop.py`), the blind recorder on in every arm.
- Control: arm A (the agent's own shop, unchanged). Its rows exist for all three copies (`data/jackdaw_0.2.3/per_seed.csv`
  shop04c_sK own shop; G1 recorder copy for s1). The build re-plays arm A with the recorder only if the identity gate
  needs it (section 4, gate G0).
- Everything runs on the Mac (`~/jru/wt_launch`); the Linux box gets git and file edits only. Size workers from
  `scripts/machine.py` on the Mac. No training. No reward terms.

## 3. The order rule (arm AO), frozen in the pre-registration
**When.** In a `shop` phase of Antes 3-8, when the agent's greedy choice is NextRound (leave the shop), the rule first
moves jokers into the target order, then NextRound is executed. Nothing else in the shop changes; pack openings and
blinds are untouched. Antes 1-2 are left alone (boards are not full yet; facts section 1).

**Target order** (a pure function of the ordered board, unit-tested on hand-written boards and engine-tested where the
engine decides):
1. **Only order-sensitive jokers move.** Each joker gets a class from its key **and its edition**, from a frozen list the
   build thread derives from the engine's scoring code (`jackdaw-core` `scoring.rs:517-576` and the joker effects), not
   from `g1_facts.py`'s wiki lists:
   - *add* (acts before multipliers): main-effect +Mult jokers (incl. Ceremonial Dagger, Supernova, Ride the Bus ...);
     any joker with a **Holographic** edition (+10 Mult lands before the joker);
   - *mult* (multiplies): main-effect xMult jokers; any joker with a **Polychrome** edition (x1.5 after the joker); when
     Baseball Card is held, every other **Uncommon** joker (Baseball's x1.5 applies at their positions; Baseball's own
     slot is not order-sensitive);
   - *copy*: Blueprint, Brainstorm;
   - *neutral*: everything else (economy, chips, per-card and held-in-hand effects, Foil and Negative editions), which
     **stays in its slot**. A joker that is both add and mult (e.g. a Holographic xMult joker) is a mult joker that must
     lead the mult group (its +10 before its x).
   The order-sensitive jokers are permuted among the slots they already occupy; nothing else moves. This keeps the
   change the policy sees to what can change the score. (G1, Antes 3-8 blind-entry boards, 2,700: an edition on 1,427,
   Holographic 716, Polychrome 63, Baseball 54, a copy joker 51, Ceremonial Dagger 9.)
2. Base order among those slots, left to right: add jokers (a Holographic joker that is not also mult anywhere in the add
   group), then mult jokers, **a Polychrome joker first among them (owner)**. Among pure multipliers this order is
   score-neutral (multiplications commute); it is kept because the owner asked for it and costs nothing. Within a group
   the current relative order is kept (stable: the fewest moves).
3. Ceremonial Dagger goes to the rightmost sensitive slot only if that slot is the board's rightmost (then it destroys
   nothing); the rule never feeds it. Cost, stated: a rightmost Dagger adds its +Mult after the multipliers. If Dagger
   cannot be rightmost without moving neutral jokers, it stays in the add group and its right neighbour is a neutral
   joker or nothing where possible.
4. **Copy jokers (owner: "loosen this rule ... to allow it to copy the best joker").** B* = among non-copy jokers with
   `blueprint_compat` (`centers.json`), the highest by a frozen ranking: mult jokers by their current multiplier read
   from `ability`, then add jokers by current mult; ties by the current leftmost. The build thread freezes the per-key
   value read with tests; a joker whose value cannot be read ranks by class only.
   - Blueprint: placed directly left of B* (a copy of a multiplier then acts as a multiplier, at Blueprint's slot).
   - Brainstorm copies the leftmost joker. **Open for the owner (plan approval question 2):** always put B* leftmost, or
     choose between "B* leftmost" and the base order by a simple mult-chain value (base mult 4, each sensitive joker's
     current +Mult / xMult in order, the copy at Brainstorm's slot). Example: two +15 jokers and an x3: base order with
     Brainstorm copying a +15 gives (4+15+15+15) x 3 = 147; x3 leftmost and copied gives (4 x 3 + 15 + 15) x 3 = 126
     (hand arithmetic; the build thread checks it with the engine scorer).
   - Copy chains (Brainstorm copying Blueprint, Blueprint copying Blueprint) are used only after an engine test shows
     they work in jackdaw.
5. Copy jokers never sit rightmost unless the board has no copyable joker.

**How it moves jokers.** Through ordinary engine swap actions (types 15/16), as a scripted controller step:
`RunWrapper.scripted = True` around them (`balatro_wrappers.py:226, 316-323`: not an agent step), at most
n(n-1)/2 swaps per shop exit (10 for 5 jokers, 15 for 6). The panel driver's legality assert (`rust_scripted_shop.py`
`assert mask[a]`) gets an exception for the rule's own swap actions only (checked against the engine's legal set, not
our idle mask). A refused swap is an error, not a step-aside. If the target equals the current order the rule does
nothing. Each firing is logged (board before, target, swaps, game, ante).

**Identity.** The arm has its own entry in `rust_shop_panel.identity()` (rule version and frozen class list, the pattern AF
and AM use), so no cached arm-A game is reused.

## 4. Gates and verdict (owner round 8 Q2 A), frozen before any AO result
- **G0, identity and a recorded control:** with the rule's code in place but switched off, the harness replays arm A
  with the recorder on all 300 deals for all three copies (copies 2 and 3 have no untreated recorder rows, only AF).
  Each copy must match the recorded `shop04c_sK` rows deal for deal (blinds, outcome, steps), and copy 1 must also
  match the G1 recorder folder. These replays are the control rows for the secondary readouts. Failure: fix, no reading.
- **G1, rule correctness:** on every firing the post-rule board order equals the target (asserted live); 0 refused swaps;
  0 dead ends; 0 truncations added by the rule; agent `masked_taken` 0.
- **Exposure gate:** at least 30 games per copy where the rule changed the relative order of order-sensitive jokers at
  least once. Below that on any copy: INADEQUATE EXPOSURE, statistics reported descriptively, no verdict.
- **Primary:** AO minus A, blinds beaten per game, paired by deal; copies-mean difference with a 95% interval (the
  shop06 formula and script, `logs/shop01c_primary.py`). Verdict wording taken from the shop06 pre-registration
  (`rust_port/shop06/preregistration.md` lines 99-104):
  - **HELPS:** exposure gate met on all three copies, all three pairs present, CI above 0, and the review clean (no
    step-cap play, no refused moves, no win from a rule error) -> write up; bring the next step to the owner.
  - **HURTS:** CI below 0 -> drop the rule; write up.
  - **NO MEASURED READING:** CI includes 0 -> stop; write up; report to the owner.
  - The interval is over these 300 deals for these three copies, not future copies. No other rule is tried on the panel
    in this pass, and the rule is not changed after results.
- **Every outcome comes back to the owner** (round 8 Q2): HELPS -> a plan for learned reordering and/or keeping the rule
  in every later arm; NO MEASURED READING -> report, learned reordering only if the owner still wants it for Blueprint;
  HURTS -> drop the rule.
- **Secondary readouts (descriptive):** firings and swaps per game by ante; share of late boards with an xMult left of a
  +Mult before and after; copy jokers' targets before and after; per-ante pass rates; wins (same deals or not); next-blind
  chips/target for the first changed blind.

## 5. LH, late hand play (owner round 8 Q4 B), descriptive
- Arm LH: the network makes every decision except hand-play decisions (play or discard, `selecting_hand`) from Ante 5 on,
  which go to the scripted lookahead (`rust_scripted_shop.HandModel("lookahead")`, draws 8, depth 2, reseeded per game;
  frozen in the pre-registration). It scores on the **honest view**: it may not see the game's own future draws (the
  no-peek rule of `scripts/nopeek_check.py` / the honest menu); the build thread proves which view it uses before the
  timing pilot, so a gain cannot come from peeking. Consumable use and joker sales inside a blind stay with the network. The agent's own shop throughout.
- Gate LH0: the lookahead's own random draws must not touch the game (the same isolation check as shadow valuation);
  Antes 1-4 of every LH game identical to arm A's.
- **Timing gate (owner: "run only if it fits a Mac evening"):** pilot 20 deals on one copy; if the projected wall time for
  3 copies x 300 deals is at most 4 hours with the workers `machine.py` allows, run all three; otherwise report the
  projection and ask the owner (no run).
- Readout: LH minus A paired per copy and copies-mean with a 95% interval, reported as descriptive (no verdict rule
  binds training). Plus: share of close losses (>= 0.80 of target) LH turns into wins; discards used in late blinds.

## 6. Build steps (the build thread)
0. Pick up (campaign protocol step 1): start row, Mac state, `git log`. Blast-radius check (skill `blast-radius`) on:
   the panel loop's legality assert exception, `RunWrapper.scripted` use, the arm table and cache identity, the
   recorder with a rule that changes order (it records boards; check it reads the post-rule order at blind entry).
1. `scripts/joker_order_rule.py`: target order (pure), executor, config + version; tests first (`tdd`): the owner's cases
   (Polychrome first among xMult; Blueprint left of the best; Brainstorm with the best leftmost; both; Dagger rightmost;
   already-ordered board -> no moves; 6 jokers), and the class list against engine data.
2. Arm AO in `rust_scripted_shop.py` / `rust_shop_panel.py`; G0 test on a small deal set first.
3. Arm LH (hybrid hand model) and its LH0 check; the timing pilot.
4. Code review: `review-diff`, then a fresh Sol code review (until AGREE, at most 3 rounds).
5. Pre-registration `notes/decisions/rust_port/shop07/preregistration.md` (sections 3-5 as frozen text, commands,
   outputs), Sol freeze review, sha256 + commit before any AO or LH panel result exists.
6. Runs (a run thread watches them): G0, AO x 3 copies, LH x 3 if the timing gate passes. All on the Mac.
7. Results: verdict per the frozen rule, Sol results review, lab-notebook entry 47, README row, results page, publish
   both URLs, handoff, then a questions thread for the next pass (round 9).

## 7. Cost (Mac)
- Build and tests: agent time, a few hours. AO panels: 3 x 300 deals, about 7 minutes with the recorder (shop06 AF 436 s
  wall), plus about 7 minutes for G0 (the recorded arm-A replay of all three copies). LH: unknown, timed by the pilot (at most 4 hours or it asks).
- Data: about 20 MB raw per recorder row in git (owner round 8 Q5: keep in git; revisit before any push).

## 8. Not in this pass (recorded)
- Learned reordering (round 7 Q6): after AO's result, back to the owner. Its known needs: swap descriptions in the shop
  rows, checkpoint migration with the two gates (old mask: same logits and actions; new mask: measure changed decisions,
  swap probability, ties), shop-only option in both masks, a per-visit cap, duplicate neighbour encodings, the 32-row
  cap (facts section 6).
- In-blind copy switching (owner's Mail-In Rebate example): needs swaps during hand play; later pass.
- Branching sell-and-buy vs keep test (Sol results r1.6): needs clone replay proof and a randomness coupling design.
- Moving recorder data out of git.

## 9. Risks
- The rule changes what the policy sees in the next blind (joker rows in a new order); a drop can come from the policy's
  reaction, not the order. Secondary readout: first changed blind's chips/target.
- Class list errors (a joker in the wrong group): mitigated by deriving it from engine code and testing each class.
- "Best copyable joker" by a fixed ranking can pick a weaker target than a scorer would; accepted for a first, frozen,
  simple rule.
- LH slowness: the timing gate.

## 10. Owner follow-ups asked with the approval request (round 8, same round)
1. **What "loosen this rule when it is on Brainstorm or Blueprint" covers.** Reading (i): copy jokers' placement
   overrides the +Mult-before-xMult order so they copy the best joker. Reading (ii): a Polychrome edition **on**
   Blueprint or Brainstorm does not pull it to the front of the multipliers; its copy target decides. Section 3 rule 4
   does both. Recommendation: confirm both.
2. **Brainstorm layout.** A. Always move the best copyable joker leftmost. B. Choose between that and the base order
   by the higher simple mult-chain value (section 3 rule 4 example: 147 vs 126). Recommendation: B.
