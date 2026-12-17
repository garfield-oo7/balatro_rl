# AO cut: response to the design reviews (Astra, Neon)

Reviews: `ao_cut_design_astra.md` and `ao_cut_design_neon.md` (design at a4ea3eaa). Each claim was checked against the
code or by running it before anything changed.

## Astra 1 / Neon 1a: the old path cannot start from a `scripts/`-only export

Confirmed. `public_view.digest()` reads `native/crates/balatro_native/src/*.rs` next to its own `scripts/` and raised
`FileNotFoundError` on the first try. Fixed before the proof ran: the scratch export is now
`git archive 50f606de scripts native` (`proof/equiv.py setup`). Both sides load the same `balatro_native` build.

## Neon 1b: spawn workers do not inherit `sys.path`, so the old leg may silently run the new code

Refuted by measurement. On this Mac `multiprocessing.get_start_method()` is `spawn`. A probe in the scratchpad
(`probe_spawn.py`) put the old export first on `sys.path` in the parent and imported `v3_eval` and `rust_shop_panel`
inside two spawn workers. Both workers loaded the files from the old export: CPython's spawn preparation sends the
parent's `sys.path` to each child. The two legs also could not have swapped silently. The new `v3_eval` imports
`v3_play`, which does not exist in the old export. The old `v3_eval` imports `rust_shop_panel`, which the new path never
loads (`tests/test_v3_play.py` asserts that no RULES module is loaded in a real game).

## Neon 2: the `--joker-layer` refusal in `check_args` against the recorded-recipe tests

Accepted as written. The refusal stays in `train_ppo_baseline.check_args`. `tests/test_v3_trainer.py` parses the four
recorded AO recipes (RECIPE, ABLATION_A, ABLATION_A2, V31) with the parser only, for their history diffs, and
`test_the_recorded_ao_recipes_are_refused_now` asserts that `check_args` refuses each one. `parse(NO_AO)` still
passes, so `prelaunch_check.sh` line 21 is unchanged. `--joker-layer ao1` and `JokerOrderLayer` are gone from the
test file (commit 44a49fe1).

## Neon 3: the stream-list guard in `tests/test_data_csv_gz.py` goes empty

Confirmed: `v3_play.py` writes no `.csv.gz`, so pointing the regex at it would fail `assert written`, and without that
assert the check would pass on nothing. Fix, with the deletions: the guard checks the stream names of the committed
`data/**/shop_baseline/*/*.csv.gz` files against `gzip_data_csv.STREAMS`. This test belongs with the deletions because
it still imports `rust_shop_panel` and `shop26_stage_c`, and both of those are on the deletion list.
