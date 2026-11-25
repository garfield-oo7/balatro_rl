# Round 33 Step 1 pre-registration: v1 DRAFT (not frozen)

Drafted 26 Nov 2026, about 03:10 SGT, by the Step 1 design sub-agent (Opus 5.5).
- **Agreed text:** `round33/lever_decision.md` (council passed at r3). T1 and T2 appear here in substance, and the gates
  verbatim.
- **Facts:** `round33/facts/step1_facts.md`, cited below as "facts 1.4" and so on.
- **Status:** a draft for the plan council. The open questions in section 13 block the freeze.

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
- **Policy mask:** the list of actions the network itself is allowed to pick at that moment. R's own checks use the
  engine's base mask, which can be wider.
- **Copy-deal:** one trained copy playing one game seed.

## 2. Hypothesis

These copies reach qualifying Ante 4-6 exits where R's chosen pair is legal for the policy often enough to teach. Gate
2 asks for at least 264 of 900 copy-deals. Executing R on all 15 copies also gains at least +0.24 blinds per game
(gate 3).

**Expected result, stated before the run (facts 7).**

| Source | Share of copy-deals |
|---|---:|
| Gate 2 needs | 29.3% |
| shop21, older copies | 28.9% |
| Sol's planning value | 20% |

At the central forecast the teacher most likely stops. T3 already makes Round 33 a facts step. A pass would show more
exposure on these copies than on the older ones.

## 3. Build and runs

**Build base:** code commit `4f60b4ee2`, Stage C's code merged into `round33`. `HEAD` `63e591a14` has the same
`scripts/`, `native/` and `tests/` (facts 1.1). The build list is in facts 1.9.

**Not yet tested on this head (facts 1.10):**
- AO1C itself, against C2-O;
- `rao` with AO1C;
- `rr78` with AO1C;
- R evaluated without acting at Antes 7-8;
- `Rebuilt` on live AO1C states;
- the Stage C recorder streams and validity after a scripted trade.

**Copies.** The 15 Stage C P copies `shop26c2p{1..5}_s{1,2,3}+ov2`, pinned by their sha256 (facts 2.3). They are
copied from the `archive` paths by explicit copy and checked by sha256.

**Deals.** Spent 939000-939999 only (facts 4).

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
     is executed. The policy masks are checked only after R has chosen.
  2. If R's chosen pair passes, its sale is checked in the live **pre-sale policy mask**.
  3. The sale is then stepped on an **isolated copy** (`shop26_stage_b.Rebuilt`, as a scripted step), and the buy is
     checked in that copy's **post-sale policy mask**.
  4. Isolation is asserted around the whole call.
- **Qualifying exit:** Ante 4-6, at least 5 held jokers, at least $25 at the exit, and no joker sale or purchase by the
  agent in that visit. Antes 7-8 are logged and descriptive only.
- **Positive copy-deal.** T1's words: "The gate counts the first legal R pair per copy-deal on qualifying Ante 4-6
  exits."
  - **Proposed reading:** a copy-deal is positive if, at **any** of its qualifying Ante 4-6 exits, R's chosen pair
    passes, its sale is legal in the pre-sale policy mask and its buy is legal in the post-sale policy mask. The first
    such exit is the one recorded.
  - **Not decided:** two readings differ from this and are left to the council (Q1). One is Sol r1's "first passing
    exit", which counts only if the first passing exit is legal, a stricter reading that can lower the count against
    264. The other is whether a legal non-chosen passing pair counts.
- **Fully scored negative exit:** a qualifying exit where R scored the current board and every eligible pair with no
  failure and nothing passed. It is taken from a copy-deal with no R pass at any qualifying Ante 4-6 exit. The first
  such exit per game is kept (Sol r1; Q2).
- **Records:**
  - the usual panel streams;
  - an every-exit log: R's row, each mask result, and the qualifying-filter fields;
  - for each game's positive: both masks, the resolved sale and buy actions, and a compact state receipt (snapshot,
    `rebuild_state`, observation sha256), gzipped;
  - the same receipt for the kept negative.

### (b1) RAO1C: the gating arm

- **Arm:** AO1C plus `rao=True`. R acts alone on the current shelf at Antes 4-6, before AO1.
- **Copies and deals:** all 15 copies x 939000-939999 = 15,000 games.
- **Records:** the usual panel streams plus `rao_log`, `rao_track` and the `rao_*` row fields.
- **Control:** the C2-O records of the same copies on the same deals. No new AO1C run.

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

