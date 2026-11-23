# Round 30 plan: DC, buy Director's Cut and reroll a deadly Ante 8 Boss (fixed shop13c finals, obs v2, no training) — DRAFT v1

Draft by the Round 30 continuation thread (Opus 5.5, high), 23 Nov 2026. Starts from the frozen Stage F facts plan
(`round30/facts_plan.md` v3, sha256 a3a4c773..., section 4 rule 2 defaults and carried requirements), its results
(`round30/facts/trackD.{md,json}`, `f4_games.tsv`, voucher lists) and the power check (`round30/power_check.md`).
Lever: council PASS r2 (`advisor/round30_lever_{sol,opus}_r2.md`); honesty ruling with five conditions in
`advisor/round30_lever_opus_r2.md` "Ruling on honesty". Baseline **LHF2RR78AOa4** (Round 29 HELPS on blinds, entry 68).
Everything this plan does not change is as frozen in `round29_plan.md` sections 2-3 (LHF) and, through it,
`round27_plan.md` and `shop25_plan.md`. Review: council of Sol (codex gpt-6.2-sol, xhigh, priority) + Opus
(claude-opus-5-5, high); passes when both AGREE with no open objection, at most 3 rounds; after 3 rounds the more
conservative option is taken and logged (AGENTS.md, Autonomy). Nothing is trained, so nothing can enter a reward.

## 0. Where the frozen defaults and carried requirements are met

| facts_plan.md section 4.2 item | Where |
|---|---|
| At most 4 active Mac hours (Stage A) | 7.4 (projected about 2.2 h; S5) |
| Reroll stop: fewer than half F4's per-copy prediction, or zero | 7.5 S1 (13 / 13 / 25 predicted on these exact deals) |
| Harm on blinds beaten before the Ante 8 Boss (0-23) | 7.5 S2, 8.6 |
| Power at min(+0.5, F4) = +0.396 within 16 active Mac hours | 7.6 sizing, 8.2; route when it does not fit: 7.6 |
| Archive replay identity on a sample of the new control route | 7.2 control rerun |
| Treatment prefix identity up to the first DC purchase | 5.3 |
| Full identity on a random sample of screened-out deals, both arms | 7.2 skip check, 8.3 screen check |
| Population weights restored for screened zeros | 5.4, 8.5 |
| Offered deals with an unlisted boss included (purchase cost) | 5.1 (eligibility does not look at the boss) |
| Live logging of offers, skips, tags, redemptions | 3.5 |
| RedeemVoucher on `v_retcon` masked in the DC arm | 3.3 |
| Purchase ante, post-purchase cash, interest, later RR opportunities | 3.5, 7.4 measures |
| Original and selected Ante 8 boss and the reroll step logged | 3.5 |
| Boss-list diagnostic allows the logged Ante 8 substitution; progression, target, win accounting stay | 6 |
| A Round 30 LHF admission | 10 |
| AO in both arms | 2, 11 (`tests/test_ao_rule.py` scan) |
| Primary of a fresh test: deal-paired win difference; wins by final boss, rerolled games apart | 8.5, 8.7 |

## 1. Question, hypothesis, forecast

**Question.** When a scripted rule buys Director's Cut and rerolls the Ante 8 Boss away from Violet Vessel, Amber
Acorn and Crimson Heart, do the fixed shop13c finals under LHF2RR78AOa4 win more games?

**Why.** The deal fixes the Ante 8 Boss (Round 29 boss list: 6,239 of 6,239 agree), so the boss is independent of
deck strength. In the 3,000 Round 29 LHF-world games the Ante 8 Boss loss rate is Vessel 0.950, Acorn 0.872, Heart
0.784, Leaf 0.437, Bell 0.379 (f4.json). A reroll draws one of the other four final bosses uniformly (F2 item 4), so
it is worth 0.332 / 0.234 / 0.124 of a win for Vessel / Acorn / Heart (in-sample).

**Hypothesis (fixed before data).** DC raises the deal-paired win rate of the three copies on fresh deals. It moves
wins, not blinds: blinds beaten before the Ante 8 Boss should not fall.

