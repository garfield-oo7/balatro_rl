# shop06 build: blast radius (11 Nov 2026, build thread mcp:38af4b58)

Change (plan section 4 step 1): (1) `scripts/blind_recorder.py`, a passive wrapper under `HandEventWrapper` in every
arm of `rust_shop_panel.py`; (2) `scripts/fading_ban_rule.py` and arm "AF" in `rust_scripted_shop.play_seed`;
(3) `rust_shop_panel.py`: identity keys `recorder` (every arm) and `af` (arm AF), the new streams in checkpoints,
merge and CSV export, a refusal to overwrite an existing `shop_baseline` folder, `--ownshop-name`, `--overwrite`;
(4) `scripts/shop06_check.py` (gates, exposure, readout; reads files only).

## What it does beyond the diff
- **Every panel cache from before this build is refused.** The identity gains `recorder: {version 1, ...}` in every
  arm, so an old `--out` checkpoint stops with "cached games from another model, engine or flags; use a new --out".
  Intended (plan step 1 provenance). Also hits `shop_offers_check.py` (it builds its identity from `identity()`):
  re-running an old offers-check `--out` needs a new folder. No pass in flight uses one.
- **Re-recording is now explicit.** `record()` refuses any existing `shop_baseline/<agent>+ownshop` or
  `<agent>+shop<arm>` folder unless `--overwrite`. Two existing tests re-recorded into the same folder on purpose and
  now pass `overwrite=True` (`test_rs_shop_panel.py` second-recording test, `test_panel_compare.py` stale-offers test).
  `scripted_shop.py` and `lookahead_shop_panel.py` have their own `record` functions and are untouched.
- **Arm A runs.csv is unchanged in columns** (AF fields only in arm AF rows); `panel_compare.py` compares the recorded
  `+ownshop` folder against a fresh job and lists the new identity key `recorder`.
- **The recorder reads a snapshot (`Game.to_dict`) at each blind entry, blind end and game end, and the engine's
  `last_score` view after each PlayHand.** Pure reads through `snapshot_of`'s per-step memo, which `play_seed` shares:
  a memo filled earlier returns the same content. Cost: measured in step 2.
- **Arm AF calls the policy differently only on decisions where the rule removed an entry** (`greedy_pair`: one
  `get_distribution`, masked twice). Every other decision of every arm still calls `model.predict` as before.
  `greedy_pair` refuses a policy with `sell_rule` set (it would differ from `predict`); the shop04c finals carry none
  (checked on the Mac before the freeze).

## The facts it is safe because of (to prove by running real code on the Mac; Linux runs nothing)
1. **The recorder changes no game.** `test_shop06_recorder.py::test_recorder_on_and_off_play_the_same_ten_games`:
   ten 796xxx deals with shop04c_s1, (step, action, state hash) traces, rows and events equal with and without it.
   Panel level: the G1 row (`panel_compare.py` against `shop04c_s1+ownshop`, gate 1).
2. **Every recorded field is the snapshot field of the step it names.** The oracle tests (fresh `to_dict` after
   every step, above the recorder), with the Boss-ante, CashOut, loss, truncation and dead-end boundaries.
3. **AF bans exactly the two keys, only in Antes 4-7 and the shop phases, and Gros Michel stays legal.** Pure rule
   tests; engine states with real Popcorn / Ice Cream / Gros Michel cards in the shop and in an opened Buffoon pack;
   ante 3 and 8 play as arm A.
4. **The changed-choice hook equals `predict`.** `greedy_pair` vs two `predict` calls on every decision of three
   796xxx games with a trained model, with RNG and training-mode checks.
5. **Nothing recorded is lost.** Merge keeps every stream of every chunk; a cache line without the streams is refused;
   `record()` refuses before writing anything.

## Risks kept
- Snapshot field names were read from the engine source (`snapshot.rs`), not from a running game; the Mac tests are
  the first run (a KeyError there is a recorder bug to fix, not a reading).
- `blind_open` in `game_end` is derived from the last blind row; a game ending on the step a blind is beaten counts as
  not open (by design).
