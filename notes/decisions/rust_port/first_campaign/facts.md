# First training campaign on the Rust engine: facts (10 Nov 2026)

Gathered by the first-campaign thread (Opus 5.5) between 00:40 and 01:30 SGT on 10 Nov 2026. Nothing was built,
trained or written under `runs/` or `data/`. Scratch files and logs: `/tmp/jru/first_campaign/` (the smoke script is
copied here as `smoke.py`; its logs as `smoke*.log`, `speed_*.log`). Game seeds used: 796001-796010 only. Linux: core
5 only (`taskset -c 5`, `OMP_NUM_THREADS=1`). Mac: not used for compute (one `ssh` read).

**What the owner asked (A9, 10 Nov about 00:40 SGT):** "implement all of the features and start training on rust ...
What's more important was to not start from scratch on the rust engine." The coordinator reads "not from scratch" as:
continue training the existing trained copies on Rust from their checkpoints (a *warm start*), instead of rebuilding
retrain scope B's chain, which begins with "run07 from scratch" (`jackdaw_rust_upgrade_plan.md:31-33`; owner decision 1,
`jackdaw_rust_upgrade_campaign.tsv` row 52). That reading is owner question Q1. Section 7 lists what changes under the
other reading.

Plain-language terms used below:
- **Checkpoint / zip**: a saved copy of a trained network (`final.zip`) with its optimizer state and step counter.
- **Warm start**: training continues from a checkpoint instead of from random weights.
- **Observation / action space**: the exact shape of what the network sees and the list of moves it can pick from.
  A checkpoint can only act in an env whose spaces match the ones it was trained on.
- **Panel**: the fixed 300 game seeds (100000-100299) every agent is evaluated on, so results are paired.

## 1. Checkpoint compatibility: shop02's finals load and act on Rust

**Result: yes, on the Rust stack built with the ported shop view. The branch's `evaluate.make_env` as it is today
crashes at the first observation.**

Smoke (`smoke.py`, `smoke.log`): `RunWrapper(make_base_env(actions=640))` -> `HandSummaryWrapper(honest, discard
menu)` -> `rust_shop_view.ShopActionsWrapper`, the stack `evaluate.make_env` builds for shop02's flags
(`reevaluate.py:96`), on jackdaw 0.2.3 (official wheel, `~/.cache/jdvenvs/py-rust023`, ACTION_VERSION 2). For each of
`runs/shop02_s{1,2,3}/final.zip` (copied to `/tmp/jru/first_campaign/`, sha256 equal to the main checkout's:
`7797fe76…`, `07438f9a…`, `4edbfa5e…`):

| | s1 | s2 | s3 |
|---|---|---|---|
| observation space == zip's saved space | EQUAL | EQUAL | EQUAL |
| action space == zip's saved space | EQUAL | EQUAL | EQUAL |
| policy class, step counter | `ShopHeadPolicy`, 1,001,472 | same | same |
| 200 greedy steps, every action legal under the mask | yes | yes | yes |
| finished games (blinds beaten), seeds 796001+ | 2 (17, 5) | 1 (17) | 1 (17) |
| phases visited | blind select, hand, round eval, shop, packs | same | same |
| non-finite observation arrays | 0 | 0 | 0 |

- The saved spaces are the ones the zips were trained with on 42404f6 (SB3 refuses to resume a model into an env with
  different spaces), so "equal to the zip's" means "equal to 42404f6's". The action list keeps 42404f6's meaning per
  index because `CompatGymEnv` rebuilds 42404f6's table (`scripts/compat_env.py:1-26`), and the Stage 1-3 per-decision
  gates (A) show the table, the menus and the shop rows are bit-equal on recorded states (`stage3.md` steps 1-3, 8-9).
  So a warm-started network sees the inputs it was trained on, except where the rules differ.
- The frozen plan's reason for "no network transfers" (`jackdaw_rust_upgrade_plan.md:41`: "per-index logits, table
  version 2, different deals after the first divergence") was written before the compatibility layer existed. The
  first two parts no longer hold; the third (games play out differently) is what the owner now accepts (A9).
- **The branch's own `evaluate.make_env` crashes** (`smoke_branch_make_env.log`): spaces equal, then
  `AttributeError: 'HandSummaryWrapper' object has no attribute 'raw_state'` at `scripts/shop_view.py:148` on the
  first reset. Both `evaluate.make_env` (`scripts/evaluate.py:34-36`) and `train_ppo_baseline.make_env`
  (`scripts/train_ppo_baseline.py:51-53`) still import the 42404f6 `shop_view.ShopActionsWrapper`; the switch to
  `rust_shop_view` is step 10's wiring item (`stage3.md`, steps 8-9 carry list).
