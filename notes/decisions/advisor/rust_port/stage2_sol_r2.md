# Stage 2 council, round 2 — GPT-6.1-Sol

Verdict: **AGREE** on commit `015ef84`. No blocking objection or required change remains. Both of my round-1 objections are resolved. I support Stage 2 passing, subject to the other council review, and admit the narrow G36 case described below.

Scope: round-2 and round-1 briefs, my round-1 review, `git diff 87c0b73 015ef84 -- scripts tests`, frozen plan row 2 and its bounds/encoder requirements, follow-up build notes, exporter/sidecar provenance, relevant Python/Lua/Rust sources and targeted tests. At review time HEAD is `85c7c28`; `git diff 015ef84 HEAD -- scripts tests` is empty. `git diff 0f7f078 015ef84 -- scripts tests` is also empty. The supplied gate therefore covers the reviewed implementation. I inspected `/tmp/jru/suite_s2_r2.log`: 440 passed, followed by seven Python converter checks passed. I did not rerun the full suite or measure speed.

All diagnostics used CPU 6, one thread, with Python bytecode and pytest cache writes disabled. No training, panels, forbidden game seeds, commits or sub-agents. Only this review file was written.

## 1. Saved Acrobat/Dusk: resolved

`scripts/rust_score.py:575-579` now derives `saved` and the saving joker from the plain play, then reads effect fields from a second clone with round chips set to -1e300. It leaves the hand count intact. `_kept_in_round` at `:592-605` requires equality of the six scalar score fields and the game-over phase. The old expected-exception test has been replaced by exact parity checks.

`tests/test_rs_score_saved.py:103-119` compares all 11 agreed fields across legacy/low/high, including the new fixtures. `:132-147` explicitly checks Acrobat, Dusk and Dusk with Glass, with saved=True, Acrobat's x3 and actual Glass destruction. `:150-176` proves the plain clone runs additional round-end removals/creations, the negative-chip clone does not report them, and the final result equals Python. Saver-last ordering is checked at `:179-182` and covered by the full-field comparisons.

I checked v0.2.3 `crates/jackdaw-core/src/round.rs::end_round_body`, plus the relevant end-of-round joker branches. The description “no round-end effect” is too broad literally: the joker loop runs before the game-over return, with immediate mutations including Popcorn/Turtle Bean decay, Egg/Gift Card values and other joker counters. Queued removals and held Blue-seal creation do not run. This does not invalidate the route: `_effects` (`rust_score.py:629-634`) reads identity/removal/creation, not the changed joker counters; scalar score fields come from the original play and are checked against the edited play. Each trial is a clone. I found no new compared-field discrepancy caused by these immediate mutations.

The Sixth Sense fixture does not fire destruction, as the brief discloses. It is not evidence for that effect; the direct scoring-time implementation and the other destruction/creation fixtures support the route without treating that fixture as coverage it lacks. A firing saved-Sixth-Sense regression would be a useful refinement, not an unresolved counterexample.

## 2. Transferred observations: resolved

`tests/parity/exporter.py:197-215` exports actual source-state fields: blind identity/chips/effects, round chips, hands/discards, phase and pack return phase. It does not export observation values. I compared the blind/scalar formulas with installed 42404f6 `env/observation.py:749-764,802-813`. `scripts/obs_compat.py:131-164,184-197` reconstructs the record and post-round flag from these fields. Native `apply` is unchanged.

The golden sidecar generator (`stage2/build/golden_obsrec_py.py::record`) checks seed/step/phase, the entire converted snapshot and every original observation key against the existing golden record before writing the state-derived record. Thus the sidecar is tied to the same state rather than supplying expected feature columns independently.

`tests/test_rs_obs_compat.py:123-128` now requires all 2,251 observations equal, with shape/dtype/key/value comparisons through `diff_cols`. The old blanket `obs_compat_installed` class is deleted in `test_rs_feat_support.honest_record`; honest A requires global equal on all 2,151 records (`test_rs_honest_gate.py:38-44`). The face-down comparison likewise has no column exclusion. Mutation controls exercise corrupted record fields, corrupted expected columns and a withheld record, and require real comparison failures. They replace the previous set-membership-only control.

These changes restore the frozen requirement rather than amending it. I found no field in `obs_record` that is invented from the expected observation or unavailable in the source state. The record remains explicit transfer context; callers needing transfer parity must pass it, rather than expect the record-free pass-through to reconstruct lost history.

