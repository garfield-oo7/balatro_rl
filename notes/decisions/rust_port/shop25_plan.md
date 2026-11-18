# shop25 plan: score-checked rerolls at the shop exit (fixed shop13c finals, obs v2, no training) — FROZEN 19 Nov 2026

Round 25 (`round25/owner_questions.md`: owner chose the recommendations Q1-Q6 A, 19 Nov 2026). Facts:
`round25/facts/facts.md`. Baseline: shop21's frozen rule R and arm LH2RAOa4 (`shop21_plan.md`, sha256 da8d17bd, frozen
at 992cc428), the reference since shop21 (+0.340 +/- 0.086). Everything this plan does not change is as frozen in
shop21 sections 3-7 and is cited, not repeated. Draft by the Round 25 thread (Opus 5.5), 19 Nov 2026. Review: council
of Sol (codex gpt-6.2-sol, xhigh, priority) + Opus (claude-opus-5-5, high); passes when both AGREE with no open
objection, at most 3 rounds (owner, 19 Nov: the council decides; no owner approval step). Never a reward term:
nothing is trained.

## 1. Question and why it matters for the win rate
**Question.** When rule R, finding no passing trade at the agent's shop exit, may spend money above the $25 interest
cap on rerolls and score each new pair of joker offers with its unchanged check, do the fixed shop13c finals under
the reference hand player beat more blinds?

**Why.** The agent dies rich: median $62 left at an Ante 5 loss, $78 at Ante 6 (facts section 2). At Antes 5-6 exits it
holds $39-57 above $25, about 5 rerolls' worth, and stops rerolling with it unspent. R's only options are the about
1.1 jokers still on offer at exit (facts section 5); at 91% of exits it finds no passing pair or no offer (6,632
no_pass + 1,354 no_offer of 8,764). Every unscored spend rule on these copies was flat or worse; R, the one
score-checked shop rule, helped. This change keeps R's check and gives it more offers to check, paid for with money the
agent does not use, except on boards holding Bull or Bootstraps, which turn money into score: RR does not reroll
there (section 3; Opus r1 B1). Per offer, a clear-chance gain of 0.10 or more showed on 11-22% of offers on contested boards
(facts section 5, rough, selection bank).

**No forecast.** Stage B is sized for a minimum effect of interest of +0.15 blinds, as shop21.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4 (pins in `shop20/results/out/pins.txt`),
  copied into each job and re-pinned at launch.
- **One change:** rule **RR** = R plus scripted rerolls at the same exit (section 3). R's scope, pairs, classes,
  reserve, estimator, margin, pre-flight, executor, tracker and logs are unchanged.
- **Stage A arms (AO hand player, cheap):** `RAO` (frozen, shop21) and `RRAO` (RR then AO).
- **Stage B arms:** `LH2RAOa4` (frozen, shop21) and `LH2RRAOa4` (identical plus the change).
- **Order:** this draft -> council (Sol + Opus) -> freeze (sha256 + commit in a log row) -> build and minimum tests ->
  smoke -> Stage A and cross-machine identity in the same post-smoke window (each within its machine's worker budget)
  -> stop rules -> Stage B sizing record -> Mac Stage B eligibility (after both) -> Stage B -> verdict -> result
  council.

## 3. Rule RR (to FREEZE)
At the agent's greedy NextRound in a `shop` phase with ante 4-6 (R's `in_scope`), before AO, one RR firing per exit:

