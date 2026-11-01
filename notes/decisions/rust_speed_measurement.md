# How fast would the Rust jackdaw (0.2.2, a9604a6) be for us? Measured on the Linux box, 31 Oct 2026

JOB 2 of the jackdaw-upgrade thread (owner approval 31 Oct). Measurement only: no port, no project-code change.
Decision log: `notes/decisions/jackdaw_upgrade_campaign.tsv`. Raw outputs: `logs/jdu/` in the worktree
(`jackdaw-42404f6`, git-ignored); benchmark scripts: `~/.cache/jdrust/bench/` (copied into section 8).
Status: revised after the Sol check (round 1, `jackdaw-upgrade-sol-rust-r1`; section 9 lists what changed), for the Fable advisor.

## 1. Machine, builds, conditions
- AMD Ryzen 7 5825U (laptop, 8 cores / 16 threads, max 4.55 GHz), governor `powersave`, 14.5 GB. Upstream's figures
  are from a Ryzen 9 9950X3D desktop on Windows.
- Box idle: no ft01 unit (ft01-eval1M ended 12:00Z), our queue alone (`jdu-queue`), 1-minute load 0.9 at the start.
  Single-process timings pinned with `taskset -c 3`. Each micro-benchmark: 200 warm-up calls, then 5 repeats of n
  calls; best and median reported; timer floor about 0.035 us.
