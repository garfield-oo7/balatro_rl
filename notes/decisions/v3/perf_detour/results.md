# Training throughput on the M5 Pro

This branch measures how fast the unchanged No-AO policy can learn. It makes no claim about win rate. The reference is a Git archive of `77565a0b`. The first verified change is `463a40d0`. See [STATE.md](STATE.md) for the current acceptance decisions.

## Verified throughput through W3

The latest accepted implementation is `83911afb`. It won all 20 paired comparisons with the archive. Three copies together delivered 65,882 steps/s at Step-0 and 64,742 at 100M. Training accounted for most of the improvement with three copies. That phase fell from 280.7 to 139.8 ms per rollout at Step-0 and from 202.2 to 122.2 ms at 100M. It includes both GPU work and waiting. The W4 timing comparisons appear separately below. None of them enter this table.

Each condition has five paired blocks. The Mac reported AC power on all 160 start and completion checks, at 89–90% charge with no thermal warning. I used a consistent order within each repetition, archive first, W2 for the three-copy cells, then W3. I measured updates 8–19 and checked that the other copies were running throughout. Startup and the initial checkpoint had already finished. The first row for each condition below is the archive.

| Weights | Copies | Code | Collect ms | Train ms | Log + save ms | Total ms | p95 ms | Steps/s per copy | Steps/s total | RSS MiB | Footprint MiB | Max footprint MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 1 | 77565a0b | 197.5 | 142.6 | 9.2 | 347.9 | 382.3 | 23,549 | 23,549 | 964 | 1,348 | 1,355 |
| Step-0 | 1 | W3 | 180.0 | 133.3 | 2.5 | 316.1 | 322.3 | 25,919 | 25,919 | 905 | 1,296 | 1,296 |
| Step-0 | 3 | 77565a0b | 263.3 | 280.7 | 11.2 | 560.0 | 617.0 | 14,628 | 43,946 | 976 | 1,354 | 1,369 |
| Step-0 | 3 | W3 | 237.3 | 139.8 | 3.7 | 373.0 | 423.1 | 21,961 | 65,882 | 921 | 1,306 | 1,312 |
| 100M | 1 | 77565a0b | 203.7 | 154.0 | 10.5 | 368.4 | 405.8 | 22,235 | 22,235 | 958 | 1,362 | 1,368 |
| 100M | 1 | W3 | 182.2 | 119.5 | 2.6 | 304.1 | 318.5 | 26,935 | 26,935 | 920 | 1,329 | 1,331 |
| 100M | 3 | 77565a0b | 280.3 | 202.2 | 13.2 | 533.4 | 608.2 | 15,357 | 46,268 | 986 | 1,387 | 1,397 |
| 100M | 3 | W3 | 252.0 | 122.2 | 3.7 | 379.6 | 405.1 | 21,581 | 64,742 | 946 | 1,352 | 1,357 |

The geometric mean of the paired throughput gains was 10.2% for one copy and 40.5% for three at Step-0. At 100M it was 20.7% and 33.9%. The approximate 95% intervals on these four estimates, using Student's t on log ratios, were 9.4–11.0%, 22.5–61.2%, 18.9–22.5% and 20.5–48.6% respectively. These intervals describe repeat-to-repeat variability on this Mac. They do not account for a fixed running order, a different machine or a different trained policy.

### How to read the timings

One rollout is 1,024 decisions in each of eight environments. Training uses five epochs of four minibatches of 2,048. There are no changes to the policies' legal actions, observations, deal stream, game rules, reward, optimizer schedule or joker order. The 100M case starts from the read-only training-seed-1 checkpoint at 100,007,936 steps. It uses its trained weights and optimizer state with the late learning-rate and entropy settings, then draws fresh deals for each training seed.

Each block ran one process or three separate processes. They used training seed 1 alone or seeds 1, 2 and 3 together. I timed from entry to collection until the end of training, including the interval between iterations. Collection time excludes checkpoint work. Training includes GPU lock wait, staging, minibatches and CPU synchronization. Logging plus checkpoint time includes the rollout-start boundary, recovery verification and the interval before training. The result excludes import, compilation, startup, and the final checkpoint and model on process exit. The full run is never charged an end-of-run save on every short timing block.

