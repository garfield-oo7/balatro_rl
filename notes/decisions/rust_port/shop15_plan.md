# shop15 plan: OH component ablation on the shop13c finals (obs v2), test time, no training

Thread "shop15 OH component ablation" (mcp:0e00df25), 14 Nov 2026. Shape from the shop14 close (Sol eval r1 note 8);
details decided by recommendation in Round 16 (`notes/decisions/owner_questions.md`). No training, no reward terms: each
arm is a part of shop14's rule OH acting at test time on the fixed shop13c_s1-s3 finals, measured like OH.

## 1. Facts (checked 14 Nov 2026)

| Fact | Evidence |
|---|---|
| OH + AO minus AO: -0.169 +/- 0.169 (CI -0.338 to +0.000294), per copy -0.10 / -0.23 / -0.18, gate met (194/213/214): NO MEASURED READING, narrowly | `shop14/results/out/readout.txt`; Sol `advisor/shop14_eval_sol_r1.md` note 1 |
| OH's parts: xMult buy (23 keys, leftmost takeable, one per exit), sale to make room (decaying first, else min `Valuation.remove`; guards J, M; money check; no half swaps), Planets of `most_played()` (BuyCard then UseConsumable) | `scripts/owner_habits_rule.py`; `shop14_plan.md` sections 2, 8 |
| Post-treatment groups (not effects): any-sale games 510 / -76 paired blinds; xMult without sale 63 / -52; Planet only 48 / -24; unchanged 279 / 0 | Sol shop14 eval r1 note 7 |
| The engine's hand-type xMult jokers (Duo, Trio, Family, Order, Tribe) fire when the played hand *contains* their `config.type` poker hand (`next(poker_hands[type])`) | `native/third_party/jackdaw/crates/jackdaw-core/src/joker/mod.rs` `joker_main_shared` (type_ok), `hand_eval.rs` `PokerHands::contains` |
| AO for shop13c is recorded (`~/jru/shop13_run/out/panel/results.json`, sha256 b3a281f4...) and was reproduced row for row in shop14 | `shop14/results/out/validity.json` |
| Cost: 12 cells x 300 in 38 min at W=9 (about 1.7 s per game per worker) | shop14 handoff |

**Selection after data.** shop14's per-key panel counts (keys bought and sold) have been read by this thread. No list,
class or threshold here comes from them or from any panel deal 100000-100299: the 23-key list is Round 15's, the fit
rule comes from the engine's trigger code, and the forecasts from non-panel deals 900000-900099.

## 2. The arms (Round 16 Q1-Q3)

All four are OH's executor with parts switched off, then AO, then NextRound (shop14's timing: at the agent's own
NextRound in a `shop` phase, every ante; scripted steps, cap raised per step; skip M applies in every variant).

