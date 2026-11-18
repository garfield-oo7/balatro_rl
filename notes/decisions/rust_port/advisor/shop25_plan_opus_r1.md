DISAGREE

# shop25 plan review, round 1 (Opus 5.5, high; council member beside Sol)

Plan reviewed: `notes/decisions/rust_port/shop25_plan.md` (DRAFT at 4579daca1). Read-only review; diagnostics on 1 core
from Round 24's saved exits (`archive/round24/replay_{952000,c2,c3}/exits/`, the LH2RAOa4 reference on deals
952000-952449) and shop21's committed Stage B records (`data/shop21_rao_952000/`). Scripts are in my session scratchpad;
the numbers below are enough to reproduce them.

**Overall.** The rule spec is close to sound. It reuses R unchanged, and the engine facts it relies on hold (see
"Checked"). Two things stop me from agreeing. First, the rule spends money that has score value on 16% of the firings
where it would reroll. Second, Stage B will probably cost two to three times what the plan prices, and Stage A has no
stop rule that would avoid that cost when the cheap stage already shows harm. Both fixes are small.

## BLOCKING

1. **Rerolls burn money that Bull and Bootstraps turn into score.** The plan's premise (section 1: "paid for with
   money the agent does not use") is false when the board holds a class C joker. Facts O2 say so ("there the spare is
   not idle"). shop21 section 9's cash edit shows the size of the effect: one Bull sample went from 2,590 to 6,290 and
   one Bootstraps sample from 2,590 to 3,990, between $0 and $50. Bootstraps and Bull are also among R's most-bought
   keys (31 and 10 of 455 swaps, shop21 Stage B readout). On the saved reference exits, a static replay of the RR
   condition (outcome `no_pass` or `no_offer`, `dollars - reroll_cost >= 25`) gives 6,844 rerolling firings. 1,085 of
   them (15.9%) hold Bull or Bootstraps: copy 1 249/2,323, copy 2 391/2,341, copy 3 445/2,180. RR would spend about $28
   there (mean 4.0 rerolls, copy 1) at a known score cost. Its k >= 1 checks cannot recover that cost, because class C
   is never sold. A NMR or HURTS result would then read as "rerolls add little" while it holds a self-inflicted, unpriced
   loss.
   **Fix:** in section 3 step 3, add a condition: no reroll while any held joker is in class C (`j_bull`, `j_bootstraps`).
   Log it as its own `rr_log` stop reason (for example `cash_scaled`). Count it in Stage A. Add a boundary case to test 2.

2. **Stage B is likely 800-900 deals, not 400, and Stage A cannot stop the spend when the cheap stage shows harm.**
   - **Why the variance is larger.** Under R, only the games with a swap diverge: 375 of 1,350 in shop21 Stage B. That
     gave a per-deal sd of P of 0.9326 (recomputed from `runs.csv`, matching the readout). Under RR, a game diverges at
     its first reroll. 1,089 of 1,350 reference games (80.7%) have at least one exit that meets the reroll condition
     (372 / 369 / 348 per copy).
   - **Projected N.** Scaling the variance by exposure gives sd ≈ 0.933 × sqrt(1,089 / 375) ≈ 1.5-1.6. That is an
     estimate: per-exposed-game variance may differ. N = ceil(7.85 s² / 0.0225) then gives about 800-900 deals, or
     4,800-5,400 LH games. That is about 11-12.5 h of Mac time alone, or 50-56 h of Linux time alone.
   - **Machine time.** About 3 h of Mac time is left before 14:00 SGT once the freeze, build, tests, smoke and Stage A
     are done. Most of Stage B would then run on Linux for about two days.
   - **The plan.** It prices only N = 400 (sections 5, 6). Its only harm stop under AO is "upper end below -0.15", which
     needs a point estimate near -0.3. Yet AO transferred to LH almost exactly for R: Stage A RAO - AO was +0.313 and
     Stage B P was +0.340 (`shop21/results/stageA/stageA_readout_v2.txt:3`, `stageB_readout.txt`). Under the plan as
     written, a Stage A showing a significant AO loss (for example -0.20 ± 0.18) would still launch a two-day LH stage.

   **Fix, two parts.**
   - (a) Stop rule 4 becomes: *the upper end of the 95% interval of RRAO - RAO is below 0*. Cite R's AO-to-LH transfer as
     the reason.
   - (b) The sizing record prints the projected Stage B games and wall-clock time under the section 6 split, assuming
     the Mac stops at 14:00 SGT. If N > 600, the council confirms the launch before any Stage B game, in the same way
     as the existing N > 1,000 clause, with that budget in front of it.
   - Section 5's cost line states the 800-900 projection beside the N = 400 floor.

