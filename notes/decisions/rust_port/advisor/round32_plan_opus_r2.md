DISAGREE

# Round 32 plan council, Opus seat, round 2

Written 24 Nov 2026 by the Opus seat (claude-opus-5-5, high) against `round32/plan_council_brief_r2.md` and
`round32_plan.md` (DRAFT v2, branch `round32`, head 5f7e13220). Read-only: no code edits, no commits, no games.
Diagnostics ran on Linux under `nice -n 10 taskset -c 2-3`, scripts in `/tmp/round32_plan_opus_r2/`
(`r_raw_vs_san.py`, `r_seed.py`, `r_scored.py`, `r_sell.py`, `r_sell2.py`).

All four of my round 1 blocking items are resolved. Four new items block. Each one is a v2 delta and fits a category
in the brief's task 4: an ambiguity in the arms (N1), a rule that is zero by construction without saying so (N2), and
an arm asymmetry (N3). N4 is an allocation rule that is contradictory and appears only in section 13. Each item has
replacement text that can be pasted in. N1's ambiguity comes partly from my own round 1 B1 text ("then the baseline's
first action if it is still legal and affordable").

## 1. My round 1 blocking items

- **B1 (control and V): RESOLVED.** Section 2 defines the baseline's first action per point kind. Section 4.1 makes
  fate a retrospective label. Section 6.2 gives one V with RR78 only in the qualifying visit, plus the adapter and its
  frozen replay set. One remaining ambiguity, about how an RR78 first action is executed, is new item N1.
- **B2 (cash sentence): RESOLVED.** Section 6.3 carries it in substance and adds the cash-difference column.
- **B3 (gaps to status): RESOLVED.** The missing-data bounds in section 7 (each missing paired change set to -1 and
  to +1; unresolved when the unknown mass can change a gate) are stricter than my 5% rule. Section 6.1 carries the
  dealt-hand reconstruction for both pack shapes and the seeded deck order. Section 6.5 counts a refused winner as
  fully at risk.
- **B4 (K7/K8 and K13 triggers): RESOLVED.** Section 4.2 defines "fits T\*" for every hand type, K8's trigger names a
  K7 card, and K13 names its offer and carries the condition that the baseline buys or picks no joker at that point.
  New item N2 is a separate problem: under V, K13 is zero by construction at some points.

## 2. New blocking items

### N1. An RR78 first action is both "replayed" and "recomputed", and R's seed is unstated (section 6.2; ambiguity)

At a kind (b) point, section 2 sets the baseline's first action to "RR78's next resolved step in that firing". Section
6.2 then says two things that conflict:
- "Only the control's first action is the recorded one, replayed by entity and target identity";
- "At a kind (b) point, RR78's next step is recomputed by the adapter from the arm's state".

The treatment arm adds a third reading: "then the baseline's first action if it is still legal and affordable". At a
kind (b) point that is the recorded RR78 step. Take a treatment that buys a $10 voucher at $37. A recorded $5 reroll
is still legal and affordable, so the treatment takes it and goes below RR78's floor. RR78 itself would stop there:
`reroll_stop` requires `dollars - price >= max(25, interest_cap)` (`replacement_rule.py:1389-1399`). The two readings
give different treatment arms at a frequent anchor kind. A card-slot offer that RR78 rerolled away (K1, K4) anchors
at a kind (a) NextRound or a kind (b) point, and so can an offer whose trigger stops holding as RR78 spends (K11's
`cost <= cash - 25`).

The seed is the second gap. R's estimator is seeded `deal x 100 + visit` (`replacement_rule.py:281-282`). Its pool is
order-free: `pool_of` sorts by public key (`:213-225`). A recomputed step reproduces the recorded one only when the
adapter passes the recorded deal and visit. v2 does not say which seed the adapter uses. The 20-firing check loads the
hidden part, so it also does not show that the reconstructed public state reproduces R's first evaluation. I ran
that comparison on 87 Round 24 exits (premise 2). With the recorded seed, raw and reconstructed states gave identical
R results in 87 of 87. With the seed shifted by 7 deals, 35 of 87 results changed, and the chosen or best pair
changed in 4. So the seed decides whether the control reproduces the baseline.