- Rust: rustup toolchain 1.98.1 (from `rust-toolchain.toml`); fresh clone of the source at a9604a6 in
  `~/.cache/jdrust/src`; `cargo test --release` build 30 s; editable maturin release build 34 s (venv
  `py-rust022src`); release wheel `jackdaw-0.2.2-cp312-abi3-manylinux_2_28_x86_64.whl` (sha256 42d24339...a7ae47 =
  GitHub's digest) in venv `py-rust022`. Wheel and local build agree within 2.5 us per call (section 3).
- Python 0.1 engines: venvs `py-ca0c061` and `py-42404f6` (same 43 packages; jackdaw commit differs).

## 2. Engine only (upstream's `perf.rs`, Rust, no Python)
`cargo test --release -p jackdaw-core --test perf -- --ignored --nocapture`, pinned, run twice (`cargo_perf_{1,2}.log`).

| Operation | This box (us) | Upstream table (us) |
|---|---|---|
| new run | 8.44 | 4 |
| clone | 0.91 | 0.3 |
| play 5 cards, no jokers | 2.37 | 1.0 |
| play 5 cards, 5 jokers | 5.24 | 2.1 |
| cash out + shop | 4.40 | 2.2 |
| open booster | 3.07 | 1.7 |
| reroll | 2.09 | 1.1 |
| RNG draw | 0.088 | 0.05 |

Run 1 shown; run 2 is 0.5-8% faster (play 5 cards, 5 jokers 4.99 us; clone 0.83 us). About 2-3x upstream's numbers;
the laptop CPU and governor are the likely reason (not isolated).

## 3. Through Python: the same board in both engines
Board: Red Deck, stake 1, first blind, upstream perf.rs's five jokers (Joker, Greedy, Lusty, Wrathful, Gluttonous), hand
H_A H_K H_Q H_J H_9 S_2 D_5 C_7 (`board.py`). Both engines score it the same: flush 1,955, pair 128, high card 128.
With Bloodstone in place of Gluttonous the totals differ (3,782 vs 3,081): an RNG joker, Python's shop C rolls an
independent RNG (`set_rng_mode("independent")`), Rust's `preview_play` the copy's real one.
Python: shop C's exact path, `pure_score.Scorer(gs, hand)` then `total(combo)` (= `pickle.loads` + `score_hand`).
Rust: `Game.clone()`, `Game.preview_play(indices)` (clone + the real play). Two runs each (`micro_*_{1,2}.json`).

| Operation, 5 jokers, best of 5 (us) | Python ca0c061 | Python 42404f6 | Rust wheel | Rust local build |
|---|---|---|---|---|
| copy (Python `pickle.loads` / Rust `clone`) | 72.6-76.2 | 70.5-72.4 | 1.55-1.73 | 1.61-1.69 |
| score a flush, copy included (`total` / `preview_play`) | 647-715 | 310-316 | 26.6-28.9 | 29.1-30.5 |
| score two cards, A + 2 (a high card) | 509-554 | 240-249 | 19.8-21.3 | 20.1-21.2 |
| score one high card | 540-561 | 250-261 | 19.3-21.0 | 19.5-21.3 |
| lower/upper bounds of a flush (`Scorer.bounds`) | 646-768 | 314-323 | **no API** | **no API** |
| bounds, Bloodstone board | 1,338-1,371 | 652-667 | **no API** | **no API** |
| freeze the state (`Scorer()`) | 59-62 | 55-56 | n/a | n/a |

Per scored hand on this board: Rust through Python is **about 11x** Python 42404f6 and **about 24x** Python ca0c061.
The two sides do comparable but not identical work (Python: thaw the scoring inputs + `score_hand`; Rust: clone, encode
the action, a whole real play, build the `Score`). The Python-facing `preview_play` (about 27 us) costs much more than
upstream's engine benchmark (5.2 us play + 0.9 us clone, a different hand, a non-winning play, `clone_from` subtracted);
that difference is not decomposed. Note 42404f6 itself scores about **2.1x faster** than ca0c061 (upstream PR #28).

### What a hypothetical state costs in Rust (shop C and the lookahead need one per sampled hand)
Measured with the replay unit paused (`systemctl --user kill -s STOP jdu-queue`), pinned, n = 300
(`micro_rs_state_paused.json`):

| Operation (us, best / median) | Rust 0.2.2 |
|---|---|
| `to_dict()` | 1,506 / 1,519 |
| `Game.from_dict(snapshot)` | 1,833 / 1,839 |
| `clone()` + `replace_state(snapshot)` | 1,822 / 1,839 |
| swap in a different 8-card hand, fresh export each time (to_dict, edit, clone, replace_state) | 3,455 / 3,461 |
| **swap a hand into a snapshot exported once per board** (edit, clone, replace_state) | **about 1,840** (clone + replace_state 1,822 / 1,839, plus a list edit) |
| the same through the private `g._g.replace_state(serialized)` (Sol, indicative, beside the replay) | 1,297 / 1,406 |
| clone + add one joker (`debug_add`) | 4.2 / 4.2 |
| a fresh board: GameBuilder, select blind, five jokers, build | 32 / 32 |

No public call sets the hand directly: the setup operations are `force_boss`, `action`, `add`, `set`
(`crates/jackdaw-core/src/debug.rs:322-380`), and `add` during a round puts the card into the hand beside the dealt
ones (`builder.py:73-84`), so held-card effects would see the wrong hand. Python 0.1 sets a hand by list assignment.

## 4. Env layer, steps/s (random legal actions, one process, no network; `env_only.jsonl`)

| Env | Python ca0c061 | Python 42404f6 | Rust 0.2.2 |
|---|---|---|---|
| plain env (our `make_env`; Rust: its `BalatroGymnasiumEnv`), same loop, median of 3 | 1,800 | 2,269 | 25,214 (24,633-25,217) |
| run07 recipe env (honest menu) | 721 | 813 | not portable without the port |
| run10 recipe env (discard menu, 640 actions) | 104 | 112 | not portable without the port |
| upstream `pytest -m benchmark`, Rust `BalatroGymnasiumEnv` / `BalatroEnvironment` | | | 68,306 / 60,118 |
| upstream, unpinned (all 8 cores), 3 runs: `BalatroGymnasiumEnv` / `BalatroEnvironment` (`vector_unpinned.log`) | | | 91,404 / 80,476 / 89,526; 80,436 / 72,557 / 81,557 |
| upstream, Rust `BalatroVectorEnv` (8 threads, 256 envs), unpinned, 3 runs (`vector_unpinned.log`; the first run, pinned to one core, was invalid) | | | 443,607 / 363,229 / 449,775 |

The vector env uses all 8 cores; the single-env rows use one, so the vector row is about 5x one core's figure, not
an engine speedup. Our loop calls `np.flatnonzero` and `rng.choice` per step; upstream's loop is leaner, hence 25k vs 68k. Random play ends
an episode in about 9 steps, so these are early-game numbers.

## 5. Through our wrapper and the PPO loop (measured, Python 0.1 only)
- run07 recipe, `train_ppo_baseline.py --timesteps 20480 --n-envs 8 --subproc --honest-menu`, 3 interleaved runs
  (`ppo_run07.txt`): ca0c061 786 / 859 / 872, 42404f6 880 / 899 / 993 steps/s including training. Median +5%.
- ft01-style fine-tune (gapw01_s1 clone, shop C in the loop, pool 4, discard menu, 640 actions), 4,096 steps, one run
  each (`ppo_ft01.txt`): ca0c061 25, 42404f6 32 steps/s (+28%; one run each, not a range).
- The lookahead with shop C, panel seed 100000, the whole game (62 decisions; `lookahead_count_*.json`): player time
  per decision ca0c061 2.65 s, 42404f6 1.41 s. The counter there was global (shop C's scorings included); scoped
  counts (`count_states.py`, 42404f6, seeds 100000-100002; counts do not depend on load):

  | seed | decisions | lookahead: states / decision | lookahead: scorings / decision | scorings per state, lookahead / shop C |
  |---|---|---|---|---|
  | 100000 | 62 | 902 | 4,432 | 4.91 / 4.33 |
  | 100001 | 37 | 1,790 | 8,087 | 4.52 / 4.39 |
  | 100002 | 79 | 1,022 | 4,836 | 4.73 / 4.48 |

  On seed 100000 the lookahead's own scorings take about 88% of its player time (77.0 of 87.3 s on 42404f6, the
  global scoring time scaled by the lookahead's share of calls, 274,794 of 285,474). (The step-0 panel average, 6.5 s
  per decision on ca0c061, covers longer games with more jokers.)

## 6. Estimates for us (labelled: measured inputs, modelled result)
Overall speedup = 1 / ((1 - p) + p / s), p = share of time in the part that gets faster, s = its speedup. Ceiling = the
same with s infinite.

All of section 6 is modelled from measured parts; none of it is a measured end-to-end Rust run (that needs the port).

### 6.1 run07 recipe PPO (8 envs): about 1.6x, with about 2x as the ceiling while SB3's loop stays as it is
Time per agent step at 899 steps/s (42404f6) = 1.11 ms. From the speed audit's breakdown (`linux_dev_box_audit.md`,
"Speed audit"): policy forward 0.09 + action-mask round trip 0.04 + SB3 bookkeeping 0.19 + PPO update 0.24 = **0.56 ms
that no engine touches**. The other 0.55 ms is the env round trip (the slowest of 8 workers each vector step).
- Ceiling with SB3's subprocess loop kept (env free): 1 / 0.56 ms = **about 1,760-1,800 steps/s, about 2.0x**. It
  is a ceiling for this structure, not for Rust: the audit predates today's runs, and Rust's own `BalatroVectorEnv`
  (threads, batched observations and masks, no subprocess pipes) could cut the mask round trip and some bookkeeping,
  if SB3 were adapted to it and our menus and shop ran inside it.
- Realistic, if the honest menu could be ported: the run07 env step is 1.23 ms on one core, of which the plain env
  0.44 ms (Rust: 0.04) and our honest-menu features 0.79 ms (mostly scoring, 11x faster through Python if a bounds API
  existed: 0.04 + 0.79 / 11 = about 0.11 ms, plus feature code that is not scoring, so about 0.2 ms). The round trip
  then shrinks to about 0.1 ms per agent step (an assumption): **about 1,500 steps/s, 1.6-1.7x** over 42404f6, a
  provisional scenario.
- The rest of the gain would have to come from SB3 itself (bookkeeping, update), which Rust does not touch.

### 6.2 ft01-style fine-tune (shop C in the loop): slower than Python with today's API; 4x with two new upstream calls
Profile (ft01_facts.md section 6, ca0c061, one env, 1,024 steps; the raw profile file is gone, so the caller split is
as recorded): learn 172 s = shop C 136.1 + discard menu 22.2 + slot head 5.0 + PPO update 7.6 + rest 1.1. Shop C scores
228k hands at 4.33-4.48 scorings per frozen hand (measured inside shop C, table above; 4.34 over random hands), so
**about 52,000 hypothetical hands**, each needing its own state.
- On 42404f6 (scoring 2.1x faster): shop C about 65 s, discard menu about 11 s, total about 90 s (profile-derived;
  the measured lane smoke gained 1.28x, not 1.9x: other limits in the 8-env, pool-4 setting).
- **Rust with today's public API** (snapshot exported once per board, then clone + replace_state per hand, 1.84 ms):
  52,000 x 1.84 ms = 96 s, plus 228k x 28 us = 6.4 s: shop C about **103 s, slower than Python 42404f6 (about 65 s)**,
  faster than ca0c061 (136 s). Through the private serialized call (about 1.35 ms, indicative): about 77 s, still no
  faster than 42404f6. The discard menu needs lower bounds and an independent RNG: no API.
- **Rust with a cheap "set hand" call and RNG control added upstream (an independent scoring RNG and stand-in RNGs
  for the bounds)** (assume a few us each, like
  `debug_add`; a target, not a demonstrated number): shop C about 6.7 s, discard menu about 1-2 s (22.2 / 2.1 / 11,
  assuming the same scoring speedup), total about 22 s per 1,024 steps: **about 4x over 42404f6 (89 s modelled),
  about 8x over ca0c061**. Ceiling (shop C and discard menu free): 89 / 13.7 = 6.5x. Carrying 4x over to the 8-env,
  pool-4 lane setting (32 steps/s measured on 42404f6) gives about 130 steps/s, the least certain number here.

### 6.3 The lookahead teacher
Per decision on 42404f6, seed 100000: 1.41 s, about 88% of it the lookahead's own scoring (4,432 scorings, 902 frozen
hands; other seeds 1,022-1,790 hands per decision).
- **Today's public API**: 902 x 1.84 ms = 1.66 s + 4,432 x 28 us = 0.12 s + about 0.17 s other: about **1.95 s,
  slower** than 1.41 s (private serialized call: about 1.5 s, about even).
