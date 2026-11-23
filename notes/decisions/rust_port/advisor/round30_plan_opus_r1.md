# Round 30 DC plan council, round 1: Opus seat

Seat: Opus (claude-opus-5-5, high), 23 Nov 2026. Brief `round30/plan_council_brief.md` (sha256 dbcedc33..., checked).
Plan reviewed: `round30_plan.md` v1, sha256 `8f50f7a37710604428792866006734f21c18bc7ba3418ceb66bd3685c05234b4`
(checked). Read-only. No games, no training, no edits other than this file. Diagnostics were small Python reads on
one core.

## 1. Verdict

**DISAGREE.** There are two blocking items, both in the sizing and stop rules (7.5 and 7.6). Both are short text
fixes. The rest of the design holds up (section 4 gives a ruling on each point the brief names). All five honesty
conditions are met, though condition 5 needs a citation in the plan. I would AGREE once B1 and B2 are applied,
together with the should-fix items marked "apply before freeze".

## 2. Blocking items

**B1. S3 contradicts the council region in 7.6, and the council region is a likely outcome.**

The 7.5 header says any stop rule "stops Round 30 before Stage B". S3 fires when the Stage B projection is "outside
the launch region". But 7.6 sends the council region to a council, not to a stop. Read literally, the council region
is dead text. Read loosely, the plan has two rules for one case. The council-region text is also incomplete. It
offers only a second block, but once B2 corrects the hours, the usual way into the council region is
N_off <= 1,200 with T between 16 and 30 h. That case needs no second block.

**How likely is the council region?** The power check's scenario M takes its flip rate from Round 29. That rate came
from LHF, which changes hand play at Antes 4-7. A $10 purchase at Antes 3-5 changes every buyer's cash.

The nearest precedent is shop19 AOV (`data/shop19_aov970000`). It used the same three finals and obs v2, and its rule
redeemed a voucher only when $25 or more was left afterwards. Its redeemed games flipped their win far more often
than Round 29's exposed pairs did:

| Source | Games | Baseline wins | Win flips | Flips per game | Flips per baseline win |
|---|---|---|---|---|---|
| Round 29 exposed LHF pairs (`pairs.csv`) | 1,140 | 57 | 15 | 1.32% | 0.26 |
| shop19 AOV games with a redemption | 2,087 | 45 | 55 | 2.64% | 1.22 |

I applied each rate to DC's 482 non-reroll buyers, who have 25 baseline wins, and reran the power check's simulation
(300 replicates, δ = 0.01025, s_plan = 1.10 x sd). T uses B2's formula with Round 29's per-game seconds and f = 1.42:

| Flip rate for non-reroll buyers | sd per offered deal | N_off | T (B2) | Region |
|---|---|---|---|---|
| 1.36% (Round 29, scaled per win) | 0.091 | 800 | 12.8 h | launch |
| 2.64% (AOV, raw) | 0.101 | 950 | 15.2 h | launch, at the edge |
| 6.34% (AOV, scaled per win) | 0.125 | 1,450 | 23.1 h | council |

The AOV figures have caveats. AOV's vouchers have effects of their own, a game can redeem more than once, and AOV's
baseline arm is AO, not LHF2RR78AOa4. Even so, two of the three proxies land at or past the launch edge, so scenario
M looks like a floor rather than a middle case. The rule for the council region must be clear before freezing. It
also must not let a council read W_A. That win result is in-sample, because F3 picked the deadly list from the
980000-980999 records.

Replacement text:
- 7.5 header: "(valid evidence; every rule that fires is reported; S1, S2 or S3 stops Round 30 before Stage B with a
  descriptive spent-deal result and the baseline unchanged)".
- S3: "**S3 Too costly:** Stage A itself over 4 active Mac hours (the stage stops where it is; a partial Stage A is
  reported as incomplete); or the Stage B projection of 7.6 in the stop region; or in the council region when the
  council cancels or a needed second block fails its check."
