# Round 33 Step 1 pre-registration: v3 FROZEN (26 Nov 2026; sha256 and head in the campaign log freeze row)

Drafted 26 Nov 2026, about 03:10 SGT (v1), revised about 03:20 SGT (v2) and about 03:35 SGT (v3), by the Step 1
design sub-agent (Opus 5.5).
- **Agreed text:** `round33/lever_decision.md` (council passed at r3). T1 and T2 appear here in substance, and the gates
  verbatim.
- **Facts:** `round33/facts/step1_facts.md`, cited below as "facts 1.4" and so on, with its "Corrections after plan
  council r1" section.
- **Status:** the text to be frozen. The plan council passed at round 2 (Sol and Opus both AGREE, no blocked item).
  The freeze itself (head, sha256, log row) is the coordinator's. Section 13 records the round 1 and round 2 decisions.

## Changelog

**v3 (26 Nov 2026, about 03:35 SGT).** Folds in plan council round 2: `round33/plan_brief_r2.md` points 1-3,
`advisor/round33_plan_sol_r2.md` (Sol) and `advisor/round33_plan_opus_r2.md` (Opus), both AGREE. Wording only: no
gate value, allocation or lever text changed.
- One host rule (section 7, used by sections 8, 9 and Q5/Q6): the Mac is the launch host for (a), (b1) and (b2); I0's
  Mac price at the launch worker count replaces the pinned references; Linux only when the converted cap covers the
  arm's full game count and its disk cap; otherwise the arm waits, and an arm not started within 72 h of the freeze
  log row is unresolved. (Brief point 1; Sol and Opus accept.)
- An arm's games/s is the launch worker count ÷ I0's mean end-to-end worker-s per game, not the batch's wall-clock
  rate. The Linux rate cancels, so without a Mac I0 price (b1) and (b2) can never run on Linux; only (a) can. The Mac
  worker count in that test is the one I0 measured at. (Opus r2 section 2)
- Section 8's power rule no longer sends every arm to Linux on a no or no answer; it sends only an arm that Linux can
  finish. (Opus r2 section 2; Sol r2 point 1)
- (b1)'s pinned fallback reference is 11/7.2 games/s (was 11/6.8). Pinned references matter only when a Mac I0 price
  is missing. (Brief point 2; Sol r2 point 2; Opus r2 section 3)
- The chosen-pair mask rejection as a run-stopping assertion (section 3(a) step 4) is accepted unchanged; I0(ii) runs
  the shadow with that assertion on. (Brief point 3; Sol r2 point 3; Opus r2 section 4)
- Section 9: RR78's 2.75 s per game is time inside `fire_rr`, planning only (Sol r2 facts); I0's selection bias of
  about 1.06-1.08x and the Mac worker-count launch condition (Opus r2 section 2).
- Host ids pinned (section 8, Q11): Mac `IOPlatformUUID` 0C954A82-D967-5DA6-9D85-A6A71A8941BC, Linux
  `/etc/machine-id` ac75ff33f4294166a162f854b16a56d8 (coordinator, 26 Nov about 03:25 SGT; brief r2 "Done since").
  The Mac prices are now a launch step, not a freeze item.

**v2 (26 Nov 2026, about 03:20 SGT).** Applies plan council round 1: `advisor/round33_plan_sol_r1.md` (Sol) and
`advisor/round33_plan_opus_r1.md` (Opus), both DISAGREE. No gate value and no part of the lever changed.
- I3 is exact: b1's first trade must match (a)'s first shadow pass at the exits where b1's R guard calls R, or I3 fails
  and (a) and (b1) are unresolved. The "remainder is explained" sentence is removed. (Opus blocked item; Sol I3 text.)
- I2 and I4 prefixes are cut at the first scripted event's recorded event offset and visit, and include the completed
  blind and hands before the affected shop. A b2 game with no scripted action is compared whole. (Sol)
- The "non-chosen legal pair" readout is dropped. The policy-mask check of R's chosen pair stays, as an assertion. Under
  AO1C the policy mask equals the engine mask for joker sales and buys, so a firing is a defect. (Both seats; Opus
  section 2.)
- `U` (positive side) and the confirmed-negative count follow Sol's Q1 and Q2 texts. The 15-negative probe floor uses
  confirmed negatives only. (Sol Q1, Q2; Opus Q2)
- Cap rules: per-arm Mac-to-Linux conversion with pinned references (Q5); all of b1 on one host, no Linux share (Q6);
  disk margin over checkpoint plus final-result bytes, 0.5 GB fixed for (a) (Q7). Caps are enforced on the run host
  through the final output write, including resumed work. (Sol)
- I0: coverage miss fails the affected arm; a b2-only failure leaves only b2 unresolved. (Sol Q10)
- Run order: (a) first, I1 on its completion, I2/I3 as soon as b1 completes; a shared identity defect blocks
  dependent launches. (Sol)
