# Readout: H_eff canary and 6v6 SiLU confirmation (`v3_silu_confirm`)

Pre-registration: `prereg.md` (sha256 `f6d88224dba46f8e293cff379a4dac519bd10a68285b1161c643249e1c0b61ce`). Every launch,
power check, and exit status: `launch_log.tsv`. Machine-readable outputs: `canary_check.json` and `readout.json`.
Code head: `1892563d` on branch `v3-jm-heff-and-silu-build` (`_native.abi3.so` sha256 `8226a973`, wheel `7feed160`,
jackdaw `8eb474ef`). Machine: MacBook M5 Pro (`Mac17,9`), 21 Dec 23:16 SGT to 22 Dec 03:17 SGT (4 h 01 min total;
exact SiLU with `BALATRO_METAL_FAST_SILU=0` and `BALATRO_AMX_FAST_SILU=0`).

## Result in one paragraph

Both parts of the night finished cleanly with zero crashes, zero guard stops, and four `.VALID` V3_DEV panels. First,
the joker-moves `H_eff` canary (`canary_jm_tanh`, 3 copies x 15M real steps, seeds 1 to 3) **FAILED**: `H_eff` cut move
fidgeting sharply on `s2` and `s3`, which both passed all three gates, but `s1` drifted into fidgeting by 15M real steps
(`substep_share = 0.390`, `cap_hits = 1.09` per episode, `18.8` moves per episode). Per `prereg.md`, no 100M
joker-moves run starts until a stronger fix is designed. Second, the 6v6 SiLU vs `tanh` confirmation (fresh seeds 7 to
12, 100M steps per copy, 6,000 V3_DEV games per arm) gave **`NOT_SEPARATED`**: `noao_silu` averaged **23.37%**
(1,402 of 6,000 wins, sd 1.64 points) against `noao_tanh`'s **22.15%** (1,329 of 6,000 wins, sd 2.17 points), a
difference of **+1.22 percentage points** (copy-level Welch `t = 1.096`, `df = 9.31`, two-sided `p = 0.3005`). The
point estimate matched the earlier screen (23.37% vs 22.04%), and SiLU led at every ante from Ante 1 to Ante 8, but
seed-to-seed variance across 6 copies is too wide to separate a +1.2 point edge at alpha 0.05. Under the pre-registered
rule, `tanh` stays the default unless the owner chooses to adopt SiLU or run more seeds.

## Part 1: Joker-moves `H_eff` canary (`canary_jm_tanh`)

### Verdict and gate table

All three copies ran to 15M real steps in 10.6 to 11.2 minutes (22.3k to 23.5k real steps/s per copy) and wrote
`final.zip` with no guard stop. Under the pre-registered rule, every copy must pass every gate (`G1`, `G2`, `G4`) for
the canary to pass.

| Copy | Real steps | G1 `substep_share` (< 0.15) | G2 `cap_hits` (< 1.0 / ep) | G4 `P(MoveJoker)` (< 0.50) | Moves / ep | Fix A at 15M (`substep_share`) | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `s1` | 14.97M | **0.3896 (FAIL)** | **1.086 (FAIL)** | 0.2689 (PASS) | 18.84 | 0.10 (fidgeted at 31M: 0.69) | **FAIL** |
| `s2` | 14.93M | 0.0771 (PASS) | 0.106 (PASS) | 0.0219 (PASS) | 2.23 | 0.83 | PASS |
| `s3` | 14.94M | 0.0478 (PASS) | 0.016 (PASS) | 0.0381 (PASS) | 1.39 | 0.78 | PASS |

Diagnostics (recorded, not deciding): `reroll_vs_run_b` was 1.21 (`s1`), 1.19 (`s2`), and 1.09 (`s3`). The `h_real_gap`
between move-offered and no-move states was 0.62 (`s1`), 0.83 (`s2`), and 0.95 (`s3`) nats.

