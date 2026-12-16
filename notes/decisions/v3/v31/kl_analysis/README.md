# Why v3.1's early PPO updates are smaller than A2's

## Correction after the result (16 Dec 2026)

Added on 16 Dec, after v3.1 finished its 30M steps and lost. It won 80 of 3,000 V3_DEV games against A2's 408, and all
three copies finished below the collapse line of 63, so the pre-registered reading is "the entity network is worse at
30M; keep A2's network; diagnose" (`jobs/v31/run/eval/v3_1_30M_dev/summary.json`,
`jobs/v3a2/run/eval/v3_0_short_30M_dev/summary.json`, `../hypothesis.md` row 3). The note below was written on 15 Dec
with the three copies at 2.25M steps. Nothing in the deep dive contradicts its measurements, and the deep dive cites
them twice. Its recommendation, "nothing is urgent", was wrong, and the check it left behind could not run in time.
The deep dive wrote its own post-mortem of this call in `../deep_dive/OPUS_REPORT.md` section 6. This section agrees
with it and adds the numbers.

New numbers here are 3-copy means over 1M-step bins from `../deep_dive/training/data/log_1m.csv`, the strict
separation test in `../deep_dive/training/data/separation.csv`, and the curve summaries under
`jobs/v31/run/eval/curves/` and `jobs/v3a2/run/eval/curves/`. (measured)

### What held

- **The early gap and its cause.** v3.1's first updates were 4 to 6 times smaller than A2's. The cause was A2's
  per-slot `action_net` rows on play and discard slots, plus the trunk movement those rows drive, against v3.1's
  zero-initialised hand head. The swap tests in section 4 pinned it. The deep dive checked the hand head's start from
  the code and ranked the same effect fourth of four: real, and closed by about 800k steps
  (`../deep_dive/OPUS_REPORT.md` section 4).
- **The early lag was small and temporary.** 50k to 100k steps, recovered by 800k. v3.1 then led on ante reached from
  1.25M to 2.25M. Its 30M loss did not come from its start.
- **Clipping and advantage scale stay rejected.** The deep dive lists H4a under "Ruled out" and cites section 4 of
  this note (`../deep_dive/OPUS_REPORT.md` section 5).
- **A small approx_kl is not slow learning.** This holds for the first 700k steps, which is what the tests covered.
  Section "What to change in a future recipe" then applied the rule to a later rise it does not cover. See item 5
  below.

### What did not hold

1. **"Nothing is urgent" was the wrong call.** It is correct that no recipe change could be made to a live
   pre-registered run. What was urgent was a measurement. Section 5 named the right one, the V3_DEV curve points at
   5M and 10M, and then left it to the supervisor's end-of-run schedule. v3.1 went on to spend about 21 hours per
   copy reaching 30M (launch log row B14) for a result its logs had already started to show.
2. **The watch item was right, then disarmed by its own condition.** The note recorded the rising approx_kl, then
   wrote "it is not a problem while blinds keep rising". That rise went on to 0.034 at 10M and 15M against A2's 0.012
   and 0.010, with clip fraction 0.151 against 0.084 at 10M. It is now the deep dive's leading suspect: the same
   parameter step moves v3.1's policy about 3 times as far. The deep dive ties that to the unnormalised latent, which
   grows from 30 at 1M to 96 at 20M while A2's stays at 17 to 19 (`../deep_dive/OPUS_REPORT.md` sections 2 and 4).
   (measured: the KL ratio and the latent; inferred: the link) Under the strict test, approx_kl and clip fraction are
   the first metrics to separate with v3.1 higher, at 2M, and they never overlap again. The watch item named the
   right risk and attached it to the wrong condition.
3. **Blinds beaten cannot compare two runs that skip at different rates.** A skipped blind is not a beaten blind, so
   the run that skips less beats more blinds per game at equal strength. From 3M on, A2 skipped about 1.4 to 3.8
   times as often as v3.1 as a share of its actions, and more than twice as often only through 15M: 0.023 against
   0.008 at 3M (3.0 times), 0.046 against 0.018 at 10M (2.6), 0.037 against 0.024 at 20M (1.5) and 0.040 against
   0.023 at 30M (1.7), with the widest ratios about 3.8 at 4M and 7M (`actions/SkipBlind`, 3-copy means per 1M bin).
   The ratio falls late because v3.1's s1 and s3 end near A2's rate and only s2's zero holds the mean down. The two
   runs skip alike only in the first 2M. In evaluation v3.1's s2
   never skipped at all, in any of its 1,000 games. Sections 1 and 5 read v3.1's training-blinds lead from 1M as the
   early gap closing. On ante reached, which skips do not inflate, the two runs cross back at 2.5M and v3.1 is behind
   from 4M:

   | Step | v3.1 blinds beaten | A2 blinds beaten | v3.1 ante reached | A2 ante reached |
   |---|---|---|---|---|
   | 2M | 7.38 | 6.47 | 3.16 | 2.95 |
   | 5M | 8.00 | 7.40 | 3.43 | 3.82 |
   | 10M | 8.12 | 7.05 | 3.71 | 4.05 |
   | 13M | 8.59 | 8.73 | 3.92 | 4.62 |

   Blinds beaten kept v3.1 ahead until about 12M. Under the strict test, ante reached separates with v3.1 lower from
   4M on, while blinds beaten never separates: 1 bin of 30 over the whole run. A2's own curve shows the same trap
   inside one run. Its blinds beaten sat at 7.0 to 7.5 from 4M to 10M while its ante reached rose from 3.62 to 4.05,
   over the same steps where its skip share rose from 0.028 to 0.046. (measured: the three series; inferred: that the
   skips explain the flat blinds)
