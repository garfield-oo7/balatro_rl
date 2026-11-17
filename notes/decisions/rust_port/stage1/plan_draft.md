# Stage 1 (env layer): build plan, DRAFT for the advisor

9 Nov 2026, Opus 5.5 helper. Built on `stage1/facts.md` (cited as `facts` with its section or test id). Binding sources:
plan section 4 (plan:338-383) and the Stage 1 row (plan:158), `stage0.md` obligations, the owner rules (one-to-one; two
allowed differences; unexplained mismatch blocks). Nothing here is built. Questions are at the end, each marked
**council** or **owner**, and **blocking** or **refining**.

## Ground rules for every step

- Code in this worktree, run in `~/.cache/jdvenvs/py-rust023`; the 42404f6 side from the frozen checkout in
  `py-42404f6`. No panel or pilot game seed (100000-100299, 200000-200029) in any test, tape, fixture or measurement:
  Stage 1 seeds 710001 upwards (Stage 0 used 7000xx-7002xx). Linux box: at most 2 cores while shop03 runs, `taskset`.
- Tests first: each step writes its failing tests, then the code, then the acceptance check.
- 42404f6 test files stay unchanged in the frozen checkout as the record. Ported tests live in this branch's `tests/`.
- Every mismatch found is classified: compat measure wrong (fix), Aura expansion (allowed), admitted rule fix (source line
  plus transferred-state reproducer), or unexplained (blocks, owner question).

## Step 0. Preconditions (no code)

0.1 `py-rust023` gets the test and model packages from the frozen `requirements.txt` (pytest, sb3-contrib, torch) on
    both machines, jackdaw untouched (Q1). Check: `pytest --version`; `pip freeze | grep jackdaw` still the 0.2.3 wheel,
    sha256 07d093d1... (Linux) / cded1ff5... (Mac).
0.2 Decide the open blocking questions Q2-Q4 (council).
0.3 Print `scripts/machine.py`; record core use in the campaign TSV.

## Step 1. Test data from non-panel walks (42404f6 side first)

1.1 Regenerate walk tapes on 30 fresh seeds (710001-710030) with the frozen checkout and a seeded random policy over
    non-idle entries plus the frozen greedy play for PlayHand (the `vi/native_py.py` policy), at four configs
    (budget 218/200 x 500/640 slots). These are the P1 (T) tapes. Export per step: observation keys, mask, table entries,
    reward, terminal and truncation flags, `run/*` info, the chosen index, numpy generator state.
1.2 Transferred-state cases (T1-T8): rerun `vi/export_py.py`'s case builder on the 43 Stage 0 tapes **and** the 30 new
    ones, adding the (vi) coverage gaps (facts section 5) as injected 42404f6 states:
    Spectral packs (real ones, not relabelled Arcana); a Buffoon and a Celestial pack with a targeted consumable held
    (and, if Q-R6 says so, a targeted pack card); Ante 8 states (blind select, each boss, round eval after the boss);
    a Negative joker in the shop at full joker slots; Eternal, Perishable and Rental jokers (sell legality); Aura held and
    as an Arcana/Spectral pack card, with all hand cards editioned, with the first card editioned, with 9-12 cards.
1.3 Hand-built fixtures (42404f6 injection, then the Stage 0 converter, per Q4): Cerulean Bell on 8/10/12 cards; Ante 8
    boss win and Ante 8 boss loss (last hand fails, and the low-target variant of `stage0/viii`); Sixth Sense with a
    debuffed six (suit boss, The Pillar, Verdant Leaf) as the round's first hand; a long run of idle moves (more than 10)
    for the cap tape; a refused action for the refusal tape (a Bell combo without the forced card on the unfiltered
    table).
Acceptance: every fixture loads on Rust with `Game.from_dict` (0 failures); the converter's no-drift check on every
transferred state (`vi/report.md`: `conv(gs_t)` equals the stored snapshot); seed list checked against the panel ranges
by a test.
**Mac batch:** 1.1 and 1.2 exports (both venvs exist there; 8 processes; rsync the scripts in, results back to
`mac_jobs/`). Cross-check: the Linux and Mac exports of 5 seeds byte-identical.

