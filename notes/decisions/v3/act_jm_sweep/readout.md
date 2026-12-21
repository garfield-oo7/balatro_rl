# Readout: slot-activation and joker-moves screen (`v3-act-jm-sweep`)

Pre-registration: `prereg.md` (with amendments 1-3). Every run, check and decision: `launch_log.tsv`. Numbers:
`readout_100M.json`, `readout_30M.json`, `readout_60M.json` (made by `launchers/readout.py`; games paired by deal
and copy index, 95% interval clustered by deal). Machine: MacBook M5 Pro, AC power, 21 Dec 2026 03:01-13:20 SGT.

**Status:** final for the No-AO batches, `jm_tanh` and `jm_softsign`. `jm_leaky_relu` started at 12:13 SGT under the agreed
12:45 start cutoff and stops at 13:20 SGT without a 100M result; its partial curve is appended to `launch_log.tsv`.

## Result in one paragraph

Of the four slot activations tried in place of `tanh` (No-AO, 3 copies x 100M steps, 3,000 V3_DEV games each),
**SiLU scored best: 23.37% against Run B's 21.73% (+1.63 points, 95% CI -0.08 to +3.35, sign test p = 0.057)**.
Softsign (-0.27) and leaky ReLU (-0.53) are level with `tanh`; hardtanh is 1.60 points lower and does not advance. No
unbounded activation blew up. SiLU's lead is not significant at 95%, and it is the best of four tries, so it needs
the 6-copy confirmation. The joker-moves arm failed. After the fidget-tax fix the agent spends 85-92% of its
environment steps shuffling jokers. `jm_tanh` was stopped by the owner at 37 min. **`jm_softsign` ran to 100M and
collapsed: 2.03% on V3_DEV (61 of 3,000), against 21.47% for the same activation without joker moves.**

## No-AO activation screen (100M, V3_DEV, 3 copies x 1,000 deals)

| Batch | Wins / 3,000 | Win rate (copies) | vs Run B, points [95% CI] | Sign test (only A / only B) | Blinds beaten | Blinds vs Run B [95% CI] | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Run B (`tanh`, reference) | 652 | 21.73% (22.0 / 21.9 / 21.3) | | | 14.02 | | |
| `noao_silu` | 701 | **23.37%** (23.9 / 21.9 / 24.3) | **+1.63** [-0.08, +3.35] | 344 / 295, p = 0.057 | 14.05 | +0.03 [-0.14, +0.21] | ADVANCE |
| `noao_softsign` | 644 | 21.47% (23.5 / 20.2 / 20.7) | -0.27 [-1.90, +1.37] | 304 / 312, p = 0.78 | 13.56 | **-0.46** [-0.64, -0.27] | ADVANCE |
| `noao_leaky_relu` | 636 | 21.20% (23.0 / 22.2 / 18.4) | -0.53 [-2.22, +1.16] | 302 / 318, p = 0.55 | 13.50 | **-0.52** [-0.71, -0.34] | ADVANCE |
| `noao_hardtanh` | 604 | 20.13% (18.9 / 20.8 / 20.7) | -1.60 [-3.28, +0.08] | 286 / 334, p = 0.059 | 13.98 | -0.04 [-0.23, +0.14] | NOT ADVANCED |

Verdict rule (prereg): ADVANCE when no copy collapses (under 16%), no guard stop, and the point estimate is at least
-1.0 point from Run B.