### Trajectory over 15M real steps

Training logs show that `H_eff` held fidgeting down early, but bursts of shuffling still appeared in mid-training and
broke through on `s1` right before 15M:

| Real steps | `s1` `substep_share` / moves / `cap_hits` | `s2` `substep_share` / moves / `cap_hits` | `s3` `substep_share` / moves / `cap_hits` |
| --- | --- | --- | --- |
| 3.1M | 0.000 / 0.01 / 0.00 | 0.034 / 0.78 / 0.00 | 0.002 / 0.05 / 0.00 |
| 6.2M | 0.022 / 1.11 / 0.03 | 0.019 / 0.56 / 0.00 | 0.000 / 0.00 / 0.00 |
| 9.2M | 0.114 / 3.35 / 0.17 | 0.066 / 1.67 / 0.01 | 0.056 / 1.53 / 0.07 |
| 10.8M | 0.225 / 6.06 / 0.13 | 0.209 / 5.32 / 0.18 | 0.028 / 0.68 / 0.01 |
| 12.3M | 0.139 / 5.40 / 0.23 | 0.198 / 5.34 / 0.26 | 0.045 / 0.97 / 0.00 |
| 13.8M | 0.145 / 4.43 / 0.21 | 0.116 / 3.62 / 0.04 | 0.035 / 0.86 / 0.00 |
| 14.9M | **0.411 / 20.30 / 1.19** | 0.059 / 1.61 / 0.04 | 0.106 / 3.06 / 0.06 |

### Plain-language interpretation of the canary

In PPO (Proximal Policy Optimization), the **entropy bonus** rewards the policy for keeping some randomness across
actions so it keeps exploring instead of locking onto one habit too early. Under Fix A, move sub-steps got zero entropy
bonus directly, so shuffling jokers did not shrink the entropy bonus earned on the real actions. `H_eff = (1 - p_M) *
H_real` fixed that incentive by scaling the real-action entropy bonus down by `(1 - p_M)`, where `p_M` is the
probability of choosing a joker move.

That fix helped a lot: `s2` and `s3`, which spent 78% to 83% of all steps shuffling under Fix A, stayed below 8% here.
However, `H_eff` only weakens shuffling through the entropy term. A joker move still costs zero step budget and zero
game reward, so whenever random noise in the value estimate makes a swapped state look slightly better than the current
state, the policy gradient still pushes `p_M` up. As `s1`'s real-action entropy dropped from 1.58 to 1.13 nats between
13.8M and 15.0M steps, the stabilizing force `ent_coef * H_real` weakened and `s1` jumped to 41% move sub-steps. Later
in a 100M run, `ent_coef` anneals down sixfold (from 0.03 to 0.005) while `H_real` drops further, making `H_eff`
roughly 18 times weaker by 90M steps. Because `s1` already broke out at 15M while `H_eff` was near full strength, a
100M run on this formula is not safe.

## Part 2: 6v6 SiLU vs `tanh` confirmation

### Per-copy V3_DEV results (100M steps, 1,000 deals per copy, 6,000 deals per arm)

Both arms trained on the same six fresh training seeds (7 to 12) at the same commit (`1892563d`), in alternating 3-copy
batches so machine drift could not land on one arm.

| Seed | `noao_tanh` wins / 1,000 | `noao_tanh` blinds (skips) | `noao_silu` wins / 1,000 | `noao_silu` blinds (skips) | Seed diff (SiLU - `tanh`) |
| --- | --- | --- | --- | --- | --- |
| `s7` | 200 (20.00%) | 14.856 (3.726) | 252 (25.20%) | 14.293 (5.112) | +5.20 pp |
| `s8` | 209 (20.90%) | 14.487 (4.278) | 235 (23.50%) | 13.689 (5.158) | +2.60 pp |
| `s9` | 261 (26.10%) | 14.253 (4.707) | 254 (25.40%) | 13.257 (5.718) | -0.70 pp |
| `s10` | 230 (23.00%) | 13.906 (4.857) | 215 (21.50%) | 13.844 (5.086) | -1.50 pp |
| `s11` | 215 (21.50%) | 14.080 (4.439) | 226 (22.60%) | 13.583 (5.327) | +1.10 pp |
| `s12` | 214 (21.40%) | 13.512 (5.240) | 220 (22.00%) | 14.495 (4.479) | +0.60 pp |
| **Mean (sd)** | **22.15% (2.17 pp)** | **14.182 (4.541)** | **23.37% (1.64 pp)** | **13.860 (5.147)** | **+1.22 pp** |

