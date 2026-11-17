# Stage 1 build, steps 4-6: Aura execution, evaluate.py / sim_smoke.py / run_dir, Sixth Sense fixture

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_456.md`). I made no commits, started no sub-agents and
installed nothing. Everything ran on core 5 (`taskset -c 5`, `OMP_NUM_THREADS=1`). The `py-42404f6` subprocesses
inherit that affinity, so this work used one core throughout. Game seeds: 710001-710005 (run_panel), 710002 (the
fixture env's reset, as in notes_23), 710501 (one empty-table smoke test), 710501-710503 (one CLI check). The case
files (710001-710030, 700101-700143) were reused. No panel or pilot seed is used. These are build results, not the
stage gate. I did not touch `stage1/classify/`.

## Files

| File | Change |
|---|---|
| `tests/test_rs_aura.py` (new, 7 tests) | Step 4: A1-A4 (below) |
| `tests/test_rs_scripts.py` (new, 7 tests) | Step 5: run_panel on both engines, sim_smoke, run_dir, version label |
| `tests/test_rs_sixth_sense.py` (new, 6 tests) | Step 6 |
| `scripts/balatro_wrappers.py` | Added `jackdaw_version()` (package metadata), `engine_label()` (`jackdaw 0.2.3 (ACTION_VERSION 2)`), `run_dir(name, root="runs")` and docstring note 9's last sentence. Nothing else changed |
| `scripts/train_ppo_baseline.py` | Lines 325-326 only: `from balatro_wrappers import run_dir` and `out = run_dir(args.run_name)` replace `Path("runs") / args.run_name` and its `mkdir` |
| `scripts/sim_smoke.py` | Rewritten: two labelled lines (`compat env`, `fast path`), `seconds` per env, `measure()` ends an episode on an empty table and counts it as a dead end |
| `scripts/evaluate.py` | It already built the new `make_base_env` and was byte-identical to the frozen copy. Only addition: `main()` prints `engine: <engine_label()>`. `make_env` and `run_panel` are unchanged, so the frozen and the new copy stay call-compatible |
| `scripts/compat_env.py` | unchanged |

sha256 (first 8): `balatro_wrappers.py` 8c5ff983, `evaluate.py` fe90048c, `sim_smoke.py` 011309dd,
`train_ppo_baseline.py` 6ceebd4d, `compat_env.py` 555f3f85 (as in notes_23), `test_rs_aura.py` db7093c3,
`test_rs_scripts.py` b9918773, `test_rs_sixth_sense.py` a1c44a57.

## Tests: 79 passed (`py-rust023`)

`tests/test_rs_*.py tests/test_fast_enumeration.py`: 79 passed in 147 s. That is notes_23's 59 plus 20 new; the 59 are
still green after the `balatro_wrappers.py` edit. Log: `out_456/suite_456.txt`. After that run I made one more change:
`test_rs_aura.py` now imports `N_ROWS` from `shop_view` instead of hard-coding 32. It was rerun alone: 7 passed.

### Step 4, Aura (`test_rs_aura.py`)

Inputs are the Aura families of the step-1 case files plus Stage 0's (vi) cases: held in hand play, a real Arcana pack, a
real Spectral pack, the relabelled (vi) Spectral pack, all editioned, first editioned, 9-12 cards, and Aura held with
no dealt hand (shop, blind select, Buffoon and Celestial packs). By default the test takes the first 2 states of each
(file, variant), about 3,200 executions in 45 s. `JRU_AURA_STATES=all` runs every state. The full sweep ran once:
7 passed in about 140 s (136 s, measured while two short test runs shared core 5). Summaries are in
`out_456/aura_full/` (full) and `out_456/aura_default/` (default subset), copied from `/tmp/jru/stage1_build/`.

| Test | What it checks | Full sweep |
|---|---|---|
| A1/A3 execution | Every expanded entry runs on a fresh `from_dict` copy installed with the same generator. The checks: the table equals the first build; no truncation and no `not_ported`; the playing cards are found by `sort_id` across hand, deck and discard, and none is created or lost; **only the target changes**, in `edition` plus the derived `cost`/`sell_cost` (vanilla `Card:set_edition` calls `set_cost`, card.lua:461; formula card.lua:369-375); the edition is foil, holo or polychrome; the Aura is used up (held: consumables one shorter; pack: not kept, the pack closed or one card shorter); in hand play the hand order is unchanged | **11,420 executions, 0 failures**: held 5,154 (610 states), Arcana 3,076 (378), Spectral 3,078 (364), relabelled Spectral 112 (14). Editions: foil 5,413, holo 4,211, polychrome 1,796, Negative 0. Cost/sell cost 0 -> 3/1 (foil), 4/2 (holo), 6/3 (polychrome) |
| A3 edition rule, cross-engine | One `py-42404f6` subprocess runs 42404f6's `poll_edition("aura", no_neg=True, guaranteed=True)` (`engine/card_utils.py:24-87`, Lua's guaranteed branch `common_events.lua:2055-2067`) on `PseudoRandom` restored from each pre-state snapshot's `rng`. The `hashed_seed` is checked equal. Rust's edition and its `aura` stream value after the roll must equal 42404f6's | **0 mismatches** over 11,420 executions (1,368 states) |
| A3 negative control | The oracle on streams advanced by one roll disagrees with the right one somewhere | pass |
| A1 negative control | With `AURA_EXPAND = False` an 8-card held Aura is one untargeted entry | pass |
| A2 | All editioned: no Aura entry of any shape. First card editioned: entries for the others, none for `(0,)` | pass |
| No dealt hand | Aura held in the shop, at blind select, or in a Buffoon/Celestial pack: no entry (Lua `can_use` card.lua:1544-1545 needs one highlighted hand card) | pass |
| Capacity | Every Aura state x 4 configs: `len(table) <= slots`, the mask length equals the slot count, and the mask has one True per table entry. Each Aura gets exactly one entry per editionless card whenever the uncut expanded table fits the slot count; otherwise the table is cut to exactly the slot count | fits 1,187 / 1,220 / 1,220 / 1,220 (b218_a500 / b218_a640 / b200_a500 / b200_a640); cut 179 / 146 / 146 / 146. The cuts are all `held:c_aura+c_star_hand12` (146 per config) plus `held:c_aura+c_magician_hand10` at b218_a500 (33) |
| A4, table side | Pack opening, b218_a500: the expanded `PickPackCard` entries begin at 42404f6's single entry, the table equals `aura_expected` (exact shift), and the length grows by n - 1 per Aura | 756 states, 6,266 expanded entries. **Last expanded index at most 24, so every expanded entry lies within `N_ROWS` = 32** (652 states with entries, 104 with none). Tables over the 32-row cap: 224 on 42404f6, 236 with the expansion, so 12 states go over the cap only because of it. Row content is Stage 3 (Q-R4) |

Sources: Rust `consumables.rs:106-107` (queues `hand::aura`), `consumables/hand.rs:197-201`
(`poll_edition("aura", 1.0, true, true)` on the highlighted card), `can_use` `consumables.rs:241-249`, targets
`jackdaw-env/src/action.rs:310-313` (held) and `:317-324` (pack). Lua: card.lua:1191-1198 (use), game.lua:575 (centre,
`config = {}`).

Facts the build found:
- **A pack can hold two Auras** (12 states). Both are expanded. When the pack closes after one pick, the second Aura
  goes with it.
- **The hand returns to the deck when a pack closes.** 3,060 of 3,076 Arcana picks and every Spectral pick end in the
  shop. The target's new edition is found in the deck. Jumbo and mega Arcana packs (16 picks) stay open.
- **`cost`/`sell_cost` change with the edition.** Transferred playing cards carry cost 0 (the converter ignores
  hand and deck costs, `test_rs_support.IGNORE`, field audit A6), and `set_cost` then writes a new value. The values
  3/1, 4/2 and 6/3 fit Lua's `set_cost` if a playing card's `base_cost` is 1 and inflation and discount are 0. That
  is an inference: those fields were not checked.
- **A held Aura can get the whole-table cut at b218_a500.** In 179 states (12 cards with Star, 10 with Magician)
  the table runs over the slot count and the cut keeps a sorted subset of the Aura entries. This is the
  `aura_budget` class of `test_rs_tables`.

### Step 5 (`test_rs_scripts.py`)

| Test | Result |
|---|---|
| `run_panel` (random policy, `default_rng(seed)` per seed, one call per seed) on 710001-710005: this branch vs the frozen checkout's `evaluate.run_panel` in `py-42404f6` | **Equal on all 5 seeds**: blinds, ante, win, length, dead ends, and the whole action-index sequence. **Weak check**: random play loses the first blind, so the 5 games are 7-10 steps (42 in total), 0 blinds beaten, and no shop is reached. Per-seed data: `out_456/run_panel_both.json.gz` |
| seeds off the panel | pass |
| `sim_smoke.py 0.5` prints `jackdaw 0.2.3` and one `compat env` line (with `max_free_moves=None`, `on_refusal=raise`) and one `fast path` line (`max_free_moves=10`, `on_refusal=truncate`), each with steps/s | pass (seen failing first: old script) |
| `sim_smoke.measure` on an emptied table ends the episode and counts a dead end | pass (seen failing first: no `measure`) |
| `jackdaw_version() == "0.2.3"`, `engine_label() == "jackdaw 0.2.3 (ACTION_VERSION 2)"`; control: `reevaluate.jackdaw_commit()` raises `KeyError` on the wheel | pass |
| `run_dir` under `tmp_path`: `<root>/jackdaw_0.2.3/<name>/` created; a second call raises `FileExistsError` (exclusive `mkdir`); `""`, `.`, `..`, `a/b`, `../x` raise `ValueError` | pass |
| `train_ppo_baseline.py` calls `run_dir(args.run_name)`, and the old path line is gone (a source check, not a run) | pass |

Test-first: the sim_smoke tests were seen failing before the rewrite. I wrote `run_dir`, the version helpers and the
`evaluate.py` label before their tests, so those tests were not seen failing. Their controls are the
`FileExistsError`/`ValueError` cases and the `jackdaw_commit` `KeyError`.

Acceptance, `sim_smoke.py 5` in `py-rust023` (core 5; smoke only, not the step 8 protocol;
`out_456/sim_smoke_5.txt`): compat env 9,338 steps/s (5,130 episodes, 9.1 steps/episode), fast path
51,865 steps/s (28,201 episodes). The bare base env's random play includes idle moves and ends at Ante 1. `evaluate.py
--seeds 3 --seed-offset 710501` runs and prints the engine line (`out_456/evaluate_710501.txt`). Nothing parses `evaluate.py`'s stdout. Its importers
(`record_teacher.py`, `paired_panel.py`, `lookahead_shop_panel.py` and others) use only `make_env`, which is unchanged.

### Step 6, Sixth Sense debuffed six (`test_rs_sixth_sense.py`)

| Test | Result |
|---|---|
| The Club, The Pillar, Verdant Leaf: the transferred pre-state on Rust has the six of clubs `debuff=True`, `hands_played` 0, Sixth Sense the only joker, no consumables | pass (x3) |
| 42404f6 (fixture `py_result`): the six survives, no Spectral. Rust: the six's `sort_id` is gone from every area of `to_dict()`, and one Spectral is in `consumables` | pass (x3) |
| Equal on both engines: chips 5, phase `selecting_hand`, ante 1, blind on deck `Boss`, not won | pass (x3) |
| Control (six not debuffed, Small blind): both destroy it and make `c_grim`. Chips 11, phase, ante and blind on deck are equal | pass |
| The Spectral Rust makes for each debuffed six is `c_grim` too (the same `sixth` stream as the control) | pass |
| Reproducer: `fixtures_py.py` rerun in `py-42404f6` to `tmp_path` gives the four `sixth_sense_*` records exactly equal to the stored ones | pass |

**Rule-fix candidate for the Stage 1 gate (Q-R7), not admitted here.** Vanilla Lua 1.0.1o: Sixth Sense's
`destroying_card` branch, `card.lua:2603-2604`, tests one card, `get_id() == 6` and `hands_played == 0`. It has no
debuff test, and `Card:get_id` (card.lua:957-962) has none either. The caller `functions/state_events.lua:951-958`
asks every joker about every scoring card and tests debuff only for Glass (:961). The Spectral comes from
`create_card('Spectral', ..., 'sixth')`, card.lua:2605-2611. Rust 0.2.3 does the same: `scoring.rs:586-602` (the
`DestroyingCard` loop) and `joker/batch_d.rs:387-405` (`sixth_sense`) have no debuff test. 42404f6:
`engine/scoring.py:931-933`, `for sc in scoring_cards: if sc.debuff: continue`, skips the debuffed six. The
transferred-state reproducer is the three fixtures, made on 42404f6 by `stage1/testdata/fixtures_py.py` (`sixth()`,
:80-108) and converted with the pinned `stage0/convert.py`. Effect: the six leaves the deck and a Spectral is made.
The score is unchanged. Reach: live game flow only (`stage0.md:169`).

## Commands

```
cd <worktree>
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 5 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q \
  tests/test_rs_*.py tests/test_fast_enumeration.py                                  # 79 passed, 147 s
