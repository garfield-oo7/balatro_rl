# Round 31 plan: LD (the last-hand dig), facts stage, pilot and go rule (DRAFT v1)

Written 23 Nov 2026 by the Round 31 thread from the lever decision (`round31/lever_decision.md`, the council outcome
after three rounds) and two facts notes gathered for this plan (`round31/facts/plan_facts_code.md`,
`round31/facts/plan_facts_ops.md`; exposure recount `round31/facts/exposure.py` and `exposure.out`). This plan is
frozen (sha256 and a campaign-log row) after its Sol + Opus plan council and before any Round 31 game is played. Every
later change is a dated amendment row, written before it takes effect.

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
then the shop-records capture. The pilot exists to measure the Ante 8 Boss save rate (central 1.2%, Sol r1's range
3-8%), which decides it.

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
   target is in `offered_disc`. At most 17. If C1 is empty, C2 = `{hand \ c}` if that target is in `offered_disc`. If
   both are empty, LD takes the first entry of `offered_disc` with the most cards, in stable table order, with no
   ranking.
2. **Ranking.** For each candidate, D draws. Each draw takes as many cards as the candidate discards, without
   replacement, from the view's remaining pile (`player_view_v2(d)` deck, the public multiset), using LD's own
   generator. The draw's value is `min(1, best / need)`, where `best` is the highest ordinary preview total over every
   1-5 card play of the new hand. A candidate's score is the mean over its D draws.
3. **Ties** go to fewer cards discarded, then to the lexicographically smaller sorted slot tuple.
4. **Work limit by count, never seconds:** D = 16 draws; at most 17 ranked candidates; so at most 272 best-play
   evaluations per trigger. F5 may lower D to 8 by its pre-registered rule.
5. **Seeds.** LD's draws use `np.random.default_rng([909540, k])` and its previews run in
   `rs.rng_context("independent", seed_base(909540, k))`, opened after LH's context has closed. 909540 = LH_SEED + 31.
   `seed_base(x, k) = x * 10**12 + k * 10**7`, so the span is disjoint from LH v2's (909509) and LHF hidden's (909538).
   No global, live or env generator is touched.
6. **Then.** The discard executes; the next decision goes to LH as usual (k advances there). LD acts again only if that
   decision is again a trigger state.
7. **Logging.** Each LD decision writes an `ld_log` row: the LH row's pre-action fields, U and its route (preview or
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
reports in `round31/facts/stageF.md` with each item's evidence. A fresh Sol review (protocol step 6) reads it before
Stage P starts.

**F1. The LHF plain path means the same as LH v2 by "every option valued 0".** Code read (`lhf_rule.py:689-717`,
`:511-555`) and a fixture test on LHF plain states with an all-zero search.
- Pass: the plain path's all-zero state is `max(v) == 0` over `LookaheadV2._L.options`, as in LH v2.
- Fail: LD acts on LH v2 decisions only. This removes 7 of the 1,245 triggers.

**F2. The screen.** Every decision routed to LH v2 or the LHF plain path writes one `lh_log` row with the candidate
fields, before its action executes; LD acts only inside that routed `choose`.
- Pass: a code read with line citations, and a test that counts routed calls against rows on a fixture game.
- Consequence of a pass: with the prefix identical up to the first LD action (checked in Stage P), a world game with no
  plain candidate row cannot diverge. Its pair counts as zero. The 60 screen-check games in Stage P test this.
- Fail: stop; the pilot design needs an amendment.

**F3. The bound.**
- (a) **Source list.** Fixture tests, one per named source, each over at least 200 forced roll outcomes or
  hook-free draws, checking that U is at least every outcome's total and that U equals the preview on static boards:
  Misprint, Bloodstone, Space Joker (level-up in the same hand), Lucky card mult and money, Lucky Cat, Business Card,
  Reserved Parking, Bull and Bootstraps with each money roll, Oops! All 6s, 8 Ball, Glass in hand, Acrobat, Dusk, The
  Tooth, The Ox, Matador outside The Hook, retriggers (Red seal, Hack, Sock and Buskin, Mime) and Blueprint or
  Brainstorm copies of a chance joker.
  - Pass: no outcome above U on any source.
  - Fail on a source: boards holding it (by joker key or card enhancement) are excluded from LD's trigger. This
    consequence needs no further council. If excluded sources cover more than a third of the 1,245 triggers by the
    archive's board flags, stop and amend.
- (b) **Monotonicity.** On fixtures with Bull or Bootstraps plus Lucky, Business Card or Reserved Parking, and with
  Lucky Cat, every single chance success raises or keeps the total. Pass/fail and consequence as in (a).
- (c) **Shadow acceptance.** In the shadow run (F6), at every candidate state the shadow computes U for `c`, and the
  checker compares it with the archived executed total of that hand (`hands[-1].total` of the blind).
  - Pass: U at least the executed total at every candidate; U equal to it on every static board outside The Hook.
  - Fail: stop. The bound is unsound and LD cannot run without an amendment.

