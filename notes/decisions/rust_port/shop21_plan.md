# shop21 plan: a score-checked one-joker replacement at shop exit (fixed shop13c finals, obs v2, no training)

Round 22 (`notes/decisions/owner_questions.md:849-863`, decided by recommendation). Source of the proposal: Sol's
next-pass view (`rust_port/advisor/shop20_eval_sol_r1.md:45-55`). Motivating facts: `rust_port/shop20/board_facts.md`.
Draft by the design sub-agent, 16 Nov 2026; amended after Sol plan r1 and r2 (sections 12, 12b); Sol r3 AGREE; FROZEN 16 Nov 2026 (sha256 in the campaign log row `freeze`). Design measurements: section 9 (scratch under
`~/jru/shop21_work/design/`). Never a reward term: nothing is trained.

## 1. Question and why it matters for the win rate
**Question.** At the agent's own shop exit in Antes 4-6, does replacing one held joker with one joker on offer, chosen
only when a whole-board score estimate says the new board is clearly stronger, raise mean blinds beaten for the fixed
shop13c finals under the reference hand player LH2AOa4?

**Why this one.** shop20 bounded nothing about hand play, but its facts point at the board: dying boards are full
(95-98% hold 5 jokers) and hold money (median $63 at Ante 5 Small), yet score less (median board Mult surrogate 38.0
against 47.5 for deep games) (`board_facts.md:65-79`). About two thirds of the score gap survives within a deal, while
most of the money gap does not (`board_facts.md:257-275`). Deep boards hold more chips jokers and money-scaling jokers
(Bull, Bootstraps, Stuntman), not only xMult (`board_facts.md:147-150, 241-242`), so AO's main-stage Mult surrogate
alone (`joker_order_rule.py:1-35`) is the wrong objective for a replacement. A full board with idle cash can only
improve by a sale and a purchase. The mechanism tests whether that cash, spent on a board a score check prefers,
moves blinds.

**How it differs from what was tried.**
- *Shop C's swap* (`rust_scripted_shop.py:875-898`, margin 0.3 of the Boss target) played the whole shop. It sold
  only its weakest joker (min `Valuation.remove`), scored at the current money, and kept a reserve. RAO keeps the
  agent's own shop and adds one decision at its exit. It scores every (sellable joker x joker offer) pair on the board
  as it would be after the trade, at the cash after the trade, from an order-free hand pool.
- *OH / FSAO / OSAO* (`owner_habits_rule.py`) bought listed xMult keys whatever their net effect. The agent sold
  67% of those purchases before the game ended (30% within one blind), against 23% of its own xMult buys
  (`shop17/facts/diagnosis.md:113-120, 305-318`). RAO buys nothing by category; resale is measured (section 4).

**No forecast.** No causal effect size follows from the board associations (Sol, `shop20_eval_sol_r1.md:49`). The
plan sizes Stage B for a minimum effect of interest (+0.15), not for a predicted one.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4 (full pins in
  `shop20/results/out/pins.txt`), re-pinned at launch.
- **Stage A arms (the network plays hands and shops; AO orders the jokers at exit):** `AO` (frozen, as in shop07-19) and `RAO` (AO plus the
  replacement rule R, section 3; R fires first at the exit, then AO reorders the resulting board, then NextRound).
- **Stage B arms:** `LH2AOa4` (frozen as shop20 ran it, `rust_scripted_shop.py:103`) and `LH2RAOa4` (identical plus R).
  One change: R.
- **Order:** spec frozen (this plan + Sol plan review) -> build and minimum tests -> Stage A (diagnostic, no verdict)
  -> stop rules read -> Stage B sized from Stage A -> Stage B verdict.

## 3. The replacement rule R (to FREEZE)
**When.** In a `shop` phase with `round_resets.ante` in {4, 5, 6}, read as `jor.in_scope` reads it
(`joker_order_rule.py:330-331`): the shop after the Ante 3 Boss is in, the shop after the Ante 6 Boss is out. At the
agent's greedy NextRound, before AO; at most one firing per exit, so at most one pair per visit. Pack openings,
blinds and the agent's other shop choices are untouched.

**Opportunity.** Joker slots full (`len(jokers) >= joker_slots`) and at least one joker offer in `shop_jokers`
(center `j_*`). A free slot is logged as `free_slot` and nothing is done (buying into a free slot is not this
mechanism). Any face-down joker (gate J, `public_view.gate_j`): `hidden`, nothing is done (fail closed; Sol r1 MF1).

**Candidate pairs (i, c).** Every held joker i whose SellJoker is legal in the base mask and whose key class may be
sold (S or D, below), crossed with every joker offer c that is not Negative (a Negative offer needs no sale) and whose key class may be
bought (S, C, G, N or K). Affordable: `spendable_dollars + sell_value(i) >= cost(c)` (`rust_shop_state.spendable_dollars`; Credit
Card's bankrupt_at counts). **Cash after** `a = dollars + sell_value(i) - cost(c)`; the pair needs `a >= 25`. $25 is
shop C's late-ante reserve (`rust_scripted_shop.py:209-213`) and keeps the ordinary $5 interest bracket (with Seed
Money / Money Tree the interest cap is higher, so $25 is then not the full cap; kept fixed anyway). In the design sample,
money at the scoped exits ran $19-137 (median $59), and 8 of 358 pairs fell below $25; none of those 8 passed the
other two tests anyway (section 9).

**Known ineligibility (Sol r1 MF2; logged by reason, never counted as a failure).** Checked in this order, before any
pre-flight or scoring: class (`class`), a held Negative i (`neg_capacity`: its sale removes the slot it occupied, so a
full board gets no room, `cards.rs:198`, `shop.rs:236-249`), unaffordable (`unaffordable`), `a < 25` (`reserve`),
Stone preview suppression (`stone`: the player owns a Stone card, `public_view.owns_stone`, and the current board or
the replacement board holds a `public_view.STONE_SUPPRESS` joker, Vampire or Midas Mask. A held Vampire or Midas Mask with a
Stone owned makes the whole firing `stone`; a Vampire offer with a Stone owned makes that pair `stone`).

