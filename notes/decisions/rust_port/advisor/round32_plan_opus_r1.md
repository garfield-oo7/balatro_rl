DISAGREE

# Round 32 plan council, Opus seat, round 1

Written 24 Nov 2026 by the Opus seat (claude-opus-5-5, high) against `round32/plan_council_brief.md` and
`round32_plan.md` (DRAFT v1, branch `round32`, head e35f4d169). Read-only work: no code edits, no commits, no games.
Diagnostics ran on Linux under `nice -n 10 taskset -c 2-3`, with scripts in `/tmp/round32_plan_opus/` (`board.py`,
`rrsec.py`, `id30.py`) plus a rerun of `facts/rr_intermediate.py`.

**Why this note is stricter than my lever r3 note.** In the lever round I called gaps non-blocking when they ended in
"unresolved". A pre-registration is different. Item 6 requires the triggers and the qualifying walk frozen before
Phase 1 data. Item 8's control is binding text. A Phase 2 estimate made against the wrong control would be reported as
a number, not as "unresolved". The four items below meet that test. Everything else is should-fix.

## Blocking items

### B1. The control is set by the offer's fate, but the qualifying point is "the last point the trigger held" (sections 4 and 6; item 8)

Section 4 puts the qualifying point at "the last decision point at which that instance was on the shelf and the trigger
held". Section 6 then picks the control from the offer's fate: "NextRound when the instance was left at exit; one
reroll when it was rerolled away". These can be different points, and then the control is not the baseline's decision.

**Failure case.** A $10 voucher is on the shelf. At an Ante 6 network NextRound proposal (kind a) the cash is $37.
RR78 then rerolls twice down to $27, and the post-scripted exit (kind c) has $27. K11's trigger (cost <= cash - 25)
holds at (a) and fails at (c), so (a) is the qualifying point. The voucher was left at exit, so the plan's control is a
plain NextRound. That control keeps $10 the baseline spent and skips RR78's trade chance. Item 8 names this case:
"including downstream scripted behaviour after a network exit proposal". The pattern is common: at Antes 4-8 the median
cash is 37 before RR78 and 28 after, and 9,817 of 14,613 firings stop at the floor (`phase0_data.md` D3).

Packs and vouchers are never rerolled. `reroll_body` replaces only `shop_jokers` (jackdaw v0.2.3
`crates/jackdaw-core/src/shop.rs:208-225`). So K2, K5, K7, K9 and K11 always take the plan's "left at exit" control.

There is a second, smaller asymmetry. The treatment runs S32 on the visit's shelf, but a control whose action is
NextRound exits at once. On the few boards with a free slot, only the treatment can buy a joker there. (Boards are full
at 95.7-99.5% of Ante 4-8 blind entries; see B2.)

**Replacement text.** In section 4, replace the purchase-rules bullet with:

> - purchase rules (K1, K2, K4, K5, K7, K9, K11, K13): the offer instance named by the trigger left the shelf unbought.
>   A card-slot offer is rerolled away or left at exit. A pack or voucher is never rerolled (`reroll_body` replaces
>   only `shop_jokers`), so it is left at exit. The qualifying point is the last decision point at which that instance
>   was on the shelf and the trigger held. The **baseline's first action** at that point is:
>   - at a network decision (kind a), the network's action, where a NextRound proposal whose next blind is in RR78's
>     scope means "RR78 fires";
>   - at an RR78 post-reroll shelf (kind b), RR78's next step in that firing;
>   - at the post-scripted exit (kind c), NextRound.

In section 6, replace the paragraph from "**The two arms differ only by the rule's action.**" through "(Q7)." with:

> **The two arms differ only by the rule's action.** Both start from the sanitized public state at the qualifying
> point, with the same analysis seed. Both use the same rest-of-visit policy V.
> - **Control**: the baseline's first action (section 4), then V.
> - **Treatment**: the rule's action with its pick/use rule, then the baseline's first action if it is still legal and
>   affordable, then V. Two rules replace the first action instead of preceding it: in an opened-pack rule the rule's
>   pick replaces the baseline's pick or skip, and in K12 the exit proposal replaces the baseline's Reroll or BuyCard.
> - **V (rest of the qualifying visit, the same in both arms)** depends on the first action:
>   - after a non-exit network action (a buy, a sell, a reroll, a pack open, a use): S32 on the shelf the arm faces,
>     then the exit sequence;
>   - when the first action is itself part of the exit (a NextRound proposal in RR78's scope, or RR78's next step at
>     a kind (b) point): only the rest of that exit sequence, with no S32;
>   - at a kind (c) point: NextRound only, with AO v1 re-run first if the treatment changed the board.
>
>   The **exit sequence** is RR78 (rule R with the frozen rr78 config, floor, cap and stop rules) if the next blind is
>   in RR78's scope (Antes 4-8), then AO v1, then NextRound. RR78 fires at most once per arm in the qualifying visit. At
>   a kind (b) point the firing continues from the arm's own state and keeps its reroll count.
> - **RR78 on a bare `Game`** is a Phase 2 deliverable. `fire_rr` takes the env stack today
>   (`replacement_rule.py:1487-1510`), while `evaluate` works on a snapshot dict. The adapter must run `evaluate` and
>   RR78's stop rules on a bare `Game`, with its steps taken as engine actions. Before Phase 2 uses it, it must
>   reproduce 20 recorded RR78 firings from captured kind (a) states. These replays start from the full captured state
>   with the hidden part loaded, for this check only and never as a scorer input. They must give the same actions and
>   the same post-step hashes. If the check fails, the states whose exit sequence includes RR78 (a kind (a) point in
>   RR78's scope or a kind (b) point) are scored without RR78 and marked. E is not usable for a rule when those states
>   hold more than 5% of its sampled loss weight or of its sampled winner weight. Its status is then unresolved, with
>   the reason "control lacks RR78", and its estimate without RR78 is reported only as a sensitivity.
> - **Later shops** follow P32 unchanged: S32, AO v1, no RR78.
> - **Cost (inferred).** Round 29 spent 0.30 Mac seconds per RR78 firing (0.15 s per R evaluation) in the live env:
>   `rr_seconds` 4,358 s over 14,613 firings in the 1,655 sample games. That is about 3% of game time. One firing per
>   arm per draw adds roughly 0.3 s x 4 x D per state. The first-20 timing sets D as written. No cap changes.

This reads item 8's "a purchase before a ... reroll" as "the purchase, then the same reroll". The plan read it as "the
purchase instead of the reroll". Both readings fit the words. The reading above is the one under which the arms differ
only by the rule's action. If the council prefers the plan's reading, the frozen text must say so, and V must still be
the same in both arms.

### B2. The plan's "not zero by construction" claim for cash rules is wrong as written (section 6, P32; brief Q4)

Section 6 says: "S32 spends money, so rules that move cash (K11's economy vouchers, K12) are not zero by construction
(Q4)." S32 spends only on a joker for a free slot. In the 1,655 sample games, the board at blind entry is full (5
slots, plus one per Negative joker on the board) at 95.7% of Ante 4 entries, 98.1% at Ante 5, 98.7% at Ante 6, 98.9% at
Ante 7 and 99.5% at Ante 8 (`board.py`, from `blinds.entry_board`; 14,613 Ante 4-8 blind entries). After the
qualifying visit, cash therefore has almost no use under P32. K12 and the cash vouchers are close to zero by
construction outside that one visit. Purchase rules carry the mirror bias: what they spend costs almost nothing later.

**Why this blocks.** It meets a different test from the preamble's. K12 with an E near zero ends unresolved under
either text, and only the reason changes. But brief question 4 asks whether any rule is zero by construction. The
frozen text would answer "no" in a sentence that the count above contradicts. The next council would then read a low E
for K11 or K12 as a measured small effect.

**Replacement text.** In section 6, replace the sentence above with:

> S32 turns cash into play only by buying a joker into a free slot. In the sample the board is full at 95.7-99.5% of
> Ante 4-8 blind entries. So after the qualifying visit, cash kept or saved has almost no use under P32. For a rule
> whose main effect is cash at later shops (K12; K11 when the voucher is Seed Money, Reroll Surplus, Clearance Sale or
> Overstock), E counts only what the qualifying visit's V does with that cash (RR78's rerolls and trades). If its E is
> below the floor, the reason reported is "P32 cannot value cash after the qualifying visit". The rule table reports
> each rule's mean cash difference between the arms at the qualifying visit's exit beside E.

### B3. Item 4's "unscorable classes and reconstruction gaps carry into the gates" is missing (sections 6 and 7)

The plan says only "refusals and missing values are counted". It has no rule that turns them into a status. One known
gap already hits two rules:
- An opened Arcana or Spectral pack deals a hand (jackdaw v0.2.3 `crates/jackdaw-core/src/packs.rs:194`).
- Round 24's `sanitize` refuses any state whose hand is not empty: `round24_clear.py:48` calls
  `replacement_rule.invariant_failures` (`replacement_rule.py:234-239`).