- b1's price uses the end-to-end RAO minus AO worker time, not the time inside R. (Sol facts check)
- Facts note: corrections to 1.4 (the mask) and 5.1-5.2 (R's price) appended. (Opus, Sol)
- Section 13 is now "Decisions (plan council r1)". The freeze names the head it freezes at. (Opus)

## 1. Question

Before teaching the learned shop anything, Step 1 asks two questions:
1. Do the Stage C P agents often reach a shop exit where rule R would make a joker upgrade that the agent itself could
   legally make?
2. When R makes those trades for these same fixed agents, how many more blinds do they beat?

Nothing trains in Step 1. The answers decide whether a teacher is worth building (T2).

**Terms used below.**
- **R:** the score-checked one-joker replacement from shop21. At a shop exit it sells one held joker and buys one
  joker from the current shelf, if the trade raises an estimated score by at least 15% with a positive lower bound and
  leaves at least $25.
- **Shadow run:** the agent plays exactly as before, and R only writes down what it would have done.
- **Policy mask:** the mask `m` the network picks from (`rust_scripted_shop.py:2054-2068`). R's own checks use the
  engine's base mask. Under AO1C the two are equal for joker sales and buys (facts, corrections C1).
- **R guard exit:** an exit where b1's R guard calls R: the agent's greedy `NextRound` in a shop at Antes 4-6 with no
  scripted decision (`rust_scripted_shop.py:2133-2134`).
- **Copy-deal:** one trained copy playing one game seed.

## 2. Hypothesis

These copies reach qualifying Ante 4-6 exits where R's chosen pair is legal for the policy often enough to teach. Gate
2 asks for at least 264 of 900 copy-deals. Executing R on all 15 copies also gains at least +0.24 blinds per game
(gate 3).

**Expected result, stated before the run (facts 7).**

| Source | Share of copy-deals |
|---|---:|
| Gate 2 needs | 29.3% |
| shop21, older copies (R traded at any exit) | 28.9% |
| Sol's planning value | 20% |

- At the central forecast the teacher most likely stops at gate 2. T3 already makes Round 33 a facts step. A pass
  would show more exposure on these copies than on the older ones.
- Gate 3 plausibly passes: shop21 measured RAO minus AO at +0.313 ± 0.132 on older copies (Opus, Sol).
- `U` should be near 0: shop21 had 0 scoring failures in 8,978 attempts (Opus).

## 3. Build and runs

**Build base:** code commit `4f60b4ee2`, Stage C's code merged into `round33`. Later heads up to `9626f1444` have the
same `scripts/`, `native/` and `tests/` (facts 1.1; Opus rechecked at `a05fca988`). **The freeze names the head it
freezes at.** The build list is in facts 1.9.

**Not yet tested on this head (facts 1.10):**
- AO1C itself, against C2-O;
- `rao` with AO1C;
- `rr78` with AO1C;
- R evaluated without acting at Antes 7-8;
- `Rebuilt` on live AO1C states;
- the Stage C recorder streams and validity after a scripted trade.

**Copies.** The 15 Stage C P copies `shop26c2p{1..5}_s{1,2,3}+ov2`, pinned by their sha256 (facts 2.3). They are
copied from the `archive` paths by explicit copy and checked by sha256.

**Deals.** The three evidence runs use spent 939000-939999 only (facts 4). The fixture smoke (989000-989099) is a test
with its own admission and its own output folder; it is never evidence.

**Hand play.** Greedy, observation v2, the agent's own hands. Joker reorder AO1 is on in every arm.

### (a) Shadow: does R see legal upgrades?

- **Arm:** AO1C in shadow mode. It never acts, so every game must equal its C2-O record.
- **Copies and deals:** the slot-1 copy per lineage, `shop26c2p1_s{1,2,3}+ov2`, each on the same 300 deals (900
  games). The deals are 939000-939999 sorted by ascending `sha256("round33-r-shadow-v1:<deal>")`: ranks 0-199 are
  **fit**, ranks 200-299 **probe**. The list hashes to `2470e6fe...` (facts 7).
- **Upper bound (T1):** 787 qualifying copy-deals. Fit/probe bounds by lineage are 176/91, 174/92 and 165/89,
  reproduced a third time in facts 7.
- **What happens at every Antes 4-8 exit, before AO1:**
  1. R evaluates the live snapshot with exactly `fire`'s inputs: the base-mask `sellable`, `hidden` and `owns_stone`
     (`replacement_rule.py:616-629`). Its chosen pair is therefore the pair b1 would execute on the same state. Nothing
     is executed.
  2. If R's chosen pair passes, its sale is checked in the live **pre-sale policy mask** `m`, built as the network
     builds it (or with `m == env.action_masks()` asserted at that exit).
  3. The sale is then stepped on an **isolated copy** (`shop26_stage_b.Rebuilt`, as a scripted step), and the buy is
     checked in that copy's **post-sale policy mask**.
  4. **Mask assertion.** If either policy mask rejects R's chosen pair, an assertion stops the run. By code the policy
     mask equals the base mask on joker sales and buys under AO1C (facts C1), so a firing is a defect. If the copy's
     base mask refuses the buy, the run stops as b1's `HalfSwap` would; code does not rule that case out.
  5. Isolation is asserted around the whole call.
- **Qualifying exit:** Ante 4-6, at least 5 held jokers, at least $25 at the exit, and no joker sale or purchase by the
  agent in that visit. Antes 7-8 are logged and descriptive only.
- **Positive copy-deal** (T1: "the first legal R pair per copy-deal on qualifying Ante 4-6 exits"; Q1). A copy-deal is
  positive at its earliest qualifying Ante 4-6 exit where R's actual chosen pair passes and passes both policy masks.
  That exit is the one recorded. The count of copy-deals whose first R pass is itself at a qualifying exit is reported
  from the same log (descriptive).
- **Confirmed negative exit** (Q2). The first fully scored negative qualifying Ante 4-6 exit in a copy-deal with no R
  pass at any qualifying exit. At the kept exit: the current board is scored, at least one pair is eligible, and every eligible pair
  has a complete, nondegenerate score, with no pass. It is confirmed only if no unresolved scoring elsewhere in that
  copy-deal could hide an R pass; a copy-deal with any unscored qualifying Ante 4-6 exit is never confirmed (Opus Q2).
- **Records:**
  - the usual panel streams;
  - an every-exit log: R's row, each mask result, the qualifying-filter fields, the **R guard** flag (Ante 4-6 and no
    scripted decision), the visit, and the event offset;
  - for each game's positive: both masks, the resolved sale and buy actions, and a compact state receipt (snapshot,
    `rebuild_state`, observation sha256), gzipped;
  - the same receipt for the kept negative.

