# Round 27 plan: RR78, score-checked rerolls at the Ante 7-8 shops (fixed shop13c finals, obs v2, no training) — FROZEN 20 Nov 2026

Round 27 (council PASS 20 Nov 2026, `advisor/next_after_shop25_{sol,opus}_r1.md`). Facts: `round27/facts/data_facts.md`
(recorded shop25 games) and `round27/facts/code_facts.md` (code and engine). Baseline: **LH2RRAOa4**, shop25's arm and
the reference since shop25 (HELPS, +0.366 +/- 0.092, entry 64; `shop25_plan.md`, frozen at b2a333cbb). Everything this
plan does not change is as frozen in `shop25_plan.md` sections 3 and 7 (and shop21 sections 3-7 through it) and is
cited, not repeated. Draft by the Round 27 thread (Opus 5.5, high), 20 Nov 2026. Review: council of Sol (codex
gpt-6.2-sol, xhigh, priority) + Opus (claude-opus-5-5, high); passes when both AGREE with no open objection, at most 3
rounds; after 3 rounds without agreement the more conservative option is taken and logged (AGENTS.md, Autonomy).
Nothing is trained, so nothing can enter a reward.

## 1. Question and why it matters for the win rate
**Question.** When shop25's rule RR, unchanged, may also act at the agent's shop exits in Antes 7 and 8, do the fixed
shop13c finals under the reference hand player beat more blinds?

**Why (facts, corrected from the council's premise).**
- Games that get far die late: of the 1,148 RR-arm games (3 copies x 1,250 deals) that reach an Ante 7 exit, 706 lose at
  Ante 7 (61.5%) and 324 of the 442 that reach Ante 8 lose there (73.3%); 118 win (data facts Q3). Most of those
  losses are at the Boss (61% at Ante 7, 79% at Ante 8). A saved game there is worth more wins per point of loss share
  than a save at Antes 4-6 (Opus r1, C3).
- Under RR the agent's shop at Antes 7-8 is left alone: R and RR stop at Ante 6, and the agent buys 0.10-0.12 jokers per
  visit there itself (Opus r1, C2).
- **The money is less than the council read.** The $63 / $93 shop-entry figures are means with a long tail. At exit 18
  (the first Ante 7 exit, the only one the recorded control can tell us cleanly) the RR arm holds a median $38 (mean
  $52.8); exits that can trade afford 1.52 rerolls on average, about what RR had at Antes 4-6 (1.35-1.98); 11% cannot
  afford one. Later exits look richer (2.3-4.1 rerolls) but those are upper bounds, because RR78's spending at the
  earlier Ante 7 exits will lower them (data facts Q2).
- **Bull or Bootstraps blocks more rerolls late:** held at 25% of Ante 7 exits and 34% of Ante 8 exits (12-20% at Antes
  4-6). RR does not reroll there (`cash_joker`); R's one look still runs. Free slots are rare (about 1%), so R acts at
  almost every exit.
- **The per-look hit rate falls with the ante:** RR-only swaps per reroll 10.4% / 6.1% / 4.0% at Antes 4 / 5 / 6.
  Estimated games with a 7-8 trade: 18-35 per copy (exit 18 only, 2.5-4% per look) to 83-133 (every 7-8 exit at the
  recorded money) (data facts Q2c). Stage A measures it.
- R's one-hand check cannot see the Ante 8 showdown bosses (Amber Acorn, Violet Vessel, Crimson Heart, Verdant Leaf,
  Cerulean Bell all act only in the boss round; code facts Q3) or The Wall / Needle / Water at Ante 7. RR78 can only
  help through boards R scores as stronger in general.

**Forecast (heuristic, Opus r1):** +0.03 to +0.10 blinds, up to about +0.5 points of win rate. This plan sizes for
+0.05 blinds (section 5). Wins are a declared secondary, not the primary: the paired win difference is too rare an
event to resolve at an affordable N.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4 (pins in `shop20/results/out/pins.txt`),
  copied into each job with their training manifests and re-pinned at launch.
- **One change:** rule **RR78** = RR with its scope Antes (4, 5, 6, 7, 8) instead of (4, 5, 6). Nothing else changes:
  R's check (margin 0.15, z 2.33, 32 samples, reserve $25, classes, estimator seeds `deal x 100 + visit`), RR's 5-reroll
  cap, floor `max(25, interest_cap)`, the `cash_joker` stop, the guards, one trade per exit, labels and logs. AO stays at
  `joker_order_rule.VERSION = 1` in both arms whatever shop26 decides about AO2.
