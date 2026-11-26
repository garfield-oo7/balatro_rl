# Round 34 choice-of-lever council, round 1: Opus seat

Seat: Opus (claude-opus-5-5, high), written 27 Nov 2026, working independently of the Sol seat. Brief:
`notes/decisions/rust_port/round34/lever_brief.md`. Read-only. No games or training were run, and nothing ran on the
Mac. The diagnostics were streaming reads of existing records on Linux with `nice`, single-threaded. They took
seconds to a few minutes each. Scratch scripts are in `/tmp/round34_lever_opus/`: `tally.py`, `analyze.py`,
`checks.py`, `undo.py`, `undo2.py`, `slope.py`, `percopy.py` and `power2.py`. The built-in advisor tool (Fable)
reviewed the approach before this note was written and the draft once after. Its points are folded in.

Reading: everything the brief lists was read except these, which this seat did **not** read:
- lab-notebook entry 74;
- `round33/step1_prereg.md` sections 5-6 (only section 10 was read);
- Sol's Round 33 lever notes r1 and r3.

Round 33's numbers are taken from `round33/results/gates.txt`, the Sol result review and the records themselves.

Marks used below:
- **[recomputed]**: from this seat's scripts over the raw records.
- **[as read]**: a code or log fact that was read but not run.
- Every other number is copied from the file cited next to it.

Records read:
- (b2): `~/balatro_backup/from_mac/round33/out/b2w12/ckpt/*.jsonl.gz`, 7,342 games.
- (b1): `.../round33/out/b1/ckpt/`, 15,000 games.
- C2-O AO1C: the 15 P copies on 939000-939999, from `~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m*/ckpt/`.

## 1. Recommendation

**The RRL question first: no.** (b2), (b1) and the undo rate do not give a measured forecast of about +0.17 blinds for
RRL.
- They size the two RRL mechanisms that can be named: the network undoing RR78's buys, and the network's own rerolls
  competing with RR78 for cash.
- Both sizes are planning models built on upper-bound inputs, not forecasts. Even if training captured all of both,
  they sum to about +0.17 at most, which only touches the bar. At Round 33's capture rate of 0.5, they come to about
  +0.09. The central figure is about +0.05 (section 3.4).
- One cross-copy association, n = 15, does not support the reroll mechanism. Copies that reroll more on their own sit
  higher in the RR78 stack.
- So, under Round 33's frozen routing (`round33/step1_prereg.md` section 10), RRL stays closed.
- The R/RR78 teacher is dominated: a network that perfectly copied RR78 can only match running RR78 at test time, and
  the baseline already runs RR78 (section 7).

**Recommendation: the keep lock (RR78K).**
- **What it is.** A scripted refinement of the baseline's exit rule: the agent may not sell a joker that RR78 just
  bought until the blind after the trade is over.
- **Hypothesis.** The learned shop sells RR78's buys at 1.8 times the rate it sells its own comparable buys, and RR78's
  rate itself is half of what the agent does to R-alone buys. If some of those early sales throw the upgrade away,
  locking them adds blinds in the stack the baseline uses (LHF2RR78AOa4).
- **First step.** No training, spent deals and the existing RR78AO1C route. It costs about 0.2 Mac hours.
- **Plain statement of its odds.** The central forecast, +0.02 to +0.04 blinds, sits **under** the +0.05 kill
  (section 3.6). Step K is therefore mainly a cheap close-out.
  - It passes only if the early sales are mistakes that cost close to a whole trade's value (about 0.56 blinds per
    exposed game).
  - If it stops, it also closes the "keep what R buys" training variant (brief candidate 2) and the keep part of RRL on
    a measurement. Training cannot capture more of a mechanism than the mechanism is worth when it is imposed exactly.
  - If it passes, the result is a scripted refinement for the baseline.

This is a small lever. I do not expect it to move the win rate by itself: Round 29's LHF added +0.153 blinds and moved
wins by +0.0003 per game (README Round 29 row). I recommend it for three reasons:
- The facts below show that no candidate on the table has a central forecast above a threshold its design can detect
  within the budget.