Boss pass rate by ante (pooled, share of the 3,000 games that beat that ante's Boss Blind):

| Ante | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 (win) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Run B | .978 | .958 | .946 | .902 | .783 | .614 | .408 | .217 |
| silu | .980 | .959 | .946 | .912 | .796 | .634 | .428 | .234 |
| softsign | .974 | .951 | .935 | .897 | .781 | .600 | .402 | .215 |
| leaky_relu | .977 | .952 | .939 | .894 | .779 | .605 | .394 | .212 |
| hardtanh | .973 | .950 | .936 | .899 | .781 | .600 | .378 | .201 |

SiLU's gain is spread over Antes 4-8 rather than concentrated at the last boss. Deals won by at least one copy: SiLU
423, softsign 393, leaky ReLU 386, Run B 385, hardtanh 358.

### Milestones (V3_DEV win rate; difference from Run B in points)

| Batch | 30M | 60M | 100M |
| --- | --- | --- | --- |
| Run B (`tanh`) | 6.33% | 12.97% | 21.73% |
| silu | 5.67% (-0.67) | 13.83% (+0.87) | 23.37% (+1.63) |
| softsign | 4.40% (-1.93) | 12.33% (-0.63) | 21.47% (-0.27) |
| leaky_relu | 5.30% (-1.03) | 12.37% (-0.60) | 21.20% (-0.53) |
| hardtanh | 4.63% (-1.70) | 11.50% (-1.47) | 20.13% (-1.60) |

All four start slower than `tanh` at 30M. SiLU passes `tanh` by 60M and the gap grows to 100M. The ranking SiLU >
softsign ≈ leaky ReLU > hardtanh is the same at 60M and 100M.

### Training stability and speed

| Batch | Wall time | Real aggregate steps/s | At ~99M: entropy loss / approx KL / clip / value loss / EV |
| --- | --- | --- | --- |
| Run B | 55.7 min | 89.7k | -0.58 to -0.63 / .0026-.0027 / .012-.016 / .37-.50 / .71-.82 |
| softsign | 49.1 min | 101.8k | -0.45 to -0.62 / .0020-.0021 / .009-.013 / .46-.49 / .71-.76 |
| leaky_relu | 56.8 min | 88.0k (a ~7-min macOS slowdown; ~34k per copy at full speed) | -0.55 to -0.57 / .0026-.0034 / .012-.018 / .43-.51 / .75 |
| hardtanh | 46.7 min | **107.0k** | -0.51 to -0.59 / .0022-.0026 / .011-.015 / .32-.37 / .81-.82 |
| silu | 52.5 min | 95.2k | -0.62 to -0.71 / .0019-.0031 / .008-.015 / .40-.61 / .68-.79 |

No guard stop, no non-finite metric, no forced exit, truncation, dead end or masked action in any No-AO batch.
`ao_check` PASS (no reorder), `panel_valid` VALID and `finalize_panel` done for every 100M panel; `ao_check` and
`finalize_panel` for every milestone panel. Steps/s are measured by each run's own `done:` line (100M real steps over
its wall time), three copies at once.

### What this does and does not mean

- **SiLU is the lead candidate, not a proven winner.** Its interval just touches zero, and picking the best of four
  comparisons inflates its edge (one false "better" in 20 per comparison at 95%). The 60M checkpoint points the same
  way (+0.87), which is weak support from the same three copies, not independent evidence.
- **The comparison carries the merged stack.** Run B trained at `902c860f`; every batch here trained at `d05902b1`
  (the joker-moves merge plus the `--slot-act` code) with another native module. Softsign and leaky ReLU both lose
  about half a blind per game with intervals that exclude zero, while hardtanh and SiLU do not. A stack effect would
  hit all four alike, so this pattern points at the activations rather than the stack, but a `noao_tanh` run at
  `d05902b1` is the only way to separate them.
- **Speed.** The bounded cheap activations are faster per step: hardtanh +19% and softsign +13% over Run B. SiLU
  is +6%. Speed does not change the win-rate verdicts.

## Joker moves after the fidget-tax fix

### `jm_tanh` (batch 1): stopped by the owner after 37 min

Fix A/B (`4704d762`) counts only real committing steps toward `--timesteps` and gives move sub-steps no entropy bonus.
In this run the agent learned to shuffle jokers far more than the pre-fix run did:

| Time (SGT) | Real steps s1 / s2 / s3 | Sub-step share | Moves per episode | Real steps/s per copy |
| --- | --- | --- | --- | --- |
| 03:12 | 13.4M / 7.8M / 12.3M | .04 / .63 / .27 | 1.3 / 39 / 11 | 22.7k / 9.9k / 17.6k |
| 03:32 | 31.2M / 15.9M / 19.5M | .69 / .83 / .82 | 67 / 142 / 112 | 8.7k / 5.0k / 3.9k |
| 03:38 | 34.6M / 17.6M / 21.2M | .70 / .85 / .86 | 73 / 115 / 148 | falling |

The pre-fix run (`v3_jm100m`) made 4-11 moves per episode. Environment steps stayed equal across copies (about 58M
each at 03:38), so the hardware was not the cause: the extra steps were joker moves. Move-cap hits rose to 3-14 per
episode, and entropy loss fell to about -0.8 (Run B -1.6 at 30M; Fix A computes it over real actions only, so the
two are not directly comparable). At 30M, s1 reached mean ante 4.38 against Run B's 4.84-4.99. At current rates the
batch needed 5 more hours, so the owner stopped it (decision A, 03:39 SGT) and held the other JM batches.

