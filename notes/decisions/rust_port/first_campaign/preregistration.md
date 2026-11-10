# shop03 on jackdaw 0.2.3 (Rust, native route): pre-registration

Written 10 Nov 2026 by the shop03 freeze-and-launch thread from the draft of the first-campaign thread (git history of
`preregistration_draft.md`). Sources: `plan.md` (approved), `owner_answers.md` (Q1-Q8), amendments A10, A11 and A12
(`../plan_amendments.md`), the shop03 plan of 8 Nov (folded in by owner Q7) and the build (`build_notes.md`). Frozen by
a fresh GPT-6.1-Sol review; this file's sha256 and commit are in `preregistration.sha256` and in the campaign log
(`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`). Every later change is a dated amendment row, written before it
takes effect.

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
| trainer flags (as the lane composes them) | `--init-from runs/shop02_sK/final.zip --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4 --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps 2001472 --seed K --run-name shop03_sK` | the same with `--freeze-trunk` and `--run-name shop02x_sK` |
| training seeds | 1, 2, 3 | 1, 2, 3 |
| run folders | `runs/jackdaw_0.2.3+scoreapi.597d581/shop03_sK` | `runs/jackdaw_0.2.3+scoreapi.597d581/shop02x_sK` |

- **Engine: the native route** (owner Q10 = native, amendment A12). The trainer steps the game through the campaign
  module: balatro_native `_native.abi3.so` sha256 `c25bdbf64279fcc49a1dde7e916b897f9662ad02d405bc7a24252e8e2e4dddf7`,
  venv `~/jru/native_obs/campaign/venv` on the MacBook (jackdaw 0.2.3+scoreapi.597d581: jackdaw source cb107f4 =
  v0.2.3 + score API 597d581). One process per copy, 5 envs (a rollout is 5 x 512 = 2,560 steps), 4 native stepping
  threads, 2 learner threads.
- **Module provenance** (Sol's native review: a checkout's tree alone does not prove the binary). c25bdbf6 was built
  from a bundle clone of 7b436e5 (native/ tree 12dde6fc, jackdaw `_core` 1daf7510…). The accepted build 85ddeed4
  (e767d44) has the same tree; builds are not byte-reproducible (16 bytes of macOS metadata), so c25bdbf6 was cleared
  by a spot check against the accepted recordings: 0 games differ on G3 run07 (23,347 steps), G3 run10 (23,149),
  G8 run10 worker 0 (2,207) and G8 shop03 worker 0 (6,053) (`../native_obs/build.md` "Campaign module", c66685b).
- **No rebuild, no upgrade.** The campaign venv is not rebuilt or upgraded during the campaign; jackdaw 0.2.4
  (upstream #47, #48) is not used and does not affect c25bdbf6 (A11). A rebuilt module would have a new digest and
  need its own spot check and an amendment row.
- **Native env contract** (owner Q11 = A, A11): bit-equal to the dict route wherever the Python route returns an
  observation. The dict route's face-down checks (`_check_rolls`, `_kept_in_round`) are not ported; they fired 0 times
  in about 300,000 recorded steps and 3,995 injected edge states. Evidence that the route choice changes speed, not
  the experiment: 0 observation differences on 35,195 shop03 env steps (native-obs build); the native training smoke
  reproduced the dict route's first 12 logged updates exactly; the health readings of the dict and native lane smokes
  agree to every digit (`build_notes.md`).
- **Every training manifest** records the loaded module's sha256 (must be c25bdbf6), `repo_commit` (the frozen
  commit), `native_tree` 12dde6fc and `native_dirty` false. A manifest that differs stops the launch.
- **Training deals:** `TRAIN<K>x<i>` from game 0, the same names shop02_sK trained on; on Rust they play differently
  after the first rule difference. Both arms see the same deal names. No panel or pilot seed.
- **Step counter:** continues from 1,001,472; checkpoints at the milestones 1,001,472 + k x 50k; 250k / 500k / 750k
  into the run are 1,251,472 / 1,501,472 / 1,751,472.