- 7.6, council region, replacing the current (a)/(b) sentence:
  "**Council region:** N_off <= 2,440 and T <= 30 h, outside the launch region. The council confirms the computed
  N_off or cancels. It never picks a smaller N_off. Its brief holds only the sizing record (s_A, R_c, c, t_A, u, q_A,
  f, N_off, T) and the S1-S3 results. It does not hold W_A, wins gained or lost, or the per-boss win tables.
  (i) N_off <= 1,200: Stage B plays the first N_off offered deals of 983000-985999.
  (ii) N_off > 1,200: Stage B plays all 1,220 offered deals of 983000-985999, then the first N_off - 1,220 offered
  deals, in ascending order, of a second block. That block is named at freeze. Before any game on it, it is checked
  by the Track D method (block scan on both machines, F1 engine and replica lists, the 25% share) and reserved. If
  the check fails, Round 30 stops (S3).
  In both cases the verdict reads one P_W over all N_off offered deals, and the exposure floor of 8.6 uses that
  N_off."

**B2. The hours formula in 7.6 understates hours, so the plan can launch where the frozen default says stop.**

The plan disagrees with itself. Section 12 prices Stage B at "about 300 games per hour", which is Round 29's observed
wall rate. The 7.6 formula, T = (...) x t_A / 3600 x 1.10 / 12, implies 330-405 games per hour for t_A between 119 s
and 97 s. That is 10-35% faster than section 12.

The gap comes from the overhead factor. Round 29 froze 1.42 as "the observed matching chunk-pipeline overhead"
(`round29_plan.md` S5). I summed the per-game `seconds` in the Round 29 Stage B archive (`archive/round29/out/B*/ckpt`):
97.0 s over 3,000 control games and 118.6 s over 1,282 LHF games, or 10.26 h of 12-worker time. Against about 14 h of
wall time, the factor is about 1.37. The 14 h is `power_check.md`'s rough figure, and I did not recompute it.

The difference matters. With Round 29's per-game seconds, the 16 h ceiling binds at about N_off = 1,000 under 1.42,
but at about 1,290 under 1.10, so the block's 1,200 binds first. With 1.10, every N_off from about 1,000 to 1,200
launches, while the frozen default ("80% power ... within 16 active Mac hours") says stop or council. The plan departs
from that default without giving a reason.

The draft's "t_A, the Stage A Mac worker-seconds per game" is also ambiguous. It could mean per-game checkpoint seconds
or wall x 12 / games. And it prices control games at the speed of treatment games. Treatment games are buyer games,
which are richer and run longer.

Replacement text for the T bullet:
"T = N_off x (3 x c + q_A x t_A + k x u) x f / (12 x 3600).
- c: the mean per-game checkpoint `seconds` of the reference control games of 980000-980999 on offered deals (the
  played LHF2RR78AOa4 game where Round 29 played one, else the LH2RR78AOa4 fill; Mac).
- t_A: the Stage A Mac mean of per-game checkpoint `seconds` over treatment games.
- u: the same mean over the Stage A skip-check games.
- k: the expected skip-check and screen-check games per offered deal, 0.09 + 6 x 1.46 / 40.
- f: the larger of 1.42 (Round 29 S5) and Stage A's measured wall factor (wall x 12 / summed checkpoint seconds).
Every input is printed in the sizing record."

## 3. Should-fix items

Items 1-7 are to be applied before freeze. Items 8-13 can wait.

1. **Scope the section 6 redemption gate (apply before freeze).** Read literally, "No redemption other than DC's own
   ... in either arm; any other redemption ... fails the screen gate" voids the whole stage when the network redeems a
   voucher in a treatment game after the purchase. That would be a real effect of the treatment, not a fault.
   - Data: the model's own RedeemVoucher count (empty rule label) is 0 in all six shop19 AO and AOV arms. That is
     6,000 games, including the states after AOV's 3,728 redemptions. It is also 0 in Round 29's 70,460 visits.
   - So the event is unlikely, but voiding a valid result over it would be wrong.
   - Text: "A redemption other than DC's own fails the evidence gate when it occurs in a control game, or in a
     treatment game before S*. In a treatment game after S*, a redemption other than Retcon (masked) or a glyph is
     logged and reported as a post-purchase effect. A glyph redemption or a skip fails the accounting gate in either
     arm, as in Round 29."