**Why it happens, as a hypothesis.** Under Fix B a joker move costs no budget, and under Fix A it earns no entropy
bonus. What is left to discourage it is at most the discount over the extra sub-steps, if the buffer discounts them at all (not checked here); either way it is small.
A policy that is unsure can shuffle for free, so the shuffling is not pushed down. This is a loophole in the training
setup (the stall pattern in the project's glossary), so the JM results here are a failure to write up, not a
result.

### `jm_softsign` (batch 6; owner amendment 3, run to the 13:20 SGT deadline)

Started 07:14 SGT, all three copies reached 100M real steps at 12:03-12:08 SGT (289-294 min, 5.67-5.77k real steps/s
per copy, 17.2k aggregate, against 101.8k for `noao_softsign`). Exits 0 0 0, no guard stop, no non-finite metric.

| | `jm_softsign` | `noao_softsign` | Run B | pre-fix `v3_jm100m` |
| --- | --- | --- | --- | --- |
| V3_DEV wins / 3,000 | **61 (2.03%)**; copies 2.0 / 1.6 / 2.5% | 644 (21.47%) | 652 (21.73%) | 510 (17.00%) |
| Blinds beaten | 11.55 ± 0.79 | 13.56 | 14.02 | 14.01 |
| Paired difference, points [95% CI] | | -19.43 [-21.29, -17.57] | -19.70 [-21.62, -17.78] | -14.97 [-16.63, -13.30] |
| Training win rate at ~99M | 3.0 / 2.0 / 4.0% | 22 / 18.5 / 17.5% | 21.5 / 23 / 18% | 17 / 11.5 / 14% |
| Joker moves per episode at ~99M (training) | 276 / 442 / 274 | n/a | n/a | 4-11 |
| Move-cap hits per episode (training) | 26 / 42 / 26 | n/a | n/a | |

Verdict: **COLLAPSE** (every copy under the 12% JM line). The training win rate agrees with the evaluation, so this is
not an evaluation artefact. Evaluation: `ao_check` PASS, `panel_valid` VALID, `finalize_panel` 708.2 MB -> 24.0 MB, 0
forced exits, truncations, dead ends or masked actions. In the 3,000 evaluation games the agent made 302.5 joker
moves and 99.4 undos per game and hit the move cap 86,352 times (28.8 per game).

Boss pass rate by ante: .961 / .931 / .895 / .809 / .572 / .280 / .106 / .020 (Run B .978 / .958 / .946 / .902 /
.783 / .614 / .408 / .217). The agent survives the early antes and falls away from Ante 5 on.

Joker-order check (pooled, 76,626 searched hands): 72.2% of hands on a best order, 196 blinds lost after a hand a best
order would have won, 0 incomplete. The order quality is not the problem; the agent reorders constantly and plays
weakly.

**Why it fails, as a hypothesis.** Fix B makes a joker move cost no budget and Fix A gives it no entropy bonus.
What is left to discourage a move is at most the discount over the extra sub-steps, if the buffer discounts them at
all (not checked here); either way it is small. The policy shuffles freely, its real-action entropy falls early
(-0.8 by 30M against -1.6 for Run B), and it learns to play on far fewer real decisions per unit of wall time.
This is a loophole in the training setup (the stall pattern in the project's glossary): a failure to write up, not a
result, and a regression from the pre-fix run (17.00%). The clean comparison is against `noao_softsign` (same
commit, module, switches and activation; only `--joker-moves` differs): -19.4 points. The pre-fix comparison also
changes the trainer stack and the engine build, so it is descriptive.

## Recommendation

1. **Advance SiLU to the 6-copy confirmation**, with a `noao_tanh` arm at the same commit (`d05902b1`) in the same
   night as the control this screen lacked: SiLU s1-s6 and `tanh` s1-s6, about 2 x 2 batches of about 55 min.
2. **Softsign as the speed option.** Its win rate is level with `tanh` and it trains 13% faster, but it loses half a
   blind per game. Worth a confirmation only if training speed becomes the limit.
3. **Do not run more joker-moves batches until the fidgeting is fixed; treat Fix A/B as a regression.** The
   pre-fix run (17.00%) beat the fixed one (2.03%) by 15 points. One direction to design and review first:
   give move sub-steps some cost again (budget, entropy or a tighter move cap than `max(10, 2 x jokers)`), then check
   the sub-step share in a short run before any 100M batch. That is a change to the training setup and needs the
   owner's decision.
4. **Not advanced:** hardtanh (-1.60 points at 100M, and behind `tanh` at every milestone) and leaky ReLU (level on
   win rate, but no better than softsign and slower).