- So every K6 and K10 qualifying point, and any decision taken inside such a pack, would raise `Unsupported` under
  the section 2 construction (code read, not run).
- A second, related gap affects K5 and K9. The engine deals a pack's hand in deck order with no shuffle
  (`packs.rs:333-336`, `flow.rs:152-180`). The only deck shuffle is at a new round (`flow.rs:120-124`). The sanitized
  deck is the pool sorted by public key (`pillar_pool`). So a pack opened inside the continuation would deal the same
  sorted hand in every draw (code read, not run).

**Replacement text.** In section 6, after "refusals and missing values are counted.", add:

> A refused or missing state is never dropped. This covers a state the sanitizer or the engine refuses, a continuation
> that raises `Unsupported`, and a missing value. Its weight is reported per rule and stratum. E is not usable, with
> status unresolved and reason "reconstruction gap", when refused or missing states hold more than 5% of the rule's
> sampled loss weight or of its sampled winner weight. Below 5%, E counts each refused loss state at a change of 0, and
> W counts each refused winner as lost. A pack-opening state with a dealt hand (an Arcana or Spectral pack) needs its
> own sanitizer: the dealt hand kept as public, the deck set to the public pool minus the hand, and the fresh RNG. The
> Phase 2 build tests it on a fixture. Without it, K6 and K10 are unresolved for this reason. Before either arm acts,
> every Phase 2 state's deck is put in an order drawn from the analysis seed, the same order in both arms. A pack hand
> is dealt in deck order with no shuffle, so without this step the sorted public pool would give the same hand in
> every draw. Phase 1 reports, per rule, the share of its qualifying points whose public part the scorer loader
> refuses.

### B4. Two triggers are not defined well enough to freeze (section 4; item 6)

- **K8's trigger, "such a card", points to K7's "whose rank or suit fits T*".** "Fits" is not defined for any hand
  type. Item 6 requires the trigger frozen before Phase 1 data.
- **K13 names no instance**, but the qualifying walk keys on "the offer instance named by the trigger". The action's
  "R's estimator ranks first" cannot name the instance in Phase 1.

**Replacement text.** In section 4, replace the K7 pick rule with the text below, and let K8's trigger read "an opened
Standard pack holds a K7 card":

> K7 card: a playing card with an enhancement, a seal or an edition, whose rank is the public pool's most common rank
> (ties: the higher rank) when T* is High Card, Pair, Two Pair, Three of a Kind, Full House, Four of a Kind or Five of a
> Kind; whose suit is the pool's most common suit (ties: the engine's suit order) when T* is Flush, Straight Flush,
> Flush House or Flush Five; any such card when T* is Straight. K7 picks the first K7 card in pack order; else skip.

Replace the K13 row's trigger with:

> A joker slot is free, and at least one affordable joker is on the shelf. The named instances are every affordable
> joker on the shelf at that point. The rule qualifies at a point where the trigger holds and the baseline's action
> neither buys a joker nor picks one from a pack. The qualifying point is the last such point in the visit. Action
> (Phase 2 only): buy the affordable joker that R's estimator ranks first.

## Should-fix (not blocking)

1. **Clear-state target cell (section 6, sampling and AUC).** A loss state's target is its loss cell. A clear state's
   target is undefined. Add: "A clear state's target for W and the matched comparison is the last Boss within its
   horizon, so a harm anywhere on the path counts. For the AUC of target cell c, the clear states are the sampled clear
   states whose game cleared c within the horizon of its first actionable decision."
2. **Stratum minimums against the quota.** With 600 + 600 split over many passing rules, min(available, 5) per stratum
   (3 copies x up to 6 cells) can exceed a rule's quota. Say which wins. My suggestion: the quota wins, and strata are
   filled in hash order of the stratum key down to 1 each.
3. **Winner coverage (item 8).** A late-window rule can be triggered in most of the 105 winners, so a small clear quota
   leaves many unscored winners. Each one counted as lost makes the winner check fail by construction (50 unscored
   winners = 1.67 points). Add: "Triggered winners are scored first within each rule's clear quota, in hash order,
   stratified by copy. Beside the item 8 bound, report W estimated from the scored winners (weight over inclusion
   probability)." The check keeps the bound as written.
