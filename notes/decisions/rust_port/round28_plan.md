# Round 28 plan: B1, a $0 floor and $0 trade reserve where RR78 stops on its cash floor at the last shop before the Ante 8 Boss (fixed shop13c finals, obs v2, no training) — DRAFT 21 Nov 2026

Round 28 (council PASS r2, 21 Nov 2026: `advisor/next_after_round27_{sol,opus}_r{1,2}.md`). Facts:
`round28/facts/code_facts.md` (code and engine) and `round28/facts/data_facts.md` (recorded Round 27 games, sizing,
cost, deal blocks; script `data_facts.py`, pair lists `floor_stops.tsv`, `floor_stops_stageA.tsv`). Baseline:
**LH2RR78AOa4**, Round 27's arm (HELPS, P = +0.0494 [+0.0256, +0.0733] blinds, entry 66; `round27_plan.md`, frozen at
484c685c0). Everything this plan does not change is as frozen in `round27_plan.md` (and `shop25_plan.md` through it) and
is cited, not repeated. Draft by the Round 28 thread (Opus 5.5, high). Review: council of Sol (codex gpt-6.2-sol,
xhigh, priority) + Opus (claude-opus-5-5, high); passes when both AGREE with no open objection, at most 3 rounds; after
3 rounds without agreement the more conservative option is taken and logged (AGENTS.md, Autonomy). Nothing is trained,
so nothing can enter a reward.

## 0. Questions this plan settles (for the council)
Each is settled in the section named; the council may change any of them before the freeze.
- **Q1 Pilot pool (section 4):** all 353 recorded exit-23 floor stops (Round 27 Stage B 113 on 966000-966599 + Stage A
  240 on 964000-965249), fixed now, before any game. Not 113 first and 240 later.
- **Q2 May the held-out block carry an adoption decision (section 6)?** Recommended: yes, under a stricter rule than a
  fresh test, because B1 has no parameter fitted to any deal and the Stage A block was not used to choose it.
- **Q3 B1's free choices (section 3):** looks before money for buys (reroll whenever cash covers the price), explicit $0
  floor for both rerolls and trades, the same estimator seeds at every look.
- **Q4 Go rule and budget for a fresh stage (section 7):** go only if pooled net flips >= 9 over the 5,550 games of the
  two blocks (+0.16 points), at least 15 executed B1 trades, and the sized N <= 2,000 deals (about 17-21
  Mac hours).
- **Q5 What a pilot-only ending means (section 8):** the wording, the baseline, and whether Round 29 is LHF without a new
  design council (Opus r2 term 3).

## 1. Question and why it matters for the win rate
**Question.** When RR78 stops on its cash floor at the last shop before the Ante 8 Boss, does letting it spend the
rest of its money there (a $0 trade reserve on the current shelf, then rerolls down to $0) win more games?

**Why.**
- Money has almost no use after that shop: interest is paid after the boss only if the game continues, and a win ends
  the game. The two jokers that score from cash (Bull, Bootstraps) already stop RR there (`cash_joker`); Vagabond is the
  only other cash-dependent effect in the engine and was held in none of the 353 games (code facts Q6).
- RR78 stops on the floor at that shop in 113 of the 198 Stage B games that reach it (40 / 28 / 45 by copy, 81 deals),
  with a median $27 in hand (quartiles $26-29); 39 of the 113 had a trade blocked only by the $25 reserve (data facts
  1-2). 85 of the 113 lost the Ante 8 Boss.
- **The pool that a trade can rescue is small.** 66 of the 85 losses are Amber Acorn, Crimson Heart or Violet Vessel,
  which need a board two to three times stronger; only 1 of them reached 75% of the chip target. 9 of the 10 near
  misses (>= 75%) are Verdant Leaf or Cerulean Bell (data facts 3). Stage A's 240 have more near misses: 32 of 172
  losses at >= 75% (10 of them Crimson Heart); pooled 42 of 257 (data facts addendum).
- **Looks and buys draw on the same money:** under a $0 floor and the cap of five rerolls per exit, the $27 buys 1-4
  more looks (mean 3.00), 2.1-2.5 if $4-8 must stay for a buy (data facts 2).

