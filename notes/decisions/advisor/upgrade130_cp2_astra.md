# [Jackdaw 1.3.0 checkpoint 2 review](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/advisor/upgrade130_cp2_astra.md)

## Blockers for No-AO training and scoring

**Judgment at `58aaa6ce`.** Proceed with the digest re-pin. I found no blocker in the hashed sources, no change to reward or policy decisions, and no reason to rebuild before 6.5. I would withhold the joker-order headline if the recorder streams are incomplete or the shortcut fails its own check.

**The summary can silently undercount lost blinds.** In a read-only probe of [the synthetic fixture](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/tests/test_joker_order_check.py:425), copy A had four hands and one lost blind with two rescues. Removing that blind's row or emptying `joker_order` changed the headline to zero. Duplicating a rescue row raised the hand count from three rescues to four. All three summaries passed. Removing the stream entirely returned `None` even with the check pinned on. I found no evidence the normal writer drops these rows.

[The join](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/joker_order_check.py:268) correctly counts each lost blind once per copy and deal, including repeated antes. It checks only that each order row has a hand. [The summary](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/v3_eval.py:592) refuses self-check mismatches but accepts missing data, `premise_fail` and errors in alternative orders. Before publishing, require matching unique hand and order keys by deal and step, a blind for each hand, and one game-end and mechanics row per deal. Compare hand counts with recorded PlayHand counts. Keep old outputs readable when no check was promised. Treat failed searches as incomplete and report skipped hands separately. These checks can live outside the digest.

## Native scoring and replay

[T0](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/tests/test_native_eval.py:40) compares the trainer's one-environment vector and scoring environment on the same actions, including masks, observations, raw rewards, terminal observations and end info. It checks hashes before decisions. Training normalizes rewards only. RunFace invalidates the table and snapshot after each step and reset. V3 leaves the mask unchanged. T1 and T2 check blind, hand, action and end rows. The final-boss test covers both outcomes. Jackdaw's `run_won` excludes a final-boss loss even when the raw win flag is set.

[Rust replay](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/native/crates/balatro_native/src/py.rs:482) borrows the environment immutably, swaps on a cloned game and plays on a fresh clone of that order. It uses the live action conversion without stepping the wrapper or drawing from the table generator. The saved on/off test matched actions, hashes, streams, wrapper state and table RNG across 460 hands. The agent-order replay checks hash, phase and total.

**Shortcut judgment.** I found no counterexample for Red Deck, White Stake. Copiers force full search or a skip. The trace excludes Baseball Card's multiplier targets. T4 checks all permutations on 571 hands with two to six jokers. Above six, only four constructed hands had exhaustive comparisons. Moving a single block cannot test every interleaving. One small cap error is reproducible with seven sensitive jokers and two separated free ones. [The planner](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/joker_order_check.py:90) adds the agent's order to 40,320 block orders, yielding 40,321. Dagger counts disappearing neighbours, so Madness can get misattributed.

## Launch and resume

- [The CLI](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/v3_eval.py:642) offers only development and confirmation deals. E1 injects a test block. Give the smoke its own non-panel block. The A2 supervisor's evaluation arguments still fit. Remove AO, update the run root, gate on `ao_check` and omit unapproved automatic curves. The tiny native test covers checkpoint reuse, `ao_check` and finalization.
- Launch and recovery entries must agree on play flags, native route, observation version, digest and jackdaw commit. AO copies are refused. Evaluation pins the loaded binary and recorder configuration. Recording a different training binary hash is reasonable across build paths. Verify the job's own module and digest before each night's start. [Training resume](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/scripts/train_ppo_baseline.py:640) checks flags and replays saved state without enforcing that source digest. A changed digest could cost night two before scoring refuses the copy.
- **Explain the Number.** The reported 12% is the best of two passes per mode over 16 driver games, none above six jokers. The timings exclude worker startup and panel writes. Use it as a rough estimate.

## Closed rounds

Preserve the historical pins. Allow the exact reviewed recorder revisions for 1.3.0 separately from the digest update. Round 30 checks those files before the digest. Shop26's missing manifest also hides a stale import list. Its `CODE_FILES` omits `native_eval.py`, now imported by `play_seed`. Round 31 expects 0.2.3 and no score API. I verified `py-j130` reports official 1.3.0, wheel `8c0598e5`, native module `e27ded40`, jackdaw `8a26e59a` and digest `ba50e1b7`. Missing archives do not establish a V3 regression.

I used source, saved logs and read-only probes. I did not train, evaluate, rebuild or reinstall.