4. **"While blinds keep rising" stopped holding within hours.** v3.1's training blinds beaten went flat at about 4M:
   8.06 at 4M, 8.00 at 5M, 7.98 at 6M, 8.12 at 10M. The copies were at 2.25M when this note read the logs on the
   afternoon of 15 Dec, and at 7.4M by 20:43 SGT the same evening (launch log row B12), so the condition failed that
   evening. The mean stayed between 8.0 and 8.3 from 4M to 11M, then rose slowly to 12.0 at 30M. Nobody re-read the
   condition. (measured)
5. **The trigger could not fire, and would not have fired.** The trigger was "if the 5M curve point disappoints".
   `../supervisor_v31.sh` runs every curve point after the final 30M evaluation, at lines 108 to 124, so the 5M point
   was computed at 12:03 SGT on 16 Dec (`jobs/v31/run/eval/curves/v3_1_5013504_dev200/summary.json`, written
   2026-12-16T04:03:41Z; all six points were done by 12:16), about 18 hours after the copies passed 5M steps at about
   18:05 SGT on 15 Dec (first heartbeat above 5M at 18:07 SGT, `jobs/v31/run/logs/heartbeats.tsv`; launch log row
   B15). Even on time its wins would have said nothing: v3.1 won 1 of 600 curve games at 5M against A2's 2, a gap
   this note itself calls noise, and 10M gave 2 against 8. Its Ante 5 Boss share would have: 24.3% against A2's
   35.3% (`../../v31_tests/launch_log.tsv` row T4). A trigger needs a measure whose gap
   at that step is larger than its noise.

### What to do differently

1. **Compare runs that skip at different rates on ante reached or on wins, never on blinds beaten.** This is now the
   bar for the single-change arms L and S: training mean ante reached in the 0.5M window ending at 5M, which splits
   every v3.1 copy (3.42 to 3.47) from every A2 copy (3.75 to 3.89), plus the share of 600 curve games beating the
   Ante 5 Boss, 24% for v3.1 against 35% for A2 (`../../v31_tests/hypothesis.md`,
   `../../v31_tests/gate_5m.py`).
2. **Run the curve point during the run, as a script with a number, a step and an action.** `../../v31_tests/gate_5m.py`
   is that gate for arms L and S. A watch item written as prose, with its condition resting on a second metric that
   nobody re-reads, is not a check.
3. **Pick the measure that separates at the step the trigger names.** Judge a trigger before the run by checking the
   gap it needs against the spread it will see. At 5M both A2 and v3.1 won 1 or 2 of 600 curve games, so curve wins
   cannot carry a 5M decision. Ante reached and the Ante 5 Boss share can.
4. **State a rule's scope with the rule.** "Do not compare approx_kl across architectures as a learning-speed meter"
   was right for the first 700k steps, where A2's large approx_kl came from its per-slot rows. The later rise has
   another cause, and reusing the rule hid it. Arm L puts a LayerNorm on the trunk output and tests that rise
   directly. Arm L started at 17:14:53 SGT on 16 Dec and the owner paused it at 17:57 SGT at about 0.97M steps; as
   of 19:00 SGT on 16 Dec its three copies are still paused and wait on the owner's word to resume.

The original note follows, unchanged.

Date: 15 Dec 2026, while v3.1 was training (s1 to s3 at 2.25M steps when the logs were last read).
Scripts, data and tables are in this folder. Labels: **measured** means this folder computed it. **Inferred** means it
follows from measured numbers. **Guess** means it is not tested.

## The question

v3.1 and Ablation A2 use the same recipe: lr 3e-4 linear, clip 0.2, 5 epochs, batch 2048, 8 envs x 1024 steps, and the
same training seeds and deal streams. Only the policy differs. A2 uses `V3Policy` (`scripts/v3_policy.py`, obs v3,
hand_cap 8). v3.1 uses `V31Policy` (`scripts/v31_policy.py`, hand_cap 32). In the first 180k steps v3.1 logged
approx_kl of about 0.005 and a clip fraction of about 0.03. A2 logged 0.012 to 0.028 and 0.10 to 0.23. We wanted to know
why, and whether it means v3.1 learns more slowly.

## The answer in plain language

Four terms first:

- **approx_kl**: how far one update moved the policy's choice probabilities. 0 means no change.
- **Clip fraction**: the share of training samples where the new probability moved more than 20% from the old one.
  PPO stops pushing on those samples.
