# shop07 build, review-diff round 1 (af4922b...aa7f31e)

Two read-only Opus sub-agents (Standards, Spec), reports verbatim below; dispositions at the end.

## Standards

# shop07 build, review-diff r1: Standards (af4922b...aa7f31e)

Read-only review; nothing run. H = hard (a documented contract is broken), J = judgement call.

## Arm A comparability
- No hard violation found. `rust_shop_panel.arm_streams("A")` returns RECORDER + AF streams, the same keys as before, so the cache check, `extra` and `got` are unchanged. AO/LH branches are guarded by `ctrl.ao`/`ctrl.lh`/`ao_null`, and `record` writes `ao_firings.csv`/`lh_decisions.csv` only for their own arm.
- J: `play_seed` now wraps **every** arm and reads `run_wrapper_of(env).env._inner._max_steps` (Message Chains, private access). For arm A the change is a save and restore that does nothing. It would raise an AttributeError on an env stack without `_inner`. `jor.fire` repeats the same reach-in (`rw.env._inner`). A public `RunWrapper` cap API would remove both.
- J: `ao_null` is a parameter used only by tests, threaded through the production `play_seed`/`_play_seed` signature (Speculative Generality).

## lookahead_hand_rule.py
- J (strong), **Duplicated Code**: `honest_lookahead` copies `rb.Lookahead.greedy_playout`, `value` and `options` line for line, and only `best_play` is swapped. `LookaheadHand.choose` repeats `ScriptedPlayer.hand_action` (play-if-clears, `max(acts, key=...)`, `pick_discard`). A later fix to `rust_baselines.Lookahead` will silently miss LH (Shotgun Surgery). Fix: make the scoring function a parameter or attribute of `rb.Lookahead`.
- H-ish, **private globals**: `choose` reads and writes `rs._rng_mode` and `rs._nopeek_seeds` directly. rust_score's docstring (line 5) names its public surface (`set_rng_mode`, `rng_mode`, ...), and that surface has no way to save and restore the counter. `tests/test_shop07_lh.py:123` relies on the same private name. Add a public context manager to rust_score.
- J, **Seed collision**: the NOPEEK base `deal*10^9 + k*10^5` gives each call 10^5 seeds. Nothing asserts that one depth-2, 8-draw search takes fewer than 10^5 Scorer builds (roughly (1+K)·8·(1+(1+K)·8·(1+hands)), about 4·10^4 at K=10 keep sets). The test checks only that the bases are unique, not that the ranges are disjoint.
- **Reward leak**: no leak found in the hand. Face-down hand cards are removed, the deck is sorted canonically, and the independent RNG never takes the API (clone) route (`rust_score._init_api` returns False when `seed` is set). J: the copy still carries face-down **jokers** and the snapshot's `rng` section. The honest view should be confirmed to drop or ignore both.

## joker_order_rule.py
- J: `config()` is a function, while `fading_ban_rule.CONFIG` and `blind_recorder.CONFIG` are module constants.
- The rule runs at test time; it is not a reward term. It complies with `notes/design_ideas.md`.

## rust_shop_panel.summarize
- J, **Duplicated Code / Shotgun Surgery**: the `ao_*` key tuple hard-codes `jor.Tracker.COLUMNS`. Use `jor.Tracker.COLUMNS` instead. `lh_no_visible` is counted per game but left out of the summary.

## Spec

# shop07 build, review-diff round 1: Spec axis

Read-only review of diff `af4922b...HEAD`. The `VALUES` rows were not checked one by one against `joker_main_table.md`.

## (c) Implemented, possibly wrong
1. **Face-down cards in LH.** The plan wants unknown cards "treated as unknown, through a deterministic unknown-card representation" (plan :138-139). The build removes face-down cards and drops every table entry that touches one. Under The House, Wheel, Mark or Fish, LH can therefore never play or discard those cards. That shrinks the action set; it is not a representation. The freeze review should accept this explicitly, or the build should use a placeholder card.
2. **NOPEEK seeding** "from (deal, decision index)" (:130). Each decision gets 10^5 counter seeds, and nothing asserts it stays inside them. An overflow would reuse seeds across decisions. Add an assert.

## (a) Missing or partial
1. "Antes 1-4 of every LH game identical to arm A's" (:140-141): only one deal (797013) is tested. `shop07_check validity` has no panel check against G0.
2. "choose the swap by the moving joker's instance id" (:79-80): `fire` picks by position and checks the sort_id only after the step. Safe, because the final order is asserted.
3. "firings and swaps per game by ante; copy jokers' targets before and after" (:118-119): the readout gives per-ante totals, not per-game rates, and reduces copy targets to a count of copies that copy nothing.
4. "the build checks it with the engine scorer" (:199): the Q2 board (147 vs 126) is checked only on the surrogate.

## (b) Not asked for
1. LH's `no_visible` fallback keeps the network's choice. The plan says the lookahead "replaces" every PlayHand or Discard (:125-126).
2. For copies 2-3, G0 compares events, hand_events and visits byte for byte. The plan asks for "blinds, outcome, steps, wins" (:94). This is stricter than the plan.
3. "only when the resolved target is `blueprint_compat`" (:61-62): the build follows the engine, which never reads the flag. A test asserts the flag is true for every valued key, so S comes out the same. Record this at the freeze.

## Consistent with the spec
S/P/M/R, no-op order, copy chains, edition order, the step cap, NextRound re-resolution, the LH search fork, the canonical deck, validity, exposure, and the rescue denominator.

## Dispositions (build thread)

Fixed:
- Private rust_score globals -> public `rust_score.rng_context(mode, seed_base)` (restores mode and counter object,
  reports seeds used); LH uses it. Test: restored after an exception.
- Duplicated Lookahead code -> `rust_baselines.Lookahead(..., scorer=None)`; LH passes `honest_best_play`; the three
  methods are rust_baselines' own (default behaviour unchanged; `test_rs_lookahead.py` rerun).
- Seed overlap -> span 10^7 per decision, base deal x 10^12 + k x 10^7, asserted per decision (`seeds_used` tested).
- Swap chosen by instance id -> `fire` re-finds the moving joker by sort_id before every swap.
- LH Antes 1-4 equal to arm A on the panel -> `shop07_check.py validity --control <G0>` checks every LH deal's Ante
  1-4 blind rows against G0 (required for LH).
- Readouts -> per-game firings and swaps by ante; copy-target transitions on changing firings.
- Q2 example engine-checked (all 24 layouts; the search's choice is the engine's best).
- `summarize` uses `jor.Tracker.COLUMNS`; `lh_no_visible` added.
- `test_af_resume...` regression (my stream change): `run_job` again returns every stream key (AO/LH logs empty for
  other arms); checkpoint lines and CSVs stay arm-specific.

**Superseded (freeze candidate):** the unknown-card item below was replaced by the placeholder card and no fallback
(Sol code r1, fixed in 9190abb); the G0 item by gating on the plan's comparisons only, extra files as non-gating
diagnostics (Sol freeze r1.1).

Kept, for the freeze review: unknown cards represented as absent (face-down cards never played or discarded by LH;
network kept when nothing face-up is offered) - documented in the pre-registration; G0 stricter than the plan for
copies 2-3 (extra files compared byte for byte); S follows the engine, not the `blueprint_compat` flag (equal on every
valued key, tested); `ao_null` test hook and the `_inner._max_steps` reach (documented); `config()` function (it
computes the table hash).