**Forecast (Opus r2):** +1 to +5 net wins per 1,800 games (+0.06 to +0.28 points of win rate). Sol's +0.5 points needs
discordance of at least 0.5% of pairs, nearly every near miss rescued. The plan sizes for +0.20 points.

**What is measured, in one sentence:** at this trigger the game ends at the boss either way, so the paired difference
in blinds beaten equals the paired difference in wins (0 or +-1 per game); the primary is the paired win difference.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4 (pins in `shop20/results/out/pins.txt`),
  copied into the job with their training manifests and re-pinned at launch (source on Linux:
  `jobs/round27/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/`, second copy in `~/balatro_backup/from_mac/`;
  copy before any Round 27 job-copy removal).
- **One change:** rule **B1** (section 3). Nothing else changes: RR78 (R, RR, scope 4-8, every constant, digest and log)
  runs as frozen; AO stays at `joker_order_rule.VERSION = 1`; LH v2 as frozen.
- **Arms:** control **LH2RR78AOa4** (frozen, Round 27); treatment **LH2RR78B1AOa4** = the control plus B1.
- **Unit:** a (copy, deal) pair; the deal is the unit of the interval (mean of the three copies per deal).
- **Order:** this draft -> council (Sol + Opus) -> freeze (sha256 + commit in a log row) -> build on branch `round28`
  (section 9) and minimum tests -> smoke (Linux) -> Stage 1a control reruns (Linux) -> identity gate -> Stage 1b B1 games
  (Linux) -> pilot readout once -> adoption / go / stop (sections 6-7) -> result council -> write-up and close-out; a
  fresh Stage 2 only through the go rule.