- **Arms:** control `LH2RRAOa4` (frozen, shop25); treatment **`LH2RR78AOa4`** (identical plus the scope).
- **Order:** this draft -> council (Sol + Opus) -> freeze (sha256 + commit in a log row) -> build on branch `round27`
  (section 8) and minimum tests -> smoke (Mac) -> Stage A (Mac) -> stop rules and sizing record -> Stage B (Mac) ->
  verdict -> result council -> write-up and close-out.

## 3. Rule RR78 (to FREEZE)
RR exactly as `shop25_plan.md` section 3, with `in_scope` reading the arm's antes (4-8). Consequences, stated so the
checker can test them:
1. Through Ante 6 the two arms are the same rule on the same game: every Ante 4-6 firing is identical (rows, steps,
   hashes).
2. The arms first differ at the treatment's first firing at ante >= 7 **that takes any step** (a k = 0 swap or a
   reroll). A 7-8 firing that takes no step (R finds nothing and the floor, cap, `cash_joker` or a guard stops RR) leaves
   the game unchanged (R's isolation assertions; shop25 test 1). A k = 0 swap at Ante 7-8 is part of the change: the
   control never fires there.
3. The firing at exit 23 (the shop before the Ante 8 Boss) keeps the $25 floor and R's $25 reserve, although money has
   no later use there. Deliberate: one change at a time (variant B1 is the named follow-up, section 9).
4. Identity: the treatment's identity is the control's recorded identity plus one block `rr78` = {version 1, the RR
  block and its digest, antes [4, 5, 6, 7, 8], owner}. R's digest 1a1ade4a and RR's digest c0a5989a stay byte-identical;
  the embedded `rr.r.antes` keeps reading [4, 5, 6] (R's identity), and the scope is read from `rr78.antes`.
5. The ante never falls within these games (0 decreases in 7,500 recorded games; no LH arm buys vouchers), so "ante >=
   7" is a clean divergence key. The checker asserts it per game.

**Eligibility (the rule's actual trigger; Sol r1 B1, Opus r1 B1).** A (copy, deal) pair is *eligible* when its control
game has at least one agent shop exit at ante 7 or 8: an `events` row with `phase == "shop"`, `action == "NextRound"`,
an empty rule label and `ante in {7, 8}`, the same predicate the hook tests (`rust_scripted_shop.py:1520`: phase, the
agent's NextRound choice, the snapshot's ante). No exit count is used. "Reached exit 18" only describes the historical
Stage A set, where the two coincide (checked on all 3,750 recorded games). The checker reports an eligible pair with
blinds < 18 as a descriptive count; an **ineligible pair with blinds >= 18 is added to the treatment set and must equal
its control end to end** (Opus r2 SF1: otherwise it would be zero-filled with no check; none is expected). Control stream completeness is reconciled per game against the independent AO firing log,
which fires at every agent exit from Ante 3 before the driver records `NextRound` (Sol r2).

**Divergence cut.** The arms first differ at the treatment's first rule-labelled event (`RAO` sale of a swap, any k,
or `RR` reroll) at an ante 7-8 firing; prefix checks cut both event lists at that firing's `events_before` and compare
every complete blind row up to its `blinds_done`.

**Exposure unit (used by stop rules and the verdict):** a game is *exposed* when the treatment executed at least one
rule swap (any k) at a firing with ante >= 7. Rerolls without a swap are counted and reported but are not exposure.

**No interim looks (Opus r1 SF3).** Per-chunk checks report validity only (gates, counts, hashes); they print no arm
difference, mean, win count or exposure count; the panel runner's end-of-run summary on every Round 27 route prints
counts and timing only (Sol r2). Dispatch uses only launch status, completion and timing. Each stage's
outcome measures are computed once, when the stage is complete. No extension of N, no verdict on partial chunks.

## 4. Stage A: sizing and exposure on spent deals (descriptive, no verdict)
- **Pairs:** the eligible pairs (section 3) of 964000-965249 under the recorded LH2RRAOa4 games: 1,148, equal to
  `round27/facts/stageA_pairs.tsv` (388 / 369 / 391; the checker asserts the equality). The treatment plays only these;
  the control is shop25's recorded game. Every other pair has difference 0 by construction (section 3 item 2) and is
  filled with 0.
- **Archive pin:** the 26 counted shop25 Stage B raw outs (`archive/shop25/`: B01-B22 Mac, B23, B24, B25_linux2, B26
  Linux) are listed with their sha256 in `round27/stageA/archive_inputs.sha256` (from shop25's VB.json and
  `archive/shop25/sha256.txt`), committed before any Stage A game; the checker reads only those files and refuses any
  other or a hash mismatch.
- **Lists:** `round27_check.py lists-a` writes the Stage A treatment list (eligible pairs plus the skip sample) and the
  control-rerun list from the archive; both are committed with their sha256 in a log row before any Stage A game. The
  checker rebuilds them independently at readout and requires an exact match with what was played.
- **Why spent deals are acceptable here:** the RR78 idea came from these deals' descriptive statistics, so Stage A only
  sizes Stage B, checks exposure and guards against harm. It is never evidence for the verdict.
- **Two check samples, chosen by rule before any Stage A game:**
  - *Control rerun (48 pairs):* within each copy, rank the Stage A pairs by `sha256("r27rerunA:<copy>:<deal>")`; take the
    first 4 recorded on Linux (deals 965050-965249) and the first 12 recorded on the Mac. Rerun as LH2RRAOa4 on the Mac
    and compare the whole game with the recorded one, every stream, timing keys removed. This covers both recording
    platforms and all three copies (code facts item 8).
  - *Skip check (30 pairs):* among ineligible pairs that ended at 15-17 blinds (lost in Ante 6; every Ante 4-6 exit the
    game reached was a firing), rank by `sha256("r27skipA:<copy>:<deal>")` and take the first 10 per copy. Play the
    treatment and compare the whole game with the recorded control (must be identical).
  - Hashes are the hex sha256 of the ASCII string with the copy as a decimal 1-3 and the deal as a decimal integer.
- **Cost (Mac, W=12):** 1,148 x about 142 worker-s + 48 x 138 + 30 x about 110, x 1.10 wall overhead / 12: **about 4.4 h**
  (data facts Q5; battery pauses excluded). Stage A starts only after the section 10 panel row has ended (no two W=12
  jobs at once); `scripts/machine.py` is printed before each launch.
- **Evidence gates (any failure: INVALID EVIDENCE, no Stage B, diagnosis to the council):**
  1. Completeness: the checker rebuilds the expected (copy, deal, arm) set from the pinned archive and the hash rules
     (eligible pairs, skip sample, rerun sample) and requires an exact match with the games played: each exactly once,
     a missing or extra game fails, a partial out is refused.
  2. Pins (Sol r1 B2): gameplay identity compared after removing the export-only keys `model`, `thresholds` and
     `engine_by_chunk`; `thresholds` checked separately against shop25's; the control's non-platform identity equals
     shop25's recorded `identity.json`; the treatment's equals it plus `rr78` (section 3 item 4); the engine wheel is the
     exact pinned wheel of its platform for each archived chunk (its recording platform) and for each new job; models by
     sha256. **Code binding (Sol r1 B2, Opus r1 SF1):** every Round 27 out (smoke, Stage A, Stage B, identity; list
     runs and range runs alike: the Stage B and smoke controls and the identity runs get the same manifest, Opus r2 SF3)
     has a manifest whose git head equals the frozen build head logged at launch, strict on restart (no relaxed head for
     lists), refuses dirty tracked gameplay files (`scripts/`, `native/`, `requirements*`) on every route (Sol r2),
     with the dependency freeze and the absence of scorer override variables (`BALATRO_SCORE_GUARD`,
     `BALATRO_SCORE_ROUTE`, `BALATRO_SCORE_RNG`: refused at launch, as shop26). A code fix during the round means a new
     build head, new job copies and new outs, logged.
  3. Firing completeness: treatment one `rr_log` k = 0 row per agent shop exit at antes 4-8, with consecutive k inside
     each firing; control (recorded) one per exit at antes 4-6.
  4. Firing match: every Ante 4-6 treatment `rr_log` row equals the recorded control's row in every field except
     shop25's full set of timing keys (as gate 6, Opus r2 SF5); extra treatment firings are all at ante >= 7.
  5. Prefix identity: up to the first 7-8 firing with steps > 0, the event lists are equal (that firing's
     `events_before` cuts both) and every complete blind row with `blind_no <= blinds_done` is equal. Where the treatment
     took no 7-8 step, the whole game equals the control (runs row without rule fields, blind rows, ordered events, step
     count).
  6. The two check samples above are identical end to end, compared on the raw streams with shop25's named timing-key
     exclusions.
  7. Accounting and loopholes as shop25 section 7 (steps = agent + AO + rerolls + 2 x swaps; reroll debit = price;
     dollars never below the floor after a rule reroll; blinds from blind rows = runs row; no game above 24; every win
     has 24; ante never falls).
- **Stop rules (valid evidence; any one stops Round 27 before Stage B; the council reviews the diagnosis):**
  - S1 *Negligible exposure (Opus r1 SF2, raised):* fewer than 150 exposed games pooled (4% of 3,750), or any copy
    under 40 of 1,250. Equality passes. At 4%, +0.05 blinds needs about +1.25 blinds per exposed game; games reaching
    Ante 7 have about 3 blinds of headroom.
  - S2 *Scorer failure:* over the treatment's evaluation rows at ante >= 7, (sum of `current_fail + preflight_fail +
    scorer_fail`) / (sum of `current_attempt + preflight_attempts`) above 1% (strict); a zero denominator makes S2 not
    applicable.
  - S3 *Upgrades undone:* among 7-8 rule-bought jokers with `end_blinds_done - blinds_done >= 1`, 50% or more removed by
    an agent sale (`removed_by == agent_shop` or `agent_blind`) within a completed-blind difference of 0 or 1 (only when
    at least 30 are eligible; else descriptive). Rule sales and destruction are counted apart.
  - S4 *Harm:* the upper end of the 95% interval of D_A (below) under 0.
  - S5 *Too small to measure:* the sized N (section 5) above 2,000.
  - S6 *Futility (Opus r1 SF2):* the upper end of the 95% interval of D_A below +0.025 (half the sizing target).
  - Every stop that fires is reported, not only the first. S1, S3 and S6 decide whether to spend more compute on this
    mechanism; they are not verdicts on it.
- **Measures (descriptive):** D_A = per deal the mean over the three copies of (treatment - recorded control) blinds,
  zero-filled, mean and 95% interval (1.96 x sample sd with ddof 1 / sqrt(1,250)) over the 1,250 deals, and per copy; exposed games per copy; firings, rerolls, spend,
  stops (incl. `cash_joker`, `floor`, `cap5`) and swaps by ante and by k (k = 0 vs k >= 1); money at 7-8 shop entry;
  retention of 7-8 rule buys; R/RR failures; seconds per firing; wins gained and lost; Ante 7 and Ante 8 loss shares;
  Ante 8 boss beaten rate by boss.

## 5. Stage B: confirmation on fresh deals
- **Block:** fresh deals **966000-967999** reserved; the first N are played (N from the sizing rule).
- **Arms and pairs:** the control LH2RRAOa4 plays every (copy, deal). The treatment LH2RR78AOa4 plays (a) every
  eligible pair (section 3: the control game has an agent shop exit at ante 7 or 8), and (b) a skip-check sample:
  ineligible pairs whose control ended at 15-17 blinds and `int(sha256("r27skipB:<copy>:<deal>"), 16) % 10 == 0`. All
  other pairs are filled with difference 0 (section 3 item 2). Council r1: both seats approve this zero-fill design with
  the trigger-based eligibility and the checks below; the fallback (treatment on every pair, about 1.5x the games) is
  required only if the trigger cannot be read from the control's events.
- **Lists (Opus r1 B1, Sol r1 B1):** after a chunk's control job ends, `round27_check.py lists-b` validates it
  (complete, all required streams, pins, manifest) and only then derives the treatment list; its sha256 is appended to
  the chunk's manifest row and committed before the treatment job starts. These commits are made in the Linux notes
  checkout, never inside a job copy, whose head must stay at the frozen build head (Opus r2 SF2). At readout the
  checker rebuilds the expected treatment set independently from every chunk's control games and the hash rule and
  requires an exact match with both the parsed treatment list and the games played: a missing or extra pair fails. A copy with no eligible pair in a chunk gets no treatment job for that
  copy and an expected empty set.
- **Primary P = LH2RR78AOa4 - LH2RRAOa4**, mean blinds beaten, deal-paired: per deal the mean over the three copies of
  the zero-filled arm difference; P the mean over N deals; 95% half-width 1.96 x sample sd (ddof 1) / sqrt(N). The
  readout also prints the actual sd, the count of non-zero deal differences, and planned vs achieved half-width.
- **Sizing (fixed before Stage A data):** s_A = sample sd (ddof 1) over the 1,250 Stage A deals of D_A's per-deal
  values; s_plan =
  1.10 x s_A (a budget margin for heavy tails and a different deal sample, not a power guarantee; Stage A's control
  already carries RR at Antes 4-6, as Stage B's does); **N = ceil(7.85 x s_plan^2 / 0.05^2)**, rounded up to a
  multiple of 50, minimum 600 (nominal 80% planning power for +0.05 blinds at 95%, under the assumed variance). For scale: s_A = 0.53 (the analog in data facts Q4) gives N = 1,100. N > 2,000 is stop rule S5.
  Why +0.05 blinds: the low half of the forecast, and the largest N the Mac can play in about a day (2,000 deals is
  about 22 h). N and its projected hours go into a logged sizing record before any Stage B game. N <= 1,500: launch
  after the record. 1,500 < N <= 2,000: the council confirms the computed N or cancels; it never picks a smaller N.
- **Evidence gates:** as Stage A gates 1-5 and 7, with the control from the same chunk instead of the shop25 record and
  gate 1's expected set rebuilt from the chunk controls; the Stage B skip-check pairs must be identical end to end; each
  chunk counts only when both its jobs are complete and checked, ran on one machine with the same wheel, and carry the
  frozen build head; all counted chunks share that head.
- **Verdict, in this order (strict inequalities):**
  1. Any gate failure: INVALID EVIDENCE.
  2. The all-deal estimate, interval and per-copy differences are always reported, with exposed games per copy.
  3. **HURTS** = upper end below 0, whatever the exposure (rerolls spend money even without a swap).
  4. **HELPS** = lower end above 0 **and** the exposure gate: every copy has at least `ceil(min_A_count x N / 2500)`
     exposed games (half the lowest copy's Stage A exposed share, in integers; min_A_count = the lowest copy's Stage A
     exposed games), frozen in the sizing record. A positive interval without that exposure is INSUFFICIENT EXPOSURE: no
     promotion, diagnosis to the council.
  5. Otherwise NO MEASURED READING (NMR).
  HURTS means measured harm in blinds beaten. HELPS promotes RR78 on the blinds criterion for these fixed copies; it
  does not by itself establish more wins.
- **Secondaries (declared now, all descriptive):** paired win-rate difference with its 95% interval, wins gained and
  lost per copy; Ante 7 and Ante 8 loss shares among games that reach them; Ante 8 boss beaten rate by boss; swaps by
  ante and by k; rerolls, spend and stop reasons by ante; money at 7-8 shop entry; retention of 7-8 rule buys; R
  failure fraction by arm; seconds per game.
- **Routes (fixed before data):** HELPS: RR78 replaces RR in the reference shop rule; LH2RR78AOa4 is the next baseline.
  HURTS, or NMR with the upper end below +0.05 (the interval falls below the sizing target): RR at its current floor
  adds less than the target at Antes 7-8; the next
  lever goes to the council (section 9). NMR otherwise: recorded, not rerun without a new reason. INVALID EVIDENCE or
  INSUFFICIENT EXPOSURE: no route; diagnosis to the council.
- **Cost (Mac, W=12):** per deal 3 control games x about 103 worker-s + about 0.92 treatment games x about 142 + skip
  checks (about 0.085 x 110; 106 of 3,750 shop25 pairs qualify), x 1.10 / 12: about 42 s of wall time per deal.
  N = 1,100: about 13 h; N = 2,000: about 23 h. With the fallback: about 1.5x. Repriced from the smoke's measured
  worker time in the sizing record.
- **Deadline (Opus r1 SF3):** if Stage B has not finished 7 days after its first launch, the thread reports to the
  owner and the council with completion counts only; no partial P is read to decide.

## 6. Machines and chunks
- **The Mac runs Round 27.** Linux belongs to shop26 (the owner's brief for this round). Every Mac launch follows the
  MacBook power rule: `pmset -g batt` before each launch and at each chunk start; on battery, ask the owner and start a
  5-minute timer. **Deviation from the power rule's fallback, stated:** without the owner's yes the work waits for AC
  rather than moving to Linux, because Linux is shop26's. Linux is used only if the shop26 thread releases it in
  writing (logged), and only after a Linux-Mac identity check of the new path: deals 968000-968019, copy s1, both arms
  on each machine, every stream compared (timing removed), with coverage of at least one 7-8 reroll followed by an R
  evaluation and one executed 7-8 swap; if the 20 deals lack coverage, a diagnostic supplement 968020-968059 (copy s1,
  treatment only) run on both machines and compared; still no coverage: Stage B stays on the Mac. If Linux takes a
  chunk, both jobs of that chunk run on Linux (one machine per chunk, as shop25).
- **Chunks:** Stage B in 50-deal chunks from 966000 upward. The fixed chunk schedule `round27/chunks.tsv` (chunk,
  deals, machine, control `--out`, treatment `--out`) is committed before the first launch; each chunk's derived
  treatment-list sha256 is added to its row and committed after its control job and before its treatment job (section
  5, Lists). A dispatcher under `caffeinate -i` runs chunks in order, writes DONE / FAILED per job and stops on a
  failure; a failed job is rerun whole into a new `--out` with a manifest row first.
- **Power gate inside the dispatcher (Opus r1 SF4):** before each job (control and treatment) the dispatcher runs `pmset
  -g batt` and writes the line into the job's launch record; it starts a job only on `AC Power`. On battery it writes a
  `WAIT_AC` marker and polls every 5 minutes; the thread's until-loop wakes on that marker and asks the owner (with the
  5-minute timer). A running job that loses AC is paused (`kill -STOP` of its process group) at the next poll and
  resumed (`kill -CONT`) on AC or on the owner's yes; a job killed by a sleep or reboot resumes from its `--out`
  checkpoints with the same build head (strict manifest).
- **Wake:** the protocol heartbeat (scheduled-task:aae96510, 2 h, bound to this thread) plus a background until-loop on
  the markers. Each finished chunk: finalize, rsync from an explicit list to Linux `jobs/round27/from_mac/`, `sha256sum
  -c`, spot check. The checker runs on Linux (at most 2 cores, `nice`), reading all chunk folders.

## 7. Where the code lands (shop26 safety)
- RR78's play-path edits (`replacement_rule.py`, `rust_scripted_shop.py`, `rust_shop_panel.py`) change
  `shop26_stage_b.code_pins()`. shop26's running units execute code from the worktree `shop26-run`, which merges
  `origin/jackdaw-rust-upgrade`, and a shop26 cell launched from a head carrying the edits fails `--expect` (fail
  closed; code facts item 1).
- So the **build lives on branch `round27`, pushed**; Round 27 job copies are made from its head. All Round 27 files
  under `scripts/` and `tests/` (including `round27_check.py` and `tests/test_round27.py`, which import the new code)
  stay on `round27` (Opus r1 SF5). Only notes, plans, logs and data go to `jackdaw-rust-upgrade`. `round27` merges
  `jackdaw-rust-upgrade` in, never the other way, until shop26 confirms in the log that its pinned launches are finished
  or agrees to the merge in writing. The shop26 run thread was told on 20 Nov (about 07:40 SGT).
- No new module on the play path (`test_shop26.py::test_code_files_cover_a_played_game`); RR78 lives inside the three
  existing files.

## 8. Build and tests (minimum list, `notes/minimum_tests.md`; once, at the final code)
- **Code** (no `native/`, no observation change: no clean-clone regression):
  - `replacement_rule.py`: `ANTES_78 = (4, 5, 6, 7, 8)`; `in_scope(phase, d, antes=ANTES)` (default keeps every caller);
    `rr78_config()` (section 3 item 4). `config()`, `rr_config()`, `CONFIG`, `RR_CONFIG`, the estimator untouched.
  - `rust_scripted_shop.py`: arm `LH2RR78AOa4` = LH2RRAOa4's entry with a distinct flag `rr78` (the `rr` flag stays on
    its two shop25 arms, `test_shop25.py:137`); the controller reads the arm's antes; the RR hook calls `in_scope` with
    them; the Round 27 guard per the permission table below, checked at the CLI pre-check and at every worker's game
    start.
  - `rust_shop_panel.py`: identity block `rr78`; the `run_job` guard; streams (`rr_log`, `rr_track`) for `rr78`; a
    per-copy deal-list option for LH arms that does not switch on the shop26 path (shop26 runs unchanged: same flags,
    same checks); a strict manifest for every Round 27 out (head strict on restart; scorer overrides refused); an
    agent with an empty list is skipped, not refused, on this option only.
- **Permission table (Sol r1 B3; frozen):**

  | Deals | Arms | Launch flag | Notes |
  |---|---|---|---|
  | 964000-965249 | shop25's arms | `--shop25-production B` | unchanged |
  | 964000-965249 | LH2RRAOa4, LH2RR78AOa4 | `--round27-production A` + the committed Stage A list (its sha256 must equal the logged one) | passes `check_shop25_deal` only through this explicit permission; `--shop25-production` alone never admits LH2RR78AOa4 |
  | 966000-967999 | LH2RRAOa4, LH2RR78AOa4 only | `--round27-production B` | every other arm refused; these two refused there without the flag |
  | 968000-968059 | LH2RRAOa4, LH2RR78AOa4 | `--round27-production I` | identity check, only if Linux is released |
  | 963000-963059, the panel 100000-100299, every other unreserved deal | any arm, incl. both | none | spent smoke and test deals; LH2RRAOa4's ordinary use unchanged |
  | 963100-963249 | as shop25 | `--shop25-production A` | unchanged |
  - `scripts/round27_check.py` (new, not on the play path): Stage A and B lists, gates, measures, stop rules, sizing,
    chunk manifest, multi-out combine with a recorded control, zero fill, verdict, identity compare. Built from
    `shop25_check.py` (touch points in code facts Q5).
- **Tests** (on the Mac, at the final code): `tests/test_round27.py`:
  1. Identity: R and RR digests unchanged (1a1ade4a, c0a5989a); treatment identity = control's + `rr78`; `rr78.antes`
     = [4..8].
  2. Equal through Ante 6: on a spent deal that reaches Ante 7 for copy s1 (963000), the treatment's Ante 4-6 `rr_log`
     rows and events up to its first 7-8 step equal the control's.
  3. Scope: a 7-8 firing occurs in the treatment and never in the control on that deal; a 7-8 firing with no step
     leaves the game unchanged (whole-game equality on a deal where the treatment takes no 7-8 step, if one exists in
     the spent list; else a fixture).
  4. Guards: every row of the permission table, accepted and refused, at the CLI and in a worker; the LH deal-list
     option refuses shop26 arms and shop26 lists keep their path; a restart under a different git head is refused;
     scorer override variables refused.
  5. Checker fixtures: divergence key (first rule-labelled ante >= 7 event, k = 0 swap sale included); eligibility by
     the trigger with a late shop at a different exit ordinal than 18; zero fill; an eligible pair missing from the
     dispatcher's list, an extra pair, a skip-check mismatch, a prefix mismatch, an Ante 4-6 row mismatch and a
     missing 7-8 exit row each fail; a falling ante fails; an empty copy list gives an expected empty set; an identity
     differing only in `model` / `thresholds` / `engine_by_chunk` passes the gameplay comparison, a differing wheel for
     the platform fails.
  Plus the existing `test_shop25.py`, `test_shop25_check.py`, `test_shop21.py` and
  `test_shop26.py::test_code_files_cover_a_played_game`, once.
- **Smoke (Mac):** both arms, copy s1, spent deals 963000, 963003, 963005, 963006, 963010, 963014, 963015, 963018,
  963019 (they reach Ante 7 under LH2RRAOa4), through the production script, with timing. The control runs as the range
  963000-963019 (copy s1; the nine deals are exactly its eligible pairs, Sol r2) and the treatment through the new
  per-copy list option from a list `round27_check.py` derives from the smoke control
  (the Stage B route end to end: save, finalize, read-back by the checker, list rebuild and exact match). The control
  must equal shop25's archived smoke and identity records of those games, whose files are listed with their sha256 in
  `round27/smoke/archive_inputs.sha256` before the smoke (Opus r2 SF4). **Coverage required:** at least one 7-8 reroll followed by an R evaluation
  and at least one executed 7-8 swap; if missing, a diagnostic supplement on 963020-963059 copy s2-s3 (treatment and
  control) before Stage A. Expensive runs are gated on the smoke, the minimum tests and Stage A's gates; code is not sent
  to another council round unless a gate fails.

## 9. Deals, disk, risks
- **Deals:** tests and smoke on spent 963000-963059; Stage A on spent 964000-965249 (recorded pairs and the two check
  samples); Stage B 966000-967999 (first N); Linux identity (only if Linux is released) 968000-968059. 965250-965999,
  968060-969999 stay unseen by convention (no guard reserves them). Checked against the campaign log, plans, guards and tests on every branch (data facts Q6).
- **Disk (expected):** Mac job copies are APFS clones (shared blocks; about 3.9 GB in `du`); models 3 x 7 MB per copy.
  Outputs compressed: Stage A about 15 MB, Stage B up to about 45 MB (8,000 games), smoke and checks under 10 MB, the
  panel row about 10 MB. Linux: `jobs/round27/from_mac` copies of the outputs only. Close-out per protocol step 7.
- **Risks:**
  - Exposure too low (falling hit rate per look, `cash_joker` at 25-34% of exits): S1 and S5.
  - Spending at Ante 7 lowers money at Ante 8 and the agent's own Ante 8 buys: Stage A prints money and agent buys at
    7-8 entry per arm; S4 catches clear harm.
  - Winner's curse from scoring more offers: realized vs predicted r for 7-8 swaps beside Antes 4-6, as shop25.
  - The Ante 8 Boss is a showdown boss R cannot see; Acorn flips and shuffles jokers in the boss round. Descriptive
    readout by boss.
  - The recorded control was played at d02654fca; 16 commits since change no LH2RRAOa4 game (inferred from the diffs;
    identities equal, measured). Stage A's prefix gate on all 1,148 pairs and the 48-pair rerun prove it or fail closed.
  - Mac availability: chunks keep partial work; the work waits for AC (section 6).
- **Named follow-ups (not in this round):** B1, rerolls below the interest cap at Ante 6 or a $0 floor in the last shop
  before the Ante 8 Boss (needs a saved-shop replay first, entry 64); "RR as a teacher" after shop26's Stage C.

## 10. Optional: the reference on the panel
A descriptive 300-seed panel row for LH2RRAOa4 (900 games, deals 100000-100299) started 20 Nov 07:28 SGT on the Mac in
the owner's AC window (log row `launch`), so the headline panel win rate sits on the current reference. It is not part
of the verdict. If RR78 HELPS, the same row for LH2RR78AOa4 follows.
The panel row runs at head 91cf3f0a (before the build, no Round 27 code) and is outside the code-binding rule of
section 4; its head is in its log row.

## 11. Council r1 (20 Nov 2026)
Sol r1 DISAGREE (`advisor/round27_plan_sol_r1.md`), 3 blocking, all taken: B1 eligibility by the rule's trigger (an
agent shop exit at ante 7-8), validated control before list derivation, independent rebuild at readout, divergence cut at
the first late rule event, a fixture with a late shop at another exit ordinal (sections 3, 5, 8); B2 gameplay identity
without export-only keys, exact wheel per chunk and job, archive inputs pinned by sha256, every out bound to the frozen
build head strictly on restart, scorer overrides refused (section 4 gate 2); B3 the frozen permission table and a smoke
through the sparse-list route and read-back (section 8). Should-fix taken: S2 and S3 counters spelled out, every stop
reported; ddof 1, nominal power wording, achieved half-width printed, integer exposure floor; HURTS / HELPS / narrow
NMR wording; skip-check cost 0.085 per deal; empty lists; chunk schedule first, list hash before the treatment job;
AC loss during a job; Linux identity supplement on both machines.
Opus r1 DISAGREE (`advisor/round27_plan_opus_r1.md`), 1 blocking, taken: B1 the checker rebuilds the expected treatment
set from the controls and requires an exact match, with a missing-pair fixture (sections 4-5, 8). Should-fix taken:
SF1 code binding (with Sol B2); SF2 both (a) S1 raised to 4% pooled / 40 per copy and (b) S6 futility (upper end below
+0.025); SF3 no interim looks, 7-day deadline; SF4 power gate inside the dispatcher with `WAIT_AC`; SF5 checker and
tests stay on `round27`; SF6 cost, wording, no overlap with the panel row, one machine per chunk, empty lists.
Both seats approved the zero-fill design, Stage A on spent deals, waiting for AC instead of Linux (a stated deviation
from the power rule's fallback, to be logged at freeze and told to the owner) and the code-landing rule.

Council r2 (20 Nov 2026): Sol r2 AGREE (`advisor/round27_plan_sol_r2.md`) and Opus r2 AGREE
(`advisor/round27_plan_opus_r2.md`): all round-1 blocking items resolved, no new blocking items. **Council PASSES.**
Should-fix applied at freeze as text: Opus SF1 (an ineligible pair with blinds >= 18 is replayed and must equal its
control), SF2 (list commits in the Linux notes checkout, never in a job copy), SF3 (manifest for range runs), SF4 (smoke
archive inputs pinned), SF5 (gate 4 strips shop25's timing keys), SF6 (ddof 1 for s_A, smoke control range, unseen by
convention); Sol r2 (runner summary prints counts and timing only on Round 27 routes; smoke control 963000-963019;
parsed list compared with the rebuilt set; late exits reconciled with the AO firing log; dirty gameplay files refused
on every route). FROZEN 20 Nov 2026 (sha256 in the campaign log row `freeze`).