**Key classes (every one of the engine's 150 joker keys exactly once, inline here and pinned by a test against
`rust_shop_state._centers()`; draft `~/jru/shop21_work/design/classes.py`, before the K split). Default: a key is sold only if it is in
S or D.** The estimator scores one hand at the start of a fresh round. A joker whose value it cannot see would
look free to sell, so only classes whose value the board does see may be sold.
- **S, score-visible and static: sold and bought (60).** j_joker j_greedy_joker j_lusty_joker j_wrathful_joker
  j_gluttenous_joker j_jolly j_zany j_mad j_crazy j_droll j_sly j_wily j_clever j_devious j_crafty j_half j_stencil
  j_misprint j_raised_fist j_fibonacci j_scary_face j_abstract j_even_steven j_odd_todd j_scholar j_blackboard
  j_bloodstone j_arrowhead j_onyx_agate j_smiley j_walkie_talkie j_sock_and_buskin j_hack j_photograph j_baron
  j_shoot_the_moon j_triboulet j_mime j_duo j_trio j_family j_order j_tribe j_seeing_double j_flower_pot
  j_cavendish j_idol j_ancient j_stuntman j_baseball j_swashbuckler j_drivers_license
  j_steel_joker j_stone j_erosion j_blue_joker j_splash j_juggler j_hanging_chad j_pareidolia.
- **K, copiers: bought, never sold (2).** j_blueprint j_brainstorm. Their sale forwards the SellingSelf context to the
  joker they copy (`joker/mod.rs:299-321`), so a copied Diet Cola queues a Double Tag and a copied Luchador disables
  the boss (`joker/batch_e.rs:105-129`, no copier guard). Never selling them is the conservative exclusion (Sol r1
  MF2). Held copiers are scored as copying whatever AO's order puts next to them on each board.
- **C, cash-scaled: bought, never sold (2).** j_bull j_bootstraps. They are valued at the cash after the trade, but
  their worth grows with future cash the board cannot see, and deep boards hold them (`board_facts.md:147-150`).
- **G, growing: bought, never sold (23).** j_ride_the_bus j_green_joker j_trousers j_runner j_square j_wee j_hiker
  j_constellation j_vampire j_hologram j_obelisk j_lucky_cat j_campfire j_throwback j_glass j_hit_the_road j_caino
  j_yorick j_flash j_red_card j_castle j_fortune_teller j_supernova. Valued at their current value; buying one
  undervalues it, which is the safe side. This is the board-facts SCALING list (`shop20_board_facts.py:67-70`,
  unfrozen there) minus j_abstract, j_erosion and j_steel_joker (static given the board and deck, so in S),
  j_madness and j_ceremonial (in U).
- **N, combo enablers structural_combos does not model: bought, never sold (3).** j_four_fingers j_shortcut
  j_smeared.
- **D, overvalued at a round start: sold, never bought (7).** j_popcorn j_ice_cream j_gros_michel j_turtle_bean
  j_selzer j_ramen (decaying) and j_banner (+chips per discard left, read at full discards).
- **E, money rather than score: never sold, never bought (22).** j_golden j_credit_card j_delayed_grat j_egg
  j_business j_faceless j_todo_list j_cloud_9 j_rocket j_gift j_reserved_parking j_mail j_to_the_moon j_satellite
  j_matador j_trading j_ticket j_rough_gem j_vagabond j_diet_cola j_chaos j_astronomer. This is the board-facts ECON
  list (`shop20_board_facts.py:63-65`) without j_bootstraps.
- **R, round position or hands and discards: never sold, never bought (9).** j_acrobat j_dusk
  (`rust_score.HANDS_LEFT_JOKERS`, `rust_score.py:82`), j_loyalty_card j_card_sharp j_mystic_summit j_burglar
  j_drunkard j_merry_andy j_troubadour. In the design sample Loyalty Card read -0.43 to -0.50 and Mystic Summit
  -0.39 to -0.47 as buys, artefacts of the fresh-round board.
- **U, utility, makers and side effects: never sold, never bought (22).** j_mr_bones j_luchador j_invisible j_burnt
  j_ring_master j_chicot j_perkeo j_oops j_space j_midas_mask j_sixth_sense j_seance j_superposition j_dna j_marble
  j_certificate j_riff_raff j_cartomancer j_hallucination j_8_ball j_ceremonial j_madness. Ceremonial Dagger and
  Madness destroy other jokers.
- Also never sold: eternal jokers (none at White Stake; checked anyway).
- A joker R bought earlier is an ordinary held joker. R may sell it at a later visit if its class allows; such a
  sale is logged `sold_by = R` and does not count as the agent undoing R.
- **Sale/buy audit (done before the freeze: Sol r1 Checked 4; reproduced by the coordinator against the pinned engine
  `cb107f4d`, `native/fetch_jackdaw.sh:10`; E = `~/jru/native_obs/jackdaw-src/crates/jackdaw-core/src/`).** A grep
  for `SellingSelf|SellingCard` over all of E finds only the enum (`E/joker/mod.rs:37-38`), the sale itself
  (`E/shop.rs:325,330`) and four joker branches (`E/joker/batch_e.rs:109,117,129,170`). Every sale
  sends SellingSelf to the sold joker and SellingCard to every other held joker (`E/shop.rs:323-330`). The four
  branches: Luchador, Diet Cola, Invisible Joker (self-sale; classes U/E, never sold) and Campfire
  (+extra XMult for each other card sold, `E/joker/batch_e.rs:166-172`; held Campfire is captured by scoring the
  post-trade board, below). Copier forwarding: class K. Passive membership changes (Juggler, Stuntman, Turtle Bean,
  Negative editions, `E/cards.rs:95-145,172-210`) are captured by the post-trade board. Buying runs the bought
  joker's passive add; the buying contexts themselves have no joker effect (`E/shop.rs:266-293`, `E/cards.rs:80-148`).
  No class changes after the freeze. The classes are otherwise this plan's judgment from the game rules, not measured.