### (b1) RAO1C: the gating arm

- **Arm:** AO1C plus `rao=True`. R acts alone on the current shelf at Antes 4-6, before AO1.
- **Copies and deals:** all 15 copies x 939000-939999 = 15,000 games.
- **Records:** the usual panel streams plus `rao_log`, `rao_track` and the `rao_*` row fields.
- **Control:** the C2-O records of the same copies on the same deals. No new AO1C run.
- **Kept in full** even if (a) stops the teacher: b1 supplies the +0.317 conflict test and the matched comparison for
  b2 (Sol, Opus).

### (b2) RR78AO1C: facts only

- **Arm:** AO1C plus `rr78=True`. R plus up to 5 rerolls at Antes 4-8, before AO1.
- **Copies and deals:** all 15 copies x 939000-939499 = 7,500 games.
- **Records:** the usual streams plus `rr_log`, `rr_track` and `rr_*`. It gates nothing.

**Wording for every acting result.** "The total effect of adding R (or RR78) to these fixed AO1C copies on these spent
deals." It is not a ceiling on what a taught network would reach.

## 4. Identity checks

"Equal" means the following, from facts 2.2:
- every archived stream is equal, with `row` compared on its archived fields only;
- top-level `seconds` and the zero-valued `visits[].valuation_seconds` and `decision_seconds` are dropped;
- in `identity`, these keys must match: `model_sha256`, `flags`, `bell_guard`, `recorder`, `ao`, `obs`,
  `s26c.config`, `s26c.thresholds`, plus the top-level `thresholds`;
- `identity.engine`, `s26c.deps` (host) and `s26c.code` (build) are not compared with C2-O. The new route's manifest
  pins them instead;
- new streams and fields (`rao_*`, `rr_*`, R and RR config, the shadow log) are not in the archive and are checked by
  I0 only.

**Prefix** (I2, I4). The cut is the first scripted event's recorded event offset (`events_before`) and visit. The
prefix holds `events` before that offset, `ao_log` and `row.visits` of earlier visits, and the `blinds` and `hands`
rows of every blind completed before the affected shop, including the blind just finished.

| Check | When | What must hold |
|---|---|---|
| I0 identity batch | On the Mac, and on Linux before any Linux run (section 8 step 4), at the build commit, before (a) and (b) | (i) AO1C equals its C2-O record on every game played: the merged head, two changed files. (ii) Shadow on against off: identical reset hash and per-step (step, action, post-step hash) trace, with isolation asserted around each shadow call and the shadow's chosen-pair mask assertion on. (iii) RAO1C and RR78AO1C traces equal the AO1C trace up to their first rule step. (iv) For each executed R trade, the `Rebuilt` copy stepped through the sale reproduces the live post-sale observation, mask and table. Games: 8 per lineage on the slot-1 copies (24), picked from the fit list to cover an agent sale, purchase, reroll and AO swap. If fewer than 2 R trades and 2 RR rerolls are covered, more games are added in hash order, up to 60 per arm. The batch also prices each arm: mean end-to-end worker-s per game and bytes per game, on each host that plays a run, at that host's launch worker count. The Mac price replaces Q5's pinned references (sections 7 and 9). |
| I1 (a) | When (a) completes | All 900 games equal their C2-O records. |
| I2 (b1) | When (b1) completes | A game with no R trade equals its C2-O record throughout. A game with a trade equals it on the prefix. |
| I3 cross-check | When (b1) completes (after I1) | Exact, on the three slot-1 copies x 300 deals. b1's side: the visit and the sold and bought sort ids of the first executed `rao_log` firing (the `events` rows lack the ids). (a)'s side: the first shadow pass at an R guard exit, before either eligibility filter (qualifying filter, policy masks). Every copy-deal must have both sides equal, or neither. A difference, or a side without a partner, is an I3 failure. |
| I4 (b2) | When (b2) completes | Prefix equality up to RR78's first scripted action (an `"RAO"` swap or an `"RR"` reroll). A game with no scripted action equals its C2-O record throughout. |

