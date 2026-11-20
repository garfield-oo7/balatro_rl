# Round 28 plan: B1, a $0 floor and $0 trade reserve where RR78 stops on its cash floor at the last shop before the Ante 8 Boss (fixed shop13c finals, obs v2, no training) — FROZEN 21 Nov 2026

Round 28 (council PASS r2, 21 Nov 2026: `advisor/next_after_round27_{sol,opus}_r{1,2}.md`). Facts:
`round28/facts/code_facts.md` (code and engine) and `round28/facts/data_facts.md` (recorded Round 27 games, sizing,
cost, deal blocks; script `data_facts.py`, pair lists `floor_stops.tsv`, `floor_stops_stageA.tsv`). Baseline:
**LH2RR78AOa4**, Round 27's arm (HELPS, P = +0.0494 [+0.0256, +0.0733] blinds, entry 66; `round27_plan.md`, frozen at
484c685c0). Everything this plan does not change is as frozen in `round27_plan.md` (and `shop25_plan.md` through it) and
is cited, not repeated. Draft by the Round 28 thread (Opus 5.5, high). Review: council of Sol (codex gpt-6.2-sol,
xhigh, priority) + Opus (claude-opus-5-5, high); passes when both AGREE with no open objection, at most 3 rounds; after
3 rounds without agreement the more conservative option is taken and logged (AGENTS.md, Autonomy). Nothing is trained,
so nothing can enter a reward.

**Freeze (21 Nov 2026).** Council r3 (`advisor/round28_plan_{sol,opus}_r3.md`): Opus AGREE, Q4b ACCEPT; Sol DISAGREE
with 2 blocking items (empty Stage 2 chunks vs the completion gate; the sizing record vs the smoke it authorizes), each
with exact replacement text, Q4b ACCEPT. Opus r3 raised the same two as should-fixes. After 3 rounds the conservative
option is taken (AGENTS.md, Autonomy): Sol r3's two replacement texts are applied verbatim, with the editorial
should-fixes of both seats that do not change a rule. Q4b is adopted (both seats accept).

**Changes from r2** (council r2: `advisor/round28_plan_{sol,opus}_r2.md`; Opus AGREE, Sol DISAGREE with 4 blocking
items, each with exact text, all taken verbatim or nearly so):
- Live cash checks before and after each B1 SellJoker, Buy and Reroll (Sol r2 B1).
- One replay comparison rule (`shop25_check.TIMING_KEYS` removed at any depth, Round 27's identity projection), a
  defined retention prefix, and the test / smoke order (Sol r2 B2; Opus r2 SF2, SF6, SF7).
- The boss gate scoped to exit-23 pairs; full validation of Stage 2 controls before list derivation; empty chunk lists;
  the scorer ceiling in Stage 2's invalid-evidence route (Sol r2 B3; Opus r2 SF4).
- Permissions rewritten as Sol r2 B4 gives them (old admissions untouched, a verified Round 28 bypass, the fresh smoke
  outside N, B1 on smoke and panel deals) (Sol r2 B4; Opus r2 SF5).
- Smoke 2 before Stage 1a is a deliberate change from Sol r1 B3's order; Sol r2 accepted it (Opus r2 SF3).
- **One rule change for both seats (Opus r2 SF1), Q4b:** Stage 2 runs at N_run = min(N, 2,000) instead of stopping
  when N > 2,000. Both seats accepted it in r3.
- Sign-flip statistic, Monte Carlo formula and labels; scorer numerator and denominator; repricing; pilot trades per
  copy in the sizing record (Sol r2 should-fix; Opus r2 SF8).

**Changes from r1** (council r1: `advisor/round28_plan_{sol,opus}_r1.md`, both DISAGREE):
- Q2 settled the conservative way (Sol B1; Opus had agreed to the r1 rule): **both spent blocks are descriptive; only a
  fresh Stage 2 HELPS adopts B1.** Section 6 of r1 (adoption on the held-out block) is removed. Consequence stated in
  section 7: a positive ending now needs Stage 2.
- B1's failure precedence (fail-closed before any mutation), live cash checks, gate order `floor0` before `illegal`
  (Sol B2, Opus SF12).
- Execution order and the identity gate made executable: an RR78-only Linux smoke compared with the Mac smoke record
  first, skip-check pairs rerun in Stage 1a, stream presence, named exclusions, a pre-declared mismatch response (Sol B3,
  Opus SF1-3).
- A frozen deal-permission table and a fully specified Stage 2 (lists, per-chunk skip rule, readout, routes, exact
  sign-flip safeguard) (Sol B4, Opus B1).
- Should-fix items: retention of an RR buy that B1 sells, scorer-failure ceiling, trades per copy, net-flip floor 10,
  applied sizing, disclosures of the blocks' earlier uses, Round 29 in every ending, build guards.

## 0. Questions this plan settles
- **Q1 Pilot pool (section 4):** all 353 recorded exit-23 floor stops (Stage B 113 on 966000-966599 + Stage A 240 on
  964000-965249), fixed now. Both seats agreed in r1.
- **Q2 Adoption:** only through a fresh Stage 2 HELPS (section 7). Both pilot blocks are descriptive.
- **Q3 B1's free choices (section 3):** looks before money for buys, a hard $0 floor on raw cash for rerolls and trades,
  the same estimator seeds at every look of a visit. Both seats agreed in r1, with the precedence fixes now in section 3.
- **Q4 Go rule and budget (section 7):** net flips >= 10, at least 15 B1 trades with trades in every copy, scorer
  failures <= 1%. **Q4b (r3, both seats accept):** Stage 2 then runs at N_run = min(N, 2,000) deals.
- **Q5 Endings (section 8):** a pilot stop keeps LH2RR78AOa4; Round 29 is LHF (own facts and plan council, no new
  choice-of-lever council) in every ending.

## 1. Question and why it matters for the win rate
**Question.** When RR78 stops on its cash floor at the last shop before the Ante 8 Boss, does letting it spend the
rest of its money there (a $0 trade reserve on the current shelf, then rerolls down to $0) win more games?

**Why.**
- Money has almost no use after that shop: interest is paid only if the game continues past the boss, and a win ends
  the game. The two jokers that score from cash (Bull, Bootstraps) already stop RR there (`cash_joker`); Vagabond is the
  only other cash-dependent effect in the engine and was held in none of the 353 games (code facts Q6).
- RR78 stops on the floor at that shop in 113 of the 198 Stage B games that reach it (40 / 28 / 45 by copy, 81 deals),
  with a median $27 in hand (quartiles $26-29); 39 of the 113 had a trade blocked only by the $25 reserve (data facts
  1-2). 85 of the 113 lost the Ante 8 Boss.
- **The pool that a trade can rescue is small.** 66 of the 85 Stage B losses are Amber Acorn, Crimson Heart or Violet
  Vessel; only 1 of them reached 75% of the chip target; 9 of the 10 near misses (>= 75%) are Verdant Leaf or Cerulean
  Bell (data facts 3). Stage A's 240: 32 of 172 losses at >= 75% (10 of them Crimson Heart); pooled 42 of 257 (data
  facts addendum).
