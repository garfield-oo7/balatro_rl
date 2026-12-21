# Pre-registration: H_eff canary and SiLU confirmation (night of 21-22 Dec 2026)

**Status: STAGED, not launched.** Nothing here runs until the owner approves the night's launches (AGENTS.md
"Compute"). Freeze this file (sha256 in `launch_log.tsv`) before the first launch; changes after that are amendments.

Follows the `act_jm_sweep` screen (entry 82, `../act_jm_sweep/readout.md`). Owner decisions 1A-4A of 21 Dec 2026
(`../decisions.md`).

## Questions

1. **Canary.** Does the joker-moves entropy bonus `H_eff = (1 - p_M) * H_real` stop the move fidgeting that Fix A
   allowed? Fix A's `jm_tanh` had 27-86% of its environment steps in move sub-steps by 12-35M real steps.
2. **Confirmation.** Is SiLU in the slot head better than `tanh`? The screen gave SiLU 23.37% against 22.04% for nine
   `tanh` copies (+1.32 points, copy-level p = 0.21 before the correction for four tries).

How this moves the project toward a higher win rate: SiLU would become the default slot activation for every later
recipe, and joker moves are the only open route to network-learned joker order without scripts.

## Code and setup

- Code: the pushed head of `v3-jm-heff-and-silu-build` (H_eff, commit to be written into `launch_log.tsv`), cloned to
  `jobs/v3_silu_confirm/run` (APFS clone of a committed, pushed head; `notes/decisions/disk/move_home.md`). The No-AO
  path is unchanged from the screen's `d05902b1`: the H_eff change touches only joker-move rows. The confirmation's
  two arms run at one commit, so the screen's commit difference (`902c860f` vs `d05902b1`) is gone.
- Native module: `_native.abi3.so` (`sha256: 8226a97318d286a024665cc50135fa668bc85715e07e1328cc5c6684c97a0d51`, jackdaw
  `8eb474ef`) from wheel `7feed1608ac67c5275461d9b467c46973977b0a75f4eda4feebbd97ff73f6aef`
  (`/Users/garfield007/.t3/worktrees/balatro_rl/perf-100k-neon-08567f5b3f8d1adf/native/dist/balatro_native-0.1.0-cp312-abi3-macosx_11_0_arm64.whl`).
  Do NOT extract `.venvs/wheels/` (that holds the older `66bc5715` wheel lacking `joker_moves`). Only `_native.abi3.so`
  is extracted into `run/native/python/balatro_native/`.
- Stack: Run B's (`BALATRO_METAL_NA=1`, fast `tanh` on the GPU trainer and the CPU actor), set by
  `launchers/train_batch.sh` for every arm, as in the screen. SiLU itself uses exact `exp`; the trunk's `tanh` uses
  the fast one in both arms. The fast-SiLU option (`BALATRO_METAL_FAST_SILU`, `BALATRO_AMX_FAST_SILU`, added 21 Dec
  from the Neon perf review, recorded in the manifest and enforced on `--resume`) stays **off**: `train_batch.sh` sets
  both to `0`, because the screen measured exact SiLU and this run confirms that. Turning it on is a separate owner
  decision. Its measured error is at most 1.3e-6 (CPU kernel, |x| <= 100); the review's speed estimate (about 95k to
  about 103k steps/s on the SiLU arm) was not re-measured here, because the Mac was on battery.
- Recipe: the screen's, unchanged (`launchers/train_batch.sh`): 8 envs x 1,024 steps, batch 2,048, 5 epochs, lr
  3e-4 -> 3e-5, entropy 0.03 -> 0.005 over 100M, gamma 0.99, lambda 0.95, `--norm-reward`, `--keep-ckpt 2
  --keep-ckpt-at 30000000 60000000`.
- Evaluation: exact-FP32 route (no `BALATRO_*` switch), V3_DEV, 1,000 deals per copy, `--fast-amx`, joker-order check
  on, then `ao_check`, `panel_valid --run RUN --seeds ...`, `finalize_panel`, `--summary-only`.

## Batches (`launchers/batches.tsv`, in this order)