- **With a cheap "set hand" call** (a few us): about 0.3 s, **about 4.5-5x over 42404f6** (about 9x over ca0c061).
  Ceiling (scoring free): 1 / (1 - 0.88) = about 8x. The step-0 panel's 6.5 s (ca0c061; about 3.4 s on 42404f6) would
  become about 0.7 s if one seed's proportions carry over to longer games (not verified).

## 7. What a port would cost, beyond speed (facts file section 8)
- Rust 0.2.x deletes the Python engine modules our code imports (scoring, hand_eval, rng, card, card_factory, game,
  economy, blind, hand_levels, data): `pure_score`, `hand_features`, `honest_view`, `discard_menu`, `scripted_shop`,
  `baselines` (lookahead), `failure_analysis`, `board_matched` and the wrappers would all be rewritten against the
  `Game` object (no `raw_state` dict).
- Missing upstream API for faithful ports: setting a hypothetical hand cheaply (section 3), and scoring with an
  independent RNG and with stand-in RNGs for our lower/upper bounds (`Scorer.bounds`; `preview_play` rolls the copy's
  real RNG, the leak entry 20 removed). Hypothetical jokers, levels and blinds also go through snapshots or
  `debug_add`. Whether upstream would accept such API: unknown.
- These are Red Deck timings; Blue Deck (one more hand) is not measured and stays gated on the owner's 50% rule.
- Different game: action set version 2 (RerollBoss, BuyAndUse, joker reorder, a 10-free-move cap), rule fixes and a
  new sampler, so seeds play different runs. Every trained network meets a new encoding; every panel number (all
  baselines, every recipe, the 11 wins of run07 + C) would be re-measured on the new rules, and no comparison crosses
  the move.