**Estimator (deterministic per deal and visit, no peeking).**
- The pool is the snapshot's deck + hand + discard (at a shop the hand and discard are empty), debuffs cleared, face
  up, as in `Valuation.__init__` (`rust_scripted_shop.py:251-256`), then **every card scrubbed with LH v2's
  `lookahead_hand_rule.scrub`** (times_played 0, original-base metadata from the current suit, a Stone's hidden base
  replaced by `STONE_BASE`; `lookahead_hand_rule.py:238-250`) and **sorted by `public_view.public_key`**
  (`public_view.py:116-125`; Sol r1 MF1: the old `canonical_key` serialised private fields). After the sort the pool's
  sort_ids are reassigned: the sorted list of the pool's own sort_ids, in pool order. Fields the scrub leaves (costs,
  `base.original_value`, other ability fields) are not in the public key and are not shown to reach a score; the claim
  is invariance of sampled public hands, scores and choice (test 2), not byte-identical card dicts (Sol r2 SF2). The
  live deck order is never read.
- Candidate plays per sampled hand: `public_view.structural_combos_v2` (Stones rankless and suitless), called on the
  sampled scrubbed dicts adapted with `rust_view.adapt` (`rust_view.py:119-136`) in the same hand order; the original
  pool indices go to `ShopBoard.best` as `idx` and the returned hand-relative tuples unchanged as `combos`, as shop C
  does (`rust_scripted_shop.py:315-320,334-345`).
- **Pad template (Sol r2 SF1).** `ShopBoard` builds its deck pads from `pad_card(cards[0])` (`rust_score.py:949-961,
  1006`). R keeps the full public-key-ordered pool as `cards` and sets its own instance's `_pad` from a fixed inert
  template: `pad_card` of the first non-Stone card of the sorted pool (no non-Stone card: `current_fail`). Test 3
  checks the actual requirement: pads have center `c_base`, no edition, seal or scoring bonus, and add zero to the
  Stone, Steel and enhanced-card tallies (`E/cards.rs:297-303,329-332`).
- **Base invariants.** Before scoring, each base (current snapshot, post-trade dict) is asserted to be a normal shop
  state: empty hand, discard and play areas and an empty `sim.pending_deck_bottom` (`ShopBoard` copies `sim`,
  `rust_score.py:1016`; Sol r2 Checked 2). A violation is a counted failure (`current_fail` / `scorer_fail`).
- **32 samples** (N_HANDS, `rust_scripted_shop.py:187`): `np.random.default_rng(deal x 100 + visit)`, with `visit` the
  controller's visit index (OH's seed, `owner_habits_rule.py:508-520`). Each sample takes the first `hand size` cards of
  a permutation, `max_size = min(pool, hand_size + 6)` as in Valuation.
- Board RNG `NOPEEK{seed_base + k}` with `seed_base = ((deal x 100 + visit) mod 10^6) x 1000`, built from the seed
  string alone (`rust_score.fresh_rng`). The live RNG is never read, and the global generators are asserted unchanged
  (`rss.isolation_state`).
- **Board score** per sample: the highest `preview_play` total over the sampled hand's combos on a
  `rust_score.ShopBoard`. That board is the neutral Small Blind at the start of a round with full hands and discards
  (`rust_score.py:973-1031`). It is the whole engine score: chips and Mult, per-card, held-in-hand, xMult, editions
  and copiers.
- **Boards come from engine states, never from passive arithmetic (Sol r1 MF2, MF3).**
  - *Current board:* the live snapshot as it is: its jokers, `game.hand_size`, `game.probabilities_normal`, dollars.
  - *Replacement board (= the pre-flight, run for every eligible pair before scoring):* on a throwaway `Game` from the
    snapshot dict (`rust_score.game_from_dict`, back to a dict with `rust_score.game_to_dict`, `rust_score.py:1107-1127`;
    the post-trade dict is the `ShopBoard` base for that board), step SellCard(i), re-find c by sort_id, step BuyCard(c). Both must be
    accepted and the result must hold c's sort_id and not i's, with dollars exactly `a`; else `preflight_fail` (a
    failure, counted). The post-trade snapshot gives the board's jokers (with every sale-triggered change, e.g.
    Campfire's XMult), hand size, odds and dollars. The throwaway's RNG and deck are never used for scoring: the pool
    is the current snapshot's scrubbed pool and the board RNG is the fresh `NOPEEK` seed. Isolation is asserted
    around every pre-flight.
  - No `rust_shop_state.size_of` or `passives` call in R, so no silent fallback can reach a score.
  - *Order:* each board is put in AO's target order computed from that board's own snapshot (`joker_order_rule.target`;
    a board AO leaves alone per `noop_reason`, e.g. pinned, Dagger, Baseball, more than 6 jokers, keeps its own order),
    because AO runs right after R.
  - *Failures (Sol r2 MF2; disjoint counters, all counted):* the current board is attempted once per firing that
    reaches scoring, before any pair; any exception, non-finite score or non-finite statistic there is `current_fail`
    and the firing stops (no pair attempted, none counted). Each eligible pair is then attempted: a failed pre-flight is
    `preflight_fail`; after a good pre-flight, any exception, non-finite score or non-finite statistic while scoring the
    replacement is `scorer_fail`.