- **Entropy**: how spread out the choices are. High means close to random. Low means decisive.
- **Explained variance**: how much of the variation in real returns the critic predicts. 1 is perfect. 0 is no better
  than always guessing the average.

The answer:

1. **The gap is real, but it only lasts for the first 600k to 700k steps.** It is 4 to 6 times at 0-100k steps. By
   500k-1M steps the two runs' approx_kl are equal (v3.1 0.0145 to 0.0164, A2 0.0142 to 0.0148). After about 800k
   steps v3.1's updates are larger than A2's: 0.023 against 0.013 at 2M. (measured, 3 copies each)
2. **The cause is how each policy scores a play or a discard when training starts.**
   - In A2, each of the 436 play and discard slots has its own output row in `action_net`. Those rows, and the trunk
     movement they drive, move A2's hand-play logits a lot from the first update. On s1 at step 0, cutting either one
     cuts approx_kl from 0.024 to about 0.005. Detaching `action_net` on hand slots gives 0.0046. Freezing the trunk
     gives 0.0057. (measured) A likely reason is that Adam steps each row by about the learning rate, however few
     samples its slot had. (inferred)
   - In v3.1, one shared hand head scores every slot, and its output layer starts at zero. At step 0 the hand-play
     logits are the menu bias only, and they barely move: hand-play KL is 0.0001 to 0.0002 per decision.
   - The swap tests confirm it. Taking `action_net` off A2's hand slots cuts A2's first-update approx_kl from 0.019 to
     0.008. Adding it to v3.1's hand slots raises v3.1's from 0.0033 to 0.019, A2's level. (measured)
3. **It cost v3.1 time early, then v3.1 caught up.**
   - From 150k to 650k steps, v3.1 beat fewer blinds per training game than A2, a lag of 50k to 100k steps. At 500k it
     beat 4.2 blinds against A2's 5.1.
   - The curves meet at about 700k to 800k steps. From 1M on, v3.1 beats more blinds per training game than A2: 6.8
     against 6.5 at 1M, and 7.8 against 6.6 at 2M.
   - These are training games, played with sampled actions on training deals, not the evaluation.
   - v3.1's hand play is also more decisive by then (entropy 3.3-3.6 against 3.9-4.1 at 1M). Sampled play favours a
     more decisive policy, so part of the training-blinds lead may vanish under greedy evaluation. (inferred)
   - The lag is measured. That the small early updates caused it is inferred: it fits the timing, but no run tested it.
4. **A small approx_kl is not, by itself, a sign of slow learning.** It measures how far the policy moves, not whether
   it moves the right way. Over 540k to 1M steps, the two runs moved the same net distance and spent the same total
   approx_kl to do it. Neither run's updates are more back-and-forth than the other's. (measured; see section 5)

## Method

| Part | What | Script | Data |
|---|---|---|---|
| 1 | SB3 log tables, both runs, 3 copies, step-matched | `parse_logs.py` | `data/log_summary.csv`, `data/windows.txt`, `data/lag.csv` |
| 2, 3 | Checkpoint pairs. 4,096 decisions from the old checkpoint's own sampled play on KLAN deals (prefix `KLAN<seed>x<i>`, 8 envs, AO1 layer, each run's own env config). Exact KL(old ‖ new) over all legal actions, by phase. KL with one logit term swapped new-for-old. Coarse KL over {play, discard, other}. Entropy, and the spread of each logit term over legal hand slots. | `probe.py pair` | `data/pair_*.json` |
| 4 | One controlled update. The checkpoint's resume bundle replays the run's own in-flight games on its TRAIN deals (`v3_train.restore`), or a fresh model is built as the trainer builds it. Then SB3's own `collect_rollouts` (8,192 decisions, VecNormalize from the bundle) and `train()` run on a copy. Variants freeze a group, scale the head's steps, or move `action_net` on or off the hand slots. 3 minibatch orders per variant. | `probe.py update` | `data/upd_*.json` |
| H1 over time | Norm of the zero-initialised output layers per checkpoint | `head_norms.py` | `data/head_norms.csv` |

`report.py data/ > tables.md` renders every table below and a few more.

Checks (measured):

- The recombined logits match each policy's own `get_distribution` to 2e-6.
- The phases from `obs["global"][0:6]` match the env's phase string on all 128 test decisions.
- The policy modules' sha256 match both runs' manifests.
- The controlled update reproduces the run's own update exactly. With the run's restored RNG ("asrun",
  `data/asrun_*.json`), the 540k s1 update logged approx_kl 0.0147890 and clip 0.094 for v3.1. The run's log row
  (557056) has 0.01478895 and 0.094. A2 gave 0.0168116 and 0.103 against 0.01681159 and 0.103. At 2015232 s1 v3.1
  gave 0.0236128 against 0.02361284. The asrun rows inside `data/upd_*_0k_*` and `upd_*_540k_*` came from an earlier
  version of `probe.py`. That version drew one extra permutation before `train()`, so those rows are just another
  minibatch order. Their explained variance and value loss still match the log, so the rollout was the run's own.