**Forecast (heuristic, not a bound).** F4 gross: +0.396 points of win rate (in-sample), +0.488 (Round 27 loss rates).
533 of 3,000 games buy, 51 reroll (13 / 13 / 25 per copy); 482 buyers pay $10 and never reroll. Net of the purchase
cost the effect is smaller, of unknown size: **at most +0.40 points gross**. The test is sized for +0.396 (section 8.2).

## 2. Design

- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4, greedy, as Round 29.
- **One change:** the DC rule (section 3). R, RR78, AO v1, LH v2, LHF, the network and the wrapper masks are
  unchanged. DC acts at two decisions only: one shop visit entry (the purchase) and the Ante 8 Boss blind select.
- **Arms:** control **LHF2RR78AOa4** (byte-identical code path); treatment **LHF2RR78DCAOa4** = LHF2RR78AOa4's ARMS
  entry plus `dc=True` (so `ao=True`, as AGENTS.md "Joker reorder: never drop it" requires).
- **Order:** draft -> council -> freeze (sha256 + commit in a log row; reserve 983000-985999 in the handoff and the
  code) -> build on branch `round30` (section 11) -> code review (fresh Sol, convergence rule) -> minimum tests ->
  smoke (Mac and Linux) -> Stage A (Mac, spent deals) -> stop rules and sizing record -> Stage B (Mac, fresh deals) ->
  verdict -> result council -> write-up and close-out.

## 3. Rule DC (to FREEZE)

### 3.1 Purchase
At the **entry of a shop visit** (the first shop state of a visit, where the recorder writes `visits[].dollars_in`),
if all hold, the scripted layer redeems Director's Cut through its RedeemVoucher table index, before the network, RR
and any other rule act at that visit:
1. the shop's voucher slot holds `v_directors_cut` and RedeemVoucher on it is in the mask;
2. `dollars - 10 >= 25` (so `dollars_in >= 35`; `bankrupt_at` is 0 on the Red Deck, White Stake);
3. the game does not own Director's Cut.
The first qualifying visit entry over all antes buys; a later visit in the same ante qualifies after an earlier visit
below $35 (as F4). Only visit entry counts: cash that rises above $35 later in the same visit (a sale) does not trigger.
It is a scripted step outside the action cap, as AOV's redemptions (`rust_scripted_shop.py:1883-1932`).

### 3.2 Reroll
At **blind select with the Boss on deck at Ante 8** (`round_resets.ante == 8`, `blind_on_deck == "Boss"`), if the boss
shown (`round_resets.blind_choices.Boss`) is `bl_final_vessel`, `bl_final_acorn` or `bl_final_heart`, the game owns
Director's Cut, `boss_rerolled` is false and `dollars - 10 >= 0`, the scripted layer issues RerollBoss once through
the scripted-only route (section 4). The new boss is whatever the engine draws. No second reroll (the engine refuses
it; the rule never tries). Then play continues as in the control (the network or LH selects the blind). Never at
Antes 1-7 (facts_plan.md F3: an earlier reroll advances the shared `'boss'` stream and redraws every later boss).

