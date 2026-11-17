# shop14 plan: the owner's shop habits as test-time rule OH on the shop13c finals (obs v2)

Thread "shop14 owner shop habits" (mcp:d7bc5196), 14 Nov 2026. Shape fixed by Round 14 Q9; base by Sol shop13 eval r1
note 7; details decided by recommendation in Round 15 (`notes/decisions/owner_questions.md`). No training, no reward
terms: OH is a scripted rule acting at test time on fixed models, measured like AO (shop07) and LH2AO (shop11).

## 1. Facts (checked 14 Nov 2026)

| Fact | Evidence |
|---|---|
| The owner's habits: level the most-played hand type with Planets; hunt xMult jokers, scaling ones too; sell a weak or decaying joker (Popcorn, Golden Joker in the examples) for an xMult joker unless it feeds the board's only Mult source (Bootstraps: keep the money) | `owner_questions.md` Round 10 Q7 + follow-up |
| Of 517 shop10v+AO games lost in Ante 5-6, 37% hold an xMult joker at the end and 36% ever bought or used a Planet for their most-played hand; lost boards are full (5 jokers) and often hold $40-100 | `rust_port/shop12/owner_play/examples_out.txt` |
| A rule that breaks the agent's sell-then-buy hurts: shop06 AF (no Popcorn / Ice Cream in Antes 4-7) -0.29 +/- 0.10, HURTS, mostly after five-joker sales | `handoff.md` shop06 close; `shop09_facts.md` |
| AO's executor plays rule steps under `RunWrapper.scripted`, raises the inner step cap per step, matches entries by `sort_id` on the base mask, and fires at the agent's NextRound in a shop (`rust_scripted_shop.py:1147-1160`) | `scripts/joker_order_rule.py:356-425` |
| Shop C buys a Planet with BuyCard and uses it with a second UseConsumable step; its "weakest joker" is `Valuation.remove` (32 sampled hands, own `np.random.default_rng(seed)`, scored on copies) | `rust_scripted_shop.py:124-376, 688-773` |
| Base: shop13c_s1-s3 finals in `~/jru/shop13_run`; their A and AO cells are recorded in `~/jru/shop13_run/out/panel/results.json` (sha256 b3a281f4...), validity PASS, Sol r1 AGREE | `shop13/results/out/readout.txt`, `advisor/shop13_eval_sol_r1.md` |

## 2. The rule OH (Round 15)

**When.** In a `shop` phase, every ante, at the moment the agent's greedy choice is NextRound. OH plays its steps, then
AO fires (arms with AO), then NextRound is re-resolved from the final table with no new policy call. OH never blocks or
replaces an agent action, never opens a pack and never rerolls. Its steps are scripted (not agent steps, no step cost,
the 600-step cap raised by one per step, as AO).

**Skip (no steps, reason counted):** M: Bootstraps is on the board and is its only Mult source (AO's +Mult / xMult
classes): OH does nothing in that shop.

**Steps, in order:**
1. **xMult (b, c).** The leftmost xMult offer in the shop row (list in Round 15 Q2, frozen in the config hash) that
   is affordable: if BuyCard for it is legal in the base mask, buy it. Else, if joker slots are full and the offer
   is not Negative: pick the joker to sell, first a decaying joker (Popcorn, Ice Cream, Turtle Bean, Seltzer; lowest
   current value first), else the one with the smallest `Valuation.remove`; never a listed xMult joker, never an eternal
   joker, never the board's only +Mult / xMult joker (J). Sell only if dollars + its sell value >= the offer's cost;
   after the sale re-read the table and base mask and buy; a refused buy raises (no half swaps). One xMult buy per exit.
2. **Planets (a).** For every Planet in the shop row whose hand type is `HandLevels.most_played()` and that is
   affordable with the money left: BuyCard, then UseConsumable on it at once. Consumable slots full: skip, counted.
   BuyAndUse (type 22) is used only if the smoke shows it legal in the base mask.
3. AO (if the arm has it), then NextRound.

**Logged per game:** `oh_firings` (NextRound exits in shop), `oh_changed_firings`, `oh_xmult_buys`,
`oh_sells`, `oh_planet_buys`, `oh_planet_uses`, skip reasons (`oh_skip_bootstraps`, `oh_skip_slots`,
`oh_skip_money`, `oh_skip_guard`), `oh_steps`; a per-step log (`oh_log`: seed, ante, visit, step kind, key, cost,
dollars before/after, sold key, state hash).

