# Stage 2 council, round 2: Opus 5.5 review

Reviewer: Claude Opus 5.5 (`claude-opus-5-5`), 9 Nov 2026. Brief: `stage2_brief_r2.md` (round-1 brief and my round-1
review `stage2_opus.md` read first). Commit reviewed: 015ef84; fix diff `git diff 87c0b73 015ef84 -- scripts tests`.

**What changed while I worked.** HEAD moved to df03a1d during the review. That commit adds
`test_empty_hand_and_deck_switched_off_control` (G36) and Sol's round-2 file. I read the new test (section 3). I did
not read `stage2_sol_r2.md` before writing, so this review stays independent.

**Limits kept.**
- Read-only apart from this file. No commits. No panel or pilot seeds.
- `taskset -c 7`, one core. `-p no:cacheprovider` on every pytest call, so no `.pytest_cache` was written.
- One scratch file, `/tmp/jru_opus_bd.rs` (a copy of upstream `batch_d.rs`), was made and deleted in the same command.
- No sub-agents. I consulted the built-in advisor tool twice: before writing, and before the final reply.

## Verdict: AGREE WITH CHANGES, no open objection

The changes below are wording only. Making them needs no round 3.

**Blocking: none.** Both of Sol's round-1 objections and my own C1-C3, R1, R3 and R5 are resolved in the code. I
checked each fix and ran its tests. Stage 2 meets plan:159, and nothing in the fixes weakens the row.

**Required changes. These are wording only. They should land before the gate is recorded, and I need no further round
for them.**

- **W1. Mark the superseded decisions in `stage2.md`.**
  - Decision 10, second bullet (`stage2.md:119-120`, "`global` outside a round on installed states (860)") still
    stands as an accepted class.
  - Decision 14 (`:130-139`, "1,388 of 2,251 equal, accepted as decision 10's class") does too.
  - The tests now assert the opposite: 2,251 / 2,251 equal, and `honest_gate` has no `global` class
    (`test_rs_honest_gate.py:38`, `test_rs_obs_compat.py` `test_transferred_states_stay_equal_through_the_env`).
  - Line 257's general "Follow-ups supersede" sentence does not reach the numbered decisions. Add "Superseded by
    council round 1 (Sol objection 2): 2,251 / 2,251, class removed" to both entries, so the record does not
    contradict the gate.
- **W2. Scope the G36 admission row** (section 3):
  - cite Rust as `v0.2.3 crates/jackdaw-core/src/flow.rs:658-673`;
  - admit only the first half of upstream's G36: hand, deck and play empty end the round;
  - name the second half as not admitted and not exercised.

**Refinements (no Stage 2 number depends on them):**

- **R6. `obs_record` and [123] after an out-of-round Luchador sale** (section 4b). In that case the installed record
  takes 42404f6's `disabled` value. The native path would keep the value from the last hand-play row (the G12 pass-through
  in the `obs_compat.py` docstring). So the installed path would hide G12 there. That case is unexercised today: 0 of
  863 + 860 + 860 + 43 installed out-of-round records carry `disabled=True`. Add a sentence on this to the
  `record_from_fields` docstring, and pin that count at 0 in `test_rs_obs_compat`, so a future data set that reaches
  the case gets looked at.
- **R7. Honest limits of the installed-state equality.** For [13], [14], [18]-[20] and [122]-[129], the record holds
  the same state fields that 42404f6's encoder reads. The 2,251 / 2,251 result therefore tests the layer's formulas and
  the record plumbing. It does not test the timing rules. The evidence for rules B, C, D, H and A is still Stage 1's native
  lockstep (1,054 steps, 0 differing). The fix is still correct: it transfers state, not columns. Say this once in
  `notes_9_10.md` Follow-up 3, so nobody later cites the 2,251 as timing evidence.
- **R8. G36 impact check.** `notes_saved.md:250-251` says the admission row needs "a check of whether 42404f6's
  dead-end count in the panel data ever hit this state". I found no record that this check was done. It reads
  existing dead-end logs and CSVs and runs no seed, so the coordinator can do it within the limits. It does not block
  admission, because the Lua lines settle the rule. It tells the owner how often the old engine soft-locked here.
- **R9. Make the gate log carry its own switch.** The head of `/tmp/jru/suite_s2_r2.log` shows only dots, so the log
  does not prove that `JRU_GATE=1` was set. For this run I take the switch from the task prompt. Add a
  `pytest_report_header` to `tests/conftest.py` that prints "JRU_GATE=1: skipped gate tests fail" when the switch is
  set. Then every later gate log records it.

## 1. Round-1 objections

