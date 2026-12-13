# v3.0 build plan (12 Dec 2026, build thread)

Builds `ADVICE.md` v3.0 (the Week 1 list, lines 245-246) as accepted by the owner (`decisions.md`), with the launch
blockers in `advisor/astra_v3_review_2026-12-12.md` ("Only failures worth holding a launch for") as acceptance checks.
v3.1 (entity network, hand size above 8) is out of scope. Times are SGT.

**Owner's aim:** the network makes every decision. The only scripted move is the joker reorder AO1 at shop exits (kept
by the owner). Nothing in this build adds a rule that chooses or overrides a move.

**Owner's instructions for this build (12 Dec, about 21:40 SGT):** code reviews by GPT-6.3 Astra (Codex, effort high,
normal speed); Gemini 4 Neon only sparingly (limited usage); most building done by subagents (Opus 5.5, high); start
training as soon as the checks pass. GPT-6.2-Sol is not used.

## 1. Facts the plan rests on (checked in the code, 12 Dec)

| Fact | Where |
|---|---|
| Training runs on the native Rust env; evaluation (`rust_shop_panel` / `rust_scripted_shop.play_seed`) runs on the Python route over the official jackdaw wheel. So every obs, action, mask and reward change goes into both routes and must agree. | `evaluate.py:24-48`, `rust_shop_panel.py:512-523`, `train_ppo_baseline.py:734-741` |
| Fresh training builds only `MultiInputPolicy` or `ScoredMenuPolicy`; `ShopHeadPolicy` was only ever migrated. No `--gae-lambda`; `--resume` only overrides lr and ent_coef. | `train_ppo_baseline.py:421-527, 887-929` |
| RerollBoss is type 21, BuyAndUse is 22; both are skipped in both tables. Shop rows describe types 5-14 only; 21/22 would get all-zero rows. BuyAndUse targets are chosen by the engine (`default_targets`). | `table.rs:33-34`, `compat_env.py:57,279-280`, `shop.rs:747`, jd-env `action.rs:333-337` |
| Shop rows: row i = table entry i for i < 32; 62 columns; target cards appear only as a count (NCARDS). A pack Tarot with up to 3 targets on 8 cards has 92 entries. | `shop.rs:27-61,712-816`, `shop_view.py:39-63` |
| Caps: hand 8, joker 5, consumable 2, shop 10, pack 5 (`types.rs:15`, fixed arrays `env.rs:23-24,35-36`; Python `native_env.py:29`, wheel `_build_obs`). | |
| No boss identity anywhere in the obs; no offered skip tags (`[135:159]` is tags awarded so far); no enhancement/edition/seal tallies; no joker-condition scalars. | `OBS.rs:698-759`, `obs_compat.py:131-141`, `honest.rs:85-103` |
| DiscardsLeftMemo is None until the first PlayHand and stale after it; it gates the discard menu. Gate F zeroes tallies/hist/proximity/outs under 4 bosses whether or not a card is face down. | `discard.rs:39-64,292-294`, `rust_view.py:151-168`, `public_view.py:138-140,312-318,365-377` |
| Reward constants are compile-time in Rust (`R_BLIND 1, R_ANTE 1, R_WIN 10, R_LOSS -1, R_STEP -0.02`) and RunWrapper defaults in Python. `r_blind` fires on any non-losing exit from hand play, read after the step; after a boss win the post-step ante is already +1, so the beaten slot must come from the pre-step state. Hieroglyph/Petroglyph lower the ante in the shop. | `obscompat.rs:73-79,505-534`, `balatro_wrappers.py:214-221,364-402`, jd-core `vouchers.rs:98-100` |
| No agent-step cap and no per-visit cap on the native route; `max_steps` 600 default everywhere. | `env.rs:240-241`, `train_ppo_baseline.py:430` |
| Resume: `episode_count` has a getter, no setter; the first reset of every env plays numeric seed `str(s+i)` (replayed on every resume); in-flight games cannot be restored; checkpoints every 50,000 steps split an update. | `env.rs:200-208`, `py_vec.rs:304-307`, `native_vec_env.py:153-160`, `train_ppo_baseline.py:967` |
| `JokerOrderLayer` never reads `shop_actions`; its 62-column check stands in for "swaps off". It must wrap `NativeVecEnv` directly. It decodes a full JSON snapshot on every sampled BuyCard/SellJoker/PickPackCard (copier counters only) and on every shop NextRound. | `joker_order_layer.py:79-90,132-184` |
| Every existing AO1 arm carries `s26c` and is refused off the Stage C route, which only admits old deal blocks; v3 needs its own arm. `ao_check` needs an `ao_log` per job with at least one changed firing. | `rust_scripted_shop.py:158-174`, `rust_shop_panel.py:957-958`, `ao_check.py:70-82`, `tests/test_ao_rule.py` |
| Mac long jobs run under `nohup` + `setpgrp` + `caffeinate` (no systemd there). | `handoff.md:1225-1226` |
| Linux build setup made today: `~/.cache/jdvenvs/py-v3build` (Python 3.13, torch 2.14.1+cpu, SB3/sb3-contrib 2.9.0, scoreapi wheel, maturin 1.16.0), `native/third_party/jackdaw` at cb107f4. Baseline: native/shop-head suites 128 passed, 13 skipped (37 s); `test_ao_rule` 13 passed. | this thread |

