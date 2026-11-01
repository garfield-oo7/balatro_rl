# Advisor: what to do about shop C's blind spots before shop01 (1 Nov 2026)

Fresh Claude Fable advisor (Fable 5.1), read-only. Read: AGENTS.md, `notes/decisions/handoff.md`,
`notes/design_ideas.md` ("Shop C's horizon: one hand now"), `notes/decisions/shop01_facts.md`, `advisor/ft01_closeout.md`,
`advisor/shop01_plan.md`, notebook entries 25-26 (stage 2, C2s), `scripts/scripted_shop.py`, `scripts/pure_score.py`,
`scripts/balatro_wrappers.py`, `scripts/honest_view.py`, jackdaw 42404f6 `engine/scoring.py`, `engine/card.py`,
`engine/hand_eval.py`, `engine/game.py`, `engine/consumables.py`, `engine/pools.py`, `env/observation.py`,
`env/action_space.py`, `env/gymnasium_wrapper.py`. Recomputed at one core from `data/jackdaw_42404f6/shop_baseline/*/`
(`runs.csv`, `events.csv`), `data/jackdaw_ca0c061/shop_baseline/*/visits.csv`, `runs/step0_lookahead_shopC/per_seed.csv`.
Nothing edited but this file; nothing trained; no panel.

## Verdict

**(c), in this order: a minutes-scale pre-check of the owner's deck-modification idea, then one cheap teacher panel,
then shop01 clones whichever teacher won.** Do not collect labels from C yet. Build shop01's teacher-independent parts
(P3 `train_bc` flags, P5 registration, P6 lane script; P2 the shop head only with the row count as a parameter)
meanwhile; hold P1 (`shop_actions`) until the teacher is chosen, because its 32-row cap is wrong for a teacher that
opens Arcana packs, and P2's input shape follows P1.

Why not clone C as is: a clone can only reach its teacher, and C's ceiling is now measured in a way the project has
not yet written down. **Every win with shop C is a property of the panel seed, not of hand play.** On 42404f6 the 15
recorded agents + C (ft01, gapw01, slot01, run07, run08; 4,500 games) won 43 games, all on 5 of the 300 seeds:

| seed | wins | note |
|---|---|---|
| 100079 | 15 / 15 | won by every agent, and by the greedy hand player + C (`step0_lookahead_shopC/per_seed.csv`) |
| 100279 | 15 / 15 | same; greedy + C wins it too |
| 100230 | 8 / 15 | the lookahead + C's second win |
| 100276 | 4 / 15 | |
| 100093 | 1 / 15 | |

(ca0c061, all shop arms pooled: 100079 61 wins, 100279 56, 100230 26, 100276 8, 100292 7, 100093 4, four other seeds
1-2.) Stuntman is on 42 of the 43 winning boards (and on 46 of 181 Ante 7-8 death boards); an X-mult joker from an
approximate list is on 28 of 43 wins and 129 of 181 late deaths, so X-mult alone is not what separates wins from
late deaths. Read Stuntman as a marker of the two sure seeds as much as a cause. The consequence for every number in this
note: "1% of games" and "10 of 900" are not 900 trials; **the unit is the seed**, the panel win rate is the number of
seeds the shop converts, and the three copies of a recipe re-win the same seeds. A shop that moves the win rate must
win *new* seeds.

Why not build the whole "C3" first: the one horizon fix the project has tested, C2s (rest-of-ante forward simulation,
Popcorn shrinks and Ice Cream melts inside it; entry 26), measured **no difference from C**: +0.21 +/- 0.29, -0.03 +/-
0.27, +0.07 +/- 0.30 blinds; Popcorn buys 216 -> 189, X-mult buys 4.0% -> 4.2%, 7 wins on the same seeds plus 100257.
Fading and growing jokers are a real blind spot but a measured small one within an ante; a rest-of-run version is an
extrapolation. The untested lever is **deck modification**, which also unlocks the gated jokers (Steel Joker, Glass
Joker, Lucky Cat, Stone Joker: `pools.py:445` `enhancement_gate not in deck_enhancements`). It is also the lever with
the clearest technical risk (a single enhanced card in a 52-card pool touches few sampled hands, so C's one-hand test
may value it below `buy_bar`), and that risk is answerable in minutes, not days. Hence the order.

What would change my mind: (i) the pre-check (Q2, step 0) shows no Tarot or Standard-pack option ever clears a
sensible bar under the before/after deck test: then C3 by this test is C with more code; clone C (shop01 as planned)
and put the deck idea into the step after shop01 (PPO on the learned shop, where the critic can carry a deck plan); (ii)
a C3 panel that wins only C's seeds and is within +/-0.5 blinds of C: same; (iii) the owner wants the first
script-free agent sooner than a better one: then clone C now, with the seed table in the write-up.

