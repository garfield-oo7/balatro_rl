# Round 31 plan: LD (the last-hand dig), facts stage, pilot and go rule (v3, FROZEN 23 Nov 2026)

Written 23 Nov 2026 by the Round 31 thread from the lever decision (`round31/lever_decision.md`, the council outcome
after three rounds) and two facts notes gathered for this plan (`round31/facts/plan_facts_code.md`,
`round31/facts/plan_facts_ops.md`; exposure recount `round31/facts/exposure.py` and `exposure.out`). This plan is
frozen (sha256 and a campaign-log row) after its Sol + Opus plan council and before any Round 31 game is played. Every
later change is a dated amendment row, written before it takes effect. v2 applies plan council r1 and v3 plan council r2 (section 10).

## 0. Summary

**LD** is a scripted test-time rule. At a last-hand decision where the scripted hand player (LH v2, or LHF's plain
path) would play a hand that its own search says cannot clear the blind, LD discards instead, when a discard is legal
and the play provably loses. The arm is **LHF2RR78LDAOa4** against the baseline **LHF2RR78AOa4** (the three shop13c
finals, obs v2, greedy). Everything else is unchanged: AO v1, LHF, RR78, the three model weights. LD is never a
reward term.

Stages, in order. Each starts only when the one before it passes.
1. **Build** (section 7) and its code review.
2. **Stage F, facts** (section 3). Code reads, fixture tests, engine probes, and one instrumented control run (the
   shadow run) that never executes an LD action.
3. **Stage P, the pilot** (section 4). LD replays of the spent trigger games on 980000-980999, on the Mac, capped at
   8 active hours.
4. **The go rule** (section 5). A fresh test runs only if the pilot passes both gates; it gets its own plan, council
   and freeze.

**Expected outcome, said up front.** Both council seats' central forecast is about 2.6 extra wins in 3,000 games
(+0.09 points), below the pilot's 9-net-win gate. The likely result is "adopt nothing", and the next facts pass is
then the shop-records capture. The pilot measures the Ante 8 Boss save rate (central forecast 1.2%; Sol's earlier
alternative 3-8%), which, with saves at earlier blinds, decides the win gate.

## 1. Definitions

- **World.** The Round 29 Stage B LHF2RR78AOa4 world on 980000-980999: the played LHF game where Round 29 played one,
  else the LH2RR78AOa4 control fill (`data/round29_lhf_980000/README.md`; pairs sha256 3dd18b89...). 3,000 games, 105
  wins. Loaded by `round30_check.world()`, which refuses on a pin mismatch.
- **Candidate row.** An archived `lh_log` row with `hands_left == 1`, `discards_left > 0`, `lh_type == 0` (play) and
  `best_value == 0` (every searched option valued 0). **Plain** means `path != "hidden"`, `n_face_down == 0` and
  `m_size` 0 or absent (`lhf_rule.py:781`).
- **Trigger games.** The 1,245 world games with a plain candidate row (399 / 427 / 419 by copy, 729 deals; 152 at the
  Ante 8 Boss on 107 deals). In every one, the first plain candidate row with no Mr. Bones on the board is the game's
  terminal decision (`exposure.out`; the five non-terminal rows all have Mr. Bones).
- **Screened-out games.** The other 1,755 world games: 138 with only hidden candidate rows and 1,617 with none.
- **Trigger state (live).** All of: the decision is routed to LH v2 or the LHF plain path and returns a PlayHand
  index `out` with no step-aside (`last_reason == ""`; `last_f` absent or `path == "plain"`); `hands_left == 1`;
  `offered_disc` non-empty (mask-legal discards that hold Bell's forced card, `lookahead_hand_rule.py:376-379`; not
  `discards_left`); `last_options` non-empty with maximum value 0; no `j_mr_bones` on the board, debuffed or not; the
  blind is not The Hook (`bl_hook`, disabled or not); and the bound U of section 2 is below `need`.

## 2. LD, exactly

**The bound U.** Let `c = table[out].card_target`, the play the control would execute.
1. If the board is static deterministic (`rust_score.is_static_deterministic`: no joker in `CHANCE_JOKERS`, no Lucky
   or Glass card in the hand), U is the ordinary preview total of `c`, the `best_score` LH just computed.
2. Otherwise U is the total of `c` on the high board (`_apply_high`: every chance roll succeeds, Misprint at its
   maximum), dict route only, built inside LD's own independent RNG context. LD reads `Scorer`'s private
   `_high_pair` and `_play`; `rust_score.py` stays unedited. It never calls `bounds()`, which builds the low board
   first and can raise `BoundsRouteError`.