| Item | Resolved? | What I checked |
|---|---|---|
| Sol B1: saved Acrobat/Dusk refused under `full=True` | **Yes** | See 1a below. |
| Sol B2: transferred observations replaced by a column exclusion | **Yes** | See 1b below. |
| Opus C1: skips fail at gate runs | **Yes** | See 1c below. |
| Opus C2: face-down coverage statement | **Yes** | `stage2.md:212` names the 4 injected SWAP states and the 0 natural ones, and lists the natural evidence. |
| Opus C3: Decision 9 citation, one diff function | **Yes** | See 1d below. |
| Opus R1: dead skip in `test_rs_obs_compat` | **Yes** | The `paired` and attribution-skip code is gone. The one `pytest.skip` left (`:194`) covers a missing 42404f6 install, and `JRU_GATE=1` turns it into a failure. |
| Opus R3: mapping paths pinned | **Yes** | See 1e below. |
| Opus R5: cost test under load | **Yes** | `time.process_time`, with a 50 ms sanity bound (`test_rs_feat_ported.py:78-88`). It passed on this box. |

**1a. Sol B1, the saved Acrobat/Dusk route.**
- `_play` now takes `saved` and the saver from the plain clone. It takes the effect fields from
  `_kept_in_round(..., game_over=True, chips=-1e300)` (`rust_score.py:576-579`). That clone must score as the plain
  play did and must end at `game_over`, otherwise the route fails closed (`:600-606`).
- `hands_left` is no longer edited. Acrobat and Dusk therefore read the same last hand on both clones.
- `test_last_hand_readers_saved_exact` checks all 11 fields on sv11 (Acrobat), sv12 (Dusk) and sv12 Dusk + Glass, with
  `saved` True. The Acrobat fixture's own 42404f6 mult is 3.0, so the last-hand effect is really exercised.

**1b. Sol B2, transferred observations.**
- `ObsCompat.installed(record)` calls `record_from_fields` (`obs_compat.py:131-164, 184-197`).
- `exporter.obs_record` reads state fields only: the blind and its debuff config, chips, hands, discards, the phase and
  the pack return phase (`exporter.py:197-215`).
- The `obs_compat_installed` class is removed from `honest_record` and from `_compare` in the face-down test.
- The mutation controls exist in three files:
  - `test_rs_obs_compat.py`: 6 record fields and 5 columns;
  - `test_rs_honest_gate.py:90-115`: 3 columns, 3 record fields and no record;
  - `test_rs_honest_facedown.py:78-103`.
- A missing record falls back to pass-through. That makes the comparison fail, as the "no record" control shows, so the
  fallback cannot pass silently.

**1c. Opus C1, the gate switch.**
- `tests/conftest.py` hooks `pytest_runtest_makereport`. The gated files have no module-level skip, no `importorskip`
  and no `xfail` (grep), so every skip goes through the hook.
- **Probe I ran:** `JRU_SAVEDDATA=/nonexistent_opus` on `test_rs_score_saved.py::test_saved_needs_full`.
  - With `JRU_GATE=1`: "1 error ... JRU_GATE=1: skipped gate test counts as a failure".
  - With `JRU_GATE=0`: "1 skipped".
- A `skipif` skip happens in setup, so the gate reports it as an **error**, not as a failure. The gate criterion to
  record is therefore "0 failed, 0 errors, 0 skipped". The r2 log's final line `440 passed, 1 warning` meets it, and
  `grep -ci skip` on the log gives 0.

**1d. Opus C3, the Decision 9 citation and one diff function.**
- `stage2.md:110` now cites both `card.lua:1467-1474`, where the pool is used, and `:4209-4224`, where it is built.
- `tdiff` is now `S.matched_diff(rs, py, skip=False)`.
- I checked the argument order. `a` is the first argument, so the `MOVE:` direction and the `canon.diff` order are as in
  the old `tdiff`. Only the value strings differ, and `tdiff` reads keys only.

**1e. Opus R3, the mapping paths pinned.**
- `test_mapping_paths_pinned_to_convert_py` reads the `MAPPING_PATHS` literal from the source.
- Every class must equal the source, except B and I.
- B and I each have their stated widening. Sample paths show the widening keeps the source's matches and adds only
  the stated paths.
- E and CHIPS are listed as not class-tested.
- `LAYER_PATHS` is deleted.

## 2. Gate (plan:159)

Every row item from my round-1 table still holds. The fixes only make the evidence stronger:
- The `obs_compat_installed` class is gone. `global` is 2,151 / 2,151 in the honest A gate, and the face-down fixtures
  (43 pack openings + 120 game overs, pinned at `test_rs_honest_facedown.py:70`) are compared on every key and element.
