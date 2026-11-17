# Stage 2: `saved` (Mr. Bones) added to the compared `ScoreResult` fields

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_saved.md`; owner decision `../../stage2.md` decision 1). Linux, one
core (`taskset -c 6`, `OMP_NUM_THREADS=1`). No commit, push, install or sub-agent. Advisor: the built-in advisor tool
(Fable), before the build and at close-out. Not touched: the other helper's `build/{t11,c12,speed13}/`, `tests/test_rs_t2_*`,
`tests/test_rs_c2_*`, and every file outside the brief's list.

Seeds: new 42404f6 states on game seeds 770001-770022 (block 770001-770999). The two two-pass fixtures reuse their own
seed for the probe pass. No panel or pilot seed: all 22 record seeds are in the block, none in 100000-100299 or
200000-200029 (`saved_py.py` asserts it per fixture and per written row).

## Build decisions (for the owner to ratify)

1. **Effect fields on a saved play come from a clone kept in the round.** This goes beyond deriving `saved`. On Rust
   a save happens inside the round end, so the plain clone has also run Blue seals' Planets and Gros Michel's
   extinction roll, which 42404f6's `score_hand` never runs. The probes `sv10_bones_blue_seal` and
   `sv10_bones_gros_michel_certain` showed `joker_creates` and `jokers_removed` differences. A second clone is
   therefore stepped with one more hand left (`debug_set(hands=hands_left+1)`). Its score must equal the plain play's
   and it must still be selecting a hand, else `BoundsRouteError`. The saving Mr. Bones is appended to
   `jokers_removed`, as 42404f6 does. This mirrors the existing -1e300 rule for clearing plays. If the owner says no,
   revert `Scorer._play`'s `if saved:` branch: the probes then fail as unexplained differences.

## What changed

- `scripts/rust_score.py`
  - `COMPARED_FIELDS` gains `saved`, last, so `COMPARED_FIELDS[:7]` (test_rs_score_compat.py:242) keeps its meaning.
    `NOT_PRODUCED = ("breakdown",)`. `EFFECT_FIELDS` gains `saved`. `RsScore.saved` is a slot: None unless
    `full=True` (like `scoring_cards`), so the hot paths (score, bounds without `full`) cost nothing more. No production
    caller reads `saved` or passes `full=True` (grep of `scripts/`).
  - `Scorer._saved(d, post)`: on the plain play's stepped clone, a non-debuffed Mr. Bones from the board is gone and
    the clone is not at `game_over`. Called only for plays below the blind. A play that clears the blind is
    `saved=False`: its clone already runs with round chips -1e300, where the ratio is negative.
  - **Saved plays run Rust's round end.** On Rust the save happens inside `end_round_body`
    (round.rs), so the plain clone is in `round_eval` and the whole round end has run: held Blue seals made Planets,
    and Gros Michel took its extinction roll. 42404f6's `score_hand` runs neither. The probes below showed both
    differences: `joker_creates` +2 Planets, and `jokers_removed` +Gros Michel at odds 1. Fix, in the same spirit as
    the existing -1e300 rule for clearing plays: on a saved play the effect fields come from a second clone kept in the
    round by one more hand left (`debug_set(hands=hands_left+1)`). That clone must score exactly as the plain play
    did and must still be selecting a hand, else `BoundsRouteError`. The saving Mr. Bones is appended to
    `jokers_removed` last, as 42404f6 does (scoring.py:1018-1019). Helper `_kept_in_round` now serves both routes.
    The clearing route's behaviour is unchanged: there is no phase check on that route, because a last-hand clearing
    play at -1e300 ends at game over, and that round end runs no effect (G265).
- `tests/test_rs_score_support.py`: `field_eq("saved")` is `isinstance(b, bool) and bool(a) == b`. A `full=False`
  result has None, and None never equals 42404f6's bool. `Parity.saved` counts (pass, 42404f6 saved, Rust saved). The
  table gains `saved_py_rs`. The docstring is updated.
- `tests/test_rs_score_parity.py`: the constant test now expects `saved` in the list and `NOT_PRODUCED == ("breakdown",)`.
  Both sweeps also require 0 `saved` differences and pin the saved counts.
- New: `notes/decisions/rust_port/stage2/build/saved_py.py` (42404f6 side) and `tests/test_rs_score_saved.py`.
  The step 3 behaviour where `saved` raised `NotProducedError` is gone. Only `breakdown` raises now.

Data: `JRU_SAVEDDATA` (default `/tmp/jru/stage2_saved`), `saved.jsonl.gz` sha256
`98109fd850e1c94c466d738332652eff22088b0eaabcd9ce69b67c829b132f21` (22 records). Command:
`taskset -c 6 env OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python notes/decisions/rust_port/stage2/build/saved_py.py /tmp/jru/stage2_saved/saved.jsonl.gz`.

## Tests (`tests/test_rs_score_saved.py`, 30 tests, all pass)

Every fixture is checked on the 42404f6 side first, so that the two engines cannot pass by agreeing on all-False. Then
every `COMPARED_FIELDS` entry is compared per combo on Rust, for the legacy score and the honest low and high. The
legacy view is never the last hand, because the legacy view adds one to `hands_left`. Across all 22 records 42404f6
gives `saved=False` in legacy, and Rust agrees.

| # | Fixture | 42404f6 (honest low / high saved) | Rust |
|---|---|---|---|
| 1 | `sv01_last_ratio40`: last hand, 40% | 4 / 4 of 4 | all fields equal |
| 2 | `sv02_last_ratio10`: last hand, 10% | 0 of 5 | equal |
| 3 | `sv03_psychic_exact`: The Psychic, chips = blind/4 exactly, debuffed hands total 0 | 3 of 3 (ratio 0.25 saves) | equal |
| 3 | `sv03_psychic_below`: chips = blind/4 - 1 | debuffed combos not saved, the 5-card combo saved | equal |
| 3 | `sv03_scored_exact`: two passes, round chips 2485 + combo [0] total 15 = 2500 | saved | equal |
| 4 | `sv04_not_last`: two hands left, 40% | 0 of 3 | equal |
| 5 | `sv05_psychic_above` / `_below`: debuffed hands, 40% / 10% | 3 of 3 / 0 of 4 | equal |
| 5 | `sv05_eye_above` / `_below`: The Eye after one High Card play, 40% / 10% | 5 of 5 / 0 of 7 | equal |
| 6 | `sv06_crimson_bones_debuffed`: Crimson Heart (ante 8) debuffs Mr. Bones, the only joker (engine-chosen), 50% | 0 of 3 | equal |
| 6 | `sv06_crimson_bones_control`: the same, Mr. Bones' debuff cleared by hand | 4 of 4 | equal |
| 6 | `sv06_hand_debuffed` / `_hand_control`: Small Blind, debuff set by hand / not, 50% | 0 of 3 / 5 of 5 | equal |
| 7 | `sv07_clears`: last hand, 950 of 1000 | clearing combos not saved, the others saved (2 of 9) | equal |
| 8 | `sv08_misprint_straddle`: two passes, high lands on 2500, low 120 below | low 0, high 2 of 8 | equal (low and high differ, each board's own total) |
| 8 | `sv08_lucky_straddle`: all Lucky, two passes, high 315 lands on 2500, low 15 below | low 0, high 2 of 2 | equal |
| 9 | `e54_mr_bones_last_hand` (step 4) | 3 / 3 honest, 0 legacy | equal, counts pinned |
| probe | `sv10_bones_gros_michel`, `_gros_michel_certain` (odds 1), `_blue_seal`, `_popcorn` | all saved | equal after the in-round clone fix. Before the fix: `joker_creates` and `jokers_removed` differed (16 + 10 combos) |
| probe | `sv11_bones_acrobat`: Acrobat, last hand, 40% | all 6 saved | `full=True` raises `BoundsRouteError` (one more hand drops Acrobat's x3). The plain total is still equal and `saved` is None |

Other tests in the file:
- `test_saved_round_end_effects_kept_off_the_fields` shows that the plain clone of the probes really ran the round
  end (Planets created; Mr. Bones and Gros Michel both gone), and that `score(full=True)` gives `joker_creates == []`
  and `jokers_removed == [0]`.
- `test_saved_needs_full` checks that `saved` is None without `full`, and that None never compares equal.
- `test_real_play_debuffed_bones_loses_the_run` covers the owner's case. It steps the real play on both engines,
  not the preview:
  - Mr. Bones debuffed by Crimson Heart: `game_over` on both, Mr. Bones kept, 42404f6 `saved` False, totals equal.
  - Mr. Bones debuffed by hand on the Small Blind: `game_over` on both, `won` False on both, Mr. Bones kept.
  - Controls (not debuffed): `round_eval` on both, Mr. Bones gone. `won` is False on the Small Blind. It is True on
    the ante-8 Crimson Heart on both engines, because a save at the win ante's boss wins the run.
  - On Rust, `won` is read from `Game.won`. 0.2.3's `Game` has no `game_state()`.
  - **Caveat for the debuffed Crimson Heart row:** Rust sets `won=True` on that lost ante-8 boss and 42404f6 says
    False. This is the known Lua quirk G260 (state_events.lua:111-114 sets `G.GAME.won` before the game-over test;
    `notes/decisions/rust_port/stage1/classify/out/upstream_gaps_md.txt`, where agents read `run_won`). The test pins
    both values. The run is still lost there: the phase is `game_over`.

## Parity sweep (step 4 data, `saved` compared)

`python tests/test_rs_score_support.py /tmp/jru/stage2_saved/parity_saved.json` (43 s). Every field other than `saved`
has the same counts and classes as `/tmp/jru/stage2_54/parity54.json`.

| Data | Pass | Combos | `saved` 42404f6/Rust True/True | False/False | Mismatch |
|---|---|---|---|---|---|
| 2.1 golden (2,338 states) | legacy | 5,275 | 0 | 5,275 | 0 |
| | low | 5,286 | 0 | 5,286 | 0 |
| | high | 5,286 | 0 | 5,286 | 0 |
| 2.3 fixtures (131 records) | legacy | 597 | 0 | 597 | 0 |
| | low | 569 | 3 | 566 | 0 |
| | high | 569 | 3 | 566 | 0 |

There are 0 unexplained differences and 0 route errors. The classes are unchanged: 2.1 has `dna_held_copy` 3/3/3 and
`red_seal_held` 7; 2.3 has `dollar_buffer` 13/11/20, `ox_matador` 3/3/3 and `crimson_stencil` 25/25/25. The golden
walks hold no Mr. Bones save, so the only saved combos in the step 4 data are `e54_mr_bones_last_hand`'s 3. The new
fixtures add 49 low and 53 high saved combos, and 46 / 42 not-saved ones (Acrobat excluded).

## Suite

`JRU_P1_STRICT=1 .../py-rust023/bin/python -m pytest -q -rs tests/test_rs_*.py tests/test_fast_enumeration.py`, run once
after the last code edit: **372 passed, 0 skipped, 0 failed** in 830 s on one core. The run included
`test_rs_score_saved.py` (30 tests) and any of the other helper's `test_rs_t2_*` / `test_rs_c2_*` files present when
pytest collected. `test_rs_c2_inplay.py` may have been written after that and is not covered. None of those files
failed. Log: `/tmp/jru/stage2_saved/suite.log`.

## Open issues

1. **(Superseded by follow-up 1: Acrobat and Dusk are now exact.)** Acrobat or Dusk with a Mr. Bones save failed closed under `full=True`. Both jokers read the last hand, so the
   clone with one more hand scores differently. Only tests and gates call `full=True`, and the golden and 2.3 data
   contain no such state. A gate state of that kind would surface as a route error, never as a wrong pass. I found no
   exact Rust edit that keeps the last hand and skips the round end: `flow.rs` ends the round whenever `hands_left`
   reaches 0.
2. **Empty hand and deck.** Rust's `update_selecting_hand` (flow.rs) ends the round when hand, deck and play are empty,
   with any `hands_left`. Mr. Bones could save there on Rust, where 42404f6 requires `hands_left == 0` and says not
   saved. This is rare and has no fixture. I have not verified it.
3. **The saved route adds one more stepped clone and snapshot per saved `full=True` combo,** about 1.4 ms (step 13's
   cost list).
4. **The low-board roll check on a saved play with `full=False`** reads the plain clone, so the extinction rolls from
   the round end (Gros Michel, Cavendish) count toward the stream advances. The advance cap is 400 and only an exact
   0.0 roll fails, so a false route error is unlikely. Still, the count is no longer this play's rolls only. This
   predates the `saved` change and does not block.
5. **Rust source cited from a local checkout** (`~/personal_projects/jackdaw-wt/ecto-debuff-slot`, commit 3717d24).
   I did not confirm that it is byte-identical to the installed 0.2.3 wheel. The behaviour cited from it (save inside
   `end_round_body`, Mr. Bones' ratio, the win-ante quirk) is confirmed on the installed wheel by the tests above.

## Follow-up 1 (council r1)

The council objection (`notes/decisions/advisor/rust_port/stage2_sol.md`, objection 1): with Acrobat or Dusk, a
`full=True` saved play refused, and the frozen plan (plan:209-225) needs an exact route. HEAD bd04de4, one core
(`taskset -c 6`).

**Route (the coordinator's suggestion, verified).** On a saved play, the effect fields (`jokers_removed`,
`cards_destroyed`, `joker_creates`) now come from a clone of the same last hand with round chips at -1e300. This
replaces the clone with one more hand left (it amends build decision 1).
- At -1e300 Mr. Bones' ratio is negative, so there is no save. The last hand loses and the clone ends at `game_over`.
- `hands_left` is untouched, so Acrobat and Dusk score as on the plain play.
- `_kept_in_round(..., game_over=True)` requires the same score (total, chips, mult, dollars, hand type, debuffed) and
  the `game_over` phase, else `BoundsRouteError`.
- `saved` and the saver still come from the plain play. The saver is still appended to `jokers_removed` last.
- The clearing route is unchanged.

**What game over's round end does and does not run (checked on the installed 0.2.3).**
- The joker loop in `end_round_body` still runs with `game_over` set. Popcorn's mult decay (20 to 16) and Turtle Bean's
  h_size decay (5 to 4) happen on the -1e300 clone. No ScoreResult field reads them, and the clearing route has
  always had the same property.
- Everything queued does not run: Mr. Bones', Gros Michel's (odds 1), Popcorn's (mult 4 to 0) and Turtle Bean's
  (h_size 1 to 0) self-destructions, and the held Blue seals' Planets (G265: the return comes before the hand-card
  pass).
- So no round-end removal or creation reaches the compared fields. Scoring-time effects (Glass breaks, Ice Cream,
  Seltzer, DNA, 8 Ball) are present on the -1e300 clone and equal 42404f6.

**New fixtures** (`saved_py.py`, seeds 770023-770035). I edited `saved_py.py` because the brief asked for a new Dusk
fixture; that file is this helper's own script and was not in the edit list. All of them are saved on every honest
combo on 42404f6:
- `sv12_bones_dusk`; `sv12_bones_dusk_glass` (Dusk with Glass cards, two Oops, so breaks are certain);
- `sv13_bones_turtle_bean`; `sv13_bones_all_round_end` (Gros Michel at odds 1, Popcorn, Turtle Bean, Blue seals);
- `sv14_bones_ice_cream`, `_seltzer`, `_sixth_sense`, `_dna`, `_8ball`;
- `sv14_bones_before_ice_cream` / `sv14_ice_cream_before_bones` (the order in `jokers_removed`: [1, 0] and [0, 1]);
- `sv15_bones_popcorn_last` / `sv15_bones_turtle_last` (both due to self-destruct this round end).

Data: `saved.jsonl.gz`, 35 records, sha256 `34822b70822b400d0c9f67c71b432ac585982dfed618fba2fba18e81f88ab171`. The
first 22 records come from the same script on the same seeds.

**Tests (`tests/test_rs_score_saved.py`, 47 pass).**
- `test_acrobat_saved_play_fails_closed` is deleted. It is replaced by `test_last_hand_readers_saved_exact`:
  - on Acrobat, Dusk, and Dusk with Glass, every compared field equals 42404f6 under `full=True`, with `saved` True;
  - Acrobat's x3 is in the totals, and Dusk with Glass has destroyed cards on both engines.
- `test_round_end_effects_absent_on_saved_plays` (it replaces `test_saved_round_end_effects_kept_off_the_fields`)
  covers 5 fixtures with round-end effects:
  - the plain clone ran the round end: Planets made, or jokers gone beyond Mr. Bones;
  - the -1e300 clone removes and makes nothing;
  - the result has `jokers_removed == [0]` and `joker_creates == []` and equals 42404f6.
- `test_saver_order_in_jokers_removed` checks the saver-last order.
- `test_every_compared_field_equal_on_rust` now covers 34 fixtures, all bit-equal on every compared field with no
  class and no route error. Across the 35 records the `saved` counts (42404f6/Rust) are: low 120 True/True and
  46 False/False; high 124 and 42; legacy 166 False/False. There are 0 mismatches, 0 classes and 0 route errors.
- **Not exercised:** Sixth Sense's destruction. The fixture's hand holds three 6s, so no single-6 structural combo
  exists, and Sixth Sense never fires on either engine. It still covers a saved play with Sixth Sense held.

**Parity sweeps.** `test_rs_score_support.py` on the 2.1 / 2.3 data gives `parity_saved_f1.json`, identical to
the pre-follow-up `parity_saved.json`: 2.1 has 0 saved combos; 2.3 has 3 True/True per honest bound; 0
unexplained, 0 route errors.

**Suite.**
- `JRU_P1_STRICT=1 tests/test_rs_*.py tests/test_fast_enumeration.py`, run after the last code edit: **432 passed,
  0 failed, 0 skipped** in 3,618 s on one core. Log: `/tmp/jru/stage2_saved/suite_f1b.log`. The total includes the
  47 saved tests and the other helper's test files present at collection time.
- An earlier attempt on the same code is unexplained. Its log (`suite_f1.log`) showed one `F` at about 25% before the
  1-hour background limit killed the run at about 75%, so pytest never printed which test failed.
- The full rerun passed every test. I cannot say which test failed or why: it may be a flaky test, or a file the
  other helper changed between the two runs. My own changes did not change between the runs.
- The suite now takes 60 minutes against 14 minutes earlier today: it holds 60 more tests, and
  `test_rs_honest_gate.py::test_honest_A_gate_on_every_21_record` alone takes 437 s.

**Still open:** issue 2 (an empty hand and deck lets Rust end the round with any `hands_left`). Issue 3 now costs one
extra -1e300 clone per saved `full=True` combo, the same as before. Issue 4 (the roll check on a saved
`full=False` low board reads the plain clone, which ran the round end) is unchanged.

### Follow-up 1, issue 9a: empty hand and empty deck (settled by fixture; the engines differ)

**Fixtures.** `saved_py.py` builds two fixtures on seeds 770036 and 770037. In both, the whole deck goes to the
discard pile, the hand is cut to 5 cards, and the play is the whole hand. Before the play there are 3 hands left, the
round chips are 4,000 of a 10,000 blind, and the play does not beat the blind.
- `sv16_empty_bones` holds Mr. Bones; `sv16_empty_no_bones` holds no joker.
- Each record also carries 42404f6's honest preview of the whole-hand combo (`whole_hand`) and the real play through
  42404f6's env (`real`).
- Data: 37 records, sha256 `c82a97916d6384454e122d799b990ec35ff3b91d5df4a66a8129b1b1786501ac`. The first 35
  records come from the same script on the same seeds.

**Result.** The two engines differ.

| | 42404f6 | Rust 0.2.3 |
|---|---|---|
| Preview, Mr. Bones (`full=True`) | `saved` False, `jokers_removed` [] | `saved` True, `jokers_removed` [0] (legacy, low and high) |
| Real step, Mr. Bones | `selecting_hand`, hand 0, deck 0, 2 hands left, chips 4,180, Mr. Bones kept | `round_eval`, Mr. Bones gone, `won` False |
| Real step, no joker | `selecting_hand`, empty hand, 2 hands left: nothing left to play | `game_over`, `won` False |

All other fields are equal (total 180 and 15 on both engines). In the no-joker fixture the preview fields are all
equal, and only the real step differs.

**Lines.**
- **Lua** `game.lua:3056-3058` and `:3063-3064`, `Game:update_selecting_hand`: `if #G.hand.cards < 1 and
  #G.deck.cards < 1 [and #G.play.cards < 1] then end_round() end`. The trigger lives in `game.lua`, not in
  `state_events.lua`. `end_round` (state_events.lua:87-114) then runs the game-over test and Mr. Bones' save.