## 2. The v3.0 data shapes (the contract both routes implement)

Everything new is behind `obs_version="v3"` (native `ObsVersion::V3`, Python `public_view.check_version`). v1/v2 stay
byte-for-byte as they are, so old models, goldens and parity tests keep passing. v3 builds on v2's public processing.

### 2.1 Observation keys (v3)

| Key | Shape | Change from v2 |
|---|---|---|
| `global` | (235,) | unchanged |
| `hand_card` | (8, 15) | unchanged (hand size above 8 is v3.1) |
| `joker` | (**8**, 15) | cap 5 -> 8 |
| `consumable` | (**4**, 7) | cap 2 -> 4 |
| `shop_item`, `pack_card` | (10, 9), (5, 15) | unchanged |
| `entity_counts` | (5,), high `[8, 8, 4, 10, 5]` | joker/consumable caps |
| `hand_summary` | (61,) | `[28:46]` tallies over the public unseen pool (2.3) |
| `menu*` (5 keys) | (**2304**,) | discard menu gated on live `discards_left` (2.3) |
| `shop_base`, `shop_cards`, `shop_refs` | (64, 63), (32, 15), (2304, 4) | 2.2 (replace `shop_actions`) |
| `v3` (new) | (**185**,) | below |

`v3` layout (all public; zeros when not applicable):

| Slice | Width | Content |
|---|---|---|
| 0:28 | 28 | upcoming Boss Blind of this ante, one-hot over the 28 boss keys (`round_resets.blind_choices` Boss) |
| 28:56 | 28 | active Boss Blind, one-hot (live blind when it is a boss and the phase is hand play or round eval) |
| 56:80 | 24 | tag offered for skipping the Small Blind (`round_resets.blind_tags`), one-hot over `TAG_KEYS`; zero once that blind is played or skipped |
| 80:104 | 24 | tag offered for skipping the Big Blind, same |
| 104:112 | 8 | unseen-pool counts by enhancement (bonus, mult, wild, glass, steel, stone, gold, lucky), /52 |
| 112:115 | 3 | unseen-pool counts by edition (foil, holographic, polychrome), /52 |
| 115:119 | 4 | unseen-pool counts by seal (gold, red, blue, purple), /52 |
| 119 | 1 | unseen-pool size /52 |
| 120 | 1 | The Fool: center key id of the last Tarot/Planet used, / NUM_CENTER_KEYS (0 if none) |
| 121:133 | 12 | Obelisk: multi-hot of the most-played poker hand(s) (ties all set), all zero before any hand is played |
| 133 | 1 | Obelisk play-count lead: (plays of the most-played hand - plays of the next) / 10 |
| 134:147 | 13 | Mail-In Rebate rank, one-hot (zero if no Mail-In held) |
| 147:151 | 4 | Castle suit |
| 151:155 | 4 | Ancient Joker suit |
| 155:168 | 13 | The Idol rank |
| 168:172 | 4 | The Idol suit |
| 172:184 | 12 | To Do List hand type |
| 184 | 1 | actual hand cards / 16, clipped to 1 (fix round 1, B1: above 8 the slot head is off, `slot_head.slot_layout`) |