Disclosure: the official 0.2.3 wheel's dict route (`--subproc`, 5 worker processes per copy) was measured as the
alternative engine (58-63 steps/s per copy at 2 x 5 envs, about 14 h for six copies) and was not chosen; it remains
the evaluation engine.

## Machine, lanes and launch

- **MacBook, whole machine.** Owner Q6 answered A ("training gets what the port threads leave"). On 10 Nov at
  12:50 SGT the Mac runs no port job, trainer or panel (only three idle web servers unrelated to the project), and the
  port is parked (`../port_backlog.md`). So three lanes fit within Q6 A; no port job starts on the Mac while the
  campaign trains.
- **Three lanes, K = 1, 2, 3.** Lane K trains shop03_sK and then shop02x_sK. Each shop02x copy follows its own lane's
  shop03 copy; the controls do not wait for all three treatments.
- **Launch checkout:** a git clone made from a bundle at the frozen commit (`~/jru/wt_launch`, coordinator decision (a);
  an rsync mirror would record `repo_commit` and `native_tree` as null). `runs/shop02_s{1,2,3}` and
  `runs/jackdaw_0.2.3/drift_states` (hand-play drift states, recorded once on the official wheel and read on either
  route) are copied in from `~/jru/wt_first`.
- **Lane command** (from `~/jru/wt_launch`, `PY=~/jru/native_obs/campaign/venv/bin/python`):

  ```
  nohup caffeinate -i bash -c 'NATIVE=1 PY=$PY scripts/shop03_mac_lanes.sh shop03 K && NATIVE=1 PY=$PY scripts/shop03_mac_lanes.sh shop02x K; echo "LANE_EXIT $?"' > logs/first_campaign/lane_K.out 2>&1 &
  ```

  The lane log `logs/first_campaign/<RUN>_lanes.log` is shared by the three lanes of one RUN; each line names the seed.
  `LANE_EXIT` in `lane_K.out` marks the end of lane K, whatever the reason.
- **Measured speed** (`build_notes.md`): 456-459 steps/s per copy with three copies side by side (673 for one copy);
  about 37 min per 1M-step copy, about 1.5-2 h for all six copies with gates and drift readouts.

## Primary verdict (shop02's rule, on Rust)

Per training seed K, shop03_sK own shop minus shop02_sK own shop, **both played on jackdaw 0.2.3's official wheel**
(dict route), greedy rows, paired per panel seed (300 seeds, 100000-100299); copies-mean with 95% CI:
`logs/shop01c_primary.py --arm shop03 --base shop02 --data data/jackdaw_0.2.3/per_seed.csv`.
**HELPS:** all three seeds present and the copies-mean CI above 0. **HURTS:** CI below 0. Otherwise
**NO MEASURED READING**, reported as its interval.

- **Evaluation route.** Every panel game is played on the official wheel (`~/jru/venvs/py-rust023` on the Mac;
  `reevaluate.data_dir()` gives `data/jackdaw_0.2.3/` there, checked 10 Nov) and recorded in `data/jackdaw_0.2.3/`.
  `reevaluate.ROWS` names shop03_sK and shop02x_sK (finals, @250k, @500k, @750k) under the native run folder
  `runs/jackdaw_0.2.3+scoreapi.597d581/` (`SHOP03_RUNS`, tested in `tests/test_rs_first_campaign.py`).
- The base rows are shop02_s1-s3 replayed on the Rust panel (plan step 5, b4349b6), recorded before any shop03 panel
  game: 13.08, 13.08 and 13.59 blinds per game.
- Detectability: shop02 against shop01b had a per-seed sd of 4.6-4.9, a copies-mean half-width of about 0.39; a gain
  under about 0.35 will most likely read NO MEASURED READING.
- **Prediction (low confidence):** +0.3 to +1.0 blinds. On Rust it mixes three effects: hand play adapting to the
  shop's boards, the head and critic training 1M more steps, and the network adjusting to Rust's rules.

## Pre-registered control readout (owner round 4 Q1, answered by Q3)