For a block I used mean seconds per update across its copies. The per-copy rate is 8,192 divided by that mean. The aggregate is the sum of separately observed copy rates. Reported phase times and rates are medians across blocks, so phase medians can differ slightly from the median total. The p95 uses nearest rank across measured per-process rollout times. Each memory value is a per-process maximum in MiB. Adding the peaks would count some shared resources more than once.

I used `ru_maxrss`, the largest `ri_phys_footprint` observed just after a measured update, and `ri_lifetime_max_phys_footprint` from macOS `proc_pid_rusage` version 4. The latter includes process startup and final saving. For comparisons I paired aggregate rates by workload, copy count and repetition, then took the geometric mean of the ratios. A pooled three-copy result gives the two workloads equal weight. With few repeats, one busy interval can change a small gain. All complete paired blocks stay in the report.

### Reproducing a block

I used `git archive 77565a0b` for the control, the worktree's `.venvs/py-j130/bin/python` and separate output directories under `/tmp/perf_detour_bench`. Each process started in its own source tree. The probe set `balatro_wrappers.RUNS_ROOT` to the block directory before invoking `train_ppo_baseline.main()`. The shared interpreter supplies the archived extension when `PYTHONPATH` is unset. For the new native build I set `PYTHONPATH` to the worktree's `native/python` and used the release wheel recipe in [the blueprint](blueprint.md). The interpreter, installed module and original training jobs remain untouched.

All blocks used `BALATRO_MPS_HYBRID=1`, `BALATRO_METAL_TRAIN=1`, `BALATRO_AMX_ACTOR=1`, `BALATRO_AMX_THREADS=2`, `BALATRO_PINGPONG=1`, `OMP_NUM_THREADS=1`, `VECLIB_MAXIMUM_THREADS=1` and `PYTHONHASHSEED=0`. The three processes started 400 ms apart and shared a per-user lock file. In three-copy blocks I measured only rollouts that ran while the other two processes were active. The control ignores the new lock setting.

```text
--policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304
--max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024
--batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --norm-reward
--seed-in-prefix --keep-ckpt 2 --torch-threads 2 --native-threads 3
--lr 0.0003 --ent-coef 0.03 --lr-schedule linear --lr-final 3e-5
--ent-schedule linear --ent-final 0.005 --schedule-steps 100000000
--keep-ckpt-at 30000000 60000000 --seed S --run-name sS --timesteps T
```

Here `S` is the training seed. `T` equals the starting step plus 8,192 times the total rollout count, including warmups and the trailing overlap check. The 100M case adds `--init-from PATH --reseed`. Its input SHA-256 is `fb404426be33e61b32dd4d9e88524266cabdb81ebbe9fb5d72de6e878fe98fdf`. The logged late learning rate was 0.00003 and the entropy coefficient was 0.005. The stress check set the existing menu weights to 12 before the first trainer synchronization. It never changed the legal action set.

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

**Callback follow-up, `2560ba5b`.** A private class flag alone could mistake a custom callback for a built-in. In the one-call prototype I also reproduced a nested callback list bypassing the check. The fast path now checks the trainer's original classes and methods and accepts a flat list only. A new test failed before the fix and passed afterward, including with the installed extension. The trainer's standard list remains eligible. This change has no separate speed claim.

In five interleaved blocks per case W2 beat the archive in all 20 pairs. Three-copy medians were 52,758 → 64,221 steps/s at Step-0 and 52,026 → 61,283 at 100M. The corresponding rollout p95 values fell from 600.0 to 439.5 ms and from 570.6 to 451.3 ms. The single-copy medians were 23,551 → 25,198 and 22,601 → 25,916.

A separate three-copy test measured 24 updates after the initial checkpoint. The logging and checkpoint share fell from 13.3 to 4.3 ms at Step-0 and from 15.2 to 4.2 ms at 100M with I/O changes alone. The paired gains from that change were 5.8% and 2.3%. A macOS storage scan coincided with some blocks, and the incremental rollout result varied significantly. I retained these observations and followed up with a comparison that held the checkpoint schedule fixed.