The unseen pool is the draw pile plus face-down hand cards (deck view composition, which the player can see in the
game). Builders take the boss and tag key order from jackdaw's tables (28 boss keys = the 30 `bl_*` keys minus
`bl_small`, `bl_big`; `TAG_KEYS` from `observation.rs:122`) and pin it with a test.

### 2.2 Shop rows (v3): reference storage (owner decision D-caps, 13 Dec; supersedes the 192 x 93 dense rows)

P0 showed 192 rows and 640 actions overflow (`p0/report.md`). Two independent reviews (Astra, Neon:
`advisor/v3_caps_review_{astra,neon}.md`) rejected keeping them and deferred two-step targeting to v3.1. The owner chose
Astra's version: **2,304 actions** (`ACTIONS_V3`) and shop/pack rows stored as **references**:

| Key | Shape | Content |
|---|---|---|
| `shop_base` | (64, 63) | one row per distinct (action type, entity) among the table's shop entries (types 5-14 and 22) in `shop` / `pack_opening`, in order of first appearance; columns 0-61 as today's row for that entry with NCARDS 0, column 62 BUYUSE (type 22) |
| `shop_cards` | (32, 15) | public (v2-scrubbed, as the CARD block) rows of the hand cards by hand position |
| `shop_refs` | (2304, 4) | per action index i: `[base, t1, t2, t3]`, one-based indices into `shop_base` and `shop_cards` (targets in hand order; 0 = absent); all zero for entries that are not shop entries and outside the two phases |

All float32. The network rebuilds the 108-wide row of action i as `[shop_base[base] with NCARDS = n_targets / 5,
shop_cards[t1], shop_cards[t2], shop_cards[t3]]` (zeros for absent targets) **only for populated refs**, scores those
rows and scatters the logits to their action indices; every other index in the two phases gets NEG (as today past
n_rows). The critic pools the same populated rows (sum and max), zero when there are none. Three targets cover every
three-card Tarot (Astra: two fields tie 56 triples into 21). Death's first target is the converted card. Overflow of
the 64 base rows or 32 cards is counted (`shop/ref_overflow`) and must be 0 in the checks; every legal shop move must
have a ref (test). The dense `shop_actions` key is not emitted under v3.

**Hand-play table:** under v3 the whole-table subsample never moves PlayHand/Discard: if the table exceeds `ACTIONS_V3`,
the first `count(type <= 1)` entries are kept as they are and only the rest is subsampled; each such state is counted
(`table/subsampled`, must be 0 in the checks). In-hand UseConsumable entries are still scored by index (known limit).

**Compute (both reviews):** the actor's shop head and the critic run only on populated rows (gather/scatter), never on
all 2,304 slots; `V3Policy.extract_features` must not preprocess (copy) the reference keys twice.

### 2.3 Public-information fixes (v3)

- **Memo:** the discard menu gate reads the live `discards_left` (the memo is not used in v3).
- **Gate F:** the gate keys on cards actually face down, so a disabled boss (Chicot, Luchador) or a boss with no
  face-down card no longer zeroes anything. Tallies (`hand_summary[28:46]`, `v3[104:120]`, outs) are computed over the unseen pool whenever a hand
  card is face down, under any boss; with no card face down they use the draw pile as before. `HIST` (discard pile)
  and proximity stay zeroed under the 4 gated bosses as in v2. The determinization test (5.1) is the judge.

### 2.4 Actions (v3)