- Of the levers that can be measured, it is the cheapest.
- Its kill can fire, and a stop settles candidate 2 with a measurement instead of a model.

If the council judges even a one-day build not worth a likely stop, close candidate 2 and the keep part of RRL on the
models in section 3.4 alone (process rule 1). Round 34 then has no lever on the table. The council should tell the
owner that, and why.

## 2. The route to the headline win rate

- **Headline stack.** LHF2RR78AOa4 (the three shop13c finals, LH v2 from Ante 4, LHF, RR78, AO). The baseline already
  runs RR78, so a refinement of RR78 lands in the headline directly. The treatment arm is LHF2RR78KAOa4 (it sets `ao`,
  so the reorder rule holds).
- **Screen stack.** RR78AO1C on the 15 Stage C P copies: the network plays the hands and the shop, RR78 acts at the
  Antes 4-8 exits, then AO1 reorders. It costs about 8.8 worker-seconds per game against about 117 for the headline
  stack. The worker-seconds come from (b2): 5,400 active seconds at W=12 for 7,342 games
  (`round33/results/b2w12/capped.json`) [recomputed]. The 117 s comes from `round29/panel/README.md:76`, as cited in
  `advisor/round33_lever_opus_r1.md`.
- **Why the screen predicts the headline for shop rules.** R's test-time effect was +0.313 with network hands (shop21
  Stage A) and +0.340 with LH hands (shop21 Stage B). These are different deal blocks, so this is a direction, not a
  ratio (`shop26/stageC/closeout/next_step_proposal.md`; `advisor/round33_lever_opus_r2.md` section 2).
- **Control.** In the screen, the same copies and deals in RR78AO1C, which is the (b2) record, completed. In the
  headline, LHF2RR78AOa4 on the same fresh deals.
- **Learned-shop route.** None from this lever. Reaching +0.17 would need about 1.9 blinds per exposed game, against a
  gross 0.74 per trade, so no reopen rule is set (process rule 3). A stop closes the keep part of the in-training
  levers.

## 3. Feasibility

### 3.1 (b2) is usable as a descriptive control and needs only completion [recomputed]

- **The 158 unplayed games are not long games cut by the cap.**
  - All 158 belong to one copy, `shop26c2p5_s3`.
  - They are the tails of that copy's chunk files: parts 0-7 are complete, and parts 8-19 hold the first 2-20 of
    their 25 deals each.
  - The time cap stopped chunks that were still running. At most one game per busy worker was in flight; the rest had
    not started.
  - Their AO1C mean is 14.78 blinds, against 14.70 on the played games. Their RAO1C mean is 14.89.
- **Prefix identity, partial check.** All 1,480 RR78AO1C games in which RR78 never rerolled or traded equal their
  C2-O AO1C record on blinds, steps and the win. As a control check on (b1), all 11,594 games without an R trade equal
  their record too. This is not I4. I4 compares every stream up to the first action. Round 34 should run it once the
  158 games are played.
- **Effect on the played deals (descriptive; the total effect of adding RR78 to these fixed copies on these spent
  deals, T1):**

  | Contrast, equal-lineage mean of 15 copies | D (blinds per game) | SD of paired copy differences | SE | Lineages s1 / s2 / s3 |
  |---|---|---|---|---|
  | RR78AO1C - AO1C | **+0.650** | 0.146 | 0.038 | +0.709 / +0.590 / +0.651 |
  | RAO1C - AO1C (same deals) | +0.251 | 0.059 | 0.015 | +0.296 / +0.250 / +0.207 |
  | RR78AO1C - RAO1C | +0.399 | 0.128 | 0.033 | +0.414 / +0.340 / +0.444 |

  The SD column is the within-lineage SD of the 15 paired copy differences.
- **Sensitivity of RR78AO1C - AO1C to how the 158 missing games are filled:**
  - +0.640 if each is filled with its AO1C result;
  - +0.643 if filled with its RAO1C result;
  - +0.329 to +0.834 at the extremes (0 or 24 blinds).