- Between minibatch orders, one update's approx_kl varies by about ±20%. A2 540k s1 gave 0.0116 to 0.0159. So every
  variant is a mean of 3 orders, or of 9 with 3 seeds.

## 1. Log comparison (measured; 3-copy values, s1/s2/s3)

| Window | | approx_kl | clip_fraction | entropy_loss | pg_loss | value_loss | expl. var. | blinds beaten | episode steps |
|---|---|---|---|---|---|---|---|---|---|
| 0-100k | v3.1 | .0038/.0053/.0045 | .024/.039/.032 | -4.57/-4.72/-4.77 | -.0024/-.0028/-.0030 | .11/.22/.20 | .03/.02/.00 | .01/.02/.02 | 9.5/9.1/9.1 |
| | A2 | .0202/.0170/.0203 | .168/.147/.170 | -4.76/-4.72/-4.73 | -.0163/-.0144/-.0154 | .34/.19/.45 | .01/.03/-.02 | .07/.03/.04 | 9.7/9.5/9.6 |
| 100-250k | v3.1 | .0078/.0074/.0066 | .064/.062/.053 | -4.29/-3.96/-3.87 | -.0067/-.0069/-.0073 | .68/.94/.90 | .14/.24/.19 | .31/.58/.62 | 11.7/14.1/14.8 |
| | A2 | .0128/.0131/.0137 | .103/.109/.114 | -3.68/-3.76/-3.86 | -.0185/-.0174/-.0192 | 1.06/1.02/1.02 | .26/.24/.24 | 1.10/.92/.89 | 19.7/18.1/17.9 |
| 250-500k | v3.1 | .0105/.0112/.0100 | .076/.078/.065 | -2.64/-2.41/-2.29 | -.0102/-.0097/-.0103 | .85/.61/.63 | .45/.48/.50 | 2.57/2.97/3.53 | 32/34/41 |
| | A2 | .0146/.0147/.0149 | .111/.117/.115 | -2.50/-2.43/-2.60 | -.0206/-.0207/-.0218 | .43/.52/.51 | .53/.51/.51 | 4.22/4.02/4.10 | 49/46/47 |
| 500k-1M | v3.1 | .0149/.0145/.0164 | .097/.090/.100 | -2.10/-2.02/-2.07 | -.0137/-.0131/-.0160 | .29/.27/.24 | .65/.66/.68 | 5.63/5.85/5.99 | 56/57/61 |
| | A2 | .0142/.0148/.0144 | .106/.114/.108 | -2.30/-2.35/-2.29 | -.0219/-.0226/-.0219 | .24/.26/.25 | .67/.62/.65 | 5.95/5.64/5.92 | 64/61/62 |

Source: `data/windows.txt`. Learning rate and the entropy coefficient follow the same schedule in both runs (0.000296 at
500k, 0.000291 at 1M in both logs). The rollout logs carry no reward mean. Blinds beaten (`balatro/mean_rounds_beaten`)
and episode steps (`run/agent_steps`) stand in for it. Point values at 100k, 250k, 500k and 1M are in
`data/log_summary.csv`.

The trend, as 3-copy means over 50k windows (`data/lag.csv`):

| step | v3.1 approx_kl | A2 approx_kl | v3.1 blinds | A2 blinds | A2 step at v3.1's level |
|---|---|---|---|---|---|
| 100k | 0.0059 | 0.0202 | 0.03 | 0.07 | 100k |
| 200k | 0.0075 | 0.0126 | 0.41 | 0.82 | 200k |
| 300k | 0.0083 | 0.0136 | 1.63 | 2.88 | 250k |
| 400k | 0.0107 | 0.0146 | 3.15 | 4.22 | 350k |
| 500k | 0.0124 | 0.0146 | 4.24 | 5.14 | 450k |
| 600k | 0.0140 | 0.0151 | 4.97 | 5.31 | 500k |
| 700k | 0.0144 | 0.0149 | 5.56 | 5.49 | 650k |
| 800k | 0.0158 | 0.0146 | 6.01 | 6.03 | 800k |
| 1M | 0.0168 | 0.0134 | 6.79 | 6.48 | A2 never sustains it |
| 1.5M | 0.0199 | 0.0132 | 7.38 | 6.73 | |
| 2M | 0.0229 | 0.0132 | 7.84 | 6.63 | |

Other differences:

- **pg_loss.** v3.1's policy-gradient loss stays about 60% of A2's in size even at 500k-1M, where approx_kl is equal.
  (measured)
- **Early value loss.** v3.1's value loss is smaller at 0-100k (0.11-0.22 against 0.19-0.45). It peaks later and
  lower. (measured) It tracks episode length. Its episodes grow later. (inferred)
- **Entropy.** v3.1's entropy loss is higher at 0-250k. It is lower than A2's from 500k on (-2.07 against -2.31). So
  v3.1 becomes the more decisive policy. (measured)

## 2. Where the change sits, by decision type (measured)

### One update: a fresh model (step 0) and the 540k checkpoint, base variant

Means over 3 seeds x 3 minibatch orders. Per-phase KL is the mean exact KL over that phase's decisions. Share is the
phase's part of the total KL. Source: `tables.md`, "One controlled update".