**Replacement text.** In section 6.2, replace the Treatment bullet's first sentence with:

> - **Treatment**: the rule's action with its pick/use rule, then the baseline's first action (a network action only
>   if it is still legal and affordable; an RR78 action as computed under "What is replayed"), then V.

Replace the "What is replayed" bullet with:

> - **What is replayed.** A network first action is replayed by entity and target identity (`sort_id`s). This is any
>   kind (a) action except a NextRound proposal in RR78's scope. An **RR78 first action** is never replayed. It is
>   "RR78 fires" at a kind (a) NextRound proposal in scope, or "RR78 continues its firing" at a kind (b) point. In both
>   arms the adapter computes it from the arm's own state: the arm's cash, floor (max(25, interest_cap)), reroll
>   count and stop rules. The treatment never takes a recorded RR78 step that RR78's rules refuse in the treatment's
>   state. Every later step in both arms, including the later RR78 steps in V, is computed on the arm's own
>   reconstructed state: RR78 by the adapter, AO v1 by its order function, S32 and P32 by their rules. At a kind (c)
>   point the first action, NextRound, is executed, not replayed, as the last step of the visit.
> - **R's estimator seed** in the adapter is the one live play used: `deal x 100 + visit` of the recorded game and the
>   qualifying visit (`replacement_rule.py:281-282`). It seeds only R's own hand sampling from the order-free public
>   pool (`pool_of`, `:213-225`). It reads no engine RNG, deck order or future shelf, so it is policy randomness, not a
>   game input. With it, the control's RR78 at the recorded shelf makes the recorded decision.

Add to the RR78-on-a-bare-`Game` bullet, after "the same actions and the same post-step hashes":

> The same 20 firings are also run from the reconstructed public state (section 6.1). Each must give the same first R
> evaluation (outcome, eligible pairs, chosen pair) and the same first stop or step, with `gate_j`, `owns_stone` and
> the sellable set read from the reconstructed `Game`. If this second check fails, the consequence is the same as for
> the first: every state whose first action is an RR78 action is unscorable, with reason "control lacks RR78".

### N2. K13 is zero by construction wherever V runs S32 in the qualifying visit (sections 4.3, 6.2; zero by construction)

S32's purchase rule is K13's action word for word: "while a joker slot is free, buy the first affordable joker in
displayed shelf order" (6.3), against K13's "the first affordable legal joker in displayed shelf order" (4.3). At a
kind (a) point whose first action is not an exit, V runs "S32 on the shelf the arm faces" in both arms. Two cases:
- **The first action is a purchase.** The network buys a Planet. Control: Planet, then S32 buys the named joker.
  Treatment: the named joker, then the Planet. When the cash covers both purchases, both arms end in the same state,
  so the change is 0.
- **The first action is a network reroll.** The control rerolls, then S32 fills the slot from the new shelf. K13 then
  measures joker X against a random joker, not buying against not buying. In the archive the named joker was never
  bought.

K13's exposure has not been measured, so I do not know how often these anchors occur. But a K13 offer can leave the
shelf by a reroll only through a network reroll. At a free slot R returns `free_slot` before it builds any pair
(`replacement_rule.py:459`), and `fire_rr` then stops with "outcome" (`:1526-1527`), so RR78 never rerolls with a free
slot. Sol's round 1 B2 raised S32 buying K13's joker for an exit control. v2 removed S32 after an exit first action,
which settles that case, but S32 still runs after a non-exit first action. A K13 E
below the floor would be reported as "Phase 2 effect below the floor", a measured small effect, when it is partly
built in.

**Replacement text (primary).** Append to K13's trigger cell in section 4.3:

