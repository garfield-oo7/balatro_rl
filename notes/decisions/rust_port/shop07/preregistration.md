# shop07 on jackdaw 0.2.3: pre-registration (joker-order rule AO; recorded control G0; lookahead hand play LH)

Written 11 Nov 2026 by the shop07 build thread (mcp:f0d3f959). Plan: `notes/decisions/shop07_plan.md`, owner-approved at
40ffae1 ("yes approved proceed with the build"; follow-ups at the recommendations: Q1 both readings, Q2 B, Q3 score
first), plan file sha256 43df7d57...eb9df9. Facts `notes/decisions/shop07_facts.md`. Plan reviews
`notes/decisions/advisor/rust_port/shop07_plan_sol_r{1,2,3}.md`. Status: **draft for the Sol freeze review. No panel
game (deals 100000-100299) and no LH pilot game (deals 900000-900019) has been played by any shop07 arm.**

No training, no reward terms. Everything runs on the Mac. The rule is never changed after results: a correction makes
the run INVALID, then a written amendment, a Sol review and a new cache identity.

## Question and hypothesis (plan section 1, unchanged)
- **AO (primary):** does putting the agent's jokers in a better order when it leaves a shop (Antes 3-8) let the shop04c
  finals beat more blinds on the 300 panel deals? Hypothesis: yes, by a small amount. The result measures this rule
  plus the policy's reaction to the new order, not the most order could be worth, nor learned reordering.
- **LH (descriptive):** what happens when a fixed scripted lookahead plays the hands from Ante 5 on while the agent
  keeps its own shop? It measures this lookahead plus the network's reaction. No training follows from it directly.

## Verbatim from the plan (sections 3-5, lines 30-154 of `notes/decisions/shop07_plan.md` at 40ffae1)

### 3. The order rule (arm AO), frozen in the pre-registration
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

### 4. Gates and verdict (owner round 8 Q2 A), frozen before any AO result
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

### 5. LH, late hand play (owner round 8 Q4 B), descriptive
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


## Clarifications of the implementation (version 1; tested; none changes the plan's rule or verdict)

Code: `scripts/joker_order_rule.py` (AO, VERSION 1), `scripts/lookahead_hand_rule.py` (LH, VERSION 1), arms "AO" and
"LH" in `scripts/rust_scripted_shop.py` (`ARMS`, `play_seed`), streams and identity in `scripts/rust_shop_panel.py`,
gates and readouts `scripts/shop07_check.py`. Tests `tests/test_shop07_ao.py`, `tests/test_shop07_lh.py`.

**AO, when and how.**
1. A firing happens at a decision in phase `shop` with `round_resets.ante` in 3..8 where the network's greedy choice
   (from the ordinary `predict`) is NextRound. Exactly one firing per shop exit. NextRound in a pack opening does not
   exist (pack openings end with SkipPack or a pick), so packs are untouched.
2. Moves use SwapJokersLeft (type 15) only: for target positions from the left, the joker that belongs there moves
   left one slot at a time. The number of swaps equals key M (Kendall distance). Before each swap: the table is re-read,
   the entry is found by type and entity index, the moving joker's sort_id is checked after the step, the entry must be
   in the base env's mask (`RunWrapper.env.action_masks()`; the wrapper's idle masking hides it from the agent only).
   **The guard against an illegal swap is the engine itself**: our env runs `on_refusal="raise"`, so a refused swap
   raises and the run stops (INVALID). Pinned boards are no-ops before any swap.
