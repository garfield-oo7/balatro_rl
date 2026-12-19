# Training throughput on the M5 Pro

This branch measures how fast the unchanged No-AO policy can learn. It makes no claim about win rate. The reference is a Git archive of `77565a0b`. The first verified change is `463a40d0`. See [STATE.md](STATE.md) for the current acceptance decisions.

## What changed in each wave

### W1, Metal training and the lock — 463a40d0

The lock alone moved the three-copy median from 54,412 to 58,749 steps/s at Step-0 and from 49,044 to 54,087 at 100M. All five pairs won in both cases. Each process holds the lock only during the minibatch call. It can prepare the next batch, copy weights and collect observations while a peer uses the GPU. The default is on. Set `BALATRO_GPU_FLOCK=0` to disable it, or point all participating copies at one owner-controlled file with `BALATRO_GPU_LOCK_PATH`.

W1 also parallelizes shop gradient work, stages active shop decisions compactly, splits seven column sums, packs the second staging pass with four GCD ranges and a prefix sum, and fuses the policy loss only when the caller does not need to check KL first. Metal retains safe math and precise floating-point functions.

One mistake in the first port was to judge it by the first optimizer update. At Step-0 its largest weight difference after 20 minibatches was 1.1921e-7, within the numerical limit. On the fourth shop-stress rollout the optimized agent visited 2,248 shop/pack rows and the reference visited 2,250. The new reduction order had changed the action stream. Keeping each accumulation in the old order while parallelizing the loads removed the difference. The separate slot and shop-output reductions stayed in their original form. At 100M the three-copy median cycle was 432.1 ms with the original pair, 458.5 ms with just the new shop-output reduction and 438.3 ms with both changes.

**W1 timing.** Five interleaved pairs per workload. Speeds are medians across blocks, in steps per second across all copies. The p95 is the 95th percentile of individual rollout times, using nearest rank. All 20 speed comparisons favored W1.

| Weights | Copies | Reference | W1 | Reference p95 (ms) | W1 p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 1 | 22,968 | 23,804 | 393.7 | 385.4 |
| Step-0 | 3 | 52,112 | 57,983 | 613.8 | 477.9 |
| 100M | 1 | 22,171 | 24,755 | 408.8 | 369.3 |
| 100M | 3 | 45,032 | 57,192 | 614.4 | 501.6 |

I initially timed rollouts 5–16 of 19. In two W1 blocks the fastest process finished training up to 0.889 s before the slowest measured interval ended. I recalculated every early arm over rollouts 5–14. The timing harness now requires all copies to be training throughout each measured interval and runs a longer tail. No trial was dropped.

The W1 invariant suite passed 256 checks and skipped three. After removing the slower reductions, 61 targeted tests passed. The four-rollout trajectories, first 20 minibatches, repeat runs and resume tensors matched the archive exactly. The 20-deal V3_SMOKE result files matched in both evaluation modes after removing elapsed time. No script reordered a joker.