> ...; and only in a visit that the baseline leaves with a joker slot still free (a retrospective label, like an
> offer's fate; it never enters a trigger).

Add to section 6.2, after the V bullets:

> - **K13's qualifying visit.** In both arms, S32 in V buys no joker in the qualifying visit, so V there is the exit
>   sequence alone. Later shops run S32 unchanged.

Both halves are needed. With "no joker in V" alone, a visit where the baseline later filled the slot with another
joker would give a control with fewer jokers than the baseline had. That biases E upward, which is the direction that
can produce a false pass. The retrospective condition removes those visits.

**Acceptable minimum for round 3** (disclosure, which biases toward zero): add to section 6.2:

> - **K13 under V.** At a kind (a) point whose first action is not an exit, V's S32 can buy the named joker, or
>   another, in the control. There K13's E is zero by construction or measures only which joker fills the slot. The
>   row reports the share of K13's sampled loss weight and winner weight at such points. A K13 E below the floor
>   carries the reason "control fills the slot (S32)", not "Phase 2 effect below the floor".

### N3. K12's treatment runs S32 before its exit (sections 4.3, 6.2, Q10; arm asymmetry)

V is "keyed to the point kind and the baseline's first action, in both arms". K12's baseline first action is a network
Reroll or BuyCard at kind (a). That falls under "kind (a), any other first action: S32 on the shelf the arm faces,
then the exit sequence". So the K12 treatment proposes exit and then runs S32. With a free slot, S32 can buy a joker
and cross $25, which is the exact action K12 forbids. If the displaced BuyCard was a joker into a free slot, S32 can
buy the same joker back. Section 13 Q10 ("proposes exit, which in Antes 4-8 runs RR78") assumes no S32, and Sol's round
1 B2 asked for no S32. The exit sequence alone keeps K12's line: RR78 rerolls keep cash at or above
`max(25, interest_cap)` (`:1398`), and an R trade keeps `a >= reserve = 25` (`:94`, `:384`). Only S32 can break it.

**Replacement text.** Add to section 6.2, after the V bullets:

> - **K12** is the one rule whose treatment V is keyed to its own action, not to the baseline's first action. Its exit
>   proposal is followed by the exit sequence alone (RR78 if the next blind is in Antes 4-8, AO v1, NextRound), with no
>   S32. The control keeps the V keyed to its Reroll or BuyCard: S32 on the shelf it faces, then the exit sequence.

### N4. The no-slot rule is only in section 13, and its exception contradicts it (sections 6.5, 13 Q11)

Section 6.5 still reads "each passing rule gets an equal share of each cap". Q11's rule, no slots when provisional
E_max - W < 0.363, appears only as a question. Its exception, "K12 and the four cash vouchers keep their slots", has
two problems:
- It contradicts "cannot pass". E <= E_max always, so a rule with E_max - W < 0.363 cannot pass whatever V does with
  the cash.
- The four cash vouchers are not a rule. They belong to K11's L_V, so the exception gives no allocation that can be
  executed.

If the exception were kept, it would move slots to rules that cannot pass and shift every other rule's inclusion
probabilities.

**Replacement text.** In section 6.5, insert before the Caps bullet:

> - **Which rules get slots (Q11).** A rule gets Phase 2 slots only when it passes the Phase 1 gate and its provisional
>   E_max (section 7) minus W_1 is at least 0.363.
>   - W_1 = 100 x (the triggered winners whose horizon does not include the Ante 8 Boss, plus those whose first
>     actionable decision is unknown) / 3,000 points. Winners carry weight 1, so each counts 1/30 point.
>   - Each such winner has no usable Ante 8 Boss estimate, so section 7 counts it as fully at risk whatever Phase 2
>     finds. Since E <= provisional E_max, such a rule cannot pass.
>   - A rule that fails this test is unresolved, with reason "winner risk (outside the horizon)". Its row reports
>     E_max, W_1 and its triggered winners, and its slots go to the other rules.
>   - The test applies to every rule, K11 and K12 included. W_1 is computed from Phase 1 records and logged before any
>     allocation.

In the Caps bullet, replace "each passing rule gets an equal share of each cap" with "each rule with slots gets an
equal share of each cap". In section 13 Q11, delete the sentence beginning "K12 and the four cash vouchers keep their
slots". Section 6.3 already covers what P32 cannot value. Do not word it as "every mid-window rule is excluded". From
D6's horizon bounds, the number of triggered winners a rule can carry before W_1 decides is (E_max - 0.363) x 30:
about 9 for a first action at Ante 4, 47 at Ante 5 and 93 at Ante 6. Phase 1 decides which mid rules keep their slots.

## 3. The other seat's items as v2 took them

- **Sol B1 (capture), B3 (reconstruction), B5 (estimator), B6 (caps): no new blocking objection.** Sections 2, 3.2,
  3.3, 5, 6.1 and 6.4-6.6 carry them as written. The 6.5 allocator keeps Sol's integer quotas, the stratum cycle and
  the hash key with target and label.
- **Sol B2 (control and exit contract):** Opus B1's V replaced it, and I accept that for the general case. Two of
  Sol's specific points still matter in part: S32 buying K13's joker in the control, which v2 settled for exit first
  actions but not for non-exit ones (N2), and a direct exit
  with no S32 for K12 (N3). Sol's "rule action instead of the displaced action" is Q8. I keep my reading there (below).
- **Sol B4 (rule texts): no new blocking objection.** Should-fix 6 notes that L_V's upgraded tiers cannot appear in
  Phase 1.

## 4. Should-fix (not blocking)

1. **Kind (c) order.** At kind (c) the treatment reads "rule action, then the baseline's first action (NextRound),
   then V", and V's kind (c) bullet ends in NextRound. Say: "At a kind (c) point the baseline's first action,
   NextRound, is taken last, after the rule's action, the opened pack's remaining picks and AO v1."
2. **Replay set coverage.** Among the 20 frozen firings, include at least one firing for each RR78 stop reason that
   occurs in the accepted Phase 1 games (swap, floor, cap5, cash_joker, outcome). Replace the last of the first 15 in
   run order as needed, and log the substitution.
3. **Run the adapter check early.** The adapter is a single point of failure, and its check needs only captured kind
   (a) states. Run both checks from N1 as the first Phase 2 build step, as soon as the 20 firings exist in accepted
   games, before Phase 1 ends.
4. **Q9 label.** Where W comes from winners outside the horizon, the row should say "triggered winners not scored
   (horizon)" next to the number. This tells the next council that the figure is a count, not a measured harm.
5. **Q12 pooling.** A game that enters a target cell's pooled AUC frame through several rules should count once. Use
   one unit per (copy, deal, target, label), the first rule in rule-id order, or weights divided by the number of
   rules that contribute it.
6. **L_V upgraded tiers.** The baseline never redeems a voucher (G3), so an upgraded tier is never offered in a Phase
   1 game. "And their upgraded tiers when offered" is empty in Phase 1. Say so, or drop it.
7. **Early rows' status.** Section 3.4 presets "unresolved". Apply item 9's rule: "failed" when adequate coverage
   shows the all-later E_max is below the floor, otherwise "unresolved: unvalidated horizon".
8. **The `r_bare.py` statement in section 6.2.** The probe passed an empty `sellable` list (premise 2), so it
   exercised only R's early returns and the no-eligible-pair path, never the estimator. Correct the sentence: "with
   `sellable` from `SellCard(area='jokers')`, 35 of 87 states reached the estimator with 0 errors, and raw and
   reconstructed states gave the same results under the recorded seed". The adapter build must read sellable jokers
   from `SellCard` on the bare `Game`, and a test should check that the list is non-empty on a full board.

## 5. Q8-Q12

- **Q8 Treatment order: AGREE** with section 6.2 as amended by N1, so that an RR78 first action is computed in the
  treatment, never replayed. The arms then differ only by the rule's action. Item 8's "a control that rerolls and can
  spend its remaining cash" holds, because RR78's rerolls and R's trades in V spend it.
- **Q9 Winner risk for mid-window rules: AGREE.** The 1.67 points per 50 winners is right (50 / 30). The bound is the
  only valid choice: scoring a winner's Ante 8 Boss from an Ante 4-6 state under P32 would use an unvalidated
  estimator and bias W toward 0. Add should-fix 4.
- **Q10 K12 under V: replacement text in N3.** I agree that the exit runs RR78, the baseline's own exit, as item 8
  requires. RR78 keeps cash at or above $25 by its own rules, so K12's line holds. S32 must not run first.
- **Q11 Which rules get slots: replacement text in N4.** The logic is right (E <= E_max, W >= W_1). Move it into
  section 6.5 and drop the K12 / cash-voucher exception.
- **Q12 AUC frame: AGREE.** Pooling per target cell satisfies item 8's "for that target": the control arm is the
  baseline's decision plus the same V and P32 in every rule. Add should-fix 5.

## 6. Premises verified

1. **R's seed and pool** (code read). `Estimator.__init__` seeds `deal x 100 + visit` (`replacement_rule.py:281-282`).
   `_setup` draws index permutations of `pool_of(d)` (`:296-302`). `pool_of` sorts the deck, hand and discard by
   public key and reassigns sort ids (`:213-225`), so R's draws do not depend on deck order.
2. **R on raw versus reconstructed states** (run, `r_sell2.py`), on the 87 Round 24 shop-exit states of
   `facts/r_bare.py`.
   - **The probe's sellable list is empty.** `r_bare.py` builds `sellable` from actions named `SellJoker`. On a bare
     `Game` the action is `SellCard(area='jokers', card_index=i)` (`r_sell.py`: 435 SellCard and no SellJoker among
     the legal actions). Every state therefore had an empty list and 0 legal pairs, so all 67 no_pass results came from
     the no-eligible-pair return. My first comparison (`r_raw_vs_san.py`, `r_scored.py`) copied that harness and was
     vacuous in the same way.
   - **With `sellable` taken from `SellCard(area='jokers')`:** 435 sellable jokers, 461 legal pairs and 35 states that
     reached the estimator (62 no_pass, 15 no_offer, 5 free_slot, 5 swap).
   - With the recorded deal and visit, raw and reconstructed (`round24_clear.sanitize`) states gave identical results
     in 87 of 87: outcome, chosen pair, passing count and every scored pair's mean.
   - With the seed shifted by 7 deals, 35 of 87 results changed and the chosen or best pair changed in 4. This is the
     run evidence for N1.
3. **RR78's floor and R's reserve** (code read). `reroll_stop` requires `dollars - reroll_price >= max(25,
   interest_cap)` (`:1369-1372`, `:1398`), and R's trade requires `a >= 25` (`:94`, `:384`). So the exit sequence
   alone never takes cash below $25 (N3).
4. **RR78 at a free slot** (code read). `evaluate` returns `free_slot` before building pairs (`:459`). `fire_rr` sets
   stop "outcome" for any outcome other than no_pass and no_offer (`:1526-1527`), so it never rerolls at a free slot
   (N2).
5. **S32 and K13** (text read). Section 6.3's S32 purchase rule and K13's action in 4.3 pick the same joker. Section
   6.2's V runs S32 after every non-exit kind (a) first action (N2, N3).
6. **Tolerable triggered winners** (arithmetic, from `phase0_data.md` D6 horizon column):
   (0.675 - 0.363) x 30 = 9.4; (1.917 - 0.363) x 30 = 46.6; (3.454 - 0.363) x 30 = 92.7 (N4).

RECOMMENDATION: Do not freeze v2 yet; fold in N1 (an RR78 first action computed in both arms with R seeded as live, plus a reconstructed-state replay of the 20 firings), N2 (K13: no joker in V's qualifying-visit S32 plus the free-slot-at-exit label, or at minimum the disclosure), N3 (K12's exit with no S32) and N4 (Q11's rule in section 6.5 without the cash-voucher exception), with should-fix 1-8; my four round 1 items are resolved, and with these four changes I would AGREE in round 3.