- Step-0 paired throughput gain of 3.9% with 8/8 wins. Median block time fell from 422.1 to 404.4 ms per rollout.
- 100M paired throughput gain of 4.2% with 8/8 wins. Median block time fell from 409.2 to 389.4 ms per rollout.

The last check ran two mirror-image schedules of eight six-update periods. It compared the middle four updates of each period at identical rollout indices, training seeds and losses. The clean-shell suite passed 262 checks with three skips. All nine seed and workload combinations matched every archived rollout and optimizer update tested. The resume and evaluation checks passed.

### W3, actor memory layout and parallel shops — 83911afb

In each group of four environments the actor now interleaves the four rows before three matrix products. This avoids the large temporary allocations seen with the original Accelerate layout. The shop critic and policy share packed inputs in a reusable buffer. The actor skips groups of 16 empty references and distributes the hand and shop work across the same workers. It keeps the original vector tanh and all finite-value checks.

I measured the candidates separately before the full comparison. Four mirrored three-copy comparisons per workload ran in a single training process per copy, reversing the order of actor variants. Each variant ran for nine updates. I timed the middle five, with every copy on the same variant. The percentage gains below use the geometric mean of paired aggregate-rate ratios. I weighted the two workloads equally.

| Addition | Step-0 | 100M | Both | Wins in eight pairs |
| --- | ---: | ---: | ---: | ---: |
| Share shop inputs, schedule shops and hands together | +4.74% | +2.43% | +3.58% | 7 |
| Interleave four input rows, on top of the shop change | +2.94% | +1.76% | +2.35% | 8 |
| Reuse Play and Discard work, on top of both | −6.38% | −0.29% | −3.38% | 3 |

The exact Play and Discard candidate stayed out. One Step-0 block was 21.9% slower with it. I kept that block in the calculation. The earlier screen also found the standalone change cost 3.05% at Step-0 and gained just 1.64% at 100M.

The clean-shell suite passed 262 checks and skipped three. The three training seeds across Step-0, shop stress and 100M matched the baseline observations, masks, actions, rewards, advantages, deal logs, weights and optimizer state exactly. The repeated seed-1 runs and stop/resume checks also matched. Both V3_SMOKE evaluation routes and AO checks passed.

**Fresh processes.** I interleaved the archived build, W2 for the three-copy cases and W3 five times per workload. Each process ran 27 rollouts. I timed rollouts 8–19, after the initial checkpoint, and checked the remaining eight kept every copy active. Totals below are median aggregate rates across the five blocks. Rollout p95 is in milliseconds.

| Weights | Copies | Archive | W2 | W3 | Archive p95 | W3 p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 1 | 23,549 | — | 25,919 | 382.3 | 322.3 |
| Step-0 | 3 | 43,946 | 64,507 | 65,882 | 617.0 | 423.1 |
| 100M | 1 | 22,235 | — | 26,935 | 405.8 | 318.5 |
| 100M | 3 | 46,268 | 62,024 | 64,742 | 608.2 | 405.1 |

W3 beat the archive in all 20 comparisons. Against W2, paired three-copy gains were +0.10% at Step-0 and +4.92% at 100M. W3 won 8 of ten pairs for a combined +2.48%. All 2,808 comparisons of logged training losses and all deal streams matched. The 160 power readings showed AC at 89–90% battery with no thermal warning. The early-policy estimate varies between the two tests. Most of the reliable benefit is in the shop-heavy workload.

#### How I chose the AMX operations

The first profile overstated time in the allocator. Only 23 of 1,148 samples of the original first actor multiplication showed the caller's named stack. Of those, six reached `_xzm_malloc_large_huge`. Most of the other samples were inside an unnamed BLAS kernel. The call did allocate, but a percentage calculated from just the named stacks is misleading. I used full-actor replays and wall time to make the decision.

