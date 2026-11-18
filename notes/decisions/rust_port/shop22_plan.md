# shop22 plan: a boss-aware replacement scorer (fixed shop13c finals, obs v2, no training) — FROZEN 18 Nov 2026

Round 23 (`notes/decisions/owner_questions.md`, Round 23). Source: Sol's next-pass view after shop21
(`rust_port/advisor/shop21_eval_sol_r1.md:118-120`). Facts: `rust_port/shop22/facts/facts.md` (F1-F5). Baseline:
shop21's frozen rule R and arm LH2RAOa4 (`rust_port/shop21_plan.md`, sha256 da8d17bd, frozen at 992cc428).
Everything this plan does not change is as frozen in shop21 sections 3-7 and is cited, not repeated. Draft by the
owning Linux thread, 18 Nov 2026; Sol plan r1 DISAGREE, r2 DISAGREE, r3 AGREE; owner approval and Round 23 answers
18 Nov about 02:45 SGT; FROZEN (sha256 in the campaign log row `freeze`). Never a reward term: nothing is trained.

## 1. Question and why it matters for the win rate
**Question.** When R scores each board against the boss the player will actually meet in this ante (that boss's
one-hand rules), instead of a neutral Small Blind, do the fixed shop13c finals under LH2RAOa4 beat more blinds?

**Why.** R helps (+0.340 +/- 0.086, shop21), but its score ignores the encounter. In R-arm games, 505 of the 689
Ante 5-6 losses happen at the Boss Blind (F1). A board that looks strong against a neutral blind can be weak against
the coming boss: hearts jokers before The Head, spade-heavy scoring before The Goad, a five-card plan before The
Psychic, base chips halved by The Flint.

**What it can and cannot reach (F1, F3 as corrected in section 12).** `preview_play` plays the hand for real on a
copy, so a boss's first-hand effects reach the score. Thirteen bosses can change a one-hand score: Flint, Psychic
(blind record), Head, Goad, Club, Window, Plant, Pillar (card debuffs; Pillar from cards already played this ante),
Manacle (hand size), Arm (lowers the played hand's level), Hook (discards two held cards first), Ox and Tooth (take
money before scoring, which Bull and Bootstraps read). Several act only with certain jokers or history. They are 867
of 1,614 Ante 5-6 boss encounters in shop21's R arm and 184 of its 505 boss losses (36%). The deadliest bosses per
encounter, Water, Needle and Wall (123 of 189 lost), and House, Fish, Wheel, Mark, Mouth, Eye and Serpent do not
change a round-start one-hand score: for them RB gives R's numbers. Stage A measures how often RB decides
differently; a low count stops the experiment before the long stage (section 4).

**No forecast.** Nothing here predicts an effect size. Stage B is sized for a minimum effect of interest of +0.15
blinds, as in shop21.