- **Looks and buys draw on the same money:** under a $0 floor and the cap of five scripted rerolls per exit, the $27
  buys 1-4 more looks (mean 3.00), 2.1-2.5 if $4-8 must stay for a buy (data facts 2).

**Forecast (Opus r2):** +1 to +5 net wins per 1,800 games (+0.06 to +0.28 points of win rate). The plan sizes for
+0.20 points. At this trigger the game ends at the Ante 8 Boss either way, so the paired difference in blinds beaten
equals the paired difference in wins (0 or +-1 per game); the measure is the paired win difference.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4 (pins in `shop20/results/out/pins.txt`;
  checked equal at `jobs/round27/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`, Opus r1 check 3),
  copied into the job with their training manifests and re-pinned at launch.
- **One change:** rule **B1** (section 3). RR78 (R, RR, scope 4-8, every constant, digest and `rr_log` row) runs as
  frozen; AO stays at `joker_order_rule.VERSION = 1`; LH v2 as frozen.
- **Arms:** control **LH2RR78AOa4** (frozen, Round 27); treatment **LH2RR78B1AOa4** = the control plus B1.
- **Unit:** a (copy, deal) pair; the deal is the unit of every interval (mean of the three copies per deal).
- **Order (section 10 has the gates between steps):** this draft -> council -> freeze (sha256 + commit in a log row) ->
  build on branch `round28` with unit tests that play no pool deal -> **smoke 1: RR78 on Linux vs the Mac smoke record**
  -> smoke 2: B1 on smoke deals -> **Stage 1a: RR78 reruns of the 353 pool + 35 skip pairs on Linux, identity gate** ->
  Stage 1b: B1 on the same 388 pairs -> pilot readout once -> go / stop (section 7) -> result council -> [Stage 2 on
  the Mac] -> write-up and close-out.