| Experiment | What happened |
| --- | --- |
| Split the input at 2,048 columns | An isolated multiplication looked faster, but this still hit large allocation and the Step-0 actor grew from 163.3 to 166.8 ms. |
| Preallocate a BNNS matrix workspace | All four layouts changed the first actor product. The ordinary row-major layout differed in 487 of 512 output elements, with maximum absolute error 9.06e-6. |
| 4 by 16 NEON multiply | Exact with the same FMA order, but 41.1 µs versus 17.5 µs for the original first actor multiplication in the layout screen. |
| Interleave the four input rows for Accelerate | Original actor and critic samples included 6 and 12 hits in large allocation. The transposed actor, critic, full and short action calls had no sampled hits in 1,229, 1,189, 1,232 and 1,251 samples, respectively. Sampling cannot prove that no allocator call ever occurs. |
| Project shared shop prefixes first | This added complexity and brought no material improvement over packing once and sharing work between hand and shop rows. The 100M medians were 118.2 and 118.3 ms in replay. |
| Share all Play and Discard sums | Reordering the bias changed log probabilities by up to 4.77e-7. I rejected this. An exact candidate kept separate biased card prefixes and shared the maximum projection only where Accelerate adds the previous accumulator last. |

All five exact candidates agreed with the stock actor on actions, values and sampled log probabilities on 8,192 real inputs per workload. For production batches of four, the stock and candidate actors differed from dense CPU PyTorch by the same amounts. The maximum value and log-probability errors were 1.10e-6 and 9.54e-7 at Step-0, 1.19e-6 and 1.01e-5 under shop stress, and 3.70e-6 and 9.29e-5 at 100M. Changing the CPU reference batch to 64 increased its maximum late log-probability discrepancy to 1.47e-4. The 1e-6 optimizer gate applies to the change in weights after an update. The pointwise CPU differences predate this branch.

### W4, simulator and rollout calls

I measured two blocks per condition on an instrumented copy of W3. The table gives medians in milliseconds over 24 individual rollouts with one copy and 72 with three. A C++ timer covered policy inference. Python timers separated calls that start the opposite half of the simulator, calls waiting for it to finish, and event handling. The handoff column includes Python loop work, argument conversion, calling C++ and starting a simulator half. It excludes policy inference, waiting for simulator completion and processing events. The timers themselves cost time, so these figures guide the decision to build a prototype. The throughput comparisons use uninstrumented binaries.

| Weights | Copies | Collect | C++ policy | Simulator wait | Events and callbacks | Handoff | Handoff p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 1 | 181.5 | 158.9 | 5.7 | 6.3 | 8.6 | 8.9 |
| Step-0 | 3 | 254.4 | 207.6 | 13.4 | 14.4 | 16.0 | 22.3 |
| 100M | 1 | 185.5 | 118.2 | 52.4 | 3.4 | 8.8 | 11.3 |
| 100M | 3 | 268.7 | 177.4 | 58.6 | 9.6 | 18.4 | 23.1 |

The three-copy handoff exceeded 15 ms at both ends of training. That qualified the single-call driver for testing. The 100M policy also spent about four times as long waiting for the simulator as the Step-0 policy did. A separate replay of the three recorded action streams checked all encoded observations and masks, raw rewards, done flags and episode events. The installed module's three-thread medians for a full 8,192-step replay were 72.0 ms at Step-0, 62.6 ms under shop stress and 91.8 ms at 100M. Its p95 values were 72.4, 64.0 and 92.3 ms.

I rebuilt the unmodified crate from the pinned bundle in the worktree before changing the simulator. It reproduced all three recordings. The first attempt to time that build stopped at the idle check, before the first block. The headline comparison uses the originally installed module as its reference. The first mixed-import smoke script called a nonexistent top-level constructor and then assumed the wrong unseeded episode number. The corrected check uses `jackdaw._core.Game.new` and an explicit deal number, 785001, on both sides. Both import orders gave the same game-state hash.

#### R1, discard scoring

