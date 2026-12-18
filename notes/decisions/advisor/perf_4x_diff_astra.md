# Hybrid training review

**Hold the overnight launch.** I reviewed the working tree on `perf-4x` at `d89fea8e`. The committed diff was empty. I checked the two modified scripts, the new module, tests and report. I used `py-j130` with one Torch thread and synthetic inputs. I ran no training or game evaluation.

1. **The Metal shader can corrupt the probabilities and entropy used for every PPO update.** In `scripts/v3_mps.py:312-321`, all eight SIMD groups read the shared maximum from `tg_red[0]`. Group zero can overwrite it with its partial sum before another group reads it. The same race occurs between the sum and entropy at `scripts/v3_mps.py:327-340`. The barriers before the reads make the previous writes visible. Neither waits for all readers before reuse. The backward pass consumes the resulting values at `scripts/v3_mps.py:372-375,415-418`.

   Reproduce with `torch.mps.compile_shader(v3_mps._METAL_CAT_SRC)` and the dispatch at `scripts/v3_mps.py:749-752`. Use 32 rows of 2,304 zero float32 logits, all masks true and int64 action zero. Each action has probability 1/2,304. The unmodified kernel returned the expected log probability and entropy of approximately -7.7424 and 7.7424. To force a slower reader, insert this delay in the in-memory shader string immediately before line 313, then in a separate run before line 328.

   ```metal
   if (sid != 0) {
       volatile float t = 0.0f;
       for (int k = 0; k < 2000; k++) t = t + 1.0f;
   }
   ```

   Delaying the maximum read gave -5.6630 and 5.6630, as if only 288 actions existed. Delaying the sum read gave entropy -67.2106. Each result repeated across five dispatches. A `threadgroup_barrier(mem_flags::mem_threadgroup)` immediately after the affected read restored the expected values in both tests. Protect both reads or use distinct storage. This reproduces a scheduling hazard. It does not establish how often the original kernel hits it.

2. **A widened menu causes checkpoint saves to roll back CPU updates.** At `scripts/v3_buffer.py:95-101,135-137`, a nonzero tail permanently removes that key from the compact set. At `scripts/v3_buffer.py:350-355,394-403`, training falls through to the CPU. The previous GPU update copied only weights at `scripts/v3_mps.py:1437-1438`, so CPU Adam can start from stale moments. The mirror remains live. Every save copies its older weights and optimizer over the CPU state at `scripts/v3_buffer.py:255-259`. The environment and step counter have already advanced when `scripts/v3_train.py:257-263` captures the bundle.

   I reproduced this with a CPU `V3MaskablePPO`, hybrid enabled, a two-step `V3RolloutBuffer`, batch size two and the standard v3 observation space. Call `_ensure_mps_hybrid()`, then add a zero observation with `menu[0, 436] = 1`. Replace the parent `MaskablePPO.train` in memory with a marker that fills `policy.value_net.bias` with 42 and sets its Adam step to 7. Call `model.train()` and `model.save(BytesIO())`. The CPU branch ran. Saving changed the live bias from 42 to 0 and erased the step. This requires a nonzero tail, which the current native table normally excludes. Stop on widening or transfer Adam state and retire the mirror before the first CPU update. Preserve the resulting mode across recovery.

3. **Supported actor depths can train and score different networks.** The CLI accepts `--net-arch` at `scripts/train_ppo_baseline.py:417,777-778`. The guard at `scripts/v3_mps.py:537-542` accepts any depth ending in 128 with the expected slot head. Rollout and update execute exactly two hidden layers at `scripts/v3_mps.py:958-959,1316,1355-1356`. The evaluator executes the entire actor at `scripts/v3_policy.py:150-155,172-173,250-253`.

   Construct a reference V3Policy with 2,304 actions and `net_arch=dict(pi=[128,128,128], vf=[128,128,128])`. Register a forward hook on `policy_net[-2]`. I confirmed `can_use_mps_hybrid` returned true. On one zero observation with all actions legal, `forward_rollout` skipped that linear layer and `forward_actor` called it. Its untrained weights therefore affect evaluation. A single hidden layer of 128 also passed and raised `IndexError` on the first rollout. Run the entire remaining actor in both paths or restrict hybrid eligibility to the supported depth.

4. **Recovery can silently switch a hybrid run to CPU and break exact replay.** At `scripts/train_ppo_baseline.py:978-979,991-996,1005-1009`, a launch manifest with `v3.mps_hybrid=true` becomes a CPU recovery when `mps_hybrid_available()` returns false. The recovery records false but proceeds. A later recovery consults the original launch again. Restoring the CPU random state at `scripts/v3_train.py:307-315` cannot compensate for sampling different tensor widths at `scripts/v3_mps.py:983-987,1041-1045`.

   To reproduce the branch, use a hybrid launch manifest and stub the availability check to false. To isolate the consequence, use the same default CPU policy for both paths, eight zero observations and only the first 100 actions legal. Set `torch.manual_seed(123)` immediately before each of `FastCPURolloutActor.forward_rollout` and the full policy forward. I observed different sampled actions and different subsequent Torch RNG states. Refuse a hybrid recovery when its backend cannot run, before the job advances. Keep manifests without the field on CPU.