**What a failure does** (Q4, Q8, Q10).
- **I0:** coverage is per arm: R trades for (b1), RR rerolls for (b2). An arm that still lacks coverage after 60 games
  fails I0, does not launch and is unresolved; for (b1) that stops the teacher (Q4). A failure only in b2 leaves b2
  unresolved; (a) and (b1) proceed. A failure in (a) or (b1), or a defect shared by the arms, blocks every dependent launch until it is
  corrected under section 12 and I0 reruns.
- **I1, I2, I3 or I4:** the affected whole run is unresolved (Q8). An I3 failure leaves both (a) and (b1) unresolved.
  It is diagnosed and reported. An unresolved (a) or (b1) stops the teacher (Q4).

**Descriptive, after I3 passes.** Each b1 first trade is classified at its own exit: a qualifying exit (an (a)
positive) or a non-qualifying one (agent traded that visit, fewer than 5 jokers, under $25). A first trade at a
non-qualifying exit can change later exits, and a later qualifying shadow exit can still make that copy-deal positive
(Sol).

## 5. Readouts

**(a)**, per lineage and split:
- confirmed positives;
- the count whose first R pass is at a qualifying exit (Q1, descriptive);
- unscored qualifying exits, by failure kind;
- confirmed negatives;
- positives by Ante 4/5/6;
- Antes 7-8 passes (descriptive);
- sold and bought joker classes.

**(b1)**:
- R trades per copy and games with at least one trade;
- RAO1C minus C2-O per copy, per lineage and pooled, with its copy-level SE and a 95% interval (descriptive);
- wins per arm (descriptive);
- undo rate: the share of R's bought jokers the agent later sells, and of sold keys it buys back (`rao_track`);
- R failure counts;
- RAO1C worker-s per game, end to end;
- within-lineage sd of the 15 RAO1C copy means (for gate 4).

**(b2)**, as Opus r2 lists them:
- act rate, trades and rerolls per copy;
- RR78AO1C minus C2-O per copy and pooled;
- that difference minus RAO1C's on 939000-939499: the joint effect of rerolls and the longer ante scope (Sol r3: it
  cannot separate them);
- RR78's k=0 current-shelf trades at Antes 7-8;
- undo rate and floor-stop share;
- the agent's spend before RR78 fires;
- RR seconds per game;
- copy sd at 500 deals, noted as inflated by deal noise.

**Stage C recorder streams (Q9).** No readout interprets `c_*` rows after a game's first scripted action, including an
RR reroll without a trade. The recorder's own count checks stay, and the validity variant reconciles R and RR steps.

## 6. Routing: the T2 gates, verbatim, with their computation

T2 (`lever_decision.md`): **The teacher stops if any one of these holds:**
1. (a) gives fewer than 180 of 900 positive copy-deals, or any lineage has under 30 fit or 15 probe positives, or under
   15 fully scored negative probe exits.
2. (a) gives fewer than **264 of 900** confirmed positive copy-deals. Missing scores that could change a stop make the
   result unresolved, which stops.
3. The pooled (b1) effect, RAO1C minus AO1C over the 15 copies with equal lineage weights, has a **point estimate below
   +0.24 blinds**. It is reported with its copy-level SE.
4. Later, after a teacher spike prices its lanes, the size-specific gate applies: b1 below mde(n)/0.5 at the n the cap
   allows. The copy sd is the larger of Step 1's measured P spread and **0.233** (Opus r3 note 1). At 45 copies per arm
   that is about +0.27 to +0.28 (Sol r3).

If gate 2 stops the teacher while b1 is at least +0.317, the stop stands, and the close-out records the conflict for the
next council (Opus r3 note 2).

### Computation

**Gates 1-2 (from (a)).**

Counts:
- `P` = confirmed positive copy-deals (section 3(a)), pooled over 900;
- `P[l,fit]`, `P[l,probe]` = the same per lineage l in {s1, s2, s3} and split;
- `N[l,probe]` = probe copy-deals of lineage l with a confirmed negative exit (section 3(a));
- `U` = positive-side unresolved copy-deals (Sol Q1): a copy-deal without a verified positive in which a qualifying
  exit has an unresolved current score, candidate preflight or score, or chosen-pair mask check that could hide a
  positive. `U` is counted pooled and per cell.

A floor with threshold T on a confirmed positive count C:

| Condition | Result |
|---|---|
| C >= T | passes |
| C + U < T | **stop** |
| C < T <= C + U | **unresolved**, which stops |

