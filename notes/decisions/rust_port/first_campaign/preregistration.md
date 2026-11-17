# shop03 on jackdaw 0.2.3 (Rust, native route): pre-registration

Written 10 Nov 2026 by the shop03 freeze-and-launch thread from the draft of the first-campaign thread (git history of
`preregistration_draft.md`). Sources: `plan.md` (approved), `owner_answers.md` (Q1-Q8), amendments A10, A11 and A12
(`../plan_amendments.md`), the shop03 plan of 8 Nov (folded in by owner Q7) and the build (`build_notes.md`). To be frozen by
a fresh GPT-6.1-Sol review (reviews in `notes/decisions/advisor/rust_port/shop03_freeze_sol_r*.md`); at the freeze
this file's sha256 and commit are in `preregistration.sha256` and in the campaign log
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
  (e767d44) has the same tree; builds are not byte-reproducible (a 16-byte difference, probably macOS build metadata, not investigated), so c25bdbf6 was cleared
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
- **Training deals:** the native env's `--seed-in-prefix` scheme: the model's setup seeds env i with the number K + i,
  and each later unseeded reset deals the next `TRAIN<K>x<i>_<counter>` deal of that env. Both arms of seed K use the
  same scheme and the same names; on Rust these deals play differently from shop02's after the first rule
  difference. No panel or pilot seed.
- **Step counter:** continues from 1,001,472; checkpoints at the milestones 1,001,472 + k x 50k; 250k / 500k / 750k
  into the run are 1,251,472 / 1,501,472 / 1,751,472. "1M more steps" is the target `--timesteps 2001472`: PPO
  finishes whole rollouts of 2,560 steps, so an uninterrupted copy ends at 2,002,432 (1,000,960 new steps). The
  results record each copy's actual final counter, including any change from a recovery.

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
- **Launch command:** `bash notes/decisions/rust_port/first_campaign/build/launch_mac.sh <frozen sha>` from
  `~/jru/wt_launch` (crash recovery of lane K: `RECOVER=1 bash .../launch_mac.sh <frozen sha> K`, after the
  amendment row). It is the only supported launch.
- **Preflight, before any trainer starts** (`launch_mac.sh`; any failure starts nothing): HEAD is the frozen commit and
  `git status --porcelain` is empty; the campaign interpreter (`~/jru/native_obs/campaign/venv/bin/python`, absolute)
  loads balatro_native with sha256 c25bdbf6; its run folder is `runs/jackdaw_0.2.3+scoreapi.597d581`; the start
  models and drift states are present; the lane's seeds hold no lock. The lane itself checks only that balatro_native
  imports, so this preflight is the module check.
- **Lane K** is one wrapper under `nohup caffeinate -i`:
  `bash -c 'rc=0; scripts/shop03_mac_lanes.sh shop03 "$K" && scripts/shop03_mac_lanes.sh shop02x "$K" || rc=$?; echo "LANE_EXIT $rc"; exit "$rc"'`,
  with its environment set by `env`: `NATIVE=1`, `PY` = the campaign interpreter, `K`, and `RECOVER` only on a recovery;
  `LANE_TOTAL`, `GATE_EVERY`, `NENVS`, `TORCH_THREADS`, `NATIVE_THREADS`, `ALLOW_RESTART` and `DRY` removed, so
  the lane runs its defaults (2,001,472 steps, gates every 250k, 5 envs, 2 learner and 4 native threads).
- **One output file per launch attempt:** `logs/first_campaign/lane_K_<attempt>.out` (attempt = the launch's UTC time
  stamp), always a new file; earlier attempts' files are kept as evidence. `logs/first_campaign/launch.txt` gets one
  line per lane: `lane K attempt <attempt> pid <pid> out <file>`. The pid is the env/nohup/caffeinate supervisor of
  that attempt: a lifetime marker, not the trainer's process group. One launcher at a time: `launch_mac.sh` holds an
  atomic lock (`logs/first_campaign/launch.lock`) across preflight, attempt allocation and start, and creates each
  attempt file with noclobber before its wrapper starts, so two launches never share a file (Sol freeze r3).
- **After launch** the launch thread reads each shop03 manifest (engine `module_sha256` c25bdbf6, `repo_commit` the
  frozen commit, `native_tree` 12dde6fc, `native_dirty` false, `init_from` the shop02_sK sha256). A mismatch stops
  the lanes at once (TERM to the lane PIDs in the locks), an amendment row, and the advisor and the owner; the
  stopped copies are not results. The runs thread checks the same fields in each shop02x manifest when it starts.