| Check | When | What must hold |
|---|---|---|
| I0 identity batch | On the run host, at the build commit, before (a) and (b) | (i) AO1C equals its C2-O record on every game played: the merged head, two changed files. (ii) Shadow on against off: identical reset hash and per-step (step, action, post-step hash) trace, with isolation asserted around each shadow call. (iii) RAO1C and RR78AO1C traces equal the AO1C trace up to their first rule step. (iv) For each executed R trade, the `Rebuilt` copy stepped through the sale reproduces the live post-sale observation, mask and table. Games: 8 per lineage on the slot-1 copies (24), picked from the fit list to cover an agent sale, purchase, reroll and AO swap. If fewer than 2 R trades and 2 RR rerolls are covered, more games are added in hash order, up to 60 per arm. The batch also prices worker-s and bytes per game per arm (section 9). |
| I1 (a) | After (a) | All 900 games equal their C2-O records. |
| I2 (b1) | After (b1) | A game with no R trade equals its C2-O record throughout. A game with a trade equals it up to the first `"RAO"` event: events before it, `ao_log` and `row.visits` of earlier visits, `blinds` and `hands` rows before that blind. |
| I3 cross-check | After (a) and (b1) | On the three slot-1 copies x 300 deals, b1's first trade per copy-deal (visit, sold sort id, bought sort id) equals (a)'s first R pass at **any** Antes 4-6 exit in its every-exit log, before the qualifying filter and the policy mask (Opus r3 note 3). A copy-deal with no b1 trade has no such pass. |
| I4 (b2) | After (b2) | Prefix equality up to RR78's first action (an `"RAO"` swap or an `"RR"` reroll). |

**What a failure does.**
- I0 fails: nothing launches. The cause is diagnosed and fixed under section 12. I0 reruns.
- I1, I2, I3 or I4 fails: the affected run's readouts are **unresolved**. That much is T1's text. Two parts are
  **proposed**, not agreed text: that one failure makes the whole run unresolved (Q8), and that an unresolved (a) or
  (b1) stops the teacher. T2 says "unresolved, which stops" only for gate 2's missing scores; this extends it (Q4).
- A remainder in I3 is explained before any (a) or (b1) gate number is read.

**Descriptive, after I3 passes.** Each b1 first trade is classified as one of: a qualifying exit with both masks legal
(an (a) positive); a non-qualifying exit (agent traded that visit, fewer than 5 jokers, under $25); or a pair the
policy mask rejects. Such trades can change later exits (Sol r3).

## 5. Readouts

**(a)**, per lineage and split:
- confirmed positives;
- R passes rejected by the pre-sale mask, and by the post-sale mask;
- unscored qualifying exits, by failure kind;
- fully scored negatives;
- positives by Ante 4/5/6;
- Antes 7-8 passes (descriptive);
- sold and bought joker classes;
- for each copy-deal whose chosen pair was rejected, whether another passing pair was legal (descriptive, Q1).

**(b1)**:
- R trades per copy and games with at least one trade;
- RAO1C minus C2-O per copy, per lineage and pooled, with its copy-level SE and a 95% interval (descriptive);
- wins per arm (descriptive);
- undo rate: the share of R's bought jokers the agent later sells, and of sold keys it buys back (`rao_track`);
- R failure counts;
- RAO1C worker-s per game;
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
- `P` = confirmed positive copy-deals, pooled over 900;
- `P[l,fit]`, `P[l,probe]` = the same per lineage l in {s1, s2, s3} and split;
- `N[l,probe]` = probe copy-deals of lineage l with a kept fully scored negative exit;
- `U` = allocated copy-deals with no confirmed positive and at least one **unscored** qualifying Ante 4-6 exit
  (`current_fail`; a `preflight_fail` or `scorer_fail` with no passing pair scored; or a mask check that raised).
  `U` is counted pooled and per cell. Under the proposed reading of a positive ("any qualifying exit", section 3(a)),
  an unscored exit can hide a positive at any point in the game. Under Sol r1's "first passing exit" reading, only
  unscored exits before the first pass count (Q1).

A floor with threshold T on a confirmed count C:

| Condition | Result |
|---|---|
| C >= T | passes |
| C + U < T | **stop** |
| C < T <= C + U | **unresolved**, which stops |

Gate 2 is `P` against 264. Gate 1 is `P` against 180, each `P[l,fit]` against 30, each `P[l,probe]` against 15, and
each `N[l,probe]` against 15. Missing scores never help a negative count. A pass therefore always rests on confirmed
counts: missing labels are counted pessimistically for a pass (Sol r1).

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
  unresolved. **Proposed, not T2's text:** an unresolved gate 3 stops the teacher (Q4).
- Conflict line: if gate 2 stops while D >= +0.317, the close-out records the conflict.

**Gate 4.** Not computed in Step 1. Step 1 reports the within-lineage sd of the 15 copy means on 939000-939999:
AO1C (C2-O) = 0.2283 [recomputed, facts 7] and RAO1C (measured). Gate 4 later uses the larger of these and 0.233
(Q3).

**Order of reading.** I1-I3 first, then gates 1-3 printed together, then b2's readouts after I4.

