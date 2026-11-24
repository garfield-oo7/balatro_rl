# Round 32 plan: the shop-records facts pass (v2, DRAFT for plan council round 2)

Pre-registration for Round 32 (campaign protocol step 2). It starts from the council's agreed text,
`round32/lever_decision.md` items 1-12, which binds this plan wherever the two differ. Phase 0 facts:
`round32/facts/phase0_code.md`, `round32/facts/phase0_data.md` (script `phase0_joins.py`, output `phase0_joins.out`),
and two probes in `round32/facts/` (`ao_bare.py`, `rr_intermediate.py`). Plan council round 1:
`advisor/round32_plan_{sol,opus}_r1.md` (both DISAGREE); section 14 lists what v2 changed. Campaign log:
`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## 0. Summary

Round 32 replays the baseline **LHF2RR78AOa4** (the three shop13c finals, obs v2, greedy, AO v1, engine pinned) on
**1,655 spent games** (599 deals of 980000-980999) and records every shop and pack decision: shelves, pack contents,
cash, board, deck, hand levels, the action, its targeting constraints, and a decision-state artifact. Nothing new acts
in the games. Identity checks come first. Phase 1 counts, for **26 frozen candidate rules** (13 classes x 2 ante
windows, section 4), where each rule could have acted and the baseline did not, and which later losses lie within
reach. Phase 2 estimates a capped same-state effect only for rules that pass the Phase 1 exposure ceiling. Each rule
ends **passes**, **failed** or **unresolved** with a reason (section 7). The output is a rule table for the next lever
council (section 8). It is facts, not a verdict.

| Stage | What | Machine | Cap |
|---|---|---|---|
| Build | capture, admission, identity tooling, lists, rule resolvers, tests; fresh Sol code review | Linux | no games |
| I | identity: 30 on/off pairs (Linux, then Mac); archive replay of every Phase 1 game as it lands | Linux, Mac | inside Phase 1's cap |
| Phase 1 | capture 1,655 games in the frozen order; rule counts and the Phase 1 gate | Mac (Linux fallback) | 6 active Mac h or 22 Linux h; 1 GB |
| Phase 2 build | sanitizer and reconstruction map, P32, the RR78 adapter, AUC; reviewed before it runs | Linux | no games |
| Phase 2 | capped same-state estimate for rules passing the Phase 1 gate | Mac | 6 active Mac h; 1 GB |

## 1. Question and hypothesis

**Question.** Which shop and economy decisions could the baseline have made differently, often enough and with enough
effect on reaching and clearing the blinds it lost, to be worth a spent-deal pilot?

**Hypothesis.** The baseline's shop leaves value on the shelf in a few decision classes: hand levels (Planets,
Celestial packs), deck fixing (Tarots, Arcana, Standard and Spectral packs), vouchers (never redeemed in 3,000
archived games although legal whenever affordable, `phase0_code.md` G3), and the $25 interest line. If a class is real,
one of its frozen rules qualifies in all three copies on at least 10 deals with an exposure ceiling of at least 0.363
win-rate points, and its Phase 2 same-state effect keeps that above the floor. If no rule passes, the table says why
each rule failed or stayed unresolved, and the shop lever moves elsewhere (a learned shop, or training).

**How it moves the project.** The win rate is about 3%. The next lever council gets ranked, costed shop rules with
measured exposure and effect instead of guesses (item 12).

## 2. Definitions

- **Copy**: one of the three shop13c finals, s1, s2, s3 (final.zip sha256
  164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20,
  e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02,
  68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce; `scripts/shop20_check.py:80-82`). **Deal**: a
  game seed. **Copy-deal**: one game.
- **The world**: the Round 29 LHF2RR78AOa4 world on 980000-980999, 3,000 games, 105 wins (`round30_check.world()`).
  A game's **source type** is *played treatment* or *control fill* (Round 29's validated zero fill).
- **Cell**: (ante, Small / Big / Boss). A game's **loss cell** is the cell of the blind it lost. A **target** is a
  blind identified by its archived ante and position.
- **Next blind**: every decision is keyed to the next blind actually played (item 3). A decision's "ante" is that
  blind's ante; the shop after the Ante 4 Boss is an Ante 5 decision.
- **Decision point**, recorded with phase, visit (if any), point kind, engine step and within-step order:
  (a) every state at which the network acts in the `shop` or `pack_opening` phase, before its action, including a pack
  opened by a tag outside a shop visit (keyed by step); (b) every **RR78 post-reroll shelf**: the state after an RR78
  reroll, the pre-action state of RR78's next resolved step; (c) the **post-scripted exit**: the state after RR78 and
  AO have finished, before NextRound executes. Kind (b) points serve the purchase rules only. 6,416 of the 14,973 RR78
  rerolls in the sample are followed by another reroll in the same firing (`facts/rr_intermediate.py`, reproduced by
  both seats).
- **The baseline's first action** at a decision point: at kind (a), the network's resolved action, where a NextRound
  proposal whose next blind is in Antes 4-8 (RR78's scope) means "RR78 fires"; at kind (b), RR78's next resolved step
  in that firing (an R check that trades, a reroll, or a stop that exits); at kind (c), NextRound. A network proposal
  and the next resolved engine action are recorded separately.
- **Offer instance**: one card or pack on a shelf, identified by its engine `sort_id`. Its **fate** (bought, rerolled
  away, left at exit, opened, picked) is a retrospective label joined across steps; it never enters a trigger. Packs
  and vouchers are never rerolled (`reroll_body` replaces only `shop_jokers`, jackdaw v0.2.3
  `crates/jackdaw-core/src/shop.rs:208-225`), so an unbought pack or voucher is left at exit.
- **Public state** (scorer and trigger inputs): the board in order with editions, stickers, counters and sale values;
  consumables; vouchers owned; hand levels and play counts; cash, interest cap, reroll price and free rerolls; the
  shelf; an opened pack's contents and its ordered dealt hand; the public card pool (deck, hand and discard as an
  unordered multiset); ante, blind, the shown blind choices and current boss; tags. The per-round targets of The Idol,
  Mail-In Rebate, Ancient Joker and Castle are public only while that joker is on the board.
- **Hidden state** (never a trigger or scorer input): the RNG streams and run seed, the deck order, unopened pack
  contents, future shelves, the four per-round targets when the joker is not held, and the raw pool flags (Q5 agreed by
  both seats).

## 3. Phase 1 capture

### 3.1 Games, order, weights
- The frozen list is `round32/lists/sample.tsv` (sha256 42037e3a5220b0973cdb30e94391b2c9752680675408c9c681910a7debd5f41a):
  every copy on the 500 deals with the smallest SHA-256 of `round32-shop-records-v1:<deal>`, plus every other
  copy-deal whose world game reached the Ante 8 Boss. 1,655 games on 599 deals (544 / 542 / 569); 341 Ante 8 Boss
  arrivals (105 won, 236 lost; 186 inside the 500 deals). Each row binds its archive checkpoint file and that file's
  sha256 (474 files, each equal to `archive/round29/sha256.txt`). `phase0_joins.py` rebuilds it byte for byte.
- **Run order** (item 10): rows 1-341 are the Ante 8 Boss arrivals (hash order of their deal, s1-s3 within a deal),
  then rows 342-1,655, the other games of the 500 deals in hash order.
- **Weights** (item 2): Ante 8 Boss arrivals 1, every other game 2; totals divided by the known 3,000 (the weights sum
  to 2,969). The ratio-calibrated 2.0236 is a sensitivity. Intervals resample deals with their copies (and any
  repeated target observations) together (2,000 bootstrap draws, seed 32).
- **Capped stop** (Sol B6): only completed, checked games are accepted. Prefix weights apply only after all 341
  arrival games pass their archive and coverage checks for the field in question; then the longest complete-deal
  prefix of the 500 deals is accepted (including deals already complete through the arrival census), and each
  non-arrival game carries 1,000 / k. With an incomplete census, missing coverage is reported and the combined
  exposure gates are withheld.

### 3.2 Records
Beside the existing streams (`events` with `step`, `hand_events`, `blinds`, `hands`, `game_end`, `ao_log`, `lh_log`,
`lhf_exec`, `rr_log`, `rr_track`, the row) and the per-step `trace` (step, action, post-step engine hash, covering every
RR78, R and AO helper step, `phase0_code.md` G1), the capture adds a **post-reset hash** and:
1. **Decision rows**, one per decision point: copy, deal, phase, visit, point kind, step, within-step order, ante and
   cell of the next archived blind; cash, interest cap and the interest the cash would earn, the interest actually
   accrued at the next CashOut; reroll price and free rerolls; joker and consumable slots used and free; held cards'
   sale values; the shelf (per offer: `sort_id`, area, slot, key, set, cost, edition, stickers); an opened pack (kind,
   contents with `sort_id`s, ordered dealt hand, picks remaining, return phase); the network's proposal and the next
   resolved action (table index, type, entity and card indices with the `sort_id`s they resolve to, rule label);
   **targeting constraints** (forced cards, entity masks, card mask, min and max selection, and each entity's target
   requirement via `consumable_target_info`); and the membership of each action in the base and network masks with
   scripted-rule exclusions separately (section 3.3).
2. **Shelf rows** at visit entry, after every reroll (network and RR78), at the network's proposed exit and at the
   post-scripted exit.
3. **R rows**: every pair of every R check (`q_fired.evals[k].pairs` after `fire_rr` returns, arrays dropped) and the
   ineligible counts; RR78's stop reason per firing; AO's reason and swaps per firing.
4. **Decision-state artifact** `round32-state-v1`, one record per decision point, keyed by (copy, deal, step,
   within-step order, point kind). Two parts in separate files: **public** (section 2, an allowlisted schema) and
   **hidden** (RNG, run seed, deck order, hidden targets, raw pool flags). Within a game, a part equal to the previous
   record's (pool, hand levels, board, consumables) is stored once by content hash. Every decision row carries one
   public-artifact reference and its hash. The scorer loader reads the public part only and refuses a record without
   that hash.
5. **Offer fates**: for every offer instance, the decision points where it was on the shelf, the cash at each, and its
   fate, with reroll and exit fates distinct.

No valuation or simulator call runs during capture (item 4). The recorder takes the table and the masks the loop and
the helpers already hold (`rw.action_table`, `inner.last_mask`, the base mask and the network mask `m`) and otherwise
only the `&self` reads measured neutral in `phase0_code.md` C2; it never calls `action_table`, `observation`,
`Game.check` or `preview_play`.

### 3.3 Mask classes (from reads only)
For each table entry and each engine-legal action at a decision point: **engine-illegal** (off in
`last_mask.type_mask` or `entity_masks`); **engine-legal, absent from the table** (types 21 and 22, sells at
`round_eval`, subsampled combos); **in the table, wrapper-masked** (base mask True, network mask False);
**rule-excluded** (R's `inel_*` classes, RR78 stops); **unknown** wherever the captured constraints cannot establish
engine legality (for example a legal entity whose card combination was not enumerated). The build tests each class on
a fixture shop. Known from Phase 0: RedeemVoucher is in the table and legal whenever affordable and was never chosen
(G3); a card-targeting Tarot gets table entries only where a hand exists (a blind, or an opened Arcana or Spectral
pack), not in the shop (`scripts/compat_env.py:309-321`, read by both seats; the build confirms it on a fixture).

### 3.4 Descriptive readouts (items 2, 3, 7)
Reported for the 1,500-game sample (rates) and the exact Ante 8 Boss census, by copy and by next-blind ante 2-8, with
the named cells (Ante 5 Big and Boss, 6 Big and Boss, 7 Big and Boss, 8 Boss) and clears and wins as comparisons:
offers seen and their fates by set and pack kind; cash and interest at each point kind; reroll spending (network and
RR78) and what each reroll's new shelf held; pack contents and picks; voucher offers by key; the mask classes seen;
R's per-exit headroom (pairs, passing pairs, best pair) as the joker-trade report (item 7). Each class also gets a
**Phase 1-only early row** (Antes 2-3): exposure only, status unresolved, reason "unvalidated horizon" (Opus
should-fix 10).

## 4. Candidate rules (frozen with this plan, before any Phase 1 data)

A **candidate rule** is a class restricted to one **window**: **mid** (next blind in Antes 4-6) or **late** (Antes 7-8).
Phase 0's bounds (`phase0_data.md` D6) are conditional on the ante of the first action: a rule that first acts at
Antes 1-3 cannot reach the floor within its horizon even with perfect saves (0.10 / 0.15 / 0.23 points); the Ante 8
Boss (7.87 of the 12.49 ceiling points) is within reach only of a first action at an Ante 7 or 8 decision. We expect a
mid-window rule to act first early in its window in many games; for offer-driven rules this is an expectation, not a
measurement. Each class has one **class row** carrying its two window rows; the windows are never added (a game can
qualify in both) (Q1, both seats AGREE).

### 4.1 The qualifying walk
- Each trigger and its choice see only the state at the decision point. Walk decision points in engine order.
- **Purchase and open rules** (K1, K2, K4, K5, K7, K9, K11, K13): the rule *selects* an offer at a point when its
  trigger holds and its frozen choice names that offer. The rule **qualifies** at the last decision point at which it
  selected that offer and the action was legal, provided the offer's archived fate is unbought (or unopened).
- **Opened-pack rules** (K3, K6, K8, K10): at a pack decision whose pack holds an eligible legal pick, the rule
  qualifies when the baseline's resolved pick (with targets) or skip differs from the rule's.
- **K12**: the public predicate applies to the network's resolved action and its displayed debit at that point.
- A game's **first actionable decision** for a rule is its earliest qualifying point in the window. Duplicate points
  with the same state and resolved action are coalesced. An earlier point with a missing field that could have
  qualified makes the first point **unknown** (it keeps its weight in the coverage bounds).
- **Appears in a copy** means the copy has a qualifying point (both seats AGREE), not that the baseline acted.

### 4.2 Shared terms (frozen)
- **T\***: the hand type with the most `played` in the displayed hand table; ties by higher level, then canonical
  engine hand order.
- **Preferred rank and suit**: from the non-Stone public pool. Preferred rank: the most common rank, frequency ties to
  the higher rank. Preferred suit: the most common suit, ties ordered Spades, Hearts, Diamonds, Clubs. If the pool has
  no ranked card there is no preferred target.
- **Fits T\*** (a playing card): rank-group hands (High Card uses the highest rank present; Pair, Two Pair, Three of a
  Kind, Full House, Four of a Kind, Five of a Kind use the preferred rank): the card has that rank. Straight: the card's
  rank is in the five-rank window (ace-low allowed) with the highest distinct-rank coverage in the pool, ties to the
  higher closing rank. Flush: the card has the preferred suit. Straight Flush, Flush House, Flush Five: either the
  rank test or the suit test.
- **Affordable**: cost <= cash. **Free consumable slot**: consumables held < slots. Ties between eligible offers or
  picks: the rule's stated priority, then displayed area order.
- **Targeting (U_T)**: only engine-legal target tuples, ties by displayed hand positions. Enhancing Tarots (Magician,
  Empress, Hierophant, Lovers, Chariot, Justice, Devil, Tower): prefer tuples with the most cards of the preferred rank.
  Strength: prefer tuples that produce the preferred rank. Suit Tarots (Star, Moon, Sun, World): the output suit must be
  the preferred suit; choose cards outside it. Hanged Man: the lowest ranks outside the preferred rank first. Death:
  the lowest eligible receiver and the rightmost donor of the preferred rank (the engine copies the rightmost
  highlighted card). Aura and Cryptid: a card of the preferred rank. Spectrals without selected targets use the
  engine's untargeted action. A targeted card with no legal preferred tuple falls to the next eligible pack card in its
  list; if none, the rule skips (in a pack it opened) or has no qualifying pick.
- **L_T** = Magician, Empress, Hierophant, Lovers, Chariot, Justice, Strength, Hanged Man, Death, Devil, Tower, Star,
  Moon, Sun, World. **L_S**, in order: Black Hole, Familiar, Grim, Incantation, Talisman, Deja Vu, Trance, Medium,
  Cryptid, Aura; never Ankh, Hex, Wraith, Immolate, Ectoplasm, Ouija or Sigil.
- **L_V** (K11 vouchers, Opus should-fix 4): Grabber, Wasteful, Paint Brush, Crystal Ball, Seed Money, Reroll Surplus,
  Clearance Sale, Overstock, Telescope, Planet Merchant, Tarot Merchant, Hone, Magic Trick (and their upgraded tiers
  when offered). Never Hieroglyph or Petroglyph (they move the ante back, so "the same blind" is undefined), Director's
  Cut (acts through RerollBoss, which the table skips) or Blank. The readout reports every offered voucher key and the
  list's share of K11's exposure.

### 4.3 The rules

| # | Class | Trigger and choice (public, at a decision point) | Action and pick / use rule |
|---|---|---|---|
| K1 | Top-hand Planet | shelf holds the Planet of T\*, affordable, free consumable slot | buy it; use it at once in the shop |
| K2 | Celestial pack, left | shelf holds a Celestial pack, affordable | open it; at each pick: the Planet of T\* first, then by hand level, engine hand order, pack order; skip if no Planet is legal; use each pick at once |
| K3 | Celestial pick, opened | an opened Celestial pack holds the Planet of T\* | pick it, use at once |
| K4 | Deck-fixing Tarot | shelf holds an L_T Tarot, affordable, free consumable slot | buy and hold; at the first hand of the next blind only, use it on U_T if a legal preferred tuple exists, else keep it unused |
| K5 | Arcana pack, left | shelf holds an Arcana pack, affordable | open it; at each pick: the first L_T Tarot with a legal preferred tuple, used on U_T; else skip |
| K6 | Arcana pick, opened | an opened Arcana pack holds an L_T Tarot with a legal preferred tuple | pick and use it on U_T |
| K7 | Standard pack, left | shelf holds a Standard pack, affordable | open it; at each pick: the first card with an enhancement, seal or edition that fits T\*; else skip |
| K8 | Standard pick, opened | an opened Standard pack holds a K7 card | pick it |
| K9 | Spectral pack, left | shelf holds a Spectral pack, affordable | open it; at each pick: the first L_S card with a legal use (U_T for targets); else skip |
| K10 | Spectral pick, opened | an opened Spectral pack holds such an L_S card | pick and use it |
| K11 | Voucher | shelf holds an L_V voucher with cost <= cash - 25 | redeem it |
| K12 | $25 threshold | the network's resolved Reroll or BuyCard takes cash from >= 25 to < 25 | do not take it; propose exit instead |
| K13 | Free-slot joker | a joker slot is free; the first affordable legal joker in displayed shelf order (the named offer); qualifies only where the baseline's action at that point neither buys a joker nor picks one from a pack (Opus B4) | buy it (AO v1 orders it) |

- For an opened-pack rule, after its first pick both arms take SkipPack if the pack is still open (Sol B4).
- K12 is a threshold rule: the crossing is the trigger; the change in interest is an outcome (Sol should-fix).
- Joker trades on a full board are **reported** against R's per-exit headroom (section 3.4), not a candidate rule.
- Every frozen choice records the baseline's actual action and that choice's availability. Each resolver is tested on
  fixtures before production. A later change to a trigger or a choice that sets the first actionable decision needs a
  reviewed amendment and the gate recomputed before any effect is estimated.
- For a pack the baseline left unopened (K2, K5, K7, K9), contents are never a scorer input: Phase 2 opens the pack
  inside the sanitized continuation, so the analysis RNG draws them (Q3, both seats AGREE).

## 5. Identity (stage I), before any record is read

- **(a) Archive replay.** Every Phase 1 game's records equal its Round 29 world record on every common field: played
  treatment games against the LHF file with their LHF fields and streams; control fills by the Round 31 comparator
  pattern (LHF summaries absent or zero, no F activity; `scripts/round31_check.py:138`). A game is quarantined until
  its check passes; a mismatch invalidates the pass.
- **(b) On/off at the build head.** The 30 games of `round32/lists/identity30.tsv` (sha256
  ae6d73719d6ddb4115360a5728a910859e70775b9bdd77809633670139f0d156; the 10 lowest-ranked deals, covering every
  required feature, with 4 Arcana and 1 Spectral pack opens). Each is played with capture off and on, on Linux, and on
  the Mac before Mac production. Equal: the post-reset hash, every resolved action and post-step engine hash including
  RR78, R and AO helper steps, and the common streams under a frozen field allowlist. Capture-only streams are
  validated by coverage (c). A mismatch invalidates the pass.
- **(c) Coverage**, per game: a decision row with its public-artifact reference and hash at every decision point; each
  relevant offer id resolves to its area and slot in that state; a shelf row at entry, after every reroll (every RR78
  reroll has its shelf), at the proposed exit and the post-scripted exit, each checked against the step trace and the
  shelf transitions; pack contents and dealt hand at every pack decision; BuyCard, BuyAndUse, redemptions, pack opens
  and picks reconciled one to one with their resolved events, reroll and exit fates distinct; the scorer loader cannot
  read a hidden part. A missing field makes the affected exposure **unknown**; the game keeps its weight in the
  coverage bounds. A coverage failure stops that field; a blocked field never counts as zero exposure.

## 6. Phase 2: capped same-state estimate (only for rules passing the Phase 1 gate)

### 6.1 Reconstruction (Sol B3, Opus B3)
- Before Phase 2 runs, a **reconstruction map** is frozen for three state shapes: a shop, a pack opened from a shop,
  and a pack opened by a tag. From the public part only: the deck is the canonical unordered unseen pool; at an opened
  pack its displayed contents and ordered dealt hand are kept as separate areas, once each, with valid target and
  pack-dealt references; blind choices and tags are kept; the run seed and RNG are fresh analysis values; private
  simulator fields are rebuilt from public state and fixed defaults or analysis randomness; the four per-round targets
  are kept only while their joker is held and are otherwise drawn from the analysis seed (suffix `:targets`);
  duplicate-prevention sets are rebuilt from visible cards as the engine supports; raw pool flags are empty (the pool
  approximation is declared). Allocation ids are canonicalized and references rebound. A state whose required effect
  depends on an unreconstructable flag or private history is **unscorable**.
- **Deck order**: before either arm acts, the deck is put in an order drawn from the analysis seed, the same in both
  arms, because the engine deals a pack's hand in deck order with no shuffle (jackdaw v0.2.3 `packs.rs:333-336`,
  `flow.rs:152-180`).
- **Build gate**: on fixtures of each shape, both arms load, visible areas and target legality are preserved, and
  action selection and seeded rollouts are identical when only the hidden partition changes. Unsupported state or
  incomplete public data fails closed. An offline isolation assertion checks the source artifact and the process RNG
  state around each simulation; it does not replace the hidden-partition test.

### 6.2 The arms and the rest of the visit (Opus B1, Sol B2)
**The two arms differ only by the rule's action.** Both start from the reconstructed state at the qualifying point,
with the same analysis seed, and share one rest-of-visit policy **V**.
- **Control**: the baseline's first action (section 2), then V.
- **Treatment**: the rule's action with its pick/use rule, then the baseline's first action if it is still legal and
  affordable, then V. Two rules replace the first action instead of preceding it: an opened-pack rule's pick replaces
  the baseline's pick or skip, and K12's exit proposal replaces the baseline's Reroll or BuyCard. (This reads item 8's
  "a purchase before a network or RR78 reroll" as "the purchase, then the same reroll", Opus B1; see Q8.)
- **V**, the same in both arms. It is keyed to the **point kind and the baseline's first action**, in both arms, even
  when the treatment can no longer take that action (then the treatment skips it and V continues). The point kind
  governs where two bullets could apply:
  - **kind (c)**: the remaining picks of any pack the treatment opened (its pick rule), then AO v1 re-run if the board
    changed, then NextRound. No S32 and no second RR78. Left-pack rules (K2, K5, K7, K9) usually anchor here, because
    packs are never rerolled;
  - **kind (b)**, or a kind (a) NextRound proposal in RR78's scope: the rest of that exit sequence, no S32;
  - **kind (a), any other first action** (a buy, sell, reroll, pack open, use, or a NextRound outside RR78's scope):
    S32 on the shelf the arm faces, then the exit sequence;
  - **inside a pack** (opened-pack rules, kind (a) in `pack_opening`): after the compared pick, SkipPack in both arms,
    then by return phase: S32 and the exit sequence if the pack returns to a shop, P32 from blind select.
- **What is replayed.** Only the control's first action is the recorded one, replayed by entity and target identity
  (`sort_id`s). Every later step in both arms is computed on the arm's own reconstructed state: RR78 by the adapter,
  AO v1 by its order function, S32 and P32 by their rules. At a kind (b) point, RR78's next step is recomputed by the
  adapter from the arm's state (the shelf is the recorded one, so R's check sees the same offers).
- **Exit sequence**: RR78 (rule R with the frozen rr78 config, floor, cap and stop rules) if the next blind is in Antes
  4-8, then AO v1, then NextRound. RR78 fires at most once per arm in the qualifying visit; at a kind (b) point the
  firing continues from the arm's own state and keeps its reroll count.
- **RR78 on a bare `Game`** is a Phase 2 build deliverable: `evaluate` and RR78's stop rules run on a bare `Game` with
  engine actions. Before Phase 2 uses it, it must reproduce 20 recorded RR78 firings from captured kind (a) states
  (the full captured state with the hidden part loaded, for this check only, never a scorer input): the same actions
  and the same post-step hashes. The 20 are frozen now: the first 15 kind (a) RR78 firings in `sample.tsv` run order
  among accepted Phase 1 games, plus the first 5 firings in that order that end in an R trade and are not already among
  them. If the check fails, every state whose V includes RR78 is **unscorable** with reason "control lacks RR78", and
  its estimate without RR78 is reported only as a sensitivity. **This is a single point of failure**: every exit in
  Antes 4-8 runs RR78, so a failed adapter leaves nearly every Phase 2 state unscorable and every rule unresolved.
  Probe (`facts/r_bare.py`): R's `evaluate` ran on 87 sanitized Round 24 shop-exit snapshots from a bare `Game`, with
  0 errors (outcomes no_pass 67, no_offer 15, free_slot 5). That shows it runs, not that it reproduces RR78.
- **AO v1 on a bare `Game`**: `joker_order_rule.board_ctx`, `classify`, `noop_reason`, `target` and `swap_plan` read
  the public snapshot; the swaps are engine `SwapJokersLeft` actions. Probe (`facts/ao_bare.py`, 260 sanitized Round 24
  shop-exit states): 254 of 254 reorderable boards reached AO's target order; 6 were no-op boards. If the build cannot
  apply AO v1, Phase 2 stops and Agam is asked (AGENTS.md: only the owner waives the reorder).
- Unsupported anchors and action refusals are counted with their weight and reason.

### 6.3 Continuation policy P32 (named, fixed, public; both arms; after the qualifying visit)
- **Hands**: Round 24's preview-best-play `policy_step` (`scripts/round24_clear.py:75-93`) with its own preview seed
  from the analysis seed and decision index; no consumable use except a card the rule arm holds under its own use rule.
- **Each later shop, rule S32**: cash out; while a joker slot is free, buy the first affordable joker in displayed
  shelf order; no reroll, pack, voucher, Planet or Tarot; AO v1; NextRound. No RR78 in later shops. Every blind is
  selected (no skips).
- **What P32 cannot value (Opus B2, verbatim in substance):** S32 turns cash into play only by buying a joker into a
  free slot. In the sample the board is full at 95.7-99.5% of Ante 4-8 blind entries (`advisor/round32_plan_opus_r1.md`
  B2). So after the qualifying visit, cash kept or saved has almost no use under P32. For a rule whose main effect is
  cash at later shops (K12; K11 when the voucher is Seed Money, Reroll Surplus, Clearance Sale or Overstock), E counts
  only what the qualifying visit's V does with that cash (RR78's rerolls and trades). If its E is below the floor, the
  reason reported is "P32 cannot value cash after the qualifying visit". The rule table reports each rule's mean cash
  difference between the arms at the qualifying visit's exit beside E, and marks other mechanisms P32 disables (for
  example future reroll savings) as unmeasured.

### 6.4 Targets, horizon, validation
- Each target is frozen as the blind at its archived ante and position. The horizon runs from the qualifying point's
  next blind through the following ante's Boss, capped at the Ante 8 Boss. Every draw records one reach-and-clear
  result per target; earlier termination is a failed reach-and-clear; a path whose antes repeat or relabel so the
  target cannot be identified is unsupported for that draw.
- **AUC** (item 8: "for that target"): for each target cell, pooled over the sampled units of every passing rule
  (the control arm continues the baseline's own decision in every rule), bank A control estimates against archived
  outcomes, design-weighted Mann-Whitney with half credit for ties; both labels present, at least 10 units per label,
  and AUC >= 0.70. The per-rule AUC is reported where a rule has 10 units per label (Q12). Only validated
  targets contribute to E; the Phase 1 ceiling within reach is recomputed on validated reach, and a rule that then
  falls below the floor is unresolved with reason "unvalidated horizon". Counts and deal-level uncertainty are reported.

### 6.5 Sampling (Sol B5)
- **Loss unit**: a rule's first qualifying state in a game whose archived terminal loss cell (its one target) lies
  within the horizon. **Clear unit**: a (state, target) pair from the same rule and copy, where the game cleared that
  target within the horizon; a clear game can appear in several cell frames, and each selected pair counts against the
  clear cap even when its simulation is reused.
- **Caps**: at most 600 loss units and 600 clear units in total. Integer quotas: each passing rule gets an equal share
  of each cap, remainders in rule-id order, unused slots redistributed the same way until the budget or the frame is
  used up. Within a rule's clear quota, Ante 8 Boss slots for that rule's triggered winners are reserved first (hash
  order if they exceed it). The remaining clear slots and all loss slots are allocated by copy x target cell: if the
  quota covers min(available, 5) per stratum, that is assigned first; otherwise one per stratum in descending
  design-weighted size (copy then cell order as ties), cycling up to the minimum while slots remain; the residual goes
  by capped largest remainders in proportion to the remaining design-weighted frame. Ranking inside each frame uses the
  hash `round32-phase2-v1:<rule>:<copy>:<deal>:<target>:<label>`. Every frame count, quota and inclusion probability is
  logged before scoring. Each unit's weight is its design weight over its inclusion probability; a non-empty stratum
  with zero allocation carries its weight into the unknown contribution.
- **Winners**: every triggered winner is in the winner ledger and is charged once, at the Ante 8 Boss. A winner
  without a usable Ante 8 Boss estimate (out of horizon, unsampled, missing or refused) counts as fully at risk under
  the bound. W estimated from the scored winners (weight over inclusion probability) is reported beside the bound (Q9).
- `isolation_state` is asserted around every continuation.

### 6.6 Banks, draws, timing
Bank A (credit) and bank B (direction), D draws per arm each, seeds `round32-p2-<bank>:<draw>`. The first 20 distinct
states in the frozen sampling order (or all, if fewer) are timed at the smallest D (32) with both arms and both banks,
scores withheld, before any outcome is read; timing is charged to the Phase 2 cap. D is then the largest of 256, 128,
64, 32 whose forecast for the predeclared state count fits 0.8 x the remaining cap; if 32 does not fit, both quotas
shrink in proportion and the allocation is rerun before scoring. D and the quotas are logged before any effect is
computed. Bank B evaluates the same validated cells. **Rough price** (inferred): Round 24 spent about 20 Mac
core-seconds per exit for one blind (`round24/results/results.md:15`); RR78 adds about 0.3 s per firing per arm per
draw (Opus B1, from `rr_seconds`); P32 runs up to about 6 blinds, 2 arms, 2 banks: perhaps 100-500 core-seconds per
state at D = 256, so D will likely land at 64 or 128.

## 7. Gates and statuses (item 9)

For each candidate rule, the first actionable decision per game is frozen from Phase 1 records before any effect is
estimated, and that game counts once, against its archived terminal loss cell. **The sums run over every blind cell
with losses (for example Ante 8 Big and Ante 8 Small), not only the named cells** (item 3).
- **Phase 1 gate (exposure ceiling).** The rule appears in all three copies and on at least 10 distinct deals, and
  E_max >= 0.363 win-rate points (0.363029; 10.89 wins per 3,000). E_max = sum over losing cells within reach of
  100 x (N / 3,000) x 1 x conversion; N weighted per section 3.1; conversion is half the archived fraction of that
  cell's clears that went on to win, and 1 at the Ante 8 Boss (`phase0_data.md` D2, the complete table). In Phase 1,
  "within reach" means within the horizon and the ceiling is **provisional** until the AUC check (section 6.4) removes
  unvalidated cells; E_max over every later loss cell is computed independently of the AUC and reported beside it.
- **Plan floor.** E = the same sum with 1 replaced by Phase 2's weighted mean signed paired change in that cell's
  reach-and-clear probability (bank A, validated cells). Main estimate at the item 9 conversion (half the
  clear-to-win fraction); sensitivities undiscounted (the full fraction) and heavier (one quarter); the Ante 8 Boss is 1
  in all three. Deal-level intervals. E >= 0.363.
- **Missing data** (Sol B5): refused, unsupported, missing and unallocated mass is never dropped. E is reported with
  bounds obtained by setting every missing paired change to -1 and to +1. A rule stays unresolved ("incomplete
  coverage" or "reconstruction gap") when that unknown mass can change a gate.
- **Winner risk**, in win-rate points: W = 100 x (sum over triggered winners of weight x max(0, -change in the Ante 8
  Boss reach-and-clear)) / 3,000, counting every winner without a usable estimate as a full loss. The check fails when
  E - W < 0.363. Reported beside it: W from the scored winners only, and E - W minus the harm over matched non-winner
  clears (times their cell's conversion).
- **Direction**: bank B's sign of E must match bank A's, else E is not usable.
- **Status (item 9, Sol r3, verbatim):** "A class passes when both gates and the winner-risk check pass. A class fails
  only when adequate coverage establishes that its all-later-loss E_max is below the floor. Every other non-passing
  class is unresolved. Report the specific reason, including recurrence, unvalidated horizon, Phase 2 effect below the
  floor, winner risk, or incomplete coverage. A direct spent-deal pilot on horizon grounds is eligible only when
  exposure outside validated reach could close the remaining gap. If Phase 2 gives a usable E, add at most the ceiling
  from outside validated reach to that E when checking the gap. The winner-risk check still applies. Keep unmeasured
  effects outside validated reach out of the reported E." Here "class" reads as "candidate rule". Where E is
  unavailable, the row publishes the ceiling and the winner-risk bound and says whether exposure outside validated reach
  could plausibly close the gap, separately from whether the winner-risk check is cleared.

## 8. The rule table (item 12)

One class row with its two window rows (and the Phase 1-only early row): exposure by copy and cell; E_max within
validated reach and over all later cells; the Phase 2 effect by cell; E (main, undiscounted, heavier) with intervals
and missing-data bounds; W (bound and scored-only) and the winners at risk; the cash difference at the qualifying exit
(section 6.3); refused and unknown weight; status and reason; pilot cost. Beside the table: the number of rules tested
(26 plus 13 early rows) and the number passing (multiplicity, Opus should-fix 8); item 12's one-pilot rule and the
fresh-deal reservation check (983000-985999 after rechecking the ledger and shop26 Stage C's reservations).

## 9. Costs, machines, caps and disk

| Item | Mac | Linux | Source |
|---|---|---|---|
| Phase 1 replay, archive rate | 4.30 h (1.04 h after the 341 arrivals) | 17.59 h | 172,118 worker-s recomputed in `phase0_joins.out` D7; Mac x 1.08 / 12; Linux x 2.70 x 1.09 / 8 (the 1.09 is inherited and unsourced; the identity batch reprices it) |
| Identity on/off (60 games) | about 0.16 h | about 0.65 h | same rates |
| Recorder overhead | under 2% (inferred) | same | `phase0_code.md` C7 |
| Phase 1 forecast | about 4.5 h (cap 6) | about 18.3 h (cap 22) | |
| Phase 2 | set by D (section 6.6) | not planned | cap 6 Mac h |

- **Before any launch**, `scripts/machine.py` is printed and worker sizing recorded. Linux jobs run as systemd user
  units; Mac jobs use the established detached Mac launcher with an exit marker and a completion wake (Round 31's
  pattern). The heartbeat is armed before either launch.
- **Caps** (Sol B6): time in identity and production is logged per host, retries included; timing work counts against
  its phase's cap. The cap receipt is frozen after the paired identity reprice. The launcher stops dispatch and
  terminates in-flight work at the earlier of the hard cap and 1.5 x the revised forecast (item 10). The 1 GB cap
  applies cumulatively to outputs on each machine. If the Linux forecast passes 22 h, Phase 1 runs on the Mac or
  reports the shortfall. No cap rises without a reviewed amendment. A capped outcome is unresolved wherever incomplete
  coverage could change a gate. Extension to the other 500 deals only by item 10's written amendment, +/-30% criterion
  and time caps.
- **Machines.** The Mac when idle and on charge (AGENTS.md: pmset AC line in a mac-claim row; on battery ask Agam with a
  5-minute timer, else Linux), coordinated with the shop26 Stage C thread. Linux runs the on/off batch first.
- **Expected disk use.** Records about 21 KB gzip per game (Round 31 rate with the trace), about 35 MB; decision-state
  artifact 150-480 MB (`phase0_code.md` C7a: 4.6 KB gzip per full state, about 50-65 states per game plus about 9 RR78
  shelves, within-visit dedup); shelf, R and fate rows about 30 MB (inferred); identity outs under 25 MB; Phase 2
  outputs under 50 MB (inferred). Under 0.6 GB per machine beyond the job copy (cap 1 GB). Job copies per
  `notes/decisions/disk/move_home.md` (Mac APFS clone; Linux worktree). No training, so no checkpoints.
  `scripts/disk_report.py` before and after.

## 10. Stop rules, monitoring, recovery

- An identity mismatch (section 5 a or b) invalidates the pass; nothing is read. A coverage failure (5 c) stops that
  field; a blocked field never counts as zero exposure. A resume under different capture flags, models or list
  refuses. An `isolation_state` assert stops Phase 2. The Mac on battery pauses its job.
- Outputs resume per game (`--out`). The heartbeat (T3 `schedule_task` bound to this thread, about 2 h) is deleted at
  close.
- Close with "nothing to act on" only when every rule is failed; unresolved rules are published with their reasons
  (item 11).

## 11. Build (pstack poteto-mode), then a fresh Sol code review

Phase 1 build (`phase0_code.md` C8): `scripts/round32_capture.py` (capture object, rows, the two-part artifact
writer); `scripts/rust_scripted_shop.py` (Round 32 admission for exactly `sample.tsv`'s copy-deals, a `capture=None`
parameter at the C1 hook points, the post-reset hash; no rule-module change); `scripts/rust_shop_panel.py` (Round 32
route records, side files, resume refusal); `scripts/round32_dispatch.py` (Linux units, the Mac launcher, cap
enforcement); `scripts/round32_check.py` (archive replay, on/off comparator, coverage); `scripts/round32_rules.py`
(section 4's triggers, choices and the qualifying walk as pure functions of the public state; Phase 1 counts and
gates); `tests/test_round32.py`. Minimum tests: the admission refuses outside the list and the reserved ranges; reads
are neutral (`isolation_state` unchanged around every capture call); on/off identity on one fixture game with an RR78
reroll and an AO swap; coverage; the mask classes on a fixture shop; each resolver on fixtures; `tests/test_ao_rule.py`
with the new route constant. Pinned files stay unchanged (`tests/test_round30.py:147-156`).

Phase 2 build (after Phase 1, reviewed before it runs, frozen against section 6): the reconstruction map and its build
gate (6.1), V and the RR78 adapter with its 20-firing replay check (6.2), P32 and S32 (6.3), the AUC (6.4), the
allocator (6.5), the timing and D rule (6.6).

## 12. Disclosure: what was read before this freeze

From the two Phase 0 notes' "Files read" lists and the council notes:
- The Round 29 world's records for all 3,000 games (`archive/round29/out`): outcomes, loss cells, shop and pack action
  counts by ante and copy, cash, interest, timing, blind-entry boards (board fullness, Opus r1); and RR78's evaluation
  rows, which name the count of joker offers and the best-scored trade at each Ante 4-8 exit (a partial shelf read:
  joker offers only), plus `rr_seconds`.
- Round 31's pilot, smoke and shadow records (hand-phase snapshots; no shop shelves).
- Round 30's smoke voucher-slot rows (433 slots, 24 games, 980000 range) for the voucher legality check.
- Round 24's shop-exit snapshots (952000 range; 142 for sizes, 260 for the AO probe), with their shelves.
- Two Phase 0 probes of 6 and 5 engine steps on deal 980000, which read its first shop shelf.
- No shelf, offer or pack content of any Phase 1 game beyond the RR78 joker-offer counts above has been read. No
  rule's exposure has been measured.

## 13. Questions for plan council round 2

- **Q8 Treatment order.** Section 6.2 takes Opus's reading (the rule's action, then the baseline's first action if
  still legal and affordable). Sol r1 B2 had the rule's action instead of the baseline's action, with a direct exit
  for exit anchors. AGREE with 6.2, or replacement text.
- **Q9 Winner risk for mid-window rules.** Charging every triggered winner at the Ante 8 Boss and counting a winner
  outside the horizon as fully at risk (Sol B5) means a mid-window rule triggered in many winners fails the winner
  check by construction (about 1.67 points per 50 such winners; Opus should-fix 3), so it can be at best unresolved
  ("winner risk"). The plan keeps this and reports W from scored winners beside it. AGREE, or replacement text.
- **Q10 K12 under V.** K12's treatment proposes exit, which in Antes 4-8 runs RR78 (the baseline system's own exit),
  rather than Sol's "immediate AO and NextRound". AGREE, or replacement text.

- **Q11 Which rules get Phase 2 slots.** For a mid-window rule every triggered winner lies outside the horizon, so
  under section 7 its winner bound is known from Phase 1: W = (triggered winners) / 30 points (winners carry weight 1).
  A rule with provisional E_max - W < 0.363 cannot pass. The plan gives such a rule **no Phase 2 slots**: it is
  unresolved with reason "winner risk (outside the horizon)", and its slots go to the others. K12 and the four cash
  vouchers keep their slots, because the qualifying visit's V (RR78's rerolls and trades) can use the cash. AGREE, or
  replacement text.
- **Q12 AUC frame.** Pooled per target cell across passing rules (section 6.4), because a rule-by-cell frame of 600
  units split over several rules may hold under 10 per label. AGREE, or replacement text.

## 14. Changes in v2 (plan council round 1)

Both seats DISAGREE in r1 (`advisor/round32_plan_sol_r1.md`, `advisor/round32_plan_opus_r1.md`). Where they differed,
v2 takes the more complete text and lists the conflicts as Q8-Q10. An advisor-tool check of v2 added K13's no-joker
condition, V's precedence and replay rules, the RR78 adapter's frozen replay set and failure consequence, and Q11-Q12.
- Sol B1 (capture): decision-point keys, proposal vs resolved action, targeting constraints, sale values, accrued
  interest, tag packs, the "unknown" mask class, the coverage rules, quarantine (sections 2, 3.2, 3.3, 5).
- Sol B2 / Opus B1 (control and exit contract): the baseline's first action per point kind, offer fate as a
  retrospective label, one V for both arms with RR78 in the qualifying visit only, the RR78 adapter and its replay
  check (sections 2, 4.1, 6.2).
- Opus B2 (cash): the false "not zero by construction" sentence replaced (section 6.3).
- Sol B3 / Opus B3 (reconstruction and gaps): the reconstruction map for three shapes, the hidden-partition build gate,
  the seeded deck order, unscorable states and the missing-data bounds (sections 6.1, 7). Opus's 5% threshold is
  replaced by Sol's bounds rule, the stricter of the two.
- Sol B4 / Opus B4 (rule texts): T\*, preferred rank and suit, "fits T\*", U_T, K2's ranking, K4's single use, K13's
  named offer (first affordable joker in shelf order: R gives no ranking at a free slot), K12 as a threshold rule (4.2,
  4.3); Opus should-fix 4's voucher list L_V.
- Sol B5 (estimator): loss and clear units, quotas, winner ledger, target identity, AUC, timing, missing data,
  discounts (6.4-6.6, 7).
- Sol B6 (caps): the Mac launcher, per-host cap enforcement, the census-first prefix rule (3.1, 9).
- Should-fix taken: item 3's sentence; provisional Phase 1 ceiling; the item 12 columns and multiplicity count
  (section 8); conditional wording of the D6 bounds; full hashes printed; early Phase 1-only rows; hidden targets drawn
  from the analysis seed.