- **End of a lane and the watcher.** The lane log `logs/first_campaign/<RUN>_lanes.log` is shared by the three lanes
  of one RUN; each line names the seed. `LANE_EXIT <status>` in the attempt's output file (the wrapper exits with the
  same status)
  is written whenever the lane script returns: normal end, a fired gate, a broken check, a trainer error, or a TERM to
  the lane PID in its lock, which is the supported way to stop a lane. It is not written if the wrapper itself is
  killed, on SIGKILL, a crash or a reboot. The runs thread's watcher for an attempt of lane K is bound to that
  attempt's output file and pid (from `launch.txt`) and ends on `LANE_EXIT` in that file or on that pid gone without
  it; an earlier attempt's marker never ends it (`build/watch_lane.sh K [ATTEMPT]`, run on the Linux box in the
  background; tested on stubs: a stale marker with a live new attempt, a pid gone without a marker, a lost connection). A heartbeat covers a lost connection. After a recovery launch the
  watcher is re-armed on the new attempt's line. `LANE_EXIT 0` does not
  mean the copies trained: the outcome per copy is read from `RUN_sK.gates/lane_done`, `RUN_gate_*.fired` and
  `RUN_sK_stopped_*`.
- **Measured speed** (`build_notes.md`): 456-459 steps/s per copy with three copies side by side (673 for one copy);
  about 37 min per 1M-step copy, about 1.5-2 h for all six copies with gates and drift readouts.

## Primary verdict (shop02's rule, on Rust)

Per training seed K, shop03_sK own shop minus shop02_sK own shop, **both played on jackdaw 0.2.3's official wheel**
(dict route), greedy rows, paired per panel seed (300 seeds, 100000-100299); copies-mean with 95% CI:
`logs/shop01c_primary.py --arm shop03 --base shop02 --data data/jackdaw_0.2.3/per_seed.csv`.
**HELPS:** all three seeds present and the copies-mean CI above 0. **HURTS:** CI below 0. Otherwise
**NO MEASURED READING**, reported as its interval. Run with the official wheel:
`~/jru/venvs/py-rust023/bin/python logs/shop01c_primary.py --arm shop03 --base shop02 --data data/jackdaw_0.2.3/per_seed.csv`.

- **Stopped copies (both verdicts).** A copy stopped by its own gate has no panel row. The pair of that training seed
  is left out and named (`no <agent> row (stopped or not run); pair left out`), the stopped copy is reported and
  counts against robustness, and the rule is applied to the pairs present: HELPS needs all three pairs, HURTS is the
  CI below 0 over the pairs present, otherwise NO MEASURED READING; no pairs is NO MEASURED READING. A partial or
  mismatched panel (rows present but not the same 300 seeds) is an error, never a verdict (`logs/shop01c_primary.py`,
  tested in `tests/test_rs_first_campaign.py`). The CI is over the paired panel games of these trained copies, not
  over future training copies; the per-copy results stay in the report.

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
(HELPS / HURTS / NO MEASURED READING) and the same stopped-copy rule, with
`~/jru/venvs/py-rust023/bin/python logs/shop01c_primary.py --arm shop03 --base shop02x --data data/jackdaw_0.2.3/per_seed.csv`. **Prediction (low confidence):** 0 to +0.6.

## Secondary readouts (all played, none reused)

1. **+ C:** shop03_sK + C minus ft01_sK@1M + C, both on Rust (hand play under the same scripted shop), played after
   the primary verdict (plan row 8): `~/jru/venvs/py-rust023/bin/python scripts/rust_shop_panel.py --agents shop03_s1
   shop03_s2 shop03_s3 ft01_s1@1M ft01_s2@1M ft01_s3@1M --arms C --out <new folder> --record`, the stopped copies left
   out of `--agents` and disclosed.
2. **vs C** (non-inferiority at -1.0 blinds): shop03_sK own shop minus ft01_sK@1M + C,
   `~/jru/venvs/py-rust023/bin/python logs/shop01_primary.py --run shop03 --data data/jackdaw_0.2.3/per_seed.csv`.
3. **Per-ante pass rates** at Antes 4, 5 and 7, with the survivorship caveat; wins as game seeds won and as wins in
   games, paired by game seed with shop02 on Rust and C on Rust.
4. **Transfer readout (descriptive, not a verdict):** shop02_sK on Rust minus shop02_sK on 42404f6 per panel seed:
   how far the engine change alone moves a fixed network (done in step 5: +0.00, +0.02, -0.01).
5. **Hand-play drift:** `scripts/hand_drift.py` at 250k / 500k / 750k and the final, agreement with shop02_sK's hand
   play (= ft01_sK's) on 779-845 fixed hand decisions per seed (seeds 796301-796320), overall and at bosses. The
   sell-joker and consumable splits are too small (0-6 decisions) to read as rates (build open point 3).
6. **Board dumps** (owner round 3 Q3): blinds in which the agent sells two or more jokers during `selecting_hand` and
   ends with none, from the panel's hand-phase events (`hand_events.csv`), against shop02 on Rust. The events record
   sales and uses; the final joker count (and, for item 7, an Ankh copy's edition) may need a trace of the game state
   in the readout. Items 6 and 7 are review triggers, never a substitute for the verdicts.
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