## 3. Rule B1 (to FREEZE)
**Trigger (pre-divergence).** The game's RR78 firing at a shop exit with `blinds_done == 23` and `ante == 8` ended with
`firing_stop == "floor"`. All three are written by RR78 before B1 acts (code facts Q3). `blinds_done == 23` at a shop
is the last shop before the Ante 8 Boss in these games: no skips, the ante never falls, the boss is drawn before that
shop (code facts Q3; measured on every Round 27 game). Stops `cash_joker`, `cap5`, `illegal`, `swap`, `outcome`,
`failure`, `guard` are not triggers (Stage A's 5 exit-23 `illegal` stops at k = 0, cash $0-5, stay outside).

**Action.** A continuation after `fire_rr` returns, never inside RR78's firing (code facts Q2). Its own stream
`b1_log`, its own labels (`B1` for a B1 swap's steps, `B1R` for a B1 reroll), its own counters. Loop, with `k`
continuing from RR78's reroll count at that exit (so total rerolls at the exit stay at most 5):
1. Evaluate the current shelf with R's config at **reserve 0** (`Config(reserve=0)`, digest 1751dbea), every other R
   constant unchanged, estimator seeds `deal x 100 + visit` as R and RR (the same draws at every look; code facts Q1).
2. R's outcome `swap` (a pair passes the score check): execute it (sale then buy, one trade), stop `b1_swap`.
3. Outcome not `no_pass` / `no_offer`, any `preflight_fail` / `scorer_fail`, or RR's no-offer guard: stop (`b1_outcome`,
   `b1_failure`, `b1_guard`), as RR.
4. Gates in this order: `cash_joker` (a class C joker held), `cap5` (k >= 5), `illegal` (Reroll not legal in the base
   mask), `floor0` (`dollars - reroll_price < 0`). Any: stop with that name.
5. Otherwise one reroll at the engine price (a free reroll passes the gate), one `b1_log` reroll row, k += 1, back to 1.

**Free choices, frozen (Q3).**
- *Looks before money for buys:* B1 rerolls whenever the price leaves cash >= $0. It holds nothing back for a later buy,
  because any hold-back amount would be a parameter with no evidence behind it. The cost is stated: a reroll can leave
  too little for the trade it reveals (data facts 2: 1-4 looks, mean 3.00).
- *No debt (Credit Card lets the engine mask allow down to -$20, `legal.rs:147,185`; held at 2 Stage B floor stops, deal 966106):* a trade passes only with `a = dollars + sell_value - cost >= 0` (R's own reserve test at 0; with Credit
  Card, `spendable_dollars` could otherwise allow less); a reroll needs `dollars - price >= 0`. Both are asserted before
  and after each step, as `reroll()` does for RR's floor.
- *Seeds:* R's estimator seeds and board seeds, unchanged at every look (as RR, "seeds same as k0").
- *Kept guards:* one trade per exit, the cap of five rerolls per exit in total, `cash_joker`, R's classes and score
  check (margin 0.15, z 2.33, 32 samples), fail-closed after any scorer or preflight failure, no use of future offers,
  hidden draws or boss outcomes.

**Consequences, stated so the checker can test them.**
1. The B1 arm's `rr_log` equals RR78's in every game (exit 23 is RR78's last firing; B1 never writes to `rr_log`).
2. The arms first differ at the first event labelled `B1` or `B1R`. A trigger whose B1 loop takes no step (evaluation
   finds nothing and the first gate stops it) leaves the game unchanged end to end.
3. Identity: the treatment's identity is RR78's recorded identity plus one block `b1` = {version 1, the `rr78` block
   and its digest (8c0bc928), R config at reserve 0 and its digest, trigger, floor 0, total cap 5, gate order, labels,
   seeds, owner, digest}. R 1a1ade4a, RR c0a5989a and RR78 8c0bc928 stay byte-identical.

**Exposure unit:** a pair is *exposed* when B1 executed a trade. Pairs where B1 rerolled without a trade are counted
and reported apart (*reroll-only*); they can still change the boss fight through Flash Card, the network's cash input
or Vagabond (code facts Q5), so they are part of the effect.

## 4. Stage 1: exact-pair pilot on spent deals (Linux)
- **Pool (Q1), fixed now:** every exit-23 floor stop in Round 27's recorded LH2RR78AOa4 games on both spent blocks:
  Stage B 113 pairs (966000-966599; `floor_stops.tsv`) and Stage A 240 pairs (964000-965249; `floor_stops_stageA.tsv`),
  353 pairs on 254 deals (data facts addendum: 96 won, 257 lost). Every other pair on the 1,850 deals is
  difference 0 by construction (section 3, consequence 2) and is zero-filled. The checker rebuilds the pool from the
  pinned raw outs (`archive/round27/from_mac/{B01..B12,stageA}_treatment/`, sha256 list committed before any game) and
  requires it to equal the two TSVs.
- **Skip checks (outside the trigger, must be identical end to end under B1):** among exit-23 firings that did not stop
  on the floor (Stage A + Stage B pooled), rank by `sha256("r28skip:<copy>:<deal>")` and take the first 10 per copy;
  plus all 5 `illegal` exit-23 stops.
- **Stage 1a, control reruns (first):** LH2RR78AOa4 on all 353 pool pairs on Linux at the frozen build head. **Identity
  gate:** each rerun equals the Mac record end to end on every stream (shop25's timing-key exclusions). This settles the
  open question whether RR78's Ante 7-8 play is the same on Linux and the Mac (code facts Q4: never compared) and gives a
  same-machine control. **Any mismatch: stop before any B1 game, diagnose, take it to the council.** It is not answered
  by switching to a different fork set or a different control.
- **Stage 1b, B1:** LH2RR78B1AOa4 on the 353 pool pairs and the 35 skip-check pairs, Linux, same build head.
- **Why two blocks in one pool:** 353 forks resolve about 3 times the flips of 113 for about 3 times the Linux time
  (section 10), and the go/no-go is the decision this stage exists for. The Stage B block's 113 forks shaped the council's
  choice of B1 (their size, cash and boss mix); the Stage A block's 240 did not (they were counted after the choice).
  Section 6 uses that difference.
- **Evidence gates (any failure: INVALID EVIDENCE, no readout):** as `round27_plan.md` section 4 gates 1-7, with these
  changes: (1) completeness against the pool + skip sample, each (copy, deal, arm) exactly once; (2) pins: control
  identity = RR78's recorded identity, treatment = it plus `b1`; Linux wheel; models by sha256; strict build-head
  manifest on every route; (3)-(4) firing completeness and match over the whole `rr_log` (B1 arm = rerun = Mac record);
  (5) prefix identity up to the first `B1`/`B1R` event (events and complete blind rows); a trigger with no B1 step equals
  the rerun end to end; (6) skip checks and identity gate as above; (7) accounting: steps = agent + AO + RR rerolls +
  2 x RR swaps + B1 rerolls + 2 x B1 swaps; B1 reroll debit = engine price; cash never below $0 after a B1 step; at
  most 5 rerolls (RR + B1) and 1 trade at exit 23; every win has 24 blinds and its Ante 8 Boss row cleared; ante never
  falls; `b1_log` present exactly on trigger games.
- **No interim looks:** per-job checks report validity only (counts, gates, hashes); no win counts, flips or exposure
  before all Stage 1b games are done. The panel's end summary on the Round 28 route prints counts and timing only.

## 5. Stage 1 measures (computed once, after every Stage 1 game)
- **Primary P1 = B1 - RR78 paired win difference** on the 1,850 deals: per deal the mean over 3 copies of the
  zero-filled win difference (B1 game vs the Linux rerun); mean and 95% interval (1.96 x sd ddof 1 / sqrt(N)). Reported
  pooled, for the Stage A block alone (N 1,250) and the Stage B block alone (N 600), and per copy.
- **Net flips:** gains (rerun lost, B1 won) and losses (rerun won, B1 lost), pooled, per block, per copy; split into
  exposed (B1 trade) and reroll-only pairs, and by Ante 8 Boss.
- **Mechanism:** B1 firings, looks, spend, stops by name, trades by look k (k equal to RR78's count = the reserve-0
  recheck of the current shelf, versus later looks), cash left at the boss, scorer failure rate, the bought jokers.
- **Sizing input:** s1 = sd (ddof 1) of the pooled per-deal values.

## 6. Adoption on the held-out block (Q2)
B1 is adopted into the reference rule (the next baseline becomes LH2RR78B1AOa4) without a fresh stage only if **all**:
1. every gate passes;
2. the Stage A block (held out from the choice of B1) gives a 95% interval for P1 with lower end > 0;
3. the Stage B block's point estimate is >= 0 (no reversal on the block that shaped the choice);
4. at least 15 executed B1 trades pooled, with trades in every copy.

Why a held-out spent block may carry this: the pairs are exact (same deal, same copy, same state up to the trigger);
the trigger is fixed before divergence and does not depend on any outcome; B1 has no constant fitted to any deal; and no
one looked at B1 outcomes or at the Stage A forks before the choice. What remains spent about the block is that RR78 was
played on it before. The stricter rule (one block's interval, the other's sign) is the price of not using fresh deals.
The council may reject this section, in which case adoption needs Stage 2.

## 7. Go rule for a fresh Stage 2 (Q4)
If section 6 does not adopt B1, Stage 2 runs only if **all**:
1. every gate passes;
2. pooled net flips >= 9 (about +0.16 points over 5,550 games; Opus r2's "below 3 per 1,800" rescaled);
3. at least 15 executed B1 trades pooled;
4. **N = ceil(7.85 x (1.10 x s1)^2 / 0.0020^2)**, rounded up to 50, minimum 600, is at most **2,000 deals** (about
   17-21 Mac hours at Round 27's 0.83-1.07 h per 100 deals; data facts 5). Sized for +0.20 points, fixed now; the
   pilot's own estimate is not used as the target (it is selected to be high when it passes).
For scale: at B1 discordance 0.29% of pairs and the pooled clustering of both blocks (1.23x independent copies), N80 at
+0.20 points is about 2,340 deals (data facts addendum; about 3,400 with Stage B's 1.51 and the 1.10 margin), so the
expected outcome is a stop at the pilot. Stage 2, if it runs, is frozen now by reference: `round27_plan.md` section 5 with the
arms of this plan, the B1 trigger as the treatment list predicate (the control's `rr_log` exit-23 firing stopped on the
floor) plus the section 4 skip rule with salt `r28skipB`, block **977000-979999** (first N), smoke block 976200-976219,
primary P2 = paired win difference, HELPS / HURTS / NOT SHOWN by the 95% interval, exposure floor 5 trades per copy. Mac
under the power rule; Linux only by a logged amendment.

## 8. Endings (Q5)
- **Adopted (section 6):** "B1 helps on exact pairs on held-out spent deals"; LH2RR78B1AOa4 becomes the baseline; a
  descriptive 300-seed panel row (Mac, about 2.5 h) puts a win rate on it.
- **Stop at the pilot:** worded as a descriptive result on spent deals ("net flips X: G gained, L lost, P1 with its
  interval"), never as "B1 does not work". The baseline stays LH2RR78AOa4. **Round 29 is LHF** (LH v2 plays The Wheel /
  House / Mark / Fish from public information) with its own facts and plan council but **no new choice-of-lever
  council** (Opus r2 term 3); Sol r2's conditions (a public unseen pool, no face-down discard identities, a proved deal
  screen or full controls) go into its facts brief.
- **Harm signal:** pooled P1 interval upper end < 0: reported as harm on spent deals; B1 is not pursued.

## 9. Build (branch `round28`, merged into jackdaw-rust-upgrade by a plain merge after tests)
- Files (code facts Q2): `scripts/replacement_rule.py` (`B1Config`, `b1_config()`, `fire_b1`, a floor argument for
  `reroll` / `reroll_stop` with the default unchanged, `B1Tracker`, `b1_log`); `scripts/rust_scripted_shop.py` (ARMS
  entry, hook after `fire_rr`, NextRound re-resolution when B1 took a step, retention watch, row fields, a Round 28 deal
  permission for 964000-965249 and 966000-966599 under `ROUND28_PRODUCTION`, refusing every other arm there and the B1
  arm everywhere else except the smoke range); `scripts/rust_shop_panel.py` (identity block, streams, a `--round28-head`
  strict manifest route, mutually exclusive with the Round 27 flags; `--lh-deal-list` + `--list-sha256`);
  `scripts/round28_check.py` (lists, identity gate, pilot readout); `tests/test_round28.py`.
- Tests (minimum, `notes/minimum_tests.md` plus): B1 never fires off-trigger (cash_joker / swap / cap5 / outcome /
  illegal exits, other antes); `rr_log` byte-equal to RR78 on a trigger game (smoke deals 963000, 963019: code facts
  Q7); identity digests unchanged and the `b1` block present; floor 0 and the total cap hold; labels counted.
- Shop26: any edit to these three play-path files changes `shop26_stage_b.code_pins()`; shop26 Stage C must pin the
  code it rebuilds with (handoff). Checked 21 Nov: no other branch differs from jackdaw-rust-upgrade under `scripts/`,
  `native/`, `tests/`.
- Job copy: Linux `jobs/round28/run` (git worktree, detached at the build head); models copied with sha256.

## 10. Smoke, cost, machines, disk
- **Smoke (Linux):** both arms on 963000-963019, copy s1 (40 games), all gates; at least one trigger game with a B1
  step. Cost about 0.5 h.
- **Stage 1 (Linux, W = 8, `--chunks 8`):** 353 reruns + 353 B1 + 35 skip checks = 741 whole games that reach the Ante
  8 shop, x about 356 worker-s / 8 x 1.05 = **about 9.5 h** (1a about 4.5 h, 1b about 5 h; data facts 5 scaled from
  226 games = 3 h). `scripts/machine.py` printed before each launch. Mac not needed.
- **Stage 2 (only through section 7):** Mac, 0.83-1.07 h per 100 deals; at most 2,000 deals.
- **Monitoring:** systemd user units; a heartbeat (T3 scheduled task bound to this thread, about 2 h) armed before the
  first long unit, logged; per-job validity checks only.
- **Disk:** job copy about 0.1 GB of code + 22 MB of models; Stage 1 outs about 741 games at Round 27's about 0.5 MB
  per game = about 0.4 GB; smoke 20 MB. Close-out per protocol step 7.

## 11. What this round does not do
No change to R, RR, RR78, AO, LH or the agents; no training; no reward. No hold-back amount, no boss-aware scoring, no
earlier-shop cash relaxation (each a separate lever). The 300-seed panel is descriptive only.