## 3. Rule B1 (to FREEZE)
**Trigger (pre-divergence).** The game's RR78 firing at a shop exit with `blinds_done == 23` and `ante == 8` ended with
`firing_stop == "floor"`. All three are written by RR78 before B1 acts (code facts Q3). `blinds_done == 23` at a shop
is the last shop before the Ante 8 Boss in these games: no skips, the ante never falls, the boss is drawn before that
shop (code facts Q3; measured on every Round 27 game). Other stops (`cash_joker`, `cap5`, `illegal`, `swap`,
`outcome`, `failure`, `guard`) are not triggers; Stage A's 5 exit-23 `illegal` stops (k = 0, about $3, the engine
offered no reroll) stay outside.

**Action.** A continuation after `fire_rr` returns, never inside RR78's firing (code facts Q2; Opus r1 check 4: the
firing summary is written before `fire_rr` returns, so the B1 continuation leaves RR78's firing rows untouched;
equality across runs uses section 4's comparison rule). Its own stream `b1_log`, its own
labels (`B1` for both steps of a B1 trade, `B1R` for a B1 reroll), its own counters. `k` continues from RR78's
scripted reroll count at that exit, so scripted rerolls (RR + B1) at the exit stay at most 5 (the agent's own rerolls
raise the price but are not counted, as in RR). Loop:
1. Evaluate the current shelf with R's config at **reserve 0** (`Config(reserve=0)`, digest 1751dbea), every other R
   constant unchanged, estimator and board seeds `deal x 100 + visit` as R and RR (the same draws at every look of the
   visit). R's isolation assertion is kept around the evaluation. One `b1_log` eval row.
2. **Fail closed first (Sol r1 B2):** any `current_fail`, `preflight_fail` or `scorer_fail` in the evaluation -> stop
   `b1_failure` before any step, even if a pair passed. (RR78's own precedence and rows are untouched.)
3. R's outcome `swap` (a pair passes): execute the sale then the buy through R's live executor, stop `b1_swap`.
4. Outcome not `no_pass` / `no_offer` -> stop `b1_outcome`; RR's no-offer guard -> stop `b1_guard`.
5. Gates in this order: `cash_joker` (a class C joker held), `cap5` (scripted rerolls at the exit >= 5), **`floor0`**
   (`dollars - reroll_price < 0`, raw dollars), `illegal` (Reroll not legal in the base mask). Any: stop with that
   name. (`floor0` before `illegal` so an ordinary out-of-money stop is named `floor0`; Opus r1 SF12. A free reroll has
   price 0 and passes `floor0`.)
6. One reroll at the engine price, one `b1_log` reroll row, k += 1, back to 1.
After any B1 step, the agent's NextRound choice is re-resolved (also when RR78 took no step at this exit).

**Live checks (any failure: the game is invalid evidence, Sol r1 B2, r2 B1).** Immediately before and after each B1
SellJoker, Buy or Reroll, assert raw dollars >= 0 (so a Credit Card trade from negative cash fails this check and
the game is invalid evidence, even if the estimated final cash is >= 0; no pool stop had cash below $6). A reroll's debit equals the engine price read just before the step.
Check the sale credit against the evaluated sale value, and the live buy price after the sale and before Buy against
the evaluated cost. Final dollars equal R's estimate `a` (R's executor already asserts this). A failed check or a
half-swap (sale without buy) invalidates the game. B1's steps raise the episode step cap as `reroll()` does for RR.

**Free choices, frozen (Q3).**
- *Looks before money for buys:* B1 rerolls whenever the price leaves raw cash >= $0. It holds nothing back, because a
  hold-back amount would be a parameter with no evidence behind it. Cost stated: a reroll can leave too little for the
  trade it reveals.
