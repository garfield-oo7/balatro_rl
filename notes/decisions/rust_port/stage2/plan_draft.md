# Stage 2 (scoring stack): build plan, DRAFT for the advisor

9 Nov 2026, Opus 5.5 helper. Built on `stage2/facts.md` (cited as `facts` with its section or test id G1-G14). Binding
sources:
- plan section 3 (plan:170-337), section 5 (plan:385-419) and the Stage 2 row (plan:159);
- the `stage0.md` and `stage1.md` obligations (facts section 8);
- the owner rules: one-to-one, two allowed differences, an unexplained mismatch blocks.

Nothing here is built. Questions are at the end, each marked **council** or **owner**, and **blocking** or **refining**.

## Ground rules for every step

- **Venvs and machines.** Code lives in this worktree and runs in `~/.cache/jdvenvs/py-rust023`. The 42404f6 side runs
  from the frozen checkout in `py-42404f6`. The frozen checkout is never edited: regeneration scripts live under
  `notes/decisions/rust_port/stage2/` and import the frozen modules.
- **Seeds.** No panel or pilot game seed (100000-100299, 200000-200029) in any test, walk, fixture or measurement.
  - Stage 2 block: 720101 upwards. The helper's probes used 720001-720400; leave that range out or note it.
  - Every data file passes a `check_seeds.py`-style check: every record seed plus every snapshot's `rng.seed` and
    `run.seed`, with a negative control.
- **Cores.** Linux box: at most 2 cores while shop03 runs (`taskset`, `OMP_NUM_THREADS=1`). Print `scripts/machine.py`
  before batches.
- **Tests first.** Each step writes its failing tests, then the code, then the acceptance check. The 42404f6 test files
  stay unchanged in the frozen checkout as the record.
- **Mismatch classes.** Every mismatch is one of four:
  - a compat measure wrong: fix it;
  - an admitted rule fix: Rust line, 42404f6 line, Lua line and a transferred-state reproducer, plus the
    switched-off-effect gate (`dollar_buffer` pattern, plan:117-125);
  - the Aura expansion;
  - unexplained: it blocks and becomes an owner question.
- **Skips.** Every gate run provisions `py-42404f6` and reports zero skips (`s1:147-148`).
- **Mac batches.** Use `ssh mac`. `mac_setup.md` rsyncs only `notes/decisions/rust_port/` and the frozen scripts; Stage 2
  must also rsync this worktree's `scripts/` and `tests/` (to `~/jru/port/`) and record the commit. Results come back to
  `notes/decisions/rust_port/mac_jobs/`. Cross-check five seeds byte-identical against Linux.

## Step 0. Preconditions (no code)

0.1 The council settles the blocking questions Q1-Q4. They change what is built.
0.2 Re-run the Stage 1 suite in `py-rust023` with `JRU_P1_STRICT=1`: 101 passed, 0 skipped. This is the baseline before
    any change.

## Step 1. Converter and tape-aware exporter (G3; facts section 8)

Tests first:
- **Round-trip.** `from_dict(convert(gs)).to_dict() == convert(gs)` on every state of the 43 Stage 0 tapes, the Stage 1
  P1/deep/tapes3 sidecars and the new walks.
- **No-op edit.** `state_hash` is stable across a no-op edit.
- **Field audit as a test.** Every 42404f6 state key and card attribute is mapped, listed as derived, or listed as having
  no reader, with a citation. An unlisted key fails the test.
- **One test per mapping class** (B, Z, D, T, A, C, H, L, I, U, R, P, K, M, F, `sort_id` by rank, `float(chips)`),
  each against Rust's native state on the walk step where the class showed (`conv_classes/report.md`). Classes B and C
  must reproduce the G12-obs case without test-local normalisation (`tests/test_rs_g12_obs.py`).
- **`shop_free`** from tape memory (Coupon Tag; the `SF_coupon` reproducer).
- **History.** A, M and F come from the exporter's run history; a test replays a tape with the history cleared and sees
  the class differences return (negative control).
- **Part B (Q9):** 20 boards built independently (`GameBuilder` on Rust, injection on 42404f6): random jokers,
  full-deck readers, restriction bosses, Matador. Converted equals built, field by field.