- The one fail-closed `saved` case (Acrobat) is now a parity case.
- Skips fail at gate runs.

The one loosened assert is `test_feature_cost_is_small`, which went from 5 ms wall time to 50 ms CPU time. It is not a
row item: the row asks for the speed table, and the table is unchanged. **Stage 2 meets its row.**

The gate run at 0f7f078 ran under `JRU_GATE=1 JRU_P1_STRICT=1`: 440 passed, 0 failed, 0 errors, 0 skipped
(`/tmp/jru/suite_s2_r2.log`), plus `check_convert.py` with 7 passed. That is the run the record should cite. The log
itself does not show the switches; I take them from the task prompt (R9).

## 3. G36

**Recommendation: admit the first half with the other ten, once W2 is done. Neither hold it nor send it to the owner.**

**Lines I read myself:**
- Lua `game.lua:3056-3058` and `:3063-3064`: `#G.hand.cards < 1 and #G.deck.cards < 1 [and #G.play.cards < 1]` calls
  `end_round()`.
- Rust `v0.2.3 flow.rs:658-673` (`update_selecting_hand`) does the same.
- Upstream `11580aa:docs/parity/gaps.md:56` lists G36 as fixed, with tests.

**Reproducer.** `test_empty_hand_and_deck_rule_fix_candidate` pins both engines on the preview and on the real step,
with Mr. Bones and without a joker.

**Switched-off control.** df03a1d's `test_empty_hand_and_deck_switched_off_control` moves one discarded card back into
the hand, so the same five-card play no longer empties hand and deck. Rust then equals 42404f6's fixture on all 11 fields,
with `saved` False, and the real step stays in `selecting_hand` with one card left. This is the same pattern the other
ten fixes have: the difference appears with the trigger and is gone without it. I read the test. I did not run it
separately: it is in `test_rs_score_saved.py`, which my targeted run included from the working tree.

**Scope (W2).** Upstream's G36 row has a second half: the game ends when the hand limit is 0 or less and the hand is
empty.
- Rust: `v0.2.3 flow.rs:152-161`, `draw_from_deck_to_hand`.
- Lua: `functions/state_events.lua:356-359`.
- 42404f6 has the soft-lock instead.

Nothing in Stage 2 exercises this half. Name it in the row as not admitted, with no reproducer, and as a Stage 3 item.

Detail for that item: Rust's pack test also excludes `PlanetPack`, but Lua excludes only Tarot and Spectral packs. That
is either a Rust-vs-Lua difference to report upstream or something I misread. Settle it before admitting the second
half.

**Impact.** In 42404f6, the stuck state shows as a dead end, which the wrapper truncates. In Rust, the round ends: a
game over, or a save by Mr. Bones. The state is rare and needs an empty deck. R8 is the frequency check.

## 4. New problems from the fixes

### 4a. The -1e300 game-over clone against 42404f6's `score_hand` effects

I looked for a reachable case where the effect clone gives other `jokers_removed`, `cards_destroyed` or
`joker_creates` than 42404f6's `score_hand`, or another score. I found none.

**Scoring cannot see the edit.**
- In v0.2.3, `gs.chips` is read only in these places:
  - `HandPlayedCheck` and `DisabledBossCheck` (`event.rs:233, 279`);
  - `end_round_body` (`round.rs:21`);
  - `evaluate_round` (`round.rs:328`);
  - Mr. Bones (`joker/batch_d.rs:781`).
- All of these run after scoring. Scoring itself only adds to `gs.chips` (`scoring.rs:661`).
- The score tuple guard (`rust_score.py:600-603`) fails closed in any case anyway.

**The game-over round end creates and removes nothing.**
- In `end_round_body` (`round.rs:19-41`), the end-of-round joker loop runs with `game_over` set. Then `game_over()`
  (`game.rs:282-286`) cuts the event queue back to `event_base`, so every event the loop queued is dropped (G265).
- I read every end-of-round joker handler in v0.2.3:
  - `banana` (`batch_a.rs:57-78`), Popcorn (`batch_b.rs:501-519`) and Turtle Bean (`batch_d.rs:757-773`) remove a
    joker only through `dissolve_later`, which is queued and dropped.
  - Egg, Gift Card, Rocket, To Do List, Campfire and Invisible Joker change only `ability` fields, which no compared
    field reads.
  - Rental (`round.rs:159-163`) is queued. Perishable only debuffs.
  - Mr. Bones saves only when chips / blind is at least 0.25. At -1e300 the ratio is negative, so he never saves on the
    effect clone. If the score were infinite, the clone would not end at `game_over`, and the route fails closed.