## 3. Gate and round-1 follow-ups

The two exceptions that prevented my round-1 acceptance are gone. My earlier acceptance of the regenerated non-panel walks/minimums, discard intermediates, converter audit/round-trip, rare fixtures, 300-game C integration coverage and disclosed speed measurement stands. Combined with the clean strict gate, Stage 2 now meets its row without a weaker observation or full-result contract. This is a parity verdict, not a claim that Rust met the speed forecast or that Stage 3 callers are already ported.

I also checked the round-1 Opus changes in the diff: skipped gate tests become failures under `JRU_GATE=1`; the shared `matched_diff(..., skip=False)` replaces the second comparator; mapping paths are pinned with explicit widenings and the pending-deck F drift is fixed; the cost sanity test uses CPU time. I independently reran the mapping-path assertion. Checkpoint-trajectory speed and Stage 7 cost remain in the separately authorised optimisation work, as recorded. No new required change arises from these follow-ups.

## 4. G36: admit the empty-hand/deck round-ending case

I directly checked Lua `game.lua:3056-3058,3063-3064`, Rust v0.2.3 `flow.rs::update_selecting_hand`, Python 42404f6 `engine/game.py:784-797`, and upstream `11580aa:docs/parity/gaps.md` row G36. Rust follows Lua: exhausted hand and deck end the round even with hands remaining. Python otherwise remains in selecting_hand. `tests/test_rs_score_saved.py:254-281` pins both transferred fixtures (game seeds 770036/770037), with/without Mr. Bones, preview and real step. The only preview differences with Bones are saved and jokers_removed; without Bones the preview fields agree and the real terminal phase differs.

I additionally ran the fixed-effect-off control missing from the committed test: move one existing discarded card to the end of the hand, preserve the empty deck and original five-card combo, and rerun. Neither board has a held-card scoring effect (only Bones, or no joker), so this prevents exhaustion without changing this combo's score. Both low and high then match the original Python fixture on all 11 fields, saved=False, and the real step stays selecting_hand with one card left. This isolates the exhaustion trigger instead of merely naming an upstream fix. Reproducer, with the same one-core environment used below:

```python
import sys, copy
sys.path[:0] = ['tests', 'scripts']
import test_rs_score_saved as V
from jackdaw.core import Game
from jackdaw.engine.actions import PlayHand
V.rs.set_rng_mode('copy')
for fid in ('sv16_empty_bones', 'sv16_empty_no_bones'):
    rec = V.recs()[fid]
    d = copy.deepcopy(V.T.snap_of(rec))
    d['areas']['hand'].append(d['areas']['discard'].pop())
    g = Game.from_dict(d)
    sc = V.rs.Scorer(g, view='honest')
    cb = rec['whole_hand']
    lo, hi = sc.bounds(cb['view_combo'], full=True)
    for name, got in (('low', lo), ('high', hi)):
        assert not V.T.diff_fields(cb[name], got, sc._d)
        assert got.saved is False
    g.step(PlayHand(card_indices=tuple(cb['view_combo'])))
    assert str(g.phase) == 'selecting_hand' and len(g.hand) == 1
```

Admission covers this exhausted-hand/deck trigger and its consequent save/loss, not every behavior grouped under upstream G36 (for example zero hand size). Keeping the off-control as a permanent regression is recommended; the executed, reproducible control above supplies the admission evidence now. No owner amendment is needed for this evidenced game-rule correction. Historical panel incidence is useful later; no panel was accessed or required for this parity decision.

## 5. Independent validation

Both commands used `taskset -c 6 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 JRU_GATE=1 JRU_P1_STRICT=1 /home/lostcase/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider`:

- `tests/test_rs_score_saved.py tests/test_rs_obs_compat.py`: **76 passed**, no failures/skips.
- `tests/test_rs_honest_gate.py tests/test_rs_honest_facedown.py tests/test_rs_convert.py -k 'mutation or mapping_paths'`: **14 passed, 31 deselected**, no failures/skips.

Total independently rerun: **90 passed**. G36's additional four bound comparisons and two real-step controls also passed. Full-suite evidence remains the supplied 440 + 7 clean run, independently inspected rather than claimed as my rerun.