### 3.3 Retcon
In the DC arm the RedeemVoucher entries of `v_retcon` are masked out of the network's mask and every scripted rule's
choices (Retcon enters the voucher pool once Director's Cut is redeemed). Logged as a mask event when it was legal.

### 3.4 The owned-voucher bit (F2 item 8; council question Q1)
Obs v2 sets one bit per owned voucher (`observation.rs:714-721`, global [90:122]); the network has likely never seen
the Director's Cut bit set (no recorded game redeemed a voucher). Proposal: **hide it**: the DC arm zeroes the
Director's Cut bit in the observation the network reads, so the network sees the purchase only through its effect on
cash (and, at later antes, a different voucher in the shop slot). Reason: keeps the one change to the purchase and the
reroll, and limits divergence noise in the 482 buyers that never reroll (power check scenario H). Diagnostic: at every
network decision after the purchase, the DC arm also evaluates the greedy action with the bit set and logs whether it
differs (descriptive; answers F2 item 8 from live states). Alternative: leave the bit visible (the real state) and log
the counterfactual with the bit cleared. Hiding removes information; it never adds any, so it raises no honesty issue.

### 3.5 Logging (both arms unless stated)
- Every shop visit entry: ante, visit number, `dollars_in`, the voucher in the slot (key, cost), whether
  RedeemVoucher on it is legal. Every skip, tag and redemption with its step and rule label (`AOV`-style `DC` label for
  the rule's own steps).
- DC arm: the purchase (step, ante, visit, cash before and after); interest earned at each later cash-out; RR's later
  reroll and buy steps; each Retcon mask event; at the Ante 8 Boss select, the original boss, whether the rule
  rerolled, the step, cash before and after, and the selected boss; the obs-bit counterfactual (3.4).
- A per-game `dc` block: `bought`, `buy_ante`, `rerolled`, `boss_original`, `boss_selected`, `dc_steps`, counters
  that must reconcile with the event rows (checked live and by the checker).

## 4. The scripted-only RerollBoss route (native/)

- Today `native/crates/balatro_native/src/table.rs:33-34, 144-146` drops action types 21 and 22, so nothing can issue
  RerollBoss. The build adds one function on the native side that issues RerollBoss **outside the network's table and
  mask**: the greedy policy's table, mask and obs are byte-identical to today's (golden records at the build head).
- It refuses unless the phase is blind select, the Boss is on deck, and the engine's own `can_reroll_boss`
  (`select.rs:132-138`) holds. It uses the normal step accounting, cache refresh and recording, and returns the new
  boss key.
- It changes `native/`, so the clean-clone regression runs (AGENTS.md tests rule). shop26 Stage C also plans a
  `native/` change (`step_one_scripted`; `shop26/stageC_prereg.md` section 6): the two changes are sequenced or merged
  before one module build on the Mac, each with the clean-clone regression and golden records at the merged head.
- **Tests (block the smoke):** D1 the route is absent from the network's table, mask and obs (byte-identical golden
  states on a fixed deal list); D2 refused at Small or Big on deck, outside blind select, without Director's Cut, below
  $10, and a second time in one ante, each leaving the state hash unchanged; D3 on probe deal 988006 the new boss and
  the `'boss'` stream state equal Track D's replica (`round30_f2_probe.py`); D4 the recorder's next blind row carries
  the new `blind_key` and its normal target; obs v2's blind-effect block (`observation.rs:723-736`) matches the new
  boss.

## 5. Eligibility, divergence, prefix identity, zero fill

### 5.1 Purchase-qualified pair
From the **control game's** record: some visit entry with Director's Cut in the voucher slot and `dollars_in >= 35`.
In Stage B the control logs the slot live (3.5). In Stage A the archive has no slot record, so the slot comes from
the F1 no-play list for that (deal, ante), valid there because the archived games skipped no blind and redeemed no
voucher (F1 validity 3); the checker asserts both again per game. Eligibility does not look at the boss: offered
deals with an unlisted boss carry the purchase cost and stay in.

### 5.2 Divergence step
S* = the treatment's DC purchase step (the visit entry of 5.1). Before S* the treatment must play the control's game.

### 5.3 Prefix identity
For each played pair: the treatment's streams with step < S* (actions, blind rows, hand events, shop and pack events,
LH and LHF rows, RR and AO rows) equal the control's, timing and the new log fields stripped; the visit entry at S*
has the same `dollars_in` and voucher. The first DC step in the treatment equals the first qualifying visit entry
computed from the control. A mismatch fails the evidence gate.

### 5.4 Zero fill and weights
A pair that is not purchase-qualified has treatment = control by construction (no DC step can fire, and before S*
the arms play the same code path) and is filled with difference 0, after the skip check (7.2, 8.3). A deal whose F1
list offers no Director's Cut at any ante is screened out in Stage B and contributes 0 (8.3); its weight is restored
by computing the primary over all scheduled deals, screened-out deals included as zeros (8.5).

## 6. Boss list and accounting with a reroll

- The no-play boss list stays a diagnostic. In a rerolled game the recorded Ante 8 Boss differs from the list; the
  diagnostic counts it as `substituted` (logged original equals the list, and the logged selected equals the recorded
  blind key), not `disagree`. An unlogged difference stays `disagree` and is report-only, as in Round 29.
