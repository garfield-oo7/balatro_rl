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

- **Engine (OPEN, owner Q10): one of two variants, fixed at the freeze.** Both train the same recipe (5 envs, so a
  rollout is 5 x 512 = 2,560 steps; 2 learner threads; the flags above); the routes are bit-equal on observations
  (native-obs build: 0 differences on 35,195 shop03 env steps) and the native training smoke reproduced the dict
  route's first 12 logged updates exactly. So the choice changes speed and the engine record, not the experiment.

  | | Variant A: official release, dict route | Variant B: native route |
  |---|---|---|
  | engine | jackdaw 0.2.3 official wheel (`requirements-rust.txt`, Mac sha256 `cded1ff5…`) | the campaign module: balatro_native `_native.abi3.so` sha256 `c25bdbf64279fcc49a1dde7e916b897f9662ad02d405bc7a24252e8e2e4dddf7`, venv `~/jru/native_obs/campaign/venv` (jackdaw 0.2.3+scoreapi.597d581, jackdaw source cb107f4 = v0.2.3 + score API 597d581) |
  | env | `--subproc`: 5 worker processes per copy | `--native --native-threads 4`: one process per copy |
  | launcher | `scripts/shop03_mac_lanes.sh RUN K...` | `NATIVE=1 scripts/shop03_mac_lanes.sh RUN K...` (477bb87) |
  | run folders | `runs/jackdaw_0.2.3/RUN_sK` | `runs/jackdaw_0.2.3+scoreapi.597d581/RUN_sK` |
  | lanes | two lanes (owner answer Q6 A): lane A shop03 s1 then s3, lane B shop03 s2 then shop02x s1; then shop02x s2 and s3 | three lanes: `shop03 K` then `shop02x K`, K = 1, 2, 3 |
  | speed (Mac, measured) | 58-63 steps/s per copy at 2 x 5 envs | 673 for one copy; 456-459 per copy at 3 x 5 envs |
  | time, all six copies | about 14 h | about 1.5-2 h with gates and drift readouts |
  | condition | none | Sol's native build review AGREE before the freeze; the native lane smoke passed (build_notes, 10 Nov: two health gates, a mid-training recovery) |

  **Variant B module and its source (Sol's native review: the checkout's tree alone does not prove the binary).**
  c25bdbf6 = built from a bundle clone of 7b436e5, native/ tree 12dde6fc, jackdaw `_core` 1daf7510…, source cb107f4.
  The acceptance build 85ddeed4 = e767d44, the same tree; the build is not byte-reproducible (16 bytes of macOS
  metadata), so c25bdbf6 was cleared by a spot check against the accepted recordings: 0 games differ on G3 run07
  (23,347 steps), G3 run10 (23,149), G8 run10 w0 (2,207) and G8 shop03 w0 (6,053) (`native_obs/build.md` "Campaign
  module", c66685b). The venv is not rebuilt during the campaign; a rebuild gives a new digest and needs its own spot
  check. Every training manifest records the loaded module's sha256, which must be c25bdbf6.

  **Variant B lane smoke on the campaign module (10 Nov, passed):** a bundle clone at 7f178a6, `NATIVE=1`, that venv;
  gates every 50k to 1,151,472, TERM during training, then RECOVER=1. Every gate passed, `lane_done` written; the
  manifest names repo_commit 7f178a6, native_tree 12dde6fc, module c25bdbf6, native_dirty false; 799 steps/s
  (build_notes).

  **Native env contract:** bit-equal wherever the Python route returns an observation. The dict route's face-down
  checks (`_check_rolls`, `_kept_in_round`) are not ported (owner Q11 = A, amendment A11). jackdaw 0.2.4 (upstream
  #47, #48) does not affect the pinned module c25bdbf6; nothing is upgraded during the campaign.

  **Variant B launch rule (coordinator, 10 Nov, decision (a)):** the `--native` lanes launch from a git checkout on
  the Mac at the frozen commit, never from an rsync mirror (a non-git copy records `repo_commit` and `native_tree` as
  null). Made from a bundle, since the branch is not pushed: `git bundle create /tmp/jru.bundle jackdaw-rust-upgrade`
  on Linux, scp to the Mac, `git clone -b jackdaw-rust-upgrade jru.bundle ~/jru/wt_launch`, check out the frozen sha.
  Before launch, a manifest written there must name `repo_commit` and `native_tree` (not null).

  **Evaluation is the same in both variants:** every panel game is played on the official wheel's dict route and
  recorded in `data/jackdaw_0.2.3/`, where the step-5 base rows are (b4349b6). Variant B therefore needs one change
  before the panels: `reevaluate.ROWS` points shop03_sK and shop02x_sK at `runs/jackdaw_0.2.3+scoreapi.597d581/`
  (a registry edit, reviewed with the freeze). Every training manifest records the engine (`engine_provenance`, or
  `native_provenance` with the module hash on variant B).
- **Training deals:** `TRAIN<K>x<i>` from game 0, the same names shop02_sK trained on; on Rust they play differently
  after the first rule difference. Both arms see the same deal names. No panel or pilot seed.
- **Step counter:** continues from 1,001,472; checkpoints at the milestones 1,001,472 + k x 50k whatever the env
  count; 250k / 500k / 750k into the run are 1,251,472 / 1,501,472 / 1,751,472.
- **Machine:** the MacBook in both variants; lanes, folders and timing per the engine table above.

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
2. ~~Lane sizing~~ done for both variants (engine table); the `NATIVE=1` opt-in is in the lane (477bb87). Variant B
   still needs the registry edit (module, source and smoke filled in, 10 Nov).
3. ~~The step-5 baseline rows~~ done: recorded and committed in b4349b6.
4. ~~Sol code review of the build AGREE~~ done: round 3 AGREE on 0ea69e1 (`sol_code_review_r3.md`).
5. Predictions checked by the freeze reviewer.
