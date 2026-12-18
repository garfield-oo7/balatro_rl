# Hybrid training recovery review, round 3

**NO BLOCKERS**

Both round 2 failures are resolved in the working tree against `d89fea8e`. I found no further recovery blocker.

**Retirement survives reload.** The regression in `tests/test_v3_mps.py:399-486` passed, including the next sampled actions, values, log probabilities and Torch random state. I widened two more menu keys across repeated in-memory saves. Each reload with `mps_hybrid=True` kept the widened keys, CPU update marker and Adam step. Plain `MaskablePPO.load` also succeeded with imports of both `v3_buffer` and `v3_mps` blocked. The zip stores the retirement flag and keys as JSON.

**The manifest records the selected backend.** I exercised CLI setup with real models and in-memory checkpoints. Fresh and warm starts with `--net-arch 256 256` recorded CPU. Recovery succeeded with MPS disabled and unavailable. A false hybrid claim, disabled MPS and unavailable MPS each stopped hybrid recovery before a manifest write. A legacy manifest without the field stayed on CPU.

**The original launch still controls admission.** With MPS available, two successive recoveries after retirement recorded CPU. Selecting a checkpoint from before retirement restored hybrid mode. As specified, `scripts/train_ppo_baseline.py:978-984` checks the launch flag before reading the zip. Disabling MPS therefore refuses even a retired checkpoint from a hybrid launch. A new `--init-from` run from that retired zip recorded CPU and resumed without MPS.

I used `py-j130` with one Torch thread. The CLI probes intercepted manifest writes, stubbed bundle restoration and stopped before learning. I ran no training or evaluation.