1. **k = 0:** an R evaluation exactly as frozen (same estimator seeds `deal x 100 + visit`, same samples). If its
   outcome is `swap`, execute it (R's executor) and stop: RR is then identical to R at this exit.
2. **Stop without rerolling** if the outcome is `free_slot`, `hidden`, `stone` or `current_fail` (R would do nothing;
   RR does nothing more). Also stop when the evaluation counted any `preflight_fail` or `scorer_fail` (fail closed:
   RR never spends after a failed scoring). Because R returns `no_offer` before its gate J and Stone checks, on a
   `no_offer` outcome RR applies those two guards itself (gate J hidden, or a Stone owned with a held
   `STONE_SUPPRESS` joker): either one stops RR without rerolling (Sol r1 SF1).
3. **Reroll condition** (outcome `no_pass` or `no_offer`): the unique live shop Reroll entry (action type 5, no
   target) is legal in the current base mask; `dollars - reroll_cost >= floor`, where
   **`floor = max(25, snapshot["game"]["interest_cap"])`** read just before the step, and `reroll_cost` is the live
   `current_round.reroll_cost` read just before the step (the amount the engine charges, including $0 for a free
   reroll and any earlier agent rerolls or voucher discounts already reflected in it); and fewer than **5** rerolls
   have been made by RR at this exit; and **no class C joker (Bull, Bootstraps) is held** (they score from money,
   and R never sells them; stop reason `cash_joker`, Opus r1 B1). A free reroll counts against the 5 and the floor
   applies to it as well. Otherwise stop. $25 is the ordinary interest cap; an interest voucher that raises the cap
   raises the floor with it (Opus r1 SF11, Sol r2 B1). R's own trade reserve stays $25 as frozen, a separate check.
4. **Reroll (live step):** under `RunWrapper.scripted`, R's executor pattern: cap +1 for the step, kept for the game.
   The full `isolation_state` equality is asserted around each R evaluation and each pre-flight (the live game must not
   change while scoring), never across the reroll itself, which legitimately changes the game hash. After the step the
   price, mask, snapshot and board are re-read, and asserted: no episode end; dollars fell by exactly the charged
   `reroll_cost`; the held jokers (keys, sort ids, editions) unchanged except for effects the engine applies on a
   reroll (Flash Card's Mult); the sort ids of the **whole** refreshed shop-card area (`areas["shop_jokers"]` in the
   snapshot dict, `shop_cards` in the raw snapshot) disjoint from the old ones
   (the new shop may hold no Joker at all; that is a `no_offer` at k + 1); agent steps and blind progression
   unchanged; scripted flag restored; base steps and cap each +1. The engine's own shop RNG and held-joker effects run
   as in the real game.
5. **k = k + 1:** a new R evaluation on the new shop, with the **same estimator seeds** as k = 0 (the pool and samples
   do not depend on the shop), the same margin, reserve and classes. `swap`: execute with R's executor and stop.
   `no_pass` or `no_offer` (without failures): back to 2. Any other outcome at k >= 1 (`current_fail`, `free_slot`,
   `hidden`, `stone`) stops the firing; failures count in stop rule 2's numerator and denominator (Opus r1 SF5).
6. At most one swap per exit (R's rule). Money spent on rerolls is never refunded; a later swap must still leave
   `a >= 25` (R's reserve check, separate from the reroll floor).
7. After the loop, whenever RR took any step, the original NextRound is re-resolved from the final table and mask (no
   second policy call); `Tracker.swapped` is called only when a swap executed (R's hook ties both to steps > 0; Opus
   r1 SF4). Then AO runs once, as after R.

Notes:
- The reroll draws from the game's own shop RNG: exactly what a real player sees on rerolling. No peeking: the
  estimator, pool and samples are R's (shop21 test 2 covers them); no future offer is read before its reroll.
- RR never rerolls where the agent's own policy is acting: it fires only at the agent's chosen NextRound, after all
  the agent's shop actions, as R does. Pack openings, blinds and the agent's other choices are untouched.
- **Logs (Sol r1 B2: fail closed).**
  - **Event labels:** every RR swap step (k = 0 or later) is written under R's label `rao.RULE_LABEL` (`RAO`), as RB
    did; every RR reroll under `RR` (Opus r1 SF2). Rule rerolls are counted apart from the agent's: they are kept out
    of `VisitStats.rerolls` / `reroll_spend` and reported in their own columns (Opus r1 SF3).
  - **Firing boundary, both arms:** every firing in scope records `visit`, driver `step`, `blinds_done`,
    `events_before` (the length of the game's event list when the firing starts) and `hash_before` (the live game's
    state hash before any rule action). In the RAO arm these are added as logging-only columns to `rao_log` (R's
    behaviour unchanged; test 1 shows the games are identical).
  - `rr_log`, one row per evaluation keyed (seed, visit, k) with R's full row plus the firing summary (rerolls, spend,
    stop reason: `swap`, `cap5`, `floor`, `cash_joker`, `illegal`, `failure`, `guard`, `outcome`), and one row per
    executed reroll (action index, price charged, dollars before and after, the pre-step `interest_cap` and floor,
    hash after); the checker recomputes the floor and rejects a missing cap, a debit mismatch or post-step dollars below
    the floor (Sol r2 B1). `rao_track` as R for executed
    swaps, plus `k`.
  - Runs row: `rr_firings`, `rr_rerolls`, `rr_spend`, `rr_swaps`, `rr_swaps_k0`, and `engine_steps = agent_steps + AO
    reorder steps + rerolls + 2 x swaps` reconciled per game.
  - `rr_log` is a declared stream of the arm: written to `results.json` and the per-game checkpoint records; a
    missing stream is a failure.
  - Descriptive: per rerolled visit, held Bull, Bootstraps and Flash Card counts (cash-scaled jokers lose from spend;
    Flash Card gains Mult per reroll).
- **Config pin:** R's config hash plus `{max_rerolls: 5, floor: "max(25, interest_cap)", condition: "dollars -
  reroll_cost >= floor", no_reroll_classes: ["C"], seeds: "same as k0"}`.
- **Failures inside an evaluation:** an evaluation with a failed candidate (pre-flight or scorer) may still execute
  R's chosen passing swap, as R does; it never leads to a further reroll (step 2).

## 4. Stage A: AO diagnostic (no verdict)
- **Block:** fresh deals **963100-963249** (150 deals) x 3 copies x {RAO, RRAO} = **900 games**, greedy, on the **Mac**
  W=12 (about 8 min) while the Mac is available, else Linux W=8 (30-40 min) (Opus r1 SF8).
- **Measures:** firings in scope; rerolls per firing and per game; spend per game and by ante; swaps by k (k = 0 vs
  k >= 1); RR-only swaps (k >= 1) per game and per copy; r and lower bound of executed swaps; top bought and sold keys;
  retention of RR-bought jokers (agent sales within 1 and 3 completed blinds, held to end), against R's own in the RAO
  arm; dollars at shop entry by ante per arm; R/RR failures; RR seconds per game; blinds per arm and RRAO - RAO
  deal-paired with a 95% interval, descriptive except for stop rule 4.
- **Evidence gates first:** as shop21 section 4 (completeness, pins, validity, step accounting, loophole checks), with:
  - **Firings match up to the first reroll (fail closed):** the RR arm's firings and the RAO arm's firings form
    complete, unique sequences by (copy, deal, visit); up to and including the RR arm's first firing with a reroll
    (or through the whole game when there is none), each pair has equal `step`, `blinds_done`, `events_before`,
    `hash_before`, and RR's k = 0 row equals RAO's row in every R field except `seconds` (pair counts, means, chosen
    sort ids, outcome; Opus r1 SF6). A missing firing, boundary or
    stream fails even when the remaining rows agree.
  - **Prefix identity:** at the first rerolling firing, the RR arm's event `events_before` is its first `RR`-labelled
    reroll; the two arms' first `events_before` events are equal, and every complete blind row with `blind_no <=
    blinds_done` is equal. Games with no RR reroll equal the control end to end: runs row without rule fields, every
    blind row, the complete ordered event stream and step count.
  - **Firing completeness against the shop exits (Sol r2 B2):** for each game in each arm, the expected firing
    sequence is derived from the ordered in-scope `shop` / `NextRound` events the driver writes (outside the rule hook).
    Exactly one R row (RAO arm) or RR `k = 0` row (RR arm) per such exit, with its boundary (`events_before`) inside that
    exit's event segment, checked through game end in each arm before the paired comparison. Within each RR firing, one
    `RR` reroll event and one reroll record per evaluation after k = 0, with consecutive k.
  - Accounting: event, firing, retention and step totals reconcile (section 3 logs).
  - Any failure: INVALID EVIDENCE, no Stage B, diagnosis to the council.
- **Stop rules (valid evidence; any one stops shop25 before Stage B; the council reviews the diagnosis):**
  1. *Negligible exposure:* fewer than 45 of 450 RRAO games with an RR-only swap (k >= 1), pooled, or any copy under
     8 of 150. Equality passes. (Stage A keeps this stop for compute; every stop that fired is reported.)
  2. *Scorer failure:* R's failure share (shop21 rule 2) over all RR evaluations above 1% (strict).
  3. *Upgrades undone:* 50% or more of RR-only bought jokers with at least 1 completed blind after are sold by the agent
     within 1 completed blind (only when at least 30 are eligible; else descriptive).
  4. *Harm under AO:* the upper end of the 95% interval of RRAO - RAO **below 0** (Opus r1 B2: for R, AO's Stage A
     predicted Stage B closely, +0.313 vs +0.340, so a clearly negative AO contrast is reason enough not to spend
     two days of LH games).
- **Also printed (descriptive):** by arm, money at Ante 7 and Ante 8 shop entries, the agent's own joker buys and
  rerolls at Antes 7-8, losses by ante (spend in scope can starve shops out of scope; Opus r1 SF9); stop reasons per
  firing (incl. `cash_joker`); shop21's matched next-blind sign check and realized vs predicted r for first RR-only
  swaps beside R's k = 0 swaps (winner's curse from scoring about 5x more offers; Opus r1 SF10).
- **Cost:** AO games about 5.5-6 worker-s on the Mac, 15 on Linux; RR adds up to 5 extra R evaluations per firing at
  about 0.26 s each. Estimate 30-40 minutes on Linux W=8; the smoke re-measures.

## 5. Stage B: confirmation under the reference hand player
- **Block:** fresh deals **964000-964999** reserved; the first N are played.
- **Arms:** LH2RAOa4 vs LH2RRAOa4, all three copies, greedy.
- **Primary P = LH2RRAOa4 - LH2RAOa4**, mean blinds beaten, deal-paired (per deal the mean over the three copies of the
  arm difference; P the mean over N deals; 95% half-width 1.96 x sd / sqrt(N)).
- **Verdict, in this order (Sol r1 B3):** (1) evidence gates (as Stage A, plus the loophole review): failure =
  INVALID EVIDENCE. (2) The all-deal estimate and interval are always reported, with games with any RR reroll and
  games with an RR-only swap, per copy and pooled. (3) **HURTS** = upper end below 0, whatever the swap exposure
  (rerolls are exposure to spending even without a swap). (4) **HELPS** = lower end above 0 **and** the exposure gate:
  in every copy at least ceil(0.10 x N) games with an RR-only swap; a positive interval without that exposure is
  reported as INSUFFICIENT SWAP EXPOSURE, no promotion, diagnosis to the council. The R failure fraction is printed by
  arm in both stages (zero denominator: not applicable). (5) Otherwise NO MEASURED READING.
  Strict inequalities. Per-copy differences beside; wins descriptive. Scope: test-time change on three fixed copies;
  the deal is the unit; mean blinds beaten.
- **Sizing (fixed before Stage A data):** s_A = sd over the 150 Stage A deals of the deal-mean RRAO - RAO difference;
  s_plan = max(s_A x 1.0533 x 1.129, 0.933) (1.129 = 0.9326 / 0.8258, shop21's Stage B over Stage A per-deal sd;
  0.933 = shop21 Stage B's per-deal sd of P; a planning proxy, not a power guarantee; Opus r1 SF1). RR diverges at
  the first reroll, in about 81% of games, so N near 800-900 is expected (Opus r1 B2); N = ceil(7.85 x s_plan^2 / 0.15^2), rounded up to a multiple of 50, minimum 400. At the floor N = 400.
  "Confirms" means the council accepts the computed N or cancels Stage B; it never picks a smaller N.
  **Early launch exception (the only one; Sol r3 SF1):** for 600 < N <= 1,000, once Stage A has passed, the sizing
  record is logged, the manifest is committed and the cross-machine identity check has passed, the Mac may play whole
  chunks already assigned to it within 964000-964399 while confirmation is pending. Only launch status, completion and
  timing are used for dispatch; game outcomes stay out of the confirmation decision; if the council cancels, those
  outputs are marked excluded. Every other Stage B launch waits for confirmation. For N > 1,000 the block amendment is
  settled and logged and the production guard updated before any production launch.
  The sizing record prints the projected games and hours under the machine split, repriced from the smoke's measured
  worker time, counting only whole Mac chunks that fit before its cutoff (for scale: 800-900 deals on Linux alone are
  about 54-61 h before tails, Sol r2 SF3); a block outside 964000-964999 is a logged amendment with the production
  guard updated before launch. If the computed integer N exceeds
  **600**, the council (Sol + Opus) confirms before any Stage B game (Opus r1 B2); above 1,000 it decides the block. N and the range go into a logged sizing record before any
  Stage B game; no extension.
- **Cost:** LH arms about 100 worker-s per game on the Mac, about 326 on Linux (Round 24 copy 1 replay: 450 games in
  5.1 h at W=8). N = 400: 2,400 games, about 5.6 h on the Mac alone at W=12, about 27 h on Linux alone; N = 800-900:
  4,800-5,400 games, about 54-61 h on Linux alone. Expect Stage B mostly on Linux (Opus r2 SF7).
- **Routes (fixed before data):** HELPS: RR replaces R in the reference shop rule (LH2RRAOa4) and is the next
  baseline. HURTS, or NMR with the upper end below +0.15: rerolls at this budget and check add little on these finals;
  the next lever is chosen by the council from the facts (Antes 3 and 7 scope, packs, the hand player). NMR otherwise:
  recorded, not rerun without a new reason. INVALID EVIDENCE or INSUFFICIENT SWAP EXPOSURE: no route; diagnosis to
  the council.

## 6. Two machines
- Linux owns the experiment (plan, reviews, recording, write-up); Stage A runs on the Mac while it is available
  (section 4). The MacBook is available until **14:00 SGT
  19 Nov** (owner); after that it is used only under the power rule (AGENTS.md).
- **Code** through GitHub, branch `jackdaw-rust-upgrade`; both job copies at the same committed, pushed head. Setups:
  Linux `~/.cache/jdvenvs/py-rust023`, Mac `~/personal_projects/balatro_rl/.venvs/py-rust023` (both official jackdaw
  0.2.3 wheels; wheel names and sha256 as frozen in `shop22_plan.md` section 6). Job copies: Linux `git worktree add
  --detach jobs/shop25/run <sha>`, Mac APFS clone (`notes/decisions/disk/move_home.md`). Models copied from the pinned
  paths with sha256 checks, never linked.
- **Identity (Sol r1 B4):** Round 24 replayed copy 1 on Linux and found it identical to the Mac's shop21 records on 450
  deals (every stream); copies 2-3 were replayed on the Mac only (Opus r1 SF7). Copy s1 suffices here because both
  arms of a (copy, deal) always run on one machine, so a platform difference could not bias P; the check guards
  against an RR path that behaves differently by platform. The new path must be covered too: deals **963010-963019**, copy s1, both Stage B arms (20 LH
  games) on each machine, compared as in `shop22_plan.md` section 6 (all streams incl. `rr_log`, timing keys removed;
  missing stream or game fails; each expected (deal, arm) matched exactly once in both results and checkpoints, from
  the required sets, not only by agreement between the two outputs). **Coverage required:** at least one matched RR game with a legal reroll followed by
  an R scoring attempt, and at least one matched executed post-reroll (k >= 1) swap; coverage counts are printed. If
  the ten deals lack coverage, the predeclared diagnostic-only supplement **963030-963059** (copy s1, LH2RRAOa4 only)
  is compared the same way. The identity games run right after the smoke, in the same window as Stage A (Opus r2
  SF3); a supplement or limited capacity can still put identity on the critical path, and the Linux fallback covers a
  failure or a missed cutoff. The sizing record prices Linux from the Linux smoke and the Mac from the Mac identity
  games, with allowance for short jobs and slow final workers (Sol r3 SF2). Any difference, or no coverage after the supplement: no Mac chunk counts; Stage B runs on
  Linux. If the check cannot finish before the Mac's cutoff, Stage B runs on Linux.
- **Stage B split by 50-deal chunks:** a shared manifest (`notes/decisions/rust_port/round25/chunks.tsv`, committed
  before launch) gives
  each chunk one owner and one `--out`. The Mac (W=12) takes chunks from the start of the block, Linux (W=8) from the
  end; each chunk is a resumable job (both arms, three copies) with internal job splits sized from `scripts/machine.py`
  (printed at launch) to keep the workers busy; dispatch uses the smoke's measured worker time with a tail allowance
  (a 50-deal chunk is about 42 min at 100 worker-s/game and W=12, about 3.4 h on Linux at about 326). A chunk counts
  only when complete and checked against its platform wheel, the common code and run pins, with provenance kept. At
  14:00 SGT (or earlier under the power rule): reconcile the Mac's finished chunks, stop the Mac job, then reassign
  each unfinished chunk to Linux whole, with a new `--out`, in the manifest; the Mac's partial output is kept and
  labelled not counted. The Mac's last chunks before its cutoff are 10 deals each, so little is lost (Opus r1 SF8); those 10-deal chunks
  are written into the manifest before launch, never added later (Opus r2 SF4). Combine:
  `finalize_panel.py` on the Mac, rsync from an explicit list into `jobs/shop25/from_mac/`, `sha256sum -c` on arrival;
  the checker reads all chunk folders and checks each (copy, deal, arm) once.
- **Launch and wake:** Linux systemd user units; Mac `nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash ...`
  over `ssh mac`, writing `DONE`/`FAILED` into its `--out`. A Monitor until-loop on those markers and the Linux units,
  plus the protocol heartbeat (T3 `schedule_task`, about 2 h, bound to this thread) armed before the first long job.

## 7. Controls and validity
As shop21 section 6, with RR's first executed reroll in place of R's first swap for prefix identity, and with step
accounting `RR steps = rerolls + 2 x swaps`. Pins add the RR config hash. Loophole review as shop21 (blinds from blind
rows match runs.csv, no game above 24, every win has 24, Mr. Bones saves listed), plus: dollars never below the floor
after paying any RR reroll. Obelisk tracking line in every readout. Wins descriptive.

## 8. Build and tests (minimum list, `notes/minimum_tests.md`; once, at the final code, on Linux)
- **Code** (no `native/`, no observation change, so no clean-clone regression): RR in `scripts/replacement_rule.py` as a
  wrapper around R's `evaluate` / `execute` plus a reroll executor; arms `RRAO`, `LH2RRAOa4` in
  `rust_scripted_shop.ARMS`; `--shop25-production A|B` guarding 963100-963249 and 964000-964999; `rr_log`;
  `scripts/shop25_check.py` (Stage A measures, gates and stop rules; identity; multi-`--out` combine; Stage B sizing and
  verdict), built from `shop21_check.py` / `shop22_check.py`.
- **Tests:**
  1. Null control: RR with `max_rerolls = 0` gives games identical to RAO on 3 deals (963020-963022), including the
     `events` stream with its rule labels.
  2. Reroll executor on fixtures: legal Reroll only; condition `dollars - reroll_cost >= floor` at the boundary (equal
     passes, one dollar short refuses) under the ordinary cap (floor 25) and a raised cap (floor 50); dollars fall by exactly the cost; the next reroll's cost is the engine's; at
     most 5 per exit; isolation and step accounting asserted; a refused or episode-ending reroll raises.
  3. k = 0 equals R: on 3 deals, RR's k = 0 outcome and choice equal R's at every firing up to the first reroll.
  4. Checker fixture: prefix identity pass and fail (an earlier shop event differs; a blind row differs before the first
     reroll); no-reroll games must be identical end to end; duplicate or missing (copy, deal, arm) refused against the
     expected deal and arm sets (not only agreement between outputs); a partial chunk refused; the same no-action
     firing removed from both arms' logs with totals adjusted fails on the unmatched exit (Sol r2 B2); a reroll record
     with a missing `interest_cap` or dollars below the floor fails.
  5. Production guard: arms refused outside their reserved blocks and other arms refused inside them; smoke,
     identity and test runs use the same executable without the A/B flag on their own deals.
  6. Reroll executor at $0 (a free reroll, still counted and floored) and at an already escalated price (an agent
     reroll earlier in the visit); `cash_joker` boundary (Bull or Bootstraps held: no reroll; neither held: reroll).
- **Smoke:** RRAO and LH2RRAOa4 on deals **963000-963009**, copy s1, Linux, through the production script, with timing.
  Expensive runs are gated on their own soundness: the smoke, the minimum tests and Stage A's evidence gates. Code is
  not sent to another council round unless a gate fails.

## 9. Deals
Smoke 963000-963009; identity check 963010-963019; tests 963020-963029; identity supplement (diagnostic only)
963030-963059; Stage A 963100-963249; Stage B 964000-964999
(first N). All from the unseen 963000-969999 range; none in 976000-976099.

## 10. Disk (expected)
Linux job worktree about 3.7 GB (removed at close-out with the owner's approval); models 3 x 7 MB; Stage A under 10 MB;
smoke and identity under 10 MB; Stage B about 25 MB compressed across both machines (shop21: 27 MB for 2,700 games).
Mac: the clone shares blocks; outputs about 25 MB. Close-out per protocol step 7.

## 11. Risks
- Spending on rerolls lowers money at later shops; the agent may then buy less on its own. Stage A prints dollars at
  shop entry by ante per arm; stop rule 4 catches clear harm.
- The agent resells rule buys (shop17: 30% within one blind for unscored rule buys; R's own in shop21 lower). Stop rule 3.
- R's one-hand check misses Water / Needle / Wall (shop22 facts F3): rerolls help only through boards R can see as
  stronger. A clear-rate check was not chosen (Q5: 30 s per exit, too slow to call per reroll).
- Rerolls change the shop RNG stream, so later shops differ between arms after the first reroll: expected; the deal
  stays the unit and prefix identity is checked only up to that point.
- The Mac leaves at 14:00 SGT: chunks keep the split clean (section 6).

## 12. Council r1 (19 Nov 2026)
Sol r1 DISAGREE (`advisor/shop25_plan_sol_r1.md`), 4 blocking, all taken: B1 live reroll spec and assertions
(section 3 steps 3-4, 7; test 6); B2 fail-closed records (section 3 Logs; section 4 gates); B3 HURTS without the
swap-exposure gate, HELPS with it (section 5); B4 identity coverage of the new path, chunk manifest, Linux fallback
(section 6). Should-fix taken: SF1 (no_offer guards, fail closed after scoring failures), SF2 (wording, held-joker
counts), SF3 (integer N, flags for smoke and identity runs, machine.py and chunk timing).
Opus r1 DISAGREE (`advisor/shop25_plan_opus_r1.md`), 2 blocking, both taken: B1 no reroll while Bull or Bootstraps is
held (`cash_joker`; 1,085 of 6,844 would-be rerolling firings in Round 24's exits); B2 Stage A harm stop at upper end
below 0, sizing record with projected hours, council confirmation above N = 600. Should-fix taken: SF1 sizing ratio
1.129; SF2 labels (swaps under `RAO`, rerolls `RR`; test 1 compares events); SF3 rule rerolls apart from the agent's;
SF4 hook details; SF5 k >= 1 outcomes; SF6 per-evaluation rows and the full-row k = 0 gate; SF7 identity wording;
SF8 Stage A on the Mac, 10-deal chunks before the cutoff; SF9-SF10 readouts; SF11 floor `max(25, interest_cap)`.
Not taken: SF8's alternative (Linux resuming a Mac chunk from its game records): whole-chunk reruns keep one machine
per chunk. Conflict resolved: Sol r1 B2 put k >= 1 swaps under `RR`; Opus SF2 under `RAO`; `RAO` chosen (prefix
identity stops at the first reroll either way, and it matches RB's precedent).

Council r2 (19 Nov 2026): Sol r2 DISAGREE (`advisor/shop25_plan_sol_r2.md`), 2 blocking, both taken: B1 one floor
`max(25, interest_cap)` in the condition, config pin, records and tests; B2 firing completeness derived from the
driver's in-scope NextRound events, with a fixture. Should-fix taken: tracked chunk manifest path, identity in the
order and the supplement in the deal ledger, identity against required sets, repricing in the sizing record, failure
fraction by arm, one exposure label.
Opus r2 AGREE (`advisor/shop25_plan_opus_r2.md`, reviewed at 8ef1051c6), no blocking; text should-fixes SF1-SF6 applied
(early Mac chunks while the council confirms N, "confirms" defined, identity beside Stage A, tail chunks in the
manifest, wording and cost at 326 worker-s, snapshot key names). Next: Sol r3.

Council r3: Sol r3 AGREE at 7a85d8d42 (`advisor/shop25_plan_sol_r3.md`), no blocking; its two wording should-fixes
applied at freeze (one early-launch exception in section 5; identity beside Stage A in the order). Opus r2 AGREE.
**Council PASSES (Sol + Opus AGREE).** FROZEN 19 Nov 2026 (sha256 in the campaign log row `freeze`).