| | approx_kl | clip | exact KL | hand KL | shop KL | pack KL | blind-select KL | share hand | share shop |
|---|---|---|---|---|---|---|---|---|---|
| A2, step 0 | 0.0188 | 0.153 | 0.0199 | 0.0232 | 0 | 0 | 0.0088 | 0.90 | 0 |
| v3.1, step 0 | 0.0033 | 0.067 | 0.0038 | **0.0001** | 0 | 0 | 0.0186 | 0.02 | 0 |
| A2, 540k | 0.0153 | 0.106 | 0.0119 | 0.0188 | 0.0082 | 0.0093 | 0.0012 | 0.76 | 0.18 |
| v3.1, 540k | 0.0128 | 0.087 | 0.0113 | 0.0103 | 0.0190 | 0.0230 | 0.0024 | 0.43 | 0.44 |

- **Step 0.** A2 spends 90% of its first update's KL on hand play. v3.1 moves hand play by almost nothing. All of v3.1's
  first-update KL is in blind select, the only phase where its logits come from `action_net`. There v3.1 moves more
  than A2 (0.019 against 0.009).
- **540k.** The two updates are the same size. v3.1 puts more of the change in the shop and pack phases and less in
  hand play.

### Checkpoint drift

Source: `data/pair_*.json`, and `tables.md`, "Checkpoint drift".

| | KL all | hand (share) | shop (share) | pack | blind | hand: coarse play/discard/other | hand: within kinds |
|---|---|---|---|---|---|---|---|
| v3.1 245k→295k, s1 | 0.068 | 0.061 (0.58) | 0.131 (0.30) | 0.175 | 0.028 | 0.0075 | 0.053 |
| v3.1 491k→540k, s1-s3 | 0.049-0.059 | 0.048-0.059 (0.48-0.55) | 0.070-0.090 (0.35-0.38) | 0.10 | 0.001-0.021 | 0.005-0.010 | 0.042-0.055 |
| v3.1 540k→1.03M, s1-s3 | 0.35-0.47 | 0.43-0.71 (0.55-0.70) | 0.38-0.46 (0.23-0.30) | 0.39-0.56 | 0.10-0.17 | 0.07-0.13 | 0.36-0.58 |
| A2 540k→1.03M, s1-s3 | 0.34-0.42 | 0.55-0.72 (0.79-0.86) | 0.15-0.23 (0.11-0.15) | 0.14-0.27 | 0.02-0.04 | 0.05-0.08 | 0.49-0.64 |
| v3.1 1.03M→1.08M, s1-s3 | 0.055-0.072 | 0.045-0.069 (0.31-0.45) | 0.096-0.127 (0.43-0.50) | 0.13-0.21 | 0.01-0.03 | 0.006-0.011 | 0.039-0.059 |

- **Within kinds.** In both runs most hand-play change is inside a kind: which play, or which discard. Little of it
  is the split between playing and discarding. (measured)
- **Phases.** Per decision, v3.1 changes its shop and pack choices about twice as much as A2 over the same steps. It
  changes its blind-select choices 3 to 8 times as much. (measured)

### Entropy by phase, at each checkpoint (old checkpoint's own play)

| | hand | shop | pack | blind select |
|---|---|---|---|---|
| v3.1 245k s1 | 5.05 | 1.16 | 1.93 | 0.13 |
| v3.1 540k s1-s3 | 3.59-3.93 | 0.89-0.99 | 1.51-1.63 | 0.02-0.11 |
| A2 540k s1-s3 | 4.12-4.16 | 0.81-1.00 | 1.39-1.69 | 0.05-0.21 |
| v3.1 1.03M s1-s3 | 3.30-3.56 | 0.79-0.94 | 1.41-1.63 | 0.05-0.30 |
| A2 1.03M s1-s3 | 3.94-4.12 | 0.75-0.98 | 1.23-1.65 | 0.15 |

v3.1 is more decisive in hand play than A2 at the same step from 540k on. (measured)

## 3. Inside the hand-play logits (measured)

"Spread" is the standard deviation of a term across the legal play and discard slots of one decision, averaged over
hand-play decisions. Sources: `tables.md`, "The old checkpoint's own logits", and `data/head_norms.csv`.

| | spread menu bias | spread action_net (in the logit?) | spread head | spread final logit | head out-weight norm |
|---|---|---|---|---|---|
| v3.1 step 0 | about 0.05 | small, no | 0 (out layer is zero) | = menu bias | 0 |
| v3.1 245k s1 | 0.055 | 0.58, no | 0.67 | 0.68 | 0.67 |
| v3.1 540k s1-s3 | 0.083-0.086 | 0.94-1.15, no | 1.01-1.44 | 1.04-1.46 | 1.10-1.25 |
| v3.1 1.03M s1-s3 | 0.089-0.109 | 0.89-1.47, no | 1.21-1.47 | 1.26-1.51 | 1.67-1.86 |
| A2 540k s1-s3 | 0.090-0.095 | 0.97-1.01, yes | 0.68-0.75 | 1.28-1.38 | 1.37-1.46 (slot head) |
| A2 1.03M s1-s3 | 0.097-0.099 | 0.85-0.99, yes | 0.77-0.93 | 1.35-1.36 | 1.87-1.92 (slot head) |

