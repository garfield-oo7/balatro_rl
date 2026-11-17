# shop10 results: the shop04c finals continued +1M steps on obs v2 (`shop10v_sK`)

Build thread "shop10 build" (mcp:d8d24530), 14 Nov 2026 (SGT). Pre-registration
`notes/decisions/rust_port/shop10/preregistration.md`, frozen at `3a76505` (sha256 `b62035c7…`, `freeze.sha256`), with
amendment AM1 (campaign log 2026-11-13T18:28:04Z: the concrete post-training commands in `panel.sh`). This note
records what ran and the readouts R1-R4. It makes no claim beyond them.

**Review status.** Sol post-evaluation review r1 AGREE (`notes/decisions/rust_port/advisor/shop10_eval_sol_r1.md`)
recomputed R1-R3, the per-copy lines, the wins and all 3,600 recorded blinds values from the committed files, and checked
some R4 sums (games ending in Antes 5-6: 533 arm A, 517 AO; the 18+ tail 140 to 165; s2's low consumable use). The other
cross-copy sums in "Where games end" are this note's own arithmetic on R4 and were not checked. Earlier rounds covered the plan (Sol r1-r3),
the code (Sol r1-r3, AGREE at r3) and the freeze (Sol r1 AGREE with should-fix items, applied in AM1).

## What ran and why

Every model the project had trained before this pass trained on obs v1. For the audited shop04c line, obs v1 carried
the hidden-information channels L1-L7; S9 is suspected, on seeded panel evaluation only; which channels older recipes
carried is not established (entry 49). The owner chose to continue the three shop04c copies for 1M more steps on obs v2, which shows only what a
player can see (round 11 Q1). The recipe is shop08c's (the plain 1M continuation of the same copies) with
`--obs-version v2` added and nothing else changed. The results are `shop10v_s1`, `shop10v_s2` and `shop10v_s3`.

These copies are a v1-trained lineage continued on v2. The continuation does not erase what they learned on v1. From
here on, the network's inputs are public in training and in evaluation, so later gains are measured through an
honest interface.

**The base is fixed in advance.** The `shop10v` finals are the base for the next measurement (the LH v2 + AO 2x2)
whatever R1-R3 show (round 11 Q2). Only a stop in pre-registration section 7 could change that, and none fired.

## Training: 20.6 min, every gate passed, no recovery

- **When:** three lanes side by side on the Mac, 02:24 to 02:45 SGT on 14 Nov (18:24:31Z to 18:45:10Z on 13 Nov).
  Each copy took 20.4 to 20.6 min (810 to 816 steps/s including the network updates).
- **Gates:** 30 checks, all passed (`training/lanes.log`). At +250k, +500k and +750k each copy passed untrunk (the
  shared layers still change), health and stop S1-S3 (no drop in training blinds, no stall, no truncation). The
  health check (update size within limits) applies in the first 500k steps, so it was enforced at +250k and +500k and
  only reported at +750k. Each final passed untrunk.
- **Recovery:** none. No lane crashed.
- **Final counters** (stage two, `training/finals_report.txt`): 4,004,352 / 4,003,952 / 4,004,352, each equal to
  START + 1,000,960 as the frozen counter rule requires. Final model hashes: `training/finals_shop10v.sha256`.
- **Final S1-S3 readout** (a readout, not a gate). Nothing fired. Training blinds were 12.56 / 13.04 / 13.02, against
  a reference of 13.05 / 13.07 / 13.22. The reference is each copy's own training play 20k to 50k steps after the
  start, already on v2 and with the sampled policy, so these numbers are not comparable with the panel or with
  shop04c. Agent steps per episode 96.2 / 101.8 / 102.1 (reference 101.9 / 101.2 / 102.2). Mean approx KL 0.0045 to
  0.0050. Joker swaps 0, as in shop08c, the control recipe.
- **Entropy and critic curves are not in the committed record.** The committed evidence is the gate passes, the
  KL and the S1-S3 readouts above.

## Panel validity: PASS

The panel ran 02:45 to 03:08 SGT (18:45:19Z to 19:08:14Z), 22.8 min for 12 cells x 300 games on 12 workers
(`panel.log`, `panel_status.txt`). `validity.txt`:

- each of the 12 cells has 300 games on deals 100000-100299, each played once;
- masked_taken 0, dead ends 0, truncated 0 in every cell;
- obs v2 evaluated in every cell; trained v2 for `shop10v`, v1 for `shop08c`;
- identities equal to the stage-two expected file `E.json` (sha256 `d9d19616…`).

The record step wrote the rows from the bytes validity hashed (`results.json` sha256 `1ff3d4cb…`, unchanged
afterwards; `record.txt`, `results.sha256`). Rows added to `data/jackdaw_0.2.3/`: `per_seed.csv` 3,600,
`eval_summary.csv` 12, `eval_histogram.csv` 275, and 12 `shop_baseline` folders.

## Readouts R1-R3 (descriptive)

Each contrast is deal-paired: the copies' differences are averaged per deal, then the 95% CI is taken over the 300
deals. h is the CI's half-width. Every contrast prints "descriptive; no decision rule; no base gate". The readout also
prints, for scale only, the line where a shop09-style rule would have fired (D < h - 0.3); that line does not apply to
this pass (round 11 Q4), and no contrast is judged by it.

**AO** is the scripted joker-order rule; arm A is the network's own shop without it.

| Readout | What it compares | D | 95% CI | h | per copy (s1 / s2 / s3) |
|---|---|---|---|---|---|
| R1 | `shop10v+ov2+shopAO` minus `shop04c+ov2+shopAO` (shop09's cells) | -0.066 | -0.373 to +0.242 | 0.307 | +0.333 / -0.460 / -0.070 |
| R2 | `shop10v+ov2+shopAO` minus `shop08c+ov2+shopAO` | -0.183 | -0.523 to +0.157 | 0.340 | -0.157 / -0.243 / -0.150 |
| R3 (R1 on arm A) | `shop10v+ov2` minus `shop04c+ov2` | -0.016 | -0.311 to +0.280 | 0.296 | +0.277 / -0.363 / +0.040 |
| R3 (R2 on arm A) | `shop10v+ov2` minus `shop08c+ov2` | -0.143 | -0.461 to +0.174 | 0.318 | +0.047 / -0.313 / -0.163 |

Mean blinds beaten per game, all played on obs v2:

| Cell | s1 | s2 | s3 | mean |
|---|---|---|---|---|
| `shop10v` AO | 14.300 | 14.093 | 14.483 | 14.292 |
| `shop04c` AO (shop09) | 13.967 | 14.553 | 14.553 | 14.358 |
| `shop08c` AO | 14.457 | 14.337 | 14.633 | 14.476 |
| `shop10v` A | 14.057 | 13.787 | 14.227 | 14.024 |
| `shop04c` A (shop09) | 13.780 | 14.150 | 14.187 | 14.039 |
| `shop08c` A | 14.010 | 14.100 | 14.390 | 14.167 |

Every per-copy CI spans zero. In R1 the copies disagree in sign. In R2 all three are negative, each well inside its
own CI.

**Wins** (24 blinds), of 900 games, from `eval_summary.csv` win_rate x 300:

| | AO | A |
|---|---|---|
| `shop10v` | 9 (1 + 3 + 5) | 7 (1 + 2 + 4) |
| `shop04c` on v2 (shop09) | 9 (2 + 4 + 3) | 5 (2 + 2 + 1) |
| `shop08c` on v2 | 13 (4 + 4 + 5) | 14 (3 + 4 + 7) |

Too few wins to compare.

## What R1-R3 mean and do not mean

- **The stated hypothesis did not show.** The pre-registration expected R1 above zero (the continuation recovers the v2
  drop and adds the usual +1M gain) and R2 near zero. R1's estimate is -0.066 and R2's is -0.183. Neither is
  resolved: both CIs span zero, and they reach up to +0.24 and +0.16.
- **R1 mixes two things:** 1M more training steps, and adaptation to the v2 inputs. It does not separate them.
- **R2 removes the extra-training difference** (both sides had 1M more steps than shop04c), but it still includes
  every v2 change listed in disclosure F6: the gates that withhold some public information, the new discard sample
  (L1), Stone handling, the dropped play counter (L6), the fixed action-table seed (S9), and the different training
  module and runtime.
- **Neither R1 nor R2 estimates reliance on private information alone.**
- **AO contrasts compare deployed systems.** AO is the same fixed rule on both sides, but it acts on different learned
  shops and boards, so an AO contrast is not a contrast of the policies alone. R3 gives the policies without AO.
- **Scope.** The CIs are deal uncertainty, conditional on these three copies, on the reused 300-deal panel. The
  training deals repeat shop08c's names and the lineage's earlier deals (disclosure F5), so this is not fresh-deal
  evidence.

## R4 diagnostics (counts, no CIs)

**No loophole.** In all 12 cells: masked_taken 0, dead ends 0, truncated 0, and no Sort or Swap shop actions. Mean
steps per game are 105 to 112 (`shop10v`) and 106 to 112 (`shop08c`), and the longest game is 216 steps.
No game was truncated; the games ran to their end.

**Where games end** (sums over the three copies, this note's arithmetic; the Ante 5-6 and 18+ sums were checked by Sol eval r1, the rest not). The final-ante histogram with AO,
of 900 games:

| Ante the game ended in | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | won |
|---|---|---|---|---|---|---|---|---|---|
| `shop10v` AO | 18 | 48 | 43 | 109 | 267 | 250 | 121 | 35 | 9 |
| `shop08c` AO | 19 | 40 | 38 | 120 | 254 | 262 | 119 | 35 | 13 |

- More than half the games end in Ante 5 or 6 (517 of 900 for `shop10v`, 516 for `shop08c`).
- **The tail:** games that beat 18 or more blinds (reached Ante 7 or later): `shop10v` 165 of 900 with AO and
  140 without; `shop08c` 167 and 137.
- **Boss Blinds** (an inference from the blinds-beaten histogram, counting a loss at 2, 5, 8, … beaten blinds as a
  loss on a Boss): 581 of 891 `shop10v` AO losses, 597 of 887 for `shop08c`. About two thirds, as in shop09.

**Shop actions with AO** (sums over the copies, 900 games each):

| | BuyCard | Reroll | SellJoker | UseConsumable | OpenBooster | SkipPack | AO swaps |
|---|---|---|---|---|---|---|---|
| `shop10v` | 7,948 | 5,525 | 3,034 | 1,465 | 1,485 | 108 | 954 |
| `shop08c` | 7,820 | 5,582 | 3,376 | 1,085 | 1,713 | 177 | 1,021 |

`shop10v` uses more consumables (s1 553 and s3 684 against 378 and 377; s2 uses fewer, 228 against 330) and opens
fewer packs. The two shops are otherwise close. These are counts, not tested differences.

**Exposure** (diff_core: decisions whose v2 input differs from a shadow v1 outside the discard and play-counter channels): `shop10v` AO diff_core 1,071 / 1,287 / 1,118 of 32,484 to
33,666 decisions per cell, the same scale as shop09. The full counters are in `readout.txt`.

## Process note: testing cut to the minimum

At about 02:20 SGT on 14 Nov the owner judged the testing over-engineered and asked to cut it to the minimum and start
training at once (AGENTS.md "Tests: the minimum, then run", `notes/minimum_tests.md`). What that changed:

- **Run:** the unit tests (211 passing at the final code), the lane smoke with a crash and a recovery, the identity
  smoke on 10 non-panel deals, the launcher dry run, review-diff r1 and three Sol code rounds (AGREE at r3).
- **Stopped part-way:** the clean-clone regression. The module was rebuilt and every Python suite passed except 6
  cases of `test_shop09_versioning`, which compare identities recorded on the official wheel and pass 25 of 25 there.
  The native golden comparison was not completed (AM1 corrects the pre-registration's wording on this). This pass
  changed no native or observation code (native tree `b41afca8`, v2 digest `7d6e2895`).
- **In parallel instead of before:** the Sol freeze review ran while training ran (AGREE with should-fix items,
  applied in AM1 before the panel).
- **Reviewed by the build thread only:** stage two (the finals check), from `training/finals_report.txt` (AM1).

## Commands

`panel.sh` holds the post-training commands as run (AM1). Training:

    bash notes/decisions/rust_port/shop10/build/launch_mac.sh 3a76505 start

Each lane ran `scripts/shop10_mac_lanes.sh shop10v K`, which trains

    $PY scripts/train_ppo_baseline.py --init-from runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_sK/final.zip \
        --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --obs-version v2 \
        --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps START+1000000 --seed K \
        --run-name shop10v_sK

## Files here

| File | What it holds |
|---|---|
| `training/` | lanes log, manifests, stage-two report, finals hashes, `E.json` |
| `finals.txt` | the stage-two printout |
| `panel.sh`, `panel.log`, `panel_status.txt` | the post-training commands, their log and per-step exit codes |
| `validity.txt`, `validity.json` | the validity check |
| `record.txt`, `results.sha256` | the record step and the hash of `results.json` |
| `readout.txt`, `readout/` | R1-R4 and the readout's inputs and command |
| `verify_pins.txt` | the stage-one pin check |

## What happens next

The `shop10v` finals are the base. The next pass is the LH v2 + AO 2x2 on these copies, all four cells on obs v2
(LH is the lookahead hand rule; AO the scripted joker-order rule). Under the owner's standing instruction of 14 Nov,
its questions are decided on the recommended option without a blocking round, and the owner is kept updated.