I tested three changes together. The scorer skips sorting when the only result is the maximum. It still removes duplicate hands and replays errors in the original order. The draw pool reuses a sorted prefix only when every card ID and public key matches, including the order of ties. The no-joker Small and Big Blind cases can keep a private draw pile across hand-only trials. Any trial that can change the board first restores the original pile. The live deck stays untouched.

I used the original installed extension as one control. I also rebuilt the original source and the changed source with the same compiler, wheel features and `-C target-cpu=native`. The installed binary has 3,672,136 bytes. The two fresh builds have 3,522,048 and 3,524,224 bytes. A comparison against the installed wheel alone cannot isolate the effect of the Rust changes. Each comparison calls for four alternating pairs at each stage with three copies, seven warmups, twelve timed rollouts and eight subsequent rollouts. The decision threshold is 2% on the geometric mean of the eight paired rates in the second comparison.

| Weights | Copies | Code | Collect ms | Train ms | Log + save ms | Total ms | p95 ms | Steps/s per copy | Steps/s total | RSS MiB | Footprint MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 3 | W3 installed | 255.8 | 135.7 | 3.9 | 395.4 | 462.9 | 20,722 | 62,167 | 921 | 1,313 |
| Step-0 | 3 | R1 | 240.0 | 136.6 | 3.8 | 379.2 | 483.0 | 21,608 | 64,825 | 918 | 1,312 |
| 100M | 3 | W3 installed | 264.1 | 124.0 | 4.0 | 392.1 | 446.8 | 20,910 | 62,738 | 938 | 1,359 |
| 100M | 3 | R1 | 248.3 | 122.1 | 3.7 | 374.6 | 399.2 | 21,867 | 65,603 | 943 | 1,354 |

The paired change was +1.29% at Step-0 and +5.22% at 100M. Across both, R1 won 7 of 8 pairs with a +3.24% geometric mean. I retained the Step-0 pair where the candidate lost 12.02%. All 1,134 loss comparisons and all deal streams matched. The Mac reported AC power at 90% throughout.

| Weights | Copies | Code | Collect ms | Train ms | Log + save ms | Total ms | p95 ms | Steps/s per copy | Steps/s total | RSS MiB | Footprint MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 3 | W3 rebuilt | 257.3 | 134.4 | 4.1 | 395.5 | 444.4 | 20,737 | 62,213 | 926 | 1,316 |
| Step-0 | 3 | R1 | 257.6 | 134.8 | 4.0 | 396.5 | 506.5 | 20,668 | 62,008 | 921 | 1,314 |
| 100M | 3 | W3 rebuilt | 248.2 | 121.2 | 3.8 | 377.7 | 433.4 | 21,698 | 65,101 | 945 | 1,357 |
| 100M | 3 | R1 | 238.6 | 123.9 | 3.6 | 367.2 | 395.5 | 22,310 | 66,930 | 950 | 1,360 |

The paired change was -2.88% at Step-0 and +3.72% at 100M. Across both, R1 won 4 of 8 pairs with a +0.37% geometric mean.

**Dropped R1.** Its three changes together fell short of 2% against the unchanged rebuild. The original installed binary and a fresh wheel differ enough that attributing the whole first comparison to Rust source edits would be misleading. The first attempt to measure the rebuilt control stopped before the first block when power switched to battery. I resumed on AC.

Both new builds reproduced all 24,576 recorded actions, observations, masks, raw rewards, episode boundaries and events. The candidate passed 71 release tests, with one ignored speed test, and 263 Python checks with two skips. All nine policy and training-seed comparisons, deterministic repeats, resume and smoke evaluations matched the archive. The candidate's observation source digest was `3172473c710896b48ae4bb7b046cf61526688aa8b1979ce17ba31fff2ac80128`. It changes when the Rust source changes. I kept the signed files, compared repeated evaluations without timing fields, then compared the same model with both binaries and the archived model excluding only the differing file identities and timings. All gameplay records and summaries agreed.