## Step 2. `CompatGymEnv` and the seams (tests T1-T8, M4, C1, T9)

Tests first:
- T1-T6 entry for entry on every case of 1.2 and 1.3: type, entity, card target, order, MaskablePPO mask, generator state
  after the call, `forced_card`, `card_mask`, min/max select, type and entity masks 0-14 (the `vi/compare_rs.py` set).
  Aura states: equal with edit (c) off; with it on, only the expansion differs (index shift n - 1, or a different
  subsample when over budget).
- T7 round-eval table equal with (e); a control showing the raw Rust mask offers the sells (G203 never admitted).
- T8 `consumable_target_info` equals 42404f6's `get_consumable_target_info` on every targeted consumable in 1.2.
- M4 types 21/22 never in a table, on every case and every step of the P1 tapes.
- C1 cap tape: more than 10 free moves in a row stay legal (`max_free_moves=None`), as on 42404f6; refusal tape: the
  refused action raises on both engines (0.2.3: `jackdaw.core.game.IllegalActionError` re-raised under
  `on_refusal="raise"`, up: `balatro_env.py:226-228`; 42404f6: its own `engine.game.IllegalActionError` from
  `_require_forced_card`, py: `engine/game.py:51, 862-871`); the test matches the behaviour (an exception out of `step`,
  the run unchanged), not the class across engines.
- T9 `info["not_ported"]` is surfaced by `CompatGymEnv.step` and counted; 0 on every parity run.
- Seams: `set_action_space(640)` gives `len(action_masks()) == 640` and `_MASK_TABLE.shape == (641, 640)`; restoring 500
  restores both; `set_combo_budget` and `install_full_card_table` change the copy's globals and leave upstream's alone.
Build: promote `vi/compat_env.py` into `scripts/balatro_wrappers.py` (or a `compat_env.py` it imports): edits (a)-(e),
the copied helpers, `step` override for `not_ported`, a stash of the last `GameActionMask` (for `forced_card`),
`set_action_space` rebinding `_MASK_TABLE`. `install_fast_enumeration` stays as a documented no-op (its existing test
passes on 0.2.3).
Acceptance: every case equal or Aura-only; 0 class "compat measure wrong"; 0 unexplained. Any rule-fix mask change (for
example Negative at full slots, stickers) written up with source line and reproducer, then admitted at the gate or put to
the owner.
**Mac batch:** the full case comparison (all four configs) and the native lockstep reruns; Linux reruns a 10% subset.

## Step 3. `RunWrapper` on the cache (tests M1-M3, M5, R1-R7, K1-K2)

Tests first (ported from the six env-layer files, seeds moved off the panel). `raw_state` edits are replaced per
fixture: **same-phase edits** (the Bell flag in `selecting_hand`, `test_forced_card.py`) by `Game.replace_state` on the live
game (in place; phase unchanged only, plan section 3), followed by a step that rebuilds the table, the route
`test_forced_card.py:27-51` already takes; **states no reset reaches** (Ante 8 bosses, a win or a loss at the Ante 8 boss)
by `GameBuilder` or the converter, a new `Game` installed as the adapter's run (`env._inner._adapter._inner._game`, since
`from_dict` returns a new object) and the table rebuilt from its `env_view`; a test helper does this once, so no test
reaches into the adapter itself:
- M1 idle never legal on every P1 step; M2 Bell: 99 of 218 plays and 99 of 218 discards legal, all containing the forced
  card, the table still all 218 in lexicographic order; M3 empty table: all-false mask, the dead-end path truncates with
  honest metrics; M5 per Q-R2.