| # | Batch | Arm, seeds | Steps | Expected time |
| --- | --- | --- | --- | --- |
| 0 | `canary_jm_tanh` | `--joker-moves --slot-act tanh`, s1-s3 | 15M real each, capped at 20 min wall | 12-20 min |
| 1 | `noao_tanh_a` | `--slot-act tanh`, s7-s9 | 100M | about 56 min + 1 min eval |
| 2 | `noao_silu_a` | `--slot-act silu`, s7-s9 | 100M | about 53 min + 1 min eval |
| 3 | `noao_tanh_b` | `--slot-act tanh`, s10-s12 | 100M | about 56 min + 1 min eval |
| 4 | `noao_silu_b` | `--slot-act silu`, s10-s12 | 100M | about 53 min + 1 min eval |

Total about 4 hours from a 23:00 SGT start. Arms alternate so a slow hour of the machine does not land on one arm.

Why training seeds 7-12, not 1-6 (Astra review, 21 Dec): the screen trained SiLU and `tanh` on seeds 1-3, and the
seed sets both the starting weights and the training deals. The No-AO path is unchanged since the screen (old vs new
kernels bit-identical on 21 Dec), so seeds 1-3 would largely repeat the very copies that picked SiLU, and half of the
"confirmation" would not be independent of the selection. Both arms use the same fresh seeds, matched copy by copy.
The canary keeps seeds 1-3 on purpose: there the point is a direct comparison with Fix A's copies.
No batch starts at or after 08:45 SGT, and every copy has `--stop-at 09:50 SGT` (owner-approved window from AC plug-in
through 10:00 SGT, 21 Dec 2026; 6 vs 6 max on fresh seeds 7-12).

Why the canary runs 3 copies, not 1: under Fix A, s1 looked healthy at 13.4M real steps (sub-step share 0.04) while
s2 (0.63 at 7.8M) and s3 (0.27 at 12.3M) were already fidgeting. One copy could pass by luck of the seed. The same
seeds 1-3 make the comparison with Fix A's trajectory direct.

Disk: the screen's 100M runs used about 2.8 GB each (one checkpoint per million steps is kept by design), so 12 runs
plus the canary need about 36 GB; 188 GB were free on 21 Dec.

## Canary gates (`launchers/canary_check.py`; every gate, every copy)

Calibrated at 15M (`canary_calibration.json`, `launchers/canary_calibration.py`) on runs whose outcome is known:
Fix A's `jm_tanh` s1-s3 (fidgeted; stopped) and the pre-Fix-A `v3_jm100m` s1-s3 (full entropy bonus, 7.6-13 moves
per episode, no fidgeting).

| Gate | Pass when | Fix A s1 / s2 / s3 at 15M | pre-Fix-A s1-s3 at 15M |
| --- | --- | --- | --- |
| G1 | `move/substep_share` < 0.15 (mean of the last 5 log windows) | 0.10 / 0.83 / 0.78 | not logged then |
| G2 | `move/cap_hits` < 1 per episode | 0.01 / 9.1 / 4.5 | 0.04-0.17 |
| G4 | On the copy's own sampled play (4,000 steps from deal 1098950, every top-level decision): mean P(MoveJoker) where a move is offered < 0.5 | 0.05 / 0.71 / 0.57 | 0.11-0.20 |

Diagnostics, recorded but not deciding, because they did not separate the two groups: the Reroll share of
committing actions against Run B's (every copy of both groups within 0.66-1.11x), and H_real where a move is offered
minus H_real where none is (Fix A 0.99-1.14 nats, pre-Fix-A 0.55-0.92: the mix of game phases alone opens a gap).

Why three copies: Fix A's s1 passed every gate at 15M and only fidgeted later (sub-step share 0.69 at 31M); s2 and s3
had failed by then. One copy could pass by the luck of its seed. The same seeds 1-3 make the comparison direct.

Complete copies only: the gates were calibrated at 15M real steps, and Fix A's failures showed from 7.8M on, so the
canary passes only when every copy wrote its 15M `final.zip` and the guard did not stop it. Gates that pass on an
unfinished copy (the 20-minute cap, a crash) give `INCOMPLETE` (exit 2), which counts as no pass.

