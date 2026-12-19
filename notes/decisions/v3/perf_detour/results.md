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

### W2, checkpoints and rollout bookkeeping — b0daddd8

The unchanged job asks for two recent recoveries, a checkpoint each million steps and named milestones. Without an explicit `--ckpt-updates`, it now saves after the first six updates and at the first update to cross each retention threshold. In an uninterrupted 100,007,936-step copy this schedules 101 checkpoint pairs including the last, down from 2,035. The named 30M and 60M checkpoints land at 30,007,296 and 60,006,400. The schedule is relative to the warm-start anchor, named steps are absolute, and a stop still saves at its boundary. The separate final model is unchanged. **A crash can now cost about a million steps of work** between milestones. Set `--ckpt-updates 6` for the former recovery frequency.

The writer hashes ZIP bytes on the way out and flushes each temporary file to disk before publishing the bundle and then its ZIP. A damaged or incomplete ledger cannot authorize pruning another recovery. The trainer keeps the existing heartbeat interval of one rollout. It buffers deal records in 64 KiB blocks and flushes at rollout boundaries, capture and close.

Known trainer callbacks still receive every step and episode. Custom callbacks retain full step locals and immediate reward updates. The C++ reward normalizer processes rows in their original order and adds terminal-value adjustments after normalization. Generalized advantage estimation, which computes the training targets from rewards and value predictions, keeps the original rounding between operations. A compiler contraction would have fused a multiply and add, so separate rounding is enforced explicitly.

In five interleaved blocks per case W2 beat the archive in all 20 pairs. Three-copy medians were 52,758 → 64,221 steps/s at Step-0 and 52,026 → 61,283 at 100M. The corresponding rollout p95 values fell from 600.0 to 439.5 ms and from 570.6 to 451.3 ms. The single-copy medians were 23,551 → 25,198 and 22,601 → 25,916.

A separate three-copy test measured 24 updates after the initial checkpoint. The logging and checkpoint share fell from 13.3 to 4.3 ms at Step-0 and from 15.2 to 4.2 ms at 100M with I/O changes alone. The paired gains from that change were 5.8% and 2.3%. A macOS storage scan coincided with some blocks, and the incremental rollout result varied significantly. I retained these observations and followed up with a comparison that held the checkpoint schedule fixed.

- Step-0 paired throughput gain of 3.9% with 8/8 wins. Median block time fell from 422.1 to 404.4 ms per rollout.
- 100M paired throughput gain of 4.2% with 8/8 wins. Median block time fell from 409.2 to 389.4 ms per rollout.

The last check ran two mirror-image schedules of eight six-update periods. It compared the middle four updates of each period at identical rollout indices, training seeds and losses. The clean-shell suite passed 262 checks with three skips. All nine seed and workload combinations matched every archived rollout and optimizer update tested. The resume and evaluation checks passed.

## Checks against the archived code

The reference starts with the public observation digest `64cabfd48d1777cd4f3517ca5464fc3ed852110324bbe5b90d292d6ffa8eda06`. The stock native module SHA-256 is `f54126f2b97a7fea846fb8e648e59005f1e4b99c4c46546606e1443ad7b17e69`. The jackdaw source commit is `02635fb9654c23359ad422b77a8da5937c4f622d`. All commands used the shared Python interpreter directly. Through W3 the shared environment supplied the unmodified native module.

**Rollout and update comparison.** Each of Step-0, shop stress with menu weight 12, and the real 100M policy ran for 32,768 steps. I compared each observation channel, masks, actions, normalized rewards, episode starts, values, log probabilities, advantages, returns, the float64 reward statistics, CPU generator state, last observations, game records and the exact deal log. I also compared all policy parameters, the final gradient and both Adam moment arrays, then read the trained ZIP and compared all Adam counters, moments and the saved resume state. Repeating the same run checks determinism separately.

For training seed 1 the first rollout contained 134, 2,081 and 3,377 shop or pack rows of 8,192, respectively. The three deal logs had 3,484, 1,079 and 253 rows. Training seed 2 produced 3,519, 1,046 and 252 rows. Training seed 3 produced 3,556, 1,066 and 258. The 100M case initializes from `v3_noao100m_s1/final.zip` with a fresh deal stream. These three training seeds exercise one late checkpoint, so they cannot measure variation between independently trained agents.

**Resume.** The stop check forced the deadline on the second boundary, after 8,192 steps. A mismatched backend was refused before changing the run files. Correct resume to 16,384 steps matched a straight run exactly, including 40 Adam steps. Each complete log matched its archived counterpart byte for byte. The split log contains the same eight additional resume audit records as the original. Removing just these yields the uninterrupted log of 1,810 deal records.

**Independent CPU comparison.** For one 2,048-row minibatch from each workload I replayed the same permutation through the CPU policy and Adam. The largest weight difference was 1.1921e-7 in each case. Minimum gradient cosine was 0.999999999856, and the largest absolute loss difference was 1.431e-6. This checks CPU agreement separately from comparing all 20 Metal minibatches against the archived trainer.

**Evaluation.** V3_SMOKE used 20 fixed game seeds, two workers, two chunks and the same 100M-plus-four-rollout checkpoint. I compared both the regular and fast AMX routes, including both per-game files. The code pins from `native_eval.code_pins()` are `bfd5239ab1302f84a99e8dbed800351e79c9040f10a52726c35daae3748e4732` for `native_eval.py` and `6ccb82b557da03959e037eb9c1631a3a9406135c6928be1d42896d44ecbd762f` for `joker_order_check.py`.

**Full-suite exceptions.** At W2 the entire Python suite returned 1,225 passes, 132 skips and 19 failures. Every failure reproduced when I invoked that case against `77565a0b`. One test required the loaded native extension to be under this checkout. Three required the retired pre-Rust worktree. I extracted its two files from the documented commit `38087c5` under a disposable home and all three tests passed. The others concerned the legacy Dagger counter, an archived evaluation row count, a hidden-card assertion, ten old v1 observation-difference cases and two historical model registries. I left those assertions and fixtures unchanged.