- Types 21 (RerollBoss) and 22 (BuyAndUse) enumerated in both tables (as simple / entity-only entries, as jackdaw
  classifies them). Swaps 15-18 and sorts 19-20 stay masked (D6).
- Per-visit cap: after **30** agent actions in one shop visit (from cash-out to NextRound, pack openings included),
  the mask allows only NextRound in `shop` and SkipPack in `pack_opening`. AO1's scripted swaps do not count.
  Forced exits are counted (`run/forced_exits`), separately from truncations. Day 1 (13 Dec): when the exit is not
  legal (an Arcana or Spectral pack with no hand cannot be skipped), the mask stays uncapped instead of raising
  (`day1_dead_end.md`, `tests/test_v3_stuck_pack.py`).
- `max_steps` 1000 for v3 runs (a constructor argument, as today).

### 2.5 Reward (v3, selectable; legacy kept for Ablation A)

`reward="v3"`: per agent step 0; when a blind is beaten (hand play exits without losing), with `s = 3*(ante-1) +
slot` read from the **pre-step** state (Small 1, Big 2, Boss 3): pay `max(0, s - credited)` and set `credited =
max(credited, s)`; a skip pays 0; `r_ante` +1 per new maximum ante (monotone, as today); win +25; loss -1;
truncation 0. Hieroglyph/Petroglyph replays therefore pay 0 until the slot passes the old maximum.
`reward="legacy"`: today's values (blind +1, ante +1, win +10, loss -1, step -0.02). `run/blinds_beaten` stays the
honest count of blinds beaten and `run/won` the win flag; readouts use `run/won`.

### 2.6 Policy (v3)

`V3Policy` = `ShopHeadPolicy` built from scratch (`offers=True`), `net_arch` [128, 128], SiLU, LayerNorm on the
trunk inputs, plus a **pooled shop-aware critic**: the critic's input drops the five `menu*` keys and `shop_actions`
from the flattened obs and adds (a) masked sum and max over valid `shop_actions` rows of `SiLU(Linear([row, vf_key_emb(KEY)], 64))`
and (b) the masked sum of `vf_key_emb` over held jokers. As in the actor, the raw KEY column is replaced by its
embedding before the Linear. Separate critic embedding and layers (no actor gradient
sharing). The actor keeps the menu bias and the slot head as in shop13c.

### 2.7 Trainer (v3 recipe in `train_ppo_baseline.py`)

New flags: `--policy v3`, `--obs-version v3`, `--reward {legacy,v3}`, `--shop-visit-cap 30`, `--gae-lambda`,
`--lr-schedule {constant,linear,cosine} --lr-final`, `--ent-schedule {constant,linear} --ent-final`,
`--schedule-steps` (the planned total, so nightly resumes keep one schedule), `--norm-reward` (VecNormalize
`norm_obs=False, norm_reward=True, clip_reward=10, gamma=gamma`, wrapped outside AO1), `--stop-at HH:MM`.