Stop rule (guard): a canary copy past 3M real steps whose sub-step share is above 0.50 stops the canary batch. A
failed or stopped canary does not stop the confirmation; it means no joker-moves 100M run until the next fix.

What a pass does not show: that the fidgeting cannot come back later in a 100M run (Fix A's s1 is the warning), or
that joker-move training now beats No-AO. A pass is necessary before a 100M joker-moves run, not sufficient; that run
is a separate proposal with its own gates through 35M.

## Confirmation: primary test (frozen)

**Primary:** two-sided Welch t-test on the per-copy V3_DEV win rates, SiLU (6 copies) vs `tanh` (6 copies), alpha
0.05 (`launchers/readout.py`). A panel counts only with the `.VALID` marker `eval_batch.sh` writes when `ao_check`,
`panel_valid`, `finalize_panel` and the summary all passed; the readout refuses to run without all four. The screen's copies are not pooled in (picking the best of four inflated SiLU's).

| Verdict | Rule | Then |
| --- | --- | --- |
| `SILU_CONFIRMED` | p < 0.05 and SiLU higher | SiLU becomes the default `--slot-act` for new recipes (owner confirms) |
| `TANH_BETTER` | p < 0.05 and `tanh` higher | keep `tanh`; SiLU closed |
| `NOT_SEPARATED` | p >= 0.05 | keep `tanh` as the default; owner decides whether SiLU earns more copies |
| `CHECK` | any copy under 16% (collapse line of the screen) | owner looks at that copy before any verdict |

Secondary, reported but not deciding: the deal-level difference (copies paired by seed index, 95% interval over the
1,000 deals; it holds the copies fixed, so it is over-confident), blinds beaten, boss pass rate by ante, copy sd.

**Power.** Copies of the `tanh` recipe differ with sd 1.37 points (nine copies). With 6 vs 6, the test has about 29%
power for a true +1.32 points, 62% for +2.0 and 82% for +2.5 (normal approximation). With 9 vs 9 (two more batches on
seeds 13-15, about 2 more hours, still inside the window) it would have about 47% for +1.32 and 84% for +2.0. The likely outcome
of 6 vs 6 for an effect the size of the screen's is `NOT_SEPARATED`; that is a fair answer, not a failure.

## Close-out after the night

`ao_check`, `panel_valid` and `finalize_panel` for every panel; rows via `ablation_a/export_rows.py --seeds ...`
into `data/jackdaw_1.3.0/v3_dev_eval.csv`; the notebook entry, the results page, and the retention step.

## Staging steps (for the launching thread, after approval)

1. `git push` the branch; `git fetch`; check `git branch -r --contains HEAD`.
2. Job copy: APFS clone of that head to `jobs/v3_silu_confirm/run` (move_home.md recipe); symlink `.venvs`; extract
   only `balatro_native/_native.abi3.so` from wheel `7feed160` (`perf-100k-neon/native/dist/...`, NOT `.venvs/wheels/`)
   into `run/native/python/balatro_native/` and verify sha256 `8226a97318d286a0...`.
3. Copy `launchers/{batches.tsv,train_batch.sh,eval_batch.sh,guard.sh,chain.sh,canary_check.py,readout.py,
   balatro.v3silucf.chain.plist}` into `jobs/v3_silu_confirm/`.
4. Smoke: `train_batch.sh canary_jm_tanh smoke` and `train_batch.sh noao_silu_a smoke` (16,384 steps each); then
   `canary_check.py --probe-only` on the canary smoke's final.zip and an `eval_batch.sh`-style V3_SMOKE `--n 10` run of
   the silu smoke model (seed 7) followed by `panel_valid.py --seeds 7` on it (the new `--seeds` path and output names; the
   smoke panel's size differs, so read only the copy-name line of that check). Any code folded in after this
   commit (for example a performance change) needs this smoke again; the Neon perf fold-in (`976f9183`) and the
   Astra fixes after it are such changes, so the smoke runs at the final pushed head.
5. `scripts/machine.py`, `pmset -g batt` into `launch_log.tsv`; freeze this file; `launchctl load
   launchers/balatro.v3silucf.chain.plist` (from the job folder copy).
