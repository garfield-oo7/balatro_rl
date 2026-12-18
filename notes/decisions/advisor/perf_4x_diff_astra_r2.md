# Hybrid training recovery review, round 2

**2 BLOCKERS** for exact stop and resume on the working tree at `d89fea8e`. Both depend on which backend actually ran. I found no new gradient or evaluation pin blocker for the default No-AO recipe.

## 1. Reload reactivates a retired MPS trainer

Round 1 finding 2 is partly fixed. When a menu widens, `scripts/v3_buffer.py:252-268,359-365` copies weights and Adam state to CPU and retires the mirror. Saving now preserves CPU updates. The regression at `tests/test_v3_mps.py:399-444` ends before reload.

The zip excludes `mps_hybrid` and the rollout buffer. The resume bundle at `scripts/v3_train.py:232-255` records neither retirement nor the widened keys. Recovery passes the original launch flag back into the model at `scripts/train_ppo_baseline.py:978-985,1011-1022`. The new buffer has all five compact keys again. The uninterrupted process stays on CPU while the resumed process can sample with the fast actor and update on MPS.

I reproduced this in memory with the regression's two-step setup and a CPU update stub that set the value bias to 42. I set `menu[0,436] = 1`, saved to `BytesIO`, then called `load_for_resume` with the launch overrides. The bias stayed 42. The live model had hybrid off and four compact keys. The restored model had hybrid on, five compact keys and a live MPS trainer.

For the next decision I used eight zero observations, actions 0 through 99 legal and `torch.manual_seed(123)` before each forward pass. The CPU policy sampled `[1,26,10,89,0,62,92,0]`. The restored actor sampled `[1,45,69,54,10,82,66,13]`. The subsequent Torch random states differed. The current native table caps plays and discards at 218 each, so this reproduces the explicit widening fallback, not a failure observed in ordinary native games.

Record retirement per checkpoint and restore it before selecting the backend, or stop on widening before advancing the run. A run-wide flag alone cannot distinguish checkpoints before and after retirement. Extend the regression through reload and compare the next actions and random state.

## 2. A CPU run can require MPS to resume

The new availability guard fixes Round 1 finding 4 for genuine hybrid runs. It also rejects CPU checkpoints whose launch declared hybrid mode before checking the policy. At `scripts/train_ppo_baseline.py:987-1006` the manifest uses the device, policy name, observation version and host capability. At `scripts/v3_mps.py:526-552` the trainer also requires 2,304 actions and a final actor width of 128. If either check fails, `scripts/v3_buffer.py:239-246,278-283,359-367,407-413` silently uses CPU. The manifest still says hybrid.

I ran the CLI setup with the native v3 flags from `tests/test_v3_mps.py:537`, adding `--net-arch 256 256`. I intercepted manifest writes in memory and stopped before learning. The effective model checks passed, the manifest recorded true, `can_use_mps_hybrid` returned false and `_ensure_mps_hybrid()` returned None. Reusing that manifest with a matching schedule stub, the CLI refused recovery both with availability forced false and with `BALATRO_MPS_HYBRID=0`. The same refusals were correct for the default model, which built a trainer. Both occurred before a manifest write.

Resolve eligibility against the constructed policy and buffer before recording the launch mode. Keep ineligible launches on CPU and fail before advancing a genuine hybrid recovery if the actual model cannot use the trainer. Check both cases with the backend disabled on resume. Keep older manifests without the field on CPU.

## Remaining round 1 checks

- **Finding 1 fixed.** The three reductions have distinct storage at `scripts/v3_mps.py:303-354`. Both delayed-reader probes passed. I checked the other kernels' shared reads and writes. The slot forward loop crosses the next slot's barrier before it can overwrite the previous sums. The backward loop waits after consuming the shared features. Masked categorical backward and embedding backward have no later conflicting reuse. The categorical, all-layout slot, embedding and segment-sum checks passed.
- **Finding 3 fixed.** Both paths execute the remaining actor layers at `scripts/v3_mps.py:963-966,1322-1324,1362-1365`. For all four architectures in `tests/test_v3_mps.py:449`, the synthetic CPU comparison passed and an MPS hook saw the final activation. I let backward finish and intercepted Adam before it updated weights.
- **Evaluation pins unchanged.** The diff leaves `scripts/native_eval.py:158-164`, the observation digest sources and the checks in `scripts/v3_eval.py:306-379` intact. The new field sits outside the evaluation flags. Each new manifest still has its own hash.

I used the requested py-j130 interpreter with bytecode writes disabled and one Torch thread. I ran no training job, game evaluation or throughput benchmark. All diagnostics used in-memory artifacts.