## 3. Arms and cells

Panel 100000-100299, greedy, obs v2, copies shop13c_s1-s3: 4 arms x 3 copies = 12 cells.
- **OHAO** (new, primary): agent's shop + OH + AO.
- **OH** (new, descriptive): agent's shop + OH.
- **A, AO** (reruns, controls): must equal shop13's recorded cells row for row (section 5).

## 4. Readouts

Blinds beaten, deal-paired copies-mean, 95% CI 1.96 x sd / sqrt(300) (`logs/shop01c_primary.py`); per-copy
differences beside it; deal uncertainty conditional on these three copies.

- **Exposure gate (before the verdict):** in every copy at least 30 of 300 OHAO games with `oh_changed_firings > 0`
  (OH bought, sold or used anything). Below it in any copy: INADEQUATE EXPOSURE, no verdict.
- **P (primary):** OHAO minus AO (recorded, after the rerun matched it). HELPS: gate met, lower CI end above 0 and the
  loophole review clean; HURTS: upper end below 0; else NO MEASURED READING.
- **Half-width forecast.** shop11's LH2AO-AO read to 0.122 with rule changes from Ante 5; OH can act from the first
  shop, so games diverge earlier and the half-width may be wider (up to the 0.31 of a training pass). The forecast is
  stated as amendment AM1 from the smoke's firing rate and divergence, before the panel starts.
- **Descriptive (no rule):** OH minus A; OHAO minus OH; firings by component (games with an xMult buy, with a
  sell-then-buy, with a Planet buy), keys sold and bought; Antes 1-4 blinds; wins and the 18+ tail; final-ante
  histogram; money at shop exits; shop action shares.

## 5. Validity (minimum list plus what this pass needs)

1. 12 cells, deals 100000-100299 once each, masked actions taken 0, dead ends 0, truncations 0, identities as
   expected (`E14.json`: the OH block = `ohr.config()`; the rest equal to the recorded cell of the same copy).
2. **Controls reproduce the record:** the rerun A and AO cells equal shop13's recorded cells on every game row and
   blind-stream row (900 + 900). Otherwise INVALID RUN until explained.
3. **Prefix identity:** every OHAO game equals its AO game (and every OH game its A game) in the blind stream up to
   the blind in which OH first changed anything, and throughout when OH changed nothing.
4. **Accounting:** engine steps = agent steps + AO swaps + OH steps; OH steps = the `oh_log` rows; no OH step after a
   terminal; every OH step legal in the base mask.