Pooled wins: `noao_silu` 1,402 of 6,000 (23.37%) vs `noao_tanh` 1,329 of 6,000 (22.15%), a gain of 73 wins. Zero
copies collapsed (the lowest copy in either arm was `noao_tanh_s7` at 20.00%; the lowest `noao_silu` copy was `s10` at
21.50%).

### Primary test and secondary metrics (`readout.json`)

- **Primary test (frozen):** two-sided Welch t-test across the 6 copy-level win rates per arm. Difference = **+1.22
  percentage points**, `t = 1.096`, `df = 9.31`, **`p = 0.3005`**. Verdict: **`NOT_SEPARATED`**.
- **Deal-level paired difference (secondary, over-confident because it treats the 6 copies as fixed):** +1.22 points,
  95% CI **[+0.01, +2.42]**.
- **Blinds beaten (secondary):** `noao_silu` 13.860 vs `noao_tanh` 14.182, difference **-0.322** (95% CI `[-0.460,
  -0.184]`). As in the screen, blinds beaten counts only played blinds, not skipped blinds. `noao_silu` skipped 0.61
  more blinds per game (5.147 vs 4.541). Combining beaten plus skipped blinds gives **19.01** for `noao_silu` vs
  **18.72** for `noao_tanh`, matching SiLU's higher boss pass rates below.
- **Joker-order check (secondary, pooled):** `noao_tanh` placed 67.3% of searched hands on a best order (487 blinds lost
  after a hand a best order would have won across 6,000 games); `noao_silu` placed 66.8% on a best order (451 such
  blinds lost across 6,000 games).