- **Wins on the played deals:** AO1C 117, RAO1C 142, RR78AO1C 198 of 7,342 (1.59%, 1.93%, 2.70%). These are
  descriptive.
- **Copy spread.** The within-lineage SD of the copy means on these 500 deals is 0.204 in RR78AO1C, 0.240 in AO1C and
  0.234 in RAO1C.

### 3.2 What RR78 does at the learned shop's exits [recomputed]

- **Activity.** Over 7,342 games, RR78 fired 55,648 times. It rerolled 65,779 times for $378,046, about $51 per
  game, and made 6,422 trades.
  - Of the trades, 1,846 were on the original shelf and 4,576 came after a reroll.
  - Per copy, RR78 acted in 74-83% of games and traded in 47-61%.
- **Stops.**
  - 36,982 of the 55,648 firings (66%) stopped at the $25 floor. RR78 is limited by cash.
  - The 5-reroll cap stopped 637 firings, and the Bull/Bootstraps cash rule 9,965.
- **Cash on entering a shop (median, played deals; AO1C / RAO1C / RR78AO1C):**
  - Ante 5: $76 / $76 / $39
  - Ante 6: $98 / $97 / $39
  - Ante 8: $146 / $148 / $83
- **The agent's own rerolls at Antes 4-8 on 939000-939499:** 16,313 with RR78 acting against 23,000 in AO1C. Per
  copy under RR78 the rate runs from 1.03 to 4.01 per game.

### 3.3 Undo: the exposure count for the keep lock [recomputed]