## 7. Stop rules and caps

Caps from T1:

| Run | Time cap | Disk cap | Cut policy |
|---|---|---|---|
| (a) | 0.5 active Mac h | 0.5 GB | |
| (b1) | 2.5 active Mac h | | never cut |
| (b2) | 1.5 active Mac h | | the first run cut if caps bind; gates nothing |

- **Active Mac hours:** wall time while the run's processes run on the Mac. Paused (`kill -STOP`) and sleep intervals
  are not counted.
- **Disk cap for (b1) and (b2):** set from I0 as 1.25 x the measured bytes per game x games, logged before launch (Q7).
- **"Never cut"** means b1's copies and deals are never reduced. "Cut first" means that if I0's prices show the three
  runs cannot all fit their caps on the available workers, b2 is not launched or is stopped first.
- **A run stops** at its time or disk cap, on any identity mismatch, or on any isolation, `HalfSwap`, validity or
  execution assertion. Its readouts are then unresolved (T1). **Proposed (Q4):** for (a) or (b1) that stops the
  teacher.
- **No amendment** for a case the frozen allocation cannot reach (process rule 3).

## 8. Order, host, monitoring

**Order:**
1. Build on Linux, tests first.
2. Minimum tests (`notes/minimum_tests.md` 1-3, 5).
3. One smoke on the fixture block 989000-989099.
4. I0 on the run host.
5. (a), then (b1), then (b2), one at a time.
6. I1-I4.
7. Gates and readouts.
8. A fresh Sol result review (protocol step 6).
9. Routing (section 10).

**Host.**
- The Mac when it is idle (`ssh mac uptime`, no project job) and on charge. It plays AO1C about 2.6 times cheaper per
  game than Linux (facts 5.1).
- Linux reproduces C2-O exactly (320/320 games, facts 3), so it is a valid fallback. Its caps need a conversion (Q5).
- Each run's shards are pinned to their host by a **stable host id**: the Mac's `IOPlatformUUID`, Linux
  `/etc/machine-id`. The host name is recorded but never compared (facts 6; the Mac's `ioreg` read is unverified and
  is checked at build time). I0 runs on every host that plays a shard. By default every run uses one host. A Linux
  share of b1 happens only under Q6.
- **Workers:** sized from `scripts/machine.py` at each launch. A split panel gives each process games in proportion
  to its workers (AGENTS.md).

**Mac power rule.** Before each Mac launch, run `ssh mac 'pmset -g batt'` and put the line in the launch row. On
battery: ask the owner and start a 5-minute timer. With no answer or a no, run on Linux and log which happened.

**mac-claim row.** It is written before I0 and holds the runs, workers, caps, host id and `pmset` line. A release row
follows after the last run.

**Monitoring.**
- Each Mac run is launched with `nohup caffeinate` and an exit file, plus a Monitor until-loop over `ssh` on that
  file, so the thread wakes when it ends. A Linux run is a systemd user unit. Each run gets `--out`, so it resumes per
  game.
- A 2-hourly heartbeat (`schedule_task`, bound to the run thread) checks progress (ckpt lines), worker-s per game
  against I0's price, and `du` against the disk cap.
- Every result row is logged in the campaign log in UTC. The owner reads times in SGT.

## 9. Expected cost and disk

Priced from cited rates (facts 5). **I0 reprices them.**

| Run | Games | Worker-s per game | Mac h at W=11-15 | Raw disk |
|---|---:|---|---|---|
| I0 | about 100-180 | about 7 | about 0.02 | about 0.03 GB |
| (a) | 900 | 6.3-7.0 | 0.11-0.16 | 0.2-0.35 GB |
| (b1) | 15,000 | 6.2-6.8 | 1.72-2.58 | about 2.9-3.0 GB |
| (b2) | 7,500 | 7.3-8.1 | 1.01-1.53 | about 1.45-1.65 GB |
| **Total** | | | **about 2.9-4.3** | **about 4.6-5.0 GB raw**, about 0.5 GB after `finalize_panel.py` |

- At 11 workers, b1's upper estimate (2.58 h) is over its 2.5 h cap, and b2's (1.53 h) is over its 1.5 h cap. If I0
  prices b1 above 2.5 h at the workers `machine.py` allows, the run thread does not launch b1 as planned and takes
  Q6's route. If it prices b2 above 1.5 h, b2 is cut (section 7).
- Job copies go in `jobs/round33/{build,run}` (APFS clones on the Mac). The 15 models add 107 MB.
- Close-out: `finalize_panel.py` on every out, `retention.md`, a second copy on the other machine, `archive/round33/`.
- Linux runs the build, tests, the comparator and the readouts: a few hours at most, 2 cores for the readouts.

## 10. What each outcome leads to

