# Stage 3 build, steps 8-9: notes (hand players, plain evaluator, shop view, shop and slot heads, 2.2 node data)

9 Nov 2026, Opus 5.5 builder B (brief `../helper_brief_build_B.md`; coordinator update A8 of the same day). Nothing
committed. Linux: core 4 only (`taskset -c 4`, `OMP_NUM_THREADS=1`). Mac: at most 2 processes, in builder B's own
mirror `~/jru/wt_B`. Game seeds are all in builder B's sub-block 793001-793999. No panel or pilot seed was played.
Nothing was written under `data/`. `scripts/rust_score.py` and `scripts/rust_shop_state.py` were not edited.

## Result

- **Gate (Mac, `mac_gate_B.sh 2` on `~/jru/wt_B`, worktree at 8c771cb plus builder A's and builder B's uncommitted
  files, `COMMIT` tag `8c771cb492ea-s3b89`):** 532 passed, **15 failed**, 0 errors,
  0 skipped, plus `check_convert` 7 passed (20:09; `out_89/gate_SUMMARY`, shard logs beside it). **All 15 failures
  are in builder A's untracked, in-progress test files:** 14 in `tests/test_rs_shop_decisions.py` (step 6; 7 with
  `AttributeError: module 'rust_scripted_shop' has no attribute 'ShopController'`, 7 with `StopIteration`) and 1 in
  `tests/test_rs_board_sequence.py` (`[C2]`, Swashbuckler `ability.mult` py=1 rs=9, open point 7). None of builder
  B's 40 tests fails in the gate. So the brief's "0 failed" is not met for the worktree as a whole; it is met for
  builder B's files. The gate briefly ran 3 processes (2 shards + `check_convert`, 6 s), as `mac_gate.sh 2` does.
  After the gate, one docstring in `tests/test_rs_players_support.py` changed (no code).
- **Own tests (Mac, delivered code):** 40 of 40 pass, in the own-file runs and again in the gate (section 4). Every parity comparison has a mutation control, and
  each control fails as it should.
- **Step 8, lookahead (2.2):** every node equal to 42404f6. 1,504,954 `best_play` nodes over 678 decisions
  (`look` 722,452; `cli_lookahead` 261,991; `look_nodefix` 520,511 including 4,503 short nodes), with every score,
  draw, value, `last_options` and decision. The CLI seeds the lookahead once per worker chunk on both engines.
- **Step 8, other players:** greedy 224, greedy-discard 581 (336 discards), greedy-discard with Splash, Four Fingers,
  Shortcut, Smeared, Stone and Wild cards 354 (190 discards), and menu-argmax 56 decisions are all equal. The plain
  evaluator matches on 5,000 synthetic hands and 369,535 played combos.
- **Step 9:** `describe` rows are bit-equal on 1,059 shop and pack states (16,533 rows, all 62 columns). The 36 Aura
  states differ only by the cited expansion and are equal with it switched off. All 2,705 `can_use` answers are 42404f6's.
  The slot-head and shop-head forward passes are bit-equal across the venvs. Every encoder field is rebuilt; no field
  needs an owner question. Three fields are restored to 42404f6's values: Swashbuckler `mult`, Joker Stencil `x_mult`
  and Throwback `x_mult` (section 5).
- **A8:** the search reads one snapshot per decision (`DecisionLive`), so no node calls `to_dict`. A `best_play` node
  costs 9.5 ms, down from 15.6 ms (one decision state, Linux core 4; section 7). **One Scorer per node is kept, not one per decision:** a Scorer caches one base
  board for one hand, and every node has a different hand. 42404f6 also built one `pure_score.Scorer` per `best_play`
  (baselines.py:59-66), and the NOPEEK test pins that count in independent mode. The rest of the node cost is
  `clone()` + `replace_state` (8 ms), kept because no engine call sets the hand and deck areas (section 7).