shop03_sK minus shop02x_sK, paired per panel seed, copies-mean CI: what unfreezing hand play adds beyond 1M more steps
of shop and critic training on the same engine (both arms absorb the adjustment to Rust's rules). Same rule words
(HELPS / HURTS / NO MEASURED READING), with `logs/shop01c_primary.py --arm shop03 --base shop02x --data
data/jackdaw_0.2.3/per_seed.csv`. **Prediction (low confidence):** 0 to +0.6.

## Secondary readouts (all played, none reused)

1. **+ C:** shop03_sK + C minus ft01_sK@1M + C, both on Rust (`scripts/rust_shop_panel.py --arms C`; hand play under
   the same scripted shop). Played after the primary verdict (plan row 8).
2. **vs C** (non-inferiority at -1.0 blinds): shop03_sK own shop minus ft01_sK@1M + C, `logs/shop01_primary.py`
   with `--data data/jackdaw_0.2.3/per_seed.csv`.
3. **Per-ante pass rates** at Antes 4, 5 and 7, with the survivorship caveat; wins as game seeds won and as wins in
   games, paired by game seed with shop02 on Rust and C on Rust.
4. **Transfer readout (descriptive, not a verdict):** shop02_sK on Rust minus shop02_sK on 42404f6 per panel seed:
   how far the engine change alone moves a fixed network (done in step 5: +0.00, +0.02, -0.01).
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
- **Inverse trunk gate** (shop03, at each checkpoint and the final): fires if no hand-play tensor differs from
  shop02_sK's (a silent freeze).
- **Trunk gate** (shop02x, at each checkpoint and the final): fires if any hand-play tensor differs from shop02_sK's.
- **A fired rule stops that seed:** the lane writes `<RUN>_gate_<name>.fired`, renames the folder
  `<RUN>_sK_stopped_<step>` and exits; then diagnosis, an advisor round and the owner. The seed is reported and counts
  against robustness; it is never replaced quietly.
- **What a fired gate does to the rest of the lane** (behaviour of the reviewed script, stated here so that no one
  reads it as a quiet change):
  - the lane exits 0 after a fired gate, so lane K's control shop02x_sK still starts after a fired shop03_sK gate.
    This is accepted: the control does not depend on the treatment copy, and its own gates still run;
  - the `.fired` file is per RUN, not per seed: while `shop03_gate_<name>.fired` exists without a `.waived` file, a
    new start or `RECOVER=1` of any shop03 seed refuses to run. Unblocking the other seeds takes an amendment row and
    the `.waived` file; the fired seed itself stays stopped unless `ALLOW_RESTART=1` with its own amendment.
- **Crash recovery** (campaign protocol step 5): after a log row, rerun that lane's command with `RECOVER=1`; it
  resumes the last milestone checkpoint into the same run, keeps the first launch in the manifest, and runs every gate
  not yet passed. Proven on both routes and on c25bdbf6 from a bundle clone (`build_notes.md`).

Smoke readings on Rust (not results): approx_kl 0.0044-0.0060, clip fraction 0.028-0.046 over the first 51k steps;
explained variance 0.86.

## Not in this experiment

A KL or BC anchor; an interest-cap feature; sell-rule rows (owner round 4 Q6: dropped); a pre-registered 2M
extension (Q7: a continuation is its own pre-registration); any scripted Spectral or Soul/Black Hole rule (Q3, Q4);
masking hand-phase selling; training on the official wheel's dict route; any jackdaw upgrade or module rebuild.

## Disclosures

- Panel seeds 100000-100299 were first played on Rust in plan step 5 (shop02_s1-s3, plain rows and arm A).
- The build's smoke runs trained on training deals `TRAIN1x*` / `TRAIN2x*` / `TRAIN3x*` (shop03's own deal names)
  for 15-151k steps; those models were never evaluated and are not used.
- Game seeds 796001-796999 were used by probes, tests and the drift states; never the panel.
- The native route was chosen after both routes were measured (A12); the choice was made on speed and engine record,
  before any shop03 copy trained.