## 8. Commands
```
taskset -c 3 py-<ver>/bin/python -I ~/.cache/jdrust/bench/bench_env.py <worktree> {base|run07|run10|rustgym} N SEED
py-<ver>/bin/python scripts/train_ppo_baseline.py --timesteps 20480 --n-envs 8 --subproc --honest-menu --seed 1 --run-name ...
py-<ver>/bin/python scripts/train_ppo_baseline.py --resume runs/ft01_smoke_src/final.zip --timesteps 4096 --n-envs 8 --seed 1 \
    --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc --shop C --shop-pool 4 --torch-threads 1 --run-name ...
cd ~/.cache/jdrust/src && cargo test --release -p jackdaw-core --test perf -- --ignored --nocapture
cd ~/.cache/jdrust/src && py-rust022src/bin/python -m pytest tests/benchmarks -m benchmark -o addopts="" -s
taskset -c 3 py-<ver>/bin/python -I ~/.cache/jdrust/bench/bench_py.py <worktree>      # Python 0.1 side
taskset -c 3 py-rust022/bin/python -I ~/.cache/jdrust/bench/bench_rs.py                # Rust side
taskset -c 3 py-rust022/bin/python -I ~/.cache/jdrust/bench/bench_rs_state.py          # hypothetical-state costs
taskset -c 3 py-<ver>/bin/python -I ~/.cache/jdrust/bench/count_lookahead.py <worktree> 150
```
The queue that ran them: `logs/jdu_queue.sh` (worktree). The scripts are copied into
`notes/decisions/rust_speed_bench/` so the numbers can be reproduced from the repo.