**Rust lint exceptions.** The pinned Rust 1.98.1 toolchain reported three errors under `cargo clippy --manifest-path native/Cargo.toml --all-targets -- -D warnings` on the untouched archive and on R1. Two suggest `as_chunks` in `fixtures.rs:115` and `nprng.rs:108`. The third concerns a boolean assertion in `obscompat.rs:877`. With the Python extension features on, the original also reported a mutable slice returned from a shared descriptor in `py_vec.rs`. R1 added no diagnostics. I left existing assertions and warning levels unchanged.

#### R2, one call for all eight environments

The W3 trainer called Rust and C++ at every half-step. In the prototype Python draws exactly the same uniform random numbers up front. Rust calls the existing AMX policy on the same two groups of four environments while the opposite group advances. In the first prototype a single pool supplies simulator workers and a helper for the policy. The calling thread can finish the job on its own. Rust returns the actions, values, log probabilities, rewards, done flags and events in step order. Python still applies the episode updates, truncation corrections, normalization, callbacks and advantages.

The driver runs only on the standard eight-environment stack with the original callback methods, three simulator threads and two actor threads. The Python package must expose the new native method. Older installations, custom callbacks and other layouts use the existing path. Setting `BALATRO_FUSED_ROLLOUT=0` forces that path with the same wheel for comparisons.

The native call acquires the binding's exclusive writer guard, checks every input slab against pinned storage, consumes a single-use actor handle under the Python interpreter lock, and joins workers before returning or unwinding. On error it reports the completed prefix and the affected half. An inexact compact observation returns control to the existing full-observation fallback. Regression cases cover lengths 1, 2 and 13, two consecutive rollouts, truncations, altered hooks, expired handles, non-contiguous inputs, two writers, an unreset environment in the second half and poisoned policy or value predictions. A trace on the actual command counted one native call for each 8,192-step rollout.

The mutable slice now borrows a local copy of the slab descriptor. The guard and the worker's exclusive slot claim protect the underlying storage. This resolved the original extension lint error and let Clippy reach additional integration-test fixtures. Three extra diagnostics appeared in `O_fixtures.rs` and `c_fixtures.rs`. I verified that both files were unchanged and rebuilt the archived source with only the local descriptor fix. The extension check then produced the same 20 diagnostics in nine categories on both versions.

I first ran the driver alongside the discard prototype while the Mac was too busy for timings. The full suite there passed 1,234 tests, skipped 131 and failed on the same 19 cases as the archive. I then removed the discard changes and rebuilt the driver by itself. It passed 67 release tests with one ignored speed test and 271 focused Python cases with two skips. I compared all nine training-seed and policy combinations, repeated the first seed, cut and resumed, and verified both evaluation paths. All 52 traced rollouts used exactly one call each. All 24,576 transitions in the independent replays matched. Both import orders reproduced the same game state. This candidate had source digest `12f3f8c821765b4cf7881f619297dadd1b2300f7ac7c49c58866c36b31d7364b` and module SHA-256 `5633ccd74347496dc3af00e658260dffc1bd9e040cfa676c3af9d0e8eadc8c7c`.

The isolated full suite again passed 1,234 tests, skipped 131 and failed on 19 test names that also failed in the archive. One failure differed in cause. In the archive, the smoke check expected its own installed extension under the checkout. The prototype loaded its own extension, but the historical test pins the original `64cabfd4…` source digest. With the newly recorded `12f3f8c8…` digest the same checker passed all 15 predicates on the same two-deal fixture. Supplying the old digest failed exactly the three source-identity checks. The old tests and pins stayed intact.

Each comparison used the same worktree extension for both arms. Only the per-step control set `BALATRO_FUSED_ROLLOUT=0`. Every arm ran in fresh processes, with four alternating pairs at each stage. Each process ran 27 rollouts, with rollouts 8–19 timed. Each comparison matched all 1,134 logged loss values and every deal stream. Each build also ran the clean-shell parity checks before timing.

**A shared worker pool.** The first simulator worker helped the AMX policy. A third background worker took simulator work while it was busy. Paired throughput changed by -1.89% at Step-0 and +4.44% at 100M. The combined change was +1.23% with 4 of 8 pairs faster.

