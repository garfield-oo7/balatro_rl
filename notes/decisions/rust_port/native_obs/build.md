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
full PCG64 state with the buffered u32, discard memo, RunWrapper fields, score counters). Round 1 negative controls:
10 of 10 deliberate corruptions (float bit, obs key, mask, table, info, reward, term, seed, exception, RNG state) fail.
The table below is round 1 (binary before W1-W3); round 2, on the accepted binary, is in the next section.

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
| S end to end | shop03 env vs the 9a990be reference (jackdaw-rust-upgrade), shop02_s1, 787101-787400; plus chained resets | 330 | 35,195 | 0 |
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

## Round 2 (after Sol build review r1, `advisor/sol_build_r1.md`)

Fixes: W1 (recorder format 2 with the full carried state before and after every step, typed values, exception state,
the `--seq` G8 driver, a hardened comparator; `pieces/W1.md`), W2 (exact Python integers on the score path, `PyInt`;
`pieces/W2.md`), W3 (the G9 whole-stack harness `build/inject_steps.py`; `pieces/W3.md`), 13f7e7a (a non-finite ante
raises instead of panicking), e767d44 (`RunWrapperState` defaults `_max_ante` to 1 as `RunWrapper.__init__`; the
comparator no longer excludes it).

**Final acceptance run** (`build/results/round2/final/`, script `final_run.sh`): source native-wire e767d44, module
sha256 `85ddeed42a620530bb70de89073d05e611d19b2b48c5d6e54b8a033434234e3f`, one build, all lanes on that binary.
Merging jackdaw-rust-upgrade 6ffe355 afterwards (75a8149) changed nothing under `native/`.