- *No debt:* Credit Card lets the engine's mask allow cash down to -$20 (`legal.rs:147,185`; held at 2 Stage B floor
  stops, deal 966106). B1 never relies on the mask or on `spendable_dollars` for its floor: a trade passes only with
  `a = dollars + sell_value - cost >= 0` (R's reserve test on raw dollars at 0) and a reroll only with `dollars - price
  >= 0`.
- *Kept guards:* one trade per exit (RR's and B1's together), `cash_joker`, R's classes and score check (margin 0.15,
  z 2.33, 32 samples), no use of future offers, hidden draws or boss outcomes.

**Retention (Opus r1 SF4).** A B1 trade can sell a joker RR bought at an earlier exit. B1's swap path closes that
`rr_track` row with `removed_by = "B1"` (not the default `destroyed`), and B1's own buy gets a `b1_track` row.
`rr_track` is therefore expected to differ from the control after the first B1 event and is compared only up to it.

**Consequences, stated so the checker can test them.**
1. The B1 arm's `rr_log` equals the control's in every game.
2. The arms first differ at the first event labelled `B1` or `B1R`. A trigger whose B1 loop takes no step leaves the
   game unchanged end to end, apart from the enumerated B1 additions: the `b1_log` and `b1_track` rows and `b1_*` row
   fields.
3. Off-trigger games of the B1 arm have no `b1_log` rows and zero `b1_*` counters; on-trigger games have at least one
   `b1_log` eval row.
4. Identity: the treatment's identity is the control's recorded identity plus one block `b1` = {version 1, the `rr78`
   block and its digest (8c0bc928), R config at reserve 0 and its digest, trigger, floor0 on raw dollars, scripted
   cap 5, gate order, fail-closed rule, labels, seeds, owner, digest}. R 1a1ade4a, RR c0a5989a and RR78 8c0bc928 stay
   byte-identical. `b1_*` row fields and `b1_log` exist on the B1 arm only.

**Exposure unit:** a pair is *exposed* when B1 executed a trade. Pairs where B1 rerolled without a trade are
*reroll-only*; they can still change the boss fight through Flash Card, the network's cash input or Vagabond (code facts
Q5), so they are part of the effect and reported apart, with the public cash and board change of each reroll-only flip.

## 4. Stage 1: exact-pair pilot on spent deals (Linux, descriptive)
- **Pool (Q1), fixed now:** every exit-23 floor stop in Round 27's recorded LH2RR78AOa4 games on both spent blocks:
  Stage B 113 pairs (966000-966599, `floor_stops.tsv`) and Stage A 240 pairs (964000-965249,
  `floor_stops_stageA.tsv`), 353 pairs on 254 deals (96 won, 257 lost). Rebuilt independently from the raw checkpoints
  by both seats (Opus r1 check 1, Sol r1 checks). Every other pair on the 1,850 deals is difference 0 by construction
  (section 3, consequence 2) and is zero-filled. The checker rebuilds the pool from the pinned raw outs
  (`archive/round27/from_mac/{B01..B12,stageA}_treatment/`, sha256 list committed before any game) and requires it to
  equal the two TSVs.
- **Skip checks (35 distinct pairs):** all 5 exit-23 `illegal` stops, plus, among the other exit-23 non-trigger firings
  of both blocks (`illegal` excluded from the draw), the first 10 per copy ranked by `sha256("r28skip:<copy>:<deal>")`
  (hex of the ASCII string, copy 1-3, deal decimal).
- **Disclosure of the blocks' earlier uses.** 964000-965249 was shop25's Stage B block and Round 27's Stage A block
  (its readout counted Ante 8 floor stops by ante; `round27/stageA/readoutA.json`); 966000-966599 was Round 27's Stage
  B block, whose 113 forks shaped the choice of B1. The facts addendum described Stage A's fork boss mix before this
  plan. No B1 outcome exists on either block. The pilot is therefore an unbiased estimate of B1's effect on these
  deals, but it adopts nothing.
- **Test and smoke order (Sol r2 B2):** run non-B1-game tests before smoke 1. Run tests that play B1 only after smoke 1
  passes, as part of smoke 2. For supplements, play both arms on the same pairs from the stated range. If the range
  yields no trade, stop at the smoke gate. Stage 1a must pass before any B1 game on a pool or skip pair.
- **Smoke 1 (RR78 only, before any B1 game; Sol B3, Opus SF1):** LH2RR78AOa4 copy s1 on 963000-963019 on Linux at the
  build head. Gate: the 11 pairs the Mac recorded as Round 27 smoke treatment (`archive/round27/from_mac/smoke_treatment`,
  9 with Ante 7-8 RR steps, 963000 and 963019 exit-23 floor stops) equal the Mac record under the comparison rule (on 963011 and 963013 the Mac records of the two arms differ only in
  `seconds` and `rr_seconds`; Opus r2 check 1); the other 9 (no Ante 7-8 exit,
  so RR78 = RR there) equal the archived Mac LH2RRAOa4 smoke control on every gameplay stream (identity compared apart). This is the first cross-machine test of RR78's Ante 7-8 path and costs minutes.
- **Smoke 2 (B1, smoke deals only):** LH2RR78B1AOa4 copy s1 on 963000-963019 against smoke 1's Linux control; all
  section 3 checks; at least one executed B1 trade, else a supplement of both arms on 963020-963059 copies s2-s3; no
  trade there either: stop at the smoke gate (diagnosis to the council). These deals are outside the pool, so
  no pool outcome is seen; running it before Stage 1a means a B1 code fix found here does not void 4.5 h of reruns
  bound to the build head.
- **Stage 1a, RR78 reruns (Linux):** LH2RR78AOa4 on all 388 pairs (pool + skip). **Identity gate:** each rerun equals
  its Mac record end to end. **No B1 game on a pool or skip pair before the gate passes.**
- **Mismatch response, pre-declared (Opus SF3):** stop; rerun the mismatching pairs on Linux at Round 27's build head
  2342c2b9f (`jobs/round27/run`, kept until Stage 1a passes) to separate the machine from the build; take the
  diagnosis to the council. Allowed outcomes of that council: fix and rebuild (new head, Stage 1a again), or run all of
  Stage 1 on the Mac (the record's machine) under the power rule. Never a different fork set or a mixed-machine pair.
- **Stage 1b, B1 (Linux):** LH2RR78B1AOa4 on the same 388 pairs, same build head. Each pair's control is its Linux
  rerun (which equals the Mac record).
- **Comparison rule (Sol r2 B2; applies to sections 3, 4, 7 and 9):** for every smoke, replay, prefix and `rr_log`
  comparison, remove only the named `shop25_check.TIMING_KEYS` (`shop25_check.py:128`; e.g. `seconds`, `rr_seconds`)
  from gameplay data at any depth, and compare all remaining `rr_log` fields. Use Round 27's gameplay identity
  projection (`round27_check.py:313`) and verify thresholds, models and each platform's wheel separately. Require every
  declared stream for its arm, including empty B1 streams, before comparing. At the first B1 action, compare RR
  acquisitions and retention updates recorded strictly before that step; ignore final `end_blinds_done` and removal,
  buyback and pickback updates from the cut onward in this prefix check. No-step pairs still compare the full shared
  streams.
- **Evidence gates (any failure: INVALID EVIDENCE, no readout, diagnosis to the council):**
  1. Completeness: each expected (copy, deal, arm) exactly once; a partial out is refused.
  2. Stream presence (Round 27 correction): every declared stream exists in every out before any content compare.
  3. Pins: control identity = RR78's recorded identity; treatment = it plus `b1`; each platform's wheel pinned
     separately (Mac record `cded1ff5...`, Linux `07d093d1...`); models by sha256; a strict build-head manifest on every
     Round 28 route, clean tracked gameplay files, no scorer override variables.
  4. Firing completeness and match: the whole `rr_log` of the B1 game equals its rerun's under the comparison rule.
  5. Prefix identity up to the first `B1`/`B1R` event (event lists, every complete blind row, `rr_track` prefix as in
     the comparison rule);
     a trigger game with no B1 step and every skip pair equal their reruns end to end on every shared gameplay stream,
     under the comparison rule, removing also only the enumerated B1 additions (section 3, consequence 2); section 3
     consequence 3 holds.
  6. Boss boundary and termination (Sol r2 B3): require an Ante 8 Boss row in both arms of every exit-23 pair, with the
     same blind index and boss key. For all played games, reconcile the blind counts with the runs row and require
     that a win clears blind 24 and is recorded at 24 blinds. Earlier ordinary losses are valid. Report truncations and
     dead ends separately and mark either as invalid evidence before zero-filling.
  7. Accounting: steps = agent + AO + RR rerolls + 2 x RR swaps + B1 rerolls + 2 x B1 swaps; every live check in section
     3 held; ante never falls; at most 5 scripted rerolls and 1 trade at exit 23.
- **No interim looks:** per-job checks report validity only (counts, gates, hashes); no win counts, flips or exposure
  before all Stage 1b games are done and gated. The panel's end summary on Round 28 routes prints counts and timing only.

## 5. Stage 1 measures (computed once, after every Stage 1 game)
- **P1 = B1 - RR78 paired win difference** on the 1,850 deals: per deal the mean over 3 copies of the zero-filled win
  difference; mean, 95% interval (1.96 x sd ddof 1 / sqrt(N)), the count of non-zero deals, and the deal sign-flip p
  (section 7). Pooled, per block (Stage A N 1,250; Stage B N 600) and per copy.
- **Net flips:** gains (rerun lost, B1 won) and losses (rerun won, B1 lost), pooled, per block, per copy; split into
  exposed and reroll-only pairs, and by Ante 8 Boss.
- **Mechanism:** B1 firings, looks, spend, stops by name, trades by look (the reserve-0 recheck of the current shelf vs
  later looks), cash left at the boss, the bought and sold jokers, scorer failure rate =
  (`current_fail + preflight_fail + scorer_fail`) / (`current_attempt + preflight_attempts`) over B1 eval rows, with
  numerator and denominator printed.
- **Sizing input:** s1 = sd (ddof 1) of the pooled per-deal values.

## 6. (removed in r2: adoption on a spent block; see Changes from r1)

## 7. Go rule and Stage 2 (fresh confirmation on the Mac)
**Go rule (Q4).** Stage 2 runs only if **all**:
1. every Stage 1 gate passes;
2. pooled net flips >= 10 (Opus r2's "fewer than 3 per 1,800 games" rescaled to 5,550 games is 9.25, rounded up);
3. at least 15 executed B1 trades pooled and at least 1 in every copy, and the projected Stage 2 trades per copy
   (pilot trades of that copy x N_run / 1,850) at least 5;
4. B1's scorer failure rate <= 1% (a zero denominator passes); this ceiling governs the pilot's spending decision,
   and Stage 2 has its own (route 1);
5. **N = ceil(7.85 x (1.10 x s1)^2 / 0.0020^2)**, rounded up to a multiple of 50, minimum 600. Sized for +0.20 points
   (fixed now; the pilot's own estimate is not the target). **Q4b: N_run = min(N, 2,000).** If N > 2,000, Stage 2
   still runs at 2,000 deals, and the sizing record prints the nominal power at +0.20 points for 2,000 deals.  The nominal power is
   Phi(sqrt(7.85 x 2,000 / N*) - 1.96) with N* the unrounded N (margin included); it is below 0.5 when N > about
   4,100. Before any Stage 2 game, commit the sizing record with the go decision, s1, N, N_run, actual pilot trades per
   copy, the per-copy trade projection, and a provisional Mac-hours estimate using Round 27 timing and the frozen skip
   rule. After the smoke passes and before the first measured chunk, log a separate runtime estimate using only the
   smoke timings and the frozen skip rule. Keep the committed sizing record and measured deal list fixed.

**Why Q4b (Opus r2 SF1).** Win outcomes are 0/+-1 per pair and non-trigger pairs are zero-filled, so s1 grows with the
number of flips (possibly: the placement and signs of flips within each deal also matter), and an N sized at a fixed +0.20 points grows with the effect itself. Under the r2 rule (stop when N >
2,000), Opus r2's model on the real 353 pairs (conditions 2 and 5 only, trade gates not modelled) gives P(go) 0.24-0.49
at +0.20 points, 0.04-0.24 at +0.30, 0.00-0.03 at +0.40 and 0 at +0.60 (effect only), and 0.05 / 0.001 at +0.20 points
with 2% / 4.56% baseline flips in both directions, while P(net flips >= 10) is 0.65 / 0.96 / 1.00 / 1.00 over the same
effects and 0.000-0.006 with no effect. So the r2 rule would end a clearly positive pilot as a stop. With N_run =
min(N, 2,000): at 2,000 fresh deals the nominal normal-interval power is about 0.99 at +0.30 points and 0.59 at +0.20
points with 7.8% total flips (Opus r2's model, s from its median N; sign-flip and trade conditions not modelled).
Under the stated null assumptions, the fresh test controls the false-adoption rate conditional on the pilot and fixed
N_run. Opening more confirmations can increase the unconditional chance relative to stopping at the pilot;
the cost stays within the plan's own 2,000-deal cap (about 17-21 Mac hours). This departs from Round 27's "the council
never picks a smaller N" (`round27_plan.md` section 5; S5 is the N > 2,000 stop), where s did not grow with the effect.

**Expected:** with the pooled clustering of both blocks (1.23x independent copies) and B1 discordance about 0.29% of
pairs, N is about 2,340 before the margin and about 2,850 with it (3,500 at Stage B's 1.51), so Stage 2, if it runs,
runs at N_run = 2,000.

**Stage 2, frozen now (Sol B4, Opus B1).**
- **Block:** smoke 976200-976219 (copy s1, both arms, all gates; Mac); experiment **977000-979999**, the first N_run deals
  by the sizing record, chunks of 50 deals. The smoke is outside the measured N_run.
- **Lists:** the control LH2RR78AOa4 plays every (copy, deal). After a chunk's control job ends, `round28_check.py
  lists-2` validates every control game for completeness, streams, pins, manifest, firing completeness, termination and
  accounting, and only then derives the B1 list: every pair whose
  control has the trigger (section 3), every pair with an exit-23 `illegal` stop, and every other pair with an exit-23
  non-trigger firing whose `int(sha256("r28skipB:<copy>:<deal>"), 16) % 10 == 0`. Its sha256 is committed from the
  notes checkout before the B1 job starts. At readout the checker rebuilds the lists independently and requires an
  exact match with what was played. If a chunk's rebuilt treatment list is empty, its hash is committed and zero
  treatment games are expected; no treatment job starts.
- **Gates (Sol r2 B3):** as Stage 1 gates 1-7 with the chunk's own control in place of the rerun; pair comparisons
  apply to the selected pairs; zero-fill only after checking the validated control and its rebuilt list. Each chunk
  counts only after its control job passes validation and its committed treatment list matches the independently
  rebuilt list. For a nonempty list, require the treatment job to pass all gates on the same machine, wheel, and frozen
  build head as the control. For an empty list, verify the committed empty-list hash and zero treatment games. The
  validated control and empty list complete the chunk.
  Print counts and validity only until one final readout after all N_run deals pass.
- **Primary P2 = B1 - RR78 paired win difference**, per deal the mean over 3 copies, zero-filled; 95% interval as P1;
  count of non-zero deals printed. **Sign-flip p** (two-sided, symmetric null over deals): statistic S = |sum over
  deals of the integer net flips per deal| (gains minus losses over the 3 copies); with m non-zero deals, exact over
  all 2^m sign patterns when m <= 20 (called exact only then); otherwise p = (1 + #{|S*| >= S}) / (1 + 1,000,000)
  over 1,000,000 random patterns from `numpy.random.default_rng(28)`, ties counted as extreme.
- **Routes, in this order:**
  1. Any gate failure, or B1's scorer failure rate over Stage 2's B1 eval rows above 1% (numerator and denominator
     printed; a zero denominator passes and is printed as zero attempts; the exposure rule still precludes HELPS with
     zero trades): INVALID EVIDENCE -> diagnosis to the council before any other route.
  2. **HURTS** (an interval-only decision): interval upper end < 0.
  3. **HELPS:** interval lower end > 0, sign-flip p <= 0.05 in the same direction, and at least 5 executed B1 trades in
     every copy. **HELPS alone adopts B1** (the next baseline becomes LH2RR78B1AOa4).
  4. Interval lower end > 0 but the sign-flip or exposure condition fails: NOT SHOWN (positive, under-exposed or
     sparse); baseline unchanged.
  5. Otherwise: NOT SHOWN (inconclusive); baseline unchanged.
- **Machines:** the Mac under the power rule (0.83-1.07 h per 100 deals, repriced from the smoke in its own log row). On battery without
  the owner's yes the work waits for AC; Linux only by a logged amendment. Deadline: 7 days from the first Stage 2
  launch, after which the council decides (continue or stop with the chunks counted so far reported as incomplete,
  never as a verdict).
- **Control identity pinned** so Round 29 (LHF) can reuse Stage 2's control games (Opus r2, "Shared controls"); LHF's
  plan amends the 977000-979999 permission row if it does.

## 8. Endings (Q5)
- **Stop at the pilot** (go rule fails): worded as a descriptive result on spent deals ("net flips X: G gained, L lost,
  P1 with its interval and sign-flip p, per block"), never as "B1 does not work". The baseline stays LH2RR78AOa4.
- **Harm signal at the pilot:** pooled P1 upper end < 0 -> reported as harm on spent deals; B1 is not pursued.
- **Stage 2 HELPS:** B1 adopted; a descriptive 300-seed panel row for LH2RR78B1AOa4 (Mac, about 2.5 h).
- **Stage 2 NOT SHOWN / HURTS:** baseline stays LH2RR78AOa4.
- **Round 29 is LHF in every ending** (LH v2 plays The Wheel / House / Mark / Fish from public information), with its
  own facts and plan council and no new choice-of-lever council (Opus r2 term 3, both seats r1). Its baseline is
  whichever arm this round leaves. Sol r2's conditions go into its facts brief as blocking items for its plan council:
  a public unseen pool, no face-down discard identities, a proved deal screen or full controls. LHF's read-only facts
  work may start while Stage 1 runs.

## 9. Build (branch `round28`, merged into jackdaw-rust-upgrade by a plain merge after tests)
- **Files** (code facts Q2): `scripts/replacement_rule.py` (`B1Config`, `B1_CONFIG` / `B1_ACTIVE`, `b1_config()`,
  `fire_b1`, a floor argument for `reroll` with the default unchanged, `B1Tracker`, `b1_log`, `b1_track`, the
  `removed_by = "B1"` close); `scripts/rust_scripted_shop.py` (ARMS entry, hook after `fire_rr`, NextRound
  re-resolution, retention, `b1_*` row fields on the B1 arm only, the permission below in every worker at
  `ShopController.start`); `scripts/rust_shop_panel.py` (identity block, streams, a `--round28-head` strict manifest
  route, the permission in the panel precheck, the `run_job` guard extended to `B1_ACTIVE == B1_CONFIG`, end summary
  counts and timing only); `scripts/round28_check.py` (pool and lists, smoke 1 compare, identity gate, gates, pilot
  readout, sizing record, Stage 2 lists and readout); `tests/test_round28.py`.
- **Deal permissions (frozen; Sol r2 B4).** Older admissions keep their own flags and requirements. The verified Round
  28 Stage 1 permission (`--round28-production 1`, strict head manifest, `--lh-deal-list` with `--list-sha256` equal
  to the logged Stage 1 list) bypasses the corresponding old block refusal on 964000-965249 and 966000-966599 only for
  LH2RR78AOa4 and LH2RR78B1AOa4 on the committed Stage 1 (copy, deal) list. Both Stage 2 ranges require
  `--round28-production 2`, the sizing record, and the strict head manifest. The 976200-976219 smoke is s1 only, both
  arms, with a committed full B1 smoke list, and is outside the measured N_run. The 977000-979999 experiment admits only
  the first N_run deals from 977000, all three copies for control and the committed chunk list for B1. The panel
  precheck verifies the manifest and list or sizing hashes and passes the verified per-arm admission to worker entry,
  which checks arm, copy and deal. B1 on 963000-963059 requires the strict head manifest with no production flag. B1 on
  100000-100299 requires the strict head manifest and the logged Stage 2 HELPS verdict, with no production flag.
  Reserve both Stage 2 ranges at panel precheck and worker entry. Admit only LH2RR78AOa4 and LH2RR78B1AOa4 under the
  applicable Stage 2 permission. Verify the strict head manifest, the committed sizing record hash, and every
  applicable treatment list hash before passing admission to worker entry. Refuse B1 on all other deals (966600-967999 stays Round 27 arms only). `--round28-production` and the Round 27 /
  shop25 production flags are mutually exclusive. 976200-979999 is registered as reserved in the handoff at the
  freeze.
- **Tests (minimum, `notes/minimum_tests.md` plus):** B1 never fires off-trigger (cash_joker / swap / cap5 / outcome /
  illegal exits, other antes); fail-closed with a passing pair and a failed alternative in one evaluation; `rr_log`
  equal to RR78 under the comparison rule on smoke trigger games 963000, 963019 (a B1-playing test: runs in smoke 2,
  after smoke 1); digests unchanged and the `b1` block present; floor0 on raw
  dollars with a Credit Card fixture; the scripted cap; labels counted; the permission table row by row; the
  `removed_by = "B1"` close. B1-playing tests run through `rust_shop_panel.py` at the build head with the strict
  manifest, or set the worker admission as `tests/test_round27.py:160-172` sets the production environment.
- **Shop26:** edits to these three play-path files change `shop26_stage_b.code_pins()`; shop26 Stage C must pin the
  code it rebuilds with (handoff). Checked 21 Nov: no other branch differs from jackdaw-rust-upgrade under `scripts/`,
  `native/`, `tests/`.
- **Job copy:** Linux `jobs/round28/run` (git worktree, detached at the build head); models copied with sha256. Stage 2
  on the Mac: `jobs/round28/run` as an APFS clone of the pushed build head (`notes/decisions/disk/move_home.md`).

## 10. Cost, machines, monitoring, disk
- **Smoke 1 + 2 (Linux):** 40 games, plus up to 80 if the paired supplement runs (963020-963059, s2-s3, both arms),
  about 0.5-2 h.
- **Stage 1a + 1b (Linux, W = 8, `--chunks 8`):** 388 + 388 whole games reaching the Ante 8 shop x about 356 worker-s
  / 8 x 1.05 = about **5 h + 5 h** (data facts 5; Opus r1 check 6). `scripts/machine.py` printed before each launch.
- **Stage 2 (only through section 7):** Mac, at most 2,000 deals, about 17-21 h at Round 27's 0.83-1.07 h per 100 deals
  (the frozen skip rule adds about 5% of control pairs to the B1 jobs; repriced from the Stage 2 smoke in that row).
- **Monitoring:** systemd user units; a heartbeat (T3 scheduled task bound to this thread, about 2 h) armed before the
  first long unit and logged; per-job validity checks only.
- **Disk:** job copy about 0.1 GB of code + 22 MB of models; Stage 1 outs 776 games at about 0.5 MB = about 0.4 GB;
  smokes about 20 MB; Stage 2 up to about 6,300 games = about 3 GB. Close-out per protocol step 7. `jobs/round27/run`
  is kept until Stage 1a passes (mismatch diagnosis).

## 11. What this round does not do
No change to R, RR, RR78, AO, LH or the agents; no training; no reward. No hold-back amount, no boss-aware scoring, no
earlier-shop cash relaxation (each a separate lever). The 300-seed panel is descriptive only.