- Kept as gates in both arms: the complete Small/Big/Boss progression from Ante 1, no skipped blind, no ante decrease,
  no glyph redemption, blinds beaten from blind rows equal to the run row, every win has 24, a win ends on the Ante 8
  Boss at its normal target (`blind_choices` target of the selected boss).
- No redemption other than DC's own (and AO-free code paths) in either arm; any other redemption, or any skip, fails
  the screen gate (8.3) because it can change later vouchers.
- Per-boss Ante 8 tables show the original and the selected boss, rerolled games apart (honesty condition 4).

## 7. Smoke and Stage A (spent deals 980000-980999; descriptive, sizing and stop)

### 7.1 Smoke (Mac and Linux, at the final code, once)
Reference: the archived Round 29 LHF world (control = LHF2RR78AOa4: the played LHF game where Round 29 played one,
else the LH2RR78AOa4 control, equal by Round 29's validated zero fill). List, ranked by
`sha256("r30smoke:<copy>:<deal>")`: per copy the first 3 F4 reroll-qualified pairs, the first 3 purchase-qualified
non-reroll pairs, and the first 2 offered but not purchase-qualified pairs (24 games). Gates: prefix identity; the 6
non-qualified pairs equal end to end; Mac and Linux treatment outs equal on every stream with timing removed; at least
one purchase and one reroll per copy; for each reroll D4's checks live; the Retcon mask exercised or reported absent;
the obs-bit counterfactual logged; list finalization with an empty-copy case. Measures (for repricing only): seconds
per game by machine.

### 7.2 Stage A population and check samples
- **Treatment list:** every purchase-qualified pair of 980000-980999 (533 games, `f4_games.tsv` `buy_ante` set;
  recomputed by the checker from the archive and the F1 list), committed as `round30/stageA/pairs.tsv`.
- **Control rerun** (archive replay identity on the new control route): per copy, rank the 1,000 deals by
  `sha256("r30rerunA:<copy>:<deal>")` and take the first 4 played-LHF pairs, the first 4 fill pairs and the first 4
  purchase-qualified pairs (36 games); LHF2RR78AOa4 at the build head must equal the archive end to end (timing
  removed; a fill reference compared under Round 29's zero-fill equality rules, identity block and arm label excepted).
- **Skip check:** per copy the first 10 non-qualified pairs whose archived game ended at 15+ blinds, by
  `sha256("r30skipA:<copy>:<deal>")` (30 games); the treatment must equal the archive end to end.

### 7.3 Evidence gates (any failure: INVALID EVIDENCE, no Stage B, diagnosis to the council)
Completeness (the expected (copy, deal, arm) set rebuilt from the pinned archive, the F1 list and the hash rules;
each game once); pins and code binding (Round 29's archive hashes from `readoutB.json`, the build head, model and
wheel hashes, the `dc` block and module hash); prefix identity (5.3) on every played pair; both check samples
identical; accounting (section 6); the `dc` counters reconcile; no Retcon redemption; every reroll at Ante 8 with the
Boss on deck and a listed original boss.

### 7.4 Measures (descriptive, computed once when Stage A is complete)
- R_c = rerolls per copy; purchases per copy and by ante.
- H_A = per deal the mean over three copies of (treatment - control) blinds beaten before the Ante 8 Boss
  (min(blinds, 23)), zero-filled, mean over 1,000 deals with a 95% interval (1.96 x sd ddof 1 / sqrt(1000)), per copy.
- W_A = the same for wins (the primary's statistic on spent deals): mean, interval, wins gained and lost per copy;
  wins by original and selected Ante 8 boss and arm, rerolled games apart.
- s_A = sd (ddof 1) of the per-deal win difference over the 386 offered deals (deals with Director's Cut on the F1
  list at some ante).
- Purchase cost: cash at the Ante 8 Boss entry by arm in buyer games; interest lost; RR rerolls and buys after the
  purchase by arm; post-purchase divergence (share of buyer games whose blinds or win differ).
- Seconds per game by arm; the obs-bit counterfactual change rate per copy.
- Cost (Mac, W = 12, about 300 games per hour): 533 + 36 + 30 = 599 games, about 2.0 h (2.2 h with 10% overhead).

### 7.5 Stop rules (valid evidence; every rule that fires is reported; any one stops Round 30 before Stage B with a descriptive spent-deal result and the baseline unchanged)
- **S1 Reroll exposure:** any copy with R_c < half its F4 prediction on these deals (13 / 13 / 25, so R_c < 6.5 /
  6.5 / 12.5), or R_c = 0.
- **S2 Harm:** the upper end of H_A's interval below 0.
- **S3 Too costly:** Stage A itself over 4 active Mac hours (the stage stops where it is; a partial Stage A is
  reported as incomplete), or the Stage B projection of 7.6 outside the launch region.
- No futility rule on W_A: Stage A has about 0.18 points of standard error on spent deals, too wide to stop on.

### 7.6 Sizing for Stage B (fixed before Stage A data)
- s_plan = 1.10 x s_A. Target per offered deal δ = 0.01025 (F4's +0.3956 points over 1,000 deals divided by the 386
  offered deals; the effect over all deals of the fresh block is δ x 1,220 / 3,000 = +0.417 points).
- **N_off = ceil(7.85 x s_plan² / δ²)**, rounded up to a multiple of 50, minimum 400: nominal 80% power, two-sided 5%.
  For scale: s_A = 0.081 gives N_off = 600; 0.091 gives 750; 0.154 gives 2,150 (power check).
- Projected hours T = (3 x N_off + q_A x N_off + screen games) x t_A / 3600 x 1.10 / 12, with t_A the Stage A Mac
  worker-seconds per game and q_A = 533 / 386 treatment games per offered deal (or Stage A's measured value).
- **Launch region:** N_off <= 1,200 (the candidate block has 1,220 offered deals; N_off is a multiple of 50) and T <= 16 h: launch Stage B after the logged
  sizing record. **Council region:** N_off <= 2,440 and T <= 30 h (Opus r2's ceiling): the council chooses, with
  reasons logged, between (a) a second block checked and listed like 983000-985999 (block check, F1 lists, a new
  reservation) and (b) stopping; it never picks a smaller N_off. **Stop region:** otherwise. A stop closes Round 30 with
  Stage A's descriptive result and the mechanism readout (Ante 8 Boss win rate by arm on listed-boss arrivals,
  rerolled games apart).

## 8. Stage B: confirmation on fresh deals 983000-985999

### 8.1 Block
Candidate block 983000-985999 (Track D: unplayed and unreserved on both machines, 783 hits explained; recorded
unreserved). **Reserved for Round 30 at the freeze** (handoff and code). A dated freeze-time rescan with the Track D
method is logged. 1,220 deals offer Director's Cut at some ante on the F1 list (`voucher_list_983000_985999.tsv`).

### 8.2 Deals played
The first N_off offered deals in ascending order (the sizing record). Chunks of 50 offered deals.

### 8.3 Arms and pairs
- **Control** LHF2RR78AOa4 plays all three copies of every offered deal in the chunk.
- **Treatment** LHF2RR78DCAOa4 plays every purchase-qualified pair (5.1, from the control's live slot log), plus a
  **skip check**: non-qualified pairs whose control ended at 15+ blinds with `int(sha256("r30skipB:<copy>:<deal>"),
  16) % 10 == 0`.
- **Screen check:** the screened-out deals (no Director's Cut on the F1 list) between the first and the last scheduled
  offered deal, with `int(sha256("r30screenB:<deal>"), 16) % 40 == 0` (about 2.5%), played in both arms, all three
  copies. Gates: the control's live slot log never shows Director's Cut, no skip, no redemption, and the treatment equals
  the control end to end. Any failure is a screen failure: INVALID EVIDENCE.
- **List check (every played control game):** the live voucher slot at each visit entry equals the F1 list for that
  (deal, ante) while the game has skipped nothing and redeemed nothing. A mismatch fails the evidence gate.

### 8.4 Lists, checker, chunks
As Round 29 section 8: after a chunk's control job, `round30_check.py lists-b` validates it and derives the treatment
list; its sha256 goes into the chunk's manifest row, committed from the Linux notes checkout before the treatment
job. At readout the checker rebuilds the expected set from every chunk's controls and requires an exact match.

### 8.5 Primary P_W = LHF2RR78DCAOa4 - LHF2RR78AOa4, wins, deal-paired
Per scheduled deal, the mean over three copies of the zero-filled win difference; P_W = the mean over the N_off
offered deals, with 95% half-width 1.96 x sd (ddof 1) / sqrt(N_off). Reported also in points of win rate over all
deals of the scheduled range: P_W x (offered deals / all deals in the range), the screened-out deals entering as 0.
The verdict reads the offered-deal statistic (the two differ only by the fixed factor).

### 8.6 Verdict, in this order (strict inequalities)
1. Any gate failure: INVALID EVIDENCE.
2. P_W, its interval, per-copy differences, rerolls per copy and H_B (8.7) are always reported.
3. **HARM** = the upper end of H_B's interval below 0: no promotion whatever P_W says.
4. **HURTS** = the upper end of P_W below 0.
5. **HELPS** = the lower end of P_W above 0, no HARM, and every copy has at least `ceil(0.5 x R_c x N_off / 386)`
   rerolls (R_c from Stage A), frozen in the sizing record. A positive interval without it is INSUFFICIENT EXPOSURE.
6. Otherwise NO MEASURED READING (NMR).

### 8.7 Secondaries (declared now, descriptive)
H_B = the deal-paired difference in blinds beaten before the Ante 8 Boss (same estimator as P_W); mean blinds beaten;
wins gained and lost per copy; **wins by original and selected Ante 8 boss and arm, rerolled games shown separately**
(honesty condition 4); Ante 8 Boss win rate by arm on listed-boss arrivals (the mechanism readout); purchase cost
measures as 7.4; seconds per game; the obs-bit counterfactual; the boss-list agreement with substitutions; the
Obelisk line (standing rule).

### 8.8 Routes (fixed before data)
HELPS: LHF2RR78DCAOa4 becomes the next baseline; a descriptive 300-seed panel row on 100000-100299 (Mac, about 3 h).
The write-up says plainly that the gain comes from avoiding hard bosses and the agent is no stronger against them.
HURTS, HARM, or NMR: the baseline stays LHF2RR78AOa4, and the next lever goes to a choice-of-lever council. INVALID
EVIDENCE or INSUFFICIENT EXPOSURE: no route; diagnosis to the council. Deadline: seven days from the first Stage B
launch, as Round 29 section 8. No interim looks: per-chunk checks report validity and counts only.

## 9. Machines, chunks, monitoring
- **Mac first** (owner, 21 Nov: idle and on charge). Before each Mac launch `ssh mac uptime`, no project job running,
  `pmset -g batt` on AC (logged). On battery: ask the owner and start the 5-minute timer; without a yes, move a whole
  unstarted chunk to Linux and log the reassignment. `scripts/machine.py` printed before each launch.
- **Linux:** the smoke's identity partner, the checker, and the fallback by whole chunk. One machine per chunk.
- **Coordination:** the shop26 Stage C thread also wants Mac time; Round 30's windows are posted to it before each
  stage.
- **Wake:** a heartbeat (T3 scheduled task bound to this thread, about 2 h, armed before the first long unit and
  logged) plus a background until-loop on the marker files.

## 10. Deal permissions (frozen)
| Deals | Arms | Launch flag | Notes |
|---|---|---|---|
| 980000-980999 (smoke and Stage A lists only) | LHF2RR78DCAOa4 (smoke, Stage A, skip lists), LHF2RR78AOa4 (rerun list) | `--round30-production smoke|A` + the committed lists | bypasses the Round 29 Stage B reservation only for those exact games; LHF admitted on these routes only |
| 983000-985999 | LHF2RR78AOa4, LHF2RR78DCAOa4 only | `--round30-production B` + the sizing record + the chunk's lists | reserved for Round 30 at the freeze; every other arm refused |
| 100000-100299 | LHF2RR78DCAOa4 | strict head manifest + the HELPS receipt | only after a logged Stage B HELPS verdict |
| everything else | LHF2RR78DCAOa4 refused | | |
981000-982499 stays reserved for Round 29 and is not used. Route constants `ROUND30_ARMS`, `ROUND30_ROUTE_ARMS` join
`tests/test_ao_rule.py`'s scan. `--round30-production` is mutually exclusive with the other rounds' production flags.
Admission and receipts follow Round 29 section 10 (head manifest, committed list hashes, per-worker arm/copy/deal
check, sizing record bound to the build, chunk receipts, HELPS receipt for the panel).

## 11. Build, review, tests
- **Where:** branch `round30`, a build child (Opus 5.5 high, pstack poteto-mode) in its own worktree; notes and log
  rows from `round30-notes`. Merged by a plain merge after tests.
- **Files:** `native/` (the route, section 4); `scripts/dc_rule.py` (purchase, reroll, Retcon mask, obs-bit handling,
  logging; imported only when the arm has `dc`); `scripts/rust_scripted_shop.py` (ARMS entry, the two hooks, the
  Round 30 permission checks); `scripts/rust_shop_panel.py` (Round 30 routes); `scripts/boss_list.py` and the readers
  of F2 item 7 (substitution, per-boss tables); `scripts/finalize_panel.py` (list outputs); `scripts/round30_check.py`
  (gates, lists, sizing, readout, panel check); `tests/test_round30.py`.
- **Baseline integrity (gates before the smoke):** the control's code path byte-identical (no diff to
  `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_baselines.py`, any `V2_SOURCES` file outside the new route; obs v2,
  RR78 and LHF digests equal the recorded ones; golden network states unchanged). The Stage A control rerun proves it
  end to end.
- **Code review:** a fresh Sol reviewer of the build head (read-only), fix rounds by a fresh Opus child, at most three;
  r3 blocks only on a defect that would make a smoke, Stage A or Stage B result wrong.
- **Tests:** `notes/minimum_tests.md`; D1-D4 (section 4); purchase trigger cases (entry only, $34 vs $35, a later visit
  in the same ante, already owned); the reroll only at the Ante 8 Boss with a listed boss; the Retcon mask; the obs-bit
  hide and counterfactual; `dc` counters; the permission table row by row; checker fixtures (prefix cut at S*, a
  mismatch before S*, zero fill, a screen failure, a list mismatch, a substitution vs an unlogged disagreement, an
  empty copy list); `tests/test_ao_rule.py` with the new constants.

## 12. Cost, disk, risks
- **Cost (Mac, W = 12, about 300 games per hour):** smoke about 0.1 h per machine; Stage A about 2.2 h; Stage B at
  N_off = 600-750: (3 + 1.38) x N_off + about 9 skip games per 100 offered deals + screen checks (2.5% of the
  1.46 screened-out deals per offered deal, x 6 games) ≈ 2,800-3,500 games, about 9.5-12 h. Panel 3 h if HELPS.
- **Disk:** about 0.5 MB per game: smoke 0.02 GB, Stage A 0.3 GB, Stage B about 1.5-2 GB; job copies about 0.1 GB code
  and 22 MB models each. Close-out per protocol step 7.
- **Risks:** the net effect is below the gross +0.396 (Stage A W_A and the purchase-cost readouts show it; the test may
  end NMR); divergence noise in buyers (s_A sets N_off); few rerolls (S1, the exposure floor); cash-scaling jokers
  (Bull, Bootstraps) lose $10 of value at the Ante 8 Boss after a reroll (reported, not acted on); the obs bit (3.4);
  the shared `native/` change with shop26 (section 4); Mac availability.

## 13. What this round does not do
No training, no reward term, no change to the network's actions or mask, no reroll before Ante 8, no Retcon, no
list beyond Vessel, Acorn and Heart, no use of the 300-seed panel to pick or tune anything.

## 14. Questions for the council (r1)
1. Q1, the owned-voucher bit (3.4): hide it (proposed) or leave it visible?
2. Q2, the screen check rate (8.3): 1 in 40 screened-out deals in both arms (about 150 extra games at N_off = 700),
   or another rate or design (for example the control only, with the live slot check)?
3. Q3, the sizing target: F4's gross +0.396 (the frozen default), knowing the net effect is smaller; or a smaller
   target with the council region's extra block?
4. Q4, the council region (7.6): a second block (checked and listed at that time) vs stopping.
5. Q5, Stage A's role: the stop rules S1-S3 only (proposed), or also a futility rule on W_A?