The counts match a later agent `SellJoker` of the same key in the same game. Rule buys are always a sale then a buy
at the exit. The like-for-like base is therefore the agent's own joker buys that follow an agent sale in the same
visit (the advisor's point).

| Record (939000-939499) | Buys | Later sold by the agent | Sold in the same ante |
|---|---|---|---|
| (b1) R's buys | 1,962 | 51.7% | 19.9% |
| (b1) agent swap buys | 14,395 | 19.1% | 8.6% |
| (b2) RR78's buys | 6,422 | 26.3% | 11.5% |
| (b2) agent swap buys | 11,770 | 14.5% | 6.6% |
| C2-O AO1C agent swap buys | 13,885 | 19.3% | 8.6% |

- (b1)'s own `removed_by` count gives 49.9% for R's buys (`advisor/round33_result_review_sol.md` section 4). The 51.7%
  above is the key-matched count, which runs close to it.
- **Where the lock would bind** in (b2), counting agent sales of an RR78 buy from `rr_track` by
  `removed_blinds_done - blinds_done`:
  - within 1 blind: 691 sales in **654 of 7,342 games (8.9%)**, 27-58 games per copy out of about 500;
  - within 3 blinds: 1,264 sales in 1,145 games (15.6%).

### 3.4 Why the records give RRL no +0.17 forecast (the brief's RRL question)

These are planning models, not training forecasts (T1). Each names the measurement it rests on.
- **Keep part.**
  - Measurement: the excess sale rate of RR78's buys over the agent's own swap buys. That is 0.263 - 0.145 = 0.118
    later sales per trade, at 0.875 trades per game, or about 0.10 excess sales per game. In the same ante it is
    about 0.04.
  - Value per trade, gross: (RR78AO1C - AO1C) divided by trades per game, 0.650 / 0.875 = 0.74 blinds.
  - Model: if each excess sale gives up 0.5-0.74 blinds, the value is about +0.02 to +0.08 at full capture.
- **Budget part.**
  - Measurement: the agent's own Antes 4-8 rerolls, about 2.2 per game (about $11). These compete with RR78 for cash
    that is limited by the floor.
  - Value per RR78 reroll: (RR78 - RAO1C) / rerolls per game, 0.399 / 8.96, about 0.045 blinds, as an upper bound.
    RR78AO1C minus RAO1C mixes the rerolls with RR78's wider scope (Antes 7-8), as Round 33's agreed text says
    (`round33/lever_decision.md` T1). It does not isolate the rerolls.
  - Model: moving all $11 to RR78 is worth about +0.09 at most.
  - **Not supported by the copies.** Across the 15 copies, a copy's own reroll rate correlates +0.59 with its RR78AO1C
    level and -0.50 with its RR78 gain [recomputed, n = 15]. This is a between-copy association, and it shares the
    copy's AO1C level with the gain. It does not show that the agent's rerolls cost blinds.
- **Sum.** About +0.17, and only at full capture of both upper-bound models. At Round 33's capture rate of 0.5 it is
  about +0.09. The central figure is about +0.05.
- **Answer: no.** A ceiling built from two planning models at full capture is not the measured forecast that Round 33's
  routing asks for. At any capture Round 33 has used, it is about half the bar. RRL stays closed unless round 2 amends
  the bar. I do not ask it to: at a central +0.05 to +0.07, a 15-against-15 verdict has 10-15% power (section 3.5).

**The lever's own forecast (the one-blind keep lock).**
- **The excess.** The lock covers the blind after the trade, so the relevant excess is the short-window one. That is
  (0.115 - 0.066) × 0.875, about 0.043 excess sales per game (same-ante rates from section 3.3).
- **The value of a trade game.** A game with an R trade gained +1.045 blinds on average over its AO1C record (3,406
  games, SD 2.64). A game where RR78 acted gained +0.819 (5,862 games, SD 2.98) [recomputed].
- **Model.** If each excess early sale gives up 0.5-1.0 blinds, the forecast is about **+0.02 to +0.04**.
- **Against the gates.** The +0.05 kill needs about 0.56 blinds per exposed game (654 of 7,342 games), and +0.17 would
  need about 1.9. The central forecast sits under the kill.

### 3.5 Detectable effects [recomputed, noncentral t by Monte Carlo, two-sided 5%, 80% power]

| Design | Copy SD | Detectable effect | Power at +0.05 / +0.07 / +0.10 / +0.15 / +0.21 |
|---|---|---|---|
| 15 vs 15 new copies (df 24) | 0.204 (RR78 stack) | 0.217 | 0.10 / 0.15 / 0.25 / 0.49 / 0.77 |
| 15 vs 15 (df 24) | 0.233 (Round 33 floor) | 0.248 | 0.09 / 0.12 / 0.20 / 0.39 / 0.66 |
| 30 / 45 / 65 per arm | 0.204 | 0.150 / 0.122 / 0.101 | |
| 15 P vs 3 shop13c (candidate 3) | 0.204 to 0.233 | 0.39 to 0.45 | |

**The keep-lock screen is a test-time rule on fixed copies, paired by copy and deal.**
- If the lock never binds, the game equals its (b2) record exactly. Greedy play is deterministic and RR78 uses fixed
  seeds, so the lock changes a game only from the first point where the agent's top choice is a locked sale.
- The effect per copy is therefore the sum of the differences in the exposed games divided by 500.
- At about 45 exposed games per copy, take a spread of 2.6-3.0 blinds per game. That is measured: the SD of the
  per-game paired differences was 2.64 in (b1)'s trade games and 2.98 in (b2)'s acting games [recomputed].
  - The per-copy SE is then about 0.035-0.040.
  - The pooled SE over 15 copies is about 0.010, so the screen detects about 0.03.
  - The kill at +0.05 is well resolved.
- Planning numbers: (b1)'s paired copy SD was 0.0469, with R acting in about 24% of games
  (`advisor/round33_result_review_sol.md` section 1). The lock acts in about 9%.

### 3.6 Kill threshold (stated now)

**Stop:** RR78K minus RR78AO1C, the equal-lineage mean over the 15 P copies on 939000-939499, has a point estimate
**below +0.05 blinds per game**.
- **Why +0.05.** It is about the effect the headline confirmation can detect (section 5). Below it, a confirmation
  could not resolve the lever even if the effect transferred in full.
- **Further stops:**
  - (b2)'s completion or its I4 identity check fails;
  - any game where the lock never binds differs from its (b2) record;
  - a skip-check game differs.
- **Odds.** The central forecast, +0.02 to +0.04, is under the kill (section 3.4), so the most likely outcome is a stop.
- **No reopen rule for the in-training levers.** A result of +0.17 would need about 1.9 blinds per exposed game, so
  that case cannot plausibly occur (process rule 3).

### 3.7 Costs, rechecked

- **A plain training lane.** Stage C's C2-O trained 30 lanes, 3 at a time, between 01:34:57Z and 07:17:09Z (5 h 42
  min; `MAXJ=3`, `shop26/stageC/c2o/c2o_queue.sh` line 10; campaign log row 1279) [as read]. That is about 34 minutes
  of wall time per lane.
  - The figure of 2.85 core-hours per lane assumes the 3 lanes filled 15 cores. Each lane ran with
    `--native-threads 4` plus its torch threads (`scripts/shop26c_mac_lanes.sh` line 122) [as read].
  - It is an upper bound and holds.