Boss pass rate by ante (mean of the 6 copies, share of games beating that ante's Boss Blind):

| Arm | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (win) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `noao_tanh` | .972 | .951 | .938 | .899 | .782 | .607 | .411 | .222 |
| `noao_silu` | .982 | .962 | .946 | .906 | .800 | .625 | .426 | .234 |
| Diff (SiLU - `tanh`) | +1.0 pp | +1.0 pp | +0.8 pp | +0.7 pp | +1.8 pp | +1.8 pp | +1.5 pp | +1.2 pp |

SiLU beat `tanh` at every single ante from Ante 1 through Ante 8.

### Training stability, integrity, and speed

| Batch | Arm (seeds) | Wall time | Aggregate steps/s | At ~99.9M: entropy loss / approx KL / clip / value loss / EV | Eval checks |
| --- | --- | --- | --- | --- | --- |
| 1 | `noao_tanh_a` (`s7-9`) | 53.9 min | 92.7k | -0.50 to -0.57 / .0018-.0027 / .010-.011 / .41-.45 / .75-.79 | `.VALID` |
| 2 | `noao_silu_a` (`s7-9`) | 57.1 min | 87.6k | -0.56 to -0.65 / .0014-.0024 / .005-.015 / .46-.58 / .73-.76 | `.VALID` |
| 3 | `noao_tanh_b` (`s10-12`) | 60.2 min | 83.0k | -0.51 to -0.57 / .0026-.0036 / .008-.013 / .41-.47 / .77-.81 | `.VALID` |
| 4 | `noao_silu_b` (`s10-12`) | 52.7 min | 94.9k | -0.53 to -0.66 / .0019-.0027 / .009-.014 / .45-.49 / .73-.78 | `.VALID` |

Notes on execution:
- Every one of the 12,000 V3_DEV games had 0 forced exits, 0 truncations, 0 dead ends, 0 masked actions, and 0 AO1
  firings. All four panels passed `ao_check.py`, `panel_valid.py --seeds ...`, `finalize_panel.py`, and
  `v3_eval.py --summary-only`.
- During Batch 3 (`noao_tanh_b`), the Mac briefly switched to battery power for roughly 10 to 15 minutes around 01:25 to
  01:35 SGT before AC power was restored. That lowered Batch 3's speed slightly (60.2 min vs Batch 1's 53.9 min), with
  no interruption or training issue (`noao_tanh_b` scored 21.97%, matching Batch 1's 22.33%).
- Exact SiLU (`BALATRO_METAL_FAST_SILU=0 BALATRO_AMX_FAST_SILU=0`) ran at essentially the same speed as `tanh`
  (52.7 to 57.1 min per 3-copy batch vs 53.9 to 60.2 min for `tanh`).

### Plain-language interpretation of the 6v6 confirmation

This result is a textbook example of statistical power in RL experiments.

1. **The effect size reproduced cleanly.** In the screen, SiLU scored **23.37%** (3 copies, seeds 1 to 3) against
   nine earlier `tanh` copies at **22.04%** (+1.32 points). Tonight, on six brand-new training seeds per arm at the
   same commit, SiLU scored **23.37%** again against `tanh`'s **22.15%** (+1.22 points). SiLU also beat `tanh` on
   four of the six matched seed numbers (`s7`, `s8`, `s11`, `s12`), had lower copy-to-copy spread (sd 1.64 vs 2.17
   points), and led at all eight antes.
2. **Why the primary test still says `NOT_SEPARATED` (`p = 0.30`).** A Welch t-test asks whether the gap between two
   group means (+1.22 points) is large enough relative to how much individual trained copies jump around inside each
   group (sd 1.64 to 2.17 points, including one outlier `tanh` copy `s9` at 26.10% and one at 20.00%). With 6 copies
   per arm, a true +1.2 point advantage has only about 25% power to reach `p < 0.05`. As `prereg.md` noted before
   launch, `NOT_SEPARATED` is the most likely outcome of a 6v6 test for a ~1.2 point effect. It means "we did not prove
   at 95% confidence that SiLU is better," not "SiLU failed."
3. **What we can and cannot claim.** We can say SiLU is safe (zero collapses across 9 copies total, same speed as
   `tanh`, consistently around 23.4% across two independent nights) and shows a repeatable +1.2 point signal across all
   eight antes. We cannot claim the +1.2 point edge is statistically confirmed by the pre-registered 6v6 test alone.

## Open decisions for the owner

1. **Default slot activation (`tanh` vs `silu`):**
   - Keep `tanh` as default per the pre-registered rule (strictest bar).
   - Add 3 more copies per arm (`s13-s15`, ~2 hours in a future night window) to reach 9v9 if you want a higher-power
     statistical test.
   - Adopt `silu` as default now on the combined evidence (9 SiLU copies averaging 23.37% across two nights, lower
     variance, zero speed penalty, higher boss pass rate at every ante).
2. **Joker moves next step:** Because the `H_eff` canary failed on `s1` at 15M, hold any 100M joker-moves run. Next
   options are either a structural limit on moves (for example, allowing joker moves only at shop exit or capping moves
   per shop/blind) or a small explicit move cost/discount design, to be designed and reviewed before another canary.
3. **Close-out and branch merge:** Export the 12 confirmation copies into `data/jackdaw_1.3.0/v3_dev_eval.csv`, write
   lab notebook entry 83, rebuild and publish the results page, archive `jobs/v3_silu_confirm/`, and merge
   `v3-jm-heff-and-silu-build` into `main`.