- **v3.1's head has grown from zero.** By 245k it already sets almost all of the spread between slots. The menu bias
  is small: about 0.08 of a spread of 1.0 to 1.5. The menu weights grew from 0.5 to 0.71 by 540k and 0.81 by 1M, but
  the menu channels vary little between slots. The head's out-weight norm grows steadily in every copy: 0.67 at 245k,
  1.1 to 1.25 at 540k, 1.7 to 1.9 at 1M. (`data/head_norms.csv`)
- **In A2, action_net and the slot head share the work.** At 540k `action_net`'s spread is larger than the slot
  head's.
- **Which term carries the KL.** Swap one term new-for-old and measure the KL. In A2 the hand-play KL rides mostly on
  `action_net`: 540k→1M gives swap-action_net 0.44-0.54 of 0.55-0.72. In v3.1 it rides on the head: swap-head
  0.38-0.68 of 0.43-0.71. The menu weights carry almost none in either run (at most 0.002).

## 4. One controlled update: tests of the hypotheses (measured)

Seed 1, 3 minibatch orders per row, each variant against its own seed-1 base. The 3-seed means for the H2 tests
follow the table. Source: `tables.md` and `data/upd_*_s1.json`.

| run, step | variant | approx_kl | clip | exact KL | hand KL | shop KL | blind KL |
|---|---|---|---|---|---|---|---|
| A2, 0 | base | 0.0237 | 0.149 | 0.0244 | 0.0292 | 0 | 0.0076 |
| A2, 0 | detach_an_hand: action_net gets no gradient through play/discard slots | **0.0046** | 0.021 | 0.0056 | 0.0045 | 0 | 0.0103 |
| A2, 0 | freeze_trunk | **0.0057** | 0.000 | 0.0073 | 0.0055 | 0 | 0.0150 |
| A2, 0 | freeze_action_net | 0.0000 | 0 | 0.0000 | 0.0000 | 0 | 0.0000 |
| A2, 0 | freeze_head (slot head) | 0.0237 | 0.150 | 0.0245 | 0.0294 | 0 | 0.0074 |
| A2, 0 | headlr4 (slot head steps x4) | 0.0238 | 0.149 | 0.0246 | 0.0295 | 0 | 0.0076 |
| v3.1, 0 | base | 0.0033 | 0.054 | 0.0038 | 0.0002 | 0 | 0.0184 |
| v3.1, 0 | add_an_hand: play/discard slots also get action_net, as in A2 | **0.0194** | 0.203 | 0.0179 | 0.0181 | 0 | 0.0182 |
| v3.1, 0 | headlr4: the hand head's steps x4 | 0.0067 | 0.059 | 0.0094 | **0.0072** | 0 | 0.0186 |
| v3.1, 0 | freeze_trunk | 0.0035 | 0.056 | 0.0037 | 0.0002 | 0 | 0.0179 |
| v3.1, 0 | freeze_action_net | 0.0001 | 0 | 0.0001 | 0.0002 | 0 | 0.0000 |
| A2, 540k | base | 0.0136 | 0.095 | 0.0104 | 0.0156 | 0.0085 | 0.0015 |
| A2, 540k | detach_an_hand | 0.0128 | 0.092 | 0.0113 | 0.0162 | 0.0105 | 0.0010 |
| A2, 540k | freeze_trunk | 0.0111 | 0.064 | 0.0096 | 0.0139 | 0.0088 | 0.0009 |
| A2, 540k | freeze_action_net | 0.0080 | 0.061 | 0.0072 | 0.0088 | 0.0086 | 0.0008 |
| A2, 540k | freeze_shop | 0.0111 | 0.078 | 0.0085 | 0.0157 | 0.0028 | 0.0012 |
| A2, 540k | headlr4 | 0.0160 | 0.107 | 0.0133 | 0.0214 | 0.0090 | 0.0012 |
| v3.1, 540k | base | 0.0144 | 0.089 | 0.0123 | 0.0133 | 0.0162 | 0.0050 |
| v3.1, 540k | headlr4 | 0.0176 | 0.124 | 0.0175 | **0.0242** | 0.0157 | 0.0048 |
| v3.1, 540k | freeze_trunk | 0.0080 | 0.054 | 0.0072 | 0.0094 | 0.0068 | 0.0020 |
| v3.1, 540k | freeze_action_net | 0.0118 | 0.083 | 0.0113 | 0.0115 | 0.0162 | 0.0035 |
| v3.1, 540k | freeze_shop | 0.0123 | 0.078 | 0.0110 | 0.0139 | 0.0115 | 0.0052 |
| v3.1, 540k | add_an_hand | 0.0878 | 0.263 | 0.1323 | 0.2621 | 0.0149 | 0.0040 |