Alternative not chosen by this draft (Round 23 Q1): a clear-the-target objective (score each board by whether its
best hands, with the boss's hands, discards and target, reach the target). It would also see Water, Needle and Wall,
but it is a new estimator with its own design measurement and runtime, not a one-line change to R.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4 (full pins in
  `shop20/results/out/pins.txt`), copied into each job and re-pinned at launch.
- **One change:** rule **RB** = R with one difference, the blind each board is scored against (section 3). Margin,
  samples, seeds, classes, reserve, pre-flight, executor, logs: all as R.
- **Stage A arms (AO hand player, cheap):** `RAO` (frozen, shop21) and `RBAO` (RB then AO).
- **Stage B arms:** `LH2RAOa4` (frozen, shop21) and `LH2RBAOa4` (identical plus the change).
- **Order:** this draft -> Sol plan review (council, at most 3 rounds) -> owner approval -> freeze -> build and minimum
  tests -> smoke -> cross-machine identity check -> Stage A -> stop rules -> Stage B sized from Stage A -> verdict.

## 3. Rule RB: R scored against the upcoming boss (to FREEZE)
**Which blind (Round 23 Q3).** At every R firing (same scope, Antes 4-6 exits), both the current board and every
replacement board are scored against **B = `round_resets.blind_choices.Boss` at the exit** (F2: the current ante's
boss; after a Boss exit, the new ante's boss, rolled at cash-out). A later Director's Cut reroll is not foreseen;
`rb_log` records B and the boss actually met.

**How the board changes (and nothing else; section 12, Sol r1 MF1-MF2).** `ShopBoard.board_dict` today sets
`blind = small_blind_dict(...)` with debuffs cleared. RB builds each board (the current board and every post-trade
board, each from its own base) with the actual boss, from public inputs only, and **without stepping SelectBlind** in
production (SelectBlind would run round-start joker effects, a shuffle and draws):
1. **Active or disabled:** the boss is disabled on a board that holds Chicot (the engine disables it at round
   start). A disabled boss gives R's neutral board for that board (no debuffs, no hand-size change, neutral blind).
2. **Blind record:** for an active boss, the record the engine holds for B at the first decision of B's round, every
   field (key B, `boss: True`, `disabled: False`, chips at the ante, `mult`, `dollars`, `prepped`, `triggered`,
   empty Mouth / Eye history, Water's `discards_sub`, Needle's `hands_sub`), built from a frozen per-boss table and
   pinned field by field to the engine (test 2). The board's round counters stay R's neutral ones (full hands and
   discards); the record's `*_sub` fields are not applied to them. `preview_play` then applies Flint, Psychic, Arm,
   Hook, Ox and Tooth itself, on the board's fresh `NOPEEK` RNG (Hook's random discards come from that public seed).
3. **Card debuffs:** each pool card's debuff flag set by B's rule (`from_dict` does not re-apply cleared debuffs, F3):
   Head / Goad / Club / Window by the engine's `is_suit(suit, bypass_debuff=true, flush_calc=false)` semantics (Wild
   is every suit, Stone none, Smeared Joker on that board joins the colours); Plant by `is_face(true)` with
   Pareidolia on that board (Pareidolia makes every card a face, Stone included); Pillar: cards whose public
   `ability.played_this_ante` is true (the player saw them played this ante). No flags for other bosses.
4. **Hand size:** each base's own `game.hand_size` (so a post-trade Stuntman, Juggler or Turtle Bean keeps its own
   size), minus 1 for an active Manacle.
5. **Pool order under an active Pillar (Sol r2 MF1).** R's pool is sorted by `public_view.public_key`, which does not
   hold `played_this_ante`; equal-key cards then keep the live deck order, harmless for R but not for Pillar (Sol's
   fixture on 961020: swapping two equal-key cards with opposite histories in the live deck moved sample 17 from 120
   to 135, reproduced by the coordinator). When B is an active Pillar, RB's pool is R's scrubbed pool re-sorted,
   stably, by (`public_key`, `played_this_ante`), then the sort ids reassigned as R does; the samples are R's index
   draws on that pool. For every other B (and a disabled Pillar), RB's pool is R's pool. The global public key and
   the observation are unchanged. Test 4 holds the duplicate-card / opposite-history regression.
6. Everything else as R: the neutral round counters (full hands and discards), samples (index draws), board RNG, AO
   order, pre-flight, post-trade states, cash term.

**Consequence used as a check.** For the bosses that change no round-start one-hand score (Water, Needle, Wall,
House, Fish, Wheel, Mark, Mouth, Eye, Serpent) and for a disabled boss, RB's per-pair scores equal R's exactly
(test 3). Water, Needle and Wall are asserted on boards with Bull, Bootstraps, Raised Fist and Baron, since the
round counters stay neutral.

**Decision, execution, accounting:** as R (shop21 section 3): r >= 0.15, paired lower bound > 0, a >= 25; highest
mean(new) executed; atomic sell-then-buy; R steps = 2 x swaps.

**Log (`rb_log`, one row per firing, as `rao_log` plus):** B, active / disabled, whether B changed any score, and
**R's shadow decision** at the same state (R's best passing pair or none), scored in the same firing with the same
samples and the same pre-flights. Pairs are identified by (held sort_id, offer sort_id). A firing is **divergent**
when RB's executed outcome differs from R's shadow outcome, typed `rb_only` (RB swaps, R would not), `r_only` (R
would swap, RB does not) or `other_pair`. The first divergent firing of a game is where the two arms can first part.

