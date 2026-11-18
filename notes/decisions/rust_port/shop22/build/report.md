# shop22 build report (implementation sub-agent, 18 Nov 2026)

Built from the frozen plan `notes/decisions/rust_port/shop22_plan.md` (sections 3, 4, 6, 7, 8, 12, 12b) and Sol r3's
implementation interpretations, on branch `shop22-build` in `jobs/shop22/build`, based on 312276c15. Not pushed, not
merged. No panel, smoke, Stage A, Stage B or training was run. The coordinator runs the smoke.

## Commits

| Commit | What |
|---|---|
| 0e30fa303 | RB beside R in `replacement_rule.py`; arms RBAO and LH2RBAOa4; RB streams; `--shop22-production A|B` guard |
| 2d4aaa436 | Tests 1-6; shadow fields that never read as "none"; a pre-flight failure taints the firing |
| 1e3895ff1 | `scripts/shop22_check.py` and the test 7 fixtures |
| 24a676f80 | Tests tightened after the advisor review: a real divergent game goes through the checker, the record's chips are checked at Antes 4 and 6, and the no-peeking test uses a state with a real choice |
| (this commit) | This report |

## Files changed

- `scripts/replacement_rule.py` (+541 lines, nothing in R changed). New: `BOSS_TABLE` (23 bosses of Antes 4-6, from the
  pinned engine's `generated.rs`), `boss_record`, `boss_spec`, `boss_flag`, `apply_boss`, `pillar_pool`,
  `BossEstimator`, `evaluate_rb`, `fire_rb`, `RBTracker`, `rb_config`, `RB_BUILDER` (the test-only switch),
  `RULE_LABEL`.
- `scripts/rust_scripted_shop.py`: arms `RBAO` and `LH2RBAOa4` (flag `rb`, never `rao`); the RB firing in `_play_seed`
  before AO; retention hooks; `SHOP22_BLOCKS` / `check_shop22_deal` called in `ShopController.start`; row fields
  `rb_*` and the streams `rb_log` / `rb_track`.
- `scripts/rust_shop_panel.py`: `RB_STREAMS`, `arm_streams`, the `rb` identity block, `run_job` refuses an RB arm unless
  `ACTIVE == CONFIG` and `RB_BUILDER is True`, the summary fields, `rb_log.csv` / `rb_track.csv` in `record`, and
  `--shop22-production A|B`.
- `scripts/shop22_check.py` (new): `pins`, `validity` (gates validity, pins, shadow, prefix, loophole), `stage-a`,
  `stage-b`, `identity`, and the multi-`--out` combine.
- `tests/test_shop22.py` (new).

Identity digests at the final code: R `config()` 1a1ade4a... (unchanged; equals shop21's recorded digest). RB
`rb_config()` **896caa8cfac730fe46c580631677e39a2e07be37653afdb1676c4d3299515852**. Boss table
edb77546c1c29dba20293618cc6bd4d34d419cb84dccce0fcdeddde763291b1b.

## Test results (final code, Linux, one process each, run once)

Started 02:57 UTC (10:57 SGT), finished 03:02 UTC (11:02 SGT).

| File | Result | Wall time |
|---|---|---|
| `tests/test_shop22.py` | **80 passed**, 0 failed | 179.7 s |
| `tests/test_shop21.py` | **24 passed**, 0 failed (RAO / LH2RAOa4 unchanged) | 126.2 s |

What the shop22 tests cover (plan section 8):
1. Null control: with `RB_BUILDER = False`, RBAO plays games identical to RAO on 796020-796022 (traces, events,
   recorder streams, rows without the rule fields, firing by firing).
2. Builder vs engine, all 23 bosses, active and Chicot-disabled. Fixtures on deals 961020-961022 with jokers Bull,
   Bootstraps, Raised Fist and Baron, or Smeared and Pareidolia, plus Wild and Stone cards, `played_this_ante` history
   and level-2 hands for Arm. Each fixture is a real SelectBlind round. Checked:
   - exact: the record equals the engine's at the first decision, every field, at Antes 4, 5 and 6;
   - exact: every hand and deck card's flag equals the engine's, and the hand size equals the engine's;
   - score-equivalent: `preview_play` totals equal on every subset of the hand, under R's counters and the same RNG;
   - disabled: no flags, size restored, R's `small_blind_dict` record, totals equal the real disabled round's.

   A probe confirmed the fixtures are not vacuous: a neutral board differs from the engine on 2-218 subsets for every
   score-changing boss.
3. Scores equal R's for the ten no-effect bosses, for Water, Needle and Wall on a Bull / Bootstraps / Raised Fist /
   Baron board, and for seven bosses disabled by Chicot. A control shows an active Flint does change scores.
4. No peeking. Six bosses on a state where RB swaps. A shuffled deck, changed private fields and a changed Stone hidden
   base leave samples (with history), flags, size, record, scores and choice unchanged. Sol's duplicate-card /
   opposite-history regression passes with RB's Pillar re-sort and fails without it, on 961020 and on a shop exit.
5. Shadow = RAO's executed R at every firing through the first divergence on 796020-796022 (12 comparisons). None of
   these three deals diverges. The real-games checker test therefore forces The Psychic as B for the RBAO job only, on
   796021-796022, which gives a real `rb_only` divergence at 796021 visit 15. That game passes every gate,
   including the shadow and both prefix boundaries.
6. Forced failures, one fixture each. The attempt-counter tuples match Sol r3's table:
   - RB current or shadow current failure: (1,1,0,0,0);
   - pre-flight failure: (1,1,P,P-1,P-1);
   - RB or shadow replacement failure: (1,1,P,P,P).

   Each failure is counted once, the firing is tainted and never divergent, the other scorer still scores the pair,
   and a failed shadow is logged `scorer_fail` / `current_fail`, never a plain "none".
7. Checker fixtures cover:
   - identity: passes when only allowlisted timing keys differ; fails on a blind row, a state hash, a missing stream,
     a visit field, or an unpinned wheel;
   - platform pins: the Linux and Mac wheels pass, a third wheel is refused, and identity drift beyond the engine is
     refused;
   - multi-`--out`: a split passes; duplicates and gaps are refused;
   - boundaries: a shadow mismatch at the boundary fails; valid `rb_only`, `r_only` and `other_pair` boundaries pass;
     an earlier shop-prefix difference fails; an arm difference after a tainted firing fails, with the taint named;
   - shop21's cases with divergence in place of swaps: 45/450 and 8/150 at equality, failed gates with no route,
     Stage B exposure (40/400) and routes, the 1% failure share, rule 3's 30-swap minimum, sizing at the floor
     (304 -> N = 400) and the owner cap.

`shop22_check.py pins --stage A` and `--stage B` pass on this machine against shop17's and shop21's recorded
identities with the engine set aside (outputs only in the scratchpad, not committed).

## Measured RB time

- **0.85 s per scored firing** (mean of 7; max 1.01 s), on AO games, one process.
- R's own scored visit in the same final run: 0.42 s mean (shop21 null control).
- RB scores every board twice (RB and the shadow) and makes one extra estimator per firing, so it costs about twice
  R's time.

## Spec ambiguities and the readings taken

1. **Event label of RB's swaps.** RB's SellJoker / BuyCard steps carry R's label `RAO` (`rao.RULE_LABEL`) in events
   and decisions. Without that, a swap both arms make would give unequal events, and the exclusive prefix and the
   no-divergence identity would fail on valid games.
2. **Sizing multiplier.** The plan writes `s_A x 1.0533`; shop21 used `sqrt(149 / 134.311)` = 1.05326. I used the
   literal 1.0533 (`S_MULT`). The difference is negligible except exactly at a rounding boundary.
3. **Shadow fields.**
   - `shadow_decision` is R's own decision at the firing: what RAO's R does at the same state, with a failed pair
     skipped as R skips it. It is '' when the firing stopped before the shadow decided.
   - `shadow_outcome` adds `scorer_fail` (a shadow replacement board failed) and `not_reached` (RB's current board
     failed first).
   - RB's outcome when only the shadow's current board failed is `shadow_current_fail`.
   - The checker compares `shadow_decision` with the control's R.
4. **A pre-flight failure taints the firing.** Section 3 lists `preflight_fail` among RB's failures and says any RB or
   shadow failure taints.
5. **Pads** (ShopBoard's inert deck fillers) get no boss flag: only pool cards are flagged. Under an active Pillar the
   pad template is taken from the re-sorted pool.
6. **Chicot** disables B when a non-debuffed `j_chicot` is on the board, the engine's `has_joker_center`. Like the
   engine, the check also looks at the consumables area; Smeared and Pareidolia are read the same way.
7. **Water's `discards_sub`** = `max(round_resets.discards + round_bonus.discards, 0)`, as `new_round_body` sets
   `discards_left`. Needle's `hands_sub` = `round_resets.hands - 1`. Both are pinned by test 2.
8. **The no-divergence identity also compares the events.** The plan lists the game row, the blind rows and the step
   counts; "end to end" supports adding events, and this is stricter.
9. **Stage A's control pin** = shop17's recorded AO identity plus `rao = replacement_rule.config()`; shop21's Stage A
   identities were never recorded in `data/`. Stage B's is shop21's recorded LH2RAOa4 `identity.json`. Both are
   compared with the engine set aside.
10. **Rule 3** counts every `rb_only` and `other_pair` swap, including swaps after a game's first divergence. Swaps
    are joined to `rb_log` on (deal, visit).
11. **`identity`** reads `results.json[.gz]` and compares the checkpoint lines when `ckpt/` exists. A game missing from
    one side's checkpoint fails; a folder without `ckpt/` is compared on results alone.
12. **`boss_met`** (the boss actually met) is filled at game end: the key of the first Boss blind row with
    `blind_no > blinds_done`. It is '' when the game ended first.
13. **Exit position** for the by-exit print = the slot of the last completed blind row before the firing.
14. **The RB identity block** `rb` replaces `rao` in the RB arms' identity. It holds R's `config()` (with its digest),
    the boss table and its sha256, and the builder contract; it has its own digest.

## Things the coordinator must check

- **Stage A time estimate.** RB costs about 0.85 s per scored firing against R's about 0.4 s. RBAO is therefore slower
  than RAO; the smoke should re-measure before the plan's "under 15 minutes" estimate is trusted.
- **LH2RBAOa4 has never been played.** The tests play AO-based arms only; the smoke is LH2RBAOa4's first game.
- **`blind_on_deck`.** ShopBoard writes `blind_on_deck = "Small"` on RB's boss boards. A test on six active bosses
  with Bull and Bootstraps showed the engine's real value `"Boss"` moves no total. The Ox reads
  `current_round.most_played_poker_hand`, which the engine writes at the end of a Boss round, so a shop base already
  holds the value the next boss round uses.
- **The smoke must go through the production script** with `--test-block 961000 10` in the checker. `block_of`
  accepts 961000-961009 and refuses the identity deals 961010-961019.
- **No deal outside the allowed sets was played.** Games ran only on 796020-796024; engine fixtures used
  961020-961023.
- **Process note.** I appended to my own new or changed files (`replacement_rule.py`, `test_shop22.py`) with shell
  `cat >>` heredocs; no other tracked file was touched that way. Scratch probes were written under the session
  scratchpad only.
- The untracked file `notes/decisions/rust_port/shop10/build/regression_run.sh` in the T3 worktree is not mine and was
  not touched.