4. **K11 voucher list (Q6).** Hieroglyph and Petroglyph move the ante back by one (`vouchers.rs:98-108`), which makes
   "the same blind" undefined for the credit. Director's Cut acts through RerollBoss, which the table skips
   (`compat_env.py:57`) and P32 never takes. Blank does nothing. Restrict K11's action to a frozen list: Grabber,
   Wasteful, Paint Brush, Crystal Ball, Seed Money, Reroll Surplus, Clearance Sale, Overstock, Telescope, Planet
   Merchant, Tarot Merchant, Hone, Magic Trick. Never Hieroglyph, Petroglyph, Director's Cut or Blank. Report the list's
   share of K11's exposure.
5. **Hidden targets (Q5).** `from_dict` needs some value for `idol_card`, `mail_card`, `ancient_card` and `castle_card`
   when the joker is not held. Say what it gets: a draw from the analysis RNG with a named seed suffix, never the
   captured value.
6. **Item 12's row.** Section 7 or a new section should list the rule-table columns: exposure by copy and cell, E_max
   within validated reach and over all later cells, Phase 2 effect, E (undiscounted and x 0.5), W and the winners at
   risk, status and reason, refused weight, and pilot cost.
7. **The Phase 1 gate after the AUC.** Say that E_max within reach is recomputed on validated reach once the AUC drops
   target cells, and that a rule which then falls below the floor is unresolved with reason "unvalidated horizon".
8. **Multiplicity.** 26 rules face one floor. Report the count of rules tested and the count passing next to the table,
   so the next council reads a pass against it.
9. **Non-winner clears.** The harm over matched non-winner clears, times their cell's conversion, is only reported.
   Report E - W - that harm as a sensitivity beside the check.
10. **Early-window rows (optional).** Antes 1-3 have no rows, so item 7's deck-building classes have no row for their
    early exposure. A Phase 1-only row per class for Antes 2-3 would cost nothing in Phase 2. It would read unresolved
    with reason "unvalidated horizon" and show the next council the exposure.

11. **Item 3's cell sentence.** Section 7 says "sum over losing cells within reach" but does not restate item 3's
    bold sentence. Add: "The sums run over every blind cell with losses (for example Ante 8 Big and Ante 8 Small), not
    only the named cells." `phase0_data.md` D6 already computes it that way.

## Lever-decision items carried (brief question 2)

I checked each item against the plan text.
- **Carried:** item 1 (sections 0 and 2); item 2 (3.1: the list, the 2,969 weights over 3,000, 1,000 / k on a prefix,
  the 2.0236 sensitivity, the deal bootstrap); item 5 (section 5 a, b and c, with Mac repeat before Mac production);
  item 7 (the K1-K13 order; joker trades reported against R's headroom in 3.4); item 9 (the formulas and the status
  text verbatim in section 7); item 10 (run order in 3.1; caps, repricing, extension and the Mac power rule in
  section 8); item 11 (section 9).
- **Carried with gaps:** item 3 (should-fix 11); item 4 (all fields in 3.2 and the public / hidden split, but not
  "carry into the gates": B3); item 6 (frozen triggers and an ante condition, but K7/K8 and K13 are not defined: B4);
  item 8 (AUC per target, the caps, weights, winner bound, first 20 timed, `isolation_state`, but the control and the
  cash claim: B1, B2); item 12 (the row fields: should-fix 6).

## Answers to the plan's questions

- **Q1 Windows. AGREE.** Two windows per class, as separate rows that are not added together. Item 12's "one row per
  class" is met by one class row that carries both window rows, with no class-level sum. The pilot still picks one
  rule. See should-fix 8 on multiplicity.
- **Q2 Qualifying decision. Replacement:** B1's section 4 text, which keeps "the last point at which the trigger held"
  and adds the baseline's first action per point kind. B4 covers K13's instances. "Appears in a copy" meaning the rule
  qualified: AGREE.
- **Q3 Unopened packs. AGREE.** The analysis RNG draws the contents inside the sanitized continuation. That is
  deal-independent, and it is the only way to keep unopened contents out of the inputs. One condition: an Arcana or
  Spectral pack opened inside the continuation deals its hand from the deck in order, so the deck must first be put
  in an order drawn from the analysis seed (B3). Opened-pack qualifying points are also in B3.
- **Q4 Phase 2 policy. Replacement** for the arms and the rest of the visit: B1's V, with RR78 only in the qualifying
  visit. P32's later shops: AGREE as written, with B2's sentence replacing the cash claim. D from the first 20 timed
  states: AGREE. The equal 600 + 600 split: AGREE, with should-fix 2. Winner coverage: should-fix 3.
