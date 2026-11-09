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

The lane recovery smoke (after the Sol r1 fixes) is below.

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

1. **Recovery smoke** (lane on the Mac, kill mid-run, `RECOVER=1`): running; result below when it ends.
2. **Sol code review round 2** on the fixes (e80d0aa, dd014c9) and step 8 (cc677db): after the recovery smoke.
3. **Drift readout subsets are small.** 20 games per seed give 779-845 hand decisions, but only 0-6 where shop02 sold a
   joker or used a consumable, so those two splits are anecdotes, not rates. More games (or seeds 796401+) would cost
   about 3 min per 20 games per seed on one core.
4. **The 3-copy reading ran beside 2 native-obs processes**; the 2-copy reading had none. Both are single readings.
5. **Worker plan for the pre-registration (row 6, campaign thread):** two lanes of 5 envs within owner answer Q6 A;
   three lanes of 3 envs is about 28% more throughput in total but needs the port threads off the Mac (Q6 B).
6. **`requirements-rust.txt` pins jackdaw by hash, not the whole dependency set** (Sol r1, "Other checks"), the same
   as `requirements.txt`.