3. The Hook is excluded by blind key (section 1). No bound is attempted there: its forced discards fire discard
   effects (Castle, Hit the Road, Yorick, Mail-In Rebate, Trading Card with Canio), set Matador's trigger, and raise
   Raised Fist or Blackboard (`plan_facts_code.md` Q3(b)). That removes 12 of the 1,245 triggers, none at the Ante 8
   Boss.
4. Money earned inside the hand counts for Bull and Bootstraps in the same hand (`jd/joker/batch_b.rs:72-75`). The high
   board makes Lucky money, Business Card and Reserved Parking always pay, so rule 2 covers it. The Tooth and The Ox
   are run by the preview's own engine step.
5. Stage F (F3) must establish that U bounds the live total. A class of board where it fails is excluded by the
   consequence written in F3.

**The action.** In a trigger state LD takes one legal discard and never plays.
1. **Candidates.** C1 = the discards `hand \ K` for each keep set K in `keep_sets_v2(view hand, c)`, kept only if the
   target is in `offered_disc`. Under a forced card f (Cerulean Bell), a keep set K that holds f becomes K \ {f} (f is
   discarded too) when the discard then has at most 5 cards (Opus r1 should-fix 11). At most 17. If C1 is empty, C2 = `{hand \ c}` (under a forced card f, `(hand \ c) ∪ {f}` when that has at most 5 cards; Opus r2
   should-fix 3) if that target is in `offered_disc`. If
   both are empty, LD takes the first entry of `offered_disc` with the most cards, in stable table order, with no
   ranking.
2. **Ranking (Sol r1 item 4).** Build the ranker's draw pool from the sorted multiset of `public_view.public_key`
   values for the remaining pile. Reconstruct pool cards from the keys with synthetic IDs, using the existing LHF
   stand-ins or the same public projection. Raw unseen card order, IDs and unrepresented card fields cannot reach the
   ranker or its scoring board. Visit ranked candidates in lexicographic order of their sorted slot tuples. In each of D
   draws sample `min(len(discard), len(pool))` keys by position without replacement, keeping the sampled order. Score
   the retained cards in visible slot order followed by their replacements, using the honest preview, over
   `pv.structural_combos_v2(new hand)`, the play set LH v2's own search uses (Opus r1 should-fix 10; every 1-5 card
   play would cost about 59,000 previews per trigger), or best score zero for an empty hand. Keep the card multiset across the scoring board's areas.
   The ranker models hand replacement only and keeps the other state at the decision snapshot. A draw's value is
   `min(1, best / need)`; a candidate's score is the mean over its D draws. (The engine can draw a different count
   under The Serpent; that is part of the outcome the pilot measures.)
3. **Ties** go to fewer cards discarded, then to the lexicographically smaller sorted slot tuple.
4. **Work limit by count, never seconds:** D = 16 draws; at most 17 ranked candidates; so at most 272 best-play
   evaluations per trigger. F5 may lower D to 8 by its pre-registered rule.
5. **Seeds.** LD's draws use `np.random.default_rng([909540, k])` and its previews run in
   `rs.rng_context("independent", seed_base(909540, k))`, opened after LH's context has closed. 909540 = LH_SEED + 31.
   `seed_base(x, k) = x * 10**12 + k * 10**7`, so the span is disjoint from LH v2's (909509) and LHF hidden's (909538).
   No global, live or env generator is touched.
6. **Then.** The discard executes; the next decision goes to LH as usual (k advances there). LD acts again only if that
   decision is again a trigger state.
7. **Logging.** The baseline decision row in `lh_log` is written exactly as the control writes it: LD's `note` passes
   the saved baseline index `out` (not LD's action) to `super().note`, so `lh_type`, `lh_targets` and `changed` stay
   the control's. Each LD decision also writes an `ld_log` row with LD's executed action: the LH row's pre-action fields, U and its route (preview or
   high), the candidate set and scores, the chosen target, the fallback level used (C1, C2, first-largest), the
   count of evaluations, and seconds (timing only). A candidate state that LD declines (bound at or above `need`,
   Mr. Bones, The Hook, empty `offered_disc`) writes a `declined` row with its reason.