- Gate 2 is `P` against 264.
- Gate 1 is `P` against 180, each `P[l,fit]` against 30 and each `P[l,probe]` against 15, by the table above.
- Each `N[l,probe]` is compared with 15 directly: `N[l,probe] >= 15` passes, anything less stops. Nothing is borrowed
  from `U`.
- A pass therefore always rests on confirmed counts.

**Gate 3 (from (b1)).**
- For copy c (5 per lineage): `D_c = (1/1000) x sum over d in 939000-939999 of (blinds_RAO1C(c,d) - blinds_C2O(c,d))`,
  with `blinds` = `row.blinds`. These are paired per deal.
- Lineage mean: `D_l = mean of its 5 D_c`.
- Pooled: `D = (D_s1 + D_s2 + D_s3) / 3`. With 5 copies per lineage, equal lineage weights equal the plain mean of the
  15.
- `s_w^2 = sum over l, c of (D_c - D_l)^2 / 12`. `SE = s_w / sqrt(15)`, df 12. This is the same copy-level structure
  as C2-O's B_O, with one paired arm.
- **Stop if D < +0.24.** SE and the t(12) 95% interval are reported, not gated.
- Gate 3 is computed only on a complete b1: 15,000 games that pass validity and I2/I3, within the cap. Otherwise it is
  unresolved, which stops the teacher (Q4).
- Conflict line: if gate 2 stops while D >= +0.317, the close-out records the conflict.

**Gate 4.** Not computed in Step 1. Step 1 reports the within-lineage sd of the 15 copy means on 939000-939999:
AO1C (C2-O) = 0.2283 [recomputed, facts 7; Sol and Opus reproduced it] and RAO1C (measured). Gate 4 later uses the
larger of these and 0.233 (Q3). The 45 copies per arm in gate 4's text is illustrative; gate 4 needs a later measured
spread and an affordable copy count (Sol).

**Order of reading.** I1-I3 first, then gates 1-3 printed together, then b2's readouts after I4.

## 7. Stop rules and caps

Caps from T1:

| Run | Time cap | Disk cap | Cut policy |
|---|---|---|---|
| (a) | 0.5 active Mac h | 0.5 GB, fixed | |
| (b1) | 2.5 active Mac h | 1.25 x I0's bytes per game x 15,000 | never cut |
| (b2) | 1.5 active Mac h | 1.25 x I0's bytes per game x 7,500 | the first run cut if caps bind; gates nothing |

- **Active Mac hours:** wall time while the run's processes run on the Mac, summed over every resumed segment. Paused
  (`kill -STOP`) and sleep intervals are not counted.
- **Bytes per game** (Q7): checkpoint plus final-result bytes, measured together by I0 for each arm, logged before
  launch.
- **Host rule and Linux conversion** (Q5, Q6; plan council r2 point 1). This is the one host rule; sections 8 and 9
  follow it.
  - **The Mac is the launch host** for (a), (b1) and (b2).
  - **An arm's games/s on a host** = that host's launch worker count ÷ I0's mean end-to-end worker-s per game for that
    arm on that host at that worker count. It is not the wall-clock throughput of the I0 batch, which its slowest
    games set.
  - **Mac price.** I0 on the Mac measures each arm's price at the Mac launch worker count: the count `machine.py`
    printed, which I0 actually ran at. That price replaces the pinned references below. The prices and worker counts
    are logged before launch, the Mac count in the mac-claim row.
  - **Linux cap** = Mac cap x (Mac games/s ÷ Linux games/s), per arm, in Linux wall hours. The watchdog enforces it.
    A Linux launch therefore needs two I0 prices: the Mac one decides whether the arm can run there, and the Linux
    one sets the cap.
  - **Linux only when it can finish.** An arm may launch on Linux only when the power rule keeps the Mac unavailable
    and the converted cap covers the arm's full game count, including the final write: Linux cap x Linux games/s =
    Mac cap x Mac games/s >= the arm's games. I0's bytes per game must also project the whole arm within its disk
    cap. The Linux rate cancels, so the time test holds exactly when the Mac, at I0's Mac price and worker count,
    would finish the arm within its own cap. Linux never rescues an arm that does not fit on the Mac at that count.
  - **Otherwise the arm waits** for the Mac. An arm not started within 72 h of the freeze log row is unresolved; for
    (a) or (b1) that stops the teacher (Q4).
  - **Pinned references** (fallback): 11/7.0, 11/7.2 and 11/8.1 games/s for (a), (b1) and (b2). They matter only when
    a Mac I0 price is missing. Then (b1) and (b2) can never run on Linux: Mac cap x reference admits 13,750 of b1's
    15,000 games and about 7,333 of b2's 7,500. Only (a) can (about 2,829 against 900).
- **Enforcement:** the time and disk caps are enforced on the run host through completion and the final output write,
  including resumed work. A heartbeat alone does not enforce them.
- **"Never cut"** means b1's copies and deals are never reduced. "Cut first" means that if I0's prices show the three
  runs cannot all fit their caps on the available workers, b2 is not launched or is stopped first.