**F4. Legality, public inputs and isolation.** Build tests that must pass at the run head:
1. every LD action is in the controller mask and holds Bell's forced card;
2. permuting the true remaining pile (all cards with equal public keys, and a full shuffle of the unseen pile) leaves
   LD's candidates, scores and choice unchanged;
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

**F5. Cost.** Time LD's work per trigger on the Mac, single-threaded, on 100 fixture trigger states drawn from the
shadow run's captured states (all 26 Ante 8 Boss states in it first).
- Pass: the 99th percentile is at most 10 worker-seconds at D = 16.
- Else D = 8, re-timed. If the 99th percentile is still above 10 s, stop: LD's cost cannot be bounded.

**F6. The shadow run** (instrumented control; it never executes an LD action).
- Games: (i) the 377 trigger games whose trigger blind is The Hook or whose blind entry or end board holds a joker in
  `CHANCE_JOKERS` or a roll joker; (ii) 60 more trigger games, the first by `sha256("round31-shadow:{copy}:{deal}")`
  among the other 868; (iii) 30 screened-out games, the first by `sha256("round31-shadow-s:{copy}:{deal}")`. About 467
  games. The list is written by a committed script and pinned by sha256 before the run.
- It records, at every candidate state: the mask's `offered_disc`, the board at the decision, the hand with
  enhancements, U and its route, LD's would-be candidates, scores and choice, and LD's seconds. It records the per-step
  `(step, action, state_hash)` trace.
- Pass: every shadow game equals its world record end to end (timing stripped; the identity block, arm label and
  `lhf_*` fields normalised as `round30_check.end_to_end_failures` does for fills; `ld_log` excepted), and F3(c)
  holds.
- Fail on identity: stop and diagnose; the Round 31 head does not replay the control.
- Descriptive outputs: candidate states with an empty `offered_disc`; with Mr. Bones; the static/high split; LD's
  fallback levels; Linux and Mac seconds per trigger.
- Machine: the Mac if idle and on AC (pmset first), else Linux. Its hours do not count against the pilot cap.

**F7. Engine provenance.** The Mac runs the official jackdaw 0.2.3 wheel, sha256 `cded1ff5...`, which reports
`rust_score.api_available() == False`. Linux's wheel and sha256 are recorded. A mismatch with the archive's
`identity.engine` stops.

**F8. Timed smoke and reprice, on the Mac.**
- Smoke: 36 trigger games, the first by `sha256("round31-smoke:{copy}:{deal}")` among the 1,245, in the LD arm. Their
  outcomes count toward nothing; Stage P replays them, and each must equal its smoke run (the repeat check).
- Reprice: R = f x r x S / 43,200 + 0.25, in active Mac hours. S is the archived worker-seconds of the 1,245 games
  (155,686 s). r is the smoke's LD-arm worker-seconds over the archived seconds of the same 36 games. f = 1.42 (the
  frozen Round 29 elapsed factor; council question Q1). 43,200 is 12 workers x 3,600 s. 0.25 h covers the 60
  screen-check games and the repeat replays.
- **Start Stage P only if R is at most 7.0 hours.** Otherwise stop before the pilot, with outcome "adopt nothing".

## 4. Stage P: the pilot

- **Deals and arm.** The 1,245 trigger games of 980000-980999 (spent), LD arm, plus 60 screen-check games in the LD
  arm, the first by `sha256("round31-screen:{copy}:{deal}")` among the 1,755 screened-out games. Control = the world
  record. No fresh deal is played.
- **Order.** One job per cell, in the order of the share of games that win after clearing that blind (Opus r2,
  `recon_r2.py`): Ante 8 Boss (152), Ante 8 Big (16), Ante 8 Small (1), Ante 7 Boss (195), Ante 7 Big (150), Ante 7
  Small (8), Ante 6 Boss (340), Ante 6 Big (108), Ante 6 Small (2), Ante 5 Boss (200), Ante 5 Big (19), Ante 5 Small
  (4), Ante 4 Boss (43), Ante 4 Big (7). Hash order within a cell. The screen-check games run first (about 0.15 h).
  The list files are committed and pinned before launch.
- **Machine.** The Mac, W = 12, on AC (pmset check before launch and the power gate during it, as in Round 30's
  `stageA.sh`), a `mac-claim` row first. Linux is the fallback only for checks.
- **Cap.** 8.0 active Mac hours from the first pilot game, counted by the launcher (pauses excluded). At the cap the
  launcher stops between games. **An incomplete pilot supplies diagnostics only; the go rule needs the complete
  pilot.** An incomplete pilot ends with "adopt nothing".
- **Pairing.** Each pilot game pairs with the world record of the same (copy, deal). Screened-out games not played
  count as zero.

**Validity stops** (any one stops the pilot; outcome "adopt nothing" pending diagnosis):
1. a paired loss in blinds or wins on any played game;
2. an identity failure: a screen-check game that differs from its world record end to end; or a pilot replay whose
   prefix up to its first LD action differs from the world record (RR state hashes, LH, AO and RR rows, hand rows and
   blind rows before the trigger, by `round29_check.prefix_failures`, with fills normalised);
