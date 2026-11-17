# First Rust campaign: build notes (plan steps 3, 4 and 8)

Built by the first-campaign thread (Opus 5.5) from 02:20 SGT on 10 Nov 2026, after the owner's "Ok then you may proceed
and start building things out over here". Brief: `brief_build_steps34.md` (66d56b2). Linux: core 5 only. Game seeds:
796001-796999 only. Nothing under `data/`, no panel, no `reevaluate.py` or `scripted_shop.py --record` run.

## Step 3: items and status

| Item | Status | Commit | Evidence |
|---|---|---|---|
| (a) both `make_env`s on `rust_shop_view.ShopActionsWrapper` (cap passed through) | **done** | 9a990be | `tests/test_rs_first_campaign.py` (reaches a shop, rows non-zero; training factory) |
| (b) provenance without `vcs_info`: `jackdaw_commit()` gives "0.2.3" on the wheel, `data_dir()` gives `data/jackdaw_0.2.3/`, `VERSIONS` gains "0.2.3"; `engine_provenance()` (version, label, wheel file, sha256, official yes/no against `OFFICIAL_WHEELS`) in every training manifest | **done** | 9a990be | tests: manifest runs on the wheel; an unknown hash reads official False |
| (c) `--init-from ZIP`: a warm start into a NEW run folder (refuses an existing one); `--resume` keeps its guard (folder must exist); the step counter continues from the zip; the zip's sha256 in the manifest | **done** | 9a990be | tests: exclusive flags, folder rules, counter and weights kept |
| (d) `obs["joker"]` cols 10-11 for Swashbuckler, Stencil, Throwback | **no change needed** | 42ea6ab | The game state holds Lua's per-frame values (seed 796211 after a skip: Swashbuckler mult 8, Stencil x_mult 2, Throwback x_mult 1.5), but the base observation already shows the config values 1 / 1 / 1, 42404f6's. 118 rows over seeds 796211-796215, 0 differ (`build/probe_d2.log`, `probe_d3.log`). Stage 1/2 gates did not flag it because the base encoder never read the per-frame fields; only the shop rows did, and `PER_FRAME_FIELDS` restores those |
| (e) score API case 780004 step 44 (same obs, different mask) | **classified: the admitted Aura expansion; no change** | dbe0278 | A Spectral pack with `c_aura` and `c_medium`, 8 editionless hand cards: 42404f6 has 1 untargeted Aura pick, 0.2.3 8 targeted ones (`compat_env` edit (c), allowed difference 2). Slots after it move down by 7 (Medium's picks at 14-21 instead of 7-14). Observations equal (`build/diff_e.log`, `e_f6.json`, `e_rs.json`) |
| shop03 checks in `shop02_checks.py`: `stop RUN STEP START` (reference window START + 20k-50k; start 0 on a warm start exits as broken, never passes), `health RUN STEP START` (ft01's rule: approx_kl > 0.02 or clip > 0.15, mean of the last 12 rollouts, first 500k), `untrunk A B` (fires if no hand-play tensor moved), `first RUN` | **done** | a49c7bf | `tests/test_shop03_checks.py` (6) |
| Registry rows: `shop03_sK`, `shop02x_sK` and their @250k/@500k/@750k checkpoints (`ppo_1251472_steps.zip`, ...) under `runs/jackdaw_0.2.3/`; the shop02_sK rows are the baseline on 0.2.3 | **done** | 3b103c2 | test in `test_rs_first_campaign.py` |
| `scripts/shop03_mac_lanes.sh RUN K [K ...]`: one lane per process group, seeds one after another, `--init-from runs/shop02_sK/final.zip --timesteps 2001472`, watcher at START + 250k / 500k / 750k and final (shop03: untrunk, health, stop; shop02x: trunk gate, stop), drift readout as monitoring; fired check -> `.fired` file, `_stopped_<step>` folder; per-seed `mkdir` lock; `NENVS`, `TORCH_THREADS` settable; `nohup caffeinate -i` launch | **done, dry run only** | 9bed3d6 | `DRY=1` prints the shop03 and shop02x commands; first real run is step 4 on the Mac |
| `scripts/hand_drift.py`: `record` keeps every `selecting_hand` decision of shop02_sK greedy own-shop games (seeds 796301+, prefix DRIFT) in `runs/jackdaw_0.2.3/drift_states/sK.npz`; the readout gives agreement with shop02_sK (= ft01_sK's hand play) overall, at bosses, where shop02 sold a joker or used a consumable | **done** | 6f7a1db | control test: shop02_s1 on its own decisions agrees 1.0. Recorded states (seeds 796301-796320, 20 games each): s1 845 decisions (289 at bosses), s2 836 (314), s3 779 (265); each start model agrees 1.0 with itself on all three (sha256 `21b23109…`, `35083362…`, `62df335a…`; in `runs/`, gitignored, mirrored to the Mac) |
| Minimal Stage 4: `requirements-rust.txt` (both official wheels by URL and sha256, platform markers, the other pins as `requirements.txt`) | **done** | 5e569b7 | `uv pip install --dry-run` resolves (62 packages, jackdaw from the release URL); a wrong sha256 is refused ("Computed: sha256:07d093d1…") |

Builder A's files were not touched. Start models: `runs/shop02_s{1,2,3}/final.zip` in this worktree (gitignored), copied
from the main checkout, sha256 `7797fe76…`, `07438f9a…`, `4edbfa5e…`.

## Step 4: acceptance

Mac (15 cores), mirror `~/jru/wt_first` at 5e569b7, official wheel (`cded1ff5…`), warm start from shop02_sK,
`--shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --resume-lr 1e-4 --resume-ent-coef 0.01
--torch-threads 2`, `OMP_NUM_THREADS=1`, training deals only, outputs under `/tmp/jru/fc/`, never evaluated. Script:
`build/smoke_mac.sh`. Steps/s is the trainer's own "done" line (steps over wall time, training included).

| Reading | Envs per copy | Steps | Steps/s per copy | Together | Wall |
|---|---|---|---|---|---|
| **Rust, 1 copy** (s1) | 5 | 51,200 | **62** | 62 | 13.7 min |
| Rust, resume of its 1,051,472 checkpoint (one rollout) | 5 | 2,560 | 71 | | 0.6 min |
| Rust, 2 copies side by side (s1, s2) | 5 | 25,600 each | 58, 63 | 121 | 7.3 min |
| Rust, 3 copies side by side (s1-s3; 2 native-obs processes also running) | 3 | 15,360 each | 49, 56, 50 | 155 | 5.3 min |
| **42404f6, 1 copy** (s1, frozen scripts, py-42404f6) | 5 | 51,200 | **251** | 251 | 3.4 min |

- **Every copy is above the 30 steps/s floor** (A10), so the official wheel stands and nothing goes back to the owner on
  speed.
- **Rust trains 4.0x slower than 42404f6 on the same Mac** (62 against 251). This corrects `facts.md` section 6 and
  plan.md reason 4, which read Linux's 3.3x game-side slowdown as "the worst case for training". It was not: on the
  Mac the learner is fast, so the game side is a larger share of the time, and the slowdown is larger.
- **Updates are healthy after the engine change:** approx_kl 0.0048-0.0060 and clip fraction 0.028-0.046 over the
  smoke (ft01's limits 0.02 and 0.15), explained variance 0.86 at 51k. The resume from the checkpoint loaded the counter
  (1,051,472), lr 1e-4 and entropy 0.01.
- **Time per 1M-step copy:** about 4.5 h at 62 steps/s, 5.6 h at 50. Planning: two lanes of 5 envs (owner answer Q6 A,
  about 12-14 Mac processes) run shop03 seeds 1 and 2 together, then seed 3: about 9.3 h for shop03, the same again
  for shop02x. Three copies of 3 envs (about 15 processes, owner answer Q6 B) give more in total (155 against 121) and
  would finish shop03 in about 5.6 h.
- Learner threads were 2 in every Rust reading; the old-engine reading uses the same flags.

### Lane recovery smoke (Mac, ~/jru/wt_fc_smoke, code ed3a05e, LANE_TOTAL 1,101,472, GATE_EVERY 50k)

- **Round 1 (TERM test), passed:** a TERM to the lane during training killed the trainer's process group (0 workers
  left), removed the lock and left the 1,051,472 milestone with its sidecar. The manifest kept `init_from`
  (sha256 7797fe76…, shop02_s1) and the anchor 1,001,472.
- **Round 2 (RECOVER=1), passed, 9 Nov 19:34-19:48 UTC:** the lane resumed from `ppo_1051472_steps.zip` under the
  watcher, trained to 1,101,472 at 63 steps/s, and passed untrunk, health (approx_kl 0.0047, clip 0.032 over 12
  updates) and stop (training blinds 12.21 against the reference 12.08) at 1,101,472, then the final untrunk gate;
  drift readouts ran at both milestones and the final. It wrote `lane_done`, left 0 processes, and appended the
  recovery to the manifest. Its "trained shop03_s1: EOFError" line was the round-1 log's last line (the TERM test
  killed the workers on purpose): the lane read `<name>.log` after a recovery that writes `<name>.resume.log`. Fixed
  with the r2 fixes below; cosmetic only.
- Round 2 ran the pre-r2 code. The r2 changes (fail-closed `lane_done`, health from the sidecar) are covered by tests,
  not by a second Mac smoke.

### Sol code review round 2: OBJECT, 4 findings, all fixed

1. **Missing milestone could still give `lane_done`.** The lane now computes the required milestones (targets at or
   below TOTAL), exits 1 if a required sidecar is missing, and writes `lane_done` only when every required gate has a
   pass record. Test: a finished folder without the 500k sidecar exits 1 with no `lane_done`; a complete one is done.
2. **Recovery could drop the last update from the health gate.** The trainer's milestone callback now records each
   update's approx_kl and clip fraction (read from SB3's logger at the next rollout's start, where they sit before the
   late dump) and writes the last 12 into each milestone sidecar; a recovery reloads that history. `health` reads the
   sidecar and treats a missing one or fewer than 12 updates as a broken check. Tests: the last update before the
   checkpoint counts and fires; a recovery keeps the history across the boundary.
3. **Panel cache not bound to model or engine.** Each cached game stores an identity (model zip sha256, engine wheel
   and hash, flags); a cache with another or no identity is refused, chunks with different identities do not merge,
   and the identity goes into `results.json`, `shop_baseline/<agent>/identity.json` and the summary note.
4. **Stale event files.** `events.csv`, `hand_events.csv` and `visits.csv` are rewritten on every recording, header-only
   when empty. Test: a second recording with no events leaves no rows from the first.

Tests: 41 passed across `test_rs_shop_panel.py`, `test_shop03_checks.py`, `test_rs_first_campaign.py` and
`test_rs_scripts.py` (Linux core 5).

### Native-route training smoke (measurement only; coordinator, 10 Nov)

Mac, 9 Nov 20:15-20:19 UTC, `build/native_smoke_mac.sh` (f1da1a3) in ~/jru/wt_native_smoke (copy of the native
thread's mirror at 3db33a7; 1c6379c adds notes only), python `~/jru/native_obs/int/venv`. Each run's manifest records `route: native`, module sha256 715f9343…, jackdaw
source cb107f4 and 4 native threads (repo_commit and native_tree are null from a non-git copy); the native thread
states that module was built from native/ tree e0a29841, the same in 1c6379c. jackdaw 0.2.3+scoreapi.597d581. Same flags as
the dict-route smoke (5 envs, 2 learner threads, warm start from shop02_sK) plus `--native`; 30,720 steps per copy;
output under /tmp/jru/fc_native, never evaluated.

| Native route | steps/s per copy (incl. training) | dict route, same layout |
|---|---|---|
| 1 copy, 5 envs | **673** | 62 |
| 3 copies side by side, 5 envs each | 456, 459, 457 (1,372 in total) | not measured at 3 x 5 (3 x 3: 49, 56, 50; 2 x 5: 58, 63) |

- **Same training, bit for bit as far as the log shows:** all 12 logged rows of the native 1-copy run equal the dict
  route's (`/tmp/jru/fc/one/one.log`, seed 1) on approx_kl, clip fraction, value loss, episodes and agent steps,
  first update included (approx_kl 0.004725212, clip 0.0298). In the 3-copy run, s1's 12 rows equal the 1-copy run's;
  s2 and s3 match none of them (their own seeds and start models).
- **Mac load:** 1-minute load 5.6-7.8 during the runs, with other threads' jobs (3 pytest gates and a native
  record_steps job) already running before.
- About 10.9x the dict route and 2.7x the old Python engine (251). A 1M-step copy would take about 25 min alone, or
  about 37 min with three side by side.
- Still measurement only: Sol's native build review r1 is OBJECT (evidence gaps). The engine choice for shop03 is
  owner Q10 (pre-registration OPEN 1).

### Lane smokes on the Mac after the r2 fixes (coordinator item 3b, 10 Nov; measurement only)

Code: a throwaway merge of 477bb87 (this branch, with the `NATIVE=1` opt-in) and native-wire 1c6379c, not committed
on either branch, mirrored to ~/jru/wt_nlane; scripts `build/nlane_smoke_mac.sh` and `build/lane_smoke2_mac.sh`.
Gates every 50k. Sol r3's note (ii), "the sidecar health path has not run on the Mac", is closed by these.

- **Native, to 1,101,472 (20:26-20:28 UTC):** every gate passed, `lane_done` written. Health read the last update
  before each checkpoint from its sidecar (update ending at 1,050,112 for the 1,051,472 gate; 1,101,312 for 1,101,472).
  The TERM arrived after training had already reached 1,101,472, so its RECOVER trained 0 steps: it proved the gate
  persistence and lock cleanup, not a mid-training recovery.
- **Native, TERM mid-training, to 1,151,472 (20:29-20:34 UTC):** TERM right after the first health gate, with only
  the 1,051,472 checkpoint saved and its stop gate still pending: 0 trainers left, lock removed, no final.zip. RECOVER=1
  ran the pending stop gate, trained 100,000 steps at 755 steps/s and passed untrunk, health and stop at 1,101,472
  and 1,151,472, then the final gate; `lane_done`. Manifest: engine route native, module 715f9343…, init_from
  7797fe76…, anchor 1,001,472, the recovery appended. The health reading at 1,101,472 after the recovery (approx_kl
  0.004703, clip 0.032202, last update at 1,100,112) equals the dict-route recovery smoke's (round 2 above) to every
  digit, across the native and dict routes.
- **Dict route (official wheel), same TERM mid-training and recovery, to 1,101,472 (20:34-21:03 UTC):** TERM after
  the first health gate with only the 1,051,472 checkpoint: 0 trainers left, lock removed, no final.zip. RECOVER=1 ran
  the pending stop gate, trained 50,000 steps at 63 steps/s, passed every gate at 1,101,472 and the final gate;
  `lane_done`. Its two health readings equal the native run's to every digit (1,051,472: approx_kl 0.004376, clip
  0.028147; 1,101,472 after the recovery: 0.004703, 0.032202). Both routes and the recovery path are now proven on
  the Mac with the r2 code.