2. **Fix the reroll's step accounting (apply before freeze).** Section 4 says the route "uses the normal step
   accounting".
   - Say instead: "a scripted step outside the 600-step cap, as AOV (`_max_steps += 1`, `RunWrapper.scripted` set
     around it)".
   - Extend the row invariant to steps = engine_steps = agent_steps + rule_swaps + dc_steps.
3. **Correct the fact in 3.4 (apply before freeze).** The draft says "no recorded game redeemed a voucher".
   - In fact, shop19 AOV redeemed 3,728 vouchers with these same finals under obs v2. The network has seen other
     owned-voucher bits set, and an empty voucher slot.
   - Director's Cut is in AOV's `EXCLUDED` list (`voucher_rule.py:36`), so its bit has never been set. Say that.
   - Also run the obs-bit counterfactual pass under an isolation assert, with state hash and generators unchanged, as
     `isolation_state` already does for the shadow and for LH.
4. **State the realistic power (apply before freeze).** In section 12 "Risks", or in 7.6, add B1's table and its
   caveats, and note that the launch region binds at an s_A of about 0.10.
   - Then give the power at net effects. With N_off sized for δ and the true sd equal to s_plan, power is about 56% at
     a net +0.30 points and about 29% at +0.20.
   - With the true sd equal to s_A, power at +0.30 is about 64%.
5. **Fill the budget in the launch region (apply before freeze; Q3).** Play
   N_off = max(N_sized, min(1,200, the largest multiple of 50 whose T is within 16 h)).
   - The rule is fixed before Stage A, so it adds power at the net effect at no cost to validity.
   - The draft itself says the net effect is below the gross +0.396.
6. **Cite honesty condition 5 (apply before freeze).** Section 0 has no row for it. Add: "Owner told in plain words:
   the thread's reply of 23 Nov 2026 (facts_plan.md 4.1; log row ...). A gate before the first Stage B launch."
7. **Label W_A as in-sample (apply before freeze).** In 7.4 add: "980000-980999 is one of the two sources from which
   F3 picked the deadly list. W_A is in-sample and descriptive. It is never cited as evidence for DC, and never read
   in a sizing or council decision."
8. **Log the δ convention.** I accept δ = 0.01025 per offered deal: the F4 value lives on offered deals only, so the
   per-offered-deal form carries over to a new block.
   - The literal reading, +0.396 points on the fresh block, gives 0.00972 and an N about 11% larger. That is what
     `power_check.py` used.
   - Add one sentence saying so, so the departure is logged with its reason. Should-fix 5 outweighs the difference.
9. **Restore items the draft drops from the Round 29 template.**
   - In 8.5, the readout prints the actual sd, the count of non-zero deals, and the planned and achieved half-widths.
   - Copy the deadline text of Round 29 section 8 verbatim instead of writing "as Round 29 section 8": checked counts
     only, launches paused, then the council closes the stage as incomplete or approves a dated extension at the same
     N_off and rules.
10. **Put a floor on the screen check (Q2).** Keep 1 in 40 in both arms, as the frozen carried requirement asks. Add a
    floor of at least 20 screened-out deals, extended by the same hash. At N_off = 400 the rate gives only about 15.
11. **Build the boss list for the new block.** The substitution diagnostic in section 6 needs a no-play boss list for
    983000-985999, and for any second block. Add it to the build list in 11.
12. **Optional: oversample the trigger boundary.** In Stage B, also play offered but not purchase-qualified pairs
    with `int(sha256("r30edgeB:<copy>:<deal>"),16) % 5 == 0`, whatever their blinds. These pairs exercise the $35
    and visit-entry boundary, and the 15+ blinds skip check rarely picks them.
13. **Say how noisy s_A is.** Across replicates, the sd of the simulated sd is about 0.010, against a value of about
    0.09-0.12, so roughly 10%. The 1.10 factor covers about one standard error. That is acceptable. Say so in 7.6.

## 4. Rulings on the points the brief names

