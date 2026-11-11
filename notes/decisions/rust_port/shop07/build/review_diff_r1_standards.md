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