- **Cash term.** Each board is scored at its own dollars (current dollars; `a` for the replacement, from the post-trade
  snapshot). Bull and Bootstraps therefore see the money after the trade. Measured with the cash edit: one Bull sample
  went 2,590 -> 6,290 -> 17,390 and one Bootstraps sample 2,590 -> 3,990 -> 8,190 at $0 / $50 / $200 (section 9; not
  independently regenerated, test 3 re-checks). No other dollar value is added: no exchange rate, no projected income.

**Decision.** Per pair, `old_k`, `new_k` for k = 1..32 on the same samples and seeds; `d_k = new_k - old_k`.
A pair **passes** when all three hold:
1. relative gain `r = mean(new) / mean(old) - 1 >= 0.15`;
2. paired lower bound `mean(d) - 2.33 x sd(d) / sqrt(32) > 0`, sd the sample sd (ddof 1). A fixed sampling guard and
   a conservative decision heuristic (normal approximation; not family-wide 99% protection across the pairs);
3. `a >= 25` (already required for eligibility).

A finite `mean(old) <= 0` (and nothing else): the pair does not pass (`degenerate`, logged, not a failure).
Non-finite values are failures (above), never `degenerate`.

Among passing pairs, the highest `mean(new)` is executed. Ties go to the higher lower bound, then the lower held
index i, then the lower offer slot. No passing pair: nothing happens (`no_pass`), and AO and NextRound go ahead as in
the control arm.

