# shop03 on jackdaw 0.2.3 (Rust): pre-registration, DRAFT (not frozen)

Draft of 10 Nov 2026 by the first-campaign thread, from `plan.md` (approved), `owner_answers.md` (Q1-Q8 as
recommended), the shop03 plan of 8 Nov (`shop03_plan.md` in the main checkout, folded in by owner Q7) and the build
(`build_notes.md`). Items marked **OPEN** must be settled before the freeze. The freeze is a fresh GPT-6.1-Sol review
(at most 3 rounds); the frozen text's sha256 and commit go in the decision log.

## Question

On the Rust engine, does training hand play (trunk unfrozen) from shop02's three finals, with their shop head and
critic, for 1M more steps with the agent's own shop in the loop, raise own-shop blinds over shop02 itself on the
same engine? And how much of any gain comes from unfreezing hand play rather than from 1M more steps of shop and
critic training on the new rules (the control)?

## Recipe (one change from the control: the trunk trains)

| | shop03_sK (treatment) | shop02x_sK (control) |
|---|---|---|
| start | `runs/shop02_sK/final.zip` (sha256 s1 `7797fe76…`, s2 `07438f9a…`, s3 `4edbfa5e…`), 1,001,472 steps | same |
| what trains | everything (trunk, shop head, critic) | shop head and critic; trunk frozen (`--freeze-trunk`) |
| flags | `--init-from <start> --shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --resume-lr 1e-4 --resume-ent-coef 0.01 --timesteps 2001472 --seed K` | the same plus `--freeze-trunk` |
| training seeds | 1, 2, 3 | 1, 2, 3 |
| launcher | `scripts/shop03_mac_lanes.sh shop03 K...` | `scripts/shop03_mac_lanes.sh shop02x K...` |

- **Engine (OPEN, owner Q10):** the official jackdaw 0.2.3 wheel (`requirements-rust.txt`, sha256 `cded1ff5…` on the
  Mac) on the dict route; or the native route (balatro_native `<commit>` on jackdaw v0.2.3 + score API 597d581) if
  owner Q10 is yes and the native training smoke and its Sol review pass before the freeze. The two routes are
  bit-equal on observations (native-obs build: 0 differences on 35,195 shop03 env steps), so the choice changes speed,
  not the experiment. Every training manifest records the engine (`engine_provenance`).
- **Training deals:** `TRAIN<K>x<i>` from game 0, the same names shop02_sK trained on; on Rust they play differently
  after the first rule difference. Both arms see the same deal names. No panel or pilot seed.
- **Step counter:** continues from 1,001,472; checkpoints at the milestones 1,001,472 + k x 50k whatever the env
  count; 250k / 500k / 750k into the run are 1,251,472 / 1,501,472 / 1,751,472.
- **Machine and workers (OPEN, from the step-4 measurement):** the MacBook. Two lanes of 5 env workers and 2 learner
  threads (owner answer Q6 A): 58-63 steps/s per copy on the official wheel. Order: lane A shop03 s1 then s3, lane B
  shop03 s2 then shop02x s1; then shop02x s2 and s3. About 4.5 h per copy, so about 14 h for all six on the official
  wheel.

## Primary verdict (shop02's rule, on Rust)

Per training seed K, shop03_sK own shop minus shop02_sK own shop, **both played on jackdaw 0.2.3**, greedy rows,
paired per panel seed (300 seeds, 100000-100299); copies-mean with 95% CI:
`logs/shop01c_primary.py --arm shop03 --base shop02 --data data/jackdaw_0.2.3/per_seed.csv`.
**HELPS:** all three seeds present and the copies-mean CI above 0. **HURTS:** CI below 0. Otherwise
**NO MEASURED READING**, reported as its interval.

- The base rows are shop02_s1-s3 replayed on the Rust panel (plan step 5), recorded before any shop03 panel game.
- Detectability: shop02 against shop01b had a per-seed sd of 4.6-4.9, a copies-mean half-width of about 0.39; a gain
  under about 0.35 will most likely read NO MEASURED READING.
- **Prediction (low confidence):** +0.3 to +1.0 blinds. On Rust it mixes three effects: hand play adapting to the
  shop's boards, the head and critic training 1M more steps, and the network adjusting to Rust's rules.

## Pre-registered control readout (owner round 4 Q1, answered by Q3)