5. Start models pinned (shop13c finals sha256 = shop13's training records); module sha a6471310; v2 digest equal to
   shop13's.
Any failure: INVALID RUN, nothing recorded.

## 6. Build and run

1. `scripts/owner_habits_rule.py` (OH: list, guards, sell choice, executor, tracker, config), arms `OH` and `OHAO`
   in `rust_scripted_shop.ARMS` (flag `oh=True`), wiring in `_play_seed` before AO and in `rust_shop_panel.py`
   (identity, streams, summary, record) keyed on the flag; arms A and AO byte-identical identities.
2. `scripts/shop14_check.py` (shop11_check pattern): verify-pins, expected, validity (section 5), record, readout.
3. Unit tests of the new files (`tests/test_shop14.py`) once on the Mac at the final code: list and guards, sell
   choice (decaying first, xMult kept, J), money check before a sale, engine executor on a stored shop state, the
   arm A/AO identities unchanged, accounting, the gate (29/30) and readout arithmetic.
4. Smoke: shop13c_s1 on A, AO, OH, OHAO, 10 non-panel deals (900000-900009): OH firings and changes above zero, every
   kind of step seen at least once if offered, A and AO games unchanged versus a run without the build, time per game.
   No `native/` or observation change, so no clean-clone regression.
5. Panel in `~/jru/shop14_run` (a scratch clone of the branch bundle; finals and shop13's results read-only from
   `~/jru/shop13_run`), W from `scripts/machine.py`, status file and completion wake. Then validity, record, readout.

Reviews: Sol at this plan (one round; block only on what makes a number wrong) and at the result.

## 7. Stop rules
- A raised executor assert (refused buy after a sale, illegal step, terminal during OH steps): stop, diagnose, no record.
- Validity fails: INVALID RUN.
- A result that looks like a loophole (for example gains from rule steps that bypass the step cap in a way the agent
  could not): to the owner before any claim.
- What follows: HELPS makes OH a candidate teacher or feature for a training pass (never a reward term) and the
  owner hears it first; HURTS gets a post-mortem by component; NO MEASURED READING goes to the next round with the
  component counts.

## 8. Sol plan r1 (AGREE) should-fixes taken into the build (14 Nov 2026, 17:04 SGT, commit 5aeca490 09:04Z, before any smoke or panel data)
`advisor/shop14_plan_sol_r1.md`. None changes P, the gate or the verdict rule.
- **Prefix boundary (S3):** OH logs the number of completed blind rows at its first changing step; validity compares
  every blind row up to that count (the next blind may differ); a game with no change must equal its control in every
  blind row and in the common game-row fields (shop11_check `early_failures` pattern).
- **Pre-sale check (S4):** before a sale OH checks the sale is legal, the target is not Negative-edition (selling it frees
  no slot) and not Credit Card, and that `spendable_dollars` (dollars minus bankrupt_at) + sell value >= cost; after the
  sale it re-resolves the offer by sort_id and asserts the buy is legal; a refusal raises.
- **Sale ranking frozen (S5):** candidates filtered first (listed xMult, eternal, guard J, Negative, Credit Card out).
  Decaying jokers ranked by remaining-life fraction, lowest first: Popcorn mult/20, Ice Cream chips/100, Turtle Bean
  h_size/5, Seltzer remaining uses/10; tie: leftmost. Else min `Valuation.remove` with Valuation(snap, seed = deal x 100
  + shop visit index, stage 1, 32 hands), tie leftmost; live-state and RNG isolation asserted around it
  (`isolation_state` pattern). All in `ohr.config()`.
- **Scope (S7):** "fires only when an xMult joker is on offer" (Round 14 Q9) qualifies part (c), the sale; Planets
  (part a) act on their own (Round 15 Q7). Planet route frozen as two steps (BuyCard then UseConsumable); BuyAndUse
  (type 22) is not used, so the full-consumable-slot skip stands.
- **Guard J convention (S6):** the AO table classes of the joker's key (+Mult, xMult; Bootstraps +Mult); editions not
  counted; copiers (Blueprint, Brainstorm) are not sources. J and M are proxies of the owner's examples, not a full
  model of every Mult source.
- **Accounting (S8):** engine steps = agent steps + AO swaps + OH steps in OH and OHAO; OH steps appear in the event
  stream tagged rule "OH" and in visit stats, and the readout reports agent shop-action shares separately from OH's.

## 9. Amendment AM1: the half-width forecast (14 Nov 2026, 17:17 SGT, commit 0154a4dc 09:17:50Z; smoke data only, before the panel start 09:18:11Z)
Smoke (`shop14/build/smoke.txt`, shop13c_s1, deals 900000-900009): OH changed 6 of 10 OHAO games (7 of 10 OH games),
first changes in Antes 1 (2 games), 2 (1), 4 (2), 5 (1); 2 of 10 OHAO games end on a different blind count from AO.
OH changes most games and from the first antes, unlike LH (Ante 5+; half-width 0.122) and AO (Antes 3-8), so the
forecast is **approximate: half-width about 0.2 (between shop11's 0.12 and a training pass's 0.31)**; HELPS needs
about +0.2. The ten deals cannot pin it down. Nothing else changes: gate (>= 30 changed games per copy; the smoke
suggests about 180), P, verdict rule and validity stay as written. Added descriptive count (build note): games in which
OH bought a Baseball Card (AO no-ops for the rest of such a game, so P mixes OH with lost AO there).
Build choices recorded: finals pinned from `shop13/results/out/finals.sha256`; only OH and OHAO cells are recorded (the
A / AO reruns are checked against shop13's record, not re-exported); BuyAndUse is absent from the action table.

## 10. Correction after the result (Sol result r1 finding 6, checked against the data, 14 Nov 2026)
Section 9 says AO no-ops "for the rest of such a game" after OH buys a Baseball Card. Wrong: AO no-ops only while a
Baseball Card is held (`joker_order_rule.py` scope); in deal 100012 (copy 1, OHAO) OH bought it in Ante 7 and the agent
sold it in Ante 8, after which AO fired normally. Baseball Card was bought in 15 / 15 / 10 OHAO games.
