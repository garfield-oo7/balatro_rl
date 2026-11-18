# shop25 plan: score-checked rerolls at the shop exit (fixed shop13c finals, obs v2, no training) — DRAFT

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
agent does not use. Per offer, a clear-chance gain of 0.10 or more showed on 11-22% of offers on contested boards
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
  smoke -> Stage A -> stop rules -> Stage B sizing record -> Stage B -> verdict -> result council.

## 3. Rule RR (to FREEZE)
At the agent's greedy NextRound in a `shop` phase with ante 4-6 (R's `in_scope`), before AO, one RR firing per exit:

1. **k = 0:** an R evaluation exactly as frozen (same estimator seeds `deal x 100 + visit`, same samples). If its
   outcome is `swap`, execute it (R's executor) and stop: RR is then identical to R at this exit.
2. **Stop without rerolling** if the outcome is `free_slot`, `hidden`, `stone` or `current_fail` (R would do nothing;
   RR does nothing more).
3. **Reroll condition** (outcome `no_pass` or `no_offer`): the Reroll entry is legal in the base mask, and
   `dollars - reroll_cost >= 25` with `reroll_cost` the live `current_round.reroll_cost` (so $25 stays after paying:
   full interest kept), and fewer than **5** rerolls have been made by RR at this exit. Otherwise stop.
4. **Reroll:** RR steps Reroll under `RunWrapper.scripted` with R's executor pattern (cap +1 per step, kept for the
   game; isolation asserted before and after; the step must not end the episode). Asserted afterwards: dollars fell
   by exactly the paid cost; the shop's joker offers have new sort ids; agent steps unchanged; base steps +1.
5. **k = k + 1:** a new R evaluation on the new shop, with the **same estimator seeds** as k = 0 (the pool and samples
   do not depend on the shop), the same margin, reserve and classes. `swap`: execute and stop. Otherwise back to 3.
