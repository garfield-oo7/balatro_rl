# Native observation (decision 21): build report

10 Nov 2026, branch `rust-native-obs`. Plan: `plan.md` (section 10 = amendments after Sol r1; Sol r2 AGREE). Facts:
`facts.md`. Pieces: `pieces/{A,B,C,D,E,O,F,S}.md` (each built by an Opus 5.5 sub-agent in its own worktree, merged
here). Evidence files: `build/results/`. Mac only; every job through the 4-slot queue `~/jru/native_obs/q.sh`.

## What exists

- `native/`: crate `balatro_native` (PyO3 0.30.1, abi3-py312, Rust 1.98.1, jackdaw's release profile, system
  allocator), path dependency on jackdaw `cb107f4` (v0.2.3 + score API 597d581) via `native/fetch_jackdaw.sh`. No
  jackdaw edit, no upstream change.
- `scripts/native_env.py`: `make_native_env(seed_prefix, honest_menu, discard_menu, actions, max_steps, shop_actions,
  shop_cap)`, a `gymnasium.Env` whose spaces equal the Python stack's (run07, run10, shop02/shop03).
- `scripts/native_vec_env.py`: `NativeVecEnv` / `make_native_vec_env(n_envs, seed_prefix, ...)`, an SB3 `VecEnv`
  stepping N native envs in Rust threads with the GIL released; SB3's autoreset, `terminal_observation`,
  `TimeLimit.truncated`, `seed`, attribute protocol, `action_masks`; every returned array freshly allocated.
- The whole per-step path is Rust: engine step (transactional), encoder v1, ObsCompat and the [232] fix, the project's
  action table (numpy PCG64 + `choice` ported) and masks, the honest what-if boards, summary and menus, run10's
  discard menu (crc32 seed, draws), RunWrapper reward and info, the score check, the shop rows with
  `PER_FRAME_FIELDS`. Python only converts the returned buffers to numpy and the info to Python objects.

## Proof (native vs the current Python-over-Rust route; every recorded field)

Recorder `build/record_steps.py`, comparator `build/compare_steps.py`: per step every observation key (sha256 of
key|dtype|shape|bytes; raw arrays on a sample), `action_masks()`, the action table, the action, reward repr,
term, trunc, typed info, exceptions, resolved game seeds, and the carried state (game seed, episode and step counters,
full PCG64 state with the buffered u32, discard memo, RunWrapper fields, score counters). Negative controls: 10 of 10
deliberate corruptions (float bit, obs key, mask, table, info, reward, term, seed, exception, RNG state) fail.

| Gate | Run | Games | Steps | Differences |
|---|---|---|---|---|
| Reference sanity | Python dict route (official wheel) vs API route (patched wheel), run07_s1 / run10_s1 ckpt | 600 | 46,496 | 0 |
| G1 pieces | each piece on 3,688 fixture records (+ injected states vs Python: C 3,995, E 8, O 447, S 2,204 records) | | | 0 |
| G3 | native vs Python, run07_s1 / run10_s1 deterministic, seeds 785001-785300 | 600 | 46,496 | 0 |
| G3 sampled | same, sampled policy, 785301-785600 | 600 | 39,750 | 0 |
| G8 | training factory (`TRAIN7x3`, shaped reward), chains of 1 seeded + 3 unseeded resets, 785601-785650 | 400 | 26,620 | 0 |
| G9 natural | sampled, run07 786001-787000, run10 788001-789000 | 2,000 | 134,744 | 0 |
| G9 wins | shop03 env (S), shop02_s1-s3 deterministic, the 7 wins found in 787601-787999 | 7 | | 0 |
| G9 cap / dead end | random driver with out-of-table actions, caps 40 and 8, 789001-789400 | 1,600 | 14,522 | 0 |
| S end to end | shop03 env vs the 9a990be reference (jackdaw-rust-upgrade), shop02_s1, 787101-787400; plus chained resets | 310 | 35,195 | 0 |
| G4 | NativeVecEnv vs DummyVecEnv of native envs (n 1/8, A 500/640, threads 1/3/8, caps 6/60; shop03 too) and vs DummyVecEnv of the Python stack (n 4) | | 36,720 + 2,880 + shop03 | 0 |
| G2 | run07_s1, run10_s1 load and predict on NativeEnv/NativeVecEnv; shop02_s1-s3 on the shop03 env | | | spaces equal, same actions |
| G7 | one real MaskablePPO rollout + update, Python stack vs native: rollout buffer and parameters | | | bit-equal |
| G5 | crate tests and `pytest tests/test_native_*.py` (59 passed) | | | pass |