- **Q5 Hidden fields. AGREE**, plus should-fix 5. The four targets are public only while their joker is held.
  `sets.used_jokers` and the pool flags can be public continuation inputs, never trigger inputs (inferred: they record
  jokers shown on public shelves, packs and boards). I suggest the build add one coverage check: every key in
  `used_jokers` appeared on a captured public shelf, pack or board of that game.
- **Q6 Rule texts. AGREE** for K1-K6, K9, K10 and K12, L_T, L_S and U_T. U_T for a Tarot used inside a pack should name
  the dealt hand's cards, which Phase 2 may fill in. **Replacement** for K7 and K8 and for K13 (B4). K11's action list
  is should-fix 4. No class is missing for this pass.
- **Q7 The rest of the visit. Replacement:** B1's arms and V. The baseline's later network steps cannot be replayed
  under the fresh RNG, so S32 standing in for them in both arms is right. RR78 is a public rule that can run on the
  fresh shelves, and item 8 requires the downstream scripted behaviour after an exit proposal. So V keeps RR78 and AO
  in the qualifying visit.

## Premises verified

1. **The trace covers RR78, R and AO helper steps** (code read). `scripted_trace` is at `rust_scripted_shop.py:1801-1805`.
   `scripted_trace(trace, q_fired.trace, steps)` is at `:2064-2065`, and `scripted_trace(trace, fired.trace, steps)`
   is at `:2137-2138`. The main-step entry `trace.append((steps, int(a), state_hash()))` is at `:2251-2252`. I did not
   rerun G1's 1,772-record check.
2. **6,416 intermediate RR78 shelves** (rerun). `facts/rr_intermediate.py` on `lists/sample.tsv` gives 14,973 RR78
   rerolls, 8,557 firings with a reroll, and 6,416 intermediate shelves (Antes 4-8: 2,517 / 1,695 / 1,192 / 644 / 368).
3. **D6 bounds** (arithmetic). These use the weighted by-cell counts (`phase0_joins.out:742-743`) and D2's world
   conversions. A = 4: 100/3,000 x (2 x 0.0195 + 34 x 0.020 + 168 x 0.021 + 20 x 0.0215 + 100 x 0.0225 + 478 x 0.028)
   = 0.677, against the stated 0.675. A = 7: 100/3,000 x (32 x 0.055 + 240 x 0.074 + 310 x 0.137 + 8 x 0.139 + 36 x
   0.154 + 236) = 10.15, against 10.159. Both match within rounding of the conversions.
4. **Targeted Tarots have no shop table entries** (code read). In `compat_env.py:309-321`, a consumable that needs
   card targets gets entries only from `_card_actions` over `card_mask`'s legal cards (`:97-104`). With an empty hand,
   the count of combinations of size 1 or more is 0, so no entry appears. This is still inferred until the build's
   fixture confirms it, as the plan says.
5. **Round 24 sanitizer** (code read). `round24_clear.py:46-53` refuses a base when `invariant_failures` is non-empty,
   sets `areas.deck` to `pillar_pool(pool_of(s))`, and reseeds `rng` and `run.seed`. It also refuses any state with a
   non-empty hand (B3).
6. **RedeemVoucher never taken** (output read). `phase0_joins.out:722` shows 0 shop and pack events. I relied on G3
   for its legality and did not rerun it.
7. **Reroll scope** (engine read). `shop.rs:208-225` removes and refills only `ShopJokers`.
8. **Arcana and Spectral packs deal a hand** (engine read): `packs.rs:194`, and `legal.rs:114` and `:128`.
9. **Board fullness** (computed, `board.py`): as in B2.
10. **RR78 cost** (computed, `rrsec.py`): 0.15 s per evaluation and 0.30 s per firing on the Mac in the live env.
    For a bare `Game` this is inferred.
11. **Lists** (computed). `sample.tsv` sha256 is 42037e3a...f41a and `identity30.tsv` is ae6d7371...d156, both as
    stated. The 30 identity games include 4 Arcana and 1 Spectral pack opens (`id30.py`), so the on/off batch covers
    capture reads with a dealt hand.

RECOMMENDATION: Do not freeze v1; fold in B1 (baseline first action per point kind and one rest-of-visit V for both arms, RR78 in the qualifying visit only), B2 (corrected cash sentence), B3 (refusal-to-status rule, dealt-hand sanitizer, seeded deck order) and B4 (K7/K8 and K13 trigger texts) with should-fix 1-7 and 11, then run round 2.
