# Ablation A (v3.0-myopic): one-page hypothesis (13 Dec 2026, written before launch)

Track: exploratory (`ADVICE.md`, section 7: "1-page hypothesis before launch; shared `scripts/v3_eval.py` readout
after. No prereg, no council"). Plan item: `ADVICE.md` section 3, item 2, and Week 2, item 2.
Owner, 13 Dec, about 15:10 SGT: the MacBook is free for training and evaluation until 10:00 SGT on 14 Dec; "just start
on it".

## Question

v3.0 won 8.3% of V3_DEV games (249 of 3,000; copies 6.6%, 11.8%, 6.5%; `data/v3/v3_dev_eval.csv`). v3.0 changed
many things at once: the observation (`obs v3`), the action set, the shop-aware critic, a longer horizon (gamma 0.998,
GAE lambda 0.98) and the skip-neutral reward. Does the gain come from the long horizon and the reward, or from what
the network sees and can do?

## The one change

The recipe is `ABLATION_A` in `tests/test_v3_trainer.py`: v3.0's `RECIPE` with only `--gamma 0.99`,
`--gae-lambda 0.95` and `--reward legacy` (blind +1, ante +1, win +10, loss -1, step -0.02). The test
`test_recipe_command_lines_parse` asserts that nothing else differs. Seeds 1, 2, 3 are v3.0's, so each copy sees the
same training deal stream as its v3.0 twin.

- **Code:** e89087c3, the head v3.0 trained on, with the same native module (`_native.abi3.so` sha256 d8ebfb0f...,
  loaded from `jobs/v3/run/native/python` through `.venvs/py-v3`). So this run does **not** include the day-1 visit-cap
  crash fix (b4b9e215), the softlock-as-loss change or the skip-tag logging. v3.0 didn't have them either. If a copy
  crashes on the visit-cap error, it is reported and not restarted automatically.
- **Steps:** 30M, not the 20M that `ADVICE.md` names. `ABLATION_A` keeps v3.0's 30M learning-rate and entropy
  schedules. Stopping at 20M would compare a half-annealed run, and shortening the schedule would change a second
  thing. 30M takes about 10.5 h at about 800 steps/s per copy, which fits the owner's window.

## Hypothesis and how it is read

If the long horizon and the skip-neutral reward carry the gain, the myopic copies win clearly less. Read on V3_DEV
(1,000 deals per copy, greedy, V3AO1, `scripts/v3_eval.py`, as for v3.0), with `ADVICE.md`'s exploratory rule:
- **v3.0's settings matter:** pooled win rate at least 2-3 points lower than v3.0's 8.3%, with at least 2 of 3 paired
  copies lower.
- **They don't matter much:** pooled win rate within about 2 points of 8.3%. The gain would then come from the
  observation, actions and critic, and v3.1 can choose its horizon on other grounds (speed, stability).
- **The myopic settings are better:** pooled win rate at least 2-3 points higher, with at least 2 of 3 copies higher.
  Then v3.1 takes them.

Mean blinds beaten, ante-by-ante boss clears and skips per game are secondary readouts. Three copies per recipe are
few: copy-to-copy spread in v3.0 was 6.5-11.8%, so a difference under about 3 points is not a reading.

## Running rules (as night 1 after its gate)

- Gate A6 at 10 minutes: at least 450 steps/s per copy (`time/steps_per_second_window`), `ref_overflow_total` and
  `subsampled_total` 0, no NaN.
- Guard (`guard_v3a.sh`): stop all copies if a 5 s RSS sample is over 8 GB, a copy's RSS is over 6.5 GB at 2
  heartbeats in a row, swap grows across 3 heartbeats, free memory falls under 15%, `jobs/v3a` passes 8 GB, or an
  overflow or subsample total is not 0.
- `--stop-at 09:40` SGT with a resume bundle, and a backstop kill at 09:50. Expected finish about 02:30 SGT.
- Afterwards `eval_queue_v3a.sh` runs the V3_DEV evaluation (about 20 min), and the readout follows in the morning.

Launch log rows: `notes/decisions/v3/night2_launch_log.tsv` (times in UTC).