The H2 tests over 3 seeds (9 runs each): A2 step 0, base 0.0188 and detach_an_hand 0.0077. v3.1 step 0, base 0.0033
and add_an_hand 0.0192. A2 540k, base 0.0153 and detach_an_hand 0.0119.

The groups do not hold the same parts in both policies. v3.1's "trunk" includes its entity encoders: the hand-card
encoder that feeds the hand head, and the `key_emb` that feeds the shop head. A2's shop embeddings sit in its "shop"
group. So freeze_trunk freezes more of v3.1's decision path than of A2's.

The v3.1 540k add_an_hand row compares nothing like for like. The `action_net` rows for play and discard slots never
trained in v3.1, but the latent they read has grown. So adding them injects large untrained logits, and the first
update moves them hard.

### Gradients, steps and latent movement (base variant; `tables.md`)

- **Clipping.** The pre-clip gradient norm is above max_grad_norm 0.5 in 92-100% of minibatches in both runs. It is
  8-14 at step 0 (mean over minibatches), where the critic's part dominates, and 0.7-1.0 at 540k. Clipping scales every gradient by one factor, and
  Adam divides that factor out per parameter. So clipping treats both runs the same. (measured: share clipped; inferred:
  the effect)
- **Advantages.** SB3 normalises advantages in each minibatch (`normalize_advantage=True` in both). The raw advantage
  std is similar: A2 0.51-1.01, v3.1 0.48-0.67. (measured)
- **Latent movement in one update** (‖Δlatent‖/‖latent‖ on hand-play decisions). At step 0 it is 0.9-1.9 for A2 and
  0.04-0.09 for v3.1. At 540k it is 0.21-0.25 for A2 and 0.09-0.14 for v3.1. (measured)
  - A2's actor trunk reads about 12.4k inputs, 11,520 of them the five menu keys, through a 12.4k x 128 first layer.
    v3.1's trunk reads about 1.4k inputs. (measured: parameter counts)
  - At step 0, v3.1's trunk gets almost no gradient: RMS step 4-5e-5 against A2's 1-2e-4. Both of v3.1's heads start
    with a zero output layer, so no gradient reaches the trunk through them. Its only path is `action_net` on the
    non-hand actions. (measured: steps; inferred: the reason)
- **Adam state at 540k.** The share of `action_net` entries whose sqrt(v) is below eps (1e-5) is 0.96-0.97 in v3.1 and
  0.78-0.79 in A2. That is v3.1's unused rows: play and discard slots never take gradient through `action_net` there.
  (measured)

## 5. Does it signal slower learning?

- **Early, yes, a little.** From 150k to 650k steps v3.1 trailed A2 on training blinds, by 50k to 100k steps (lag
  table above). (measured)
- **Then no.** The curves cross at 700k to 800k. From 1M on, v3.1 beats more blinds per training game: 7.8 against 6.6
  at 2M, 3-copy means. Its per-update KL is now larger than A2's. (measured)
- **Same net movement per unit of approx_kl.** Over 540k→1M, the net drift KL(540k ‖ 1M) is 0.35-0.47 for v3.1 and
  0.34-0.42 for A2. The summed logged approx_kl is 0.90-1.01 and 0.84-0.88. The ratios are 0.35-0.52 and 0.40-0.48.
  So the two runs turn about the same share of their per-update movement into net movement. Neither churns more.
  (measured: KLs; inferred: the reading. Logged approx_kl is a last-epoch estimate on the taken actions, so the ratio
  is rough.)
- **Early updates were small but directed.** v3.1 s1 245k→295k: net drift 0.068 against summed logged approx_kl
  0.050. Its small early updates nearly all added up in one direction. A2 has no checkpoint that early to compare.
  (measured)
- **What would tell us more.** The curve points at 5M and 10M on the first 200 V3_DEV deals. A2 won 0.3% and 1.3%
  there: about 2 and 8 wins in 600 games. Training blinds come from sampled play on training deals, so only the
  evaluation counts.
  - If v3.1 is at or above A2's win counts at 5M and 10M, the early lag is closed for good.
  - If it is clearly below, look at the shop: v3.1 moves its shop and pack choices about twice as much per step as A2.
  - At these counts a gap of 1 to 3 wins in 600 games is noise. Read the Wilson intervals before acting. (inferred)

## Hypotheses: predicted against measured

