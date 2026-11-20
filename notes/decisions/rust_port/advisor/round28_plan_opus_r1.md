# Round 28 plan council, Opus seat, round 1

21 Nov 2026. Read-only review of `round28_plan.md` (DRAFT, sha256 e007e3533ab3..., at 527b62a6a). Opus 5.5, high.
I did not write the plan. No games, no code edits, no commits. One core at nice 19 for the small checks below. I
consulted the built-in advisor (Fable) twice. Before writing, it agreed with the blocking item and asked for three
checks: the smoke record (marked (adv)) and the two model runs in check 6. On the draft, it corrected four wordings
and added should-fix 12.

**Verdict: DISAGREE.** One blocking item. It is a text fix. The design, the pool, B1's free choices and the
adoption rule hold up against the code and the data.

## BLOCKING

**1. The permission rules contradict the plan's own endings, and Stage 2 is not exactly specified.**
- Section 9 (lines 192-194) admits the B1 arm only on 964000-965249, 966000-966599 and the smoke range. It refuses
  the B1 arm everywhere else.
- Section 8 (Adopted) needs a B1 panel row on 100000-100299.
- Section 7 calls Stage 2 "frozen now" on 977000-979999, with a smoke on 976200-976219.
- Neither ending can run without a code amendment. Under the model in check 6, adoption has a probability of 0.61 at
  +0.20 points and 0.13 at +0.10 points, so the panel-row conflict is not a remote case.
- Today's guards also need explicit handling:
  - `check_round27_deal` refuses every arm except LH2RRAOa4 and LH2RR78AOa4 on 966000-967999. Without
    `--round27-production B` it refuses both of those as well (`rust_scripted_shop.py:273-286`).
  - `check_shop25_deal` admits 964000-965249 only to shop25's arms, or to Round 27's arms under `ROUND27_PRODUCTION=A`
    (`:298-312`).
  - The plan makes the Round 28 route mutually exclusive with the Round 27 flags. So the LH2RR78AOa4 reruns in Stage 1a
    also need a Round 28 admission.
- Stage 2's skip rule reads "the section 4 skip rule with salt `r28skipB`". The section 4 rule is "first 10 per copy"
  over one pooled ranking, which has no meaning for chunked fresh lists derived per chunk.
- Round 27's council treated the same gap as blocking (Sol r1 B3).

**Exact change.** Replace the permission prose in section 9 with a frozen table in the form of `round27_plan.md`
section 8, at least:

| Deals | Arms | Flag |
|---|---|---|
| 964000-965249 | LH2RR78AOa4, LH2RR78B1AOa4 | `--round28-production 1` + the committed list (sha256 equal to the logged one) |
| 966000-966599 | the same | the same |
| 966600-967999 | Round 27 arms only; B1 refused | unchanged |
| 963000-963059, panel 100000-100299 | any arm, B1 included | none |
| 976200-976219, 977000-979999 | refused to every arm until the Stage 2 amendment below; or admitted now under `--round28-production 2` | — |
| shop25 / Round 27 rows | unchanged | unchanged |

- Add one sentence: Stage 2's exact list rule, its skip rule and its permission go into a logged, council-frozen
  amendment with a new build head before any Stage 2 game.
- Alternatively, give the Stage 2 skip rule now: among control exit-23 firings not stopped on `floor`,
  `int(sha256("r28skipB:<copy>:<deal>"), 16) % 5 == 0`.

## SHOULD-FIX

1. **Compare the smoke control with the Mac record before Stage 1a.**
   - The Mac recorded LH2RR78AOa4 on 11 smoke deals (copy s1, `archive/round27/from_mac/smoke_treatment`). Nine of them
     have Ante 7-8 RR steps (36 rerolls and 2 swaps), and 963000 and 963019 are exit-23 floor stops. (adv)
   - Require the Linux smoke control to equal that record end to end on those 11 deals. This is the first cross-machine
     test of RR78's Ante 7-8 path, and it costs minutes rather than Stage 1a's 4.5 h.
2. **Add the 35 skip-check pairs to Stage 1a.** As written, they are compared with the Mac record directly, so a
   mismatch could be the machine or B1. A Linux rerun of each separates the two. It costs about 0.5 h.
3. **Name the response to an identity mismatch.**
   - Rerun the mismatching pairs at 2342c2b9f on Linux to separate the machine from the build.
   - That worktree (`jobs/round27/run`) is on the Round 27 removal list. Keep it until Stage 1a passes.
   - Pre-declare whether a whole-Stage-1 rerun on the Mac, the record's machine, is an allowed outcome of the council
     diagnosis. Otherwise it looks post hoc.
4. **Retention of RR's buys when B1 sells one.**
   - A B1 trade can sell a joker that RR bought at an earlier exit. `Tracker._open` still follows that joker, and
     nothing calls `_remove` for a B1 sale.
   - `Tracker.after_step` would then record it as `removed_by = "destroyed"` at the agent's NextRound
     (`replacement_rule.py:716-722`).
   - Fix: B1's swap path closes such a row as `removed_by = "B1"`. State that `rr_track` (unlike `rr_log`) is expected
     to differ after the first B1 event.