Build: promote `stage0/convert.py` with the mappings. Also build an exporter that walks a 42404f6 env, keeps the
previous `selecting_hand` state plus the run history, and writes the per-step records of facts section 5. It must also
carry the stale `discards_left` memo and `last_score_result.total`. Location per Q5.

Acceptance:
- every converted state loads;
- round-trip and `state_hash` stable;
- 0 unaudited fields;
- each class test passes, and its control fails.

**Mac batch:** convert and load every Stage 0 and Stage 1 tape (both venvs exist there).

## Step 2. Test data (42404f6 side, non-panel)

2.1 **Golden walks.** A stage2 script re-runs `golden_walk` with the offset as a parameter: seeds 720101-720220, prefix
    `GOLD`, `default_rng(2026)`, 200 steps, `inject`. It runs once with the legacy wrapper and once with the honest
    wrapper, then adds the four SWAP face-down states (on 720221-720224). Every Python answer is exported per facts
    section 5. Acceptance:
    - at least 800 scored states, at least 50 with `menu_high > menu`, at least 4 with `menu_hidden`;
    - the copied loop differs from the frozen `golden_walk` / `collect_obs` / `collect_honest_obs` textually only in
      the seed offset (the diff goes in the report). `golden_walk` hardcodes `100_000 + k`
      (`tests/test_pure_score.py:70`), so the frozen functions cannot be called on other seeds. A control against
      `tests/fixtures/42404f6/*.npz` would need panel seeds, which plan:419 forbids; if one is wanted, it is an owner
      question, not a step.