- Events queued before the round end stay in place:
  - scoring removals: Ice Cream and Seltzer (the sv14 fixtures check them, including the saver order `[1,0]` and
    `[0,1]`);
  - destroyed cards: Glass, in the Dusk + Glass fixture.

**Sixth Sense, which the brief says no fixture exercises.**
- Sixth Sense's `destroying_card` and Glass's shatter fill the same `destroyed` list, and both go out through one queued
  `RemoveCard` (`scoring.rs:586-634`).
- The Dusk + Glass fixture therefore covers the removal path Sixth Sense uses. A Sixth Sense fixture is still welcome
  in Stage 3, but I don't require one.

**A side effect I checked: `_check_rolls` on the low board.**
- `post` now comes from a clone that ran the game-over loop. In that loop, `banana` rolls `gros_michel` or `cavendish`,
  and To Do List draws `to_do`.
- Those keys are not in `plan.edits`. `to_do` is not among the checked keys at all. For `gros_michel` and `cavendish`,
  the check allows 400 advances and only fails on a roll of exactly 0.0.
- So the check is harmless here. Before this fix, the same path was already reached by any last hand that loses
  without a save.

**G36 through the saved route.** The play has hands left after it, yet the round ends. The effect clone reaches
`game_over` through `update_selecting_hand`, and the test pins `saved` and `jokers_removed` as the only differences.
This is consistent.

### 4b. `obs_record`: can it encode a value 42404f6's observation did not derive from state?

**No.** Every value comes from 42404f6 state fields: the stale blind's `key`, `chips`, `mult`, `boss`, `disabled` and
`debuff_config`, plus `chips`, `current_round.hands_left` and `discards_left`, the phase and `shop_return_phase`. No
observation column is read. The rules the layer applies on top are its own:
- rule D comes from the blind's slot;
- rule A comes from the slot being Boss;
- the post-round flag comes from the phase and the pack return phase.

**Where the record differs from the native record (R6).** The native layer copies [123] (`disabled`) from the last
hand-play row. The module docstring calls this the G12 pass-through: "[123] out of round stays the class B copy". If
Luchador is sold out of round on a stale boss, 42404f6 sets `disabled` True (`test_rs_g12_obs.py:4-5`). That state's
`obs_record` then gives [123] = 1, which matches 42404f6, while native Rust gives 0. So the installed path would hide G12
on such a state. The `test_rs_honest_gate.py` docstring says the record is seeded "as it would have written it
natively", and that claim is not exact here.

**How often.** I counted read-only, on core 7:

| Data set | Out of round | With a blind | Boss | `disabled` True |
|---|---|---|---|---|
| `cases_obs_r1` | 863 | 705 | 40 | 0 |
| honest `obsrec` | 860 | 645 | 46 | 0 |
| legacy `obsrec` | 860 | 645 | 46 | 0 |
| `fd_r1` | 43 | 27 | 1 | 0 |

The case is unexercised, and `test_rs_g12_obs` covers G12 on the pass-through route. Hence a refinement, not an
objection.

## Tests I ran

1. **The gate switch probe** (section 1c): error with the switch on, skip with it off.
2. **The targeted run.** Command: `JRU_GATE=1 JRU_P1_STRICT=1 OMP_NUM_THREADS=1 taskset -c 7 py-rust023 -m pytest -q -p
   no:cacheprovider` over these files:
   - `tests/test_rs_score_saved.py`, `test_rs_obs_compat.py`;
   - `test_rs_honest_gate.py`, `test_rs_honest_facedown.py`;
   - `test_rs_convert.py`, `test_rs_feat_ported.py`, `test_rs_feat_support.py`.

   **Result: 144 passed, 0 failed, 0 errors, 0 skipped, in 213.8 s.**
   - It ran on the working tree at df03a1d, so `test_rs_score_saved.py` includes the 2 G36 control cases that 015ef84
     lacks. `--collect-only` over the same files gives 144 items, both control cases among them. `scripts/` is
     identical between the two commits.
   - The run covers the honest A gate (76 s), the score-check replay, the 2,251 transferred observations, every
     mutation control, the face-down fixtures, the saved fixtures, the pinned mapping paths, the mapping classes and the
     cost test.
3. **The `disabled` count** (section 4b).

**Not rerun by me:** the rest of the 440, among them the native lockstep, the C acceptance, the T replay and the
rule-fix reproducers. For those I rely on the coordinator's gate log, `/tmp/jru/suite_s2_r2.log`: 440 passed, 0 lines
containing "skip". Their own files are unchanged since round 1. They share the changed `rust_score.py` and
`test_rs_support.py`, which I reviewed above.