**Failures (Sol r1 MF4; disjoint, all counted, fail closed).** Per firing that reaches scoring:
- RB: `current_fail` (current board: builder or scoring exception, non-finite value; the firing stops, no swap),
  `preflight_fail` (shared with the shadow: one pre-flight per pair), `scorer_fail` (a replacement board's builder
  or scoring).
- Shadow R: `shadow_current_fail`, `shadow_scorer_fail`, counted apart.
- A firing with any RB or shadow failure is **tainted**: it is never counted as divergent or toward exposure, and
  the checker flags a tainted firing as the first divergence boundary candidate only if the arms then differ (which
  is an evidence failure, below). Never a neutral-R or hand-written fallback.
- **Schedule (Sol r2 SF1).** Each firing that reaches scoring attempts both current boards (RB's and the shadow's).
  If either fails, the firing is tainted and stops: no pre-flight, no swap. Otherwise every eligible pair gets one
  shared pre-flight; after a good pre-flight both scorers attempt the replacement board, each independently (a
  failure in one does not skip the other). A failed shadow result is recorded as failed, never as "none".
- Failure share = (current_fail + shadow_current_fail + preflight_fail + scorer_fail + shadow_scorer_fail) / (the
  sum of the five logged attempt counts: `rb_current_attempts`, `shadow_current_attempts`, `preflight_attempts`,
  `rb_scorer_attempts`, `shadow_scorer_attempts`), every attempt counted whether it succeeds or fails.

**Retention (`rb_track`):** as `rao_track`.

## 4. Stage A: AO diagnostic (no verdict)
- **Block:** fresh deals **961100-961249** (150 deals) x 3 copies x {RAO, RBAO} = **900 games**, greedy, Linux, W=8.
- **Measures:** firings by B group; firings where B changed a score; divergent firings; **games with at least one
  divergent firing** (per copy and pooled); swaps per arm; RB-only swaps and R-only (blocked) swaps, with keys; R/RB
  failures; runtime of RB per game; blinds per arm and RBAO - RAO deal-paired with a 95% interval, descriptive only.
- **Evidence gates first:** as shop21 section 4 (completeness, pins, validity, step accounting), plus (Sol r1 MF3):
  - **Shadow check:** at every firing up to and including the first divergence, RB's shadow-R outcome equals what
    the RAO arm actually did at the same (copy, deal, visit), pair by sort ids.
  - **Prefix identity:** no divergent firing: the RBAO game equals its RAO game end to end (runs row and every blind
    row without the named rule and timing fields, step counts). With one: complete blind rows with `blind_no <=
    blinds_done` at the first divergent firing are equal (inclusive), and the shop-action sequence (`events`) is
    equal **before** that firing's differing swap is executed (exclusive, Sol r2 MF2): `rb_log` records
    `events_before`, the length of the game's event list when the firing starts, and the control's first
    `events_before` events must equal the RB arm's. The swap actions of the divergent firing and everything after
    may differ.
  - A tainted firing at which the two arms' later actions differ is an evidence failure, never a quiet
    non-divergence.
  - Any failure: INVALID EVIDENCE, no Stage B, diagnosis to the owner.