| Weights | Copies | Code | Collect ms | Train ms | Log + save ms | Total ms | p95 ms | Steps/s per copy | Steps/s total | RSS MiB | Footprint MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 3 | Per step | 226.4 | 139.6 | 3.6 | 369.4 | 393.3 | 22,179 | 66,540 | 916 | 1,316 |
| Step-0 | 3 | One call | 226.1 | 146.1 | 3.9 | 376.1 | 411.5 | 21,784 | 65,353 | 947 | 1,328 |
| 100M | 3 | Per step | 240.1 | 125.2 | 3.5 | 369.0 | 404.9 | 22,201 | 66,604 | 946 | 1,357 |
| 100M | 3 | One call | 225.4 | 121.4 | 3.5 | 349.5 | 380.1 | 23,436 | 70,309 | 950 | 1,358 |

**A dedicated worker for the actor.** I reserved the extra worker to help the policy and gave it the same scheduling priority as the original AMX helper. The two ordinary simulator workers retained their existing priority. Paired throughput changed by -0.79% at Step-0 and +4.24% at 100M. The combined change was +1.69% with 4 of 8 pairs faster.

| Weights | Copies | Code | Collect ms | Train ms | Log + save ms | Total ms | p95 ms | Steps/s per copy | Steps/s total | RSS MiB | Footprint MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 3 | Per step | 228.9 | 137.1 | 3.6 | 369.7 | 387.3 | 22,158 | 66,477 | 915 | 1,309 |
| Step-0 | 3 | One call | 214.5 | 152.2 | 3.7 | 371.0 | 403.8 | 22,078 | 66,236 | 948 | 1,331 |
| 100M | 3 | Per step | 236.0 | 125.6 | 3.5 | 366.2 | 409.2 | 22,372 | 67,124 | 950 | 1,362 |
| 100M | 3 | One call | 225.0 | 121.6 | 3.6 | 351.2 | 384.3 | 23,323 | 69,974 | 950 | 1,358 |

This build used observation source digest `4fdb186e2b91a959cb49369bd9fac5dd3a0501d592c2fac3d1a0fc8d4f065ded` and module SHA-256 `62421f11b869912fc1b3f37ac790dcfa72970921d4505454d2c1596742caac41`.

**Original C++ AMX helper with one native call (R2d).** Keeping `AMXPool` as the actor helper while driving all 1,024 steps from one Rust call passed every parity check (272 core Python tests, 0.0 ULP across all 3 training seeds × 3 workloads, stop/resume, and both V3_SMOKE eval routes; observation digest `ca60c1f1a302bc1ee0ae0b28698bbe9093f26326617ef02c1044f893bb44dd80`, module SHA-256 `7885e0e801a737e250b656fd45ee2e9bbebb5d56709e35f9eb8ff5050de32739`). In the same-wheel four-pair 3-copy benchmark (`r2d_ab`), paired throughput changed by **-0.22%** at Step-0 (1/4 wins, `[-1.0%, -0.3%, +0.7%, -0.4%]`, train jumped `+11.2 ms` and RSS `+42 MiB`) and **+4.10%** at 100M (4/4 wins, `[+4.4%, +4.5%, +4.2%, +3.4%]`), for a combined 3-copy geometric mean of **+1.92%** (5/8 wins).

| Weights | Copies | Code | Collect ms | Train ms | Log + save ms | Total ms | p95 ms | Steps/s per copy | Steps/s total | RSS MiB | Footprint MiB |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Step-0 | 3 | Per step | 226.0 | 139.2 | 3.6 | 369.1 | 393.8 | 22,196 | 66,590 | 914 | 1,306 |
| Step-0 | 3 | One call (R2d) | 217.5 | 150.4 | 3.8 | 370.4 | 404.8 | 22,114 | 66,343 | 956 | 1,332 |
| 100M | 3 | Per step | 242.5 | 121.7 | 3.5 | 366.7 | 390.7 | 22,340 | 67,021 | 946 | 1,357 |
| 100M | 3 | One call (R2d) | 226.8 | 123.5 | 3.6 | 353.3 | 398.9 | 23,186 | 69,562 | 951 | 1,358 |