**Execution (atomic).**
- Under `RunWrapper.scripted`, OH's executor pattern (`owner_habits_rule.py:368-470`): the inner step cap is raised
  by one per step and the entries are matched on the base mask. **Cap lifetime (Sol r2 MF1):** the increments are
  kept for the rest of the game (R steps never consume the policy's cap); R's `finally` restores only the scripted
  flag; `play_seed`'s whole-game `finally` restores the original cap (`rust_scripted_shop.py:1183-1195`), as for OH
  and AO.
- The pre-flight has already run for the chosen pair (estimator above).
- Live: SellJoker(i); re-read the table and mask; re-find c by sort_id; assert BuyCard legal; BuyCard. No policy
  call comes between the two steps. **A buy refused after a sale on the live game raises.** The run is invalid, as
  in OH (`owner_habits_rule.py:465-468`); there are no half swaps. Afterwards: c's sort_id is on the board, dollars
  equal `a` exactly, the live joker list (keys, sort ids, abilities) equals the pre-flight's post-trade list, the
  scripted flag is restored, cap_after = cap_before + 2, base step count + 2, agent step count unchanged, and no step
  ended the episode. A no-op firing changes none of the three.
- Then AO fires on the new board (one firing), and NextRound is re-resolved from the final table with no policy
  call.

**Log (`rao_log`, one row per firing in scope, no-ops included).** seed, ante, visit, step, blinds_done, dollars,
n_jokers, slots, n_offers, current_attempt (0/1), current_fail, pair counts (legal, each ineligibility reason,
pre-flight attempts, preflight_fail, scorer_fail, degenerate, passing), and, for the best pair, sell key, buy key, cost, sell value, `a`, mean(old), mean(new), r, lower
bound, wins out of 32. Also outcome (`free_slot`, `no_offer`, `hidden`, `stone`, `current_fail`, `no_pass`, `swap`),
seconds, and for a swap the sale and buy actions with the state hash after each.

**Step accounting (Sol r1 MF5).** R steps = 2 x swaps; a firing without a swap takes 0 steps and makes no policy
call. rao_log rows = scoped AO exits; rao_track rows = swaps. Total engine steps = agent steps + AO steps + R steps
(+ LH replacements count as agent steps, as in shop20), reconciled per game as the driver already does
(`rust_scripted_shop.py:1328-1351,1433-1439`).

**Retention tracker (`rao_track`, one row per executed swap).**
- The bought joker followed by sort_id, with blinds counted by the completed recorder-row counter
  (`owner_habits_rule.blinds_done` = `len(BlindRecorder.blinds)`, `owner_habits_rule.py:358-365`) after the swap; the
  removal time and the game-end horizon are separate fields (Sol r2 SF4): held
  through 1 and 3 completed blinds; left the board by agent sale in a shop (visit, blinds after), agent sale in a
  blind, R sale, or destruction/disappearance (any other removal); censored by game end before 1 / 3 blinds.
- The sold joker's key. Whether the agent buys the same key back later.
- **Next-blind check (Sol r1 MF6).** For the first swap of a game: the first blind played after that exit in RAO, and
  the first blind played after the same exit in AO, joined on (copy, deal) and **matched only if both have the same
  `blind_index`** (`blind_recorder.py:8`; skips can differ after the swap). Per matched pair: outcome and the best
  `hands.csv` chips x Mult. Reported apart, never forced into a match: unmatched (different blind_index, or one game
  ended), no hand recorded, null or non-finite score, ties. **Populations (Sol r2 MF3):** the sign comparison (rule 4)
  uses every matched pair with both best scores present, finite and unequal, zero included. The realized ratio
  `new / old - 1` (set beside the predicted r) uses only those with `old > 0`; pairs with `old = 0` are left out of
  the ratio only and counted.

## 4. Stage A: capped AO diagnostic (no verdict)
- **Block:** reserved deals **933150-933299** (Round 22 Q3), 150 deals x 3 copies x {AO, RAO} = **900 games**, greedy.
  Never used for Stage B.
- **Measures:**
  - Firings in scope per game, and opportunities (full board + offer) per firing.
  - Pairs legal, each ineligibility reason (class, neg_capacity, unaffordable, reserve, stone), pre-flight attempts,
    pre-flight successes, preflight_fail, scorer_fail, degenerate, passing; firings `hidden`, `stone`,
    current_attempt, current_fail. The class count is
    of rejected candidates only; it does not say how many of them would have passed (Sol r1 SF3).
  - Swaps executed per game, and the share of games with at least one swap, per copy.
  - r and the lower bound of executed swaps. The top 20 sold and bought keys.
  - Retention, counting **agent sales only**: R may later sell its own purchase in another swap, and `rao_track`
    records `sold_by` (agent shop / agent in blind / R).
    - The bought joker sold by the agent within 1 blind and within 3 blinds, and held to the end.
    - Baselines: 30% / 52% / 33% for OSAO rule buys (`shop17/facts/diagnosis.md:313`), and 4% / 11% / 60% for the
      agent's own shop buys of non-xMult keys (`diagnosis.md:310`). R buys any key, so the second row is the right
      comparator.
  - Next-blind check (section 3 definition): on matched first-swap pairs, the RAO - AO difference in that blind's
    best hand score, the share where RAO's is higher, and the realized ratio beside the predicted r; unmatched,
    null / no-hand / non-finite, tied and old-score-zero (ratio only) counts printed apart.
  - Runtime: R's seconds per game, and the RAO / AO worker seconds per game.
  - Blinds per arm, and RAO - AO deal-paired with a 95% interval: **descriptive only**. They feed Stage B's sizing,
    never a verdict.
- **Evidence gates first (Sol r1 MF4).** Stage A is INVALID EVIDENCE if any of these fails: every (copy, deal, arm)
  present once; pins; prefix identity and no-swap full identity (section 6); validity (no masked action, dead end,
  truncation, isolation assertion, refused live buy, live-vs-pre-flight board mismatch, step-accounting mismatch);
  loophole checks. INVALID EVIDENCE: no stop-rule reading, no Stage B sizing or launch from this Stage A; diagnose and
  go to the owner. The descriptive blinds CI is then printed only as non-inferential.
- **Stop rules (on valid evidence; written before data; any one stops shop21 before Stage B and goes to the owner
  with a diagnosis, no effect verdict):**
  1. *Negligible exposure:* fewer than **45 of 450** RAO games (`ceil(0.10 x 450)`) have an executed swap, pooled, or
     any copy under **8 of 150** (`ceil(0.05 x 150)`). Equality passes. Stage A's per-copy 5% is deliberately looser
     than Stage B's per-copy 10% (one diagnostic copy may be thin). Why 10% pooled: if only a tenth of games change,
     an average +0.15 needs +1.5 blinds per exposed game, already a large per-game effect (an illustration, not a
     bound).
  2. *Scorer failure:* (current_fail + preflight_fail + scorer_fail) / (current-board attempts + pre-flight attempts),
     attempts counted whether they succeed or fail, above **1%** (strict). Zero attempts: not applicable (counts
     printed). Known ineligibility (section 3) and `degenerate` are not failures. Any invalid-evidence event above is
     handled by the evidence gate, not here.
  3. *Upgrades undone:* **50% or more** of the bought jokers with at least 1 completed blind observed after the buy
     (censored ones excluded and printed; none eligible: not applicable) are sold by the agent (not by R) within 1
     completed blind. That is above
     shop17's 30% for rule buys, and close to the "median held 1 blind" that makes the board change transient.
  4. *Prediction does not survive the next blind* (owner Round 22 Q13 by recommendation; definitions clarified by Sol
     r1 MF6 before freeze): among **matched** first-swap pairs (section 3) with both scores present, finite and unequal (zero included), at
     least 30 such pairs, RAO's best hand score is higher in **under 55%** (strict). Under 30, descriptive only. This
     is a continuation resource gate, not proof that R ranks boards no better than a coin: the recorded best hand
     depends on the policy and on when the blind ends.
- **What passes:** valid evidence, none of the stop rules fired, plus a runtime price. Stage A's RAO - AO blinds are not evidence for or against
  the mechanism under LH (AO is not the reference). A mechanism change after Stage A (margin, exclusions, estimator)
  is a new spec: re-frozen, with a fresh diagnostic block.
- **Cost (provisional, pre-r1 estimator; the smoke re-measures):** AO 4.3 worker-s/game (handoff, shop20 section). R measured at 1.23 worker-s/game on AO games (section 9). RAO is
  about 5.5-6 s plus the execution. 900 games at W=12 is about **7 minutes** plus start-up; under 15 minutes with
  tails.

## 5. Stage B: confirmation under the reference hand player
- **Block:** never-played deals from the unseen list (handoff.md, shop20 section "Deals spent": unseen 951800-959999). **952000-952999** is reserved for Stage B
  (1,000 deals; only the first N are played, N from below). Not 933150-933299.
- **Arms:** LH2AOa4 vs LH2RAOa4, all three copies, greedy.
- **Primary P = LH2RAOa4 - LH2AOa4**, mean blinds beaten, deal-paired. Per deal, the mean over the three copies of the
  arm difference; P is the mean over the N deals; 95% half-width `1.96 x sd / sqrt(N)` (shop20's rule,
  `shop20_plan.md:33-35`).
- **Verdict, in this order (Sol r1 MF4):**
  1. Evidence gates (as Stage A: completeness, pins, prefix and no-swap identity, validity, loophole review). A failure:
     INVALID EVIDENCE: no HELPS / HURTS, no upper-bound route; the CI is printed only as non-inferential.
  2. Exposure gate: in every copy, at least `ceil(0.10 x N)` of the N games have an executed R swap. A miss:
     INSUFFICIENT EXPOSURE: no HELPS / HURTS, no upper-bound route.
  3. Otherwise: HELPS = lower end above 0; HURTS = upper end below 0; else NO MEASURED READING. Strict inequalities.
  - Per-copy differences printed beside.
  - Scope: a test-time change on three fixed copies; the deal is the unit; mean blinds beaten, not a shown change in
    win probability (wins descriptive).
- **Sizing (fixed before Stage A data):**
  - `s_A` = sd over the 150 deals of the deal-mean RAO - AO difference.
  - `s_plan = max(s_A x sqrt(149 / chi2_0.20,149), 1.109)` (chi2_0.20,149 = 134.311, multiplier 1.0533): an upper
    variance allowance for the AO contrast, floored at shop20's a4 - LH2AO sd (`shop20_plan.md:112`). A planning proxy
    under a normal approximation, not a bound on the unmeasured LH contrast (Sol r1 SF1).
  - `N = ceil(7.85 x s_plan^2 / 0.15^2)`, rounded up to a multiple of 50, minimum 400. Raw 430 / 785 at s_plan 1.109 /
    1.5 give **N = 450 / 800**. Above s_plan 1.693 the raw N exceeds 1,000: the owner decides before anything is
    played (never a silent clip to 1,000).
  - N and the deal range (952000 to 952000 + N - 1) are written to a logged sizing record before any Stage B game; no
    outcome-driven extension.
  - Stage A's blind means are not used for anything but s_A.
- **Cost:**
  - LH2AOa4 96.1-100.8 worker-s/game (`shop20_plan.md:124`). R adds about 1.2 s/game on AO games (section 9), about
    1.3% of an a4 game. Under LH the board path differs, so it is re-measured in the smoke.
  - About 100 s x 6 games per deal / 12 workers = **50 s of wall time per deal at W=12**: 450 deals is about 6.3 h,
    800 deals about 11.1 h, plus tails (shop20 ran 9.8 h against 8.7 h estimated).
- **Routes (fixed before data):**
  - HELPS: R becomes part of the reference shop rule for the fixed agents (LH2RAOa4).
  - Valid, adequately exposed HURTS or NMR with the upper end below +0.15: the one-pair replacement at this margin is bounded on these finals.
    Board work turns to another mechanism (a resource decision; other replacement rules are not shown exhausted).
  - NMR otherwise: recorded, not rerun without a new reason.
  - INVALID EVIDENCE or INSUFFICIENT EXPOSURE: no route; diagnosis to the owner.

## 6. Controls and validity
- **Prefix identity (strong form).** R's scoring is read-only (isolation asserted), so the two arms are identical
  until R's first executed swap, not just until the first Ante 4 exit.
  - The checker compares the keyed, complete blind rows (all fields, entry and end boards) before the blind that
    follows the first executed swap.
  - **Games with no executed swap must be identical to the control end to end:** runs.csv row without the rule
    fields, every blind row, and the step count.
  - Games that end before Ante 4 need no R row.
- **Pins:** model sha256, engine wheel, obs v2 digest, the R config hash (margin, z, samples, reserve, exclusion
  lists, seeds), and the AO / LH2AOa4 identities equal to shop17's / shop20's.
- **Validity:** each deal once per cell. No masked actions, no dead ends, no truncation. Every R step legal and
  outside the step cap. Step accounting as in section 3 (R steps = 2 x swaps; totals reconcile). Every executed swap
  leaves `a` dollars, c on the board and the pre-flight's joker list.
- **Loophole review:** blinds from the blind rows match runs.csv; no game above 24; every win has 24; Mr. Bones saves
  listed. Descriptive: the number of swaps with `a > dollars` (sale value above the price). The design sample had
  23 such pairs scored and none passed.
- **Obelisk tracking line** in every readout (standing owner item; no build).
- **Wins** per arm printed, descriptive.

## 7. Build and tests (minimum list, `notes/minimum_tests.md`)
- **Code** (no `native/`, no observation change, so no clean-clone regression):
  - `scripts/replacement_rule.py`: R, its config and digest, exclusions, estimator, pre-flight, executor, `rao_log`,
    `rao_track`.
  - Arms `RAO`, `LH2RAOa4` in `rust_scripted_shop.ARMS`, with R wired before AO in `_play_seed`. Streams
    `rao_log` / `rao_track` in `rust_shop_panel`.
  - A production guard for 933150-933299 and 952000-952999 (pattern: `--shop20-production`, `rust_scripted_shop.py:
    118-145`).
  - The readout `scripts/shop21_check.py`: Stage A measures and stop rules; Stage B P, exposure, validity, prefix,
    loophole and Obelisk. Its validity uses structured fields and an explicit blinds <= 24 check (Sol's should-fix 3
    on shop20, `shop20_eval_sol_r1.md:15`).
- **Tests** (once, on the Mac, at the final code):
  1. The key classes cover every engine joker key exactly once.
  2. Estimator determinism and no peeking. The same (deal, visit) gives the same sampled public hands, the same
     per-pair scores and the same choice under each perturbation: a shuffled live deck order, changed times_played /
     original-base metadata, and a changed Stone hidden base.
  3. Post-trade boards against the engine: an ordinary pair (scored board = the engine's state after a real
     SellCard + BuyCard), a held Campfire (its XMult after the sale is in the scored board), a held Negative i
     (`neg_capacity`, not a failure), a copier never offered for sale, a Bull board's score rising with `a`.
  4. Atomicity and accounting: a forced buy refusal after the sale raises; a pre-flight failure plays nothing; a real
     swap takes exactly 2 R steps, restores the scripted flag and leaves cap +2, base steps +2 and agent steps
     unchanged until `play_seed` restores the cap at game end; a no-op firing changes none and makes no policy call;
     forced current-board, pre-flight and replacement-scoring failures (including a non-finite value) are counted in
     their own counters, never scored by a fallback, never `degenerate`.
  5. A null control: R with the margin at infinity gives games identical to AO on 5 deals.
  6. Checker fixture: valid evidence; failed pins, failed prefix, failed loophole and failed exposure, each with a
     negative CI and U < +0.15, each producing no substantive route; next-blind matched / unmatched / tied / null
     examples and one zero-control pair (in the sign count, out of the ratio); failure-rate and retention denominators
     at zero (not applicable); the rounding thresholds (45 of 450, 8 of 150) at equality.
- **Smoke:** RAO and LH2RAOa4 on 10 non-panel deals (**976020-976029**; 976010-976019 are spent by this design pass)
  on shop13c_s1, through the production script, with timing.

## 8. Deals
- Spent before shop21: handoff.md, shop20 section, "Deals spent".
- Spent by this design pass: **976010-976019** (shadow scoring on AO, section 9).
- Reserved: **933150-933299** (Stage A), **952000-952999** (Stage B), 976020-976029 (smoke).
- None has been played by shop21 except 976010-976019.

## 9. Design measurement (shadow R on plain AO, no swap executed; 16 Nov 2026)
- **Setup.** Script `~/jru/shop21_work/design/measure.py` wraps `jor.fire`. At each AO firing in Antes 4-6 it scores
  the current board and every affordable non-Negative pair with the **pre-r1 estimator** (pool sorted by the old
  `canonical_key`, hand size from `size_of` / `passives`, no per-pair pre-flight; section 12), then lets AO play on unchanged (isolation
  asserted). Not applied: the key classes, the $25 floor and pre-flight; the floor appears below only as a filter.
  - Setup: shop13c_s1+ov2, arm AO, deals 976010-976019, 2 processes, Mac.
  - Model read from the read-only `~/jru/shop20_work/run` (sha256 164f0d2c...).
  - Raw rows: `m_976010.jsonl`, `m_a.jsonl`, `m_b.jsonl`; summary `summarize.py`.
- **Overhead:** 12.3 s of R over 10 games = **1.23 s per AO game** (1 copy, 2 processes, not a W=12 figure). A scored
  visit costs 0.251 s on average (max 0.434 s); 11.0 s of it is board scoring, 1.1 s hand-size passives.
  - Including model load, the two processes took 19.2 s for 5 games and 18.9 s for 4 games.
- **Opportunity (descriptive, 10 deals, one copy, no exclusions):**
  - 70 AO firings in Antes 4-6 (money $19-137, median $59): 66 had a full board, 49 a full board and a joker offer.
  - 358 affordable pairs were scored: 0 scorer failures, 0 unaffordable, 0 Negative.
  - With r >= 0.15, the lower bound and a >= $25: 14 pairs pass, in 5 of 70 firings in 4 of 10 games. With r >= 0.25:
    3 firings in 2 games.
  - Shadow counts overstate later visits slightly: after a real swap the game diverges.
- **Bull / Bootstraps cash edit** (`bullcheck.py`, deal 976010, first Ante 4 exit, joker 0 replaced): Bull totals
  [2738, 2590, 3838] at $0, [6438, 6290, 7638] at $50 and [17538, 17390, 19038] at $200 on three samples. Bootstraps
  [2738, 2590, 3838] / [4218, 3990, 5858] / [8658, 8190, 14076]. The edit reaches both.
- **What the sample shows about the estimator:**
  - The top passing pairs sell flat or suit jokers (Smiley, Half, Odd Todd, Pareidolia, Swashbuckler) for Clever,
    Abstract or Fibonacci.
  - One Bootstraps -> Clever pair passed at a = $29, and sales of Green Joker and Abstract passed. Classes C and G now
    block those sales (Abstract is in S, so its sale stays allowed). One Half -> Popcorn passed; class D now blocks
    that buy.
  - With the key classes applied to the passing list: 4 firings in 3 of 10 games (976010 twice, 976012, 976018).
  - The overhead above scored every affordable pair without exclusions, but had no pre-flight per pair and no
    retention tracking: it estimates the scoring work, not an upper bound on R as now specified (Sol r1 SF3); the
    smoke re-measures.
  - Loyalty Card and Mystic Summit read as large losses: class R's artefacts.
  - A one-hand, no-discard sample favours jokers keyed to common hands (Two Pair, Pair) over those that need discards
    to reach (Flush, Straight). This is a known bias of the estimator; see open question 3.

## 10. Open questions (judgment calls in the spec; recommendation first)
1. **Margin r >= 0.15 plus the z = 2.33 paired sampling guard.** Alternatives: 0.10 or 0.25. In the design sample, 0.10 / 0.15 /
   0.25 pass in 5 / 5 / 3 of 70 firings (before exclusions). Recommend 0.15. It sits halfway, it cuts small, noisy
   gains that the agent may undo, and Stage A's exposure stop rule catches it if it is too strict.
2. **Samples: 32.** This is shop C's count, at 0.25 s per scored visit. 64 would halve the variance (the bound's
   width shrinks by about 30%) at twice the cost, still about 2.5% of an a4 game. Recommend 32 for Stage A. Raise it
   only by a re-freeze, never after seeing blinds.