## SHOULD-FIX

1. **Sizing proxy.** The 0.933 floor comes from R's 28% exposure, so it is probably not binding here. Apply shop21's
   observed LH/AO sd ratio instead: s_plan = max(s_A × 1.0533 × 1.129, 0.933), where 1.129 = 0.9326 / 0.8258 (shop21
   Stage B over Stage A). With this, the proxy reflects the broader divergence.
2. **Event labels for prefix identity.** Control events carry `rule = RAO`. RR must write its k = 0 swap steps (and
   any k >= 1 swap) under `rao.RULE_LABEL`, as RB did (`rust_scripted_shop.py`, the shop22 RB hook). Its rerolls need a
   distinct label (`RR`). Otherwise the `events_before` comparison fails on every game with a k = 0 swap before its
   first reroll. Test 1 (null control) must compare the `events` stream as well as the games.
3. **Agent rerolls vs rule rerolls.** `ShopController.record_action` adds every Reroll to `VisitStats.rerolls` and
   `reroll_spend` (`rust_scripted_shop.py:791-793`). Report rule rerolls separately, or Stage A's "agent rerolls" and
   visit stats are contaminated.
4. **Hook details for the build.** Re-resolve NextRound whenever RR took any step (rerolls change the table), but call
   `Tracker.swapped` only when a swap executed. R's hook currently ties both to `steps > 0`.
5. **Stop at k >= 1 when the outcome is not `no_pass`, `no_offer` or `swap`.** Say so explicitly in step 5: an outcome
   of `current_fail` at k >= 1 stops the firing and is counted in stop rule 2's numerator and denominator. `free_slot`,
   `hidden` and `stone` cannot change across a reroll: assert that.
6. **`rr_log` granularity.** Section 3 says "one row per firing" and also "R's row for each evaluation k". Freeze one
   row per evaluation, keyed (seed, visit, k), plus the per-firing summary fields. The "k = 0 equals R" gate should
   compare every R row field (pair counts, mean_old, the chosen sort ids and the rest) except `seconds`, not only the
   outcome and the choice.
7. **Cross-machine identity claim.** In Round 24, only copy 1 was replayed on Linux. Copies 2 and 3 were replayed on
   the Mac against Mac records (`round24/results/results.md`, "What ran"). Reword section 6 to "copy 1, 450 deals".
   Either add s2 and s3 to the identity check (about 8 min on the Mac, about 37 min on Linux), or state why s1 suffices.
   Also print the number of RR rerolls and k >= 1 swaps the check exercised, and require at least one k >= 1 swap. This
   is not blocking: both arms of a deal and copy run on one machine, so a platform difference would not bias P.
8. **Use the Mac window better.** Stage A on AO takes about 8 min on the Mac at W=12, against 30-40 min on Linux. Run
   it on the Mac right after the Mac's identity games, which shortens the path to Stage B by about 25 Mac-minutes, worth
   about 3-4 Linux-hours. Make the Mac's last chunks before 14:00 smaller (10 deals). Alternatively, once identity has
   passed, let Linux resume the Mac's unfinished chunk from its completed (copy, deal, arm) records instead of
   rerunning the whole chunk. Each game record is atomic, and the checker already refuses duplicates.
9. **Economy readout.** RR drains money to about $25-30 at most Antes 4-6 exits. The static replay averages $28.5 per
   rerolling firing; that is control-arm money and overstates later exits, since RR reduces their money too. Stage A
   should therefore print, by arm: money at the Ante 7 and Ante 8 shop entries, the agent's own joker buys and rerolls
   at Antes 7-8, and losses by ante (7-8 especially). Spending in scope could starve the shops out of scope.