- **A run stops** at its time or disk cap, on any identity mismatch, or on any isolation, mask, `HalfSwap`, validity
  or execution assertion. Its readouts are then unresolved (T1). For (a) or (b1) that stops the teacher (Q4).
- **No amendment** for a case the frozen allocation cannot reach (process rule 3).

## 8. Order, host, monitoring

**Order:**
1. Build on Linux, tests first.
2. Minimum tests (`notes/minimum_tests.md` 1-3, 5).
3. One smoke on the fixture block 989000-989099, with its own admission and output.
4. I0 on the Mac (the launch host), and on Linux before any Linux run (section 7).
5. (a). I1 when it completes.
6. (b1). I2 and I3 as soon as it completes.
7. (b2). I4 when it completes.
8. Gates and readouts.
9. A fresh Sol result review (protocol step 6).
10. Routing (section 10).

A shared identity defect found at any check blocks every dependent launch until it is corrected. A run already
unresolved stays unresolved.

**Host.**
- **The Mac is the launch host** for (a), (b1) and (b2), run when it is idle (`ssh mac uptime`, no project job) and
  on charge (section 7). It plays AO1C about 2.6 times cheaper per game than Linux (facts 5.1).
- Linux reproduces C2-O exactly (320/320 games, facts 3). It is a fallback for an arm only under section 7's test:
  the Mac is unavailable under the power rule and the converted cap covers the arm's full game count. Without a Mac
  I0 price that holds for (a) only.
- **One host per run** (Q6). All of an arm runs on one admitted host, at a worker count that fits its cap. If the arm
  can neither launch on the Mac nor pass section 7's Linux test, it waits; an arm not started within 72 h of the
  freeze log row is unresolved.
- Each run is pinned to its host by a **stable host id** (Q11): the Mac's `IOPlatformUUID`
  0C954A82-D967-5DA6-9D85-A6A71A8941BC, Linux `/etc/machine-id` ac75ff33f4294166a162f854b16a56d8 (read by the
  coordinator, 26 Nov about 03:25 SGT). The host name is recorded but never compared. I0 runs on every host that
  plays a run.
- **Workers:** sized from `scripts/machine.py` at each launch, and the price rechecked at that worker count. An arm
  launches on the Mac only at a worker count W at which I0's price for that arm fits its cap:
  W >= games x I0's worker-s per game ÷ cap seconds. For b1 that is W >= 15,000 x price ÷ 9,000 s: for example 12
  workers at 7.2 worker-s, 13 at 7.8. `machine.py` printed 11 on the Mac on 25 Nov (facts 5.4); C2-O ran at 15. If
  `machine.py` allows fewer, b1 waits (section 7). A split panel on one host gives each process games in proportion
  to its workers (AGENTS.md).

**Mac power rule.** Before each Mac launch, including I0, run `ssh mac 'pmset -g batt'` and put the line in the
launch row. On battery: ask the owner and start a 5-minute timer. With no answer or a no, an arm runs on Linux only
if it passes section 7's Linux test: (a) always, (b1) and (b2) only with a Mac I0 price that makes them fit.
Otherwise it waits for the Mac, under the 72 h clause. Log which happened. This narrows AGENTS.md's Linux fallback to
arms that Linux can finish within their caps (plan council r2 point 1).

**mac-claim row.** It is written before I0 and holds the runs, the Mac worker count, caps, host id and `pmset` line.
After I0 it adds each arm's Mac price. A release row follows after the last run.

**Monitoring.**
- Each Mac run is launched with `nohup caffeinate` and an exit file, plus a Monitor until-loop over `ssh` on that
  file, so the thread wakes when it ends. A Linux run is a systemd user unit. Each run gets `--out`, so it resumes per
  game.
- A cap watchdog on the run host stops the run at its time or disk cap (section 7).
- A 2-hourly heartbeat (`schedule_task`, bound to the run thread) reports progress (ckpt lines), worker-s per game
  against I0's price, and `du` against the disk cap.
- Every result row is logged in the campaign log in UTC. The owner reads times in SGT.

## 9. Expected cost and disk

Priced from cited rates (facts 5 and corrections C2). **I0's end-to-end price decides every launch.**

| Run | Games | Worker-s per game | Mac h at W=11 | Mac h at W=15 | Fits cap at W=11 if | Raw disk |
|---|---:|---|---|---|---|---|
| I0 | about 100-180 | about 7 | about 0.02 | about 0.02 | | about 0.03 GB |
| (a) | 900 | 6.3-7.0 | 0.14-0.16 | 0.11-0.12 | <= 22 worker-s | 0.2-0.35 GB |
| (b1) | 15,000 | 5.8-7.2 | 2.20-2.73 | 1.61-2.00 | <= 6.60 worker-s | about 2.9-3.0 GB |
| (b2) | 7,500 | 7.3-8.1 | 1.38-1.53 | 1.01-1.13 | <= 7.92 worker-s | about 1.45-1.65 GB |
| **Total** | | | **about 3.7-4.4** | **about 2.8-3.3** | | **about 4.6-5.0 GB raw**, about 0.5 GB after `finalize_panel.py` |