- **Stop rules (on valid evidence; any one stops shop22 before Stage B and goes to the owner):**
  1. *Negligible exposure:* fewer than **45 of 450** RBAO games pooled (10%) with a divergent firing, or any copy
     under **8 of 150** (5%). Equality passes. Why: if only a tenth of games can change, +0.15 on average already needs
     +1.5 blinds in each changed game.
  2. *Scorer failure:* the failure share of section 3 (RB and shadow R together) above 1% (strict); zero attempts:
     not applicable.
  3. *Upgrades undone:* as shop21 rule 3, on `rb_only` and `other_pair` swaps, gated only when at least 30 have a
     completed blind after (a change from shop21's rule, which had no minimum); else descriptive.
  - shop21's Stage A rule 4 (next-blind best hand) is **not** inherited: an exit may buy for a boss two blinds away.
  - Divergence counts by type (`rb_only`, `r_only`, `other_pair`) and by exit position are printed.
- **Cost:** AO games about 5.5-6 worker-s (shop21 Stage A: 900 games in 413 s at W=11); RB scores the same pairs
  with one extra throwaway per firing and the shadow R. Estimate under 15 minutes on Linux W=8; the smoke re-measures.

## 5. Stage B: confirmation under the reference hand player
- **Block:** fresh deals **962000-962999** reserved; the first N are played (N from below).
- **Arms:** LH2RAOa4 vs LH2RBAOa4, all three copies, greedy.
- **Primary P = LH2RBAOa4 - LH2RAOa4**, mean blinds beaten, deal-paired: per deal, the mean over the three copies of
  the arm difference; P is the mean over N deals; 95% half-width 1.96 x sd / sqrt(N).
- **Verdict, in this order:** (1) evidence gates (as Stage A, prefix at the first divergence, loophole review): a
  failure is INVALID EVIDENCE; (2) exposure gate: in every copy at least ceil(0.10 x N) games with a divergent
  firing, else INSUFFICIENT EXPOSURE; (3) HELPS = lower end above 0, HURTS = upper end below 0, else NO MEASURED
  READING; strict. Per-copy differences beside. Scope: test-time change on three fixed copies; deal is the unit; mean
  blinds beaten; wins descriptive.
- **Sizing (fixed before Stage A data):** s_A = sd over the 150 Stage A deals of the deal-mean RBAO - RAO difference;
  s_plan = max(s_A x 1.0533, 0.933) (0.933 = shop21 Stage B's per-deal sd of P, R vs no R under LH; a planning
  proxy, not a power guarantee: the RB - R contrast under LH is unmeasured, and sparse, boss-dependent divergence
  may give a different variance);
  N = ceil(7.85 x s_plan^2 / 0.15^2), rounded up to a multiple of 50, minimum 400. At the floor: 304 -> **N = 400**.
  Above s_plan 1.693 (N > 1,000) the owner decides first. N and the range are written to a logged sizing record
  before any Stage B game; no extension.
- **Cost:** LH arms about 100 worker-s per game on the Mac (shop20/21); Linux per-game time is measured in the smoke.
  N = 400: 2,400 games. All on Linux (section 6, owner 18 Nov): at 100-130 worker-s per game and W=8, about
  8.3-10.8 h; N = 800 about 17-22 h. The smoke's measured time replaces this estimate in the sizing record.
- **Routes (fixed before data):** HELPS: RB replaces R in the reference shop rule (LH2RBAOa4). HURTS or NMR with the
  upper end below +0.15: this RB specification at this margin is bounded on these three finals; other boss-aware
  estimators are not shown exhausted, and moving board work on (for example to a clear-the-target objective) is a
  resource decision. NMR otherwise: recorded, not rerun without a new reason. INVALID EVIDENCE
  or INSUFFICIENT EXPOSURE: no route; diagnosis to the owner.

## 6. Two machines (owner, 18 Nov 2026)
**Owner, 18 Nov 2026, about 02:45 SGT (Round 23 Q6, replaces the split below): everything runs on Linux.** The owner
takes the MacBook away; no job runs on it, even on AC power. Smoke, Stage A and Stage B (all three copies) run on
Linux at W=8 with one `--out` per stage under `jobs/shop22/`; no cross-machine identity check is run. The rest of
this section stays as the frozen procedure for a later amendment that brings the Mac back: such an amendment must run
the identity check below before any Mac game counts, and may move only copies whose Stage B games have not started.

Linux owns the experiment: plan, reviews, decisions, Stage A, recording, write-up. (Superseded above: the Mac runs a
share of Stage B.)
- **Code:** only through GitHub, branch `jackdaw-rust-upgrade`; both job copies at the same committed, pushed head
  (sha in the launch row). No bundles.
- **Setups:** Linux `~/.cache/jdvenvs/py-rust023`; Mac `~/personal_projects/balatro_rl/.venvs/py-rust023`. Both are
  official jackdaw 0.2.3 wheels for their platform (F5). Never copied between machines.
- **Job copies:** Mac `jobs/shop22/run` by the APFS clone recipe (`notes/decisions/disk/move_home.md`). Linux has ext4,
  no clones: `git worktree add --detach jobs/shop22/run <sha>` from the home (shares .git; about 3.7 GB of files),
  Round 23 Q5. Models copied in from the pinned paths (Linux: `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`; Mac: `archive/jru/shop20_work/run/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`), sha256 checked against the pins, never linked.
- **Provenance and pins (Sol r1 MF5):** `engine_provenance()` and `scripts/machine.py` printed on both machines into
  the launch row. Two expected engine identities are frozen: Linux `jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl`
  sha256 07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8, Mac
  `jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl` sha256 cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1,
  both version 0.2.3, `official: True`. Each job's identity must equal its platform's expected one; every other
  identity (model sha256, obs v2 digest, AO / LH / R / RB config) must be equal across machines and to the plan's
  pins. The only allowed difference is the wheel name and hash. Each job keeps its real provenance in the combined
  evidence; nothing is rewritten.
- **Identity check (before Stage B):** deals **961010-961019**, all three copies, both Stage B arms (60 LH games) on
  each machine with its own `--out`. Compared from the raw results (`results.json`, `ckpt/*.jsonl`) in their real
  schema: game rows (with the nested `visits`) and every stream `rust_shop_panel.arm_streams` gives the arm, plus the
  driver streams: `events`, `hand_events`, `blinds`, `hands`, `game_end`, `af_changes`, `af_sales`, `ao_log`,
  `lh_log`, and `rao_log` + `rao_track` (LH2RAOa4) or `rb_log` + `rb_track` (LH2RBAOa4). Pass = equal after removing only keys named
  `seconds`, `rao_seconds`, `rb_seconds`, `valuation_seconds`, `decision_seconds` at any depth; scores, targets,
  choices, state hashes and seeds stay in. Model paths and metadata go to the provenance comparison above. A stream
  missing on either side is a failure, never skipped. Printed: games and firings that exercised RB with a changed
  score, and divergent firings (60 games show compatibility on these deals, not equality on every deal; RB's builder
  paths are covered by test 2's fixtures). Also yields each machine's worker-seconds per game for the split.
  **Fail: stop, diagnose, owner**; no cross-machine panel. (Stage A runs on Linux only.)
- **Split of Stage B, by agent copy (Round 23 Q6):** Mac s1 + s2 at W=12, Linux s3 at W=8, each a resumable job with
  its own `--out` (`jobs/shop22/out_B_mac_s12/`, `jobs/shop22/out_B_linux_s3/`) and `--shop22-production B`. If the
  identity check's timings put the two finishes more than 30% apart, the split is changed by a logged amendment before
  launch (for example s3's deals divided), never after.
- **Mac power rule (owner, 18 Nov 2026; AGENTS.md):** before each Mac launch (identity check, Stage B share),
  `ssh mac 'pmset -g batt'`. On AC power: launch. On battery: ask the owner and start a 5-minute wake timer; yes:
  launch on the Mac; no, or no answer when the timer fires: the Mac's share runs on Linux after the Linux share
  (copies s1-s3 all on Linux; the identity check is then not needed), logged as an amendment.
- **Launch:** Linux: systemd user unit (`systemd-run --user --unit=shop22-B-linux --same-dir ...`). Mac: `nohup perl -e
  'setpgrp(0,0); exec @ARGV' caffeinate -i bash <script> > <log> 2>&1 &` (shop20/21 pattern), started over `ssh mac`;
  the script writes `DONE` (or `FAILED` with the exit code) into its `--out`.
- **Wake signals:** a Monitor until-loop in this thread that ends on the Mac's `DONE` or `FAILED` marker, on three
  failed ssh polls in a row, and on the Linux unit leaving `active` (done or failed); plus the protocol heartbeat (T3 `schedule_task`, about 2 h, bound to this thread) armed before the first long job.
- **Combine:** after the Mac share ends: `scripts/finalize_panel.py OUT` on the Mac, then `rsync` from an explicit file
  list (`results.json.gz`, `ckpt/*.jsonl.gz`, logs) into `jobs/shop22/from_mac/` on Linux, `sha256sum -c` on arrival
  against a list written on the Mac. `shop22_check.py` reads both `--out` folders, checks each (copy, deal, arm) once
  across them, then the verdict. The verdict output names both inputs' sha256, their platform identities and the
  sizing record's sha256. Records written on Linux only.

## 7. Controls and validity
As shop21 section 6, with RB for R and the first divergent firing for the first swap. Pins add the RB config hash
(R's config + the boss-rule table digest). Obelisk tracking line in every readout (standing owner item). Wins
descriptive.

## 8. Build and tests (minimum list)
- **Code** (no `native/`, no observation change, so no clean-clone regression): RB in `scripts/replacement_rule.py`
  as a variant of R (one switch: the blind builder), the shadow-R decision and `rb_log` / `rb_track`; arms `RBAO`,
  `LH2RBAOa4`; a `--shop22-production A|B` guard for 961100-961249 and 962000-962999; `scripts/shop22_check.py`
  (identity, Stage A measures and stop rules, multi-`--out` combine, Stage B verdict).
- **Tests** (once, at the final code, on Linux):
  1. RB with its builder switched off gives games identical to RAO on 3 deals (null control).
  2. Builder vs the engine (Sol r2 MF3: exact where exact, score-equivalent where normalized), every boss that can
     appear in Antes 4-6, on real boss rounds built through SelectBlind in a fixture (several deals; jokers Bull,
     Bootstraps, Raised Fist, Baron, Smeared Joker, Pareidolia, Chicot; Wild and Stone cards; level-2 hands for Arm;
     `played_this_ante` cards for Pillar):
     - *Active boss, exact:* RB's blind record equals the engine's at the first decision, every field; RB's debuff
       flags equal the engine's on every hand and deck card; RB's hand size equals the engine's.
     - *Active boss, score-equivalent:* on the same sampled cards in the same order, the same joker state, the same
       `NOPEEK` RNG, and round counters normalized to R's neutral ones, RB's `preview_play` totals equal those of the
       engine's real record and flags on every subset of the hand.
     - *Disabled boss (Chicot), score-equivalent:* the engine's real disabled round (key B, `disabled: True`) has no
       debuffs and Manacle's size restored; RB's neutral board matches those flags and that size, and its totals equal
       the real disabled round's under the same normalization. RB's neutral record equals R's `small_blind_dict`
       contract (not the engine's disabled record).
  3. For Water, Needle, Wall, House, Fish, Wheel, Mark, Mouth, Eye, Serpent and a Chicot-disabled boss, RB's per-pair
     scores equal R's at the same state.
  4. No peeking: test 2 of shop21 (shuffled live deck, changed private fields) extended to RB's record, flags, sizes,
     scores and choice; plus Sol r2's regression: two equal-public-key cards with opposite `played_this_ante`,
     swapped in the live deck, give the same RB samples (with their histories), scores and choice under an active
     Pillar.
  5. Shadow R equals R: on 3 deals, the shadow outcome at every firing equals RAO's executed outcome at the same
     state up to the first divergence.
  6. Forced failures, one fixture each: RB current board, shadow current board, shared pre-flight, RB replacement,
     shadow replacement. Each is counted once in its own counter and its attempt counter, the firing is tainted and
     never divergent, the schedule of section 3 holds (a current failure stops the firing; a replacement failure in
     one scorer does not skip the other), and a failed shadow is never recorded as "none".
  7. Checker fixture: identity pass (only an allowlisted timing key differs) and fail (a blind row, a state hash, a
     missing stream); platform pins (Linux and Mac identities accepted, any other wheel refused); multi-`--out`
     duplicates and gaps refused; shadow mismatch at the boundary; valid `rb_only`, `r_only` and `other_pair`
     boundaries (events differ only from `events_before` on: pass) and a different earlier shop prefix (fail); an
     arm difference after a tainted firing (fail); the shop21 fixture cases with divergence in place of swaps.
- **Smoke:** RBAO and LH2RBAOa4 on deals **961000-961009**, copy s1, Linux, through the production script, with
  timing.

## 9. Deals
Smoke 961000-961009; identity check 961010-961019; reviewers may use 961020-961029 (games only if needed); Stage A
961100-961249; Stage B 962000-962999 (first N). All from the unseen 961000-969999 range; none in 976000-976099 (the
disk thread's test panel deals are unrecorded).

## 10. Disk (expected)
Linux: the job worktree about 3.7 GB (removed at close-out); models 3 x 7 MB; Stage A output under 10 MB; identity and
smoke under 10 MB; Stage B Linux share about 10 MB compressed, Mac share about 20 MB (shop21 Stage B: 27 MB for 2,700
games). Mac: the clone shares blocks; outputs about 25 MB. Close-out per protocol step 7.

## 11. Risks
- Low exposure is the main risk (F1, F3): the change acts only before thirteen bosses, several of them only with
  certain jokers or history. Stage A's stop rule 1 is the gate.
- Effects that build up during a round (Pillar on cards played in the boss round itself, Mouth and Eye after the
  first hand, Hook on later hands) are not scored: RB scores round-start hands only, as R.
- RB scores against the boss even at exits where the next blind is Small or Big (Q3). This can buy for the boss at a
  cost in Small or Big; Stage A prints RB-only swaps by exit position.
- Cross-platform wheels could differ in floating point; the identity check is the gate.

## 12. Sol plan review r1 (DISAGREE) and the fixes (18 Nov 2026)
Review: `rust_port/advisor/shop22_plan_sol_r1.md`. Coordinator checks: MF1's counterexamples reproduced on deal
961020 (Hook + Raised Fist 191 of 218 subsets differ, Ox + Bootstraps 95, Tooth + Bootstraps 218, Pillar with
`played_this_ante` 218; Water + Raised Fist 0). Applied above:
- **MF1** Thirteen bosses can change a one-hand score, not eight (sections 1, 3, 11; facts F3 correction). RB keeps
  the actual boss preview; Pillar is modelled from public `played_this_ante`. The equality check now covers only the
  ten bosses with no round-start one-hand effect (test 3). Round 23 Q1 and Q3 reworded for the owner.
- **MF2** Production RB never steps SelectBlind: a per-board record built from public inputs, each base's own hand
  size, Chicot disables; test 2 pins record, flags, size and totals to real engine boss rounds (section 3, test 2).
- **MF3** Shadow verified against RAO through the first divergence; pairs by sort ids; divergence types; boundary =
  blind rows with `blind_no <= blinds_done` plus the shop-action prefix (sections 3, 4, test 5).
- **MF4** Disjoint counters for RB and shadow, tainted firings never count toward exposure, one failure-share formula
  (sections 3, 4, test 6).
- **MF5** Two frozen platform engine identities; named timing-key allowlist on the real raw schema; missing streams
  fail (section 6, test 7).
- **SF1** route narrowed to this RB specification (section 5). **SF2** sizing floor labelled a planning proxy
  (section 5). **SF3** shop21 Stage A rule 4 not inherited; rule 3's 30-swap minimum stated as a change; divergence
  by type printed (section 4). **SF4** identity coverage printed, Monitor ends on FAILED / unit failure / broken ssh,
  verdict bound to both input hashes and the sizing record (section 6).

### 12b. Sol plan review r2 (DISAGREE) and the fixes (18 Nov 2026)
Review: `rust_port/advisor/shop22_plan_sol_r2.md` (r1 MF4, MF5, SF1-SF4 CLOSED; MF1-MF3 partly closed). Coordinator
reproduced the Pillar counterexample with Sol's script on 961020 (sample 17: 120 vs 135; means 143.40625 vs 143.875).
- **MF1** Under an active Pillar, RB's pool is re-sorted by (public key, `played_this_ante`); other bosses keep R's
  pool; test 4 holds the regression (section 3 item 5, test 4).
- **MF2** Event prefix exclusive of the divergent firing's swap, joined by `events_before` in `rb_log`; blind rows
  and the shadow check stay inclusive; boundary fixtures for all three divergence types and a different earlier
  prefix (section 4, test 7).
- **MF3** Test 2 split into exact record / flags / size for active bosses, score-equivalence under R's normalized
  counters and the same RNG, cards and jokers, and a disabled-boss contract against the real disabled round plus R's
  neutral record (section 3 item 2, test 2).
- **SF1** Scoring schedule and five logged attempt counters; fixtures for each failure kind (section 3, test 6).
  **SF2** Stream set enumerated, `game_end` included (section 6). **SF3** Owner Q1 wording: the boss's first-play
  rules with R's neutral resources and joker state, not a full boss-round simulation (owner_questions.md).