- **5.1, purchase-qualified pairs from the control's record: sound.** The treatment plays the control's code path
  until S*. DC can fire only at a qualifying visit entry. So a pair is qualified in the treatment exactly when it is in
  the control (induction on steps).
  - The skip check (7.2, 8.3) tests that identity end to end.
  - In Stage A, the F1 list stands in for the slot log. That is valid because the archive has 0 skips and 0
    redemptions (F1.3). I also found 0 mismatches between `f4_games.tsv` `dc_antes` and the F1 list over 3,000 rows.
- **5.3 prefix identity and 5.4 zero fill: sound,** with should-fix 1, so that a post-S* event cannot void the gate.
- **8.3 screen and its check: sound.** The real protection is the live list check on every played control, together
  with the skip check. The 1-in-40 sample in both arms meets the frozen carried requirement (should-fix 10).
- **8.5 weights: sound.** P_W is read on offered deals. The all-deals figure is a fixed rescaling, with screened-out
  deals entered as 0.
- **7.2-7.3, Stage A on spent deals with the archived control: sound.**
  - Where the reference is a Round 29 LH2 fill, LH2 equals LHF2 by Round 29's validated fill rule (84 skip checks
    identical).
  - The Round 29 admission (`rust_scripted_shop.py:395-460`) checks only the (arm, copy, deal) permission. LHF itself
    acts live from public information. So a treatment game that diverges after the purchase and meets an F fight gets
    LHF, as the LHF2 baseline would.
  - The control rerun includes 4 fill pairs per copy, and prefix identity is checked on every played pair. A build
    that broke this would fail the gates.
  - One requirement to state in section 10: the Round 30 admission must admit LHF2RR78DCAOa4 on every listed pair, not
    only on Round 29's eligible ones.