| Lane | Result |
|---|---|
| cargo test (crate) | 54 passed, 0 failed |
| `pytest tests/test_native_*.py` | 64 passed, 0 skipped |
| G3, three routes (dict, API, native) pairwise, run07_s1 / run10_s1 | 23,347 + 23,149 steps per pair, 0 games differing |
| G8, `--seq` chains, run07 / run10 / shop03, workers 0-3, three routes pairwise | 46,078 steps per pair (run07 12,754, run10 11,816, shop03 21,508), 0 games differing |
| Comparator controls | 19 of 19 negative controls fail; the positive control (`inject_exc`) passes. W1's 20th control (`ctl_format1`, refusing a format-1 file, in `round2/`) needs a format-1 recording and was not part of this run |
| W3 injected cases (`inject_steps.py --cases all`) | 33 distinct cases, all PASS, 297 records compared (`final/w3/out/final/cases_all.json`: provenance names module `85ddeed4…` and e767d44; the log prints each result twice) |
| W3 natural lockstep, shop03 ckpt shop02_s1, 789130, 20 games | 2,126 steps, PASS (`final/w3/out/natural/`, same provenance) (W3's other 4 natural runs, `round2/g9/`, ran on the W3 build, not on 85ddeed4) |
| G9 wins, the 7 shop03 wins | 1,090 steps, 0 differing |
| G9 cap / dead end, run07 / run10, caps 8 and 40 | 14,522 steps, 0 differing |
| G7-style `--native` wiring check (shop03 warm start from shop02_s1, one rollout + update, `train_ppo_baseline.py` `--subproc` vs `--native`), from a git clone of native-wire d1977ed | 27/27 tensors and the Adam state bit-equal; 26 changed by the update; manifest: module `85ddeed4…`, repo d1977ed, `native/` tree 12dde6f (= e767d44's), not dirty, jackdaw cb107f4 (`final/wire2/`) |
| G5, the whole existing suite | see below |

W3's harness returned 0 even with a DIFF or ERROR result (Sol build r2 finding 3), so `final/STATUS`'s `lane3 inject
rc=0` alone did not certify W3; the result JSONs above do. The harness now exits 1 unless every case returns its
expected result (PASS; DIFF for the negative control `negctl_inline_dollars`). Check on 85ddeed4
(`final/w3/failclosed/rc.txt`): the negative control in the default mode exits 0 (DIFF as expected), the same with
`--expect pass` exits 1, and a real case (`memo_zero`) exits 0. The logs are committed with `git add -f` (`.gitignore`
excludes `*.log`).

**G5.** The whole suite cannot load on the Rust wheel: 17 modules import the pure-Python engine
(`jackdaw.engine.card`, `.blind`, `.card_factory`). The same 17 fail on jackdaw-rust-upgrade. So G5 is a comparison:
`pytest --continue-on-collection-errors tests` in the same venv on native-wire and on jackdaw-rust-upgrade 6ffe355
(2 h 26 min each). native-wire e767d44: 35 failed, 710 passed, 19 skipped; 6ffe355: 34 failed, 659 passed, 12 skipped.
The failing tests differ in three: `test_rs_lookahead` (two tests) fails only on e767d44, because native-wire was
branched before jackdaw-rust-upgrade's API-route lookahead fix (2bd4fba); `test_lane_fails_closed_when_a_required_milestone_is_missing`
exists only on 6ffe355. After merging 6ffe355 into native-wire (75a8149), the only code outside `native/` and the
`test_native_*` files that differs from 6ffe355 is `train_ppo_baseline.py` (the `--native` flag) and `.gitignore`.
On the merged tree, in the same venv, the 3 differing tests plus every module that imports the trainer or the native
env (`test_rs_lookahead`, `test_rs_first_campaign`, `test_machine_and_launch`, `test_rs_discard_recipe`,
`test_rs_scripts`, `test_run10_recipe`, `test_run09_flags`, `test_shop02`, `test_wrapper_terminals`,
`test_shop_in_loop`, and on native-wire `test_native_*`): **the same 8 failures and collection errors on 75a8149 and
6ffe355** (5 `test_rs_first_campaign` tests that need the official wheel or a git checkout, 3 modules that import the
Python engine); `test_rs_lookahead` passes. The 7 extra skips on 75a8149 are `test_native_*` tests that need
`NOBS_FX_DIR` / `NOBS_E_CKPT_DIR`, set in the native lane above (64 passed, 0 skipped). Logs: `final/g5_*.log`,
`final/g5b_*.log`.

**The merged lookahead fix (2bd4fba) does not reach the env.** It adds one exit to `rust_score.Scorer._init_api`
(`getattr(g, "dict_only", False)`, `scripts/rust_score.py:590`). Only `rust_baselines._NodeGame` carries `dict_only`
(`scripts/rust_baselines.py:123,131`), built by the scripted lookahead player (`rust_baselines`, `rust_scripted_shop`);
the env's observation path passes the live jackdaw `Game`, which has no such attribute. The Python reference the
equality lanes recorded is therefore unchanged by the merge.

**Branches.** Bell filtering after the idle-only mask fallback: no observation exists, because the fallback in hand play
needs `hands_left == 0`, and there both routes raise the same `IllegalActionError` at the refresh (W3 case
`idle_only_fallback_bell`, 3 records). With an empty hand the Bell has no forced card (`idle_only_fallback_bell_empty_hand`,
PASS). NotPorted: unreachable on this jackdaw; all 150 jokers and 24 tags are ported (`tests/W3_not_ported.rs`).
Vetoed: unreachable (no LiveAdapter).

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
- **Dict-route face-down guards (owner question Q11: answered A, accept, 10 Nov).** On face-down hands the dict route raises
  `BoundsRouteError` from `_check_rolls` / `_kept_in_round`; the native route, like the API route, has no such guard.
  No gate step reached them. Options: A accept (recommended), B port the two checks. Sent to the coordinator.
- **Manifest provenance from a copied tree.** `repo_commit` and `native_tree` are read with git; the first wiring check
  ran from a `git archive` copy and recorded them as null; the round-2 check from a git clone records both. The
  campaign lane (`shop03_mac_lanes.sh`, NATIVE=1) runs from a mirror copy, so its manifests would hold null: either
  launch from a git checkout or have the mirror write a sidecar the trainer reads (coordinator's decision). The module
  sha256 is recorded either way, and this report maps `85ddeed4…` to e767d44.
- `pieces/C.md` describes the i128 score bound before W2; W2 replaced it with `PyInt` (no bound).
- G6 (Linux libm, run07 and run10) not run: no Linux runs are allowed now; a precondition before Linux trains on
  the native route.
- The shop reference is jackdaw-rust-upgrade 9a990be (dict route for the hand-play keys, equal to the API route on
  every step). Items (d) and (e) of the first campaign changed nothing (coordinator, 10 Nov).
- Integrated into `train_ppo_baseline.py` only (`--native`, branch native-wire); `evaluate.py` has no native route.

## Campaign module (after the merge, 10 Nov)

jackdaw-rust-upgrade 7b436e5 merged native-wire 4f2beff; its `native/` tree is 12dde6fc, the accepted build's. One build
from a git clone of 7b436e5 (from a bundle, clean) with the same recipe, into `~/jru/native_obs/campaign/venv`
(`build/results/campaign_module/build.sh`, `STATUS`): module sha256
`c25bdbf64279fcc49a1dde7e916b897f9662ad02d405bc7a24252e8e2e4dddf7`, jackdaw `_core` 1daf7510… (the same file), jackdaw
source cb107f4. The build is not byte-reproducible: same tree, same toolchain, a different digest (the two `.so` files
have identical strings and differ by 16 bytes in size; probably macOS build metadata, not investigated further). So the
new binary got a spot check against the accepted run's API-route recordings, same comparator (`campaign_module/spot/`):

| Run | Steps | Games differing |
|---|---|---|
| G3 run07_s1, 785001-785300 | 23,347 | 0 |
| G3 run10_s1, 785001-785300 | 23,149 | 0 |
| G8 run10 worker 0 (`--seq 3`) | 2,207 | 0 |
| G8 shop03 worker 0 (`--seq 3`) | 6,053 | 0 |

Every recording's provenance names `c25bdbf6…`. Map: `85ddeed4…` = e767d44 (acceptance), `c25bdbf6…` = 7b436e5 (campaign);
both from native/ tree 12dde6fc.

## jackdaw 0.2.4 (PRs #47 and #48 on TylerFlar/jackdaw-balatro, 10 Nov)

The crate is pinned to cb107f4 (`native/fetch_jackdaw.sh` refuses any other commit), so neither PR changes this build.
If the project moves to 0.2.4: the engine diff cb107f4..v0.2.4 (`crates/jackdaw-core`, `crates/jackdaw-env`) is comments,
a refactor of `DeckTemplate::made_with` with the same result, and two pool/vector changes; the analysis API (#46) equals
our 597d581. No rule or observation change ("a seed plays the same run").
- #47 `replace_state` keeps the roll bound (`crates/jackdaw-py/src/lib.rs`, the Python binding only). Neither our crate
  (`bounds.rs:126-129` replace_state on the base board, `:180-183` the bound on its clones) nor the Python reference
  (`scripts/rust_score.py:622-628`) calls `replace_state` on a board with a bound set, so the fix changes no value here.
- #48 pool: an idle worker that joined a job while spinning kept the wakeup and spun a second time before it slept.
  `native/crates/balatro_native/src/pool.rs` is a copy of jackdaw's pool at cb107f4 and has the same behaviour: idle
  CPU only (a core held about one spin longer after each job), no effect on any output. Porting the fix
  (`thread::park_timeout(Duration::ZERO)` before the last poll) changes the binary, so it waits for a moment when a new
  module sha and spot check are acceptable (not during a campaign).
- #48 `num_threads=0` reads `RAYON_NUM_THREADS`: jackdaw's own VectorEnv only; NativeVecEnv takes an explicit thread count.