- What the smoke does **not** show: that training (`model.learn`) runs on Rust, or its speed. The brief forbids
  training; a short training smoke is the first acceptance check of the build (plan).

Two open input differences that can reach a warm-started network (both are step-10 checks already on the list):
- **Joker columns 10-11 of the base observation** (`obs["joker"]`, `ability.mult` / `x_mult`) hold Lua's per-frame
  value on Rust for Swashbuckler, Joker Stencil and Throwback; 42404f6 never updated them (`stage3.md`, steps 8-9
  carry, "Required"). The shop rows already restore 42404f6's value (`PER_FRAME_FIELDS`); the base observation does not
  yet.
- **Score API finding 780004 step 44**: the same observation with a different action mask on the two engines
  (`jackdaw-score-api` worktree, `score_api/build/speed_a5_mac/traj_split_run07.jsonl:1`; routed to step 10 by
  A9 point 1 and score API decision 19). A mask bug changes what the agent may do in training.

## 2. What shop03's recipe needs, and where each piece stands

shop03's recipe (`shop03_plan.md`, main checkout): `train_ppo_baseline.py --resume runs/shop02_sK/final.zip
--shop-actions --discard-menu --actions 640 --seed-in-prefix --subproc --resume-lr 1e-4 --resume-ent-coef 0.01
--n-envs 5 --torch-threads 4 --timesteps 2001472 --seed K --run-name shop03_sK`. **shop03 trains with its own shop:
`--shop C` is refused with `--shop-actions` (`train_ppo_baseline.py:340-341`), so `ScriptedShopWrapper`, the teachers,
the labels and `train_bc` are not needed to train shop03.** Shop C is needed only for the "+ C" evaluation rows.

Import check under `py-rust023` (one line per module, `import <module>`): `shop_view`, `shop_head`, `reevaluate`,
`shop02_checks`, `evaluate`, `train_ppo_baseline`, `hand_features`, `discard_menu`, `honest_view`, `scored_menu`,
`slot_head`, `train_bc`, `record_shop_labels`, `shop_log`, `paired_panel` import; `shop_in_loop`, `scripted_shop` and
`lookahead_shop_panel` fail with `ImportError: cannot import name 'card' from 'jackdaw.engine'`. An import that works
does not mean the module runs: `shop_view` imports, then fails at the first shop row (section 1).

| Piece | Used for | Status on the branch | Evidence |
|---|---|---|---|
| `CompatGymEnv`, `RunWrapper`, masks, rewards | training and panels | **ported** (Stage 1) | `stage1.md` |
| `HandSummaryWrapper`, honest menu, discard menu (`--discard-menu`) | training and panels | **ported** (Stage 2) | `stage2.md` |
| `ShopActionsWrapper` (`--shop-actions`), `describe` | training and panels | **ported but not wired**: `rust_shop_view.py` exists and passes step 9; both `make_env`s import the 42404f6 one, which crashes | section 1 |
| `ShopHeadPolicy`, `SlotHeadPolicy` | the network | **ported** (forward passes equal, step 9) | `stage3.md` steps 8-9 |
| `train_ppo_baseline.py` `--resume`, `--resume-lr`, `--resume-ent-coef`, `--freeze-trunk` | training | **code unchanged, two blockers**: (a) `run_manifest` calls `reevaluate.jackdaw_commit()`, which raises `KeyError: 'vcs_info'` on the wheel (checked: `py-rust023`), so every launch crashes before the first step; (b) `run_dir(name, resume=True)` requires `runs/jackdaw_0.2.3/<name>/` to exist (`balatro_wrappers.py:346-360`), so `--resume shop02_sK/final.zip --run-name shop03_sK` (a warm start into a new run) raises `FileNotFoundError`. On `main` the same call made the folder (`git diff main...HEAD -- scripts/train_ppo_baseline.py`) | commands in this section |
| `CheckpointCallback`, TensorBoard, `BalatroStatsCallback` | training | engine-free; runs once (a) and (b) are fixed | code read |
| `reevaluate.py` (plain panel rows) | evaluation | **imports, cannot run**: `jackdaw_commit()` KeyError; `data_dir()` names `data/jackdaw_<commit>`; `run_panel` uses the broken `make_env`. Stage 4 item (`jackdaw_version()`, `data/jackdaw_0.2.3/`) | `reevaluate.py:124-136` |
| `scripted_shop.py` arms A and C (`+ C` rows, events) | evaluation | **being ported by builder A**: `rust_scripted_shop.py` has `ShopController`, `play_seed` (with events), shop C's `Valuation`; steps 4-7 accepted on the Mac, not committed. **Missing:** the panel CLI (`--run`, `--models`, `--arms`, `--record`, `--out`, resumable `run_job`, CSV writing) | `stage3/build/notes_4567.md` section 1; `rust_scripted_shop.py:841` |
| `ScriptedShopWrapper` (`shop_in_loop.py`, `--shop C` in training) | not needed for shop03 | missing (step 10) | import check |
| teachers, `record_shop_labels`, `train_bc` | not needed for shop03 | missing (step 10) | `plan_draft.md` step 10 |
| `shop02_checks.py` (trunk gate, stop rules S1-S3, extension) | monitoring | engine-free (reads TensorBoard). shop03's changes (start offset, update-health rule, inverse trunk gate) were **never built on `main` either** | `shop03_facts.md` section 7 |
| `shop02_lanes.sh` -> `shop03_lanes.sh` | launching | Linux systemd pattern; shop03's version **not built**; the Mac has no systemd | `notes/campaign_protocol.md` step 3 |
| `logs/shop01c_primary.py`, `logs/shop01_primary.py` (verdicts) | readouts | engine-free, take `--data` (default `data/jackdaw_42404f6/per_seed.csv`) | `logs/shop01c_primary.py:30` |
| `logs/shop02/readouts.py`, `drift_readout.py` | readouts | in the main checkout's `logs/` only (gitignored there); drift reads recorded BC observations, so it measures the network, not the engine | `ls` of both checkouts |
| hand-play drift recorder and readout, Spectral events in `selecting_hand` | shop03 readouts | **not built anywhere** (shop03 build items) | `shop03_plan.md` "Build" |
| registry rows (`reevaluate.ROWS`, `RECIPE_FLAGS`) for shop03, shop02x, shop02 on Rust | evaluation | not built | `reevaluate.py:96`, `scripted_shop.py:912-924` |
| `export_tb_curves.py`, `build_results_page.py` | write-up | read CSVs and TensorBoard; page has no Rust card yet (Stage 4 "the page's card") | plan Stage 4 row |

## 3. The minimal path to a first launch

**Step 10, reduced to this recipe** (A9 point 3 says step 10 is "reduced to what the first campaign's recipe needs"):
1. Wire `rust_shop_view.ShopActionsWrapper` (with `cap`) into `evaluate.make_env` and `train_ppo_baseline.make_env`.
2. Provenance without `vcs_info`: `run_manifest` records `jackdaw_version()`, the wheel's sha256 and the engine label;
   `reevaluate.jackdaw_commit()` / `data_dir()` resolve to `data/jackdaw_0.2.3/` (this is Stage 4's `jackdaw_version()`
   item, pulled forward).
3. A warm start into a new run folder: a flag (for example `--init-from ZIP`) that creates the new folder and loads
   the zip, keeping `--resume` for crash recovery into the same folder (campaign protocol step 5). The trivial
   alternative is to create `runs/jackdaw_0.2.3/shop03_sK/` by hand before a `--resume`. `resume=True` requires an
   existing folder so that a mistyped name cannot silently start a new run (Stage 1 Q-R3, `stage1/plan_draft.md:177`,
   Opus objection 4); a separate flag keeps that guard, pre-creating the folder by hand works around it. Whether the
   step counter continues (shop03 plan: `--timesteps 2001472`) or resets is a plan choice.
4. The two input checks of section 1: per-frame joker fields in `obs["joker"]` (apply `PER_FRAME_FIELDS` in
   `obs_compat` if they differ), and the 780004 step 44 mask case (classify; fix if it is a port bug).
5. The "+ C" panel driver: a CLI over builder A's `play_seed` for arms A and C with events and CSV rows (needs builder
   A's steps 4-7 committed).
6. Not needed for this recipe: `ScriptedShopWrapper`, teachers, labels, `train_bc` (they come back for a recipe that
   trains with shop C in the loop, or for scope B's chain).

**shop03's own build items** (engine-independent, never built): registry rows; `shop02_checks.py` start offset,
update-health and inverse-trunk checks; the lanes script; the hand-play drift recorder and readout; the Spectral events.

**Stage 4, minimal** (A9 point 3): the candidate `requirements.txt` with the hashed wheel URL; `data/jackdaw_0.2.3/`;
the venv on the training machine built from it; the provenance check (the manifest names the wheel hash). The
wrong-hash install refusal and the full suite on both machines can follow.

**Stage 6 (switch `main`) is not needed before the launch.** The campaign can run from this branch:
- the env stack, the policy classes and the trainer all live on the branch, and `py-rust023` (Linux) and
  `~/jru/venvs/py-rust023` (Mac) already hold torch 2.14.1 and sb3-contrib 2.9.0 (checked on both);
- `run_dir` already separates Rust runs (`runs/jackdaw_0.2.3/<name>/`) from 42404f6 runs;
- what Stage 6 adds is `main` and `.balatro` on 0.2.3, which the campaign does not use.

Costs of running from the branch: the frozen plan says first Rust campaigns run "on `main`" (plan:164, Stage 7 row),
so this is a plan amendment; results and notebook entries live on the branch until Stage 6; the branch is not pushed
(owner rule 9), so code reaches the Mac by `rsync`, as for every Mac job so far (`mac_setup.md`).

## 4. A fair baseline on Rust

shop03's frozen-to-be verdict compares shop03_sK with shop02_sK, paired per panel seed. Both must be measured on the
same engine. shop02's recorded rows (`data/jackdaw_42404f6/`) were played under 42404f6's rules; on Rust the same
network plays different games after the first rule difference (score API: 20 of the first 130 run07_s1 games split,
`stage3.md` "Carried from the score API thread"). So:

| Baseline | What it measures | Cost | Kind of run |
|---|---|---|---|
| **shop02_sK on the Rust panel, own shop, greedy** (the start point) | shop03 minus this = what 1M more Rust steps with hand play unfrozen bought. **Recommended primary baseline** | about 1.5 min per 300 games at 5 workers on 42404f6 (`shop03_facts.md` section 6); up to about 3.3x that on the official Rust wheel (section 6) | a panel replay of an existing checkpoint: Stage 5's kind, so `data/jackdaw_0.2.3/` rows |
| **shop02x_sK on Rust** (round 4 Q1's control: the head and critic trained 1M more with hand play frozen, on Rust) | shop03 minus shop02x = what unfreezing hand play adds. On Rust it also absorbs the network's adjustment to Rust's rules, which shop03 minus shop02 cannot separate | a second 3 x 1M training | training |
| shop02_sK on Rust minus shop02_sK on 42404f6, per panel seed | how much the engine change alone moves a fixed network (a descriptive "transfer" number, not a verdict: the games differ) | free once the first row exists | readout |
| ft01_sK@1M + C on Rust | the "+ C" secondary's base (hand play under the same scripted shop) | arm C about 7.5 s per game on 42404f6 | panel replay, needs the + C driver |
| scripted greedy + C, lookahead + C on Rust | Stage 5's scripted baselines, unchanged | 2-4 h at 6 workers (forecast) | Stage 5 |

shop02 on 42404f6 for reference (`shop03_facts.md` section 5): own shop 13.07 / 13.06 / 13.60 blinds; 5 wins in 900.

## 5. Machines

| | Linux box | MacBook |
|---|---|---|
| `scripts/machine.py` (10 Nov 00:45 SGT) | 8 physical cores (16 threads), 14.5 GB, 6.9 GB available -> 7 workers | 15 physical cores, 24 GB (`sysctl`, and `mac_setup.md`) |
| load now | 6.8-7.3 (other projects and threads) | 2.5; one `pytest` running since 23:27 (owner unknown; confirm with the coordinator before Mac training is scheduled) |
| venv | `~/.cache/jdvenvs/py-rust023`: jackdaw 0.2.3 wheel, torch 2.14.1+cpu, sb3-contrib 2.9.0, gymnasium 1.4.0 | `~/jru/venvs/py-rust023`: torch 2.14.1, sb3-contrib 2.9.0 (checked) |
| long-job launcher | systemd user units (campaign protocol step 3) | none; `nohup` plus `caffeinate -i` (sleep), as Mac jobs run today |
| code | this worktree | rsync mirror (`mac_setup.md`); `runs/` back by `sync_machines.sh` |

The owner said the Mac is free for training; the Linux box is shared. shop02 trained 4-5 envs plus a 4-thread learner
per seed (`shop03_facts.md` section 10). On the Mac's 15 cores, two seeds side by side fit (2 x (5 + 2)), three would
need fewer envs each. This is a sizing question for the pre-registration, to be measured.

## 6. Speed: the shop03 stack on the official wheel

| Reading | 42404f6 | Rust 0.2.3 official | Rust with score API (local wheel, not upstream) | Source |
|---|---|---|---|---|
| run10_s1 checkpoint-driven, Mac, 1 thread, inference only | 219 steps/s | 47 | 297 | `score_api/build.md:93-97` |
| shop02_s1 on shop03's stack, Linux core 5, 1 thread, inference only, 1,000 steps on seeds 796001-796010, two interleaved runs each | 54.0, 56.4 | 16.6, 16.9 (**3.3x slower**) | not measured | `speed_*.log` |

- These are inference-only readings on one core of a loaded box, not training throughput. Training also spends time
  in PPO updates (shop02: 90-113 steps/s with 4-5 envs and a 4-thread learner, `shop03_facts.md` section 10), which do
  not depend on the engine, so the training slowdown will be smaller than the env slowdown. It must be measured with
  a short training run before the pre-registration states a cost.
- On run10's discard menu, the official wheel is 4.7x slower than 42404f6, and the score API wheel is 1.35x faster
  (`score_api/build.md:109`). The score API wheel is a local build waiting on an upstream PR (score API decisions 18-20).
  Which wheel the campaign trains on is an owner question (the plan): training does not need the speed gate (A9 point
  2), but the wheel sets how long each seed takes.
- **SUPERSEDED (10 Nov, build_notes.md step 4):** training on the Mac measured 62 against 251 steps/s, 4.0x slower,
  so the 3.3x below was not an upper bound.
- **Read the 3.3x as an upper bound on the training slowdown**, not a cost: env side only, inference with one thread,
  one core of a box at load 7. The real figure comes from the training smoke in the build.
- **Same games, mostly.** The 1,000-step runs played the same 9 game seeds on both engines with the same network:
  8 of 9 games beat the same number of blinds; game seed 796006 beat 20 on 42404f6 and 14 on Rust. Small sample, not
  a measurement of divergence; it agrees with the score API's 20 splits in 130 run07 games.

## 7. If "not from scratch" means something else

- **If it means scope B's chain from run07, but reusing 42404f6's teacher data and clones**: the teachers, labels and
  `train_bc` (step 10's full list) become required before the first launch, and run07 from scratch comes first; the
  first launch moves out by the step-10 build (days) plus run07's training.
- **If it means every recipe warm-started, not only shop03**: the same smoke applies per checkpoint family (run07,
  run10, ft01, shop01b). This note checked shop02's three finals only. ft01 uses `--shop C` in training, which needs
  `ScriptedShopWrapper` on Rust.
- **If shop03 is not the first campaign** (Q2): the cheapest alternative warm start is a plain continuation of shop02
  on Rust (the round 4 control, shop02x, alone). It needs the same step-10 items 1-4 and no + C driver for training.

## 8. Other facts that bear on the plan

- **shop03 is waiting on round 4** (`owner_questions.md` round 4, main checkout): Q1 control arm (recommended yes), Q2
  Spectral upstream report, Q3 Soul/Black Hole rule (not now), Q4 Spectral teacher (not now), Q5 Spectral guard (yes),
  Q6 drop sell-rule rows (drop), Q7 no 2M extension (agree), Q8 approve the plan. All unanswered.
- **Spectral mismatch M1 (Ectoplasm) is a Rust rule fix**: G27 (two Ectoplasm uses on one state) is admitted
  (`stage2.md:115-120`). M3 (Ankh keeps Negative) has not been checked on Rust.
- **Training deals.** `--seed K --seed-in-prefix` deals `TRAIN<K>x<i>` from game 0 (`shop03_facts.md` section 2); on
  Rust these are the same seed names, with different games after the first rule difference. No panel seed is involved.
- **Adam state.** shop02's zips hold Adam state for 16 of 27 tensors; the 11 trunk tensors start fresh when unfrozen
  (`shop03_facts.md` section 1). This does not depend on the engine.
- **Builder A** (steps 4-7) has every step accepted on the Mac but nothing committed (`notes_4567.md` "Result";
  `git status`: `rust_scripted_shop.py`, `rust_deck_value.py`, `rust_hand_pool.py` untracked).
- **The A6b pruning, Stage 3 steps 11-13, T and the step-14 speed table are deferred** past the first launch (A9).