10. **Next-blind check (shop21 rule 4), descriptive.** RR scores about 5x more offers on the same 32 sampled hands, so
    the risk of picking a lucky-looking trade (winner's curse) rises. Print shop21's matched next-blind sign check for
    first RR-only swaps, and realized r against predicted r, beside R's k = 0 swaps.
11. **Wording.** "$25 stays after paying: full interest kept" is false under Seed Money or Money Tree, which raise the
    interest cap. Narrow the wording as shop21 section 3 did, or set the floor to max(25, the live interest cap).
    Section 7's loophole line should read "never below 25 after paying" (the rule as written), not "at the moment of
    the reroll".

## Checked and found correct

- **Section 1's numbers.** 91% = (6,632 + 1,354) / 8,764 (recounted from the three `rao_log.csv` files). The spare
  money above $25 is $39 / $57 at Antes 5 / 6, and 11-22% of offers on contested boards gain 0.10 or more (facts
  sections 2 and 5).
- **Engine reroll semantics** (jackdaw source at `cb107f4`):
  - `reroll_shop` charges `current_round.reroll_cost` (`shop.rs:198-203`).
  - `calculate_reroll_cost` sets that cost to 0 while `free_rerolls > 0` (Chaos the Clown, D6 tag) and otherwise
    escalates it by +1 per reroll (`cards.rs:403-421`). So "dollars fell by exactly the live reroll_cost" holds with
    free rerolls too.
  - Reroll is legal when `free_rerolls > 0 || spend_ok(cost)` (`legal.rs:185-187`).
  - Rerolls fire `RerollShop` on held jokers (`shop.rs:228-233`), so Flash Card grows. That is a real game effect, not
    a leak.
- **Same estimator seeds across k.** `Estimator` depends only on the deck, hand and discard pool, `hand_size`, the
  blind chips and (deal, visit) (`replacement_rule.py:257-272`). A reroll changes none of these. Each k rescoring the
  current board at the lower money is correct, since Bull and Bootstraps see it. `len(ctrl.visits)` grows only on
  entering a shop (`rust_scripted_shop.py:748-753`), so `visit` is stable across rerolls.
- **No useless rerolls in practice.** All 2,618 copy-1 exits with outcome `no_pass` or `no_offer` hold at least one
  sellable class S or D joker. Only 3.3% of simulated rerolls leave too little cash for any trade (cash above $25 plus
  the largest sell value under $5). Buyable offers cost $4 or less at the 25th percentile.
- **Prefix identity and the k = 0 gate are checkable.** Production writes `events.csv` with a `rule` column in the
  control arm (308 `RAO` rows, copy 1). `shop22_check.py:466-474` already implements the `events_before` comparison.
  `rao_log` carries seed, visit, outcome and sort ids for the k = 0 match. This holds subject to should-fix items 2
  and 6.
- **Step accounting.** "RR steps = rerolls + 2 × swaps" is consistent with R's executor (cap +1 per step kept for the
  game). The rule never acts before the agent's NextRound, so it never steps in front of the policy.
- **Deals.** 963000-963249 and 964000-964999 lie in the handoff's unseen range 963000-969999 (`handoff.md:58`). None
  of them are reserved elsewhere.
- **Sizing and cost figures.** The sd of 0.9326 matches the shop21 Stage B readout. 2,400 games take about 5.6 h on
  the Mac at 100 worker-s per game and W=12, or about 25 h on Linux at about 300 worker-s per game (Round 24 copy 1:
  5.1 h for 450 games at W=8).
- **The experiment choice.** The lever is reasonable given the facts. R's swaps were worth about +1.2 blinds per
  exposed game (shop21 Stage B: mean difference +1.224 over 375 swapped games). Rerolls look likely to multiply swaps
  several-fold: the per-opportunity pass rate was about 7% at exit, and RR would make about 4 rerolls per firing.
  Exposure gates will pass easily. The open risk is cost per unit of information, which blocking item 2 addresses.
  Extending R to Ante 7 (233 near-miss losses, divergence as low as R's, N about 450) is a cheaper alternative if the
  council prefers; it is not required.