**Module and arm.** A new module `scripts/ld_rule.py` with `class LDHand(lhf_rule.LHFHand)`. `choose` calls
`super().choose` exactly once per decision, so `k` advances once, and returns its `out` unchanged unless the trigger
state holds. LD never overwrites the fields LH's row is built from (`last_options`, `last_best`, `last_f`,
`last_reason`, `seeds_used`, `n_face_down`, `k`). The pinned files (`lookahead_hand_rule.py`, `lhf_rule.py`,
`rust_score.py`, `public_view.py` and the other `V2_SOURCES`, `native/`) stay unedited; `tests/test_round30.py`'s D1
pin keeps passing. A **shadow** arm LHF2RR78LDsAOa4 runs the same code, logs everything LD would do, and always returns
`out` (the control's action).

## 3. Stage F: facts

"No games" here means no LD action is executed in any game. Code reads, fixture tests, engine probes on fixture
states, and the shadow run (control actions only) are allowed. Every item has a pass rule and a consequence. Stage F
reports in `round31/facts/stageF.md` with each item's evidence.

**Order.** Before any LD action, complete F7, F1-F4 and the F6 control-only acceptance, then F5 at the final
exclusions. Record the evidence in Stage F. Run F8 only after those checks pass. F8 is the sole Stage F job that can
execute LD. Close Stage F and obtain the plan's Stage F review (a fresh Sol review, protocol step 6) before Stage P.
An F3 exclusion or an F5 change of D is an amendment row written before F8. Stage P runs at the exact head and
configuration of the smoke; any code or configuration change after the smoke repeats F8 (Opus r1 should-fix 4).

**F1. The LHF plain path means the same as LH v2 by "every option valued 0".** Code read (`lhf_rule.py:689-717`,
`:511-555`) and a fixture test on LHF plain states with an all-zero search.
- Pass: the plain path's all-zero state is `max(v) == 0` over `LookaheadV2._L.options`, as in LH v2.
- Fail: LD acts on LH v2 decisions only. This removes 7 of the 1,245 triggers.

**F2. The screen (Sol r1 item 1).** Each routed call whose baseline result is a PlayHand or Discard index writes
exactly one baseline decision row at its pre-action step. A baseline step-aside is ineligible for LD whether it writes a
row or returns without one. Log the saved baseline index `out` in the baseline row, and log the actual LD action
separately. LD can replace a baseline PlayHand only if that row has positive `discards_left`, one hand left, an exact
all-zero search and the plain-path markers, and the legal-discard and bound guards pass. Check that the logged zero
includes every exact search zero on both paths. Code-read the routing and record fixture assertions for both
responding paths, both step-aside paths, and a changed LD action. Validate the required archive row fields before
applying the screen. Stop if any check fails.

For each control fill, require pinned Round 29 provenance and verify that the archived game encounters no LHF F blind
by `round29_check.eligible`. With the same initial state, models, policy settings and action table, the full LHF
control and LH fill then take the same actions by induction: LHF delegates outside F and neither reaches a first F
decision. LD's first divergence would likewise require an earlier baseline decision row satisfying the archive
predicate. The absence of that row permits a zero pair. F6 and the pilot screen checks validate this argument on the
played and fill references.

**F3. The bound (Sol r1 item 3).**
- (a-b) **Source classes and monotonicity.** F3(a-b) passes for a supported class when source inspection establishes
  that the honest route preserves its relevant scoring inputs and that the high edits bound all effects on the same
  hand's total, including interactions, and the named forced-roll fixtures find no counterexample. The named classes:
  Misprint, Bloodstone, Space Joker (level-up in the same hand), Lucky card mult and money, Lucky Cat, Business Card,
  Reserved Parking, Bull and Bootstraps with each money roll, Oops! All 6s, 8 Ball, Glass in hand, Acrobat, Dusk, The
  Tooth, The Ox, Matador outside The Hook, retriggers (Red seal, Hack, Sock and Buskin, Mime) and Blueprint or
  Brainstorm copies of a chance joker; each fixture runs at least 200 forced roll outcomes. Log the source classes and
  their exact live predicates. Exclude any class whose bound cannot be established, including missing or nonfinite
  scores. For the one-third rule, count the union of terminal candidates excluded by F3(a-b), counting each unobserved
  decision state as possibly excluded unless archive evidence can rule that class out. If that upper count exceeds
  415, stop and amend. Record The Hook separately as a planned exclusion.
- (c) **Shadow acceptance.** In F6, account for every archived roll-board terminal candidate and compute U for every
  supported plain archived candidate that the shadow reaches, including audit comparisons where ranking is skipped for
  Mr. Bones or no offered discard. A candidate at The Hook or on an excluded board has no finite bound claim and must
  return the control action with the exclusion reason. Require a one-to-one match for these candidate rows and the
  recorded control PlayHand at `step + 1` in the same blind. Require U at least that hand's total and equality on
  supported static boards. Report the coverage of all 334 archived roll-joker candidates, including the one at The
  Hook (copy 2, deal 980267), and stop on any uncovered candidate or failed comparison. Stage P's archive checks extend
  coverage to candidates outside the shadow list and stop on an observed violation; the timed smoke uses the same
  coverage rule and live guards.

**F4. Legality, public inputs and isolation.** Build tests that must pass at the run head:
1. every LD action is in the controller mask and holds Bell's forced card;
2. permuting the true remaining pile (all cards with equal public keys, and a full shuffle of the unseen pile), and
   changing nonpublic card fields, leave LD's candidates, scores and choice unchanged; a short pool and an empty pool
   follow the section 2 rule;
3. changing the live RNG streams leaves LD's choice unchanged;
4. the live state hash, the env table generator, global numpy, Python and torch generators and the wrapper counters
   are unchanged around LD's work (`isolation_state`, `rust_scripted_shop.py:1569-1581`);
5. every LD `Scorer` is built inside an independent context (a copy-mode build would roll the live streams,
   `plan_facts_code.md` Q6);
6. `k`, `seeds` and the LH row fields are the same with LD on and off at a non-trigger decision and at a declined
   candidate;
7. LD declines on Mr. Bones, The Hook, empty `offered_disc`, a step-aside, the LHF hidden path, a nonzero search
   value, and U at or above `need`.
- Fail: the build is not done; Stage P cannot start.

**F5. Cost (Sol r1 item 5).** Use the first 100 eligible captured terminal trigger states from F6. Order active Ante 8
Boss states first, then order within each group by SHA256 of `round31-cost:{copy}:{deal}:{step}`. If fewer than 100
are eligible, stop and amend. Use the 99th smallest of the 100 single-thread Mac wall times for the whole LD
computation, pause-corrected by the section 4 timing rule.
- Pass: that value is at most 10 worker-seconds at D = 16.
- Else time the same states at D = 8. If the value is still above 10 s, stop: LD's cost cannot be bounded. Record the
  distribution.

**F6. The shadow run** (instrumented control; it never executes an LD action).
- Games: (i) the 377 trigger games whose trigger blind is The Hook or whose blind entry or end board holds a joker in
  `CHANCE_JOKERS` or a roll joker; (ii) 60 more trigger games, the first by `sha256("round31-shadow:{copy}:{deal}")`
  among the other 868; (iii) 30 screened-out games: the first 10 of the 138 hidden-only games by `sha256("round31-screen-h:{copy}:{deal}")`
  and the first 20 of the 1,617 games with no candidate row by `sha256("round31-screen:{copy}:{deal}")` (the same
  namespaces as Stage P's screen checks, so all 30 are also pilot screen games). About 467 games; the list holds 40 Ante 8 Boss
  games before live exclusions (Sol r1 count). The list is written by a committed script and pinned by sha256 before the run.
- It records, at every candidate state: the mask's `offered_disc`, the board at the decision, the hand with
  enhancements, U and its route, LD's would-be candidates, scores and choice, and LD's seconds. It records the per-step
  `(step, action, state_hash)` trace.
- Pass: every shadow game equals its world record under the Round 31 archive comparator (below) in end-to-end mode
  (`ld_log` and trace fields excepted), and F3(c) holds.
- Fail on identity: stop and diagnose; the Round 31 head does not replay the control.
- Descriptive outputs: candidate states with an empty `offered_disc`; with Mr. Bones; the static/high split; LD's
  fallback levels; Linux and Mac seconds per trigger.
- Machine: the Mac if idle and on AC (pmset first), else Linux. Its hours do not count against the pilot cap.

**F7. Engine provenance and power (Sol r1 item 5).** On the Mac require the full archived Mac engine identity
(official jackdaw 0.2.3 wheel, sha256 `cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1`). On Linux
require the pinned official Linux 0.2.3 wheel from `round29_check.PLATFORM_ENGINES`, record its full SHA256, and use F6
for cross-platform gameplay equality. Require `rust_score.api_available() == False` and the platform pin before that
host plays a game. Before every Mac job, including the shadow, timings, smoke and each cell launch, record
`pmset -g batt` in the launch log and follow the project's power gate.

**F8. Timed smoke and reprice, on the Mac.**
- Smoke (on the Mac at W = 12, `--chunks 12`, as the pilot runs; Opus r1 should-fix 5): 36 trigger games, the first by `sha256("round31-smoke:{copy}:{deal}")` among the 1,245, in the LD arm. Their
  outcomes count toward nothing; Stage P replays them, and each must equal its smoke run (the repeat check).
- Reprice: R = f x r x S / 43,200 + 0.25, in active Mac hours. S is the archived worker-seconds of the 1,245 games
  (155,686 s). r is the smoke's LD-arm active worker-seconds (section 4 timing rule) over the archived seconds of the same 36 games. f = 1.42 (the
  frozen Round 29 elapsed factor; council question Q1). 43,200 is 12 workers x 3,600 s. 0.25 h covers the 60
  screen-check games and their launch overhead. The 36 smoke games are among the 1,245 pilot pairs; the smoke itself is
  charged separately. For all 36 smoke pairs the pilot requires exact repeat of LD rows, chosen and executed actions,
  state hashes and outcomes, timing stripped. The pilot uses the smoke's final D and exclusions.
- **Start Stage P only if R is at most 7.0 hours.** Otherwise stop before the pilot, with outcome "adopt nothing".

## 4. Stage P: the pilot

- **Deals and arm.** The 1,245 trigger games of 980000-980999 (spent), LD arm, plus 60 screen-check games in the LD
  arm: the first 20 of the 138 hidden-only games by `sha256("round31-screen-h:{copy}:{deal}")` and the first 40 of the
  1,617 games with no candidate row by `sha256("round31-screen:{copy}:{deal}")` (Opus r1 should-fix 9). Control = the world
  record. No fresh deal is played.
- **Order.** Cells in the order of the share of games that win after clearing that blind (Opus r2,
  `recon_r2.py`): Ante 8 Boss (152), Ante 8 Big (16), Ante 8 Small (1), Ante 7 Boss (195), Ante 7 Big (150), Ante 7
  Small (8), Ante 6 Boss (340), Ante 6 Big (108), Ante 6 Small (2), Ante 5 Boss (200), Ante 5 Big (19), Ante 5 Small
  (4), Ante 4 Boss (43), Ante 4 Big (7). Hash order within a cell. Dispatch (Sol r2 item 2): the screen checks finish and pass first. Dispatch the
  listed trigger cells in order, with hash order for submissions within a cell. Open the next cell only after every
  pair in the current cell has finished and passed. The four groups (Ante 8, Ante 7, Ante 6, Ante 5 with Ante 4) are
  staging and storage units. Workers can persist across cells. Release a worker for its next game only after its prior
  record passes the checker. A failure closes dispatch for all workers, and the hard deadline closes dispatch and
  terminates in-flight work. Test a failure at a game boundary and an expiry during a game. F8 uses the same
  dispatcher. Before applying the start estimate, validate all 36 smoke records against the archive, using the
  applicable pilot stops other than smoke-to-pilot repeat.
  The list files are committed and pinned before launch.
- **Machine (Sol r2 item 1).** Stage P runs on the Mac at W = 12. Record the Mac claim, machine sizing and power
  check before launch. If the project power gate routes the work to Linux before the first pilot game, require a
  frozen Linux launch amendment before dispatch. Bind the Linux wheel and worker count, the final-head smoke on that
  host, the repeat check, the host's start estimate and hard elapsed cap, and how measured pilot times become Mac
  inputs to gate (a). Keep the 7.0 h start rule and 8.0 h cap in Mac-equivalent units. A Mac pilot already in progress
  stays on that host and pauses when the power gate requires it.
- **Timing (Sol r2 item 1).** Record each power pause as an interval on the same monotonic clock as the measured work.
  Subtract only the overlap with each timed invocation or game from its wall duration. Use those active worker-seconds
  for F5, F8's r, the pilot's elapsed-factor readout, and section 5(a)'s Mac timing inputs. Require complete timing
  records for the gates. (The panel's per-game timer uses `perf_counter()`, which counts time while the process is
  stopped; Round 30 needed the same correction.)
- **Cap and launcher (Sol r1 item 5).** 8.0 active Mac hours from the first pilot game, counted by the launcher
  (pauses excluded). Compare each completed game as its record becomes available. On a validity stop, prevent further
  games from starting. At 8.0 active Mac hours stop dispatch and terminate any in-flight work. Retain complete checked
  records, disregard uncommitted partial records, and count the pilot as incomplete unless every pinned pair finished
  and passed within the cap. Test the dispatch, cutoff and record handling on fixtures before starting. Check each job's AO stream, pins and completeness. Each of the four jobs is a staging job. Treat the jobs as one LD pilot panel for the
  changed-reorder and finalization checks, with a manifest that binds the union of the pinned lists and the cell
  outputs. Do not feed a single job to the panel finalizer as a complete arm (Ante 5 Small and Ante 6 Small have zero
  AO reorder changes in the archived prefixes). **An incomplete pilot supplies diagnostics only; the go rule needs the
  complete pilot.** An incomplete pilot ends with "adopt nothing".
- **Pairing.** Each pilot game pairs with the world record of the same (copy, deal). Screened-out games not played
  count as zero.

**The Round 31 archive comparator (Sol r1 item 2).** Use a Round 31 archive comparator keyed by copy and deal.
Validate full run identities against their own model, engine, observation, AO, RR, LH, LHF, LD configuration and route
pins before comparing gameplay. For a played LHF reference, require all common fields and streams, including LHF rows
and executed-action rows when recorded. For a validated control fill, allow the absent LHF identity block and normalize
the arm label and zero-only LHF summaries. Require the replay to have zero F activity on the compared prefix, or
throughout an end-to-end comparison. Ignore timing and instrumentation fields unavailable in the archive. Retain other
common fields, including RR hashes and both recorded hand-event steps on Round 29 Stage B comparisons. Every end-to-end
and prefix comparison removes the `ld` identity block, the arm label, any `ld_*` row field and the `ld_log` stream from
both sides first, as Round 30 did for its `dc` fields (`round30_check.py:690-711`); a fixture test shows that a
declined-only LD game and its control pass, and that an LD game with one action fails (Opus r1 should-fix 1).

If a replay uses LD, cut the archive prefix at its first executed LD action. Match that cut to exactly one Small, Big or
Boss blind by ante, blind key, and entry/end steps. Compare completed blinds, the current blind's entry and all common
logged fields before the cut, including hand rows through the pre-action step. At the cut, require the archived
terminal candidate and match `step`, `k`, `ante`, `blind_key`, `need`, `hands_left`, `discards_left`, `n_hand`,
`n_face_down`, `seeds`, `best_value`, `best_score`, `net_type`, `net_targets`, `lh_type`, `lh_targets`, `changed`, and
all present LHF row fields. Compare U to the matching executed control hand at `step + 1` for supported candidates
through the cut. Later LD states have no archived control counterpart. Apply the live bound and legality checks to those
states.

Shop and pack records at the cut (Sol r2 item 3). Verify that the archived cut is the terminal losing PlayHand at the end
of its blind. Attach the live pre-action step to each replay shop or pack event and track the boundary for each
completed shop visit. Compare the full ordered archived shop and pack stream to replay rows strictly before the cut,
dropping the replay-only step. Compare the archived visit summaries to the completed replay visits before the cut.
Require exact lengths and contents. Test a successful Small or Big Blind dig that adds a same-ante shop after the cut,
and a missing or extra shop event before the cut. (Round 29 shop and pack records carry an ante and no step; copy 3,
deal 980107 dies at the Ante 6 Small Blind after a cut at step 106 with four Ante 6 shop rows already recorded.)

If a replay executes zero LD actions, including a screen replay, require end-to-end archive equality. A decline before a
later LD action still requires prefix equality through that decline. Report each archived clear after a candidate,
including Mr. Bones cases and hidden candidates. For F6 overlap, compare the live shadow and pilot traces through the
pre-action state at the cut, or end to end if LD never acts. Record all executed actions and state hashes, including
scripted shop actions.

**Validity stops** (any one stops the pilot; outcome "adopt nothing" pending diagnosis):
1. a paired loss in blinds or wins on any played game;
2. a comparator failure: a zero-LD replay (screen check, or a game where every candidate declined) that is not equal end
   to end, or an LD replay whose prefix up to the cut differs;
3. a cut row that does not match the archived terminal candidate on the fields listed above;
4. a first LD action anywhere other than the game's archived terminal candidate row;
5. an LD action without an established bound below the need: in The Hook, with Mr. Bones, with U at or above `need`,
   with U missing, or on a board class F3 excluded;
6. U below the matching executed control total at an archived candidate row (each game's candidate states before its
   cut, or all of them when LD never acts; Opus r2 should-fix 4);
7. a smoke pair that does not repeat exactly (LD rows, chosen and executed actions, state hashes and outcomes, timing
   stripped);
8. an LD action outside the mask, an engine refusal, a crash, a dead end or a step-cap truncation in an LD game;
9. a failed information-leak or isolation assert.

**Readouts.** Control clears after a candidate row (the 5 Mr. Bones rows (2, 980159), (2, 980187), (1, 980783),
(2, 980783), (1, 980980)), with LD's declined row at each (lever item 4; Opus r1 should-fix 8); the hidden-path Mr. Bones clear (1, 980980)
gets an audit-only decline row, with the archived action and outcome checked there and F3's score comparison applied
to supported plain rows only (Sol r2 should-fix). By cell and by copy, with distinct deals: triggers, LD actions taken, discards taken per game, saves
(trigger blinds cleared), blinds gained, wins gained, paired losses, the fallback level used, failures and
truncations, seconds per game and per trigger, and the elapsed factor f measured (active wall over worker-seconds /
12). The Ante 8 Boss save rate as numerator and denominator over the 152 archived candidates, and separately conditional
on an executed LD action; its exact binomial interval is descriptive (the 152 share deals across copies) and a
deal-cluster interval is used for inference. The pilot's deal-level blinds difference (copies
averaged per deal, screened-out zeros included, all 1,000 deals) with its mean and sample sd.

