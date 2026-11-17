# Stage 2: scoring stack (report for the council)

**Gate: PASSED 9 Nov 2026.** Council round 2: Sol AGREE (`../advisor/rust_port/stage2_sol_r2.md`), Opus AGREE WITH
CHANGES, wording only (`../advisor/rust_port/stage2_opus_r2.md`); both wording changes (W1, W2) are applied below and
no objection is open. Eleven rule fixes admitted (the table's eleven rows, G36 for its exhaustion part only). Gate run:
440 passed, 0 failed, 0 errors, 0 skipped with `JRU_GATE=1 JRU_P1_STRICT=1`, plus `check_convert` 7 passed, on Linux
(0f7f078) and on the Mac (85c7c28, same scripts and tests). At the passed code (e904003, with the two G36 control
cases) the Mac gate gives 442 passed, 0 failed, 0 errors, 0 skipped, plus `check_convert` 7 passed.

Plan row 2 (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:159`), sections 3 and 5. Facts: `stage2/facts.md`;
build plan: `stage2/plan_draft.md` (steps 0-14). Decision log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## Decisions taken before the build (council confirms at the gate)

The coordinator took these on 9 Nov after consulting the built-in advisor tool. Each one can be objected to at the
Stage 2 gate. Each was checked against the code as cited.

1. **Q1, which `Scorer.bounds` fields are at parity: ANSWERED by the owner (9 Nov): option (A) with `saved` added.**
   The owner's answer was "Yes match this as well". The comparison covers 11 of the 12 fields: total, chips, mult, hand
   type, dollars, debuffed, `scoring_cards`, `jokers_removed`, `cards_destroyed`, `joker_creates` and **`saved`**.
   `saved` is derived from the stepped clone: Mr. Bones removed and the run going on. In 42404f6 it is
   `scoring.py:1000-1020` (and `:575-591` for a debuffed hand): the last hand, the blind not beaten, the cumulative
   ratio at least 0.25 (`jokers.py:2591-2604`; Lua `card.lua:3047-3048`). `game.py:785-794` reads it to choose round
   won or game over. Only `breakdown` (debug strings) is recorded as not produced; no project code reads it.
   The coordinator's earlier statement that nothing reads `saved` was wrong: 42404f6's engine reads it itself. The
   original question text follows.

   - What the plan says: plan:209-211 requires parity for "every field `Scorer.bounds` returns ... whether or not a
     current caller reads it".
   - What each side has: 42404f6's `ScoreResult` has 12 fields (`py:engine/scoring.py:134-172`). Rust's `Score` has 6.
     Two of the 12, `breakdown` (debug strings) and `saved` (Mr. Bones, `scoring.py:575-606`), have no Rust counterpart,
     so the literal clause cannot be met.
   - Readers, checked by grep over `scripts/` and `tests/`: no caller of `Scorer.bounds` reads `breakdown`, `saved`,
     `joker_creates`, `scoring_cards` or `cards_destroyed`. The `scoring_cards` uses at `baselines.py:221` and
     `proto_discard_feature.py:41` come from `evaluate_hand`, not from a `ScoreResult`. `jokers_removed` is read only by
     `BoardSequence` (`pure_score.py:334`, Stage 3).
   - Recommendation put to the owner:
     - compare total, chips, mult, hand type, dollars and debuffed, plus `scoring_cards` (`Game.scoring_cards`);
     - compare `jokers_removed`, `cards_destroyed` and `joker_creates` from a stepped clone;
     - record `breakdown` and `saved` as not produced, with no reader.
   - Steps 1-3 and 5 do not depend on Q1 and go ahead.
2. **Q2, `hide_in_base_obs` on Rust: (A) the identity, gated.**
   - 42404f6's encoder already drops face-down cards (`py:env/observation.py:340-348`). The helper's 80-state probe
     found it a no-op.
   - 0.2.3's encoder tests `facing == Back` too (`up: crates/jackdaw-env/src/observation.rs:840, 868, 931`).
   - Step 7's A gate on `global`/`hand_card` checks every face-down kind of step 2.3. Any difference switches the port
     to (B), the plan's visible-only board scatter (plan:103).
3. **Q3, deck order: closed by Stage 1 evidence.** Stage 1's `matched_diff` reports `ORDER:<area>` whenever an area holds
   the same cards in another order (`tests/test_rs_support.py:371-376`; harness test `tests/test_rs_harness.py:60`). The
   strict T gate replayed about 10,000 steps through draws, discards and shuffles. Every `ORDER:deck` event was a named
   class (G38 pack routing, `tests/test_rs_allowlist.py:23, 26`).
   - The discard menu must read the deck from the same list order: the snapshot's `areas.deck`, bottom = index 0.
   - Step 8 also asserts equal drawn cards per draw, so a different read path is caught there.
4. **Q4, the policy for C's 300 games: (B) for all four envs, plus (D) for the honest and discard envs.**
   - (B) is the `test_score_check` policy: the menu argmax half the time, otherwise random.
   - (D) uses run07_s1 for the honest env and a run10 checkpoint for the discard env.
   - A checkpoint only drives play: this is inference, not training. C compares nothing between agents, so it needs no
     pre-registration under rule 6. No claim about any model follows from it.
5. **Seeds.** Stage 2 uses a fresh block, 751001 upward. The helper's probes used 720001-720400. Stage 1's speed bench
   used 720001-741777 (`stage1/speed/report.md:75`). The coordinator's `discards_left` probe used 750001-750015. The
   draft's 720101+, 720301+ and 721001+ move into the new block. Every data file passes the seed check (panel
   100000-100299, pilot 200000-200029).
6. **Golden-walk counts: a reading, not an amendment.**
   - The row's 2,357 + 2,353 are the panel-seed walks (`notes/decisions/jackdaw_upgrade_facts.md:109, 212`). The row
     itself says "regenerated ... non-panel seeds", so the same protocol runs on other seeds and gives other counts.
   - The minimums carried over are the frozen tests' assertions:
     - at least 800 scored states (`tests/test_pure_score.py:98`);
     - at least 50 states where the bounds differ (`tests/test_honest_view.py:172`);
     - at least 4 face-down states (`:173`).
7. **Q5-Q10, the helper's recommendations adopted.**
   - Q5: converter and exporter in `tests/parity/`, not named `test_*.py`, run explicitly with `py-42404f6`, excluded
     from collection on `main`.
   - Q6: test that the static and dynamic deterministic classes agree.
   - Q7: `BoardSequence` belongs to Stage 3.
   - Q8: T for the hand-feature stacks (step 11), on fixed tapes.
   - Q9: Part B's 20 matched boards run in step 1.
   - Q10: Stage 2 compares against regenerated 42404f6 records; the native `tests/fixtures/0.2.3/` golden files are
     Stage 4.
   - R1-R5 adopted as written in `plan_draft.md`.

## Finding for the owner (not a port change): the discard menu's out-of-date `discards_left`

`discard_menu.compute_discard_menu` gates on the top-level `raw["discards_left"]` (`scripts/discard_menu.py:83`).
42404f6 writes that key only inside a play (`py:engine/game.py:671`). The live counter is
`current_round.discards_left`.

Coordinator probe on 42404f6 (`make_env(discard_menu=True)`, random play, 15 games on seeds 750001-750015, one core):
- of 104 hand-play states, 26 had no top-level key;
- all 26 were the first hand of a game, and on each the discard menu was all zeros although discards were left;
- 33 more held an out-of-date value.

The helper's probe gave 184 of 320 states differing (`stage2/facts.md` section 4).

Recipes affected: every recipe with `discard_menu: true` in `runs/*/config.json` on `main`:
- run10;
- ft01;
- shop02;
- the shop01 label, teacher01 and slot01 runs.

The port keeps this behaviour exactly (owner rule 1: a per-episode memo reproduces it). Correcting it would be a
recipe change, so it needs its own pre-registered experiment. It goes to the owner as a post-mortem item.

## Decisions taken during the build (council confirms at the gate)

8. **G40, the Orbital Tag on transferred states: refuse and log (option b).**
   - The problem: the converter writes `game.orbital_choices` empty, because 42404f6 holds no roll at that point (that
     is G40 itself). Rust panics on a transferred blind-select state that skips a blind with an Orbital Tag
     (`tags.rs:168`). Rolling the hands in the converter would build a state neither engine ever had.
   - The converter instead refuses such a state, logs it, and a test asserts that the refusal fires. Regeneration had 0
     such states, so no coverage is lost.
   - Stage 0's "G40 transferred-state reproducer" obligation cannot be met by construction. It becomes a **native
     lockstep reproducer**: the same game seed on both engines, as Stage 1's T did.
   - This is needed in Stage 2: SkipBlind (type 3) is in the action table, so C's checkpoint drivers can reach G40 in
     native play.
9. **G23, G27 and the debuffed-joker targets of Wheel, Ectoplasm and Hex are council admissions, not owner questions.**
   Owner rule 1 allows a named Rust rule fix that has a source line and a reproducer. Rust follows Lua for all three:
   - Lua `card.lua:1467-1474` is where Wheel, Ectoplasm and Hex use their target pool, and `card.lua:4209-4224` builds it, with no debuff test (Opus r1 C3);
   - upstream lists G23 and G27 (`11580aa:docs/parity/gaps.md:43, 47`).

   G23 is reproduced. G27 (two Ectoplasm uses on one state) and the debuffed targets (the Crimson Heart state plus a
   Wheel) get fixtures in Stage 2, because C's checkpoint drivers reach real shops. Only a case where Rust does not
   follow Lua, or an unexplained mismatch, goes to the owner.
10. **Two difference classes in the A gates that are not scoring rule fixes** (`stage2/build/notes_678.md` item 5):
    - **Action tables:** on hands over 8 cards (43 + 8 states) the tables differ by the subsampler's draw, and on 2
      states by the Aura expansion. On those states the menus are compared on 42404f6's own slots.
    - **`global` outside a round on installed states** (860). *Superseded in council round 1 (W1, Opus r2): with
      `ObsCompat.installed(record)` the honest A gate now asserts `global` equal on 2,151 / 2,151; no class remains.*
      The original text: it differed only in the timing columns that `obs_compat`
      rebuilds in native play. No Stage 2 code writes `global`, and Stage 1's lockstep is the evidence for those columns.
11. **Two converters in the suite.** `tests/test_rs_obs_compat.py` and `tests/test_rs_harness.py` still load states from
    the pinned Stage 0 prototype converter. Both pass. They are re-pointed with the obsdiff regeneration before the gate,
    or the report says why not.
12. **Dead code to clean up.** The `known_timing` class-A and class-I windows can no longer open under mapping B. Mappings
    A and I replace them: the gated steps are unchanged with the windows closed. The only case the closed windows let
    through is a real G182 interest difference (tapes3 710071 t=22). Cleanup is a Stage 3 obligation, keeping that case.
13. **`test_helper_bodies_byte_identical_to_42404f6`** now compares against the frozen checkout's `hand_features.py`,
    because this worktree's copy is ported in step 6. The frozen checkout is a required dependency: if it is absent, the
    test fails rather than skips.
14. *Superseded in council round 1 (W1, Opus r2): `test_rs_obs_compat` now asserts 2,251 / 2,251 equal on every
    key, with no accepted class (`notes_9_10.md` Follow-up 3). The original text follows.*
    **Transferred observation cases: 1,388 of 2,251 equal, accepted as decision 10's class** (`notes_9_10.md`, Follow-up
    1).
    - **Why the count dropped.** On the final converter, the 863 other cases differ only in the layer's `REBUILT_COLS`.
      The converter now writes Rust's own out-of-round values (mappings B, C, D, H), and `ObsCompat.installed` passes an
      installed state through until its first native round end.
    - **What the test asserts:**
      - every column outside `REBUILT_COLS` is equal on all 2,251;
      - each of the 863 traces to a B/C/D/H path, paired with the Stage 1 file;
      - no case whose snapshot is unchanged differs.

      The coordinator made that tracing evidence required: the test fails if the Stage 1 data is absent. Stage 1's native
      lockstep (1,054 steps, 0 differing) remains the evidence for the rebuilt columns.
    - **G40 refusal.** It is tied to the caller's next action: SkipBlind on an Orbital Tag blind. The data hold 15
      states that offer the tag, none followed by a skip. **Stage 3 obligation:** every transfer-then-play caller passes
      `next_action`.
15. *Superseded in council round 1: the effect fields on a saved play now come from a last-hand clone at round chips
    -1e300 that must end at `game_over` (`notes_saved.md` Follow-up 1), not from a clone given one more hand.*
    **`saved` and the round end** (`stage2/build/notes_saved.md`, build decision 1; ratified by the coordinator).
    - On Rust, Mr. Bones' save happens inside the round end, so stepping a saved play also runs Blue seals' Planets and
      Gros Michel's extinction roll. 42404f6's `score_hand` never runs a round end.
    - On saved plays, `joker_creates` and `jokers_removed` are therefore read from a second clone given one more hand,
      so the round does not end. That clone must score exactly as the plain play and still be selecting a hand,
      otherwise `BoundsRouteError` is raised.
    - **Known gap:** with Acrobat or Dusk, a saved play under `full=True` refuses (the extra hand changes their score).
      The answer is never wrong, and no golden or 2.3 state reaches it. `saved` is filled only with `full=True`; no
      production code reads it.
    - The owner's case (9 Nov) passes on both engines: a debuffed Mr. Bones on the last hand, with about 50% of the
      blind scored, does not save the run. The debuff is engine-chosen, by Crimson Heart with Mr. Bones as the only
      joker. The control, the same state without the debuff, is saved.
    - The G260 pin (`Game.won` True on a lost Ante 8 boss, Lua `state_events.lua:111-114`) is asserted next to the
      wrapper's own terminal reading: done, and not won.
16. **Speed (step 13, not part of "done") missed the plan's forecast.**
    - Plan section 10 forecast honest-menu recipes at about 1.2-1.6x 42404f6. Measured on random play: **0.19-0.25x**.
      Linux run07 env: 271 vs 1,067 steps/s. run10 env: 34.5 vs 158. The plain env is 2.5x faster (Stage 1).
    - About 75% of the time is upstream's snapshot codec (`jackdaw/core/game.py`: `_from_json`, `_to_json`, `json`).
      The step 13 note's "about 10 `to_dict` per decision" was a misreading: the same decoder serves the JSON views.
    - **Call-site count** (`notes_11_13.md`, Follow-up 1):
      - run07, deterministic boards: exactly 1 `to_dict` and 1 `replace_state` per decision, as plan section 3 designs.
        Together they are 62% of 4.8 ms. The `deck` view (13%) and obs_compat's read (4%) can share the snapshot.
      - run10: 12.7 `to_dict` and 12.7 `replace_state` per decision, one board per drawn hand. 11.7 of the `to_dict`
        re-decode the unchanged live state.
      - Random boards: the stepped-clone reads for `_check_rolls` are 38% / 50%. They are needed: there is no `rng` view.
    - **Measured costs:** `to_dict` 1.26 ms, `replace_state` 1.54 ms. The plan's forecast underestimated the cost of one
      board build relative to 42404f6's in-memory copy.
    - **Estimate for sharing the avoidable reads** (not measured): about 320 and 50 steps/s. That is a small Stage 2
      fix within the design.
    - **Owner decision (9 Nov), after the explainer page.** The owner authorised a score-with-edits addition to jackdaw's
      Rust code: in a locally built wheel now, and as one upstream PR against `dev`, council-reviewed before filing. The
      thread on branch `jackdaw-score-api` is gathering facts and planning; the plan goes to the owner before anything is
      built. The patched wheel is a plan amendment, folded in after this gate. Sharing the avoidable reads is not built in
      Stage 2; it is superseded by that work. Routes beyond that (A-D in `notes_11_13.md`; the owner page at
      https://lostcase.taile462c1.ts.net:10040/) are an amendment: an optimisation step after Stage 2, gated bit-equal
      to Stage 2's recorded A/T/C outputs, before retraining. That goes to the owner. Route D, an upstream API, also
      needs the owner's approval to file.
17. **C coverage.**
    - Driver B played one set of 300 games for all four envs, all in Antes 1-2. The checkpoint drivers (run07_s1,
      run10_s1) are the deep coverage, reaching Ante 6 at most.
    - Not reached in play: G40 (a skip with an Orbital Tag), G23, a second Ectoplasm (G27), The Ox, Crimson Heart.
      Their evidence is the step 9 reproducers.
18. **Face-down cards outside hand play** (`stage2/build/notes_678.md`, Follow-up 1).
    - **The fraction.** The honest face-down fraction [60] is now counted in every phase, as 42404f6 does.
      `any_phase_hand` reads the hand through the per-step memo, so there is still at most one `Game.hand` read per
      step (K2). The step 11 T difference at 760014 is gone: `K2_facedown_outside_hand_play` went from 1 to 0, with 0
      unexplained.
    - **Decision 2 applied, for one column.** On 28 of 120 injected game-over fixtures, a face-down card plus a debuffed
      face-up card differ in `global[232]`, the debuffed share. 42404f6 divides by the face-up count; the 0.2.3 encoder
      divides by the whole hand. As decision 2 provides, `hide_in_base_obs` now writes back that one column, the scatter
      route. Every other column in [211:235], and `hand_card`, is the identity.
    - **Coverage.** No single boss both hides and debuffs cards, so in this data the case appears only on injected
      game-over states. Round eval, shop and blind select hold no hand on either engine (757 records checked).

## What was built (branch `jackdaw-rust-upgrade`; code runs in `py-rust023`)

| Module | Role | Notes |
|---|---|---|
| `tests/parity/convert.py`, `exporter.py`, `check_convert.py` | Final converter (every field-audit mapping, plus E and SF), tape-aware exporter with run history, 42404f6-side checks | `notes_12.md`, `notes_9_10.md` |
| `scripts/rust_score.py` | `Board`, the RNG modes, the NOPEEK counter, `score_guard`, `Scorer`/`bounds` (low/high edits, the `lucky_money` stream edit failing closed, `dollar_buffer` gate, compatibility layer), `COMPARED_FIELDS` (11 fields, with `saved`) | `notes_3.md`, `notes_54.md`, `notes_saved.md` |
| `scripts/rust_view.py`, `hand_combos.py`, `rust_rng.py` | Card adapter and names; `structural_combos`/`draw_gaps`/`keep_sets` byte-identical to 42404f6; RNG helpers | `notes_54.md` |
| `scripts/hand_features.py`, `honest_view.py`, `discard_menu.py`, `discard_fixture.py` | Legacy pass, honest pass, discard menu on `StateCache`; the stale `discards_left` memo | `notes_678.md` |

## Results against the plan row's tests

| Gate (plan:159) | Result |
|---|---|
| A, golden walks (non-panel 751001-751120, 2,147 legacy / 2,151 honest; minimums 800 / 50 / 4 met: 1,158 / 305 / 4). The 4 face-down states are the injected SWAP states (751201-751204); the regenerated walks hold **0** natural face-down hand states (the frozen panel walk had 5). Natural face-down evidence: the engine-chosen 2.3 fixtures (Wheel, House, Mark, Fish), step 11 T at 760014, decision 18's 120 game-over fixtures (Opus r1 C2) | Legacy `hand_summary` + `menu` 2,144 / 2,147; honest 2,148 / 2,151. The 3 others in each are `dna_held_copy`. `mismatch_reasons` 5,275 / 5,275. Per-combo fields over 5,275 + 5,286 + 5,286 combos: only `dna_held_copy` (3+3+3) and `red_seal_held` (7, dollars only). 0 unexplained |
| A, discard menu (2.2 walks, 640 and 500 tables) | 396 / 396 states in native lockstep, every key and every intermediate (seeds, draws, drawn cards, 27,129 low totals, `best_low`). Committed `discard_menu.pkl` random part 133 / 133. NOPEEK 912 + 756 calls equal |
| Discard-menu fixtures (Blue, Steel/Stone, Driver's License, Acrobat/Dusk, enhanced draws) and the other hand-built rare cases (2.3, 131 records) | Differences only from `dollar_buffer` (gate reproduced 44 / 44), `ox_matador` and `crimson_stencil`. 0 unexplained |
| Converter round-trip and field audit | 19,203 / 19,203 load and re-export. 0 unaudited keys. Every mapping class has a test with a failing control. Part B: 20 / 20 matched boards (apart from A6 costs and A4 Orbital). Drift 0 on 11,313 replayed rows. Mac and Linux byte-identical |
| C, in play | 1,800 games (four envs x 300 on driver B, plus run07_s1 on the honest env and run10_s1 on the discard env): 14,464 checked plays, `score/mismatch_unexplained` 0, 0 dead ends, 0 refusals, 0 `not_ported` |
| T for the hand-feature stacks (decision 7/Q8) | 120 tapes on 760001-760030: 2,689 matched steps with every key equal (after decision 18); deck order equal; 42 divergences, all named classes |
| Stage 1 table gate on the final converter | 12,067 states / 48,268 builds, 0 other differences; round eval 2,056; `consumable_target_info` 10,335; strict P1/deep/tapes3 gated 3,067 / 3,379 / 2,828, events 44 / 53 / 44, `in_stretch_new` 21 / 22 / 23, each change explained |
| Honest-menu speed table | Measured and not a gate: 0.19-0.25x 42404f6 (decision 16). The speed-up is planned in its own thread, branch `jackdaw-score-api` |

## Rule fixes proposed for admission (Rust follows Lua 1.0.1o; full rows in `stage2/build/notes_9_10.md`)

Each row cites the Rust, 42404f6 and Lua lines and the upstream gap id, and has a transferred-state reproducer whose
switched-off board gives 42404f6's values. The Lua lines were checked by the coordinator in `/tmp/balatro_src_1.0.1o`.

| Fix | Upstream | Reproducer | Seen in Stage 2 data |
|---|---|---|---|
| G26: bare editions from Wheel, Aura, Ectoplasm, Hex (no bonus, no repricing in 42404f6) | G26 | `test_rs_rulefix_g26.py` | 2.1 (16 cards, transferred via mapping E), T (after an Ectoplasm) |
| `crimson_stencil`: Swashbuckler always, and Stencil when a Stencil is debuffed (`stage0.md` row corrected) | (gaps.md debuff rows) | `test_rs_rulefix_crimson.py`, real Crimson Heart states | 2.3 fixtures only |
| `dna_held_copy`: DNA's copy is held while the hand scores | G30 | `test_rs_rulefix_dna.py` | 2.1 (3 states) |
| `red_seal_held` and Mime: a held card retriggers only after an effect | G20 | `test_rs_rulefix_held.py` | 2.1 (7 combos) |
| `ox_matador`, with Bull and Bootstraps: The Ox takes the money during scoring | G09 | `test_rs_rulefix_ox.py` | 2.3 fixtures only |
| G12 rule part: the beaten boss is reset at defeat | G12 | `test_rs_rulefix_g12.py` | Stage 1 G12-obs |
| G23: Wheel of Fortune reads Oops! All 6s | G23 | `test_rs_rulefix_g26.py::test_g23_*` | fixture only |
| G27: Ectoplasm's hand-size penalty grows | G27 | `test_rs_rulefix_g27.py` (8, 7, 6 vs 8, 7, 5) | T (after-state) |
| Wheel, Ectoplasm and Hex may target a debuffed joker | gaps.md:142-144 | `test_rs_rulefix_debuffed_targets.py`, real Crimson Heart | fixture only |
| G36 (exhaustion part only): an empty hand, deck and play end the round (Rust `v0.2.3 flow.rs:658-673`, Lua `game.lua:3056-3058, 3063-3064`, 42404f6 `game.py:784-797`). Not admitted: upstream G36's other half, game over at hand size 0 or less, which no data exercises | G36 | `test_rs_score_saved.py::test_empty_hand_and_deck_rule_fix_candidate`, switched-off control `::test_empty_hand_and_deck_switched_off_control` | fixtures 770036-770037 only |
| G40: Orbital Tag hands rolled at blind select | G40 | `test_rs_rulefix_g40_native.py` (native lockstep 13 / 13); the converter refuses the transfer (decision 8) | fixture only |

`dollar_buffer` was pre-named in plan section 1, and its gate is reproduced (44 / 44).

## Obligations from Stages 0 and 1 that land here

| Obligation (source) | Evidence |
|---|---|
| `lucky_money` stream search sized to the worst-case roll count; after-preview advance check; no relevant roll exactly 0.0; fail closed (`stage0.md` obligations) | `notes_54.md` "Stream edits"; `tests/test_rs_score_bounds.py::test_lucky_roll_bound_counts_retriggers`, `::test_stream_edit_exact_and_its_control` |
| Two-Oops Lucky fixture (`normal` 4) and retrigger cases (Red seal, Dusk, Seltzer, Hack, Sock and Buskin, Chad, Blueprint/Brainstorm) | 2.3 bounds family (30 records: Lucky at `normal` 1, 4, 8, 16, the retrigger cases; `notes_54.md`:190-199) |
| The (i) `dollars` overwrite labelled a total-only switched-effect control | `notes_54.md` (`dollar_buffer` gate), 44 / 44 |
| Stencil/Swashbuckler on a real Crimson Heart state | `tests/test_rs_rulefix_crimson.py`; `stage0.md` row corrected |
| G12 and G40 evidence rows | admission table; `test_rs_rulefix_g12.py`, `test_rs_rulefix_g40*.py` (decision 8) |
| `blind.prepped` with Fish and Crimson Heart (field audit A3) | `notes_12.md` item 9 (first play after the deal, both engines equal) |
| Converter classes B and C; `shop_free` from tape memory; G12-obs without test-local normalisation | `tests/test_rs_convert*.py`, `test_rs_convert_g12.py`; P1 G42 events 46 -> 44 |
| Stage 1 table gate rerun on the final converter | step 10 counts above, unchanged |
| `test_run10_recipe.py` menu part | `tests/test_rs_discard_recipe.py` |
| The Stage 2 `raw_state` readers (`hand_features.py`, `discard_fixture.py`) | both read `StateCache`; `raw_state` is gone (`hand_features.py:32, 230`) |
| Zero skips at gate runs (Sol, Stage 1) | the final strict run with `-rfEs`: 398 passed, no SKIPPED line (decision log, commit 69b623b) |

The "Follow-up" sections of the build notes supersede their original tables where they differ. For example, G23, G27
and the debuffed targets in `notes_9_10.md`'s first table read "owner questions"; decision 9 rules them to be council
admissions.

## Open items and limits

1. **Speed (decision 16).** The owner is deciding whether to add an optimisation step before retraining. The
   score-with-edits API is planned in the thread on branch `jackdaw-score-api`; it is a plan amendment, folded in after
   this gate.
2. **Stage 3 obligations from Stage 2:**
   - every transfer-then-play caller passes `next_action` (G40 refusal);
   - the memo sees only plays stepped through `HandSummaryWrapper`;
   - renamed or raising names for Stage 3 callers (`scoring_view`, `honest_scoring_view`, `player_view`'s return);
   - delete the dead `known_timing` A/I windows (decision 12);
   - pin `in_stretch_new` at 21 / 22 / 23;
   - `roll_counts`, for `nopeek_check`;
   - the Acrobat/Dusk refusal on saved `full=True` plays.
3. **C coverage:** driver B played one game set, Antes 1-2; the checkpoint drivers reach Ante 6 at most (decision 17).
4. The obs-compat transferred cases are 1,388 / 2,251 equal under decision 14.

## Council round 1 (9 Nov) and the changes made

**Sol: OBJECT** (`../advisor/rust_port/stage2_sol.md`), two blocking objections. Both are being fixed (`notes_saved.md`
Follow-up 1, `notes_9_10.md` Follow-up 3):
1. Saved Acrobat/Dusk plays refuse under `full=True`. The fix is an exact route: a clone kept at the last hand with
   round chips -1e300, which ends in game over, and game over's round end runs no joker effect.
2. Transferred observations at 1,388 / 2,251. The fix seeds `ObsCompat`'s last-round record from the 42404f6 state at
   install, with 2,251 / 2,251 and mutation controls required.

Sol confirmed decisions 2-9, 11-13 and 16-18, and supports all ten admissions.

**Opus: AGREE WITH CHANGES** (`../advisor/rust_port/stage2_opus.md`). Admit all ten. Changes:
- C1: done. `tests/conftest.py` makes a skipped `test_rs_*` or `test_fast_enumeration` test fail under `JRU_GATE=1`.
  Its probe control fails with the switch on and skips with it off. Gate runs use `JRU_GATE=1 JRU_P1_STRICT=1`.
- C2: done. The face-down coverage is restated in the results table.
- C3: done for the decision 9 Lua citation. The `tdiff` fold-in is sent to the helper.
- R5: done. `test_feature_cost_is_small` uses CPU time with a 50 ms sanity bound; the speed table is the measurement.
- R1 and R3 are sent to the helper.
- R2: before the owner's retrain decision, measure the speed table on checkpoint-driven trajectories, and put the
  Stage 7 cost on the owner page. This belongs to the score-with-edits thread's measurement step.
- R4: a Stage 3 note. The weak attribution form is not to be reused as evidence for a new class.

Opus also asks that the owner be told what G26 means: run07 and run10 learned with bare editions; Stage 7 retrains.

**Round-1 follow-up: a new rule-fix candidate, G36** (empty hand and deck end the round). Lua `game.lua:3056-3058`
and `3063-3064` call `end_round()` when the hand, deck and play are empty; Rust `flow.rs` does the same; 42404f6 picks
the next phase only from "blind beaten" or `hands_left <= 0` (`game.py:784-797`), so the play soft-locks in
`selecting_hand` with an empty hand. Upstream lists it as G36 (`11580aa:docs/parity/gaps.md:56`). The coordinator
checked the Lua lines.
- Fixtures 770036-770037: the deck is empty and the play is the whole hand, with Mr. Bones and with no joker.
- Rust saves (with Mr. Bones) and ends the round; 42404f6 says not saved and stays stuck in hand play.
- Totals are equal; only `saved` and `jokers_removed` differ.
- `tests/test_rs_score_saved.py::test_empty_hand_and_deck_rule_fix_candidate` pins both engines, preview and real step.
- Proposed for admission in round 2. In live play, 42404f6's soft-lock shows as a dead end, and Rust ends the round.

## Council round 2 (9 Nov) and the result

- **Sol: AGREE** (`stage2_sol_r2.md`). Both round-1 blockers resolved; G36 admitted for the exhaustion trigger. Its
  switched-off control was added as `test_empty_hand_and_deck_switched_off_control` (df03a1d).
- **Opus: AGREE WITH CHANGES, wording only** (`stage2_opus_r2.md`). W1 (decisions 10 and 14 superseded) and W2 (G36 row
  scoped) are applied above; the coordinator also marked decision 15 superseded. Opus's probe found that with `JRU_GATE=1` a
  `skipif` skip (setup phase) is reported as an **error**; a skip in the test body is reported as a failure. The gate
  bar is therefore "0 failed, 0 errors, 0 skipped"; the gate runs meet it.
- The coordinator checked the claims: `flow.rs:658-673` is the empty hand/deck/play round end; decisions 10 and 14 carried
  the old counts.

### Stage 3 obligations from the round-2 refinements

- R6 (Opus): note in `record_from_fields`'s docstring that after Luchador is sold outside a round on the previous boss
  the installed record would hide G12 in column [123]; pin the count of such records (0 in four data sets, 2,626
  out-of-round records) in a test.
- R7 (Opus): the 2,251 result tests the layer's formulas, not its timing rules; Stage 1's lockstep stays the timing
  evidence. Stage 3 callers do not cite the 2,251 as timing evidence.
- R8 (Opus): read 42404f6's existing panel dead-end logs (logs only, no seed played) for the G36 state, and record the
  incidence.
- R9 (Opus): `tests/conftest.py` prints the gate switch in the pytest header.
- G36 second half (Opus): game over at hand size 0 or less with an empty hand (Rust `flow.rs:152-161`, Lua
  `state_events.lua:356-359`) is not admitted. Before admitting it, settle whether Rust's exclusion of `PlanetPack`
  there matches Lua (which excludes only Tarot and Spectral packs) or is an upstream difference to report.
- Sol: a firing saved-Sixth-Sense regression (Opus judges Dusk+Glass covers the path; kept as a refinement).