3. **Estimator: one hand at the start of a round, no discards** (Valuation stage 1). It undervalues jokers that need
   discards (Flush, Straight) and round-position jokers; class R removes the worst. The alternatives are stage 2 sequences
   (`rust_score.BoardSequence`, 3 rounds x 3 hands with round ends, so money flow and scaling are seen) or LH-style
   draws with discards. Both cost several times more and add code. Recommend stage 1 with exclusions; a richer
   estimator is a separate spec if Stage A shows the prediction failing (stop rule 4).
4. **Board order: score both boards in AO's target order.** The alternative is held order with c last. Recommend AO
   order, because AO runs right after R and the comparison is then between the boards that will actually play.
5. **Growing jokers (class G) and Bull / Bootstraps (class C) never sold.** This protects them, but also blocks
   selling a weak or stalled one (a small Flash Card, a Bull on a poor run). Recommend keeping it for the first test
   (conservative). Stage A logs how many candidates the classes reject (not how many of them would have passed; Sol
   r1 SF3); a re-freeze could value scalers at their current value.
6. **$25 cash floor.** Alternatives: none (a >= 0), or shop C's crossing exception. Recommend $25: it keeps the
   ordinary $5 interest bracket (not the higher cap after Seed Money / Money Tree). In the design sample it removed 8 of 358 pairs, none of which passed the other tests.