JRU_AURA_STATES=all JRU_OUT=/tmp/jru/stage1_build/aura_full OMP_NUM_THREADS=1 taskset -c 5 \
  ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q tests/test_rs_aura.py           # 7 passed, 136 s, the full sweep
OMP_NUM_THREADS=1 taskset -c 5 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q tests/test_rs_sixth_sense.py  # the reproducer
OMP_NUM_THREADS=1 taskset -c 5 ~/.cache/jdvenvs/py-rust023/bin/python scripts/sim_smoke.py 5
OMP_NUM_THREADS=1 taskset -c 5 ~/.cache/jdvenvs/py-rust023/bin/python scripts/evaluate.py --seeds 3 --seed-offset 710501
```
New environment variables: `JRU_AURA_STATES` (default 2, `all`), `JRU_PY42` (the 42404f6 interpreter), `JRU_FROZEN`
(the frozen checkout).

## Open issues

1. **The run_panel lockstep is shallow.** The brief's random policy on 5 seeds plays 42 steps and never beats a blind
   or reaches a shop. The deep lockstep is still P1/T (step 7). A run_panel comparison with more seeds or a greedy
   policy would add depth; that is the coordinator's choice.
2. **`train_ppo_baseline.py` still cannot run on the wheel.** `run_manifest()` calls `reevaluate.jackdaw_commit()`,
   which raises `KeyError: 'vcs_info'` (shown by the control test). The manifest is a Stage 4 item, and the brief
   allowed only the run-path line.
3. **`run_dir` changes two behaviours.** Reusing a run name now fails: before, `mkdir(exist_ok=True)` wrote into the
   old folder. Readers of `runs/<name>/` (`evaluate.py --model` paths, `scripts/sync_machines.sh`, the tests that load
   `runs/run07_s1`, `runs/ft01_s1`, `runs/shop01b_s1`) do not know the `jackdaw_0.2.3/` level. They read 42404f6
   models, which is right until Stage 4.
4. **The A4 row content** (`shop_view.describe` on the expanded rows, the head cap) is Stage 3. `shop_view.py` reads
   `raw_state`, so it cannot run on 0.2.3 yet.
5. **The Aura execution checks the playing cards only.** Jokers, dollars and the rest of the state were not
   compared. The other playing-card fields equal every `CardView` field, `ability` included.
6. **The Aura oracle is 42404f6's `poll_edition`, not Lua itself.** I read its code against
   `common_events.lua:2055-2067`, and they match. `guaranteed` sets rate 1 and mod 25 (`card_utils.py:72-74`), so
   the thresholds are polychrome > 0.85, holo > 0.5 and foil > 0, and `no_neg` skips Negative. Lua's guaranteed
   branch has the same thresholds. The stream (`PseudoRandom.seed`/`random`) is 42404f6's port of `pseudoseed`.
7. Steps 7 (T classification), 8 (speed table) and 9 (report) are not done. The notes_23 open items 1-3 are still
   open (the classify helper's work).