- **Campaign module c25bdbf6, from a bundle clone (10 Nov 00:08-00:12 UTC, `build/launch_smoke_native_mac.sh`,
  ~/jru/wt_launch_smoke at 7f178a6):** the loaded module matched c25bdbf6 before the start. TERM after the first health
  gate; by then the trainer had also saved 1,101,472 (no final.zip; 0 trainers left, lock removed), so RECOVER=1 ran
  the pending gates and trained the last 50,000 steps from 1,101,472 at 799 steps/s; every gate passed to 1,151,472
  and the final gate; `lane_done`. Manifest: route native, module_sha256 c25bdbf6…, repo_commit 7f178a6, native_tree
  12dde6fc, native_dirty false, init_from 7797fe76…, anchor 1,001,472, 1 recovery. Health at 1,051,472 and 1,101,472
  equals the e0a29841 module's (0.004376 / 0.028147 and 0.004954 / 0.032346).

### Step 5: shop02 replayed on the Rust panel (b4349b6)

Mac, ~/jru/wt_first (mirror of 0ea69e1), official wheel. (a) `reevaluate.py --agents shop02_s1 shop02_s2 shop02_s3
--workers 3 --worker-threads 1`, 15 min; then (b) `rust_shop_panel.py ... --arms A --chunks 2 --workers 6 --record`.