3. Step caps: the only cap in the evaluation stack is `BalatroEnvironment._max_steps` (600; `CompatGymEnv` passes it on;
   no wrapper keeps another; `max_agent_steps` is None in evaluation; jackdaw's free-move cap is off). Each rule swap
   raises it by one before the swap; `play_seed` restores it after every game, also after an exception. So the agent
   is truncated at the same agent step as in arm A. `RunWrapper.scripted` is True during the swaps (restored in
   `finally`): no agent step, no step reward. Per game the row logs `engine_steps` (= `steps`), `agent_steps` and
   `rule_swaps`; `engine_steps = agent_steps + rule_swaps` is a validity check.
4. NextRound is re-resolved from the final table (exactly one NextRound entry, legal under the agent mask) and
   executed without another policy call; it is logged as the agent's own exit (events.csv rule ""). Rule swaps are not
   events.csv rows; they are in `ao_firings.csv` (one row per firing: seed, step, visit, ante, n_jokers, reason, swaps,
   changed, unreadable, S before/after (exact fractions), number of orderings at the maximal S, board and sort ids
   before/after, copy targets before/after). The recorder's entry board of the next blind shows the new order.
5. Live assertions (any failure raises, the run stops, INVALID): the board after a firing is the target order by
   sort_id; a no-op firing leaves the board unchanged; no swap ends the episode; each swap moved the intended joker.
6. "Changed" (exposure): the board's sort_id sequence after the firing differs from before.
7. Cache identity of AO: `jor.config()` (version, antes, max jokers, no-op reasons, keys, constants, owner answers,
   the cap rule, the sha256 of the value table's (key, class, reader name) rows).

**AO, the score surrogate S.** As plan section 3, with these engine facts (read-only classification of all 150 engine
jokers, `notes/decisions/rust_port/shop07/build/joker_main_table.md`, file:line per key):
- The engine never reads `blueprint_compat`: Blueprint copies whatever the right neighbour's main step returns,
  Brainstorm the leftmost's; no main-step path checks the copy depth. No +Mult or xMult joker has `blueprint_compat`
  false (test), so the plan's "only when the resolved target is blueprint_compat" and the engine agree on every board
  S scores; S implements the engine's form (a copy of a joker with no main effect copies nothing).
- A copier never copies itself (Brainstorm leftmost), a Blueprint rightmost copies nothing, a chain that revisits a
  copier copies nothing (the engine's depth guard), and a copier's own edition applies at its own slot.
- Value table (`VALUES`, 23 +Mult and 28 xMult keys; every other key is neutral in S): the stored value at shop exit
  (`ability.mult`, `t_mult`, `x_mult`, `extra`, `extra.mult`, `extra.Xmult`, `caino_xmult` per key), with these choices:
  Misprint = (min + max) / 2 of its roll; Abstract = extra x jokers on the board; Supernova = the most-played hand
  type's `played` + 1; Fortune Teller = Tarots used (`consumeable_usage.totals.tarot`); Erosion = extra x max(0,
  starting deck size - playing cards); Bootstraps = extra.mult x floor(dollars at shop exit / extra.dollars); Steel
  Joker = 1 + extra x Steel cards; Green Joker, Ride the Bus and Spare Trousers = stored mult + their per-hand growth
  (the engine grows them in the scored hand before their main effect); Obelisk, Vampire, Lucky Cat = stored value.
  Conditional jokers are valued as if they trigger. A reader that fails uses the class default (+4 / x3/2), counted
  per firing (`unreadable`) and reported. Numbers are exact (`Fraction` of the decimal text).
- Engine certification (official 0.2.3 wheel, `preview_play`): for every ordering of six hand-built boards (copies,
  Holographic, Polychrome, board-dependent Swashbuckler / Stencil / Abstract), the engine's final mult on a one-card
  High Card equals S started at that hand's mult; for 40 of the 51 valued keys, on crafted hands where the key
  changes the mult, S equals the engine's mult for the key alone, with a Blueprint on its left, and leftmost with a
  Brainstorm (Misprint's own roll exempt from value equality). The other 11 (Blackboard, Caino, Card Sharp, Driver's
  License, Erosion, Fortune Teller, Loyalty Card, Obelisk, Steel Joker, Swashbuckler alone, Throwback) need setups the
  crafted hands lack; their readers come from the source table (Swashbuckler is certified in the board sets).

**LH, implementation of plan section 5.**
1. Routing: at `selecting_hand` with `round_resets.ante >= 5`, after the network's `predict`; a PlayHand (0) or
   Discard (1) choice is **always** replaced by the lookahead's (no fallback to the network's choice; Sol code r1.1).
   The replacement must be legal under the agent's mask (Cerulean Bell included): asserted, else the run stops. The
   LH log has one row per replaced decision (`lh_decisions.csv`, with face-down count and preview seeds used).
2. The lookahead is `rust_baselines.Lookahead`'s own search code (draws 8, depth 2; `options`, `value`,
   `greedy_playout`; `Lookahead(..., scorer=honest_best_play)`, a parameter whose default leaves every other caller
   unchanged) with `ScriptedPlayer.hand_action`'s rules (play when the best play clears or no discard is left, else the
   best option, ties to play; `ScriptedPlayer.pick_discard`), every scoring call `rust_score.Scorer(..., view="honest")`.