- R1-R7: blind and ante rewards; win at the Ante 8 boss (+10, `run/won` True, the `r_ante` and `run/ante` at the win
  step equal 42404f6's); **Ante 8 boss loss: `run/won` False and `r_loss`** although raw `Game.won` is True; step cap:
  `r_truncation`, no loss; dead end; `max_agent_steps`; scripted steps cost 0 and are not counted; action counts.
- K1 the cache is rebuilt after `reset` (new adapter, facts F6) and after every step including scripted ones; K2 a
  counting wrapper on `Game.hand` shows at most one read per step, none outside hand play.
- `_dead_end_record` fields from `game_state()` and `Game` views (facts table, bw:248-253).
Build: `StateCache` (phase, ante, dollars, `won`/`done` via `game_state()`, hand view lazily once in `selecting_hand`,
`forced_card` from the stashed mask); `RunWrapper` reads only the cache. `raw_state` per Q3.
Acceptance: all ported env-layer tests green in `py-rust023`; the same tests' 42404f6 versions green in the frozen
checkout (unchanged).

## Step 4. Aura (A1-A4)

Tests first: each expanded entry executes on Rust (held, in an Arcana pack, in a Spectral pack); the target gains an
edition and nothing else changes in hand; the edition follows vanilla's Aura rule (game.lua:575, card.lua Aura branch;
upstream `action.rs:310-313`, `consumables.rs:241-249`); all-editioned hand: no Aura entry; editioned first card: no entry
for index 0; capacity: the expanded table under each budget and slot count; A4 per Q-R4.
Acceptance: all pass; the table gate's Aura class is exactly the expansion.

## Step 5. `evaluate.py`, `sim_smoke.py`, versioned paths

- `evaluate.py`: unchanged logic on the new `make_base_env`; a test runs `run_panel` with the random policy on 5
  non-panel seeds (offset 710001) on both engines and compares per-seed blinds, ante, win, length and dead ends (equal
  until the first classified divergence). `--model` needs Q1.
- `sim_smoke.py`: per Q-R5, report the compat env (`make_base_env`) and the Rust fast path as two lines.
- Versioned run paths per Q-R3.
Acceptance: the tests above; `sim_smoke.py 5` runs in `py-rust023`.

## Step 6. Sixth Sense debuffed-six lockstep fixture

Tests: the 1.3 fixture played on both engines. Expected and checked: Rust destroys the six and creates a Spectral,
42404f6 does neither, the score is equal. Write-up: Rust `scoring.rs:586-602`, Lua 1.0.1o `card.lua:2604`, 42404f6
`engine/scoring.py:932` (`if sc.debuff: continue`), the reproducer on the transferred state; listed as a rule-fix
candidate for admission at this gate.

## Step 7. T of the plain env (P1)

Replay the 1.1 tapes (30 seeds x 4 configs) on Rust through `RunWrapper(CompatGymEnv)`; compare step by step to the
first divergence (observation keys per Q2, mask, table, reward, flags, counters, chosen action); classify each first
divergence (rule fix with source line: G38, G22, Sixth Sense; Aura expansion; bug). Report the divergence-depth
distribution (step and blind) per config.
Acceptance: every first divergence classified; 0 unexplained; 0 `not_ported`; 0 refusals.
**Mac batch:** the Rust replays (8 processes); Linux reruns 3 seeds per config and compares byte for byte.

## Step 8. Speed table (not a gate)

Entry 37's protocol on the Linux box: random play over the legal mask, one core (`taskset`), 20,000 steps, median of 3,
`scripts/machine.py` printed, vetted with `benchmark-checklist`. Rows: 42404f6 plain env (`make_base_env` + `RunWrapper`,
frozen checkout); 0.2.3 compat env (same wrapper stack); 0.2.3 fast path (upstream defaults) as the reference. A
version-label helper that does not call `reevaluate.jackdaw_commit()` (facts section 4: it raises on the wheel). Optional
column: the same three rows on the Mac.

## Step 9. Stage report and council

`notes/decisions/rust_port/stage1.md`: what was built, the parity tables, the test list with results, the divergence-depth
table, the speed table, open items, rule-fix candidates up for admission (with source lines and reproducers), and which
numbers are prototypes. Sol and Opus review in parallel; at most three rounds; then the owner.

## Open questions

Blocking (they change what Stage 1 builds):

- **Q1 (owner).** `py-rust023` lacks pytest, sb3-contrib and torch on both machines (facts section 3).
  Options: (A) install them from the frozen `requirements.txt` pins into `py-rust023`, jackdaw untouched; (B) a second
  Rust venv for tests. Recommend (A). Nothing pytest-based runs until this lands.