## 1. What to do next (Q1)

(a) alone: the cheapest route to "an agent that wins a run with no script"; honest result; win rate stays at C's
(2 sure seeds + 1-3 occasional). Cost: 2-3 agent days + 6-8 h box (shop01 plan section D). Does not move the headline.

(b) alone: the only route that can move the headline, but unproven; a full C3 (run horizon + fading/growing + Tarot +
Standard packs) is 3-5 agent days of changes to a 1,085-line script with 22 tests, and the horizon half is measured
near zero.

(c) as above: 1-2 agent days for a minimal deck-modification teacher and about 25 minutes of box time to know whether
it beats C, before shop01's label data is committed to a teacher. If it does, shop01 clones it with the same tooling
(the plan's section G: a new teacher is a data change); if not, shop01 clones C and the owner's hypothesis has an
honest negative entry. Expected value per effort is highest here because the teacher is measurable in minutes and
caps everything built on it.

## 2. The minimal teacher and the cheapest test (Q2)

**Step 0, pre-check (about 1 agent-hour, minutes of CPU, no panel).** On 30 non-panel seeds (offset 200000, the
pilot set) play ft01_s1@1M + C and, at every shop and pack decision, *log without acting* the before/after value of
every deck option offered: each Tarot in `shop_cards`, each card of an opened or declined Arcana / Standard pack
(open them in a copied state or value from `generate_pack_cards` on a copy), under the same 32-hand test C uses.
Report the distribution of value per dollar against `buy_bar` 0.01 and against the joker offers on the same boards.
Gate: if the 90th percentile of deck options is below the bar, stop; go to shop01 with C.

**Step 1, C3 v1 = C plus deck modification through packs.** Everything of C unchanged; three additions in
`_decide` / `_decide_pack`:
1. Open an Arcana or Standard pack when the pack's expected best pick (valued as C values Buffoon packs, by what the
   pool offers) clears the bar; inside the pack, pick the Tarot and target (or the Standard card) with the best
   before/after deck value; apply to the dealt hand (`game.py:1601-1619` deals the target hand into `gs["hand"]`;
   `PickPackCard` rows carry `card_target`, `gymnasium_wrapper.py:60-63, 361-378`). Targets for a 1-2 card Tarot over an
   8-card hand are 8 + 28 combos; value the top few by a cheap pre-sort (e.g. enhance the highest-nominal card, remove
   the lowest), not all 36.
2. Buy a targetless Tarot from the shop (Hermit, Temperance, Fool, planets as now) only if it clears the bar; **do not
   buy targeting Tarots from the shop in v1**: the hand is empty in the shop (`game.py:2155`), so they are masked
   (`consumables.py:330-332`) and would have to be used in the student's hand-play phase.
3. Deck-change valuation. jackdaw's `use_consumable` returns a descriptor (`ConsumableResult.enhance`, `.destroy`)
   that the caller applies (`consumables.py:486-500, 73-90`), so the teacher can run the handler on copies and apply
   the change to a copied pool, as `_passives` does for joker passives (`scripted_shop.py:120-135`); pass a scratch
   `game_state` because the handler writes `consumable_usage` into it. Enhancing a card in place keeps the pool size,
   so `Valuation`'s paired draws are exact (`scripted_shop.py:162, 172`: one pool, permutations over `len(cards)`). Hanged Man (remove up to 2) and a Standard pick (add 1)
   change the pool, so the pairing must be designed: for removal, keep the same permutations and let each draw take
   the first `size` surviving indices; for addition, append the card at index `len(cards)` and extend each permutation
   with it at a random position. Say in the write-up which one was used.

Leave the fading / growing / economy corrections out of v1 (C2s measured them; arm D and the stage 2 economy term were
each about a blind worse).

**Step 2, the test.** 30-seed pilot at offset 200000 to set any new threshold by firing rate (C's rule), then one
300-seed panel with **ft01_s1@1M's hand play**, paired against the existing `ft01_s1@1M+shopC` row on 42404f6. Not the
lookahead: 448 s/game (6 h+ at 6 workers) and its two wins are 100079 and 100230, both C's. Cost: a C2s-like valuation
is 0.79 s/decision, 22 s/game (`run07_s1+shopC2s/visits.csv`) against C's 0.086; 300 games at 6 workers about 20 min.

**Power.** Blinds are the sensitive measure: paired half-width 0.27-0.30 (C2s - C). Wins, paired by seed: if C3 keeps
C's seeds and wins k new ones with none lost, the exact one-sided p is 0.5^k, so **about 5 new seeds (1.7 points of win
rate) on the 300 panel is the practical detection bar**, and the win seeds must be listed. For contrast only, an
unpaired per-game test of 1% -> 3% at alpha 0.05 one-sided and power 0.8 needs about 600 games per arm; that frame
is wrong here because the copies re-win the same seeds.