- **7.5 stop rules and 7.6 sizing against the frozen defaults:**
  - S1 (half of F4's per-copy prediction, or zero) and S2 (harm on blinds 0-23) follow the defaults.
  - The 4-hour Stage A cap follows the default.
  - The 16 h power rule is undermined by B2.
  - The 30 h council region departs from the default with a stated source (Opus r2's ceiling), which facts_plan 4.2
    allows. It needs B1's text.
  - Dropping Round 29's futility rule is justified (Q5).
- **8.6 verdict: right for a win-rate primary with a blinds harm guard.** The order INVALID, report, HARM, HURTS,
  HELPS with the exposure floor, then NMR is correct. HARM before HELPS means no promotion on a harmful arm. One nit:
  when HARM and HURTS both hold, report both labels.
- **8.8 routes: acceptable.** Round 29 split NMR into "upper end below target: next lever" and "otherwise recorded,
  not rerun without a new reason". The draft sends every NMR to the next-lever council with the baseline unchanged.
  That is more conservative and leaves nothing to rerun. The HELPS route (new baseline, a descriptive panel row only
  after HELPS, the plain-words statement) matches Round 29 and honesty condition 4.
- **Honesty conditions, one by one:**
  1. *Public information only.* Met. The rule reads the slot, cash, ownership, the boss shown and the frozen list
     (3.1-3.2). The obs-bit hide reads nothing, and the counterfactual is log-only (should-fix 3).
  2. *Engine path matches the Lua.* Met. F2 items 1-5 PASS, and build test D3 checks the route against Track D's
     replica.
  3. *Never buys Retcon.* Met. 3.3 masks it for the network and for every scripted rule, and section 11 tests it.
  4. *Wins by final boss, rerolled games apart; plain statement.* Met by sections 6, 7.4 and 8.7, and the write-up
     sentence in 8.8.
  5. *Owner told before any fresh game.* Met according to facts_plan 4.1 (the thread's reply of 23 Nov 2026). I did
     not check this independently, and the plan does not cite it (should-fix 6).

## 5. Answers to Q1-Q5

- **Q1: hide the bit.** I agree with the draft.
  - The Director's Cut bit has never been set for these finals. Leaving it visible would feed an out-of-distribution
    input to every decision after the purchase in the 482 buyers that never reroll. That adds noise, and possibly
    harm, unrelated to the rule's mechanism.
  - Hiding only removes information, so condition 1 holds.
  - Keep the counterfactual log, under should-fix 3's isolation assert.
- **Q2: 1 in 40, both arms, with a floor of 20 deals** (should-fix 10). The frozen requirement asks for both arms.
  The cost is about 150 games, about half an hour. The screen sample is a backstop to the live list check and the
  skip check.
- **Q3: keep the frozen gross target (+0.396, as δ = 0.01025), and fill the budget** (should-fix 5).
  - Do not lower the target. At +0.30, N_off would be about 940-1,450 or more under the scenarios above, mostly in
    the council region.
  - A lower target turns more outcomes into stops without making the test more honest.
  - State the power at net effects (should-fix 4).
- **Q4: the council confirms the computed N_off or cancels, under B1's fixed terms.**
  - The council never sees W_A, and a needed second block is named at freeze and checked before use.
  - Choosing to run Stage B after looking at a pilot does not raise the false-positive rate of a Stage B test on
    fresh deals, so this route is valid. The fixed terms remove the forking path in how the choice gets made.
- **Q5: S1-S3 only, no futility rule.**
  - I checked the 0.18-point standard error: a per-deal sd of about 0.09 on 386 offered deals and 0 elsewhere gives
    about 0.056 over 1,000 deals, and 0.056 / sqrt(1,000) is 0.0018 per game.
  - A futility rule would also read an in-sample statistic (should-fix 7).
  - Round 29's futility rule (S4) read a blinds effect, not a list chosen on the same deals.

## 6. Recomputed numbers

Recomputed independently from `f4_games.tsv`, `f4.json`, the voucher lists, Round 27's raw blinds and Round 29's
archived checkpoints:

- **Loss rates (a), in-sample**, recounted from the boss and win columns of `f4_games.tsv`: Leaf 40/71, Bell 36/58,
  Heart 16/74, Acorn 10/78, Vessel 3/60. These equal `f4.json`.
- **Loss rates (b), Round 27**, recomputed from the raw `data/round27_rr78_966000/shop_baseline/*/blinds.csv.gz`
  through `fill.csv`: Acorn 4/43, Heart 5/37, Vessel 2/34, Leaf 30/50, Bell 25/34. All 198 arrivals are played games.
  These equal `f4.json`.
- **Value per reroll**: (a) Vessel 0.3321, Acorn 0.2344, Heart 0.1244; (b) 0.3320, 0.2893, 0.2367.
- **Gate**: (a) 100 x 11.8666 / 3,000 = +0.395553 points; (b) +0.488273. The smaller is **+0.3955527**. Matches.
- **Counts**: 1,158 games offered (386 deals). 533 purchase-qualified, by copy 186 / 177 / 170.
  - 51 reroll-qualified, recomputed from `buy_ante`, the F3 boss and `entry_dollars >= 20`. Every row's `reroll` flag
    equals the recomputed condition.
  - 8 of the 51 won in the baseline anyway. 235 deals have at least one buyer.
- **Per-copy predictions: 13 / 13 / 25.** Matches.
- **`dc_antes` against the F1 list**: 0 mismatches over 3,000 rows.
- **Candidate block**: 1,220 deals with Director's Cut at some ante (1,517 cells). Matches.
- **7.6 arithmetic**: 7.85 = (1.96 + 0.8416)², and δ = 0.3955527 / 100 x 1,000 / 386 = 0.010247. s_A values of
  0.081, 0.091 and 0.154 give N_off of 600, 750 and 2,150. Matches.
- **8.6 exposure floor**: at N_off = 700 with R_c = 13 / 13 / 25, the floors are 12 / 12 / 23.
- **Round 29 Stage B per-game seconds**: 97.0 (3,000 control games) and 118.6 (1,282 LHF games); 10.26 h of 12-worker
  time.
- **Also read**: `table.rs:33-34` and `:144-146` skip types 21 and 22.

Not checked:
- the jackdaw `observation.rs:714-721` and `:723-736` and `select.rs:132-138` citations. These files are not in this
  worktree, whose `native/` holds only `balatro_native`.
- Round 29 Stage B's wall time (about 14 h, from `power_check.md`), and so the 1.37 factor.
- F1 validity 1-2 and F2. These need the engine and the shop19 records, so I took them from `f1.json`, `f2.json` and
  the Track D readout.
- the F4 bootstrap range.
- whether 953000-955999, or any other block, is free for a second block. B1 leaves the name to the freeze.