6. At most one swap per exit (R's rule). Money spent on rerolls is never refunded; a later swap must still leave
   `a >= 25`.

Notes:
- The reroll draws from the game's own shop RNG: exactly what a real player sees on rerolling. No peeking: the
  estimator, pool and samples are R's (shop21 test 2 covers them); no future offer is read before its reroll.
- RR never rerolls where the agent's own policy is acting: it fires only at the agent's chosen NextRound, after all
  the agent's shop actions, as R does. Pack openings, blinds and the agent's other choices are untouched.
- **Logs.** `rr_log`, one row per firing in scope: R's row for each evaluation k (with `k`), the number of rerolls,
  dollars before and after, reroll spend, the k of the swap (or none), outcome per k, seconds. `rao_track` as R for
  executed swaps, plus `k`. Runs row: `rr_firings`, `rr_rerolls`, `rr_spend`, `rr_swaps`, `rr_swaps_k0`.
- **Config pin:** R's config hash plus `{max_rerolls: 5, floor: 25, seeds: "same as k0"}`.

## 4. Stage A: AO diagnostic (no verdict)
- **Block:** fresh deals **963100-963249** (150 deals) x 3 copies x {RAO, RRAO} = **900 games**, greedy, Linux, W=8.
- **Measures:** firings in scope; rerolls per firing and per game; spend per game and by ante; swaps by k (k = 0 vs
  k >= 1); RR-only swaps (k >= 1) per game and per copy; r and lower bound of executed swaps; top bought and sold keys;
  retention of RR-bought jokers (agent sales within 1 and 3 completed blinds, held to end), against R's own in the RAO
  arm; dollars at shop entry by ante per arm; R/RR failures; RR seconds per game; blinds per arm and RRAO - RAO
  deal-paired with a 95% interval, descriptive except for stop rule 4.
- **Evidence gates first:** as shop21 section 4 (completeness, pins, validity, step accounting, loophole checks), with:
  - **Prefix identity:** each RRAO game equals its RAO game up to RR's first executed reroll: complete blind rows with
    `blind_no <= blinds_done` at that firing are equal, and the shop event sequence before that reroll is equal
    (`rr_log` records `events_before`, the length of the game's event list when the firing starts; the control's first
    `events_before` events must equal the RR arm's). Games where RR never rerolled equal the control end to end (runs
    row without rule fields, every blind row, step count).
  - **k = 0 equals R:** at every firing up to and including the first reroll, RR's k = 0 outcome and choice equal what
    RAO did at the same (copy, deal, visit), pair by sort ids.
  - Any failure: INVALID EVIDENCE, no Stage B, diagnosis to the council.
- **Stop rules (valid evidence; any one stops shop25 before Stage B; the council reviews the diagnosis):**
  1. *Negligible exposure:* fewer than 45 of 450 RRAO games with an RR-only swap (k >= 1), pooled, or any copy under
     8 of 150. Equality passes.
  2. *Scorer failure:* R's failure share (shop21 rule 2) over all RR evaluations above 1% (strict).
  3. *Upgrades undone:* 50% or more of RR-only bought jokers with at least 1 completed blind after are sold by the agent
     within 1 completed blind (only when at least 30 are eligible; else descriptive).
  4. *Clear harm under AO:* the upper end of the 95% interval of RRAO - RAO below **-0.15** blinds. (A cheap guard
     against a spend that starves later shops; AO is not the reference, so nothing milder stops here.)
- **Cost:** AO games about 5.5-6 worker-s on the Mac, 15 on Linux; RR adds up to 5 extra R evaluations per firing at
  about 0.26 s each. Estimate 30-40 minutes on Linux W=8; the smoke re-measures.

## 5. Stage B: confirmation under the reference hand player
- **Block:** fresh deals **964000-964999** reserved; the first N are played.
- **Arms:** LH2RAOa4 vs LH2RRAOa4, all three copies, greedy.
- **Primary P = LH2RRAOa4 - LH2RAOa4**, mean blinds beaten, deal-paired (per deal the mean over the three copies of the
  arm difference; P the mean over N deals; 95% half-width 1.96 x sd / sqrt(N)).
- **Verdict, in this order:** (1) evidence gates (as Stage A, plus the loophole review): failure = INVALID EVIDENCE;
  (2) exposure gate: in every copy at least ceil(0.10 x N) games with an RR-only swap, else INSUFFICIENT EXPOSURE;
  (3) HELPS = lower end above 0, HURTS = upper end below 0, else NO MEASURED READING; strict. Per-copy differences
  beside; wins descriptive. Scope: test-time change on three fixed copies; the deal is the unit; mean blinds beaten.
- **Sizing (fixed before Stage A data):** s_A = sd over the 150 Stage A deals of the deal-mean RRAO - RAO difference;
  s_plan = max(s_A x 1.0533, 0.933) (0.933 = shop21 Stage B's per-deal sd of P; a planning proxy, not a power
  guarantee); N = ceil(7.85 x s_plan^2 / 0.15^2), rounded up to a multiple of 50, minimum 400. At the floor N = 400.
  Above s_plan 1.693 (N > 1,000) the council decides first. N and the range go into a logged sizing record before any
  Stage B game; no extension.
- **Cost:** LH arms about 100 worker-s per game on the Mac, about 300 on Linux (Round 24 copy 1 replay: 450 games in
  5.1 h at W=8). N = 400: 2,400 games, about 5.6 h on the Mac alone at W=12, about 25 h on Linux alone.
- **Routes (fixed before data):** HELPS: RR replaces R in the reference shop rule (LH2RRAOa4) and is the next
  baseline. HURTS, or NMR with the upper end below +0.15: rerolls at this budget and check add little on these finals;
  the next lever is chosen by the council from the facts (Antes 3 and 7 scope, packs, the hand player). NMR otherwise:
  recorded, not rerun without a new reason. INVALID EVIDENCE or INSUFFICIENT EXPOSURE: no route; diagnosis to the
  council.

## 6. Two machines
- Linux owns the experiment (plan, reviews, Stage A, recording, write-up). The MacBook is available until **14:00 SGT
  19 Nov** (owner); after that it is used only under the power rule (AGENTS.md).
- **Code** through GitHub, branch `jackdaw-rust-upgrade`; both job copies at the same committed, pushed head. Setups:
  Linux `~/.cache/jdvenvs/py-rust023`, Mac `~/personal_projects/balatro_rl/.venvs/py-rust023` (both official jackdaw
  0.2.3 wheels; wheel names and sha256 as frozen in `shop22_plan.md` section 6). Job copies: Linux `git worktree add
  --detach jobs/shop25/run <sha>`, Mac APFS clone (`notes/decisions/disk/move_home.md`). Models copied from the pinned
  paths with sha256 checks, never linked.
- **Identity:** Round 24 showed the Linux and Mac builds give identical LH2RAOa4 games on 450 deals x 3 copies (every
  stream). The new arm adds only scripted engine steps (Reroll) to R, so the identity check is short: deals
  **963010-963019**, copy s1, both Stage B arms (20 LH games) on each machine, compared as in `shop22_plan.md` section 6
  (all streams, timing keys removed; any difference: stop, diagnose, no cross-machine panel).
- **Stage B split by 50-deal chunks:** the Mac (W=12) takes chunks from the start of the block, Linux (W=8) from the end,
  each chunk a resumable job with its own `--out` (both arms, three copies). A chunk counts only when complete. At
  14:00 SGT the Mac stops (or earlier if the power rule says so); its unfinished chunk is re-run whole on Linux (same
  deals, so the same games by the identity check); the Mac's partial output is kept and labelled not counted. Combine:
  `finalize_panel.py` on the Mac, rsync from an explicit list into `jobs/shop25/from_mac/`, `sha256sum -c` on arrival;
  the checker reads all chunk folders and checks each (copy, deal, arm) once.
- **Launch and wake:** Linux systemd user units; Mac `nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash ...`
  over `ssh mac`, writing `DONE`/`FAILED` into its `--out`. A Monitor until-loop on those markers and the Linux units,
  plus the protocol heartbeat (T3 `schedule_task`, about 2 h, bound to this thread) armed before the first long job.

## 7. Controls and validity
As shop21 section 6, with RR's first executed reroll in place of R's first swap for prefix identity, and with step
accounting `RR steps = rerolls + 2 x swaps`. Pins add the RR config hash. Loophole review as shop21 (blinds from blind
rows match runs.csv, no game above 24, every win has 24, Mr. Bones saves listed), plus: reroll spend never takes
dollars below 25 at the moment of the reroll. Obelisk tracking line in every readout. Wins descriptive.

## 8. Build and tests (minimum list, `notes/minimum_tests.md`; once, at the final code, on Linux)
- **Code** (no `native/`, no observation change, so no clean-clone regression): RR in `scripts/replacement_rule.py` as a
  wrapper around R's `evaluate` / `execute` plus a reroll executor; arms `RRAO`, `LH2RRAOa4` in
  `rust_scripted_shop.ARMS`; `--shop25-production A|B` guarding 963100-963249 and 964000-964999; `rr_log`;
  `scripts/shop25_check.py` (Stage A measures, gates and stop rules; identity; multi-`--out` combine; Stage B sizing and
  verdict), built from `shop21_check.py` / `shop22_check.py`.
- **Tests:**
  1. Null control: RR with `max_rerolls = 0` gives games identical to RAO on 3 deals (963020-963022).
  2. Reroll executor on fixtures: legal Reroll only; condition `dollars - reroll_cost >= 25` at the boundary (equal
     passes, one dollar short refuses); dollars fall by exactly the cost; the next reroll's cost is the engine's; at
     most 5 per exit; isolation and step accounting asserted; a refused or episode-ending reroll raises.
  3. k = 0 equals R: on 3 deals, RR's k = 0 outcome and choice equal R's at every firing up to the first reroll.
  4. Checker fixture: prefix identity pass and fail (an earlier shop event differs; a blind row differs before the first
     reroll); no-reroll games must be identical end to end; duplicate or missing (copy, deal, arm) refused; a partial
     chunk refused.
  5. Production guard: arms refused outside their reserved blocks and other arms refused inside them.
- **Smoke:** RRAO and LH2RRAOa4 on deals **963000-963009**, copy s1, Linux, through the production script, with timing.
  Expensive runs are gated on their own soundness: the smoke, the minimum tests and Stage A's evidence gates. Code is
  not sent to another council round unless a gate fails.

## 9. Deals
Smoke 963000-963009; identity check 963010-963019; tests 963020-963029; Stage A 963100-963249; Stage B 964000-964999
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
