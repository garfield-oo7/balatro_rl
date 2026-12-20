# Readout: 3×100M No-AO validation of Metal 4 Neural Accelerators

Night of 20-21 Dec 2026, MacBook on AC power throughout. Pre-registration: `prereg.md` (sha256 in `launch_log.tsv`
row F0). Numbers come from each arm's `v3_eval.py` log and `readout_final.json`. The training curves come from the
training logs through `launchers/curves.py`.

## Verdict

Both arms are at **parity** with the FP32 baseline under the pre-registered rule, and with each other.
On these copies, neither the Neural Accelerator trainer nor the B1+B2 fast tanh costs measurable playing strength at
100M steps (see the rule's reach below). Both
roughly halve the wall time.

| Comparison (deal-paired, 3,000 V3_DEV games) | Win-rate difference | 95% CI (clustered by deal) | Only-this-arm wins | Sign test p | Verdict |
| --- | ---: | --- | --- | ---: | --- |
| Run A − baseline | +0.20 pts | −1.45 to +1.85 | 333 vs 327 | 0.85 | PARITY |
| Run B − baseline | −0.37 pts | −2.03 to +1.30 | 316 vs 327 | 0.69 | PARITY |
| Run B − Run A (fast tanh alone) | −0.57 pts | −2.23 to +1.10 | 303 vs 320 | 0.52 | PARITY |

The rule's reach. The deal-clustered interval treats the three trained copies as fixed, so parity holds **for these
copies**: on these 1,000 deals they win as often as the baseline's copies, within about 2 points. It does not bound
the recipe. Treating each copy pair as one sample (s1-s1, s2-s2, s3-s3; t interval, df 2, as in
`noao_100m/readout.json` `seed_differences`) gives much wider intervals:

| Comparison | Copy differences s1 / s2 / s3 (pts) | Mean ± sd | 95% t interval (df 2) |
| --- | --- | --- | --- |
| Run A − baseline | +3.7 / −0.6 / −2.5 | +0.20 ± 3.18 | −7.7 to +8.1 |
| Run B − baseline | +0.6 / +0.4 / −2.1 | −0.37 ± 1.50 | −4.1 to +3.4 |
| Run B − Run A | −3.1 / +1.0 / +0.4 | −0.57 ± 2.21 | −6.1 to +4.9 |

So a recipe-level loss of 3 points is not excluded. The copy differences show no direction: each comparison has copies
on both sides of zero.

## Results per arm

| | Baseline `v3_noao100m` (FP32) | Run A: NA + exact tanh | Run B: NA + B1+B2 fast tanh |
| --- | --- | --- | --- |
| Code | `da53f784`, `py-j130`, jackdaw `02635fb9` | `902c860f`, `py-j130-fast`, jackdaw `8eb474ef` | same as Run A |
| Wins s1 / s2 / s3 (of 1,000) | 214 / 215 / 234 | 251 / 209 / 209 | 220 / 219 / 213 |
| Win rate, pooled | 663/3000 = 22.10% | 669/3000 = 22.30% | 652/3000 = 21.73% |
| Win rate, copy mean ± sd | 22.10 ± 1.13 pts | 22.30 ± 2.42 pts | 21.73 ± 0.38 pts |
| Mean blinds, copy mean ± sd | 13.858 ± 0.375 | 14.074 ± 0.293 | 14.019 ± 0.211 |
| Blinds vs baseline (paired) | | +0.22 [+0.04, +0.39] | +0.16 [−0.01, +0.34] |
| Ante 8 boss beaten (= win) / Ante 5 boss | 22.1% / 77.6% | 22.3% / 79.0% | 21.7% / 78.3% |
| Joker-order lost blinds (pooled) | 242 | 270 | 250 |
| Forced exits, truncations, dead ends, masked actions | 0 | 0 | 0 |
| `ao_check` / `panel_valid` | PASS / VALID | PASS / VALID | PASS / VALID |
| Training wall time (3 copies at once) | 106.8 min | 57.9 min | 55.7 min |
| Steps/s per copy, whole run | 15.6k | 28.8k | 29.9k |
| Steps/s, 3 copies together, whole run | ~46.8k | ~86.3k | ~89.7k |
| Speed-up over baseline | 1.00× | 1.84× | 1.92× |

The perf plan projected 89-100k steps/s across three copies for a 100M run (`perf_detour/blueprint.md`); the
`3453cff3` commit measured 79k (exact) and 81k (B1+B2) for three 100M copies before NA. Tonight the whole-run
aggregate was 86k (A) and 90k (B). Late in each run the copies held 30-33k each, about 92-99k together; start-up
and the first 10M steps are slower (A averaged 76.5k and B 85.6k over the first 10M).

## V3_DEV at 30M, 60M and 100M (owner-approved milestone evals, 21 Dec 02:04-02:08 SGT, AC power)

The 30M and 60M checkpoints (`ckpt/ppo_30007296_steps.zip`, `ppo_60006400_steps.zip`) played the same 3,000 V3_DEV
games as the finals, with the same `eval_milestones.sh` settings (`--fast-amx`, joker-order check on, no `BALATRO_*`
switch). `ao_check` passed on all four. The pre-registered verdict applies to 100M only, so the milestone comparisons
are descriptive. The CSV export accepts final models only (`panel_valid`), so the milestones live in
`data/jackdaw_1.3.0/v3_noao100m_na_{exact,b1b2}_{30M,60M}_V3_DEV_summary.json`, as the baseline's do.

| Milestone | Baseline wins s1/s2/s3 → pooled | Run A | Run B | A − base (paired, 95% CI) | B − base | B − A |
| --- | --- | --- | --- | --- | --- | --- |
| 30M | 41/47/47 → 4.50% | 57/61/38 → 5.20% | 61/58/71 → 6.33% | +0.70 [−0.23, +1.63] | +1.83 [+0.82, +2.85] | +1.13 [+0.13, +2.14] |
| 60M | 114/118/120 → 11.73% | 123/106/109 → 11.27% | 122/131/136 → 12.97% | −0.47 [−1.88, +0.95] | +1.23 [−0.15, +2.62] | +1.70 [+0.35, +3.05] |
| 100M | 214/215/234 → 22.10% | 251/209/209 → 22.30% | 220/219/213 → 21.73% | +0.20 [−1.45, +1.85] | −0.37 [−2.03, +1.30] | −0.57 [−2.23, +1.10] |

Mean blinds at 30M / 60M / 100M: baseline 11.51 / 12.88 / 13.86, Run A 11.78 / 12.74 / 14.07, Run B 12.24 / 13.08 /
14.02. Run B's copies led slightly at 30M and 60M (all three copies above the baseline's at 30M) and the lead was gone
by 100M. With three copies this is not evidence that fast tanh speeds learning; it is a reason to keep the milestone
evals in the next comparison. All three arms roughly doubled their win rate from 60M to 100M, so none has plateaued.