- **Q2 (council).** Does Stage 1's T compare the base observation keys? Plan section 5 T exports "every observation key",
  and the compatibility encoder (plan:327-336) requires every differing field to be rebuilt to 42404f6's value; the
  converter classes report flags `observation.rs:675`'s `blind_on_deck` timing as a Stage 1 concern (facts F10). Options:
  (A) Stage 1 builds the compatibility encoder for the base keys and gates them in T; (B) Stage 1's T compares masks,
  tables, rewards and flags, and the base-key encoder and its gate move to Stage 2 with `hand_features`. Recommend: first a
  cheap measurement (field-by-field diff of the base observation on the 2,208 (vi) states and the P1 tapes), then (A) if
  few fields differ, else (B) with the measurement in the Stage 1 report.
- **Q3 (council).** What happens to `RunWrapper.raw_state`, read by 22 Stage 2/3 scripts (facts F3)? Options: (A) remove it
  in Stage 1; at Stage 1's gate only the env-layer tests run in `py-rust023`, the rest stay green in the frozen checkout
  until their stage; (B) keep a `raw_state` shim (for example `to_dict()`, 1.35 ms per call) for the later stages. Recommend
  (A): a shim would hide the one-read-per-step rule and cost a `to_dict` per read.
- **Q4 (council).** Transferred states need a converter, which is a Stage 2 deliverable (plan:159). Options: (A) Stage 1
  uses the Stage 0 prototype `stage0/convert.py` as frozen test tooling with its no-drift check, and Stage 2 reruns the
  Stage 1 table gate with the final converter; (B) build the converter in Stage 1. Recommend (A).

Refining:

- **Q-R1 (council).** Panel seeds in the existing env-layer tests (`reset(seed=100001)` in `test_forced_card.py`,
  `test_win_terminates.py`, `test_full_combo_table.py` (100000-100003), `test_wrapper_terminals.py` (100_003); facts F9).
  Recommend: ported tests use 710001 upwards; the 42404f6 files stay unchanged as the record.
- **Q-R2 (council).** "Invalid masks never fall back to a suppressed action" (plan:375) against the fallback at bw:215-216,
  which restores the whole base mask, idle included. Recommended reading: types 21/22 and round-eval sells are never
  enumerated, so no fallback can reach them, and the Bell filter runs after the fallback; the test checks that, and
  separately checks when the idle fallback is reachable rather than removing it (one-to-one).
- **Q-R3 (council).** Versioned run paths: only `train_ppo_baseline.py:325` writes `runs/`. Options: (A) Stage 1 adds a
  `run_dir(name)` helper giving `runs/jackdaw_0.2.3/<name>/` and refusing to overwrite, used by `train_ppo_baseline.py`;
  manifests and `jackdaw_version()` stay in Stage 4; (B) all of it in Stage 4. Recommend (A), because the plan row names
  versioned run paths in Stage 1.
- **Q-R4 (council).** The Aura `shop_view` row and head-cap test (plan:382) needs `shop_view.py`, a Stage 3 module.
  Recommend: Stage 1 tests the table side (row count, the expanded entries' positions against `N_ROWS` = 32); the row
  content test moves to Stage 3's gate, listed in the Stage 1 report.
- **Q-R5 (council).** `sim_smoke.py` on 0.2.3 measures the fast path with upstream's defaults, a different env from
  42404f6's. Recommend: two lines (compat env, fast path), labelled.
- **Q-R6 (council).** "Targeted cards in Buffoon/Celestial packs" (vi open item 3) has two readings: a held targeted
  consumable used while a Buffoon or Celestial pack is open (no dealt hand), or a targeted card as the pack card.
  Recommend: test both where 42404f6 can reach them; record which cannot occur.
- **Q-R7 (council).** Admission of rule-fix candidates found live in T (G38, G22, Sixth Sense debuffed six): each needs its
  source line and a transferred-state reproducer before the gate; G38 still needs the Lua `CardArea:emplace` line
  (`stage0.md:246-247`). Recommend: admit each at the Stage 1 gate only with that evidence; otherwise an owner question.