v3.0 recipe: obs v3, actions 2304 (D-caps), 8 envs x n_steps 1024 = 8,192, batch 2,048, n_epochs 5, gamma 0.998, gae_lambda 0.98,
lr 3e-4 linear to 3e-5, ent_coef 0.03 linear to 0.005 (the build thread's choice: ADVICE gives no schedule numbers; this range is its risk-1 fallback row, line 231), schedules over 30M steps,
`--norm-reward`, AO1 layer from step 0, `--max-steps 1000`, `--shop-visit-cap 30`, `--reward v3`, deals
`TRAIN<seed>x<i>_<n>` (never numeric). Ablation A (v3.0-myopic) = the same with `--gamma 0.99 --gae-lambda 0.95
--reward legacy`.

Fail-loud: a check refuses `(n_envs * n_steps) % batch_size != 0`; on `--resume`, every flag that the zip or the
manifest fixes must equal the first launch's or the trainer refuses; after load, the effective hyperparameters
(`gamma`, `gae_lambda`, `n_steps`, `batch_size`, `n_epochs`, schedules, policy class, obs version, reward, caps) are
compared against the manifest and any mismatch stops the run.

**Exact nightly resume:** saves happen only at update boundaries (rollout start). A resume bundle holds the model zip
(weights, optimizer, `num_timesteps`), VecNormalize statistics, torch/numpy/SB3 RNG states, and per env: deal prefix,
`episode_count`, the current deal and the agent and AO actions taken in it so far. On resume each env replays its
in-flight game from its deal (deterministic engine; state hash checked), sets `episode_count`, and continues. Needs
two native additions: `set_episode_count(i, n)` and a replay helper (reuse the `late_starts.py` replay with its state-hash
check; AO scripted swaps are replayed too). SB3 details to handle: `VecNormalize` pickling (save `obs_rms`, `ret_rms`
and the per-env running `returns` explicitly), set `_last_obs` and `_last_episode_starts` after the replay so `learn()`
does not reset, stop `_setup_model`'s env reseed from dealing numeric games, and key the schedules on `num_timesteps`.
Pass bar: zero repeated deals, identical deal names and live-game state hashes, and identical weights after the next
update when run single-threaded (bit-identity across thread counts is not required). `--stop-at` finishes the current update, saves
the bundle and exits 0 before 08:00.

### 2.8 AO1 (`JokerOrderLayer`)

Accepts v3 shop rows (the swaps-off check stays; the width check goes). Trim: the copier-exposure decode is off for v3
(a constructor flag; Stage C behaviour unchanged when on), and the NextRound decode is skipped when the last
observation shows fewer than 2 jokers (counted as `noop_lt2`, exactly as `decide` would). AO1 decisions are
unchanged (lockstep test against the evaluation route).

### 2.9 Evaluation (`scripts/v3_eval.py`)

A new arm `V3AO1 = dict(scripted=False, money=False, ao=True, ao_antes=ANTES_AO1)` (network plays everything; no
`s26c`), listed in a `V3_ARMS` constant (so `test_ao_rule` scans it). `v3_eval.py --models ... --block V3_DEV [--n
200] --out DIR --workers W` plays each copy greedily on the deal block (V3_DEV 1100000-1100999; V3_CONF_1 1200000-;
V3_CONF_2 1300000-), writes the standard `results.json` + `ckpt/*.jsonl` (so `ao_check` and `finalize_panel` work),
and prints per copy and pooled: wins and win rate from `run/won` (Wilson 95% interval), mean blinds, per-ante clear
rates, forced exits, truncations, dead ends, masked actions taken, and mechanic counts per game (RedeemVoucher,
OpenBooster by pack kind, BuyAndUse, RerollBoss, SkipBlind, UseConsumable by Tarot, Planet, Spectral), median dollars
at Ante 5 and 8. Paired by deal across copies.

## 3. Acceptance checks (launch blockers)

| # | Check | Covers |
|---|---|---|
| N1 | Determinization: 20+ live states (shops, packs, the 4 face-down bosses, Amber Acorn): scramble draw order, swap face-down hand cards with unseen-pool cards, Stone bases, face-down joker order -> observations and masks bit-identical (native and Python) | Neon 1, Astra 3 |
| N2 | Route parity v3: lockstep natural games on both routes (incl. AO1, restored actions, targets, v3 reward, end flags): every obs key, mask, table, reward, flag equal (extends `test_shop09_native` H-lockstep) | Neon 2, Astra 3 |
| N3 | Action completeness: over many deals, 0 over-cap shop rows; RerollBoss and BuyAndUse legal and executed on both routes with the selected item, price and target checked; distinct rows for distinct Tarot targets incl. Death left/right; in-hand UseConsumable executes | Neon 3, Astra 2 |
| N4 | Trainer config and resume: flags = model attributes = manifest; divisibility; interrupted at update k and resumed vs uninterrupted through update k+1: identical weights, optimizer, VecNormalize, deal names, live games; 0 repeated deals | Neon 4, Astra 4 |
| N5 | Standing guards: `test_ao_rule`, `ao_check`, `gzip_data_csv.py check`, `test_data_csv_gz`, minimum list | Neon 5 |
| A1 | Fresh v3 training builds `V3Policy`; one update changes actor, shop head and critic weights; save -> load reproduces actions; AO1 runs on the v3 env | Astra 1 |
| A5 | Reward unit tests on both routes: skip-skip-lose, skip then beat (+2), plain ante, boss win (pre-step slot), Hieroglyph replay pays 0 and never negative, win +25, forced exit vs truncation counters, 30-move cap across pack returns, AO moves free | Astra 5 |
| A7 | Network + AO1 only: in evaluation every executed agent action equals the model's greedy choice except AO1's swaps and the NextRound re-index; `sell_rule is None`; the `V3AO1` controller overrides nothing. Same on the training route (the layer changes only the NextRound index) | owner's aim |
| A8 | v1/v2 unchanged: the two-module golden check (`golden_w1.py` pattern, base module vs v3 module, v2 flags) is identical; pinned source hashes (reward-unit sha in `test_shop26c_native`, v2 digest) are updated deliberately with a note | minimum list |
| A9 | Official wheel: N2 lockstep once in a venv with the official 0.2.3 wheel and the new module | Astra 3 |
| A10 | Mac unit tests: build the module on the Mac and run N1-N5, A1, A5 there in the daytime at the final code (not training) | minimum list 1 |
| A6 | Mac speed/memory (night only, approved): 3 lanes through full updates, peak RSS per lane (investigate > 4 GB), steps/s by step differences, >= 450 steps/s/lane gate; plus the official-wheel evaluation check | Astra 6 |

Linux runs N1-N5, A1, A5 (unit tests and a few games on at most 2 cores). A6 and the 10-deal / 500k smokes run on the
Mac on the first approved night.

## 4. Work split (subagents, Opus 5.5 high) and order

0. **P0 table-size probe (one agent, now, read-only on the code):** constructed worst cases via `inject_snapshot`:
   shop and pack tables (Mega Arcana with suit Tarots, Spectral packs, many consumables), and hand-play tables with
   3-4 targeting consumables against the 640-entry whole-table subsample (which would misalign the slot head). Also:
   is any target-needing consumable ever "usable now" in the shop for BuyAndUse? If 192 rows or 640 actions do not
   cover the worst case, that is an owner question before S1 freezes the shapes.
1. **S0 scaffold (one agent, first):** `obs_version` v3 plumbing end to end (Rust `ObsVersion::V3`, `EnvConfig` fields
   `reward_mode`, `shop_visit_cap`; Python `CompatGymEnv`/`RunWrapper`/`HandSummaryWrapper`/`ShopActionsWrapper`/
   `evaluate.make_env`/`native_env`/`native_vec_env` arguments, and every new field of `RunWrapperState` /
   `RunWrapper` that S1 and S3 need, so they do not collide), v3 key shapes with zero-filled placeholders, caps
   8/4 under v3, `set_episode_count`, and a v3 lockstep parity test harness that passes on placeholders. Commit.
2. **In parallel, each in its own worktree from S0:**
   - **S1 actions and shop rows:** 21/22 in both tables (v3 only), 192 rows, BUYUSE and TGT0/TGT1 columns; N3.
   - **S2 observation:** the `v3` key, unseen pool, memo and Gate F fixes, joker/consumable rows beyond the wheel's
     caps on the Python route; N1.
   - **S3 episode rules:** v3 and legacy reward modes in both routes, the 30-move visit cap and forced-exit counter,
     `max_steps` 1000; A5.
   - **S4 trainer, policy, AO1, eval (Python only):** `V3Policy`, the trainer flags and fail-loud checks, VecNormalize,
     exact resume with replay, `--stop-at`, AO1 trim and width, `V3AO1` arm and `v3_eval.py`; N4, A1.
3. **Integration (me):** merge S1-S4, run N2, A7-A9 on the merged code, all checks, `notes/minimum_tests.md` update.
4. **Review:** one blockers-only round by GPT-6.3 Astra; Neon only if a second read is needed. Fix blockers; second
   round only if a fix rewrites core logic.
5. **Launch request:** first night = Mac build of the module, minimum list, A6 speed/memory, 10-deal smoke, 500k
   smoke + official-wheel check, then 3 copies of v3.0 on prefix `TRAIN<seed>x` (V3_DEV only for evaluation). Hand-off
   to a run thread.

## 5. Day-by-day estimate (an estimate)

| Day | Work |
|---|---|
| Sat 12 Dec (night) | Facts, this plan, advisor check, owner summary, S0 starts |
| Sun 13 | S0 lands; S1-S4 start in parallel |
| Mon 14 - Wed 16 | S1-S4 build and pass their own tests |
| Thu 17 | Merge, N2 route parity, all acceptance checks on Linux |
| Fri 18 | Astra review round, blocker fixes |
| Sat 19 | Second round only if needed; launch request for the night of 19 or 20 Dec 23:00 (Astra's estimate: 20 Dec) |

## 6. Known limits carried into v3.0 (not deviations)

- BuyAndUse targets are chosen by the engine (jackdaw's `default_targets`), not by the agent.
- In-hand UseConsumable entries are scored by the base action head by index (no row description), as in shop13c.
- The actor keeps the scored menus and the slot head (ADVICE removes menus from the critic only in v3.0).
- Hand size above 8 still switches the slot head off (v3.1).
- Swaps and sorts stay masked (D6), so Death's left/right is fixed by hand order.
- RerollBoss (blind select) has no row description; it is scored by the base head at its table index.
- Builders work in separate T3 worktrees, each with its own venv (`~/.cache/jdvenvs/py-v3-<name>`), its own
  `fetch_jackdaw.sh` run and `maturin develop`, so parallel Rust builds never share an installed module.

## 7. Integration checklist (from the builders' reports)

Branches: S4a `t3/v3-trainer-pooled-critic-resume` dad9537c1; S4b `t3/v3-ao1-evaluation` 7a38f32f3; S0 pending.

- [ ] S0: `set_episode_count` lands -> rerun `tests/test_v3_trainer.py` (2 N4 + 2 replay tests skip without it).
- [ ] Trainer builds `JokerOrderLayer(..., exposure=False)` for v3 (S4b flag).
- [ ] Trainer reads back the native env's effective `reward_mode`, `shop_visit_cap`, `max_steps` into the startup check
      (S4a's check covers PPO settings, not these).
- [ ] `evaluate.make_env` accepts `obs_version="v3"`, `reward_mode`, `shop_visit_cap`; `v3_eval` `ENV_ARGS`/`env_flags`
      match S4a's manifest names (`args.reward`, `args.shop_visit_cap`, `args.max_steps`).
- [ ] If S2 adds a v3 digest to the manifest, check it in `v3_eval.copy_spec` beside `v2_digest`.
- [ ] Rerun `test_v3_ao1`/`test_v3_eval` with v3 flags; confirm a v3 shop table still holds jokers - 1
      SwapJokersLeft entries (also after the visit cap), or AO1's cheap joker count silently skips.
- [ ] After a `--resume` the joker layer's deal names and counters must be set (S4a's replay does not call `reset()`).
- [ ] BuyAndUse / RerollBoss mechanic counts on real games once S1 lands.
- [ ] Known pre-existing failures on Linux: `test_rs_first_campaign` (4, official-wheel folder name),
      `test_shop09_versioning::test_trained_version_registry_covers_ov2_models` (fails at c9893ee78).
- [ ] Recipe line additions noted by S4a: `--policy v3 --discard-menu --shop-actions --timesteps --schedule-steps`,
      `--stop-at 07:40`, `--torch-threads 2 --native-threads 3`.
- [x] Owner decision on caps (13 Dec): (a2) Astra's reference storage, 2,304 actions (section 2.2).