## Learning curves (training logs, one rollout window per point: noisy)

| Step | Arm | Mean ante reached s1/s2/s3 | Training win rate s1/s2/s3 | Entropy loss s1/s2/s3 | Approx KL (range) | Explained variance (range) |
| --- | --- | --- | --- | --- | --- | --- |
| 10M | base | 3.47 / 3.14 / 3.98 | 0 / 0 / 0 | −2.06 / −2.02 / −1.98 | .012-.014 | .67-.76 |
| 10M | A | 3.71 / 3.27 / 3.46 | 0 / .01 / 0 | −2.10 / −2.17 / −2.03 | .013-.014 | .66-.72 |
| 10M | B | 3.43 / 3.80 / 3.56 | 0 / 0 / 0 | −2.12 / −2.03 / −1.91 | .013-.015 | .71-.77 |
| 30M | base | 4.48 / 4.79 / 4.68 | .030 / .035 / .025 | −1.65 / −1.63 / −1.69 | .011-.014 | .73-.81 |
| 30M | A | 5.12 / 5.03 / 4.42 | .070 / .025 / .015 | −1.69 / −1.62 / −1.61 | .012-.014 | .66-.81 |
| 30M | B | 4.96 / 4.99 / 4.84 | .025 / .015 / .030 | −1.63 / −1.65 / −1.60 | .013-.015 | .73-.79 |
| 60M | base | 5.68 / 5.67 / 6.05 | .075 / .060 / .065 | −1.16 / −1.27 / −1.14 | .008-.010 | .76-.82 |
| 60M | A | 5.67 / 5.85 / 5.48 | .070 / .065 / .065 | −1.22 / −1.13 / −1.22 | .010-.012 | .76-.85 |
| 60M | B | 5.53 / 5.92 / 6.05 | .105 / .125 / .120 | −1.20 / −1.10 / −1.22 | .009-.010 | .76-.85 |
| 100M | base | 6.54 / 7.02 / 6.66 | .180 / .235 / .230 | −0.64 / −0.61 / −0.49 | .002-.003 | .73-.81 |
| 100M | A | 6.77 / 6.75 / 6.42 | .200 / .250 / .170 | −0.54 / −0.51 / −0.60 | .002-.003 | .75-.80 |
| 100M | B | 6.67 / 6.49 / 6.86 | .230 / .185 / .245 | −0.55 / −0.65 / −0.56 | .002-.002 | .78-.79 |

