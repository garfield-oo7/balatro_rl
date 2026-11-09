# Native observation: the existing equality oracle (facts, 10 Nov 2026)

Fact-gathering note for the native-Rust observation thread (score API decision 21). Read-only survey; nothing was run
except `ls`, `grep -c` and `head` (locally and on the Mac over `ssh mac`). Paths are relative to this worktree
(`rust-native-obs`, HEAD 532ab7a = `jackdaw-score-api` HEAD) unless prefixed `upgrade:` (the `jackdaw-rust-upgrade`
worktree at `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, tip 0717e9e) or `mac:`.
`SAB` = `notes/decisions/rust_port/score_api/build/`.

## Short answer

- The only **Rust-vs-Rust** equality gate today is the score API oracle (gates 4.1 / 4.2): `SAB/scorer_tap.py` records
  every `rust_score.Scorer` call and every reset/step of envs made by `evaluate.make_env`, `SAB/oracle_record.sh` runs
  three parts (suite, T, C), `SAB/oracle_compare.py` compares two recordings byte for byte or by content.
- Stage 1, 2 and 3 gates are **42404f6-vs-Rust** gates (Python engine against the Rust port), with named classes of
  allowed differences. They supply inputs and tests, not a Rust-vs-Rust per-step trace.
- **No tool today records, per env step, a hash of the full observation + mask + reward + terminated/truncated + info
  for the training envs.** The closest pair: the tap (post-step obs hash, reward, flags; no mask, no info) and
  `SAB/traj_split.py` (per-key obs hashes, mask hash, reward, flags, truncated info; hard-coded seeds 780001+). The gaps
  are listed in section 3.

## 1. The score API oracle (`SAB/`)

### What each file does

| File | Role | Evidence |
|---|---|---|
| `oracle_record.sh` | Runs parts `suite`, `t`, `c` with the tap; writes `RUN.txt` (port commit, jackdaw version + `_core._build_info()`, times), then `TAP.sha256` over all `*.tap.jsonl` | `oracle_record.sh:1-46` |
| `oracle_env.sh` | Points every `JRU_*` test input at the checksum-verified oracle copy instead of `/tmp/jru`: greps every `environ.get("JRU_X", "/tmp/jru/<rest>")` in `tests/`, `scripts/`, `stage2/build` and exports `JRU_X=$ORACLE/<rest>`; sets `JRU_P1_STRICT=1 OMP_NUM_THREADS=1`, `JRU_OUT=$OUT` | `oracle_env.sh:7-15` |
| `scorer_tap.py` | The recorder (below) | `scorer_tap.py:1-198` |
| `tap_run.py` | Installs the tap, then `runpy.run_path(script)` | `tap_run.py:9-12` |
| `oracle_compare.py` | Compares two recording folders, file by file | `oracle_compare.py:1-113` |
| `traj_split.py` | Diagnosis: per-game, per-step trace under a checkpoint driver, plus `--cmp` to find the first differing step | `traj_split.py:1-70` |
| `bench_driver.py` | Speed (A5): checkpoint-driven steps/s; trajectory hash = sha256 of the action sequence only | `bench_driver.py:1-104` (`:74`, `:98`) |
| `speed_mac.sh` | Runs `bench_driver.py` over 5 arms (42404f6, official 0.2.3, local unpatched, patched dict route, patched API route) x run07/run10, 3 repeats, 10,000 steps, seeds 780001+ | `speed_mac.sh:1-29` |
| `timer_step.py` | Same loop as `bench_driver.py` with `perf_counter` wrappers; also a trajectory hash (actions only) | `timer_step.py:76-97` |
| `check_seeds_sapi.py` | Every int under a `seed`/`seeds` key in a data file must be in 780001-789999 or a `--reuse LO-HI` range; refuses panel, pilot and 790001-799999; `--control` plants a panel seed | `check_seeds_sapi.py:10-63` |
| `queue_final.sh`, `queue_core5.sh` | Linux core-5 queues (copy of inputs with `MANIFEST.sha256`; port exports via `git archive`; official / patched head / patched API recordings) | `queue_final.sh:11-23` |

### What the tap records (`scorer_tap.py`)

One JSON object per line, `json.dumps(sort_keys=True)`, floats by repr (`:6`, `:43`):
- `init` (outermost `Scorer.__init__` only): node, live `state_hash`, view, board hand sort ids, caller hand, seed,
  deterministic, tooth, live dollars, error (`:94-116`).
- `score` / `total` / `bounds` / `low` / `bounds_per_hand` / `switched_off` (outermost only): args, kw, output
  fields or error (`:30`, `:118-138`).
- `reset`: reset kwargs and `obs` hash. `step`: action `a`, `obs` hash of the **post-step** observation, `r`
  (`float(r)`), `term`, `trunc` (`:178-193`). **No action mask, no info dict.**
- `obs_hash`: sha256 over sorted keys of `f"{key}|{dtype.str}|{shape}|"` + contiguous bytes (`:164-175`): full-
  observation, bit-exact, includes dtype and shape.
- Only envs returned by `evaluate.make_env` are tapped (monkeypatch at install, `:155-161`); `train_ppo_baseline.make_env`
  is not.
- Side effect that is part of the recording: every `CompatGymEnv` built after install gets
  `_np_rng = default_rng([0x5A91, build_index])` (`:143-153`), because the env's table generator is unseeded until a
  seeded reset (`scripts/compat_env.py:192`, reseeded at `:218` on `reset(seed=...)`), and it subsamples the action table
  on hands over 8 cards.

### The three parts

| Part | What runs | Records (Mac reference) | Wall time (Mac reference, with the tap) |
|---|---|---|---|
| suite | `JRU_P1_STRICT=1 pytest -p scorer_tap tests/test_rs_*.py` (`oracle_record.sh:24-27`) | 252,799 (`score_api/build.md:64`); 439 passed | 9m02s (`mac:.../suite.log`) |
| T | `stage2/build/t11/t11_rs.py` replays the 120 Stage 2 T tapes (42404f6 action tapes on 760001-760030) through the Rust stacks (`oracle_record.sh:28-31`) | 36,252; 2,853 step + 120 reset records | 43 s |
| C | `stage2/build/c12/c12_run.py`, 6 configs x 300 games, seeds 761001-761300 (`oracle_record.sh:33-40`) | 1,131,155 (`build.md:66`) | about 13 min for C alone; T+C 13:55 reference vs 5:02 on the API route (`build.md:73-75`) |

C configs (`c12_run.py:4-16`, `:56-57`), env flags via this checkout's `evaluate.make_env(seed_prefix="C2", ...)`:

| Config | Env | Driver | Step records | Time |
|---|---|---|---|---|
| `lf B` | `hand_features=True` | B | 3,357 | |
| `lm B` | `scored_menu=True` | B | 3,357 | |
| `ho B` | `honest_menu=True` (run07 env) | B | 3,357 | |
| `dm B` | `honest_menu, discard_menu, actions=640` (run10 env) | B | 3,357 | |
| `ho D` | run07 env | `run07_s1_final.zip` | 22,719 | 1m16s |
| `dm D` | run10 env | `run10_s1_final.zip` | 21,745 | 9m38s |

- Driver B (`c12_run.py:10-13`, `:170-172`): per game `default_rng(seed)`; `argmax(menu)` with probability 0.5 when the
  menu is non-zero, else a uniform legal action. Its RNG is separate from the env. B games stay in Antes 1-2
  (`stage2.md:196-197`); the same 300 games for all four envs (3,357 steps each).
- Driver D: `MaskablePPO.load(device="cpu")`, `predict(deterministic=True)`, torch 1 thread; asserts the model's spaces
  equal the env's (`c12_run.py:208-218`). Deep coverage reaches Ante 6 at most (`stage2.md:197`).
- Per-game output `c_<env>_<drv>.jsonl.gz`: seed, steps, end, ante, blinds, won, dead end, score check counters,
  reasons, class counters, sha256 of the actions, and the action list for D (`c12_run.py:194-202`).
- Step counts above are `grep -c '"k": "step"'` on `mac:~/jru/wt_sapi/runs/mac_official_612cb85/c_*.tap.jsonl`.

### Comparison (`oracle_compare.py`)

- Per `*.tap.jsonl`: sha256 of the whole file; byte-equal passes at once (`:81-88`).
- Otherwise a keyed content comparison (`:49-66`): Scorer records keyed by (node, live `state_hash`, view, board hand,
  caller hand, method, args, kw); env records keyed by (kind, node, ordinal within node). Reports only-in-A, only-in-B,
  differing; passes if byte-equal or content-equal (`:97-99`).
- Filters: `--ignore field,...` and `--skip-node PREFIX` only (`:24-31`). There is no filter by record kind, so a
  route with no Scorer calls would show every Scorer record as "only in A".

### Results and where the data live

- Gates 4.1 / 4.2 on the Mac, 612cb85 (`score_api/build.md:44-71`): against the official-wheel reference, suite
  byte-identical (control, 4.1) or content-equal (4.2, new test file's nodes skipped); T and C byte-identical for all
  three; `t11_replay.json` and the six `c_*.jsonl.gz` identical.
- Mac reference recording: `mac:~/jru/wt_sapi/runs/mac_official_612cb85/` (430 MB; `RUN.txt`: port 612cb85,
  `py-rust023`, jackdaw 0.2.3 release aarch64, rustc 1.98.1). Others: `mac_ctl_612cb85`, `mac_patched_head_612cb85`,
  `mac_patched_api_90b9564`; comparisons `cmp_suite_*.json`, `cmp_tc_*.json` in `mac:~/jru/wt_sapi/runs/`.
- Mac inputs: `mac:~/jru/wt_sapi/data/jru` (1.1 GB), checkpoints at `stage2_1113/ckpt/{run07,run10}_s1_final.zip`, T
  tapes at `stage2_1113/t11`. Port exports `mac:~/jru/wt_sapi/port_612`, `port_api612`; venvs `mac:~/jru/venvs/py-rust023*`.
- Linux copy: `~/.cache/jru_score_api/oracle612` (1.2 GB, `MANIFEST.sha256`), recordings in `~/.cache/jru_score_api/runs/`.
  The Linux recordings were stopped and are not evidence (`build.md:34-35`).
- Speed rows and the traj_split output: `SAB/speed_a5_mac/speed.jsonl`, `SAB/speed_a5_mac/traj_split_run07.jsonl`
  (20 split games vs 42404f6; e.g. 780004 step 44: same obs, different mask hash).

## 2. Stage 1-3 equality gates (42404f6 vs Rust)

| Gate | What is compared | Seeds / data | Evidence |
|---|---|---|---|
| Stage 1 obs lockstep (`tests/test_rs_obs_compat.py`) | 42404f6's recorded actions replayed on `make_base_env()`; base observation equal on every key, shape, dtype, element until the first table difference (1,054 steps) | Stage 0 walk seeds 700101-700143, 40 steps | `test_rs_obs_compat.py:1-21`, `:89` |
| Stage 1/2 transferred states (same file) | 2,251 converted 42404f6 states installed in a Rust env; observation equal on every key, with `ObsCompat.installed(record)` | `JRU_OBS_CASES` | `stage2.md:139-141` (decision 14, superseded to 2,251/2,251) |
| Stage 1 T (`test_rs_p1_replay.py`) | per gated step: table, RunWrapper and base masks, PCG64 table generator state, phase, reward, flags, `run/*` info, base observation every element (with excused columns) | P1 710001-710030, deep 710031-710060, tapes3 710061-710090 | `test_rs_p1_replay.py:1-18` |
| Stage 2 A (golden walks, discard menu) | per-state `hand_summary`, menus, per-combo fields; discard menu every key and intermediate | 751001-751120, injected 751201-751204 | `stage2.md:225-226` |
| Stage 2 T (`test_rs_t2_replay.py`, `t11_rs.py`) | per gated step: masks, table generator, phase, every observation key bit for bit (float32 bytes), reward, flags, `run/*` and `score/*` info | 120 tapes, 760001-760030 | `t11_rs.py:1-21`; `stage2.md:230` |
| Stage 2 C (`c12_run.py`) | in play, Rust only: score check counters (`mismatch_unexplained` 0), dead ends, refusals | 761001-761300 | `stage2.md:229` |
| Stage 3 A (builders A and B) | shop decisions, BoardSequence, lookahead nodes, shop rows bit-equal to 42404f6's regenerated data | 790001-799999; `upgrade:.../stage3/regen/MANIFEST.json` (467 files), `MANIFEST_A.json` (131), `MANIFEST_B.json` (273, 793001-793999) | `upgrade:.../stage3.md:66-131` |

Other notes:
- The 42404f6-side data were made by the frozen checkout (`py-42404f6`); the regeneration scripts are
  `upgrade:.../stage3/regen/*_py.py`, run on the Mac by `run_mac.sh`.
- `tests/test_rs_harness.py` tests the T harness itself; `test_rs_run_wrapper.py` covers masks M1-M5, rewards and
  terminals R1-R7, and cache rules K1-K2 on native Rust games from 710001 up.
- `tests/test_rs_score_api.py` (this branch only): API route equals dict route field for field on the 2.3 fixtures and
  2.1 golden states, with negative controls; skipped on the official wheel (`:1-30`).
- Stage 2 decision 18 and `obs_compat` mean the current Rust route already writes back some 42404f6 values
  (`hide_in_base_obs` column 232, the `REBUILT_COLS` out-of-round timing columns, the [21] reroll rule;
  `scripts/obs_compat.py:1-40`). A native observation has to reproduce these compat measures, not 0.2.3's own encoder.

## 3. Per-step trace for the run07 / run10 envs: what exists and what is missing

Closest existing tools:
1. `scorer_tap.py` via `oracle_record.sh` part C: 300 games each, run07 and run10 envs, driver B and checkpoint driver
   D; per step action, post-step full-obs sha256, reward, term, trunc; reset obs hash.
2. `traj_split.py`: per game, per step: per-key obs sha256 truncated to 12 hex (**pre-step** obs), mask
   sha256(packbits) 12 hex, action, reward rounded to 9 decimals, term, trunc, info values as `str(v)[:80]` with dict
   and list values dropped (`traj_split.py:51-69`). `--cmp` prints the first differing step per game (`:15-29`).

Gaps a native-route oracle needs filled:
1. **Mask** is not in the tap. traj_split hashes it.
2. **Info** is in neither in usable form. Keys: `action_mask` (array, `compat_env.py:250`), `not_ported`,
   `balatro/*` at episode end (`compat_env.py:251-259`), `run/*` at episode end incl. `run/action_counts`
   (`balatro_wrappers.py:244-250`), `run/dead_end`, `score/last` (`hand_features.py:301`, `:313`). traj_split's
   `str()[:80]` truncation and dict drop lose most of it.
3. **The training env is not covered.** Training uses `train_ppo_baseline.make_env` with `reward_shaping=True`
   (`train_ppo_baseline.py:31-56`, `:335`), prefix `TRAIN<i>` (or with `--seed-in-prefix`), and `max_steps*4` with a
   scripted shop; `evaluate.make_env` uses the default `reward_shaping=False` (`balatro_wrappers.py:94`). The tap's
   reward check is therefore sparse-reward only. Shop envs (`shop_actions`, `ScriptedShopWrapper`) are not in C.
4. **Hooking point.** The tap wraps the instance returned by `evaluate.make_env`. A native factory or a Rust vector
   env would not be tapped. A recorder must take an env object (or a vec env) from either route.
5. **Terminal obs.** traj_split hashes pre-step obs, so the final post-step obs is not hashed; the tap hashes it.
6. **Scorer records.** A native route makes no `Scorer` calls, so `oracle_compare.py` would report every Scorer record
   only-in-A. It needs a record-kind filter (reset/step only) or a dedicated env-step comparator.
7. **Table subsample RNG.** On hands over 8 cards the action table is subsampled with `CompatGymEnv._np_rng`
   (`default_rng(seed)` on seeded reset; the tap's fixed seed otherwise). The native route must reproduce numpy's
   draw sequence or keep that call in Python; the oracle should only use seeded resets.
8. **Seeds.** `traj_split.py:57`, `bench_driver.py:41`, `timer_step.py:80` assert 780001-789999 and start at 780001;
   the native thread must use 785001-789999 (decision 21), so the start and the lower bound change.
9. **Granularity.** One sha256 per step says that a step differs, not which key; traj_split's per-key hashes do.
   Per-key full-length hashes plus mask, reward (repr, not rounded) and canonical info would make a first-difference
   report direct.
10. **Vector env / SB3 path.** `DummyVecEnv`/`SubprocVecEnv` auto-reset and `Monitor` info are not exercised by any
    recorder; if the native route replaces the vec env, that layer needs its own comparison.

Minimal addition (sketch, not a plan): a recorder over `env.reset(seed)` / `env.action_masks()` / `env.step(a)` that
writes per step: seed, step index, action, per-key sha256 of the post-step obs (`key|dtype|shape|bytes`), sha256 of
the mask bytes, reward repr, term, trunc, and a canonical JSON hash of info (arrays by bytes); run on both routes with
the same driver (checkpoint D, sampled, random B) on run07 and run10 stacks, both `reward_shaping` settings, seeds in
785001-789999; compare with a first-difference report per game.

## 4. What "the current Rust route" is

- **`requirements.txt` pins jackdaw 42404f6 (the Python engine)** on `main`, on `jackdaw-rust-upgrade` and on this
  branch (`requirements.txt:9` in all three). The Rust port runs only in separate venvs: Linux
  `~/.cache/jdvenvs/py-rust023` (official 0.2.3 wheel), `py-rust023-local` (local unpatched), `py-rust023-scoreapi`
  (patched `0.2.3+scoreapi.597d581`); Mac `~/jru/venvs/py-rust023`, `py-rust023-sapi-ctl`, `py-rust023-sapi-patched`
  (`speed_mac.sh:21-25`; `score_api/build.md:49-57`).
- **`jackdaw-rust-upgrade`'s `scripts/rust_score.py` has no route switch** (no `BALATRO_SCORE_ROUTE`; grep empty): always
  Stage 2's dict route (`to_dict` + `replace_state`).
- **This branch** (= `jackdaw-score-api` 532ab7a): `BALATRO_SCORE_ROUTE` in {auto, dict, api}, default `auto`
  (`scripts/rust_score.py:87-90`); `auto` takes the API only if `api_available()` (`:132-135`, `:517-519`), so on the
  official wheel it is the dict route. RNG mode default `copy` (`:92`).
- **Branch fork.** This branch lacks Stage 3's `rust_shop_view.py`, `rust_shop_state.py`, `rust_baselines.py` and their
  tests; `jackdaw-rust-upgrade` lacks the API route and `tests/test_rs_score_api.py` (`git diff --stat jackdaw-score-api
  jackdaw-rust-upgrade -- scripts tests`: 16 files, +3,790 / -484). Branch counts: 27 commits on score-api not on
  upgrade, 20 the other way. Which base the native route builds on is a plan question.
- **The first Rust campaign** (`upgrade:.../first_campaign/plan.md`, tip 0717e9e) is an unanswered 8-question plan: Q1
  warm start (shop03 from `runs/shop02_s{1,2,3}/final.zip`, recommended), Q4 engine build (A: official 0.2.3,
  recommended; B: score API wheel). No answers file exists yet, so the training wheel is open. The smoke loaded all
  three shop02 copies on the official wheel with equal spaces (`first_campaign/facts.md:25-58`); the branch's own
  `evaluate.make_env(shop_actions=True)` crashes until step 10 wires `rust_shop_view.ShopActionsWrapper` (`:52-57`).
- `notes/decisions/handoff.md` holds no native-obs or score-route state (grep empty).
- **Compat measures** a native observation must reproduce:
  - `obs_compat` (`scripts/obs_compat.py`): out-of-round timing columns (classes A, B, C, D, H) rebuilt to 42404f6's
    values, the [21] reroll rule, `ObsCompat.installed`.
  - `hide_in_base_obs` column `global[232]` write-back (`stage2.md:205-210`).
  - `PER_FRAME_FIELDS` (`upgrade:scripts/rust_shop_view.py:100-104`): Swashbuckler `mult`, Stencil and Throwback
    `x_mult` restored to 42404f6's value **in the shop rows only**. The base `obs["joker"]` columns 10-11 are not yet
    fixed: a step-10 check, unbuilt (`upgrade:.../stage3.md:124-128`; `first_campaign/facts.md:59-63`).
  - `SHORT_NODE_FIX` (lookahead nodes only, `stage3.md:115-116`).
  - Open: 780004 step 44, same obs with a different mask on 42404f6 vs Rust (A9 keeps it as a step-10 check).

## 5. Seed ranges

| Range | Owner / use | Native thread |
|---|---|---|
| 100000-100299 | evaluation panel | forbidden |
| 200000-200029 | pilot | forbidden |
| 700101-700143 | Stage 0 walks (obs lockstep) | reuse as recorded inputs only |
| 710001-710090 | Stage 1 P1 / deep / tapes3 tapes; native tests from 710001 | reuse only |
| 720001-720400 | Stage 2 helper probes (`stage2.md:59`) | no |
| 750001-750015 | coordinator probe (`stage2.md:87`) | no |
| 751001-751204 | Stage 2 A walks and injected states | reuse only |
| 760001-760030 (block 760001-769999) | Stage 2 T tapes; speed13 762001+ (`check_seeds_1113.py:1-5`) | reuse only |
| 761001-761300 | Stage 2 C (the oracle's C part) | reuse only (`--reuse`) |
| 780001-784999 | score API thread (decision 21) | forbidden |
| **785001-789999** | **native observation thread** (decision 21) | ours |
| 790001-799999 | Stage 3 (790001-790035 cost, 790301-792999 regen, 793001-793999 builder B, 794xxx fixtures, 795001+ re-seeded tests, 796001-796010 first-campaign smoke) | forbidden |

Replaying the oracle's own recorded inputs (T tapes, C seeds 761001-761300) is a reuse, not new games, as the score API
thread did (`score_api/build.md:189-194`).