## 5. The go rule (frozen with this plan)

**Go to a fresh-test plan only when all hold:**
- (a) **Affordable blinds power.** With the pilot's deal-level blinds mean Δ and sd s (section 4),
  N = ceil((2.8 s / Δ)^2) deals. The fresh cost is H(N) = 1.10 x (N / 1,000) x (3,000 x c + n x t) x f / 43,200
  active Mac hours, where c = 103.01 s x r_c (the world's mean archived seconds per game, scaled by r_c, the pilot's
  screen-check worker-seconds over the archived seconds of the same games), n = 1,245 LD replays per 1,000 deals (the
  spent block's trigger share, 41.5% of 3,000 games), t = the pilot's mean LD-game active worker-seconds (section 4 timing rule), and f = 1.42 (Q1). The 1.10 covers skip checks, the offer log and
  overhead. (a) passes when H(N) is at most 16 hours at the base values **and** at each single sensitivity: Δ x 0.75
  (fewer saves), s x 1.25 (deal clustering), t x 1.25 (slower replay). Δ at or below 0 fails (a). Gate (a) also
  requires N and the deal count under each power sensitivity to fit the released 3,000-deal range (Sol r1 item 6).
- (b) **Wins.** At least **9 net wins** in the 3,000 pilot pairs (+0.30 points), wins gained in at least 2 copies, no
  copy with net wins below zero.
- Every validity stop clear and the pilot complete.

**Routes.**
- (a) and (b) pass: write the fresh-test plan from lever-decision items 6 and 7 (deal-paired blinds primary, wins a
  declared secondary; deals from 983000 upward inside the released 983000-985999, reserving only the range used and
  lifting `ROUND30_RESERVED` for exactly that range with its own test; a Round 31 LHF admission; the offer log only
  after an on/off spent-deal identity check), with its own council and freeze. A fresh plan retains the deal-paired
  blinds primary and requires a positive lower 95% bound and all validity gates for promotion. Report paired wins
  with an interval and the gains and losses by deal and copy.
- (a) passes and (b) fails: **adopt nothing**. The next facts pass is the shop-records capture.
- (a) fails, or the pilot is incomplete or stopped: **adopt nothing**; Round 31 closes with its facts and pilot
  readouts.
- Offer collection (Sol r1 item 6): if LD stops before or at the pilot, either go gate fails, or the fresh offer log
  fails its on/off spent-deal identity check, route the offer collection to a separate shop-records facts pass. If
  the offer-log check fails, leave it off in both fresh arms and price and freeze that configuration before any fresh
  game.

## 6. Costs, machines, storage

- **Build and Stage F tests:** Linux; an Opus 5.5 high child under pstack poteto-mode, then a fresh Sol code review.
- **Shadow run:** about 467 games. Mac about 2.0 active hours (467 x 125 s x 1.0555 x 1.42 / 43,200), Linux about
  three times the wall time. Not charged to the pilot cap.
- **F5 timing:** under 0.5 Mac hours single-threaded.
- **Smoke:** 36 games, about 0.2 Mac hours.
- **Pilot:** 5.75 h at no dig cost, 6.16 h at +10 s per game (`plan_facts_ops.md` O5), plus saved games that play on.
  Start rule R at most 7.0 h; cap 8.0 h.
- **Mac coordination:** a `mac-claim` row per Mac job; shop26 Stage C is told before each claim. Its blocks do not
  overlap 980000-980999 or 983000-985999.
- **Disk:** recorded outs at about 25 KB per game (Round 29: 104 MB for 4,282 games) give about 45 MB for the shadow
  run, smoke and pilot; the per-step traces add an estimated 30 MB, measured in the smoke. The job copies
  (`jobs/round31/{build,run}` APFS clones on the Mac, a worktree on Linux) are under 1 GB. `--keep-ckpt` does not
  apply (no training). Panels are finalised with `scripts/finalize_panel.py`.

## 7. Build

On branch `round31` (worktree `~/.t3/worktrees/balatro_rl/round31-notes`), by an Opus 5.5 high child under pstack
poteto-mode:
- `scripts/ld_rule.py` (section 2), with `module_sha256()` and `config()`, and the F4 tests, failing first.
- Arms LHF2RR78LDAOa4 and LHF2RR78LDsAOa4 in `rust_scripted_shop.ARMS` (copies of LHF2RR78AOa4 plus `ld=True` or
  `ld="shadow"`; `ao=True` kept); a `ROUND31_ARMS` constant added to `tests/test_ao_rule.py` `PINNED_ROUTES`.
- A Round 31 admission (route P: the pinned shadow, smoke, screen and pilot lists on 980000-980999, these two arms
  only) that bypasses `check_round29_deal` for admitted games in the `:545-546` pattern, with tests that pin it to
  exactly those lists and arms; hand-event steps on for the route. `ROUND30_RESERVED` and `ROUND30_HELD` are not
  touched in this build.
- `ld` identity block in `rust_shop_panel.identity`. Both new arms pinned in `ARM_THRESHOLDS` at the baseline's
  value; the admission fixtures refuse an LD arm outside its named (copy, deal) list, including outside all existing
  reserved ranges (Sol r2 should-fix).
- `scripts/round31_check.py`: the Round 31 archive comparator (section 4), the Stage F shadow checks (F3(c), F6) and
  the Stage P stops and readouts, reusing `round30_check.world` and the comparison helpers of `round29_check`, not
  `prefix_failures` itself (it cuts only at a changed F row in a Boss blind).
- Per-step `(step, action, state_hash)` trace recording for the shadow, smoke and pilot games.
- The pilot launcher: per-game record check, stop on a validity failure, hard deadline at the cap, tested on fixtures.
- The list script `scripts/round31_lists.py` (section 3 F6, F8; section 4) with its output sha256.
- Minimum tests (`notes/minimum_tests.md`) at the final code on the Mac. No `native/` change, so no clean-clone
  regression.

## 8. Disclosure: what has been read before this freeze

All 3,000 world records on 980000-980999 have been read by Rounds 29 and 30 and by both council seats. In particular:
the exposure counts above; the 131 of 334 roll-board triggers whose executed total beat the preview, 0 of 900 on
other boards; the board flags (`exposure.out`); the per-game timings; and the fact that all 1,245 *terminal* candidates lost (some games
also had an earlier candidate in a blind Mr. Bones saved). No LD action has been executed in any game. Stage P measures LD's
outcomes, which nobody has seen.

## 9. Questions settled in council r1

- Q1 (elapsed factor): keep f = 1.42 for both gates (Sol r1 item 5); record the measured pilot factor as a readout.
- Q2 (shadow list): 377 + 60 + 30 games stand (Sol r1 item 3), with full coverage of the 334 roll-board candidates.
- Q3 (fallback): keep C2 and the first-largest mask-legal fallback (Sol r1 item 4).

## 10. Changes in v2 (plan council r1)

Sol r1 (`advisor/round31_plan_sol_r1.md`, DISAGREE, six blocking items) applied with its replacement text:
1. F2 rewritten: coverage of eligible calls, the baseline row logs the control index, control-fill induction.
2. A Round 31 archive comparator with an LD cut and end-to-end mode replaces direct `prefix_failures` reuse; stops
   renumbered; traces for shadow, smoke and pilot.
3. F3 rewritten: supported source classes, the 415 exclusion budget, Hook candidates return the control action,
   coverage of all 334 roll-board candidates; Stage F order.
4. The ranker's public projection, short-pile rule and candidate order.
5. F5 fixture selection and percentile; F7 per-platform wheel pins and pmset before every Mac job; the launcher's stop,
   deadline and finalization rules; f = 1.42 kept.
6. Gate (a) fits the 3,000-deal range; fresh promotion on a positive lower 95% bound; the offer-collection route.
Should-fix applied: shared screen namespace for F6 and the pilot, the 40 Ante 8 Boss games in the shadow list, save-rate
reporting, wording of the forecast and the terminal-candidate claim.

Opus r1 (`advisor/round31_plan_opus_r1.md`, AGREE, no blocking) should-fix items applied: 1 the `ld_*` strip list; 2
per-machine wheel pins (same as Sol item 5); 3 stop 6 scoped to archived candidate rows; 4 the smoke-head rule; 5 the
smoke at W = 12; 6 the power rule at the pilot launch; 7 step-asides write no row (covered by Sol item 1's F2 text); 8
the control-clear readout; 9 a fixed quota of 20 hidden-only and 40 no-candidate screen games (the shadow's 30 are the
first 10 and 20 of the same lists); 10 the ranker scores over `structural_combos_v2`, LH v2's own play set, instead of
every 1-5 card play (this replaces that phrase in Sol's item 4 text, for cost); 11 the Cerulean Bell keep sets; 12 four
grouped pilot jobs instead of 14.

## 11. Changes in v3 (plan council r2)

Sol r2 (`advisor/round31_plan_sol_r2.md`, DISAGREE, three blocking items; accepts the `structural_combos_v2` ranker and
the screen quotas) applied with its replacement text: 1 the machine paragraph (a Linux move needs a frozen launch
amendment; Mac-equivalent units) and pause-corrected active worker-seconds for F5, F8, the f readout and gate (a); 2
ordered cell dispatch with a per-game checker gate, replacing the four sequential jobs (the groups stay as staging and
storage units); 3 the ordered shop and pack comparison at the cut. Should-fix: `ARM_THRESHOLDS` pins and admission
refusals; the audit-only row at the hidden Mr. Bones clear.
Opus r2 (`advisor/round31_plan_opus_r2.md`, AGREE on v2, no blocking) should-fix applied: 1 the "one job per cell"
wording removed (the dispatch is Sol r2 item 2's); 2 a Linux move repeats the smoke on that host (already required by
Sol r2 item 1's launch amendment); 3 under Cerulean Bell, C2 discards the forced card too; 4 stop 6 wording for games
with no cut.