- b1's range is AO1C's 5.06-5.68 worker-s plus shop21's paired end-to-end RAO minus AO, +0.750 to +1.506 s per game
  (older copies, AO; corrections C2). It is not the 0.87-0.92 s spent inside R. The lower end is optimistic: copy 3's
  end-to-end delta is below its time inside R.
- b2's range adds RR78's 2.75 s per game. That figure is time inside `fire_rr` (the probe sums `row.rr_seconds`
  apart from whole-game seconds; Sol r2), not end to end. It is for planning only; I0's end-to-end price decides
  launch.
- At W=11 the upper ends of b1 and b2 are over their caps; at W=15 both fit. If I0 prices b1 over its cap at the
  workers `machine.py` allows, b1 waits for a Mac slot that fits (Q6, section 8 Workers), under the 72 h clause. If
  it prices b2 over its cap, b2 is cut.
- **I0's game choice biases its price up a little** (Opus r2 scan of the C2-O archive, Mac `seconds`, six P copies).
  I0's games are picked for coverage and mostly reach Ante 4; games with at least 9 blinds beaten cost 1.06-1.08
  times the all-game mean. The price is used as measured, never discounted. The bias only uses headroom: b1 fits at
  W=15 for any selection ratio up to 1.25 (9.0 ÷ 7.2); at about 7.2 x 1.08 = 7.8 worker-s it needs W >= 13.
- **The Linux route** (section 7). The Linux run may play Mac cap x Mac games/s games. With a Mac I0 price for b1 of
  7.2-7.8 worker-s at W=15, that is about 17,300-18,750 games against 15,000, so b1 can finish on Linux. Without a
  Mac I0 price the pinned references admit 13,750 of b1's 15,000 games and about 7,333 of b2's 7,500, so neither can
  run on Linux; (a) can (about 2,829 against 900). Stated before the freeze (process rule 1).
- Job copies go in `jobs/round33/{build,run}` (APFS clones on the Mac). The 15 models add 107 MB.
- Close-out: `finalize_panel.py` on every out, `retention.md`, a second copy on the other machine, `archive/round33/`.
- Linux runs the build, tests, the comparator and the readouts: a few hours at most, 2 cores for the readouts.

## 10. What each outcome leads to

| Outcome | What happens |
|---|---|
| Gates 1-3 all pass (teacher survives) | The R-only **mechanism screen** (Sol r1 "What comes after" 1) goes to its own pre-registration and plan council. Gate 4 applies later, after a teacher spike prices its lanes. Nothing trains in Step 1. |
| Any gate stops, or an (a)/(b1) readout is unresolved (Q4) | Round 33 closes with Step 1's facts. A new council starts from (b2) and RRL's facts. RRL may be reopened only with a measured forecast of about +0.17 blinds. |
| Gate 2 stops while b1's D >= +0.317 | The stop stands. The close-out records the conflict for the next council. |
| (b2) fails identity or its cap | Its readouts are unresolved. Routing is unchanged, since b2 gates nothing. |

## 11. Hard constraints

- **Joker reorder:** AO1 runs in every arm (AO1C, shadow, RAO1C and RR78AO1C all set `ao`). `ao_check` and
  `finalize_panel` must pass on every out. New route constants join `tests/test_ao_rule.py`'s scan.
- **No reward term.** Nothing trains.
- AO1 stays out of the baseline. The baseline is still LHF2RR78AOa4.
- Round 32's records are not this lever's input (T4). No Round 32 per-cell change is evidence for a strategy
  (round 1 brief).
- **Spent deals only:** 939000-939999. The ledger is rechecked at freeze (facts 4).
- **Process note rules 1-5.** Feasibility (rule 1) is stated in sections 2 and 9 and facts 7.
- **Storage rules** (AGENTS.md). No file is removed without the owner's approval of a path list.

## 12. Review plan (process note rules 2 and 4)

| Tier | What | How |
|---|---|---|
| Full review, a fresh Sol, at most 3 rounds | Code where a defect could admit the wrong evidence or move a gate: data admission (deal lists, the 15 model pins, code pins, host id); the identity comparator and prefix rules (I0-I4); shadow isolation and the mask assertion; the step reconciliation; the gate script (section 6 counts, `U`, `N`, D, SE). | Named probes for provenance or parser cases that can change admission. |
| One Sol round | Low-impact input validation of artifacts the code itself writes: manifest JSON types, malformed log rows, file read errors. | No second round unless that round finds a defect. |
| Tests | The existing minimum checks and one fixture smoke. A fix under 10 lines named by a probe goes to one child, which commits the red test and then the fix. | |
| Plan council | Passed at round 2: Sol and Opus both AGREE (AGENTS.md Autonomy). The coordinator freezes v3 (sha256 + log row, naming the frozen head). | |

Opus r1 would review shadow isolation and the mask checks in one round; Sol's full review is kept as the stricter text.

## 13. Decisions (plan council r1)