The three arms follow the same path. Entropy falls from about −2.1 to about −0.55 as the entropy coefficient's linear
schedule runs down. KL and clip fraction shrink with the learning rate. The critic's explained variance stays at
0.73-0.85. No arm shows entropy collapse, a KL spike or a critic breakdown. No value was NaN or infinite, and the
guard never fired: peak memory 0.97 GB per copy, swap flat at 432-440 MB.

## What this does and does not mean

- It means the NA trainer (FP16 forward, BF16 backward, FP32 accumulation) can replace exact FP32 training for this
  recipe at 100M steps without a measurable loss, and B1+B2 fast tanh can be stacked on it. The stack is about 1.9
  times faster end to end.
- Run A against the baseline is not a pure NA test: it also changes Tier A's float reduction order and the scheduling
  switches (see `prereg.md`). Run B against Run A is the clean one-variable test, of fast tanh alone.
- All three arms were evaluated with exact tanh, so Run B's models played with slightly different numerics than they
  trained with. They still matched. Checked: no `BALATRO_*` switch was set in the eval, and the eval actor
  (`scripts/v3_eval_amx.py`) has no fast-tanh path; it uses Accelerate `vvtanhf`.
- Runs A and B were scored on the `902c860f` eval code, the baseline on `da53f784`. The perf work re-scored the
  baseline's models on the fast-scorer code with 0 of 3,000 V3_DEV game diffs (`perf_jackdaw/results.md`), and Tier A
  reports V3_SMOKE 221/1000 unchanged (`3453cff3` commit message), so the scoring route is not a confound.
- The evaluation covers V3_DEV only (1,000 deals per copy). The 30M and 60M checkpoints were kept, not evaluated.
- Training-log win rates at 60M (B .105-.125 against A and baseline .06-.075) come from one rollout window each and
  are noise-sized. The 100M V3_DEV evaluation is the result.

## Failure picture (what to try next)

Unchanged from `v3_noao100m`: about 78% of games beat the Ante 5 boss, but only 41% beat the Ante 7 boss and 22% win.
The biggest single loss is Antes 6-8. Games with fewer than 3 blind skips rarely win (2-8% in Run A), but this is
descriptive only: a longer game has more blinds to skip. The joker-order check still finds 242-270 blinds lost per
3,000 games where a better joker order would have beaten the blind.