G9 branches with passing whole-stack steps (counts in `build/results/g9_report_natural.json`, wins and cap files): all
cards face down (189 steps), face-down in play (4,115), The House, Mark, Fish, Wheel, Hook, Tooth, Cerulean Bell (12,
in the wins), every chance joker (8 Ball, Bloodstone, Business Card, Misprint, Reserved Parking, Space Joker), Lucky
and Glass cards, non-deterministic boards (18,954), 9+ card hands (rows dropped; per-type subsample 10,215), whole-table
subsample at 500 (213), more than 5 jokers (110), discard menu drawn (32,759), score checks (50,162), win (7), loss,
step cap (598), term and trunc together (89), dead end (87).

**Branches with piece-level evidence only** (the piece's injected states recorded from the real Python code; no
whole-stack natural instance found): Aura with and without editions, the idle-only mask fallback and Bell filtering
after it, whole-table subsample at 640 (E); face-down debuffed share in `global[232]` (O, 41 cases); dict-route
stream search on face-down Oops! All 6s boards (C, 1,440 searches); the discard menu's short and empty deck gates (D:
not found anywhere). **Not exercised: NotPorted.** jackdaw 0.2.3 raises it only for an unknown tag or joker key
(`jackdaw-core/src/tags.rs:172,196,262,290`, `joker/mod.rs:172,338`); no recorded step in any gate hit it; the native
path mirrors `balatro_env.py:215-248` and A's transactional step. Vetoed is unreachable (no LiveAdapter).

## Speed (Mac, `build/speed_native_mac.sh`, 10,000 steps x 3 repeats, arms interleaved, one process; load 6-7 from other threads)

| Env | Arm | Steps/s with policy (median, min-max) | Env only | Trajectory |
|---|---|---|---|---|
| run07_s1 | 42404f6 (Python engine) | 1,137 (1,125-1,139) | 1,491 | own |
| run07_s1 | Python stack, Rust + score API | 660 (657-671) | 776 | 287788b7… |
| run07_s1 | **native** | **4,301 (4,227-4,351)** | **17,818** | 287788b7… |
| run10_s1 | 42404f6 | 188 (187-189) | 197 | own |
| run10_s1 | Python stack, Rust + score API | 257 (256-258) | 275 | 35efa031… |
| run10_s1 | **native** | **2,342 (2,333-2,347)** | **4,400** | 35efa031… |

Native vs 42404f6: run07 3.8x with the policy (12x env only), run10 12.5x (22x). With the policy in the loop the
single-env step is now dominated by `predict` (run07: about 0.17 ms of 0.23 ms). Vector env (piece F, one run each,
policy in the loop): NativeVecEnv(8) about 14,300 steps/s run07 and 6,200 run10, against 2,160 and 655 for
SubprocVecEnv(8) of the Python stack; 4 threads as fast as 8 (one slow env per vector step; allocator contention).
Training throughput also pays the PPO update, which this work does not change; not measured here.

## Known differences and limits

- `NativeVecEnv` on an env error: every env has stepped before the lowest failing index's error is raised;
  `DummyVecEnv` stops at the failing env. Training never sends illegal actions.
- Allocator: system allocator. mimalloc v3 in both our module and `jackdaw._core` crashes a process that loads both
  (macOS TLS slots; A.md section 6); mimalloc v2 is an opt-in feature, 10-27% faster at 1-4 threads (F.md).
- Score fields are i128: a score of 2^127 or more errors where Python would continue (unreachable at White Stake).
- G6 (Linux libm, run07 and run10) not run: no Linux runs are allowed now; a precondition before Linux trains on
  the native route.
- The shop reference is jackdaw-rust-upgrade 9a990be (dict route for the hand-play keys, equal to the API route on
  every step). Items (d) and (e) of the first campaign changed nothing (coordinator, 10 Nov).
- Not integrated into `train_ppo_baseline.py`/`evaluate.py` (a separate, small change: a `--native` flag choosing
  `make_native_vec_env`); not done here.
