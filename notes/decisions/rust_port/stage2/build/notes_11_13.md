# Stage 2 build, steps 11-13: T for the hand-feature stacks, C in play, speed table

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_11_13.md`). Worktree HEAD b14540b (b601b88 plus the brief),
with the other helper's uncommitted edits in the tree (listed in `/tmp/jru/stage2_1113/COMMIT_mac.txt`, also the Mac's
`~/jru/port/COMMIT`). Linux: one core (`taskset -c 5`, `OMP_NUM_THREADS=1`), one process at a time, except the
background step 13 run, which ran alone on core 5. Mac: 6 processes for C, then one process at a time for its speed
column. No commit, push, install, training, sub-agent or `data/` write. Advisor: the built-in advisor tool (Fable),
before the build and at close-out. Not touched: every existing file under `scripts/`, `tests/`, `tests/parity/`.

Seeds. T: 760001-760030. C: 761001-761300. Speed resets: 762001 up to the `last_seed` of each row (at most 764264).
`t11/check_seeds_1113.py` on every T and C file (record seeds plus each snapshot's `rng.seed` and `run.seed`): 0
panel or pilot seeds, 0 outside 760001-769999; its `--control` (planted 100005) exits 1. The speed harness asserts every
reset seed. The game seed string in a seeded reset is the bare number (`"760001"`): the env prefixes (`T2`, `C2`,
`BENCH`) only name unseeded resets.

Checkpoints. `runs/run07_s1/final.zip` and `runs/run10_s1/final.zip` were copied to `/tmp/jru/stage2_1113/ckpt/` (sha256
`252968ae...` and `668c6fcb...`, equal to the sources) and to the Mac. Only `MaskablePPO.load(..., device="cpu")` and
`predict` ran. Loading asserts that the model's observation and action spaces equal the env's.

## Result

| Step | Result |
|---|---|
| 11, T (120 tapes, 4 stacks x 30 seeds) | 2,972 steps replayed, **2,689 gated**, 1,267 of them in hand play. Every Stage 2 key bit-equal on every gated step except one state: `K2_facedown_outside_hand_play`, a port gap (not a rule fix, not admitted; open issue 1, coordinator decision). Masks, generator, phase, memo, base observation (`global` included, out of round too), reward, flags, run/* and score/* info: 0 mismatches on gated steps (score/* info present on 918 of them). **Deck order equal on every gated step** (2,689 / 2,689 by fronts in list order). 42 events in 37 tapes, **all labelled, 0 unexplained** (allowlist, strict both ways). 0 `not_ported` |
| 12, C (6 configs x 300 games) | **`score/mismatch_unexplained` 0** in all 1,800 games (14,464 checked plays). **0 dead ends, 0 refusals, 0 `not_ported`.** Linux reran 30 games per config: **30 / 30 identical** in all six, including the two checkpoint drivers (the decompressed bytes of the records are equal; the gzip bytes differ only because the writers flush per game and the Mac files hold 300 games) |
| Tests | `tests/test_rs_t2_replay.py` 6 passed (59 s); `tests/test_rs_c2_inplay.py` 17 passed (batch acceptance per config, Linux = Mac, a planted-mismatch control, a live B smoke per env). Full suite `JRU_P1_STRICT=1 tests/test_rs_*.py` (with the t2 file, before the c2 file was written): **369 passed, 0 failed, 0 skipped**, 828 s on core 5, the other helper's working-tree edits included |
| 13, speed (not a gate) | **0.2.3 is slower than 42404f6 on every hand-feature row**: see the table in step 13. The plain env is 2.5x faster (Stage 1), so the cost sits in the ported Stage 2 code |

## Step 11: T for the four hand-feature stacks

### What was built

- `t11/t11_py.py` (py-42404f6, frozen checkout). Fixed tapes through the frozen `evaluate.make_env` stacks:
  - `lf`: `hand_features=True` (legacy features, no menu), 500 actions;
  - `lm`: `scored_menu=True`, 500;
  - `ho`: `honest_menu=True` (run07's env), 500;
  - `dm`: `honest_menu=True, discard_menu=True, actions=640` (run10's env).
  - Policy (in the header of every tape), `random.Random("T2P_<seed>_<stack>")`: in hand play, half the time a greedy
    play (the argmax of `menu` on lm/ho/dm, the frozen `best_play` on lf); otherwise Stage 1's deep-tape policy
    (`stage1/classify/tapes_deep_py.py`: cheapest joker buy, native_py type weights, greedy PlayHand, first five
    outside it for Discard). Skips and sells are kept (weight 1), so a skip with an Orbital Tag could occur.
  - Per step: every observation key, shapes, table, both masks, the table generator, reward, flags, run/* and score/*
    info, the memo, `last_score_total`, golden_py's per-combo `answers` in hand play and, on dm, the discard menu's
    intermediates (`discard_py.instrumented`, checked equal to the observation). The walk sidecar holds the converted
    state (the Stage 2 converter with the run history, `exporter.Tracker` through `hook_wrapper_step`). Every extra
    computation ran under `exporter.Guard`.
  - The tapes were recorded on Linux (75 s for all 120), so the Mac was not needed for this step.
  - Converter at recording time: `tests/parity/convert.py` sha256 `b01ec37a...` (the working-tree copy with the other
    helper's edits), `exporter.py` `bafec3ac...`. Both were unchanged at replay time (checked).
- `t11/t11_rs.py` (py-rust023): the replay. It reuses Stage 1's harness unchanged (`test_rs_support.matched_diff`,
  `classify_diff`, `test_rs_p1_replay.aura_map`, `rng_state`) and adds:
  - **Stage 2 keys on gated steps.** A key that differs on a gated step is classified by the steps 6-8 A gates on the
    same record (`test_rs_feat_support.legacy_record` / `honest_record`; for the discard keys `MenuLog` +
    `compare_log` + `classify_log`). If the transferred state does not reproduce the native difference, the key is
    unexplained.
  - **Deck order every step:** `ORDER:deck` or a `MOVE:` into or out of the deck from matched_diff, and the deck's
    fronts in list order (pending bottom first) compared directly.
  - **Two harness corrections to Stage 1's diff**, local to `t11_rs.state_diff`, `test_rs_support` not edited:
    1. `pack.dealt` holds absolute sort ids that `norm_ids` does not renumber. In an Arcana pack (760002 ho t=46) both
       sides held the same 8 cards (same fronts, same ranks: [6, 8, 18, 20, 25, 35, 40, 46]) with ids 19 vs 20. Both
       sides are now ranked first, as `gen_classes.py`'s `norm` does. Stage 1's tapes never showed this path.
    2. `couponed` on an owned joker or consumable is a new **unread** class, `couponed_owned_unread`:
       - Rust v0.2.3 `card.rs:871` reads it only with `ctx.in_shop`, as Lua `card.lua:383` does (shop areas only;
         Lua never clears it);
       - 42404f6 pops it at a Gift Card or Egg `set_cost` (`py:engine/game.py:2025, 2042`);
       - seen on 760029 dm (Gift Card bought free with a Coupon Tag, then its round-end bump): the costs were equal on
         both sides, and only the flag differed.
  - **One key class**, `K2_facedown_outside_hand_play` (open issue 1).
- `t11/label_t2.py`: Stage 1's `label_events.py`, imported unchanged, plus four rules for cases Stage 1's tapes never
  reached:
  - `couponed_owned_unread` (above);
  - `G182_todo_payout_42404f6`: Stage 1's payout rule mirrored. The played hand is 42404f6's To Do hand, so 42404f6
    pays $4 and Rust does not;
  - `G26_edition_reprice` and `G27_ecto_minus`: after Ectoplasm, with the same evidence rows as `notes_9_10.md`.
- `t11/allowlist_t2.json`: the 42 hand-checked events (tape -> t, kind, signature, label).
- `tests/test_rs_t2_replay.py` (6 tests, 59 s on one core):
  - the gate;
  - the allowlist, strict both ways;
  - four controls, each of which must fail detection when the record is changed:
    - a menu value raised by 0.5 on lm must be unexplained;
    - a `menu_discard_ratio` value raised on dm must be unexplained;
    - honest `hand_summary[59]` raised must be unexplained (the K2 class takes only [60] outside hand play);
    - two deck cards swapped in a 42404f6 state must give an `ORDER:deck` event and one fewer equal-fronts step.

  All pass.

### T table

| | lf | lm | ho (run07) | dm (run10, 640) | all |
|---|---:|---:|---:|---:|---:|
| tapes | 30 | 30 | 30 | 30 | 120 |
| steps replayed / gated | 740 / 684 | 692 / 676 | 808 / 694 | 732 / 635 | 2,972 / 2,689 |
| gated hand-play steps | 322 | 328 | 318 | 299 | 1,267 |
| `hand_summary` equal on gated steps | 684 | 676 | 694 | 634 (+1 K2) | 2,688 |
| `menu` equal | n/a | 676 | 694 | 635 | 2,005 |
| `menu_high`, `menu_hidden` equal | n/a | n/a | 694 | 635 | 1,329 |
| `menu_discard`, `menu_discard_ratio` equal | n/a | n/a | n/a | 635 | 635 |
| gated mismatches (mask, base mask, generator, phase, memo, reward, flags, run/*, score/*) | 0 | 0 | 0 | 0 | 0 |
| base observation, unexplained columns | 0 | 0 | 0 | 0 | 0 |
| deck fronts equal: all steps / gated steps | 728 / 684 | 680 / 676 | 800 / 694 | 728 / 635 | 2,936 / 2,689 |
| tapes with a divergence / events | 11 / 14 | 9 / 10 | 11 / 11 | 6 / 7 | 37 / 42 |
| first divergence step (median) | 15 | 16 | 14 | 10.5 | |
| max Ante / blinds beaten | 4 / 8 | 4 / 9 | 3 / 7 | 4 / 11 | |
| table differences (all on ungated steps) | 0 | 1 (760028 t=11, after G37) | 0 | 0 | 1 |
| Aura steps mapped / stops | 0 | 0 | 1 / 0 | 0 | 1 / 0 |
| `in_stretch_new` (reported) | 3 | 0 | 2 | 1 | 6 |
| `not_ported` | 0 | 0 | 0 | 0 | 0 |

The key counts within a stack are equal because every gated step compares every key of that stack.

### Events by label (42, 0 unexplained)

| Label | Count | Kind |
|---|---:|---|
| G38 Standard pick (`ORDER:deck` after a Standard pick) | 12 | Stage 1 rule fix |
| G182 To Do List hand | 9 | Stage 1 rule fix (obs-only class) |
| G182 payout, 42404f6 side (760024 lf t=10, lm t=11: Pair is 42404f6's To Do hand, $5 vs $1) | 2 | consequence of G182 |
| G50 suit tiebreak (Sun, World, Moon, Death) | 8 | Stage 1 rule fix |
| G41 `boss_rerolled` (after SkipBlind) | 7 | Stage 1, unread |
| G57 The Hook discard order | 4 | Stage 1 rule fix |
| G37 hand grows and draws (Stuntman sold in hand play) | 1 | Stage 1 rule fix |
| G265 lost round's events (`hand_size` at game over) | 1 | Stage 1 rule fix |
| G26 edition repricing + G27 `ecto_minus` (760029 ho t=20: Ectoplasm on a Castle, cost 6 vs 11, `ecto_minus` 1 vs 2) | 1 | step 9 candidates (G26 proposed for admission; G27 an owner question in notes_9_10) |
| `couponed_owned_unread` (760029 dm t=11, and with a G50 onset at t=15) | 2 | new, unread (above) |

Every label was checked against its paths and the 42404f6 context (`/tmp/jru/stage2_1113/t11_out/labels.md`). The four
Stage 2 rules each fired only on the cases named above.

### Stage 2 candidate classes, G40 and the out-of-round `global` in T

- The honest and run10 stacks compared `global` natively on every gated step, out of round too (shop, blind select,
  round eval, pack opening): 0 unexplained columns. This is the native check notes_678 open issue 2 asked for. The
  `obs_compat_installed` class of the transferred A gate does not appear in native play.

- No Stage 2 scoring class appeared on a gated step: every key equal, except the one K2 case.
- `dna_held_copy`, `red_seal_held`, `ox_matador`, `crimson_stencil` and `dollar_buffer` did not occur on the tapes.
- G26 and G27 occurred once, as a state divergence (above).
- **G40 was not reached**: 46 SkipBlinds in the tapes, none on a blind tagged `tag_orbital`.

## Step 12: C in play (300 games per config)

`c12/c12_run.py` (py-rust023), this worktree's `evaluate.make_env` with seed_prefix `C2`. The score check is the
HandSummaryWrapper's own counters, the same ones `evaluate.run_panel` sums.

- **Driver B:** the `test_score_check` policy, per game `default_rng(seed)`: `argmax(menu) if menu.any() and rng.random() < 0.5
  else rng.choice(legal)`.
  - **Deviation on lf:** the legacy-features env has no `menu` key, so B takes the argmax of the legacy scored menu
    built from the same scoring pass (`compute_menu` over `score_structural`), that is, the best-scoring combo's slot.
    The observation is unchanged.
- **Driver D:** run07_s1 on ho and run10_s1 on dm, deterministic `predict`, torch 1 thread.
- The Mac ran the six configs as six processes, each over 761001-761300 from a fresh process (`c12/mac_c12.sh`; Mac
  commit as above). Linux reran 761001-761030 per config (`c12/linux_c12.sh`).

| | lf B | lm B | ho B | dm B | ho D (run07_s1) | dm D (run10_s1) |
|---|---:|---:|---:|---:|---:|---:|
| games / ends | 300 terminated | 300 | 300 | 300 | 300 | 300 |
| refusals / dead ends / `not_ported` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| score checks | 1,034 | 1,034 | 1,034 | 1,034 | 5,430 | 4,898 |
| matches | 1,033 | 1,033 | 1,034 | 1,034 | 5,414 | 4,882 |
| mismatch random / view | 0 / 1 | 0 / 1 | 0 / 0 | 0 / 0 | 0 / 16 | 0 / 16 |
| **mismatch unexplained** | **0** | **0** | **0** | **0** | **0** | **0** |
| reasons on checked plays (count) | the_hook 47, hands_left 3, random 1 | same | the_hook 47, hidden 1 | same | the_hook 113, hidden 107 | the_hook 119, hidden 121 |
| Ante reached (Ante: games) | 1: 286, 2: 14 | same | same | same | 1: 22, 2: 67, 3: 80, 4: 99, 5: 31, 6: 1 | 1: 23, 2: 67, 3: 91, 4: 89, 5: 29, 6: 1 |
| blinds beaten, mean / max | 0.41 / 3 | same | same | same | 7.93 / 17 | 7.88 / 16 |
| wins | 0 | 0 | 0 | 0 | 0 | 0 |
| Linux 30 vs Mac first 30 | 30 / 30 identical | 30 / 30 | 30 / 30 | 30 / 30 | 30 / 30 | 30 / 30 |

"Reasons" counts every checked play whose `score/last` carried a reason, matched or not. A play counts as a mismatch
only outside the bounds (honest) or off the prediction (legacy).

**The four B configs played the same 300 games** (same steps, checks, Antes and class counts). In Ante 1 with no jokers,
the legacy menu argmax and the honest low-bound argmax pick the same combo, and the random half draws from the same
per-game generator. So B adds env coverage, not game coverage. Its games reach Ante 2 at most.

**Candidate rule-fix classes in play** (counts of trigger events; definitions in `c12_run.py`'s docstring):

| Class | B (each env, same games) | ho D | dm D |
|---|---:|---:|---:|
| G26: Wheel uses (editions landed) / Aura / Ectoplasm / Hex | 0 | 11 (2) / 3 / 0 / 0 | 12 (1) / 0 / 2 / 1 |
| G23 Wheel with Oops! All 6s held | 0 | 0 | 0 |
| G27 second Ectoplasm in a game | 0 | 0 | 0 |
| G40 SkipBlind with an Orbital Tag (all skips) | 0 (266 skips) | 0 (0 skips) | 0 (0 skips) |
| `dna_held_copy` (one-card first hand with DNA) | 1 | 0 | 0 |
| `red_seal_held` / Mime: held Red seal or Mime (with Reserved Parking) | 0 | 62 (4) | 46 (0) |
| `ox_matador` (The Ox, most played hand) | 0 | 0 (The Ox never met) | 0 |
| `crimson_stencil` | 0 | 0 (Crimson Heart never met: max Ante 6) | 0 |
| the_hook / hidden (reasons) | 47 / 1 | 113 / 107 | 119 / 121 |

Bosses met under D: 21 of the 23 non-final bosses on each driver (no The Ox, The Serpent). With 0 unexplained
mismatches, every candidate case that occurred kept the engine's score inside the menu's bounds (honest) or explained
(legacy). The checkpoints never skip a blind, so C cannot reach G40. Its native reproducer stays with the other
helper's `test_rs_rulefix_g40_native.py`.

## Step 13: speed table (not a gate)

**Verdict: on random play the 0.2.3 hand-feature stacks run at about a quarter of 42404f6's speed** (0.19x-0.25x). The
plain env was 2.5x faster than 42404f6 (Stage 1), so the cost is in the ported Stage 2 code, not in the engine.

`speed13/bench_speed2.py` is a copy of Stage 1's `bench_speed.py`, with each checkout's own `evaluate.make_env(max_steps=600,
seed_prefix="BENCH", full_combos=True, ...)`.
- Protocol: random legal play, `default_rng(0)` actions, 20,000 steps, one process, no network, 3 repeats with the six
  rows interleaved.
- Linux: core 5 alone. Mac: one process at a time.
- The engine is labelled from package metadata (`jackdaw 0.1.0 (42404f6)` / `jackdaw 0.2.3`).
- Reset seeds run 762001-764264, each one asserted (and `check_seeds_1113.py` on every speed row: 0 violations). `machine.py`: Linux x86_64, 8 cores (16 threads), 14.5 GB, 9.1 GB
  available; Mac M5 Pro (Darwin arm64), 15 cores, 24 GB, 8.7 GB available.

| Row | Slots / budget | Linux 42404f6 | Linux 0.2.3 | 0.2.3 / 42404f6 | Mac 42404f6 | Mac 0.2.3 | 0.2.3 / 42404f6 |
|---|---|---:|---:|---:|---:|---:|---:|
| run07 env (honest menu) | 500 / 218 | 1,067 [677-1,075] | 271 [259-271] | 0.25 | 1,833 [1,831-1,843] | 416 [416-417] | 0.23 |
| run10 env (discard menu) | 640 / 218 | 158 [158-159] | 34.5 [34.3-34.7] | 0.22 | 276 [275-278] | 52.2 [52.1-53.0] | 0.19 |
| legacy scored menu | 500 / 218 | 1,122 [1,117-1,123] | 273 [270-275] | 0.24 | 1,928 [1,913-1,934] | 424 [418-424] | 0.22 |

The table gives steps/s as the median of 3 repeats, with the range in brackets. Every row on both engines and both
machines: 2,263 episodes, 8.84 steps per episode, 15,705 hand-play steps, the same trajectory hash `2ab254dacbca`, 0
truncations, 0 dead ends, 0 wins. Linux run07 42404f6 repeat 1 (677) is low. It ran first, while the other helper's pytest ran on core 4
(`load_before.txt`, load 2.0); that is the likely cause, not a measured one: a process on another core should not slow
a `taskset` job unless it shares the hyperthread sibling or the clock. Repeats 2-3 give 1,067 and 1,075, and the median
is unaffected.

**Cost per decision** (cost runs, 5,000 steps, not used for steps/s; per hand-play call, the calls made for the 3,942
hand-play states). The board label comes from Rust's `Scorer(live, view="honest").deterministic`. Both engines played
the same trajectory, so 42404f6's calls are labelled by call order.

| Function, hand-play calls | Linux 42404f6 median / p90 ms | Linux 0.2.3 | Mac 42404f6 | Mac 0.2.3 |
|---|---|---|---|---|
| `score_bounds`, deterministic boards (3,940) | 0.60 / 0.95 | 3.08 / 3.23 | 0.34 / 0.56 | 2.02 / 2.06 |
| `score_bounds`, random boards (2) | 0.76 / 0.99 | 13.3 / 15.0 | 0.45 / 0.60 | 8.6 / 9.7 |
| `compute_discard_menu`, deterministic (3,940) | 6.7 / 17.5 | 19.3 / 87.5 | 3.8 / 9.9 | 12.5 / 57.0 |
| `compute_discard_menu`, random (2) | 10.1 / 18.2 | 114 / 206 | 5.4 / 9.8 | 73 / 131 |
| `score_structural` (legacy), deterministic (3,940) | 0.57 / 0.90 | 3.06 / 3.22 | 0.33 / 0.54 | 1.98 / 2.03 |

Outside hand play both functions return at once (median 0.002 ms over all 5,568 calls). Random boards are almost
absent in random Ante 1 play (2 states), so the random-board row is two calls only. A random-board cost needs
boards with jokers, for example the C checkpoint games or the 2.1 golden states.

### Benchmark checklist

1. **Limiter.** cProfile of the 0.2.3 run07 env (`speed13/profile_rs_run07.txt`, 3,000 steps, not used for the table):
   - about 75% of the time is the snapshot JSON codec in `jackdaw/core/game.py` (`_from_json` 8.3 s, `_to_json` 5.0 s
     of 23.1 s), plus `replace_state` 1.7 s and `snapshot` 1.5 s;
   - one `to_dict`, one `replace_state` and about 8 JSON views per hand-play decision: the Scorer's one board plus the
     views (`last_score` per trial, `deck`, `hand`, `blind`). **Corrected in follow-up 1**: this line first said "about
     10 `to_dict` decodes"; that count was the `_from_json` calls, which views share with `to_dict`. It is not the
     engine step (`Game.step` 0.085 s);
   - 42404f6 scores on its own Python objects with no codec.
2. **Tuning.** Both sides run the same factory arguments, wrapper, slots, budget, reset seeds and action stream, and
   play the same trajectory. Not tuned: the port has no faster scoring route yet (see the routes below). This is
   the port as built, not a best case.
3. **Limits.** The arithmetic holds:
   - Rust run07 at 271 steps/s is 3.7 ms per step. `score_bounds` takes 3.08 ms on 79% of the steps (2.4 ms); Stage
     1's compat env adds 0.14 ms; the rest is the features' `Game.deck` read and the menus;
   - run10 adds `compute_discard_menu`: a mean of 32.8 ms per hand-play call on Linux (6.95 ms on 42404f6). 0.79 x 32.8 + 3.7 is about 30 ms per step, or 33 steps/s, against 34.5 measured.
4. **Errors.** 36 timed runs plus 12 cost runs: 0 truncations, 0 dead ends, 0 empty masks.
5. **Reproduces.**
   - Spread of 3 repeats: 1% or less on every row except the Linux run07 42404f6 repeat 1 outlier (explained above).
   - Trajectory hashes are identical across repeats, engines and machines.
   - Three repeats, not five: the brief's protocol (median of 3). Linux load stayed 1.1-1.3 during the repeats
     (`load_rep*.txt`); the Mac's Spotlight indexer ran during repeat 1 (`mac_load.txt`), and its spread is still
     under 1%.
6. **Matters.** Yes, this is the number for Stage 3 and training planning.
   - Training wall time is bound by the env when the network is small: run07's env at about a quarter of 42404f6's
     speed would slow a 5M-step run07-recipe training by up to about 4x on the env side.
   - Random play stays in Ante 1 (8.8 steps per game, almost no jokers), so trained-policy games with jokers and shops
     will have other ratios: more random boards (13 ms vs 0.8 ms per `score_bounds` call on Linux) and more shop
     steps (no Stage 2 cost).
7. **Happened.**
   - Episodes and steps per episode are equal on both engines.
   - Hand-play steps 15,705 / 20,000 on both.
   - The cost runs counted 5,568 `score_bounds` calls (one per observation) on both engines, so the feature code ran
     inside the measured region.

**Optimisation routes** (listed only; none built, each needs its own bit-equality proof against the step 6-8 A gates and
this step's T):
- one live `to_dict` per decision shared by the discard menu's Scorers (today about 12.7 per hand-play state on run10; 1 on run07, as designed; follow-up 1);
- `Game.clone()` plus `debug_set` on the clone instead of a dict edit and `replace_state`;
- for the discard menu: one swap board per keep-set, refilled per draw (`replace_state` of the hand part only), instead
  of a Scorer per drawn hand;
- a cheaper codec path: dicts without the canon JSON round trip, if upstream exposes one.

## Commands

```bash
W=~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade; B=$W/notes/decisions/rust_port/stage2/build; D=/tmp/jru/stage2_1113
P="taskset -c 5 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-42404f6/bin/python -I"
R="taskset -c 5 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-rust023/bin/python"
# step 11
$P $B/t11/t11_py.py $D/t11 760001 760030                                       # 75 s, 240 files
$R $B/t11/t11_rs.py $D/t11 $D/t11_out/t11_replay.json                         # 60 s
python3 $B/t11/label_t2.py $D/t11_out/labels $D/t11_out/t11_replay.json $D/t11  # 42 events, 0 unexplained
JRU_T2_TAPES=$D/t11 $R -m pytest -q -p no:cacheprovider tests/test_rs_t2_replay.py   # 6 passed
python3 $B/t11/check_seeds_1113.py $D/t11/*.jsonl.gz                           # --control exits 1
# step 12 (Mac: rsync scripts tests notes/decisions/rust_port to ~/jru/port, checkpoints to ~/jru/stage2_1113/ckpt)
ssh mac 'cd ~/jru/port && nohup bash notes/decisions/rust_port/stage2/build/c12/mac_c12.sh > ~/jru/stage2_1113/c12.log 2>&1 &'
$B/c12/linux_c12.sh                                                           # 30 games per config, core 5
rsync -a mac:jru/stage2_1113/c12/ $D/c12_mac/
python3 $B/c12/c12_summary.py $D/c12_mac $D/c12_linux > $B/c12/c12_tables.json
# step 13
$B/speed13/run_linux.sh                                  # core 5; linux.jsonl, linux_cost.jsonl, load_*.txt, machine.txt
ssh mac 'cd ~/jru/port/notes/decisions/rust_port/stage2/build/speed13 && nohup ./run_mac.sh > ~/jru/stage2_1113/speed13_mac.log 2>&1 &'
python3 $B/speed13/speed_table.py $B/speed13/linux.jsonl $B/speed13/mac.jsonl $D/speed13 $D/speed13_mac > $B/speed13/speed_table.json
```

Data: `/tmp/jru/stage2_1113/` (tmpfs; regenerate with the commands), `manifest.tsv` there (sha256 of every file).
Small outputs in this folder: `t11/allowlist_t2.json`, `c12/c12_tables.json`, `speed13/*.jsonl`, `speed13/speed_table.json`,
`speed13/load_*.txt`, `speed13/machine.txt`.

## Open issues

1. **`K2_facedown_outside_hand_play` reached in native play (notes_678 open issue 4).**
   - The case: 760014 dm t=75, at game over under The Fish, with 7 face-down cards in hand. 42404f6's honest
     `hand_summary[60]` (the face-down fraction) is 0.875 and Rust's is 0. Only [60] differs.
   - The cause: outside hand play the port's `StateCache` has no hand (Stage 1 rule K2), while 42404f6 read
     `raw["hand"]` in every phase.
   - It is a port difference, not a rule fix. Today it is reached only on terminal observations, which no policy acts
     on, but it is the same observation key.
   - Classified in T under its own name (the control shows it takes nothing else); not admitted. Coordinator decision:
     - read the hand for the face-down count outside hand play (one `Game.hand` read at game over and in pack opening,
       a K2 exception like the Aura one);
     - or accept and document it.
2. **The step 11 harness carries two local corrections to Stage 1's diff** (`pack.dealt` ranks; `couponed_owned_unread`).
   They live in `t11_rs.state_diff`, because `tests/test_rs_support.py` is outside this brief. Moving them into
   `test_rs_support` (the `CLASSES` list and `norm_ids`) is for the coordinator, with a re-run of Stage 1's strict
   replay.
3. **Depth.** T reaches Ante 4 at most (median first divergence about step 14). C's checkpoint drivers reach Ante 6,
   and B stays in Ante 1-2.
   - Not met in play: G23, G27, G40, `ox_matador`, `crimson_stencil` (Ante 8), The Ox and The Serpent.
   - Their evidence stays the step 9 transferred reproducers and fixtures.
4. **B is one game set** across the four envs (above). If the council wants C coverage per env, B's random half could
   draw from an env-salted generator. That would be a change of policy, so it was not made here.
5. **G182 payout in the 42404f6 direction** is labelled by a mirrored rule. Stage 1's `label_events.py` only knew the
   Rust direction.
6. **Mac vs Linux checkpoint inference agreed on all 60 D games compared.** The action lists are stored per game, in
   case a later batch differs.
7. **Disclosures.**
   - Short utilities ran without `taskset` on other cores, for seconds each:
     - `c12_summary.py`, `check_seeds_1113.py`, `label_t2.py`;
     - `sha256sum` for the manifest;
     - `rsync` and `ssh`.
     Some of them ran while the Linux speed benchmark held core 5. The C reruns and a check script shared core 5 with
     each other, never with a timed run.
   - The step 11 and 12 code came before its tests; the controls in `test_rs_t2_replay.py` and `test_rs_c2_inplay.py`
     each fail detection when the record is changed (checked).
   - The convert.py under test is the working-tree copy with the other helper's uncommitted edits (sha256 above).


## Follow-up 1: to_dict call sites

Coordinator follow-up, HEAD cce519a; a diagnosis only, with no change to `scripts/` or `tests/`. Linux core 5
(`taskset -c 5`, `OMP_NUM_THREADS=1`). Resets 762001-762044.

**Answer: the "about 10 `to_dict` per decision" in step 13 was my misreading of the profile, now corrected above.**
- `jackdaw/core/game.py` uses one decoder, `_from_json`, for both `to_dict` and the JSON views (`Game.hand`, `.deck`,
  `.jokers`, `.blind`, `.last_score`).
- The profile's 24,931 `_from_json` calls are about 1 `to_dict` plus about 9 views per decision.
- On run07's env with a deterministic board, the probe counts exactly **1 `to_dict` and 1 `replace_state` per
  decision**, as plan section 3 designs.
- Extra `to_dict` calls come from two places:
  - the discard menu, one Scorer per drawn hand: 12.7 live decodes per decision;
  - random boards, one stepped-clone read per low-board combo, for `_check_rolls`.

### Probe

`speed13/probe_todict.py` wraps `Game.to_dict`, `Game.from_dict`, `replace_state`, `clone` and `_view` in this
process only.
- **Call site:** the first frame in this worktree's `scripts/`, plus the jackdaw property for a view.
- **Native part:** random play. Each `env.step` is one bucket, attributed to the phase of the state it produces. Hand
  play is split by `Scorer(live, view="honest").deterministic`, computed with the counters off.
- **Random part:** random play reached one random board in 300 hand-play states. So the 2.1 golden honest records were
  installed with the counters off (284 random and 100 deterministic hand-play states), and only the wrapper's
  `_augment` was counted.
- **Outputs:** `speed13/probe_run07.json` and `probe_run10.json`.
- **Overhead:** the probe adds a stack walk to every counted call. The run10 deterministic step measures 45.5 ms here,
  against the bench's derived 36 ms. Shares are reliable; absolute ms are inflated.

Per hand-play decision, on Linux:

| Env, boards (decisions) | Method, call site | Calls / decision | ms / decision | Share | Mark |
|---|---|---:|---:|---:|---|
| run07, deterministic native (299), 4.84 ms | `replace_state`, rust_score.py:525 `_board` | 1.00 | 1.63 | 34% | **needed** (the board build) |
| | `to_dict`, rust_score.py:479 `Scorer.__init__` | 1.00 | 1.35 | 28% | **needed** (the board's one read) |
| | view `deck`, honest_view.py:114 `compute_honest_features` | 1.00 | 0.64 | 13% | **avoidable**: the Scorer's dict already holds `areas.deck`, and `adapt` reads dict cards |
| | `to_dict`, obs_compat.py:197 `_reroll_rule` | 0.15 | 0.20 | 4% | Stage 1's [21] rule (after SelectBlind); could share the Scorer's read in hand play |
| | view `hand`, compat_env.py:212 `hand_view` | 1.00 | 0.18 | 4% | needed (Stage 1's one K2 read, for the table and mask); the Scorer could read it, not the reverse |
| | view `last_score`, rust_score.py:563 `_play` (one per trial) | 4.68 | 0.04 | 1% | needed, cheap |
| | `clone` (trials and board) | 5.7 | 0.02 | <1% | needed |
| | everything else (`blind`, `jokers` views) | 1.5 | 0.02 | <1% | needed, cheap |
| run07, random boards (284 installed), 22.5 ms | `to_dict`, rust_score.py:572 and 569 `_play` (`post = t.to_dict()`) | 4.29 | 8.48 | 38% | needed by `_check_rolls`: it reads `rng.streams` after the play, and 0.2.3 has no `rng` view (`_view("rng")` raises). Avoidable only with a narrower upstream read, or by dropping the fail-closed check (a design change) |
| | `replace_state`, `_board` (low and high boards) | 2.00 | 4.75 | 21% | needed (two boards by design) |
| | `to_dict`, `Scorer.__init__` | 1.00 | 1.99 | 9% | needed |
| | view `deck`, `compute_honest_features` | 1.00 | 0.97 | 4% | avoidable (as above) |
| run10, deterministic native (299), 45.5 ms | `replace_state`, `_board` (one swap board per drawn hand) | 12.70 | 20.78 | 46% | **needed** (one board per drawn hand: the discard menu's design, plan:240-246) |
| | `to_dict`, `Scorer.__init__` | 12.70 | 17.70 | 39% | **1 needed, 11.7 avoidable**: each drawn hand's Scorer decodes the same unchanged live state again |
| | view `deck`, `compute_honest_features` + discard_menu.py:105 | 1.62 | 1.03 | 2% | avoidable (the first Scorer's dict) |
| | view `last_score` (64.6 trials) and `clone` | 77 | 0.81 | 2% | needed, cheap |
| | `to_dict`, `_play` (`_check_rolls`, drawn hands holding a chance card) | 0.19 | 0.25 | 1% | needed by the check (as above) |
| run10, random boards (284 installed), 150.5 ms | `to_dict`, `_play` (`_check_rolls`) | 42.2 | 74.9 | 50% | needed by the check (as above) |
| | `replace_state`, `_board` | 11.78 | 24.89 | 17% | needed |
| | `to_dict`, `Scorer.__init__` | 10.78 | 19.22 | 13% | 1 needed, 9.8 avoidable (as above) |

On installed deterministic run10 states, the `_play` reads are 20.8 per decision: the drawn hands bring chance cards
that the live hand lacked.

Calls that make no decode (checked):
- the card adapter (`rust_view.adapt` over the Scorer's dict cards);
- the deterministic classification (`is_static_deterministic(d)` on the same dict);
- the memo (`DiscardsLeftMemo.before_step` reads the `Game.discards_left` property);
- `from_dict`: 0 calls on these paths, since every board is the same phase, so `replace_state`.

Where a decode's time goes (one hand-play state, 200 repeats, 40 kB snapshot):

| Piece | ms |
|---|---:|
| `to_dict` | 1.26 |
| of which: Rust `snapshot()` | 0.57 |
| of which: `json.loads` | 0.31 |
| of which: `_from_json` | 0.37 |
| `replace_state` | 1.54 |
| of which: `_to_json` | 0.53 |
| of which: `json.dumps` | 0.25 |
| of which: Rust | 0.71 |
| a pickle round trip of the decoded dict (a way to share one decode) | 0.20 |
| `copy.deepcopy` (slower than a fresh decode) | 1.42 |

### Estimate (labelled: an estimate from the probe's shares, not a measurement)

Sharing the avoidable reads within the same design:
- one live `to_dict` per decision, copied per drawn hand by a pickle round trip (0.2 ms instead of 1.3 ms);
- the deck read from the Scorer's dict;
- obs_compat's read shared in hand play.

On the bench's numbers (hand play is 79% of steps; non-hand steps about 1.1 ms):
- **run07 env:** hand-play step 4.4 ms, minus about 17% (deck view and obs_compat read), is about 3.65 ms. That gives
  about **3.1 ms per step, about 320 steps/s** against 271 measured. 42404f6: 1,067.
- **run10 env:** hand-play step 36 ms, minus about 33% (11.7 decodes at 1.2 ms saved each, plus the deck views), is
  about 24 ms. That gives about **19.6 ms per step, about 50 steps/s** against 34.5 measured. 42404f6: 158.
- The remainder is the design itself: one `replace_state` per board (1.5 ms, half of it the Python `_to_json` and
  `json.dumps`) and one decode per decision. Getting near 42404f6 needs routes outside this design:
  - `clone()` plus `debug_set` instead of a dict edit and `replace_state`, where the edit is only counters and flags;
  - for the discard menu, one swap board per keep-set refilled per draw;
  - an upstream `rng` view, or a dict-level `replace_state`, without the JSON round trip.

  Each needs its own bit-equality proof.

Command:
`taskset -c 5 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-rust023/bin/python speed13/probe_todict.py run07 300 100 /tmp/jru/stage2_1113/probe/run07.json`
(and `run10`), 13 s and 69 s.
