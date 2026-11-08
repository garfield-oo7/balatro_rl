# shop03 plan (8 Nov 2026, for the owner's approval; nothing built yet)

Planned by the advisor tool (Claude Fable) from `notes/decisions/shop03_facts.md`; each claim it relied on was checked
against the code and logs (campaign log, 8 Nov). After the owner's answers (round 4, `owner_questions.md`), a FRESH Opus 5.5
sub-agent (owner rule 9 Nov: no Fable sub-agents) reviews and freezes the pre-registration; then build, test, launch.

## Question
Does training hand play (trunk unfrozen) from shop02's finals, with shop02's shop head and critic, lr 1e-4, its own
shop in the loop, 1M steps per training seed, raise own-shop blinds over shop02?

## Recipe (one change from shop02's finals)
`train_ppo_baseline.py --resume runs/shop02_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix
--subproc --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 4 --timesteps 2001472 --seed K
--run-name shop03_sK`: shop02's flags without `--freeze-trunk`. 5 envs plus the learner is the 6-worker budget.
- `--timesteps 2001472`: the zips sit at 1,001,472 and the counter does not reset, so this trains 1M more steps with
  no trainer change. Checkpoints fall at 1,051,472 + 50k multiples; the checks take a start offset (below).
- **Training deals:** shop03 replays shop02's training deals (`TRAIN<K>x<i>` from game 0), as shop02's planned
  extension would have. No trainer change; the control arm (Q1) replays the same deals, so the two arms see matched
  games. No panel seed is involved.

## Primary verdict (shop02's rule)
Per training seed K, shop03_sK own shop minus shop02_sK own shop, greedy rows, paired per panel seed; copies-mean
with 95% CI (`logs/shop01c_primary.py --arm shop03 --base shop02`). HELPS: all three seeds present and the CI above 0.
HURTS: CI below 0. Otherwise NO MEASURED READING. Detectability: copies-mean half-width about 0.3-0.4, so a gain under
about 0.35 will most likely read NO MEASURED READING and is reported as its interval.
**Prediction (low confidence):** +0.3 to +1.0. Two mechanisms, read separately: hand play adapting to the boards and
money the learned shop brings (ft01's hand-play PPO bought +0.46 under shop C, all by 500k); and 1M more steps on the
shop head (shop02_s1 was still rising at 1M).

## Attribution control (owner round 4 Q1; not in round 3's option A)
shop03 minus shop02 mixes two changes: the trunk trains, and the head and critic train 1M more. The control,
`shop02x_sK`, resumes shop02_sK for 1M more steps **with `--freeze-trunk`** (shop02's lane and checks unchanged;
its trunk gate stays valid), launched after shop03's three seeds, about 2.6 h per seed. Pre-registered readout:
shop03_sK minus shop02x_sK, paired, copies-mean CI: what unfreezing hand play adds beyond longer shop training.

## Secondary readouts (all played, none reused)
1. **+ C:** shop03_sK + C minus ft01_sK@1M + C (hand play under the same scripted shop):
   `scripted_shop.py --run shop03 --models shop03_sK --arms A C --record`, row `shop03_sK+shopC`.
2. **vs C** (campaign non-inferiority rule at -1.0): `logs/shop01_primary.py --run shop03`.
3. **Per-ante pass rates** (Ante 4, 5, 7) with the survivorship caveat; wins as game seeds won and wins in games,
   paired by game seed with shop02 and C.
4. **Board dumps** (owner round 3 Q3): `board_sell.py` greedy and sampled, own shop, game seeds 300000-300299, and the
   masked-selling counterfactual on shop03's finals, against shop02's rows (greedy dumps 3 / 7 / 5).
5. **Hand-play drift:** a fixed set of hand-phase observations and masks recorded from shop02_sK greedy own-shop games
   on game seeds 300000+; each checkpoint's argmax agreement with ft01 (= shop02's trunk), overall, at boss blinds,
   and on states where ft01 chose SellJoker or UseConsumable. Monitoring at 250k / 500k / 750k / 1M.
6. **Shop-head drift** (`logs/shop02/drift_readout.py`), own-shop decisions per game (`logs/shop02/readouts.py`),
   explained variance, monitoring only.
7. **Spectral guard** (round 4 Q5): panel events also record SellJoker and UseConsumable in `selecting_hand` (rows
   unchanged; a 20-seed arm A identity replay proves it). Review triggers, not stop rules: Ectoplasm used twice or
   more in a game (M1), an Ankh copy that keeps Negative (M3), any Ankh at full slots (M2).

## Stop rules (per seed, at the first checkpoint at or past 250k / 500k / 750k into shop03)
- S1-S3 as shop02 (blinds 1.5 below the reference; steps per game above 1.5x; truncations above 1%), with the
  reference window and checkpoints relative to the run's first record (`shop02_checks.py` gains a start offset;
  today's absolute window would make the check exit as broken).
- **Update health** (ft01's rule, now that the trunk moves): approx_kl above 0.02 or clip fraction above 0.15, mean
  of the last 12 rollouts, first 500k. Smoke: 0.003-0.010 and 0.014-0.044.
- **Inverse trunk gate:** fires if the trunk tensors are still equal to shop02_sK's at 250k (a silent freeze).
- A fired rule stops the seed (`runs/shop03_sK_stopped_<step>`), then diagnosis, an advisor round and the owner.

## Not in shop03
A KL/BC anchor; an interest-cap feature (round 3 Q4); sell-rule rows shop03c / shop03c3 (shop02's were +0.05 and
-0.01: round 4 Q6); a pre-registered 2M extension (a continuation is its own pre-registration: Q7); any scripted
Spectral rule (Q3, Q4); masking hand-phase selling (the counterfactual puts the average cost at about 0.02 blinds per
game; the readout tracks it).

## Build (after approval)
Registry rows (`reevaluate.py` ROWS, `scripted_shop.py` RECIPE_FLAGS) for shop03 and shop02x; `shop02_checks.py`
start offset, update-health and inverse-trunk checks, test-first; `scripts/shop03_lanes.sh` from shop02's lane
(per seed: train with the watcher, panels plain + arms A and C, then primary and readouts; then the control arm);
the hand-play drift recorder and readout; the events change with its identity replay. Tests, then a 5-minute
steps/s measurement on a quiet box (the smoke's 47-70 steps/s was taken under load 9-10). Then the fresh Opus 5.5 freeze.

## Cost
Training 1M per seed at the planning figure 80-100 steps/s: 2.8-3.5 h, three seeds 8.5-10.5 h; panels about 20 min per
seed. The control arm adds about 8 h (2.6 h per seed). Total about 17-19 h with the control, 9-11 h without.