3. a first LD row that differs from the archived candidate row on the fields the archive records (`step`, `k`, `ante`,
   `blind_key`, `need`, `hands_left`, `discards_left`, `n_hand`, `n_face_down`, `seeds`, `best_value`, `best_score`,
   `net_type`, `net_targets`, and the LHF fields when present);
4. a first LD action anywhere other than the game's archived terminal candidate row;
5. an LD action without an established bound below the need: in The Hook, with Mr. Bones, with U at or above `need`,
   with U missing, or on a board class F3 excluded;
6. U below the archived executed total at any candidate state;
7. a declined candidate whose game differs from the world record (it must equal the control exactly, with no LD
   action);
8. a smoke game whose pilot replay differs from its smoke run;
9. an LD action outside the mask, an engine refusal, a crash, a dead end or a step-cap truncation in an LD game;
10. a failed information-leak or isolation assert.

**Readouts.** By cell and by copy, with distinct deals: triggers, LD actions taken, discards taken per game, saves
(trigger blinds cleared), blinds gained, wins gained, paired losses, the fallback level used, failures and
truncations, seconds per game and per trigger, and the elapsed factor f measured (active wall over worker-seconds /
12). The Ante 8 Boss save rate with its exact binomial interval. The pilot's deal-level blinds difference (copies
averaged per deal, screened-out zeros included, all 1,000 deals) with its mean and sample sd.

## 5. The go rule (frozen with this plan)

**Go to a fresh-test plan only when all hold:**
- (a) **Affordable blinds power.** With the pilot's deal-level blinds mean Δ and sd s (section 4),
  N = ceil((2.8 s / Δ)^2) deals. The fresh cost is H(N) = 1.10 x (N / 1,000) x (3,000 x c + n x t) x f / 43,200
  active Mac hours, where c = 103.01 s x r_c (the world's mean archived seconds per game, scaled by r_c, the pilot's
  screen-check worker-seconds over the archived seconds of the same games), n = 1,245 LD replays per 1,000 deals (the
  spent block's trigger share, 41.5% of 3,000 games), t = the pilot's mean LD-game worker-seconds, and f = 1.42 (Q1). The 1.10 covers skip checks, the offer log and
  overhead. (a) passes when H(N) is at most 16 hours at the base values **and** at each single sensitivity: Δ x 0.75
  (fewer saves), s x 1.25 (deal clustering), t x 1.25 (slower replay). Δ at or below 0 fails (a).
- (b) **Wins.** At least **9 net wins** in the 3,000 pilot pairs (+0.30 points), wins gained in at least 2 copies, no
  copy with net wins below zero.
- Every validity stop clear and the pilot complete.

**Routes.**
- (a) and (b) pass: write the fresh-test plan from lever-decision items 6 and 7 (deal-paired blinds primary, wins a
  declared secondary; deals from 983000 upward inside the released 983000-985999, reserving only the range used and
  lifting `ROUND30_RESERVED` for exactly that range with its own test; a Round 31 LHF admission; the offer log only
  after an on/off spent-deal identity check), with its own council and freeze.
- (a) passes and (b) fails: **adopt nothing**. The next facts pass is the shop-records capture.
- (a) fails, or the pilot is incomplete or stopped: **adopt nothing**; Round 31 closes with its facts and pilot
  readouts.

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
- `ld` identity block in `rust_shop_panel.identity`; per-step trace recording for the shadow arm.
- `scripts/round31_check.py`: the Stage F shadow checks (F3(c), F6) and the Stage P stops and readouts (section 4),
  reusing `round30_check.world`, `round29_check.prefix_failures` and the fill normalisation.
- The list script `scripts/round31_lists.py` (section 3 F6, F8; section 4) with its output sha256.
- Minimum tests (`notes/minimum_tests.md`) at the final code on the Mac. No `native/` change, so no clean-clone
  regression.

## 8. Disclosure: what has been read before this freeze

All 3,000 world records on 980000-980999 have been read by Rounds 29 and 30 and by both council seats. In particular:
the exposure counts above; the 131 of 334 roll-board triggers whose executed total beat the preview, 0 of 900 on
other boards; the board flags (`exposure.out`); the per-game timings; and the fact that every trigger game's control
lost at the trigger (all 1,245 are terminal). No LD action has been executed in any game. Stage P measures LD's
outcomes, which nobody has seen.

## 9. Questions for the plan council

- **Q1. Elapsed factor f.** The frozen Round 29 factor is 1.42; Round 30 Stage A measured 1.096. This plan uses 1.42
  in the reprice (F8) and in gate (a), the conservative choice. At 1.42 a fresh test costs about 16.1-16.5 h per
  1,000 deals, so gate (a) can pass only for a large blinds effect. Keep 1.42, or use the pilot's measured f?
- **Q2. The shadow list.** Is 377 + 60 + 30 games enough for F3(c) and the control identity, given that Stage P's stop
  6 checks U on every trigger anyway?
- **Q3. The action's fallback** when no keep-set discard is legal (C2, then the first largest legal discard).