| | Prediction | Measured | Verdict |
|---|---|---|---|
| H1: the hand head's out layer starts at zero, so play and discard logits are only the menu bias early and move slowly | Hand-play KL near zero at the start. A larger head step raises it. The effect fades as the head grows. | Step 0: v3.1 hand KL is 0.0001 to 0.0002 per decision. Head steps x4 raise it about 40x on s1, from 0.0002 to 0.0072. Out-weight norm 0.67 at 245k, 1.1-1.25 at 540k, 1.7-1.9 at 1M. At 540k the head carries most of the hand KL, and x4 still raises s1's hand KL from 0.0133 to 0.0242. | **Supported** for the first few hundred thousand steps. By 245k the head, not the menu bias, sets the hand logits. |
| H2: A2's per-index action_net lets each slot move independently. v3.1's shared scorer spreads each change. | Moving action_net off A2's hand slots shrinks A2's KL. Adding it to v3.1's raises v3.1's. | Step 0 (3 seeds): A2 0.0188→0.0077 when action_net's hand-slot gradient is detached. v3.1 0.0033→0.0192 when action_net is added on hand slots. In A2 the trunk has to move too: freezing it gives 0.0237→0.0057 on s1. At 540k, detaching in A2 gives only 0.0153→0.0119. | **Supported.** The cause is action_net on play and discard slots: its rows plus the trunk movement they drive. Together with H1, this is the main cause of the early gap. Its weight shrinks by 540k. |
| H3: LayerNorm on entity rows and the trunk input damps output movement | v3.1's trunk moves less, and that limits its KL. | Both runs have LayerNorm on the trunk input. Only v3.1 has it on entity rows. v3.1's latent moves less: 0.04-0.09 against 0.9-1.9 at step 0. But freezing v3.1's trunk at step 0 leaves its KL unchanged (0.0035 against 0.0033). At 540k on s1, freezing the trunk leaves 0.56 of approx_kl in v3.1 and 0.82 in A2. The two groups hold different parts (see section 4), so that is not a like-for-like comparison. | **Not supported as the cause of the early gap.** The trunk's small early movement follows from H1 and H2: no gradient reaches the trunk through the zero-init heads. LayerNorm was not tested on its own. |
| H4a: gradient clipping or advantage scale | One run clipped more, or has larger advantages | Both runs are clipped in 92-100% of minibatches. Advantages are normalised per minibatch. Raw advantage std is similar. | **Rejected.** |
| H4b: where the KL sits | | Step 0: A2 90% hand play, v3.1 98% blind select. 540k→1M: v3.1 moves shop and pack per decision about 2x A2, and blind select 3-8x. | Describes the gap, it does not cause it. |
| H4c: the shop head | | Both runs start the shop head's output at zero. Neither moves the shop at step 0. By 540k, v3.1's shop KL per update is about twice A2's. | Not a cause of the early gap. |

## What to change in a future recipe (do not change the live run)

- **Nothing is urgent.**
  - The early slowness cost v3.1 about 50k to 100k steps at 300k-650k, and it recovered by 800k.
  - A recipe change to speed up the first 500k steps would save under 5% of a 30M-step run. (inferred)
- **If a faster start is wanted**, a later recipe can do one of two things:
  - Give the hand head's output layer a small non-zero start, such as std 0.01 instead of 0.
  - Raise the hand head's learning rate in its first updates.
  - The x4 head-step test raised the step-0 hand-play KL from 0.0002 to 0.0072 on s1 without touching other phases.
  - Test either change on a short run before adopting it. Bigger first updates are not known to help the win rate.
    (measured: KL effect; guess: benefit)
- **Do not compare approx_kl across architectures as a learning-speed meter.**
  - A2's large early approx_kl comes largely from Adam moving 436 independent slot rows and a 12.4k-input trunk layer
    at full step size.
  - At step 0, A2's latent moves by 0.9 to 1.9 times its own size in one update.
  - Judge speed by blinds and by the V3_DEV curve points. (measured: latent movement; inferred: the reading)
- **Watch item.**
  - v3.1's approx_kl keeps rising past A2's: 0.023 at 2M against 0.013, with the same clip range and lr schedule.
  - It is not a problem while blinds keep rising.
  - Most of the extra movement is in the shop and pack phases. At 2015232 on s1, one update moves a shop decision by
    0.034-0.038 against A2's 0.010-0.012. The shop and pack phases take 0.60 of v3.1's KL against 0.37 of A2's.
    (measured, s1, `data/upd_*_2015k_s1.json`)
  - The newest live pair, v3.1 s1 2.31M→2.36M, gives net drift 0.080: hand 0.081 per decision (share 0.46), shop
    0.135 (share 0.44), pack 0.13. (measured, `data/pair_v31_2310k_s1.json`)
  - If the 5M curve point disappoints, check whether this shop movement has turned into churn. Repeat the drift/sum
    ratio from section 5 on a later checkpoint pair. (guess: risk)

## Run cost

- **Compute.** About 90 minutes of one core in total. Part 4, the controlled updates, took about 60 minutes against
  the 30-minute guide: 3 seeds, 3 minibatch orders and up to 9 variants per checkpoint. Everything ran at nice 10,
  one process at a time, on 15 Dec 14:30-16:15 SGT. Peak RSS was about 4.2 GB in a controlled update: the slot head's
  (2048, 436, ~200) minibatch tensor.
- **Queues.** The exact command lists are `data/queue1.sh` (controlled updates), `data/queue2.sh` (checkpoint pairs)
  and `data/queue3.sh` (exact replays, the 2M updates, the newest pair).
- **Live run.** The guard's heartbeats showed 53-74% memory free and shrinking swap during this work, and the guard
  never stopped. Nothing under `jobs/` was written.
- **Checkpoint copies.** v3.1 checkpoints were copied to scratch before pruning and verified against
  `artifacts.jsonl` (`copy_ckpts.sh`).