## 9. What the Sol check changed (round 1)
Agreed and kept: every number in sections 2-5 matches its raw output; the Rust speed advantage per scored hand.
Corrected: run 2 of perf.rs is 0.5-8% faster (not "a few percent"); wheel vs local build within 2.5 us (not 1 us);
"pair" was A + 2, a two-card high card; Rust env median 25,214 (25,217 was the best); "most of the 27 us is the Python
boundary" withdrawn (not decomposed); 3.46 ms is not the cheapest public route: a snapshot exported once per board
gives about 1.84 ms (Sol also found a private serialized route, about 1.35 ms, indicative); the lookahead counter
counted shop C's scorings too: replaced by scoped counts (`count_states.py`, three seeds), which also measured the
scorings per frozen hand inside shop C (4.33-4.48) and the lookahead (4.52-4.91) instead of taking it from random hands;
the run07 2x is a ceiling for SB3's current loop, not for Rust (Rust's vector env not evaluated); every section-6 number
is labelled a modelled scenario. Conclusions after the corrections: run07 recipe about 1.6x (about 2x is the ceiling
while SB3's subprocess loop stays). For ft01 and the lookahead, the modelled public snapshot route is slower than Python
42404f6 (shop C about 102 vs 89 s total-model terms, lookahead about 1.95 vs 1.41 s) and the private serialized route
about even; no faster route was found in 0.2.2, which does not prove none exists. With a cheap hand setter plus
independent and bound RNG control (upstream additions, acceptance unknown), about 4-5x, assuming those calls cost a
few us, keep our RNG semantics, and the measured workload ratios carry over to ft01's profile.

Round 2 (`jackdaw-upgrade-sol-rust-r2`): Sol agreed with the note as a qualified basis for the decision (defer a
faithful port; investigate the missing API first), reproduced seed 100001's counts exactly, checked the section-6
arithmetic (ft01 public route 102.1 s, private 76.6 s, proposed API 21.4 s = 4.2x, ceiling 6.5x; lookahead 1.95 /
1.51 / 0.29 s, 4.8x, ceiling 8.45x; run07 1,515 steps/s = 1.69x, ceiling 1,786 = 1.99x) and asked for this paragraph's
qualifications and the independent RNG in 6.2, both now in.