- **Mismatches:** 0 unexplained. There are two compat measures (the per-frame joker fields; short node hands), the
  Aura expansion, and one test-harness measure (42404f6's table generator replayed for subsampled tables). Section 5
  has the details.
- **Not met as written:** tests first (section 4, first paragraph). There is also no Cerulean Bell case in the data
  (open point 1).

## 1. Files

| File | What |
|---|---|
| `scripts/rust_baselines.py` (new) | `baselines.py` on 0.2.3 under its public names: `all_combos`, `score_combos` + `best_play` (one `Scorer(live, hand, view="legacy")` per call), the plain evaluator (`evaluate_hand`, `evaluate_poker_hand`, `HandEval`, 42404f6's hand_eval with jokers=None), `Lookahead` (`_draw_idx` + `draw`, `greedy_playout`, `value`, `options`), `HandState`, `ScriptedPlayer` (greedy, greedy-discard, lookahead, menu-argmax), `DecisionLive` (A8: one snapshot per decision for every node's board dict; `SHORT_NODE_FIX`), `play_seeds` / `chunks_of` / `summarize` / `main` (the CLI, `--out` required and refused under `data/`) |
| `scripts/rust_shop_view.py` (new) | `shop_view.py` on 0.2.3: the four 42404f6 entity encoders rebuilt field by field, `PER_FRAME_FIELDS`, the ported consumable gate (`can_use_consumable`, `default_use_targets`, `consumable_block_reason`), `describe`, `ShopActionsWrapper`. Imports the row layout from `shop_view.py`, so the two cannot drift |
| `tests/test_rs_players_support.py` (new, no tests) | record reading, `install` (with 42404f6's table generator state), `hand_records` (the table-generator replay), `Tracer` (the Rust node trace in the 42404f6 stream format), `replay_hand` |
| `tests/test_rs_lookahead.py` (new) | step 8 lookahead: every node, the CLI chunk seeding, one Scorer per `best_play`, the short-node measure, controls |
| `tests/test_rs_baselines.py` (new) | step 8: plain evaluator (synthetic and every played combo), greedy / greedy-discard / menu-argmax decisions, controls, two ported behaviour tests |
| `tests/test_rs_shop_view.py` (new) | step 9: `describe` rows on every recorded shop and pack state, coverage, consumable gate, Aura, controls, three native ports of `test_shop_view.py` |
| `tests/test_rs_slot_head.py`, `tests/test_rs_shop_head.py` (new) | step 9: forward passes equal across the venvs, ports of `test_slot_head.py` and `test_shop_head.py` |
| `stage3/regen/players_py.py` | the 42404f6 side: read-only hooks on the frozen `baselines.py`, `lookahead_shop_panel.py`, `scripted_shop.py`, `shop_view.py`; modes `look`, `nodefix`, `cli`, `shop`, `evalfix` (format in its docstring) |
| `stage3/regen/run_mac_b.sh` | the Mac batch (2 lanes) |
| `stage3/regen/manifest_b.py`, `MANIFEST_B.json` | counts, seed check (with `--control`), sha256 per file. `MANIFEST.json` is not touched |
| `stage3/regen/xcheck_b.py` | Linux/Mac content check (wall-clock and chunk metadata stripped) |
| `build/out_89/` | red run, manifest output, seed-check control, test logs, the gate summary |

## 2. Commands

```bash
# Linux, core 4: smoke runs and the cross-check copies (one game per mode), then the tests that fit one core
taskset -c 4 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python stage3/regen/players_py.py look 793001 1 /tmp/jru/s3b_smoke
taskset -c 4 ... py-42404f6 stage3/regen/players_py.py cli greedy 793101 3 3 /tmp/jru/s3b_smoke     # and the other modes
taskset -c 4 ... py-42404f6 stage3/regen/players_py.py nodefix 793051 2 /tmp/jru/s3b_smoke_nf
py-rust023 stage3/regen/xcheck_b.py /tmp/jru/s3b_smoke /tmp/jru/stage3_players look/s793001 cli_greedy/s793101 ...   # 7 of 7 equal
py-rust023 stage3/regen/xcheck_b.py /tmp/jru/s3b_smoke_nf /tmp/jru/stage3_players look_nodefix/s793051 look_nodefix/s793052   # 2 of 2
# Mac (mirror ~/jru/wt_B, data in ~/jru/tmpdata/stage3_players = /tmp/jru/stage3_players there)
rsync -a --delete --exclude=.git --exclude=__pycache__ --exclude=runs/ ./ mac:jru/wt_B/
ssh mac 'nohup bash ~/jru/wt_B/notes/decisions/rust_port/stage3/regen/run_mac_b.sh > ~/jru/s3B/run.log 2>&1 &'
ssh mac 'cd ~/jru/wt_B && ~/jru/venvs/py-42404f6/bin/python notes/decisions/rust_port/stage3/regen/players_py.py look 793005 4 /tmp/jru/stage3_players'
ssh mac 'cd ~/jru/wt_B && ~/jru/venvs/py-42404f6/bin/python notes/decisions/rust_port/stage3/regen/players_py.py nodefix 793051 6 /tmp/jru/stage3_players'
rsync -a mac:jru/tmpdata/stage3_players/ /tmp/jru/stage3_players/
python3 stage3/regen/manifest_b.py stage3/regen/MANIFEST_B.json /tmp/jru ; python3 stage3/regen/manifest_b.py /dev/null /tmp/jru --control
# tests (own files only, A6; on the Mac, two processes), then the gate once
JRU_GATE=1 py-rust023 -m pytest -q -s tests/test_rs_lookahead.py -k "not nodefix and not short_nodes"      # 6 tests, 25 min
JRU_GATE=1 py-rust023 -m pytest -q -s "tests/test_rs_lookahead.py::test_every_lookahead_node_equals_42404f6[look_nodefix-8]" \
    tests/test_rs_lookahead.py::test_short_nodes_need_the_deck_length_measure tests/test_rs_baselines.py \
    tests/test_rs_shop_view.py tests/test_rs_slot_head.py tests/test_rs_shop_head.py                        # 34 tests, 15 min
echo "$(git rev-parse HEAD | cut -c1-12)-s3b89" | ssh mac 'cat > ~/jru/wt_B/COMMIT'
ssh mac 'bash ~/jru/s3B/mac_gate_B.sh 2'   # a copy of mac_gate.sh with WT=~/jru/wt_B, OUT=~/jru/gate_B (the original untouched);
                                           # 2 shards + check_convert = 3 processes while check_convert runs
```

## 3. Data (2.2 and the step 8-9 fixtures)

All from `players_py.py` in py-42404f6 on the frozen checkout, every game traced. Counts from `MANIFEST_B.json`.

| Tag | Seeds | Games | Hand decisions | Searched | `best_play` calls | Discards | Played combos with `evals` | Shop/pack records | Offered rows | Consumable rows | Blinds beaten |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `look` (2.2) | 793001-793008 | 8 | 315 | 189 | 722,452 | 84 | 60,764 | 256 (7 packs) | 2,075 | 112 | 107 |
| `look_nodefix` | 793051-793056 | 6 | 220 | 129 | 520,511 | 41 | 47,465 | 214 (5 packs) | 1,752 | 98 | 86 |
| `cli_lookahead` | 793401-793406 | 6 | 143 | 103 | 261,991 | 58 | 30,580 | 21 | 140 | 11 | 21 |
| `cli_greedy` | 793101-793130 | 30 | 224 | 0 | 224 | 0 | 48,832 | 38 | 241 | 25 | 38 |
| `cli_greedy-discard` | 793201-793230 | 30 | 581 | 0 | 581 | 336 | 124,975 | 67 | 464 | 42 | 67 |
| `cli_greedy-discard_evalfix` | 793501-793510 | 10 | 354 | 0 | 354 | 190 | 75,786 | 73 | 803 | 39 | 73 |
| `cli_menu-argmax` | 793301-793310 | 10 | 56 | 0 | 0 | 0 | 11,812 | 6 | 38 | 6 | 6 |
| `shop_plain` | 793601-793610 | 10 | 77 | 0 | 77 | 0 | 16,786 | 56 (6 packs) | 395 | 24 | 21 |
| `shop_stickers` | 793611-793614 | 4 | 34 | 0 | 34 | 0 | 7,412 | 22 | 162 | 2 | 13 |
| `shop_credit` | 793615-793618 | 4 | 96 | 0 | 96 | 0 | 20,928 | 77 (6 packs) | 585 | 35 | 32 |
| `shop_perframe` | 793619-793622 | 4 | 124 | 0 | 124 | 0 | 26,834 | 169 | 1,656 | 57 | 71 |
| `shop_aura` | 793623-793630 | 8 | 99 | 0 | 99 | 0 | 21,186 | 135 (36 Spectral, 1 Buffoon) | 1,302 | 401 | 36 |
| `shop_packs` | 793631-793636 | 6 | 132 | 0 | 132 | 0 | 28,287 | 212 (13 Arcana, 15 Buffoon, 17 Celestial, 13 Standard) | 3,899 | 2,174 | 57 |
| `evalfix` | generator 793900 | - | 5,000 synthetic hands | | | | | | | | |

273 files (jsonl.gz + npz per game). The greedy and greedy-discard `best_play` counts are one per decision (the
trace's B events); menu-argmax has none (it plays the scored menu's argmax). The `shop_*` games are scripted-shop
games with `ScriptedHandModel("greedy")` as the hand player (traced too, one `best_play` per decision); the step 8
decision tests replay the `cli_*` tags, and the `shop_*` hand records serve the evaluator test (`shop_plain`) and
the step 9 sweep.

What each tag is:

- `look` (793001-793008): the 2.2 node records. `lookahead_shop_panel.play_game(ScriptedHandModel("lookahead"),
  make_env(), C, seed)`, draws 8, depth 2, `default_rng(seed)` per game. Per hand decision: the converted state (with
  next_action), the table, the lookahead's generator state, the node trace (every `best_play` with every combo's score,
  every draw's indices, every `value` / `greedy_playout` / `options` entry and exit with the values, every
  `keep_sets`), `last_options` and the decision. The trace is stored as int64 / float64 arrays in one npz per game
  (`S`, `F`); the jsonl record holds the offsets.
- `look_nodefix` (793051-793056): `look` with Blue Joker held and the deck cut before the first searched decision with
  a hand and a discard to spare, so node hands come out shorter than the live hand (section 5, item 2).
- `cli_<kind>` (793101-793130 greedy, 3 chunks; 793201-793230 greedy-discard; 793301-793310 menu-argmax;
  793401-793406 lookahead, 2 chunks): `baselines.play_seeds`, the CLI path, `ScriptedPlayer(kind, 6, 2,
  seed=chunk[0])` once per worker chunk.
- `cli_greedy-discard_evalfix` (793501-793510): greedy-discard with Splash, Four Fingers, Shortcut and Smeared held
  from the first blind and ten deck cards made Stone (4), Wild (4) and Wild + debuffed (2).
- `evalfix` (generator seed 793900): 5,000 synthetic 1-5 card hands with Stone, Wild, debuffed Wild and debuffed
  cards, with 42404f6's `evaluate_hand` answer.
- `shop_<scenario>` (793601-793636): the scripted shop's games with a `describe` answer on every shop and pack step:
  plain; stickers (eternal, perishable, rental jokers offered); credit (Credit Card held, debt reached); perframe
  (Swashbuckler, Joker Stencil, Throwback held); aura (Aura in the consumables and in Spectral packs); packs (every
  pack kind opened). Every hand record of every tag also holds `evals`: 42404f6's `evaluate_hand(played)` on every
  PlayHand combo of the table.

Cross-machine check: one game per mode on Linux and on the Mac, content equal after stripping wall-clock fields and
the chunk metadata (`xcheck_b.py`, 7 of 7 files). Seed check: 0 bad; the control (a panel seed planted in memory)
gives 12 bad and exit 1 (`out_89/seedcheck_control.txt`).

## 4. Tests and their controls

Order of work, stated plainly: the brief asked for tests first. I drafted the modules and the tests together, then
took the red run by hiding the two new modules (`out_89/red_89.txt`: 5 collection errors, ModuleNotFoundError
`rust_baselines` / `rust_shop_view`). That red run shows the tests import the new code; it does not show each test
was written before its code. A6 (owner, 9 Nov) then dropped the tests-first rule for unit tests and kept the mutation
controls on the parity comparisons; every parity comparison below has one.

Numbers from the Mac runs on the delivered code (`out_89/mac_test_lookahead.log`, `out_89/mac_test_rest.log`; 40
tests, 40 passed). An earlier Linux run (core 4) of the baselines file and the small lookahead tests passed on the
same counts before the last `rust_baselines` change and then hit the 30-minute limit in `cli_lookahead`; it is not the
evidence for the delivered module.

### `tests/test_rs_lookahead.py` (8 tests, step 8 lookahead)

| Test | What it checks | Counts |
|---|---|---|
| `test_every_lookahead_node_equals_42404f6[look-8]` | every node event equal (hand, local deck, counters, every `best_play` combo and score, every draw's indices, every value), `last_options` and the decision | 315 decisions, 189 searched, 722,452 `best_play`, 3,362,140 combos, 547,071 draws, 211,688 `value`, 175,066 `greedy_playout`, 5,813 `options`, 5,225 `keep_sets`; 20 subsampled tables |
| `[cli_lookahead-6]` | the same on the CLI path (draws 6) | 143 decisions, 103 searched, 261,991 `best_play`, 1,200,256 combos |
| `[look_nodefix-8]` | the same with Blue Joker held and the deck cut | 220 decisions, 129 searched, 520,511 `best_play`, 3,788,608 combos, 4,503 short nodes; 64 subsampled tables |
| `test_short_nodes_need_the_deck_length_measure` | switched-off control for `SHORT_NODE_FIX`: off, the first difference is a short node's `best_play`; on, equal | 7 decisions with short nodes; the 3 smallest: off differs on 3, on equal on 3 |
| `test_driver_and_cli_records_are_what_they_claim` | the `look` games start at `default_rng(seed)` per game; the CLI games ran in chunks `seeds[i::2]` | 8 + 6 games |
| `test_cli_seeds_the_lookahead_once_per_chunk_on_both_engines` | 42404f6: each later game's first decision starts where the Rust replay of the previous game's last decision leaves the generator; Rust: `play_seeds` builds one player per chunk | 4 game transitions; 1 player for a 3-seed chunk |
| `test_one_scorer_per_best_play_and_the_live_game_unchanged` | one NOPEEK seed (one Scorer) per `best_play` in independent mode; with the guard on, the live game's state hash and the decision snapshot (`DecisionLive`'s source) unchanged by a whole search | 9 `best_play`, 9 Scorers |
| `test_controls_fail` | mutation controls: the generator one draw ahead; the deck reversed; no swap route (the live hand's board for every node). Each makes the node comparison fail | 3 of 3 fail |

### `tests/test_rs_baselines.py` (10 tests, step 8)

| Test | Counts |
|---|---|
| plain evaluator on the synthetic hands | 5,000 hands (1,533 with Stone, 2,176 with Wild; 11 hand types, Five of a Kind 27, Flush House 1, Straight Flush 2) |
| plain evaluator on every played combo | 369,535 combos on 1,750 states; states holding Splash 361, Four Fingers 354, Shortcut 354, Smeared 391 |
| evaluator controls (Stone keeps its rank; Wild matches one suit; no Stone pures) | 502, 109 and 1,423 synthetic answers change |
| decisions equal, 4 tags | greedy 224; greedy-discard 581 (336 discards); greedy-discard with the evaluator fixture 354 (190 discards); menu-argmax 56. 0 forced cards |
| greedy control (second-best play) | some decisions differ |
| ported `test_baselines.py` tests (structural combos hold the best play; keep sets discard 1-5 cards) | seeds 793701-793705, native Rust games |

### `tests/test_rs_shop_view.py` (8 tests, step 9)

| Test | Counts |
|---|---|
| rows equal on every recorded shop and pack state | 1,059 states (945 shop, 114 pack) from 11 tags; 16,533 offered rows equal over all 62 columns; the 32-row cap equal on 1,023 states (the other 36 are the Aura states); every action type of the shop row list (5-16) present |
| coverage | redeem rows 591; eternal / perishable / rental shop cards 19 / 19 / 15, held 22 / 13 / 50; Negative shop cards 27; debt (Credit Card) 45 states; per-frame jokers in the shop 99; Aura held 135, in the shop 119, in packs 37; Standard, Arcana, Celestial, Spectral and Buffoon packs opened |
| consumable gate (`can_use`) | 2,705 consumable rows, 42404f6's `consumable_block_reason` equal on every one; 0.2.3's mask gives the same answer on all 32 consumable kinds and places seen (31 usable on both, Aura unusable on both; listed in the log) |
| Aura | 36 states: the expanded rows as expected, and with `compat_env.AURA_EXPAND = False` the table and every row equal 42404f6's |
| controls | `PER_FRAME_FIELDS` cleared: 176 states differ; strict `can_afford`: 44 states differ |
| 3 native ports of `test_shop_view.py` (rows describe the table; overflow at cap 4; the reroll row reads its cost, 5 then 6) | seeds 793711-793720: 30 shop states, 9 pack states, 185 rows |

### `tests/test_rs_slot_head.py` (9 tests) and `tests/test_rs_shop_head.py` (5 tests), step 9

- Forward passes equal across the venvs: fixed weights built in py-rust023 and loaded from the same state dict in a
  py-42404f6 subprocess on the frozen modules; masked logits, values and head logits equal bit for bit. Slot head on
  86 observations (64 recorded 42404f6 teacher observations, 22 from a native Rust run; 54 in hand play). Shop head,
  offers off and on, on 73 observations (64 42404f6 label observations with 42404f6's `shop_actions`, 9 Rust shop
  observations from `rust_shop_view.ShopActionsWrapper`).
- Control: one weight changed after the state dict was taken; the outputs differ.
- Ported behaviour tests: the slot layout equals `compat_env._card_combos` for every hand size; the slot map matches
  the live Rust table and card rows on a native walk (793721-793730); the head is zero outside hand play, above hand
  size 8 and off card slots; histograms; an untrained slot policy equals the baseline; save and load; combos order;
  outside the shop the shop head's distribution is the base policy's bit for bit; in the shop the head scores the
  rows; the trunk ignores `shop_actions`.

## 5. Mismatches

| Item | Class |
|---|---|
| Swashbuckler `mult`, Joker Stencil `x_mult`, Throwback `x_mult` in `encode_joker` | compat measure (rebuilt): 42404f6 never writes these fields (its handlers compute at scoring, py:engine/jokers.py:1110-1125, 1894-1900, 1985-1997), so its encoder reads `set_ability`'s config value; Rust holds Lua's per-frame value (card.lua:4176-4248). `PER_FRAME_FIELDS` restores 42404f6's value for exactly those keys. Control: with it cleared, 176 states differ |
| Aura rows (UseConsumable / PickPackCard on an Aura) | the Aura expansion, allowed difference 2 (owner; `compat_env` edit (c); notes_123.md section 5 row 2): one 42404f6 untargeted entry is one targeted entry per editionless hand card, NCARDS = 1/5, later rows move down. 36 states, rows as expected; equal with `compat_env.AURA_EXPAND = False` |
| Subsampled action tables (hands of 9+ cards) | test-harness measure, not a port difference: `install_game` keeps the env's table generator, and 42404f6's `_np_rng` (`default_rng(seed)` at reset, advanced at each subsampled table) was not in the record. `hand_records` replays it per game through every recorded table (hand, shop and pack records); every replayed table equal, 84 of them subsampled (20 in `look`, 64 in `look_nodefix`). First seen as a failure on `look` s793003 step 8 (a 13-card hand) |
| Node hands shorter than the live hand (deck dry), with a deck reader held | compat measure (`rust_baselines.SHORT_NODE_FIX`): 42404f6 scores every node with the live deck count (pure_score.py:146); the swap route left the board deck k cards longer. The measure moves k cards outside the node hand (the deck's first, then the live hand's) to the discard pile; full-deck tallies unchanged. 4,503 short nodes, all with Blue Joker held: equal with the measure; with it off the first difference is a short node's score (switched-off control). The first fixture design (a flat 3-card cut) crashed 42404f6 itself, open point 5 |
| None else | **0 unexplained** |

## 6. Open points

1. **No Cerulean Bell or forced-card decision in the data** (0 forced in every tag). The `forced` filter in
   `hand_action` and the Scorer's Bell edit are ported but not compared. A fixture with The Cerulean Bell as the boss
   would close it.
2. **The 2.1 and 2.3 states have no `describe` answers.** The step 9 rows are compared on builder B's own shop records
   (1,059 states). If the coordinator wants 2.1's own states covered, 2.1 needs a rerun with a `describe` hook
   (the `shop` mode of `players_py.py` is that hook).
3. **`evaluate.make_env(shop_actions=True)` still wraps the 42404f6 `shop_view`.** The shop head tests build their
   policies from the observation space for that reason. Step 10 wires `rust_shop_view.ShopActionsWrapper`.
4. **Per-frame jokers in the base observation.** `obs["joker"]` rows for Swashbuckler, Stencil and Throwback come from
   0.2.3's own encoder, which reads the per-frame value. Whether the obs_compat layer should restore 42404f6's value
   there too (as `PER_FRAME_FIELDS` does for the shop rows) is a Stage 2 obs_compat question, outside step 9.
5. **A latent 42404f6 crash on short decks.** `baselines.py:60` indexes `combos[0]` of an empty list when a search
   path empties the hand (seen with a deck cut to 3 cards before a search with 4 hands left). The port keeps the same
   behaviour. It needs a search path that uses more cards than the hand and the live deck hold, so a small deck late
   in a blind with hands and discards left; it did not occur in any recorded game (1,504,954 nodes), but I have not
   shown it cannot occur in real play.
6. **Wanted changes in builder A's files: none needed.** The short-node measure and the per-decision snapshot live in
   `rust_baselines.py` (`DecisionLive`). If `rust_score.Scorer` ever takes a board dict or a deck-length setting
   itself, `DecisionLive` can shrink to a call.

7. **Builder A's `tests/test_rs_board_sequence.py::test_recorded_stage2_sequences[C2]` fails in the gate** (32
   unexplained, e.g. `C2/s790603` step 45: `j_swashbuckler:ability.mult: py=1 rs=9`). That file is builder A's,
   untracked and in progress; I did not touch it. The difference is the per-frame field of section 5, row 1: 42404f6
   never writes Swashbuckler's `mult` (it stays at `set_ability`'s config value, 1), and Rust holds Lua's per-frame
   value. `rust_shop_view.PER_FRAME_FIELDS` (from centers.json: Swashbuckler `mult`, Joker Stencil `x_mult`,
   Throwback `x_mult`) is the table builder A can reuse to class or restore it.