## 3. Feasibility, with file:line (Q3)

| Question | Answer | Evidence |
|---|---|---|
| Does C's scorer count held-in-hand effects? | Yes for Steel. `Scorer` passes the unplayed cards as `held_cards`; jackdaw's Phase 8 scores each held card with `eval_card(cardarea="hand")`, which reads Steel's `h_x_mult` 1.5. | `pure_score.py:200-205`; `scoring.py:775-840`; `card.py:675-682` |
| Stone cards? | Yes: a played Stone card is added to the scoring cards and scores `bonus` (+50) instead of nominal. | `hand_eval.py:577-580`; `card.py:602-614` |
| Lucky card odds? | +20 mult is rolled on the `lucky_mult` stream (1 in 5) with an "independent" `PseudoRandom`, so the valuation sees the expectation over 32 hands. The $20 (1 in 15) goes to dollars, which stage 1 ignores. | `card.py:616-641`, `card.py:713-731`; `pure_score.py:81, 184`; `scripted_shop.py:201-204, 217` |
| Glass? | X2 on scoring and shatter in Phase 11 are in `score_hand`; the destruction is returned, not applied. | `scoring.py:929`; `pure_score.py` docstring lines 21-23 |
| Blue Seal, Gold card, end-of-round effects? | **Not counted.** Blue Seal's Planet and Gold's dollars are round-end effects outside `score_hand`; stage 1 never runs the round-end step (`BoardSequence.end_round` is stage 2 only). | `pure_score.py:270-348`; `scripted_shop.py:171-175, 266-291` |
| Thinner deck after The Hanged Man? | Valuable in principle (sampled best-hand rises); needs the pairing fix above. | `scripted_shop.py:162, 172` |
| Does the network see enhancements and seals? | On cards in hand: yes, `hand_card` feature 3 (enhancement /8) and 5 (seal /4). In the shop rows: a Tarot is one scalar id. **Deck-wide: no.** `global` has deck size, discard size and a 52-slot rank/suit histogram of the discard pile, no count of enhanced or sealed cards; `honest_view` and `hand_features` add none. A clone of a deck-building teacher needs a tally feature; `scoring_view` already computes `stone_tally` / `steel_tally`. | `observation.py:364-408, 716-727, 787-789`; `pure_score.py:149-150` |
| Can the network pick Tarot targets? | Yes in `pack_opening`: the dealt hand is merged into `gs["hand"]`, so `hand_card` rows and `card_mask` cover it, and `PickPackCard` / `UseConsumable` rows enumerate target combos (subsampled past the combo budget). Not in `shop`: hand empty, targeting consumables masked. Usable in `selecting_hand` too (the student's phase). | `game.py:1601-1619, 1441-1460, 2155`; `action_space.py:220, 286-325`; `gymnasium_wrapper.py:60-63, 127-152, 361-378`; `consumables.py:313-353` |
| Why no gated joker ever appears | `enhancement_gate` excludes it until the deck holds that enhancement; C buys only Jokers and Planets (`_set(c) == "Joker"`, Planet rule) and skips any pack without a Joker. | `pools.py:445`; `scripted_shop.py:527-530, 634-637` |

Two more facts from the data that bear on the teacher: C sells 3,519 jokers in 4,500 games, 95% of them in Antes 2-4
(swaps when slots fill), and sells Popcorn 39 of 791 bought and Ice Cream 10 of 757: fading jokers leave the board by
their own decay, so their cost is the dollars and the slot time in Ante 1-3, not a late slot. C opened 5,090 Buffoon
packs; its 661 SkipPack actions are all inside packs it was already in (a Buffoon pack with no positive pick, or a
tag-awarded pack the student's SkipBlind opened, `game.py:368`); it declines non-Buffoon packs by never opening them.

## 4. Risks (Q4)

- **Loopholes.** None new: the teacher has no reward; `Valuation` reads deck composition, never order
  (`scripted_shop.py:162`), and rolls an independent rng (`scripted_shop.py:217`). Keep `score_guard` on in the tests.
  A deck teacher that opened a pack to read its contents and then skipped would be a peek; value declined packs from
  the pool, as C does for Buffoon packs.
- **Panel overfit.** Thresholds only on the 200000-offset pilot seeds, one panel per teacher version, and the win-seed
  list in the write-up: a C3 that wins 100079 and 100279 and nothing new has changed nothing. Never tune on a win seed.
- **Early money.** C enters Ante 1-4 shops with about $9 (`shop01_facts.md` section 12); a $3-4 Tarot or $4 pack
  displaces a joker, and arm D's reserve cost about a blind. Readouts: jokers held at death, money at shops, deck size
  and enhanced-card count at death, gated jokers offered and bought (> 0 is the mechanism firing), X-mult at death.
- **Time on the 8-core box.** Pre-check minutes; pilot plus panel about 25 min at 6 workers at C2s-like cost; cloning C3
  later: 3,000 label games at 22 s/game / 6 workers about 3 h (C: 1.1 h). All well inside shop01's budget.
- **shop01 interaction.** The plan's `shop_actions` cap of 32 rows comes from Buffoon-only tables; one Arcana pack with
  five targeting Tarots over an 8-card hand enumerates up to 36 rows per Tarot (`gymnasium_wrapper.py:127-152,
  361-378`). Decide the teacher before P1; raise the cap and record `shop/table_over_cap`. The clone also needs the
  deck tally feature (above).
- **Agent time.** 1-2 days on the teacher before shop01's 2-3 days; the plan's P2/P3/P5/P6 can run alongside.

## Recommended next step, as a pre-registrable hypothesis

**Hypothesis.** Shop C3 v1 (C plus deck modification through Arcana and Standard packs and targetless shop Tarots,
each valued by the same before/after sampled-hand test on the deck; everything else C) with ft01_s1@1M's hand play
beats C on the 300-seed panel (42404f6, greedy, paired per seed against the recorded `ft01_s1@1M+shopC` row).
**Primary (blinds):** C3 minus C at least +0.5 with the paired CI above zero. **Headline readout (wins), its own
bar:** C3 wins at least 5 panel seeds that the `ft01_s1@1M+shopC` row lost and loses none of its four (100079,
100230, 100276, 100279); the pooled list of every seed any C arm ever won (those four plus 100093, 100292, 100257,
100095, 100091, 100108) is reported beside it as context. Mechanism readouts, each with a prediction: Tarot / Standard buys per game > 0.5; gated jokers
(Steel Joker, Glass Joker, Lucky Cat, Stone Joker) offered in > 10% of games and bought > 0; enhanced cards in the deck
at death mean >= 2; deck size at death; money at Ante 1-4 shops within $2 of C's; jokers held at death within 0.5 of
C's; X-mult at death; the full win-seed list. Gate before building: the step-0 pre-check's 90th-percentile deck-option
value per dollar is above `buy_bar`. Decision rule: primary met -> shop01 clones C3 (its + C rows become the ceiling
rows); primary not met -> shop01 clones C as planned (a wins bar met without the blinds bar is reported, and goes to
a fresh advisor), and the C3 panel is written up as entry N with the seed table above, so
the owner's deck-modification idea has a measured answer either way.

## Claims to check

42404f6 `shop_baseline/*+shopC/runs.csv` (15 agents, 4,500 games): wins 43 on seeds 100079 (15), 100279 (15), 100230
(8), 100276 (4), 100093 (1); Stuntman on 42 of 43 win boards and 46 of 181 Ante >= 7 death boards; approximate X-mult list
(Cavendish, Card Sharp, Ramen, Hologram, Baron, Blackboard, Steel / Glass Joker, Lucky Cat, Constellation, Madness,
Vampire, Hit the Road, Duo / Trio / Family / Order / Tribe, Campfire, Acrobat, Throwback, Idol, Triboulet, Yorick,
Canio, Driver's License, Bloodstone, Ancient, Obelisk, Loyalty Card, Photograph, Flower Pot, Seeing Double) on 28 of
43 wins, 129 of 181 late deaths; `ft01_s1@1M+shopC` wins 100079, 100230, 100276, 100279. `events.csv`: Popcorn 791
buys / 39 sells, Ice Cream 757 / 10, Trousers 46 / 0, Square 76 / 44, Hologram 0; sells by ante 2: 742, 3: 1,889, 4:
721, 5: 123, 6: 28, 7: 1, 8: 15 (3,519 total; 21,527 joker buys); OpenBooster 5,090 all Buffoon; SkipPack 661 (key column empty).
`step0_lookahead_shopC`: greedy + C wins 100079, 100279; lookahead + C wins 100079, 100230; lookahead + C deaths by
ante 6 / 17 / 15 / 62 / 107 / 64 / 20 / 7. ca0c061 `visits.csv` run07_s1: C 0.086 s per decision (2.4 s/game), C2s
0.788 (22.0 s/game), C2 1.034 (26.3 s/game). Entry 26: C2s - C +0.21 +/- 0.29, -0.03 +/- 0.27, +0.07 +/- 0.30; Popcorn
189 (C 216), X-mult 4.2% (4.0%); 7 wins on 100079, 100257, 100279. Sample size: two-proportion one-sided alpha 0.05,
power 0.8, 1% -> 2% / 3% / 5% / 10%: 1,827 / 605 / 224 / 78 per arm; paired discordant k seeds all one way: p = 0.5^k.