2.2 **Discard-menu walks.** Run the walks with `make_env(discard_menu=True, actions=640)` and with the 500 table: random
    play from seed 11 upwards (the fixture's random part, non-panel) plus 720301-720330. Export, per state:
    - keep-sets, discard slots and `_state_seed`;
    - every `rng.choice` draw, `best_low` per drawn hand, and every combo's low total;
    - the stale `discards_left` memo.
    Run run07_s1 greedy on non-panel seeds only, if Q4's choice uses checkpoints.
2.3 **Hand-built 42404f6 fixtures** (G2, G4, facts section 8), each also as a discard-menu state where the hand allows
    one:
    - **Discard menu:** Blue; Steel + Stone; Driver's License (more than 16 enhanced); Acrobat + Dusk on the last hand;
      enhanced and sealed deck cards for the draws; Bootstraps under The Tooth; Hiker-touched deck.
    - **Bounds:** Lucky at `normal` 1, 4 (two Oops), 8 and 16; Lucky with Red seal, Dusk, Seltzer, Hack, Sock and Buskin,
      Hanging Chad and Blueprint/Brainstorm retriggers (worst-case roll count); Bull / Bootstraps with a Gold seal, a
      Lucky money roll and Matador on The Tooth; Misprint, Bloodstone, Space, Business, Reserved Parking, 8 Ball (full
      and free consumable slots, G22).
    - **Bosses:** Matador x Tooth, Hook, Psychic, Eye, Mouth, plus Club, Flint, Arm, Ox, Wall; Cerulean Bell on 8, 10
      and 12 cards.
    - **Face-down:** middle card, all cards, the forced card hidden, a hidden held effect (Steel or Baron on a hidden
      card), by The Wheel, House, Mark and Fish where reachable, else by `facing`.
    - **Crimson Heart:** a real state (an engine-chosen debuffed joker) with Stencil x2 and Swashbuckler; The Fish and
      Crimson Heart `prepped` (field_audit A3). Walks do not reach Ante 8 (Stage 1's T reached Ante 6 at most,
      `s1:93-94`). Route: on 42404f6, at blind select, inject `Blind.create("bl_final_heart", ...)` and the jokers, step
      `SelectBlind` so that the engine picks the debuffed joker, then convert and load on Rust. A debuff set by hand
      (the readers report's route) is not enough.
    - **Jokers and hands:** editioned, Negative, sticker and debuffed jokers at full slots; Observatory with a held
      Planet; Splash, Four Fingers, Shortcut, Smeared, Pareidolia hand detection; an oversized hand (9-12 cards).
2.4 **C seeds and tapes.** Seeds 721001-721300. The 42404f6 side is run only if Q4 picks a policy that pairs.

Acceptance: every record loads on Rust; the seed check passes; the converter no-drift check passes on every replayed
state.

**Mac batch:** 2.1-2.3 exports (8 processes); Linux re-exports 5 seeds of 2.1 and compares byte for byte.

## Step 3. `rust_score.Board` and the RNG modes (G7, G8)

Tests first:
- **Copy mode.** A clone of the live `Game`. Every combo is previewed from the same unadvanced live RNG, and the real play
  rolls what the preview rolled (Misprint: the predicted total equals the actual on 20 seeds; the
  `test_copy_mode_sees_the_roll` analogue).
- **Independent mode.**
  - Each board's `rng` is `{seed: NOPEEK<n>, hashed_seed, streams: {}}` with `run.seed` set, built from the seed alone.
  - Provenance: every live stream value is mutated before the build, with no change to the result, plus a control that
    fails.
  - The predictions do not follow the live RNG (at most 5 of 20 Misprint matches).
- **Counter.**
  - A process-wide `NOPEEK` counter with Python's consumption points: one per `Scorer` build, per `pure_score` call and
    per `best_low` call, the last one even when unused (dm:66-67).
  - `set_rng_mode(mode, base)` restarts it.
  - A `nopeek_check`-style run on 10 non-panel seeds records the seed sequence on both engines; it must be equal call for
    call.
- **`score_guard`.** `state_hash` is equal before and after every Stage 2 call on the live game. A planted write fails
  the guard (the `test_guard_fires` analogue).

Build: `scripts/rust_score.py` with `Board` (snapshot edit plus `from_dict`, or `replace_state` within a phase; plan:170-184),
`set_rng_mode`, `rng_mode`, `set_guard`, `guard_enabled` and `score_guard`. It keeps `pure_score`'s public names
(facts section 7) so the Stage 3 callers keep their call sites (R1).

## Step 4. `Scorer`, `bounds` and the compatibility layer (G9-G12)

Tests first:
- **Field parity.** Per combo, every agreed `Scorer.bounds` field (Q1) is bit-equal to 42404f6, low and high, on the 2.1
  states and the 2.3 bounds fixtures.
- **Low edits.** The global N from the Lucky constants. Per-joker odds: N where Python's low roll fires, else 1e308.
  Misprint `max = min`.
- **The `lucky_money` stream edit.** The search covers the board's worst-case roll count. After each preview, assert that
  the stream advanced at most n times and that no relevant roll is exactly 0.0. Fail closed.
- **Labelled control.** The total-only `dollars` overwrite is a switched-effect control and carries that label.
- **Deterministic shortcut (G10, Q6).** For every board classed deterministic by the key audit: high = low = the shared
  preview, the shared result equals the per-hand result, and Python's `low_rng.calls` is 0 on the same combo.
- **`dollar_buffer` gate.** On every board where Bull or Bootstraps meets an in-hand dollar source, Python's total is
  reproduced with the effect switched off, bit-equal. Then Rust's own bounds equal the extreme edits.
- **Compatibility layer (G11).** One transferred-state test each:
  - `hands_left`;
  - The Tooth: honest charged; legacy `dollars + len(combo)` before the preview, by `debug_set(money=...)` on the clone
    or a per-combo board, whichever is proven bit-equal;
  - The Hook `disabled = True`;
  - Bell `forced_selection` cleared; refused without the edit;
  - Psychic, Eye and Mouth unedited;
  - Matador on each of those bosses;
  - `times_played` has no scoring reader;
  - post-scoring effects (Glass break, 8 Ball, card creation) stay on the clone.
- **Refill (if used, G12).** Both routes on every parity board, plus the class rule of Stage 0 (v).

Build: `Scorer(game, hand=None, view=...)` with `score`, `total` and `bounds`; `score_total`; `mismatch_reasons`.

## Step 5. Card adapter, shared helpers, per-episode memo

Tests first:
- **Card adapter.** It gives `rank_id`, suit and `nominal` per card, read from the snapshot `base` or derived from the
  rank. On every 2.1 state it equals 42404f6's `base.id`, `base.suit` and `base.nominal`, including Stone, Wild, and
  ranks changed by Strength or Death.
- **Shared helpers.** `structural_combos`, `draw_gaps` and `keep_sets` give 42404f6's lists, in the same order, on every
  2.1 and 2.2 state.
- **Names.** Joker and playing-card names come from `centers.json` and equal 42404f6's `ability["name"]` for every center
  in the data; blind keys map to names for The Hook and The Tooth.
- **Memo.** The `discards_left` memo equals 42404f6's top-level value on every 2.2 step: absent before the first play,
  stale after. It resets at `reset`.
- **`last_score`.** `Game.last_score.total` equals `last_score_result.total` after every play.

Build: the adapter; the memo, kept in `HandSummaryWrapper` or `StateCache` and invalidated on `reset` (R3); `keep_sets`
importable on Rust (R2).

## Step 6. Legacy pass (`score_structural`, `compute_features`, `compute_menu`) and A

Tests first:
- **A on the 2.1 legacy records.** Per state: `need`, the combo list, per-combo `(total, hand_type)` and every agreed
  field, `hand_summary` (46) and `menu`, all bit-equal.
- **Score check.** `mismatch_reasons` per combo equals 42404f6's. The `_pending_check`/`_record_check` counts equal
  42404f6's on replayed 2.1 tapes.
- **Ported behaviour tests** (seeds 720101+):
  - `test_hand_features` (exhaustive scorer agreement, deck counts, zero outside hand play, cost bound);
  - `test_scored_menu` (slots, argmax, zero outside hand play, game unchanged, order independence, and the policy
    tests with sb3);
  - `test_pure_score`: guard, lockstep with and without the summary under writing jokers, score check, Observatory.

Build: `HandSummaryWrapper` on `StateCache`. `raw_state` is gone (hf:220-222). The legacy board is copy mode with
`hands_left + 1`, the Tooth pre-charge, Hook disabled and Bell cleared (plan:242).

## Step 7. Honest pass (`score_bounds`, honest features and menus, `hide_in_base_obs`) and A

Tests first:
- **A on the 2.1 honest records.** All six keys bit-equal (hand summary 61, `menu`, `menu_high`, `menu_hidden`, `global`,
  `hand_card`), plus per-combo low and high fields and `honest_mismatch_reasons`.
- **Face-down board.** Hidden cards are removed from the board: not in the hand and not in the tallies. Combos map back
  through `visible`. `menu_hidden` and the [60] count are equal. The face-down swap test (change a hidden card's rank,
  suit, enhancement, edition or seal: the observation is identical) is ported.
- **`hide_in_base_obs`** per Q2: identity, with a test on every 2.3 face-down kind, or the visible-only board scatter.
- A `global`/`hand_card` difference may come from `obs_compat` rather than Stage 2's code. Classify it under the
  compatibility-encoder rule (plan:327-337): rebuild the field to 42404f6's value, or ask the owner per field. It stays
  in Stage 2's gate because the honest fixture holds those keys.
- **Ported `test_honest_view`:** in-bounds and exact when deterministic, Acrobat on the final hand, Tooth before
  Bootstraps.

## Step 8. Discard menu and A (G2)

Tests first:
- **A on the 2.2 records and the 2.3 discard fixtures:**
  - `_state_seed` (crc32 of the same `repr`) equal;
  - every draw index equal;
  - the cards drawn (deck order, Q3) equal;
  - `best_low` per drawn hand equal, and every combo's low total in it;
  - `menu_discard` and `menu_discard_ratio` bit-equal.
- **Swap board.** Deck + hand multiset and deck length as live; the honest counters; the Tooth pre-charge (pre-charge
  money); Hook disabled; Bell cleared.
- **Ported `test_run10_recipe`, menu part:**
  - :38-59 slots, purity, guard;
  - :62-67 zero outside hand play;
  - :70-82 cost;
  - :95-108 seed in the prefix, on `Game.hand`;
  - :119-133 the five-weight head.
- **`discard_fixture.py`** on Rust reads the memo and compares against the regenerated random part of 2.2.

## Step 9. Rare cases and rule-fix candidates

Run every 2.3 fixture through steps 4-8:
- **Stencil/Swashbuckler on Crimson Heart:** Rust = the Lua-rule patch of 42404f6. Write it up for admission with the
  Rust, 42404f6 and Lua lines and the transferred reproducer.
- **G12 and G40:** complete their evidence rows or leave them unadmitted.
- **`blind.prepped`:** Fish and Crimson Heart results recorded.

Acceptance: every fixture is equal or classified; no unexplained case.

## Step 10. Stage 1 table gate with the final converter

Re-point `tests/test_rs_support.py`, `test_rs_tables.py`, `test_rs_sixth_sense.py`, `test_rs_p1_replay.py` and
`test_rs_g12_obs.py` to the final converter (drop the test-local B/C normalisation).

Acceptance: the same counts as Stage 1:
- 12,067 states, 48,268 builds, 0 other differences;
- round eval 2,056/2,056;
- `consumable_target_info` 10,335/10,335;
- strict P1 replay unchanged;
- full suite green, 0 skips.

**Mac batch:** the full case comparison; Linux reruns a 10% subset.

## Step 11. T for the Stage 2 wrapper stacks (if Q8 says yes)

Replay the Stage 1 P1 tapes (or a new tape set on 720401-720430) through `HandSummaryWrapper` in legacy, scored-menu,
honest and discard modes on both engines. Compare `hand_summary` and every menu key per step to the first divergence.
Classify with the Stage 1 allowlist. Check the deck order at every step (Q3).

## Step 12. C in play (G5)

Run 300 non-panel games (721001-721300) for each ported recipe env:
- legacy hand features;
- scored menu;
- honest menu (run07);
- discard menu (run10, 640).

The policy is per Q4 and the score check is on. Acceptance:
- `score/mismatch_unexplained = 0`;
- `the_hook` and `hidden` counted as explained, per the existing classes;
- 0 dead ends, 0 refusals, 0 `not_ported`.

**Mac batch:** all four envs (8 processes); Linux reruns 30 games per env byte-identical.

## Step 13. Speed table (not a gate)

Entry 37's protocol: random play, one core, 20,000 steps, median of 3 interleaved, `machine.py` printed, load recorded,
`benchmark-checklist`. The harness is a copy of `rust_speed_bench/bench_env.py` that labels the engine by package
metadata and excludes the panel and pilot seeds from its resets (facts section 10).

Rows, on 42404f6 and on 0.2.3 compat, on Linux and on the Mac:
- run07 env (honest menu), 500 / 218;
- run10 env (discard menu), 640 / 218;
- the legacy scored menu.

Add the per-decision cost of `score_bounds` and `compute_discard_menu`, on deterministic and on random boards. If the
discard menu is much slower than 42404f6, list optimisation routes (refill, `replace_state`, `debug_set` on clones),
each needing its own bit-equality proof. None is built in this stage unless the council asks.

## Step 14. Stage report and council

`notes/decisions/rust_port/stage2.md` holds:
- what was built and the parity tables (A per key, discard intermediates, the converter audit, B, C, T if run);
- the fixture list with results and the speed table;
- the rule-fix candidates up for admission;
- open items, and which numbers are prototypes.

Sol and Opus review in parallel, at most three rounds, then the owner.

## Open questions

Blocking:

- **Q1 (council; may need an owner amendment).** Which `ScoreResult` fields are "every field `Scorer.bounds` returns"
  (plan:209-211)?
  - The situation: 42404f6 returns 12 fields (facts section 3). Rust's `Score` has 6. Stage 0 compared 5. `breakdown`
    (debug strings) cannot be bit-equal. `joker_creates` under `_BoundRandom` comes from rolls that no snapshot edit can
    force.
  - Options:
    - (A) value fields with a Rust counterpart: total, chips, mult, hand type, dollars, debuffed, plus `scoring_cards`
      (via `Game.scoring_cards`) and `jokers_removed`/`cards_destroyed` (via a stepped clone); `breakdown`,
      `joker_creates` and `saved` recorded as unread and not compared;
    - (B) every field, literally.
  - Recommend (A). The plan is hash-frozen, so if the council reads plan:209-211 as literal, (A) is an owner amendment.
- **Q2 (council).** `hide_in_base_obs` on Rust.
  - The situation: 42404f6's encoder already drops face-down cards from the analysis. The 80-state probe shows a no-op
    (facts section 6); the 0.2.3 encoder is a port of that encoder.
  - Options:
    - (A) the identity, with a test on every face-down kind in 2.3 and the A gate on `global`/`hand_card`;
    - (B) the plan's visible-only board scatter (plan:103).
  - Recommend (A), switching to (B) if any face-down state differs.
- **Q3 (council).** Deck order. The discard menu draws `deck[j]` by position. Order is equal at the first deal (one seed);
  after draws, discards and shuffles it is untested.
  - Options:
    - (A) a lockstep deck-order check in T (step 11) and in C, with a difference blocking;
    - (B) map Rust's order to 42404f6's convention in the port.
  - Recommend (A) first; (B) only if (A) finds a convention difference.
- **Q4 (council).** Which policy drives C's 300 games (the plan names none)?
  - Options:
    - (A) uniform random over the mask;
    - (B) the `test_score_check` policy: the menu argmax half the time, otherwise random;
    - (C) greedy `best_play` (a Stage 3 module);
    - (D) a trained checkpoint as driver: run07_s1 for the honest env, a run10 model for the discard env.
  - Recommend (B) for all four envs, plus (D) for honest and discard. (B) needs no Stage 3 code. (D) reaches later antes,
    real bosses and shops. A checkpoint only drives the play here; no claim about the model transfers.

Refining:

- **Q5 (council).** Where the converter and exporter live. They import 42404f6 and cannot run in `py-rust023`.
  - Options:
    - (A) `tests/parity/` on the branch, run with `py-42404f6`, kept after Stage 6 as the record;
    - (B) under `notes/decisions/rust_port/stage2/` as tooling;
    - (C) `scripts/parity/`.
  - Recommend (A), with a module docstring naming the venv.
  - After Stage 6, `.balatro` is 0.2.3, so a module that imports 42404f6 must not break `pytest -q` collection on `main`.
    Do not name it `test_*.py` (or exclude it in `conftest.py`) and run it explicitly with `py-42404f6`. A
    skip-when-absent guard would conflict with the zero-skips rule at gate time, so use exclusion, not a skip.
- **Q6 (council).** Deterministic boards. Python skips the high pass per combo when the low pass rolled nothing
  (ps:245-246). The plan classes boards statically by the key audit (plan:223-224). Recommend a test that both
  classifications agree on every parity combo; a disagreement is a finding.
- **Q7 (council).** `BoardSequence`: the inventory puts it in `rust_score.py`, while section 3 gates it in Stage 3.
  Recommend: built and gated in Stage 3; Stage 2's `rust_score` leaves the name out.
- **Q8 (council).** T for the hand-feature stacks. The inventory gives them "A ..., T" (plan:103); the Stage 2 row lists
  no T. Recommend step 11 (fixed tapes, 30 seeds per stack), since it also carries the deck-order check.
- **Q9 (council).** Part B (20 matched boards, plan:413-415) is the converter's honesty check, and the converter is built
  here. Recommend: run it in Stage 2 (step 1).
- **Q10 (council).** Fixture naming on the wheel: `tests/golden.py` reads `vcs_info` and raises. Recommend: Stage 2
  compares against the regenerated 42404f6 records; the native `tests/fixtures/0.2.3/` golden files are recorded in
  Stage 4 with `jackdaw_version()`.

Recommendations (R), for the advisor:

- **R1.** One Rust input type for every Stage 2 function that takes `raw` today: the live `Game` (or `StateCache`) plus
  the per-episode memo. Keep the public names `pure_score` exports (facts section 7) in `rust_score`, so that Stage 3
  changes imports, not call sites. `pure_score` stays in the frozen checkout as the record.
- **R2.** `keep_sets` and `structural_combos`: keep their bodies byte-identical and make them read the card adapter.
  Either let `discard_menu` import `keep_sets` from a module with no Stage 3 dependencies, or make `baselines` importable
  on Rust early (see the `codebase-design` skill). Stage 3 owns the rest of `baselines`.
- **R3.** The `discards_left` memo is per episode, invalidated on `reset`, and written before each `PlayHand` step. It
  lives where `HandSummaryWrapper` can read it without a second `Game.hand` read (the Stage 1 K2 rule).
- **R4.** Ported tests use 720101 upwards. The 42404f6 scoring tests (panel seeds, facts section 11) stay unchanged in the
  frozen checkout.
- **R5.** Rule-fix candidates found here (Stencil/Swashbuckler on Crimson Heart; any new class) are admitted at the
  Stage 2 gate only with the source lines, a transferred-state reproducer and the switched-off gate. Otherwise they are
  owner questions.