| Arm | xMult buy | Sale to make room | Planets |
|---|---|---|---|
| **PAO** | no | no | yes (shop14's step 2 unchanged) |
| **XAO** | 23 keys, leftmost buyable (BuyCard legal in the base mask) | no | no |
| **FAO** | 23 keys that **fit**, leftmost buyable | no | no |
| **FSAO** | 23 keys that fit | yes, shop14's sale step unchanged | no |

**Fit (Round 16 Q2).** A hand-type joker (Duo: Pair; Trio: Three of a Kind; Family: Four of a Kind; Order: Straight;
Tribe: Flush; read from the offer's `config.type` / ability) fits when the game's `most_played()` hand type contains its
trigger hand. The containment table is generated from the engine's evaluator on one example hand per hand type and
pinned in a unit test (it is not written from memory). `most_played()` is High Card when nothing was played, so no
hand-type joker fits then. Every other listed key fits (one class rule: their triggers are suits, ranks, faces, held
cards, unconditional or scaling, which played counts cannot judge). The calibration counts the games where F and X
differ; if few, FAO - XAO is reported as uninformative and the rule is not changed.

Identities: arms OH and OHAO keep `oh=True` and a byte-identical `ohr.config()`; the new arms carry `oh="P"|"X"|"F"|"FS"`
and a config with a `variant` block (parts on/off, fit rule, containment table). AO and A unchanged.

## 3. Cells

Panel 100000-100299, greedy, obs v2, copies shop13c_s1-s3: arms PAO, XAO, FAO, FSAO (new, 12 cells) and AO (rerun,
3 cells): 15 cells, 4,500 games, about 50 min at W=9.

## 4. Readouts (Round 16 Q4-Q5, Q8)

Blinds beaten, deal-paired copies-mean over 300 deals; per-copy differences beside it; deal uncertainty conditional on
the three copies.
- **Exposure gate per arm:** in every copy at least 30 of 300 games in which the arm bought, sold or used anything.
  Below it in any copy: INADEQUATE EXPOSURE for that arm.
- **Primaries P_PAO, P_XAO, P_FAO, P_FSAO = arm minus AO** (recorded shop13 AO, after the rerun matched it). Family
  k = 4, Bonferroni: half-width z x sd / sqrt(300) with z = 2.4977 (two-sided 1 - 0.05/4). Per arm: HELPS (gate met,
  lower end above 0, loophole review clean); HURTS (upper end below 0); else NO MEASURED READING. An arm failing its
  gate still counts in k. Unadjusted 95% intervals printed beside them, descriptive.
- **Half-width forecasts** per arm are written as AM1 from the calibration (section 6) before the panel starts.
- **Descriptive:** FSAO - FAO (sale step), FAO - XAO (fit), each arm minus recorded OHAO (shop14), Antes 1-4 blinds,
  wins and the 18+ tail, components (buys by key, sales by how, Planets, skips), Baseball Card holding (games, blinds
  held), candidate-level guard-J exclusions in FSAO, agent vs rule shop-action shares. The arms need not add up to OH's
  -0.169 (Planets spend what xMult leaves; Constellation scales with Planets used).

## 5. Validity (minimum list plus this pass)

1. 15 cells, deals 100000-100299 once each, masked actions taken 0, dead ends 0, truncations 0, identities as expected
   (E15.json: each new arm's identity = the recorded AO cell of the same copy plus its `oh` block).
2. **Control reproduces the record:** the rerun AO cells equal shop13's recorded AO on every game row and blind row.
3. **Prefix identity:** each new-arm game equals its AO game in every blind row up to `blinds_done` at the first rule
   step, and in every blind row and common game field when the arm changed nothing.
4. **Accounting:** engine steps = agent steps + AO swaps + rule steps; rule steps = the log rows; no rule step after a
   terminal; every step legal in the base mask (executor asserts).
5. Start models pinned (shop13c finals sha256), module sha a6471310, v2 digest equal to shop13's.
6. **Refactor check (smoke):** OH and OHAO on 900000-900009 with the new code equal shop14's smoke output row for row.
Any failure: INVALID RUN, nothing recorded.

## 6. Build, smoke, calibration, panel

1. `owner_habits_rule.py`: a variant argument (parts and fit), `config(variant)` with OH's unchanged for `True`;
   arms PAO / XAO / FAO / FSAO in `rust_scripted_shop.ARMS`; panel identity uses the arm's variant config; extra counters
   (`j_excluded`, `fit_rejects`) only for the new arms.
2. `scripts/shop15_check.py` from shop14_check (verify-pins, expected, validity, record, readout with Bonferroni,
   smoke-report, calibration-report); `tests/test_shop15.py`: containment table from the engine, fit per key, variant
   parts on/off, OH config unchanged, Bonferroni z, gate.
3. Minimum tests once on the Mac at the final code (`tests/test_shop14.py`, `tests/test_shop15.py`).
4. Smoke = the refactor check above plus each new arm on shop13c_s1, 900000-900009.
5. Calibration: AO, PAO, XAO, FAO, FSAO x 3 copies x deals 900000-900099 (1,500 games): changed games per arm, F vs X
   differing games, per-arm paired sd and the forecast half-width (z = 2.4977). Records nothing; sets AM1 only.
6. Panel in `~/jru/shop15_run` (scratch clone of the branch bundle; finals and shop13's results read-only from
   `~/jru/shop13_run`), status file and completion wake; then validity, record, readout.
No `native/` or observation change: no clean-clone regression.

Reviews: Sol at this plan (one round; block only on what makes a number wrong) and at the result.

## 7. Stop rules
- A raised executor assert: stop, diagnose, no record.
- Validity fails: INVALID RUN.
- A result that looks like a loophole: to the owner before any claim.
- What follows: a HELPS arm becomes a candidate teacher or feature for a training pass (never a reward term) and the
  owner hears it first; HURTS gets a post-mortem; NO MEASURED READING goes to the next round with the component counts.

## 8. Sol plan r1 (AGREE) should-fixes (14 Nov 2026, about 18:20 SGT, before any smoke, calibration or panel data)
`advisor/shop15_plan_sol_r1.md`. None changes an arm, the primaries, the gate or the verdict rule.
- **S3 fit is a representative-hand proxy.** The containment table is fixed from one canonical example hand per type
  (rank-distinct Flush and Straight, default flags, no jokers) and pinned in the test and the config. It ignores extra
  containment from duplicated ranks inside a Flush or hand-forming jokers (Four Fingers, Smeared). It is a frozen policy
  filter, not exact containment of every real hand.
- **S4 wording.** Only the five `config.type` jokers are filtered; the other 18 pass. Some of them do depend on hand
  history or timing (Card Sharp, Obelisk, Acrobat, Loyalty Card) or the board (Baseball Card); they are not
  reinterpreted as hand-type jokers, and passing the filter is not a claim that they suit the board.
- **S5** the trigger type is read through the shop-state adapter / `centers.json` (the engine's Ability omits `type`);
  a missing type on one of the five keys raises.
- **S6-S7** primary intervals use z = 2.4977 (1.96 only for descriptive lines); each arm's gate is applied before both
  HELPS and HURTS and counts games with an actual variant buy, sale or use.
- **S9 exploratory follow-up on a reused panel.** The choice to ablate OH and to add a fit arm follows shop14's result
  on these 300 deals. No key, threshold or ranking was taken from shop14's per-key counts, but the k = 4 correction is a
  within-pass yardstick, not a campaign-wide selection correction; a HELPS here would need fresh deals or copies before
  it is treated as confirmed. No exceptions are added after calibration; no descriptive contrast replaces a primary.
- **S10** "F and X differ" (calibration) = the games whose rule-action traces (oh_log kind / key / step sequence) differ
  between FAO and XAO on the same copy and deal; games ending on different blinds reported separately.

## 9. Amendment AM1: half-width forecasts (10:47Z 18:47 SGT; calibration data only, before the panel)
Calibration (`shop15/build/calibration.txt`, deals 900000-900099, 3 copies, 1,500 games, 10:29-10:42Z; smoke PASS incl.
the refactor check: A, AO, OH, OHAO equal shop14's smoke): forecast half-width z = 2.4977 x sd / sqrt(300).

| Arm | changed games per copy (of 100) | forecast half-width (Bonferroni) | 95% |
|---|---|---|---|
| PAO | 18 / 32 / 17 | 0.070 | 0.055 |
| XAO | 15 / 18 / 14 | 0.112 | 0.088 |
| FAO | 11 / 15 / 13 | 0.093 | 0.073 |
| FSAO | 53 / 58 / 63 | 0.191 | 0.150 |

- FAO's exposure scales to about 33 / 45 / 39 per 300, so INADEQUATE EXPOSURE for FAO is possible; the gate stays 30.
- F vs X: rule traces differ in 4 / 4 / 1 of 100 games (blinds differ 3 / 2 / 0): **FAO - XAO is stated now as
  uninformative**; the fit rule is not changed. Without the sale step the xMult arms rarely act (boards are usually full).
- Likely outcome stated before data: NO MEASURED READING for most arms; HELPS or HURTS needs an effect larger than the
  half-widths above. Nothing else changes.
- Build incident: the build sub-agent once typed a `python3 -` command on the Linux box with no input (nothing computed);
  a breach of the no-python rule, logged; all computation ran on the Mac.

## 10. Result and Sol result r1 (AGREE) should-fixes (14 Nov 2026, 19:38 SGT, commit 9a9eee94)
`advisor/shop15_eval_sol_r1.md` (awk recomputation agrees). All four primaries NO MEASURED READING, gates met.
- **S3 PAO's forecast missed.** AM1 forecast 0.070; observed Bonferroni half-width 0.134 (paired sd 0.489 on the
  calibration deals vs 0.930 on the panel). Inference uses the observed interval; effects near 0.07 are not ruled out.
  Cause not established. Verdict unchanged.
- **S4 exploratory, reused panel.** k = 4 is a within-pass yardstick, not campaign-wide coverage (section 8, S9). The
  descriptive arm-minus-OHAO lines (+0.09 to +0.15) cannot rescue a primary; FSAO - FAO (-0.012 +/- 0.124) does not
  identify the sale step as the cause of shop14's loss; the fit proxy is shop15's frozen rule, not the owner-fit policy
  recorded later (owner_questions.md Round 16 follow-up).
- **S5 Obelisk tracking** completed per copy, by Antes 1-5 / 6+, with board xMult (`shop15/results/obelisk_tracking.txt`);
  holding inferred from blind boards; the "no change expected" line removed (a shop rule changes holdings).