**Dropped R2d (and locked Batch A without touching `native/`).** R2d fell short of the 2% pooled bar (`+1.92%`), regressed Step-0 p95/train/RSS, and would have mutated `public_view.digest()` away from `64cabfd4…`, breaking `--resume` and `v3_eval.py` for pre-branch runs and requiring a coordinated `.venvs/py-j130` rebuild. Batch A Final therefore preserves the exact `77565a0b` Rust extension and `64cabfd4…` digest, adding only zero-risk audit hardening (`alignas(64)` on `trunk_gemm`, L1 single-read `vf_flat` copy in `pack_ln`, convergent SIMD lanes in `col_sum_split_p1`, and `.tmp` cleanup in `save_zip`).

## Checks against the archived code

The reference starts with the public observation digest `64cabfd48d1777cd4f3517ca5464fc3ed852110324bbe5b90d292d6ffa8eda06`. The stock native module SHA-256 is `f54126f2b97a7fea846fb8e648e59005f1e4b99c4c46546606e1443ad7b17e69`. The jackdaw source commit is `02635fb9654c23359ad422b77a8da5937c4f622d`. All commands used the shared Python interpreter directly. Through W3 the shared environment supplied the unmodified native module.

**Rollout and update comparison.** Each of Step-0, shop stress with menu weight 12, and the real 100M policy ran for 32,768 steps. I compared each observation channel, masks, actions, normalized rewards, episode starts, values, log probabilities, advantages, returns, the float64 reward statistics, CPU generator state, last observations, game records and the exact deal log. I also compared all policy parameters, the final gradient and both Adam moment arrays, then read the trained ZIP and compared all Adam counters, moments and the saved resume state. Repeating the same run checks determinism separately.

For training seed 1 the first rollout contained 134, 2,081 and 3,377 shop or pack rows of 8,192, respectively. The three deal logs had 3,484, 1,079 and 253 rows. Training seed 2 produced 3,519, 1,046 and 252 rows. Training seed 3 produced 3,556, 1,066 and 258. The 100M case initializes from `v3_noao100m_s1/final.zip` with a fresh deal stream. These three training seeds exercise one late checkpoint, so they cannot measure variation between independently trained agents.

**Resume.** The stop check forced the deadline on the second boundary, after 8,192 steps. A mismatched backend was refused before changing the run files. Correct resume to 16,384 steps matched a straight run exactly, including 40 Adam steps. Each complete log matched its archived counterpart byte for byte. The split log contains the same eight additional resume audit records as the original. Removing just these yields the uninterrupted log of 1,810 deal records.

**Independent CPU comparison.** For one 2,048-row minibatch from each workload I replayed the same permutation through the CPU policy and Adam. The largest weight difference was 1.1921e-7 in each case. Minimum gradient cosine was 0.999999999856, and the largest absolute loss difference was 1.431e-6. This checks CPU agreement separately from comparing all 20 Metal minibatches against the archived trainer.

**Evaluation.** V3_SMOKE used 20 fixed game seeds, two workers, two chunks and the same 100M-plus-four-rollout checkpoint. I compared both the regular and fast AMX routes, including both per-game files. The code pins from `native_eval.code_pins()` are `bfd5239ab1302f84a99e8dbed800351e79c9040f10a52726c35daae3748e4732` for `native_eval.py` and `6ccb82b557da03959e037eb9c1631a3a9406135c6928be1d42896d44ecbd762f` for `joker_order_check.py`.

**Full-suite exceptions.** At W2 the entire Python suite returned 1,225 passes, 132 skips and 19 failures. Every failure reproduced when I invoked that case against `77565a0b`. One test required the loaded native extension to be under this checkout. Three required the retired pre-Rust worktree. I extracted its two files from the documented commit `38087c5` under a disposable home and all three tests passed. The others concerned the legacy Dagger counter, an archived evaluation row count, a hidden-card assertion, ten old v1 observation-difference cases and two historical model registries. I left those assertions and fixtures unchanged.