| # | Question | Decision | Source |
|---|---|---|---|
| Q1 | Which exits make a copy-deal positive? | The earliest qualifying exit where R's actual chosen pair passes both masks. Report the first-passing-exit count from the same log. No rebuilds for non-chosen pairs. "A copy-deal without a verified positive enters positive U if a qualifying exit has an unresolved current score, candidate preflight or score, or chosen-pair mask check that could hide a positive. Include partial scoring with a mask-rejected chosen pair if a failed candidate could have displaced it. Count an observed, mask-verified R choice as positive. Isolation and execution assertions stop the run." Under the mask assertion (section 3(a) step 4), the mask-rejected clause cannot arise in a resolved run. | Sol Q1; Opus Q1 and section 2 |
| Q2 | Which negatives count? | The first fully scored negative qualifying Ante 4-6 exit in a copy-deal with no R pass at a qualifying exit, confirmed only when unresolved scoring elsewhere in that copy-deal cannot hide an R pass. At the kept exit: a scored current board, at least one eligible pair, and complete, nondegenerate scores for every eligible pair. The 15-negative probe floor uses confirmed negatives only, without borrowing positive U. A copy-deal with any unscored qualifying exit never counts. | Sol Q2; Opus Q2 |
| Q3 | Gate 4's measured spread | The larger of the AO1C and RAO1C within-lineage copy spreads, then the larger of that and 0.233. | Both accept |
| Q4 | Does an unresolved (a) or b1 stop the teacher? | Yes. | Both accept |
| Q5 | Cap conversion to Linux | As amended by r2 point 1 (section 7): per arm, Linux cap = Mac cap x (Mac games/s ÷ Linux games/s), each games/s = launch workers ÷ I0's mean end-to-end worker-s per game on that host. I0's Mac price replaces the pinned references (11/7.0, 11/7.2 and 11/8.1 games/s), which apply only when no Mac I0 price exists. Inputs logged before launch. | Sol Q5; r2 point 1-2 |
| Q6 | b1 over its cap at the available workers | As amended by r2 point 1: all of an arm on one admitted host at a worker count that fits the cap. Wait for an allowed Mac slot, or run on Linux only when section 7's test passes. An arm not started within 72 h of the freeze log row is unresolved. No uncharged Linux share. | Sol Q6; r2 point 1 |
| Q7 | Disk-cap margin | 1.25 x for b1 and b2, over checkpoint plus final-result bytes measured together. (a) keeps its fixed 0.5 GB. | Sol Q7; Opus accepts 1.25 |
| Q8 | One identity failure | The whole run is unresolved. The frozen allocation is kept. | Both accept |
| Q9 | Stage C recorder and scripted steps | Keep the recorder's internal checks and reconcile scripted steps. Interpret recorder rows only before the first scripted action, including an RR reroll without a trade. | Sol Q9 |
| Q10 | I0 games and coverage | 24 games, extended in the frozen order to at most 60 per arm. If coverage is still missing, the affected arm fails I0. A b2-only failure applies to b2 only. | Sol Q10 |
| Q11 | Stable host id | Pinned: Mac `IOPlatformUUID` 0C954A82-D967-5DA6-9D85-A6A71A8941BC; Linux `/etc/machine-id` ac75ff33f4294166a162f854b16a56d8 (coordinator, 26 Nov about 03:25 SGT). | Sol Q11; brief r2 |
| Q12 | The Linux partial shard read | Already disclosed in campaign row 1398 (25 Nov 19:05 UTC, 26 Nov 03:05 SGT). Diagnostic evidence only. No new row. | Sol Q12; Opus Q12 |
| Q13 | Does F1 compression wait for Step 1? | No dependency. The comparator reads `.jsonl` and `.jsonl.gz`, and the Mac archive keeps the originals until F2. | Both |

### Decisions (plan council r2)

| # | Point | Decision | Source |
|---|---|---|---|
| R1 | Host and Linux route | The Mac is the launch host for (a), (b1) and (b2). I0's Mac price at the launch worker count replaces the pinned references, logged before launch. Linux only when the converted cap covers the arm's full game count (and its disk cap); otherwise the arm waits, and an arm not started within 72 h of the freeze log row is unresolved. Games/s is defined from I0's end-to-end worker-s per game; the Linux rate cancels. Text: section 7. | Brief r2 point 1; Sol and Opus accept; Opus r2 section 2 |
| R2 | b1's pinned reference | 11/7.2 games/s (was 11/6.8). It matters only without a Mac I0 price, when b1 cannot run on Linux at either value. | Brief r2 point 2; Sol r2; Opus r2 section 3 |
| R3 | Chosen-pair mask rejection | A run-stopping assertion, as in section 3(a) step 4. A base refusal of the rebuilt buy also stops the run. I0(ii) runs the shadow with the assertion on. | Brief r2 point 3; Sol r2; Opus r2 section 4 |

**At the freeze (coordinator):** name the frozen head; recheck the deal ledger (section 11).

**Launch steps (run thread), not freeze items:** the mac-claim row with the Mac worker count from `machine.py`; I0 on
the Mac, giving each arm's Mac price and bytes per game; the section 8 worker-count condition for each arm; I0 on
Linux before any Linux run.