| copy | 42404f6 | Rust 0.2.3 | paired diff (95% CI) | seeds unchanged | wins old/new |
|---|---|---|---|---|---|
| shop02_s1 | 13.07 | 13.08 | +0.00 (±0.01) | 299/300 | 2/2 |
| shop02_s2 | 13.06 | 13.08 | +0.02 (±0.05) | 297/300 | 1/1 |
| shop02_s3 | 13.60 | 13.59 | −0.01 (±0.08) | 293/300 | 2/2 |

- The score check in the summary notes (7290/7318 etc.) compares the observation's own scored-hand summary with the
  Rust engine's result in the same game, not the old engine with the new; the "view" cases are the documented ones
  (Acrobat/Dusk read hands left; The Hook discards first), 0 unexplained. (Corrects the first owner message, which
  called it agreement with the old engine.)
- Arm A equals the plain rows on all 900 games. Ectoplasm appears in no event at all (shop, packs or blinds) in the
  900 games; hand-phase events 12 / 96 / 24, nearly all SellJoker.
- data/ hashes before and after: only new files under data/jackdaw_0.2.3/.

## Step 8: the "+ C" panel driver

**Built** (cc677db): `scripts/rust_shop_panel.py --agents ... --arms A C [--seeds N --seed-offset O] [--chunks K]
[--out DIR] [--record --entry "entry NN"]`, the port of `scripted_shop.py`'s command line over builder A's
`rust_scripted_shop.play_seed` (7f60076).
- Agents resolve through `reevaluate.ROWS` (greedy rows), so arm A plays exactly the plain row's game and the arm A
  check can compare them seed for seed; `--record` refuses to write anything if arm A differs or has no plain row.