## 7. Python-shaped patterns kept (A8)

Measured on Linux core 4, one `look` decision state (45 KB snapshot): `Game.to_dict()` 7.0 ms (Rust `snapshot()` 2.9
ms + `json.loads` / `_from_json` 3.5 ms); `clone()` 0.006 ms; `clone()` + `replace_state` 8.6 ms (Python `_to_json` +
`json.dumps` 2.9 ms, Rust's parse 3.6 ms); one combo's play on a built board 0.12 ms; `preview_play` 0.04-0.06 ms.
A `best_play` node: 15.6 ms before A8, 9.5 ms after (the per-node `to_dict` replaced by a 1.1 ms copy of the
decision's snapshot).

| Where | Pattern kept | Why | Native route that would replace it |
|---|---|---|---|
| `rust_baselines.score_combos` via `rust_score.Scorer` (every lookahead node) | the node board is `clone()` + `replace_state(dict)`: a Python dict edited (hand and deck areas), encoded to JSON and parsed by Rust, 8 ms per node | no engine call puts given cards in the hand and the deck: `Game` has `debug_set` (counters), `debug_add` (new cards), `apply_setup` (`force_boss`, `action`, `add`, `set`) and no area move. A node hand mixes live-hand and deck cards (the swap route) | an engine call on a clone that sets the hand to given sort ids, puts the cards that left back in the deck, and fixes the deck length (e.g. `Game.with_hand(sort_ids, deck_len=None)`), or `preview_play` taking the hand as an argument. Node cost would fall from 9.5 ms to about 0.1 ms + the plays |
| `rust_baselines.DecisionLive` | one `to_dict` per decision (shared with `HandState` and the shop controller through `snapshot_of`), copied per node (1.1 ms) | the Scorer takes its board from a dict, and the dict must be the live one | same call as above: no dict at all |
| `rust_baselines.HandState` | hand, deck, need and counters read from the decision's snapshot dict (`snapshot_of(cache).raw`) | the plain evaluator, `keep_sets` and `structural_combos` read `base` fields (`nominal`, `suit_nominal`, `face_nominal`, `suit_nominal_original`) that `CardView` does not carry; the dict is taken once per decision anyway | `CardView` with the base nominal fields; `Game.deck` / `Game.hand` views then suffice |
| `rust_baselines.Lookahead.draw` | node decks as Python lists of adapted cards, the draw by list index | bit-equality with 42404f6's draws (the numpy generator indexes the list) | none needed: the cards are only sort ids for the board call above |
| `rust_shop_view.describe` / `ShopActionsWrapper` | the encoders read the step's snapshot dict (`snapshot_of(cache).raw`), one `to_dict` per shop step, shared with the scripted shop | the encoders need card fields `CardView` lacks (`base_cost`, the base card's `times_played`, joker `ability` entries under 42404f6's names) and run-level fields read from the snapshot (`current_round.reroll_cost` and `free_rerolls`, `joker_slots`, `consumable_slots`, `last_tarot_planet`, Splash for the gate) | `CardView` with those fields and `Game` getters for the shop counters and slots, or a native `describe` (rows from Rust, as `observation_buffer` does for the observation) |
| `rust_shop_view.consumable_block_reason` | 42404f6's predicate ported in Python, not 0.2.3's UseConsumable mask | the encoder's `can_use` must be 42404f6's value; the 0.2.3 mask agreed on every compared case, but it is a different rule set | if the agreement is made a rule (a test over all consumables), `can_use` could read the mask; until then the port stays |
| `menu-argmax` (`hand_features.score_structural`) | the Stage 2 scored menu, unchanged | Stage 2 code, gated there; out of step 8's scope | A8 speed work on `score_structural` itself |