shop03_sK minus shop02x_sK, paired per panel seed, copies-mean CI: what unfreezing hand play adds beyond 1M more steps
of shop and critic training on the same engine (both arms absorb the adjustment to Rust's rules). Same rule words
(HELPS / HURTS / NO MEASURED READING). **Prediction (low confidence):** 0 to +0.6.

## Secondary readouts (all played, none reused)

1. **+ C:** shop03_sK + C minus ft01_sK@1M + C, both on Rust (`scripts/rust_shop_panel.py --arms C`; hand play under
   the same scripted shop).
2. **vs C** (non-inferiority at -1.0 blinds): shop03_sK own shop minus ft01_sK@1M + C, `logs/shop01_primary.py`
   with `--data data/jackdaw_0.2.3/per_seed.csv`.
3. **Per-ante pass rates** at Antes 4, 5 and 7, with the survivorship caveat; wins as game seeds won and as wins in
   games, paired by game seed with shop02 on Rust and C on Rust.
4. **Transfer readout (descriptive, not a verdict):** shop02_sK on Rust minus shop02_sK on 42404f6 per panel seed:
   how far the engine change alone moves a fixed network. The games differ, so it measures the engine, not the agent.
5. **Hand-play drift:** `scripts/hand_drift.py` at 250k / 500k / 750k and the final, agreement with shop02_sK's hand
   play (= ft01_sK's) on 779-845 fixed hand decisions per seed (seeds 796301-796320), overall and at bosses. The
   sell-joker and consumable splits are too small (0-6 decisions) to read as rates (build open point 3).
6. **Board dumps** (owner round 3 Q3): blinds in which the agent sells two or more jokers during `selecting_hand` and
   ends with none, from the panel's hand-phase events (`hand_events.csv`), against shop02 on Rust.
7. **Spectral guard** (owner round 4 Q5): hand-phase and pack events; review triggers, not stop rules: Ectoplasm used
   twice or more in a game (M1 is fixed on Rust, G27, so this checks the fix), an Ankh copy that keeps Negative (M3,
   not checked on Rust), any Ankh used at full joker slots (M2).
8. **Monitoring only:** shop-head decisions per game, explained variance, own-shop events per game.

## Stop rules (per seed, at the checkpoints 1,251,472 / 1,501,472 / 1,751,472; run by the lane)

- **S1-S3** as shop02, read from the run's own reference window (start + 20k-50k): training blinds 1.5 below the
  reference; agent steps per episode above 1.5x; truncations above 1% of episodes since the previous check.
- **Update health** (shop03 only, first 500k): mean approx_kl of the last 12 updates finished by the checkpoint above
  0.02, or mean clip fraction above 0.15 (read from the checkpoint's sidecar, which the trainer fills from
  SB3's logger and carries across a crash recovery; fewer than 12 recorded updates is a broken check, never a pass).
- **Inverse trunk gate** (shop03): fires if no hand-play tensor differs from shop02_sK's (a silent freeze).
- **Trunk gate** (shop02x): fires if any hand-play tensor differs from shop02_sK's.
- A fired rule stops the seed (`*_stopped_<step>`), then diagnosis, an advisor round and the owner. Crash recovery
  resumes the last milestone under the watcher (`RECOVER=1`, after a log row).

Smoke readings on Rust (not results): approx_kl 0.0044-0.0060, clip fraction 0.028-0.046 over the first 51k steps;
explained variance 0.86.

## Not in this experiment

A KL or BC anchor; an interest-cap feature; sell-rule rows (owner round 4 Q6: dropped); a pre-registered 2M
extension (Q7: a continuation is its own pre-registration); any scripted Spectral or Soul/Black Hole rule (Q3, Q4);
masking hand-phase selling.

## Disclosures

- Panel seeds 100000-100299 are first played on Rust in plan step 5 (shop02_s1-s3, plain rows and arm A).
- The build's smoke runs trained on training deals `TRAIN1x*` / `TRAIN2x*` / `TRAIN3x*` (shop03's own deal names)
  for 15-51k steps; those models were never evaluated and are not used.
- Game seeds 796001-796999 were used by probes, tests and the drift states; never the panel.

## OPEN before the freeze

1. Engine route (Q10).
2. Lane sizing and order, from the speed readings: dict route (official wheel) 58-63 steps/s per copy at 2 x 5
   envs; native route 673 at 1 x 5 and 456-459 per copy at 3 x 5 (build_notes, 5123f3b). If Q10 is yes, the lane
   needs an edit gated on Q10: `--native` in TRAIN (it ignores `--subproc`), and NENVS / TORCH_THREADS / native threads
   re-sized for one process per copy.
3. ~~The step-5 baseline rows~~ done: recorded and committed in b4349b6.
4. ~~Sol code review of the build AGREE~~ done: round 3 AGREE on 0ea69e1 (`sol_code_review_r3.md`).
5. Predictions checked by the freeze reviewer.
