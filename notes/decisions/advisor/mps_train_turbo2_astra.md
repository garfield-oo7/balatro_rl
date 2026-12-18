# Native Metal PPO trainer review

**VERDICT: 4 BLOCKERS** for exact recovery, gradient parity and safe overnight training against base `9c6f40b4`.

I reviewed all four files in the working tree. I ran isolated shader and CPU checks with the project's `py-j130` environment, PyTorch 2.14.1 and one Torch thread. I ran no training, evaluation or throughput benchmark.

## 1. Resume can silently switch optimizers

The launch and recovery manifests identify the hybrid mode and rollout actor only (`scripts/train_ppo_baseline.py:1011-1017,1051-1054,1103-1108`). Recovery checks those choices at `scripts/train_ppo_baseline.py:938-953,1040-1047`. The zip excludes the trainer, which is rebuilt lazily (`scripts/v3_buffer.py:502-513,535-545`). Each construction reads the current `BALATRO_METAL_TRAIN` setting and can silently fall back after any initialization exception (`scripts/v3_metal_train.py:238-242,308-311`, `scripts/v3_mps.py:2195-2204`). Thus a native launch resumed with the toggle off, or a pre-change hybrid checkpoint resumed with defaults, can pass every check and change the update algorithm.

I compared the actual `flat_adam_step` shader with the fallback's fused MPS Adam (`scripts/v3_metal_train.mm:2075-2084,2990-2995,3763-3773`, `scripts/v3_mps.py:2225-2235,2780-2782`). I started one scalar at zero, used gradient 0.125, scale 1, learning rate 0.0003, betas 0.9 and 0.999, epsilon 0.00001 and no decay. After one native update I cloned the weight, both moments and step into fused Adam. The second identical gradient produced -0.0005999560235068202 on native and -0.000599957478698343 on fused MPS. That difference defeats the bitwise recovery check at `tests/test_v3_mps.py:259-273`, which currently keeps the same environment on both sides.

Record the trainer that initialized successfully. Require that backend on recovery or fail before advancing. Treat existing hybrid manifests without the new field as PyTorch MPS. Exercise the toggle in both directions and a failed native initialization.

## 2. A failed Metal command can count as a successful update

The pipelined path advances Adam counters before submission and counts a minibatch immediately after commit (`scripts/v3_metal_train.mm:3801-3811`). Both ring reuse and final drain wait and discard the command without checking its status (`scripts/v3_metal_train.mm:2840-2843,3815-3829`). The early-stop path reads the KL statistic immediately after the forward wait and advances counters before the unchecked backward wait (`scripts/v3_metal_train.mm:3778-3799`).

The installed Metal SDK distinguishes successful completion from aborted execution in `Metal.framework/Headers/MTLCommandBuffer.h:50-62,350-366`. If execution aborts before Adam runs, the next update uses a step that the moments never reached. Python can then export that inconsistent state (`scripts/v3_metal_train.py:554-576,695-710,743-748,765-773`). This is a failure-path finding from inspection. I did not induce a GPU fault.

Check every command at its existing wait. On error, drain outstanding work, invalidate the trainer and raise through the Python boundary before returning statistics or saving state. Check all three Python call sites, including the tail path that currently ignores the return value.

## 3. The critic sends too much gradient through a zero maximum

The CPU critic uses a zero destination and `scatter_reduce(..., "amax", include_self=False)` at `scripts/v3_policy.py:136-140`. In this PyTorch build, backward counts that destination in the tie divisor when the maximum is exactly zero. The native kernel counts only populated rows (`scripts/v3_metal_train.mm:1570-1577`). The previous MPS path has the same issue at `scripts/v3_mps.py:934-938`.

I compiled the embedded shader directly and ran `critic_csr_seg_bwd` for one decision with 64 identical channels, zero upstream sum gradient and unit upstream maximum gradient. For one zero row, CPU returned 0.5 and Metal returned 1. For two zero rows, CPU returned 1/3 per row and Metal returned 1/2. Two rows at -1 gave 1/2 on both. A zero output from the critic row linear layer gives exactly this zero SiLU activation. The existing duplicate-row fixture uses random features and leaves that layer unconstrained (`tests/test_v3_mps.py:1191-1198,1237-1243`).

Match the CPU divisor at zero in both paths. Test a zero maximum explicitly and compare the backward output directly.

## 4. Slot backward reads uninitialized threadgroup memory

The slot table fills unused card positions with index 8 (`scripts/slot_head.py:37,50-57,64-76`, `scripts/v3_metal_train.py:248-260`). A one-card selection starts with indices `[0, 8, 8, 8, 8]`. The backward kernel allocates nine rows of `tg_gcard` but initializes only rows 0 through 7 (`scripts/v3_metal_train.mm:724-739`). It reads and adds to all five indexed entries unconditionally (`scripts/v3_metal_train.mm:750-755,803-807`). The first addition to row 8 therefore reads an indeterminate value on ordinary hand batches.

Initialize all nine rows before accumulation. Only the first eight rows are exported at `scripts/v3_metal_train.mm:815`, so output parity can pass despite this undefined read. I found no evidence of a changed exported gradient from this read.