| Outcome | What happens |
|---|---|
| Gates 1-3 all pass (teacher survives) | The R-only **mechanism screen** (Sol r1 "What comes after" 1) goes to its own pre-registration and plan council. Gate 4 applies later, after a teacher spike prices its lanes. Nothing trains in Step 1. |
| Any gate stops (or, as proposed in Q4, an (a)/(b1) readout is unresolved) | Round 33 closes with Step 1's facts. A new council starts from (b2) and RRL's facts. RRL may be reopened only with a measured forecast of about +0.17 blinds. |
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
- **Process note rules 1-5.** Feasibility (rule 1) is stated in section 2 and facts 7.
- **Storage rules** (AGENTS.md). No file is removed without the owner's approval of a path list.

## 12. Review plan (process note rules 2 and 4)

| Tier | What | How |
|---|---|---|
| Full review, a fresh Sol, at most 3 rounds | Code where a defect could admit the wrong evidence or move a gate: the identity comparator and prefix rules (I0-I4); the route admission (deal lists, the 15 model pins, code pins, host id); shadow isolation and the two mask checks; the gate script (section 6 counts, `U`, D, SE). | |
| One Sol round with named probes | Low-impact input validation of artifacts the code itself writes: manifest JSON types, malformed log rows, file read errors. | No second round unless a probe fails. |
| Tests first | A fix under 10 lines named by a probe goes to one child, which commits the red test and then the fix. | |
| Plan council | This draft goes to the Sol + Opus council (AGENTS.md Autonomy, at most 3 rounds). It settles section 13 and freezes (sha256 + log row). | |

## 13. Open questions (block the freeze)

Each question has a recommendation.

| # | Question | Recommendation |
|---|---|---|
| Q1 | What does T1's "first legal R pair per copy-deal on qualifying Ante 4-6 exits" mean? (i) Any qualifying exit where R's chosen pair is legal in both masks (this draft), or (ii) only the first exit where R passes (Sol r1, "from its first passing exit")? And does a legal non-chosen passing pair count? | (i), with the chosen pair only (Sol r1: "Count R's selected pair only when both actions are policy-legal"). Report the (ii) count and the non-chosen fallback count descriptively. |
| Q2 | Which exits count as "fully scored negative"? | Only `no_pass` with the current board and every eligible pair scored, with no failure or degenerate pair. Exclude `no_offer` and no-eligible-pair exits. Take them only from copy-deals with no R pass at any qualifying Ante 4-6 exit (Sol r1, "each game without a passing trade"). |
| Q3 | Which spread is "Step 1's measured P spread" for gate 4? | The larger of the AO1C (0.2283) and RAO1C within-lineage sds on 939000-939999, then the larger of that and 0.233. |
| Q4 | Does an unresolved (a) readout, or an incomplete or unresolved b1, stop the teacher? This extends T2, which says "unresolved, which stops" only for gate 2's missing scores. | Yes. T1 says "never cut" and that a failed identity check or cap leaves the readout unresolved, and a gate that cannot be read cannot pass. |
| Q5 | If the power rule moves a run to Linux, how do the Mac-hour caps convert? | Play I0 on both machines (about 0.05 h each). Convert each cap by the measured games-per-second ratio, logged before launch. |
| Q6 | What if I0 prices b1 above 2.5 Mac h at the available workers? | Launch b1 only with enough workers. Otherwise run a proportional share of b1's copies on Linux at the same time: Linux is identical (facts 3), and only Mac hours count against the cap. Failing both, b1 is unresolved. |
| Q7 | What disk-cap margin over I0's measured bytes? | 1.25 times. |
| Q8 | Does one identity failure make the whole run unresolved, or can the failing game be excluded? | The whole run. A mismatch means a defect, not noise. |
| Q9 | The Stage C recorder streams (`c_*`) miss scripted R and RR steps (facts 1.6). | Document it. No Step 1 readout reads `c_*` after a game's first scripted trade. The validity variant adds R and RR steps to the step count and keeps the recorder's own count checks. Do not hook the recorder. |
| Q10 | I0's game choice and coverage rule. | As in section 4: 24 games, extended to at most 60 per arm for coverage. |
| Q11 | The Mac host id (`IOPlatformUUID`) was not read: this design step was limited to ls, sha256 and pmset on the Mac. | Read it at build time (no sudo) and pin it in the route manifest. |
| Q12 | The facts read the stopped Linux C2-O shard (320 games), which row 1316 says "is never read". It served only as an engine-identity diagnostic. | Accept it as a diagnostic: it enters no verdict. Log a row saying so. |
| Q13 | Should F1 (compressing the Linux C2-O copy, waiting for Agam) wait until Step 1's comparisons are done? | No need: the comparator reads `.jsonl` and `.jsonl.gz`. The Mac archive keeps uncompressed originals until F2. |