- **RR78 inside training (for RRL).** It would add 22,840 / 7,342 = 3.11 seconds of RR time per game [recomputed from
  (b2)'s `rr_seconds`].
  - Over about 9,500 games per lane, that is about 8.2 core-hours, all in the lane's main process. A lane takes about
    11 core-hours and at least about 8 hours of wall time.
  - It also needs native support for scripted sales, buys and rerolls. `step_scripted` accepts only SwapJokersLeft
    (`native/crates/balatro_native/src/native.rs` lines 190-213; `py_vec.rs` lines 232-245) [as read].

## 4. First step and its cost

**Step K (no training, spent deals, Mac or Linux).**

1. **Complete (b2).**
   - Play the 158 missing `shop26c2p5_s3` games, 939220-939499 tails, in RR78AO1C at the Round 33 launch code
     (`e0e10a1f3`), with the 15 models checked by sha256.
   - Run the I4 prefix-identity check over all 7,500 games against C2-O.
   - (b2) stays unresolved under Round 33's frozen plan. Round 34 uses the completed record as its own control under
     its own pre-registration.
2. **Arm RR78KAO1C.**
   - RR78AO1C plus a `k78` flag: the agent's `SellJoker` on a joker RR78 bought is masked until `blinds_done` passes
     the trade's `blinds_done + 1`. Every other action is unchanged, RR78's own trades stay allowed, and AO1 is kept.
   - The precedents are the sale mask on the bought copier in Stage B's `Kk` (`ARMS["KkAO2"]`) and shop05's masked
     NextRound.
   - Route admission is for the 15 P copies on 939000-939499 only.
3. **Zero-fill replay.**
   - Replay only the copy-deals whose (b2) record shows an agent sale of an RR78 buy within the window: 654 games,
     plus any of the 158 new games that qualify.
   - Add a hash-sampled skip check of about 60 non-exposed games, which must equal their record end to end.
   - Every other copy-deal counts as a difference of 0, the same design as Round 29's zero fill (README Round 29 row).
4. **Readout.**
   - The equal-lineage paired effect, its copy-level SE and the per-copy effects.
   - Descriptive: how often the lock bound, what the agent did instead (kept the joker, sold another, or exited), and
     wins.

**Cost [recomputed from (b2)'s rate, 8.8 worker-seconds per game]:**
- About 158 + 700 + 60 = about 920 games, about 2.3 worker-hours.
- About **0.2 Mac hours at W=12**, or about **0.4 Linux hours at W=6**.
- Disk about 0.15 GB (0.146 GB per 1,000 games in (b2)).
- Either machine works. If the Mac is idle and on AC, the rule says to use it.

**The result that stops it:** a point estimate below +0.05 (section 3.6).

## 5. What comes after (if Step K gives +0.05 or more)

1. **Headline confirmation.** LHF2RR78KAOa4 against LHF2RR78AOa4.
   - **Copies and deals.** The three shop13c finals on fresh 927000-929999, 1,000 deals per copy. This block is
     unspent and unreserved: campaign log rows 913 and 1222, and row 1404's recheck. No later row plays it
     [recomputed with awk over rows after 1222].
   - **Design.** Zero fill: the control plays all 3,000 games, and the treatment replays only the games where the lock
     binds, plus skip checks.
   - **Admission.** It needs LHF admission on a new route. Pinned code admits LHF2RR78AOa4 only on the Round 29 routes
     (`scripts/rust_scripted_shop.py`, the Round 29 block from line 429, "LHF2RR78AOa4 is refused on every other deal") [as read].
   - **Sizing.** Take about 9% exposure, about 270 exposed pairs and about 3.0 blinds of spread per pair. The 3.0 is
     the (b2) acting-game SD; the LH stack's own spread is not measured. The deal-paired SE is then about 0.016, which
     detects about 0.05.
   - **Verdict rule.** Round 29's: the deal-paired mean of the copies, two-sided 95%. Wins are descriptive.
   - **Cost.** About 3,000 × 117 s, about 98 core-hours, about **7-8 Mac hours** for the control, and under 1 hour for
     the treatment. The control row is also a fresh baseline record that later tests can reuse.
Total to a headline verdict: about 9 Mac hours, well inside the cap of about 30 that Round 33 used.

**If Step K stops** (the likely case):
- candidate 2 and the keep part of RRL close on a measurement;
- Round 34 closes;
- the next council starts from sections 3.4-3.5.

Those sections say that a learned-shop training lever needs either a mechanism with a measured ceiling that RR78 at
test time does not already supply, or a budget for about 30-65 copies per arm (detectable 0.15-0.10 at copy SD 0.204).
That is a decision to put to the owner plainly.

## 6. Review weight

- **Full review (at most 3 rounds), where an outcome can move:**
  - the lock mask: it masks only `SellJoker` on the locked joker ids inside the window, and never RR78's own sale;
  - the exposure list and the zero-fill identity: lock-free games equal, plus the skip checks;
  - (b2)'s completion and I4;
  - the gate arithmetic. Reuse the gate-3 code in `scripts/round33_step1.py`; it already computes the paired
    equal-lineage effect and its SE.
- **One round, with a named-probe rule:** input validation, receipts, logging and the CLI.
- **No clean-clone regression.** Neither `native/` nor the observation code changes.
- **One real-job smoke** on the new launch path.
- **Process rule 4:** a red test plus a fix under 10 lines goes to one child.
- **Target:** build and review in 1-2 days, and Step K inside one Mac half-hour.

## 7. Alternatives ranked

1. **RR78K keep lock, Step K (recommended).** About 0.2 Mac hours to a stopping result. Its central forecast is under
   its kill, so it is mainly a cheap close-out. A stop also closes candidate 2 and the keep part of RRL.
2. **RRL as a budgeted try** (brief candidate 1). There is no measured +0.17. The central forecast is about +0.05 to
   +0.07, and power is 10-15% at 15 against 15. It needs a native build and about 11 core-hours per lane. Choose it
   only if the council, with the owner's direction in mind, explicitly amends Round 33's bar. Reaching 80% power at
   +0.10 would take about 65 copies per arm.
3. **Keep-what-R-buys by training** (candidate 2). The keep lock imposes exactly the behaviour this variant would
   teach, so the lock's own value caps what it could gain; Step K settles that. The R-alone version starts with
   about 0.085 excess sales per game ((0.517 - 0.191) × 1,962 / 7,500). At 0.5-1.0 blinds each, that is about +0.04
   to +0.09 at full capture, in an arm that is not the baseline's.
4. **P copies in the baseline stack** (candidate 3). No record answers it: the only `shop26c2p*` records are AO1C,
   SHAO1C, RAO1C and RR78AO1C [recomputed with grep over `data/` and the Round 33 outputs]. It compares 15 copies
   against 3. The detectable effect is 0.39-0.45. Plain +1M continuations have been flat: shop10 -0.07, shop13 +0.08,
   shop19 +0.04 (entries 50, 53, 59). At 117 s per game it costs about 10-35 Mac hours. Drop it.
5. **R or RR78 teacher** (learned-only). It is dominated. A teacher can at most reproduce the rule it copies, and the
   rule itself can run at test time: RR78 adds +0.650 to these copies (descriptive). In the baseline it adds about
   nothing by construction. Every targeted shop-training try since the Rust port ended with no measured gain: shop04,
   shop08 and Stage C (README rows).
6. **Cash hoard through features or vouchers.**
   - Vouchers were flat: AOV minus AO -0.010 (shop19 row).
   - Under RR78, cash at Ante 6 entry is already $39, held by the floor (section 3.2).
   - A score-feature lever has no measurement and needs an observation-version build.
7. **Scripted Ante 8 and House refinements.**
   - The exposure is small. House saved 23 games and lost 13 of 3,000 (Round 29).
   - B1's last-shop spending changed the boss chips in 96 of 353 games and the result in 3 (Round 28 row).
8. **LH in the training loop.** About 100 s or more per game, so about 270 core-hours per lane. Unaffordable.

## 8. Open risks

- **Sign.** Some of the agent's later sales of RR78 buys may be good, for example a sale that frees a slot for a
  better joker. The lock can hurt, and the screen measures that too.
- **Size.** Even a pass is a small blinds effect. Round 29's +0.153 did not move wins measurably. The council should
  tell the owner plainly that this round does not train the learned shop, and why: no learned-shop candidate has a
  forecast a training design can detect within the budget (sections 3.4-3.5).
- **Transfer.** The shop13c finals with LH hands may undo RR78's buys less often than the P copies do. On the parents,
  with network hands, the within-one-blind undo was 0.05 for buys made only after a reroll and 0.13 for current-shelf
  buys (`round25/stageA/readoutA.txt`, via `advisor/round33_lever_opus_r2.md`). The confirmation's exposure could be
  lower, so the pre-registration should reprice it from the control's own record.
- **Zero-fill validity.** It rests on greedy determinism and RR78's fixed seeds. The skip checks and the lock-free
  identity test both. A mismatch stops the step.
- **(b2) completion.** It runs under a new pre-registration, not Round 33's frozen plan, so Round 33's "unresolved"
  status stands as recorded. Code drift since `e0e10a1f3` must be zero for `scripts/`, `native/` and `tests/`, or I4
  must pass at the new head.
- **Deals.** The screen uses spent 939000-939499 only. The confirmation uses 927000-929999.
  - 934000-938999 is still reserved by Stage C's freeze. Its C2 route never opened, but releasing it needs a log row.
  - 944000-949999 stays held for AO2 against AO.
  - 981000-982499 stays reserved for Round 29.
  - 983000-985999 and 953000-955999 stay behind code guards.
- **Not leaned on:** the cross-copy transfer slope from AO1C to RR78AO1C. Across the two halves of the deal block it is
  0.24 with SE 0.20, which cannot tell 0 from 1 [recomputed, `slope.py`]. Nor the -0.67 correlation between AO1C level
  and RR78 gain, which is built in, because AO1C's noise enters the gain with a negative sign.

LEVER: Keep what RR78 buys (RR78K: the agent may not sell a joker RR78 just bought until the blind after the trade is over), a scripted refinement of the baseline's exit rule for LHF2RR78AOa4, first screened with no training on the 15 Stage C P copies over spent 939000-939499 against the completed, I4-checked (b2) RR78AO1C record, by zero-fill replay of the 654 games where the lock binds plus skip checks (about 0.2 Mac hours); its central forecast (+0.02 to +0.04) is under its kill, so it is mainly a cheap close-out that, if it stops, also closes the keep-what-R-buys training variant and the keep part of RRL (RRL itself stays closed: the records give no measured +0.17).
KILL: RR78K minus RR78AO1C, the equal-lineage mean over the 15 P copies on 939000-939499, has a point estimate below +0.05 blinds per game (or (b2)'s completion or I4 fails, or any lock-free or skip-check game differs from its record).