- Resumable per-game checkpoint (`--out`), seed chunks merged in seed order, rows `<agent>+shopC` merged into
  `data/jackdaw_<version>/` like `reevaluate.py`, events under `shop_baseline/` (arm A's under `<agent>+ownshop`).
- **Spectral guard** (round 4 Q5): `HandEventWrapper` logs SellJoker and UseConsumable taken during `selecting_hand`
  (key, edition, ante, boss) into `hand_events.csv`; it passes every call through.
- Tests `tests/test_rs_shop_panel.py` (5, Linux core 5, seeds 796501-796521): chunking and merging; registry
  resolution; the wrapper logs a hand-phase sale of a joker; arm A resumes from its checkpoint with the same rows and
  equals `play_seed` without the wrapper (identity); arm C acts in the shop and records `shop02_s1+shopC`; the arm A
  check fails on a mismatching recorded row. Arm C took about 44 s for one game, arm A about 30 s for two, on one core.
- Not ported: `--pilot`, `--versus`, the stage-2 report (the verdict scripts are `logs/shop01c_primary.py` and
  `logs/shop01_primary.py`, which take `--data data/jackdaw_0.2.3/per_seed.csv`).

## Open points

1. **Recovery smoke:** passed (above).
2. **Sol code review: round 3 AGREE** (`sol_code_review_r3.md`, on 0ea69e1): all r1 and r2 findings resolved. Two
   non-blocking notes kept here: (i) the panel cache identity covers model, engine and flags, not the driver's own
   code, so after any code change a resumable `--out` folder must be new; (ii) the sidecar history was checked by tests
   and synthetic SB3 logger runs, not by a Mac smoke, and a sidecar from before 0ea69e1 (no history) fails closed, so it
   is not a production recovery point.
3. **Drift readout subsets are small.** 20 games per seed give 779-845 hand decisions, but only 0-6 where shop02 sold a
   joker or used a consumable, so those two splits are anecdotes, not rates. More games (or seeds 796401+) would cost
   about 3 min per 20 games per seed on one core.
4. **The 3-copy reading ran beside 2 native-obs processes**; the 2-copy reading had none. Both are single readings.
5. **Worker plan for the pre-registration (row 6, campaign thread):** two lanes of 5 envs within owner answer Q6 A;
   three lanes of 3 envs is about 28% more throughput in total but needs the port threads off the Mac (Q6 B).
6. **`requirements-rust.txt` pins jackdaw by hash, not the whole dependency set** (Sol r1, "Other checks"), the same
   as `requirements.txt`.