3. **The lookahead's input is its own copy of the decision snapshot (`player_view`)**: every face-down hand card is
   replaced by `placeholder(card)`, and the deck is sorted by `canonical_key` = (rank id, suit, enhancement center,
   seal, edition JSON, the card's whole dict without its sort id as sorted JSON), a total order on visible attributes.
   The draws come from the canonical deck; each Scorer builds its board from the copy (`DecisionLive`-style node
   dicts; in independent mode rust_score always takes the dict route, so the live game is used only for `clone()` +
   `replace_state(copy)`).
4. **Unknown cards, the frozen representation:** `PLACEHOLDER`, one fixed card built from constants (a base 2 of
   Spades: no enhancement, edition or seal; inert ability values; plain costs; no stickers; face up). A face-down
   card's copy keeps only its sort id and its forced-selection flag (Cerulean Bell raises the forced card visibly);
   a card dict with any field the template does not know raises (it could carry hidden information). The hand keeps
   its live size and indices, so every legal table entry is open to the search, plays and discards may include a
   face-down card, and a choice is a live table index directly. Tested: the executed action through `play_seed` (all
   cards face down; a face-down forced card) and the lookahead's choice (two face-down cards) are unchanged when the
   hidden identities change.
5. **Previews**: `rust_score.rng_context("independent", deal x 10^12 + k x 10^7)` around each decision (k = the game's
   count of lookahead calls, from 0); every board's RNG is built from its seed string alone; a decision that takes
   10^7 seeds or more raises (the run stops), so seed ranges never overlap. The hypothetical draws use
   `np.random.default_rng([deal, k])`. The previous RNG mode and counter object are restored afterwards, also after an
   exception (the network's menus keep copy mode).
6. Isolation, asserted live at every call: the live state hash, the env's table generator, the global numpy / Python
   / torch generators and the RunWrapper counters are unchanged (`rust_scripted_shop.isolation_state`).
7. Cache identity of LH: `lhr.config()` (version, from-ante, draws, depth, view, RNG and seeding rule, canonical deck,
   the placeholder card, routing).
8. Plan wording kept by this reading: "the lookahead replaces it with its own PlayHand or Discard" (every routed
   decision); "unknown cards are treated as unknown, through a deterministic unknown-card representation" (the fixed
   placeholder: the search plays it as a known 2 of Spades, a limitation of this lookahead stated here).

## Acceptance before any panel game (plan steps 1-3; done before the freeze)

All on the Mac in a scratch clone of `~/jru/wt_launch` plus a bundle of this branch (`~/jru/shop07_work/dev`),
interpreter `~/jru/venvs/py-rust023` (official 0.2.3 wheel, sha256 cded1ff5...), models through a `runs/` symlink.
- **Blast radius (advisor items 1-3):** a test-only null firing (swap joker 0 right, then back left, at every AO exit)
  plays shop04c_s1's games on deals 797011-797016 exactly as arm A: same (action, state hash) at every agent step, same
  rows, events and recorder rows; engine steps = A + 2 per firing; under `max_steps` 80 both truncate at the same
  agent step after a firing. Arm A rows carry no new field.
- **G0 pre-check (plan step 2):** shop04c_s1 arm A on 20 non-panel deals 797300-797319 with the pre-shop07 code (9edf123)
  and with this code: all 9 recorded CSV files byte-identical (`shop07_check.py same`).
- **AO smoke** (shop04c_s1, the same 20 non-panel deals): 188 firings, 13 changed the board (8 games), 35 swaps, 6
  Baseball no-ops, 0 unreadable values, masked_taken 0, 0 dead ends, 0 truncations; about 2.2 CPU-s per game.
- **Tests:** at 9190abb (Mac, scratch clone `~/jru/shop07_work/dev`): `test_shop07_ao.py` + `test_shop07_lh.py` 119 passed, 11
  skipped (the 11 VALUES keys no crafted hand triggers), exit 0 (`tests_r3.out`). Affected suites at 92cafce-equivalent
  files: `test_shop06_check.py`, `test_shop06_af.py`, `test_shop06_recorder.py`, `test_rs_shop_panel.py`,
  `test_panel_compare.py`, `test_shop05_panel_arms.py`, `test_shop05_search_rule.py`, `test_spectral_layer.py`,
  `test_shop_offers.py`, `test_rs_lookahead.py`: 143 passed, 1 failed, 4 skipped; the failure
  (`test_af_resume_returns_every_stream_and_counter_unchanged`: an AF job no longer returned the new AO/LH stream keys)
  was fixed (`run_job` returns every stream key) and passed with `test_rs_lookahead.py` (124 passed together with the
  shop07 files). Final: all of these suites again in a clean clone at the freeze candidate (result in the freeze row).
- **Code review:** review-diff r1 (`notes/decisions/rust_port/shop07/build/review_diff_r1.md`; fixes in 92cafce). Fresh
  GPT-6.1-Sol council: r1 OBJECT (LH fallback to the network's choice; job counts instead of the exact copy set),
  both fixed in 9190abb; r2 AGREE with no open objection (`notes/decisions/advisor/rust_port/shop07_code_sol_r{1,2}.md`).
  r2's optional test strengthening (a forced LH-differs case) not taken: the driver assigns the LH index directly
  and the shadow test pins the substitution.

## The runs (plan step 6; the run thread "shop07 runs"; Mac)

- **Checkout and interpreter:** `~/jru/wt_launch` set to the frozen commit by a bundle fetch (clean); PY =
  `~/jru/venvs/py-rust023/bin/python`. Models `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}/final.zip`, sha256
  checked against `notes/decisions/rust_port/shop05/start_models.sha256` (4ef81db9..., a7967a0a..., 1da68d9e...) before
  each pass. W = workers from `scripts/machine.py` at launch (9 on 11 Nov); `--worker-threads 1 --chunks 4`.
- **LH timing pilot first** (after the freeze, before any panel game; timing only, never rows):
  `$PY scripts/rust_shop_panel.py --agents shop04c_s1 --arms LH --seeds 20 --seed-offset 900000 --workers W
  --worker-threads 1 --chunks W --fresh --out runs/shop07_panels/lh_pilot_<stamp>`, timed from launch to exit
  (`/usr/bin/time -p`, real). Projection = 45 x T. At most 4 h (T <= 320 s): LH runs with the same W; otherwise the
  projection goes to the owner and LH does not run.
1. **G0 play:** `$PY scripts/rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3 --arms A --workers W
   --worker-threads 1 --chunks 4 --out runs/shop07_panels/g0_<stamp> --fresh`.
2. **G0 gate:** `$PY scripts/shop07_check.py g0 --results runs/shop07_panels/g0_<stamp>/results.json`. It gates on
   exactly the plan's comparisons (Sol freeze r1.1): for every copy, the recorded `runs.csv` rows (`shop04c_s1+ownshopG1`,
   `shop04c_s2+ownshop`, `shop04c_s3+ownshop`) match deal for deal on blinds, outcome (ante, won, dead_end), steps and
   wins; for copy 1, the six G1 files are byte-identical (they hold no timing column, so this is every non-timing
   column). Copies 2-3's full `runs.csv`, `events.csv`, `hand_events.csv` and `visits.csv` are compared too, printed as
   `DIAG (not gating)` lines, reported in the entry and never used to pass or fail G0. A gating difference (exit 1):
   INVALID RUN, the pass stops, nothing is recorded, the owner is told.
3. **G0 record:** the pass-1 command without `--fresh`, plus `--record --ownshop-name +ownshopG0` (plays nothing; the
   blinds-level arm-A check against per_seed.csv runs again) -> `shop_baseline/shop04c_sK+ownshopG0`.
4. **AO play:** `$PY scripts/rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3 --arms AO --workers W
   --worker-threads 1 --chunks 4 --out runs/shop07_panels/ao_<stamp> --fresh`.
5. **AO validity, then exposure:** `$PY scripts/shop07_check.py validity --arm AO --results runs/shop07_panels/ao_<stamp>/results.json`
   (fail: INVALID RUN, stop); `$PY scripts/shop07_check.py exposure --results ...` (any copy below 30: INADEQUATE
   EXPOSURE, statistics descriptive).
6. **AO record:** the pass-4 command without `--fresh`, plus `--record --entry "entry 47"` -> rows
   `shop04c_sK+shopAO` in `data/jackdaw_0.2.3/` and folders `shop_baseline/shop04c_sK+shopAO` (with ao_firings.csv).
7. **LH** (only if the timing gate passed): play, validity, record as passes 4-6 with `--arms LH`, `--chunks 30` (90 chunks of 10
   games, so the load spreads over the W workers as in the pilot; G0 and AO keep `--chunks 4`) and
   `runs/shop07_panels/lh_<stamp>` (folders `+shopLH` with lh_decisions.csv); its validity command is
   `$PY scripts/shop07_check.py validity --arm LH --results runs/shop07_panels/lh_<stamp>/results.json --control
   runs/shop07_panels/g0_<stamp>/results.json` (also checks every deal's Ante 1-4 blind rows against G0). Every
   shop07_check command first requires exactly one job of the intended arm for each of shop04c_s1-s3 (treatment and
   control); a missing, duplicate, unknown or other-arm job is an INVALID RUN.
- **Heartbeat and wake:** a completion wake on each pass's exit (run thread); `--out` resumes per game after a crash; a
  resume is an amendment row (no substance change). A crash capture or a refused swap stops the pass (INVALID if it
  is a rule failure).

## Verdict tools (frozen with this file)

- Order (plan section 4): G0 -> AO validity and completeness -> exposure -> primary. A later step is read only if every
  earlier one passed.
- Primary: `$PY logs/shop01c_primary.py --arm shop04c --suffix +shopAO --base shop04c --data data/jackdaw_0.2.3/per_seed.csv`
  (per deal the mean of the three copies' AO minus A differences; mean +/- 1.96 sd / sqrt(300); HELPS / HURTS / NO
  MEASURED READING as plan section 4 step 4). The base rows `shop04c_sK` are the recorded arm A rows, which G0
  reproduces deal for deal (G0 is the control; the gate makes the two the same numbers).
- Review before acting on a HELPS (plan: "review clean"): truncations, dead ends, masked_taken, unreadable values,
  no-op counts, and any gain through an engine loophole does not count.
- Readouts (descriptive): `$PY scripts/shop07_check.py readout-ao --results <AO results> --control <G0 results>`;
  `$PY scripts/shop07_check.py readout-lh --results <LH results> --control <G0 results>`.

## Budget (measured)
- AO: about 2.2 CPU-s per game (smoke); 900 games at 9 workers about 4-6 min wall. G0: about 3.9 CPU-s per game
  (shop06), about 7 min. LH: set by the timing gate (at most 4 h).

## Not in this experiment
Learned reordering, in-blind copy switching, the branching sell-and-buy test, moving recorder data out of git (plan
section 8), any other rule on the panel, any training.