7. **Free slot with money to spare: no buy.** This is not a replacement, and it happens on 2.4-4.1% of Ante 5 boards
   (`board_facts.md:75`). Recommend leaving it out.
8. **Stage A stop thresholds (10% exposure, 1% scorer failure, 50% resold by the agent within 1 blind) and the
   proposed rule 4 (55% next-blind win, at least 30 untied games).** Recommend as written, rule 4 included, with Sol r1's
   definitions (matched blind_index, censoring, strict thresholds; section 4). Sol r1 agreed with Q1-Q7 and with Q8
   after those definitions.

## 11. Risks seen in the code
- **The live deck order and private card fields must never reach the samples.** `Valuation` permutes indices of the
  snapshot's deck order (`rust_scripted_shop.py:251-262`). R scrubs, sorts by the public key and reassigns sort ids
  first; test 2 in section 7 guards it.
- **The money is per board.** `ShopBoard.board_dict` copies the base snapshot's `game` section, and
  `Valuation`'s cache key omits dollars (`rust_scripted_shop.py:305-313`). R never reuses `Valuation`: each board is
  built from its own snapshot (current, or the pre-flight's post-trade state), so its dollars are its own.
- **Silent fallbacks.** `passives` and `size_of` fall back silently by default (`rust_shop_state.py:553-558,567-575`).
  R calls neither (section 3).
- **Sale side effects.** Covered by scoring the engine's post-trade state and by classes U, E and K (section 3 audit).
- **Half swaps.** A buy can fail after a sale if the offer leaves the shop or its price changes. The pre-flight on a
  throwaway game plus OH's raise covers it, but any raise invalidates the whole run; Stage A reads it as INVALID EVIDENCE
  (section 4), early.
- **Retention cannot be read from existing records.** Blind rows store keys, not sort ids (`blind_recorder.py:27`),
  and `af_sales` stores sales with the offers but not the purchase that replaced them (`fading_ban_rule.py:151-158`).
  R needs its own `rao_track`.
- **Prefix identity depends on read-only scoring.** Anything R does to an RNG breaks the strong form in section 6, so
  isolation is asserted at every firing (`rss.isolation_state`, `rust_scripted_shop.py:1094`).

## 12. Sol plan review r1 (DISAGREE) and the fixes (16 Nov 2026)
Report `rust_port/advisor/shop21_plan_sol_r1.md`. Every must-fix claim was checked by the coordinator against the code
and the pinned engine source before it was applied (campaign log row `advisor`).
- MF1 public inputs: scrubbed pool sorted by `public_view.public_key`, sort ids reassigned, `structural_combos_v2`,
  Stone suppression exclusion, gate J fail-closed (section 3); test 2 perturbs private fields and Stone bases.
- MF2 trade side effects: every eligible pair is pre-flighted on a throwaway game and scored from the engine's
  post-trade state (Campfire, passives, cash); copiers moved from S to the new class K; held Negative sale is
  `neg_capacity` ineligibility; audit written into section 3; test 3.
- MF3 silent fallback: R no longer calls `size_of` or `passives`; failures counted (`scorer_fail`, `current_fail`).
- MF4 gate precedence: INVALID EVIDENCE, then stop rules / INSUFFICIENT EXPOSURE, then the CI and routes (sections 4,
  5); rounding and strictness frozen; test 6.
- MF5 step accounting: R steps = 2 x swaps; firing rows = scoped exits (section 3).
- MF6 next blind: matched on blind_index, everything unmatched reported apart; rule 4 reworded as a resource gate.
- SF1-SF4: sizing labelled a proxy with N = 450 / 800 printed and a logged sizing record; the pair bound labelled a
  heuristic (ddof 1, degenerate pairs); the class-rejection count no longer claims "otherwise passing"; $25 and
  exposure wording narrowed; retention by completed-blind counter with censoring and destruction apart.
- Not changed: the handoff's "323 pairs, 1.24 s" figures are the nine-game m_a + m_b subset (Sol r1 Checked 6); section
  9's ten-game figures stand.

### 12b. Sol plan review r2 (DISAGREE) and the fixes (16 Nov 2026)
Report `rust_port/advisor/shop21_plan_sol_r2.md`: r1 MF1-3, SF1, SF3 closed; MF4-6, SF2, SF4 partly closed. The
coordinator checked MF1 against `owner_habits_rule.py:393-404`, `rust_scripted_shop.py:1183-1195` and
`balatro_wrappers.py:370-381` before applying it.
- MF1 cap lifetime: R keeps its +1 per step for the whole game; only the scripted flag is restored in R's `finally`;
  `play_seed` restores the cap (section 3 Execution; test 4). Supersedes r1's "cap restored after the swap".
- MF2 failure contract: disjoint attempt and failure counters; current board attempted first and stops the firing on
  failure; non-finite anything is a failure, only a finite `mean(old) <= 0` is `degenerate`; stop rule 2's denominator
  is attempts; zero attempts not applicable.
- MF3 rule 4 population: sign comparison on matched, present, finite, unequal pairs (zero included); the ratio only
  where old > 0.
- SF1 pad: R sets its `ShopBoard` instance's `_pad` from the first non-Stone card, keeping the pool order; test checks
  the inert-pad requirement, not dict equality. SF2: invariance claim narrowed; `rust_view.adapt` bridge for
  `structural_combos_v2`. SF3: stale "full interest", "stop rule 2 surfaces" and cost wording fixed. SF4: retention
  counter named (`blinds_done`), zero denominators not applicable.
- Added from r2 Checked 2: base invariants (empty hand/discard/play, empty `sim.pending_deck_bottom`) asserted.