5. **Exact sign-test floor for adoption.**
   - Condition 2 passes with only 4 gains and 0 losses on distinct Stage A deals: the normal lower end is +0.00002, and
     the one-sided exact sign p is 0.062.
   - Add "Stage A net flips >= 5", or "one-sided exact sign p <= 0.05 on Stage A's discordant pairs". The null rate is
     already low (check 6), so this is not blocking.
6. **Validity floor on the scorer.** Bring Round 27's S2 into sections 6 and 7: B1's `preflight_fail + scorer_fail +
   current_fail` over its attempts must be <= 1%, otherwise no adoption or go and the result goes to the council. B1
   admits new pairs to scoring, so the rate can rise.
7. **Go rule per copy.** Add "trades in every copy" (as section 6 condition 4) to section 7 condition 3. My r2 term 1
   asked for the trade count per copy.
8. **Disclosure in sections 4 and 6.**
   - "The Stage A block's 240 did not [shape the choice]" is true of the forks. However, Round 27's committed Stage A
     readout (`round27/stageA/readoutA.json`, `stops_by_ante`) already showed 805 Ante 8 floor stops on that block.
   - The facts addendum also described the Stage A forks' boss mix before section 6 was drafted. Stage A has more near
     misses than Stage B (19% of losses against 12%; not significant, z about 1.4).
   - No B1 outcome exists on either block, so the estimate is unbiased for that block. Say both facts in one sentence
     each.
   - Also state that sections 6 and 7 together give two routes to "helps" (adoption, then Stage 2's HELPS).
9. **Say that section 7 only works with section 6.**
   - With adoption switched off, P(go) at +0.20 points is 0.15 at 4.56% flips per triggered pair, 0.015 at 6% and 0 at
     8% (check 6).
   - The N cap allows about 14 single-copy discordant pairs, and the floor needs 9 net.
   - If the council strikes section 6, a positive ending becomes almost unreachable. That is consistent with my r2 terms,
     but section 7 should say it.
   - Nit: 3/1,800 rescaled to 5,550 games is 9.25 net flips. "9" rounds down, which favours going.
10. **Round 29 in every ending.**
    - Section 8 names LHF only for the pilot stop. Say Round 29 is LHF after adoption too, with LH2RR78B1AOa4 as its
      baseline. It waits only if Stage 2 runs.
    - If Stage 2 runs, pin its control identity so LHF can reuse those control games (my r2 note, "Shared controls").
11. **Small build items.**
    - Extend the `run_job` guard (`rust_shop_panel.py:295-299`) to pin B1's constants (`B1_ACTIVE == B1_CONFIG`).
      Today it checks only `ACTIVE == CONFIG` and `RR_ACTIVE == RR_CONFIG`, which B1's explicit `Config(reserve=0)`
      passes, so a test-modified B1 config would not be caught.
    - B1's rerolls must raise `_max_steps` as `reroll()` does.
    - `b1_*` row fields must appear on the B1 arm only, or the Stage 1a end-to-end compare fails.
    - Add a smoke coverage rule: at least one executed B1 trade, otherwise a supplement on 963020-963059 copies s2-s3, as
      Round 27 required for a 7-8 swap.
12. **`illegal` before `floor0` hides the floor.**
    - The engine makes Reroll legal exactly when a free reroll remains or `price <= dollars - bankrupt_at`
      (`legal.rs:146-148`, `:185`). Without Credit Card, `bankrupt_at` is 0.
    - So with the gate order `illegal`, then `floor0`, `floor0` can fire only for a Credit Card holder. Every ordinary
      out-of-money stop will be named `illegal`.
    - Either swap the two gates or state this in section 3. The order goes into the `b1` digest, the stops-by-name
      readout and the floor-0 test.

## Checks I ran (one core, nice 19)

1. **The pool from the raw ckpt files** (my own script, not `data_facts.py`).
   - Stage B: 625 played treatment games. Exit-23 stops: floor 113, cash_joker 73, swap 6, outcome 3, cap5 3.
     Floor stops by copy 40 / 28 / 45, on 81 deals, 28 won.
   - Stage A: 1,178 games. Floor stops 240 (78 / 76 / 86), on 173 deals, 68 won.
   - All 353 floor stops have `ante == 8`. Both TSVs equal the raw sets exactly.
   - The 5 `illegal` stops are at the deals and cash the plan gives.
2. **Digests** (`replacement_rule` import): R 1a1ade4acaf6, R at reserve 0 1751dbeada56, RR c0a5989a4cf8, RR78
   8c0bc9282171. All match the plan.
3. **Models.** `jobs/round27/run/runs/.../shop13c_s{1,2,3}/final.zip` sha256 164f0d2c / e0a25f7e / 68de30e4, equal
   to `shop20/results/out/pins.txt`.
4. **Code read** (`replacement_rule.py` 374-388, 470-550, 1300-1550; `rust_scripted_shop.py` 1555-1600, 1680-1780).
   - `fire_rr` writes its summary into every `rr_log` row before it returns. A continuation after it leaves `rr_log`
     byte-identical.
   - The reserve test uses raw `dollars`, so reserve 0 forbids `a < 0` even with Credit Card.
   - The estimator is rebuilt per evaluation from `deal*100+visit`, so the draws are the same at every look.
   - `reroll()` asserts `rr_floor` before and after, so B1 needs the floor argument the plan names.
   - The engine's `spend_ok` and Reroll legality (`legal.rs:146-148`, `:185`) allow cash down to `bankrupt_at`. This
     confirms the facts file's Credit Card reading.
5. **Smoke record (adv).** `smoke.json` coverage: 19 late rerolls followed by scoring, 2 late swaps. The per-deal table
   is in should-fix 1.
6. **A model of the decision rules** (`sim.py`, `sim2.py` in my scratchpad).
   - Setup: the real 353 pairs on the real deals, independent flips per triggered pair, gains only on lost games and
     losses only on won games. The 15-trade condition is not modelled. This is a model, not a measurement.
   - Null at 4.56% flips per triggered pair: P(adopt) 0.009, P(go) 0.001, P(harm) 0.020.
   - Null at 1-8% flips: P(adopt) 0.006-0.012.
   - +0.20 points: P(adopt) 0.61. +0.10 points: 0.13. +0.30 points at 6% flips: 0.88.
   - Section 10 cost: (353 + 388) x 356 s / 8 x 1.05 = 4.6 h + 5.0 h. It matches.

Taken from the facts files without re-running or reading:
- the Linux and Mac per-game costs;
- the engine reroll and RNG-stream reading;
- Credit Card on deal 966106;
- the boss and near-miss tables, except the totals I recounted in check 1;
- the panel route (`--lh-deal-list`, `--list-sha256`, the manifest pre-check), apart from the `run_job` guard, which I
  read;
- the `round27_check.py` reuse table.

## On the ordering of the identity gate (item c)

The order smoke, Stage 1a, identity gate, then Stage 1b is correct.
- The gate must hold before any B1 game, because the pool was selected on the Mac record.
- Running the stages one after the other costs the same Linux compute as running them together, and it reveals no B1
  outcome.
- The gaps are in what the gate compares and in what happens on a failure, not in the order: should-fix 1-3.

## Answers to Q1-Q5

- **Q1 (pool of 353, fixed now): agree.**
  - It is fixed before any game, rebuilt from pinned raw files, and verified exactly (check 1).
  - It gives about 3x the forks for about 3x the Linux hours. Taking 113 first and 240 later would add a look.
  - Keeping the 5 `illegal` stops outside the trigger is correct. RR78 never stopped on its floor there.
- **Q2 (adoption on the held-out Stage A block): agree, with should-fix 5 and 8.**
  - Why it is legitimate:
    - The deals are consecutive seeds that were not chosen for B1.
    - B1 has no fitted constant.
    - The trigger is fixed before the two arms diverge.
    - No B1 outcome has ever been observed on any block.
    - The Stage B pairs that shaped the choice serve only as a sign check.
  - That makes Stage A a fair, if spent, sample for B1's effect. "Spent" here means RR78 was played on those deals
    before; it does not mean B1 was tuned on them.
  - Conditions 2-4 are strict enough in type-I terms: about 1% under the model's null, below a fresh test's 2.5% one-sided.
  - The thin spot is very sparse counts (4-0). Should-fix 5 closes it.
- **Q3 (B1's free choices): agree.**
  - Looks before money, a $0 floor on raw `dollars`, a $0 trade reserve through R's own raw-dollar test, and the same
    seeds at every look. Each can be implemented exactly (check 4) and adds no new parameter.
  - The no-debt rule is right and sufficient. The `reserve` test catches `a < 0` under Credit Card, and the floor0 gate
    catches rerolls.
  - The cost (looks can starve a buy) is stated.
  - Implementation detail: B1 must use its own floor argument to `reroll()`, never `rr_floor`.
- **Q4 (go rule and budget): agree; it meets my r2 terms 1, 2 and 4.**
  - Net flips >= 9 (term 1 rescaled; nit in should-fix 9), N sized from the pilot's measured sd for +0.20 points
    (term 2), a 2,000-deal cap of about 17-21 Mac hours, and the guards unchanged (term 4).
  - Add trades per copy (should-fix 7) and state that the go rule rarely fires on its own (should-fix 9).
  - A stop at the pilot is the expected outcome, as the plan says.
- **Q5 (endings): agree.**
  - The wording "descriptive on spent deals, never 'B1 does not work'" and the baseline staying LH2RR78AOa4 on a stop
    are right.
  - Round 29 = LHF without a new choice-of-lever council (my r2 term 3) is right, with Sol r2's conditions as blocking
    items for LHF's own plan council.
  - Extend it to the adopted ending (should-fix 10).

VERDICT: DISAGREE