- **Rust** `flow.rs` `update_selecting_hand`: the same two checks call `end_round()` (local checkout 3717d24; the
  behaviour above is from the installed wheel).
- **42404f6** `game.py:784-797` chooses the next phase only from "blind beaten" or "`hands_left <= 0`", and otherwise
  draws (nothing) and stays in `selecting_hand`. `scoring.py:1000-1005` (`score_hand`) saves only when
  `hands_left == 0`.

**Reading.** This is a rule-fix candidate (call it `empty_hand_deck`); I have not patched it. Rust follows Lua.
42404f6 leaves a stuck state: an empty hand with hands left, which the project's wrapper would see as a dead end.
- In the scorer, only `saved` and `jokers_removed` differ, and only on a play that empties the hand with the deck
  empty.
- In live play (the C and T gates), the difference is the round's ending: game over, or Mr. Bones' save, instead of
  42404f6's stuck `selecting_hand`.
- The admission row needs these Lua, Rust and 42404f6 lines, the two fixtures, and a check of whether 42404f6's
  dead-end count in the panel data ever hit this state.

**Test.** `test_empty_hand_and_deck_rule_fix_candidate` (2 cases) pins both engines, preview and real step. The
parity sweep does not include the two fixtures. `tests/test_rs_score_saved.py`: 49 passed. I did not rerun the full
suite for this test-only addition, because `scripts/rust_score.py` is unchanged since the 432-pass run.
