# Native observation: facts on the Python wrapper stack (run07 and run10 envs)

Fact-gathering scratch for decision 21 (`notes/decisions/rust_port/score_api/decisions.md`, last table). Read-only
survey, 10 Nov 2026, branch `rust-native-obs` at 532ab7a. Companion note: `oracle.md` in this folder (not edited).

Path conventions:
- `scripts/...` is this worktree.
- `jd:` is the jackdaw Python package at `~/personal_projects/jackdaw-wt/score-api-023/jackdaw/` (local wheel
  `0.2.3+scoreapi.597d581`). Every file used here is byte-identical to the official 0.2.3 wheel
  (`~/.cache/jdvenvs/py-rust023`), except `jd:core/game.py`. That file adds the score-API members `roll_bound`,
  `debug_set_blind_disabled`, `debug_clear_forced_selection` and `debug_set_hand` (`cmp` run on 10 Nov).
- `rs:` is the Rust source at `~/personal_projects/jackdaw-wt/score-api-023/crates/`.

Checks run while writing this (1 core, numpy 2.5.4, in `py-rust023`): the numpy `choice` algorithm and the float32
accumulation, see section 5. The scripts are in `/tmp/nobs_check/`.

---

## 0. Two blocking flags for the plan

**F1. "Bit-identical to the current route" has no fixed meaning until the training wheel is chosen.**
`rust_score.Scorer` takes one of two routes (`scripts/rust_score.py:510-521`):
- The **API route** runs when the wheel has the score API (`api_available()`, `:132-135`) and `BALATRO_SCORE_ROUTE`
  is not `dict` (`:87-90`).
- Otherwise it takes the **dict route**: `to_dict`, edits on the dict, `replace_state`, stream search on the low
  board, and roll checks.

`oracle.md` (section 4, Q4) says the training wheel is still open: A is official 0.2.3, so the dict route; B is the
score-API wheel, so the API route. The two routes behave differently, not only at different speeds:
- The dict route can raise `BoundsRouteError` (fail closed). This happens in the stream search (`:389-402`), the roll
  checks (`:774-792`) and the kept-in-round checks (`:730-744`). The API route never runs these checks
  (`:671-673`, `:701-702`).
- Even on the score-API wheel, a hand that holds a face-down card takes the **dict** route for the honest view
  (`:590-591`).
- The two routes are claimed equal on the oracle's recorded cases (`rust_score.py:36`; score_api/build.md). That
  claim is not a proof of equality on all states.

The native port can be bit-identical to only one route where the two differ. The plan must name that route.

**F2. The native port needs an engine edit with no existing primitive: drop the face-down cards from the hand.**
- The honest and discard views drop face-down hand cards from the board, so the cards leave the hand and do **not**
  go to the deck (`scripts/rust_score.py:530-533`, `:541`; `View.drop_face_down`).
- `debug_set_hand` cannot do this. It moves the cards it does not keep to the deck's end, so the deck length changes
  (`jd:core/game.py:205-211`; `rs:jackdaw-py/src/lib.rs:507-512`).
- Under the dict route the deck length stays the same, so any effect that reads the deck size (Blue Joker, for
  example) scores differently.
- No current score-API setter removes a card from the hand without moving it.

The run10 discard menu never builds a board while a card is face down (`scripts/discard_menu.py:277-279`). The run07
honest menus and summary do build one (`honest_view.score_bounds`, `scripts/honest_view.py:99-123`).

---

## 1. Layer stack (outermost first)

Built by `scripts/evaluate.py:24-37`:
- run07: `make_env(honest_menu=True)`, so `actions=500`.
- run10: `make_env(honest_menu=True, discard_menu=True, actions=640)`.

| # | Layer | File | Built with |
|---|---|---|---|
| 1 | `HandSummaryWrapper` | `scripts/hand_features.py:188-342` | `scored_menu=True, honest=True`; run10 adds `discard_menu=True, discard_draws=6` (`evaluate.py:30-33`) |
| 2 | `RunWrapper` | `scripts/balatro_wrappers.py:167-305` | `mask_idle=True`, the default rewards, `max_agent_steps=None` (`evaluate.py:29`) |
| 3 | `CompatGymEnv(_jw.BalatroGymnasiumEnv)` | `scripts/compat_env.py:185-333` | `back_keys=["b_red"], stakes=[1], max_steps=600, seed_prefix="EVAL", reward_shaping=False` (`balatro_wrappers.py:94-105`); also `adapter_factory=PyAdapter, max_free_moves=None, on_refusal="raise"` (`compat_env.py:188-191`); `end_on_win=True` and `copy=True` by default (`jd:env/gymnasium_wrapper.py:240-243`) |
| 3a | `ObsCompat` (owned by layer 3) | `scripts/obs_compat.py:167-277` | one per env (`compat_env.py:197`) |
| 4 | `BalatroEnvironment` (`self._inner`) | `jd:env/balatro_env.py:50-270` | Python-table path, because the adapter is not a `DirectAdapter` (`jd:env/gymnasium_wrapper.py:263`, `:278-287`; `compat_env.py:199-200`) |
| 5 | `PyAdapter` wrapping `DirectAdapter` | `scripts/compat_env.py:137-163`; `jd:env/game_interface.py:436-482` | a new adapter at every reset (`jd:env/balatro_env.py:164`) |
| 6 | `jackdaw.core.Game` wrapping `_core.Game` | `jd:core/game.py:69-389` | `Game.new("b_red", 1, seed, None)` (`jd:env/game_interface.py:457`) |

The training stack (`scripts/train_ppo_baseline.py:31-55`) is the same, with three differences:
- `reward_shaping=True` unless `--no-shaping`, so layer 3 computes `ShapedReward` and RunWrapper then discards it
  (`train_ppo_baseline.py:39-40`, `:335`).
- `seed_prefix=f"TRAIN{index}"`, or `f"TRAIN{seed}x{index}"` with `--seed-in-prefix`.
- `max_steps` comes from `--max-steps` (default 600, `:201`).

Process-wide setters run before construction (`balatro_wrappers.py:96-98`):
- `set_combo_budget(True)` sets the copy's `CARD_COMBO_BUDGET` to 218 (`compat_env.py:121-124`).
- `set_action_space(n)` rebinds `_jw.MAX_ACTIONS = n` and `_jw._MASK_TABLE = np.tri(n+1, n, -1)` (`:127-133`).
- `install_full_card_table()` replaces the copy's `_card_actions` with `_unfiltered_card_actions`, which drops the
  Cerulean Bell `required` filter (`:110-118`).

`MAX_ACTIONS` is process-global, so a 500 env and a 640 env cannot share a process. RunWrapper checks for this
(`balatro_wrappers.py:216-217`).

### 1.1 `env.reset(seed=s)`, traced

1. `HandSummaryWrapper.reset` (`hand_features.py:260-264`) calls `RunWrapper.reset`, then sets
   `score_check = {checks, matches, mismatch_random, mismatch_view, mismatch_unexplained: 0}`, then
   `memo.reset()` (`DiscardsLeftMemo.value = None`), then `_augment(obs)`.
2. `RunWrapper.reset` (`balatro_wrappers.py:232-242`) calls `env.reset`, then `cache.invalidate()`, then sets
   `_blinds=0`, `_max_ante = cache.ante`, `_prev_phase = cache.phase`, `_last_obs = obs`, `_won=False`,
   `_agent_steps=0` and `_action_counts=Counter()`.
3. `CompatGymEnv.reset` (`compat_env.py:216-223`):
   - If `seed is not None`, it sets `self._np_rng = np.random.default_rng(seed)`. An unseeded reset keeps the
     generator, which at construction was `default_rng()`, seeded from OS entropy (`:192`).
   - It sets `_hand_memo = None` and calls `obs_compat.new_episode()`.
   - It calls `super().reset(seed=seed)` (`jd:env/gymnasium_wrapper.py:333-358`). That call:
     - runs `gymnasium.Env.reset(seed)`, which seeds `self.np_random` (unused);
     - sets `self._rng = Xoshiro256(seed)` (unused, because CompatGymEnv overrides `_enumerate_actions`);
     - calls `self._inner.reset(seed=str(seed))`;
     - sets `_episode_max_ante = inner.episode_ante` (1) and `_episode_blinds_beaten = 0`;
     - calls `reward_fn.reset` if one exists (neither the sparse nor the shaped reward has one);
     - sets `self._action_table = self._enumerate_actions(game_mask, info)` (the CompatGymEnv version, section 3);
     - calls `obs = self._build_obs(game_obs)` and returns `self._output(obs)` (the same dict when `copy=True`) and
       `{"action_mask": self._output_mask()}`.
   - It calls `obs_compat.apply(obs["global"], self.live_game)`, with no `prev_state` and no `action_type`.
4. `BalatroEnvironment.reset` (`jd:env/balatro_env.py:151-188`):
   - The game seed is `str(kwargs.get("seed", f"{seed_prefix}_{episode_count}"))` (`:156`). A seeded reset therefore
     gives the engine the bare integer as text: the panel's seed 100000 becomes the game seed `"100000"`, and
     `seed_prefix` is ignored.
   - It increments `_episode_count`, zeroes `_step_count`, `_free_moves` and `episode_length`, and sets
     `episode_won=False` and `episode_ante=1`.
   - It builds a new adapter, calls `adapter.reset("b_red", 1, seed)` (no `random.choice` with one back and one
     stake), which runs `Game.new(...)`, then `game_state(game)` (discarded).
   - It calls `game._g.env_view("vanilla", True)` and decodes it with `_rust_view` (`:37-47`).
   - It stores `self._state = state` and returns
     `(obs.to_game_observation(), _action_mask_to_game(mask), info={"game", "state", "shop_splits", "observation", "action_mask"})`.
5. The returned `info` is `{"action_mask": <prefix mask>}` only. RunWrapper and HandSummaryWrapper add no reset
   keys.

The SB3 vector envs pass a seed on the first reset only:
- `VecEnv.seed(s)` sets per-worker seeds `s + idx` (`stable_baselines3/common/vec_env/base_vec_env.py:308`), and the
  next `reset()` passes them (`dummy_vec_env.py:78`, `subproc_vec_env.py:144`).
- Every later automatic reset is unseeded.
- `train_ppo_baseline.py:369-378` passes `seed=args.seed` to `MaskablePPO`; that call reaches `env.seed`.
- So in training, the first episode of worker `idx` plays the game seed `str(seed + idx)` with
  `_np_rng = default_rng(seed + idx)`. Later episodes play `f"{prefix}_{k}"`, and `_np_rng` continues from where it
  was. Seed 1, worker 0 therefore plays game seed "1" first.

### 1.2 `env.step(a)`, traced

1. `HandSummaryWrapper.step` (`hand_features.py:317-328`):
   - `pending = _pending_check(a)` (`:266-283`). It returns None unless `_scored` is non-empty, `a < len(table)`,
     `table[a].action_type == 0` (PlayHand) and the combo is a key of `_scored`. Otherwise it returns
     `((low, high), honest_mismatch_reasons(cache))`. Those reasons read the live blind view and the cached hand,
     before the step (`honest_view.py:167-176`).
   - If `a < len(table)`, it calls `memo.before_step(cache.game, table[a])`. On a PlayHand that sets
     `memo.value = int(game.discards_left)` (`rust_view.py:138-142`).
   - It calls `RunWrapper.step(a)`.
   - If `pending` is set, it calls `_record_check(pending, info)` (`:285-315`). Otherwise, on `term or trunc`, it
     copies the five `score/*` counters into `info`.
   - It returns `_augment(obs)` (section 2).
2. `RunWrapper.step` (`balatro_wrappers.py:269-305`):
   - Dead end: if `a >= len(table)`, it returns `(self._last_obs, r_step, False, True, info)`, with `run/dead_end`
     and the episode-end keys (`:270-274`).
   - If not `scripted`, it increments `_agent_steps` and `_action_counts[ActionType(t).name]`.
   - It calls `env.step(a)`, then `cache.invalidate()`, sets `_last_obs = obs`, and reads phase and ante through the
     cache (one `env_state` crossing).
   - Reward (section 4): starts at `r_step = -0.02`. It adds `+1` on a blind beaten, defined here as
     `prev_phase == "selecting_hand"` and `phase not in {"selecting_hand", "game_over"}` (`:285-287`). It adds
     `+1 * (ante - max_ante)` on a new ante. The win check uses `cache.won` (from `game_state().won`, `:293-297`). A
     terminal step adds `+10` on a win and `-1` otherwise. A truncated step adds `r_truncation = 0`. A terminal or
     truncated step also writes the episode-end info.
   - It sets `_prev_phase = phase`.
3. `CompatGymEnv.step` (`compat_env.py:225-260`):
   - `factored = self._action_table[a]`, then `self._inner.step(factored)`.
   - It sets `_hand_memo = None` and `last_mask = game_mask`.
   - It builds `Transition.from_step`, computes `reward = _compute_reward` (sparse in evaluation, `ShapedReward` in
     training; RunWrapper ignores it), and updates the episode stats.
   - If the episode is not over, `_action_table = _enumerate_actions(game_mask, info)`; otherwise `[]`.
   - It calls `obs = _output(_build_obs(game_obs))`, then
     `obs_compat.apply(obs["global"], live_game, prev_state=info["prev_state"], action_type=int(factored.action_type))`.
   - It returns `step_info = {"action_mask": prefix mask}`, plus `not_ported` (and increments `not_ported_count`),
     plus `balatro/ante_reached`, `balatro/rounds_beaten`, `balatro/won` and `balatro/refused` at the episode end.
4. `BalatroEnvironment.step` (`jd:env/balatro_env.py:190-261`) on the non-Direct adapter path:
   - `free_moves` counts free moves in a row, and `free` is always True because `max_free_moves` is None.
   - It calls `adapter.step(rust_factored_to_engine(action, game))`, which:
     - calls `game._g.factored_to_engine(t, e, cards)` and gets JSON text, then `json.loads` and `decode_action`
       (`jd:env/rust_env.py:71-74`);
     - calls `DirectAdapter.step` → `game.step(action)` → `json.dumps(encode_action(action))` → `_g.step(text)`;
     - calls `game_state(game)` (one `env_state` crossing, discarded) (`jd:env/game_interface.py:460-462`).
   - It calls `parts = game._g.env_view("vanilla", True)`.
   - `NotPortedError` makes the step truncated, with the view re-read. `IllegalActionError` re-raises, because
     `on_refusal="raise"`.
   - It sets `terminated = state.done or (end_on_win and state.won)` and
     `truncated = step_count >= max_steps or not_ported or refused` (`:237-243`).
   - `info = {game, prev_state, state, shop_splits, observation, action_mask}` (plus `not_ported` or `refused`).

---

## 2. The full observation

The keys are listed in insertion order. Gymnasium sorts the `Dict` keys (`gymnasium/spaces/dict.py:98-101`), and
SB3's `CombinedExtractor` concatenates the flattened keys in that sorted order (`torch_layers.py:292`). That order is:
consumable, entity_counts, global, hand_card, hand_summary, joker, menu, menu_discard, menu_discard_ratio,
menu_hidden, menu_high, pack_card, shop_item. A one-buffer design must keep this per-key order or split back into keys.

| Key | Shape | dtype | Producer | Declared range |
|---|---|---|---|---|
| `global` | (235,) | f32 | Rust encoder, then ObsCompat (in place), then `hide_in_base_obs` (on a copy) | (-inf, inf) |
| `hand_card` | (8, 15) | f32 | Rust encoder, padded or truncated | (-inf, inf) |
| `joker` | (5, 15) | f32 | same | |
| `consumable` | (2, 7) | f32 | same | |
| `shop_item` | (10, 9) | f32 | same | |
| `pack_card` | (5, 15) | f32 | same | |
| `entity_counts` | (5,) | f32 | `min(n_rows, max_count)` per entity, in the order above | [0, max] |
| `hand_summary` | (61,) | f32 | `honest_view.compute_honest_features` | Box [0, 3] (not enforced: values can be negative, see 2.3) |
| `menu` | (A,) | f32 | `compute_honest_menus` (low bound) | [0, 3] |
| `menu_high` | (A,) | f32 | `compute_honest_menus` (high bound) | [0, 3] |
| `menu_hidden` | (A,) | f32 | `compute_honest_menus` | {0, 1} |
| `menu_discard` (run10) | (A,) | f32 | `discard_menu.compute_discard_menu` | [0, 1] |
| `menu_discard_ratio` (run10) | (A,) | f32 | same | [0, 3] |

`A` is `env.action_space.n`: 500 for run07 and 640 for run10 (`hand_features.py:204`, `:213-221`).

### 2.1 The base keys (already computed in Rust)

- Entity widths and caps come from `jd:env/balatro_spec.py:33-67`: hand_card 15×8, joker 15×5, consumable 7×2,
  shop_item 9×10, pack_card 15×5. `D_GLOBAL = 235` (`jd:env/observation.py:96-103`).
- The buffer is `game._g.env_view(...)` element 0. It holds native-endian float32: global, then n_hand × 15,
  n_jokers × 15, n_cons × 7, n_shop × 9, n_pack × 15 (`jd:env/rust_observation.py:138-158`;
  `rs:jackdaw-py/src/lib.rs:347-372`, `encoder.encode(&gs)`).
- `_build_obs` (`jd:env/gymnasium_wrapper.py:494-510`):
  - `global = global_context.astype(np.float32)` makes a copy.
  - Each entity array is zero-padded to `max_count`, and **rows past `max_count` are dropped**. Examples: a 9+ card
    hand keeps its first 8 rows; a 6th joker (Negative) or a 3rd consumable is lost.
  - `entity_counts[i] = min(n, max_count)`.
- The column layout of `global` is in `jd:env/observation.py:26-48`. The formulas are in
  `rs:jackdaw-env/src/observation.rs` (1,392 lines; not re-read here, because the port keeps calling the encoder).

### 2.2 Python edits to `global`, in order

**(a) ObsCompat** (`scripts/obs_compat.py`). Every write is a Python float64 value stored into the float32 array.
`apply` (`:199-236`) runs on every reset and every step:

1. **The [21] rule** (`_reroll_rule`, `:238-254`).
   - In `selecting_hand`, after a `SelectBlind` step (type 2), or after `SellJoker` (9) or `UseConsumable` (11) when
     `_rr_read` is set, it reads `game.to_dict()`. If `round_resets.temp_reroll_cost` is not None, then
     `_rr = (0 if current_round.free_rerolls > 0 else round_resets.reroll_cost + current_round.reroll_cost_increase) / 10.0`.
     Otherwise `_rr = None`. In both cases `_rr_read = True`.
   - When `_rr` is not None and the phase is `selecting_hand` or `game_over`, it writes `glob[21] = _rr`.
   - Leaving to any phase other than `game_over` clears `_rr` and `_rr_read`. So does writing at `game_over`.
2. **In `selecting_hand`**: `_last_hand = (glob[c] for c in BLIND_COLS, float(st.blind_chips), st.blind_on_deck)`,
   with `BLIND_COLS = (18, 122..129)`. It then sets `_post_round = False` and `_prev = None` and passes the rest
   through.
3. **Outside `OUT_OF_ROUND`** (`round_eval`, `shop`, `pack_opening`, `blind_select`; that leaves `game_over`): it
   sets `_prev = None` and passes through.
4. **Out of round**, in this order:
   - **H drift.** If `_last_hand is None`, `_prev` is set, `action_type != 12` (RedeemVoucher), and the move is not
     `round_eval → shop`, then `rec.hands_left += hands - prev.hands` and the same for discards.
   - It sets `_prev = (phase, hands, discards)`.
   - **Round end.** If `_last_hand` is set, this is the first out-of-round step after hand play. It writes
     `rec = _Record(cols, bchips, chips=_finite(st.chips), hands_left, discards_left, next_on_deck=_NEXT_BLIND[on_deck], after_boss=on_deck=="Boss")`,
     then `_last_hand = None`, `_active = True` and `_post_round = True`.
   - `blind_select` sets `_post_round = False`.
   - If `_active`, it calls `_rebuild` (`:256-277`):
     - `v[13] = rec.hands_left / 10.0` and `v[14] = rec.discards_left / 10.0`.
     - `v[18, 122..129]` = the recorded columns.
     - `v[19] = log2(1 + chips)` (`_log_scale`, `:78-82`; negative x gives `-log2(1-x)`).
     - `v[20] = min(chips / max(bc, 1), 10.0) / 10.0`.
     - `base = best_hand_base_score(v, game)`: the first non-zero `v[211 + j]` in `HAND_ORDER` (Flush Five first,
       High Card last), with the exact integer `max(0, s_chips + l_chips*(L-1)) * max(1, s_mult + l_mult*(L-1))` at
       `L = int(game.hand_levels[name].level)` (`:101-114`). `game.hand_levels` is a `_view("hands")` read, made
       only when an indicator is set.
     - `v[226] = 0`; if `base > 0` and `bc > 0`, then `v[226] = min(log1p(base) / log1p(bc), 2.0) / 2.0`.
     - `v[234] = 0`; if `base > 0` and `rec.hands_left > 0`, then
       `v[234] = min(max(bc - chips, 0) / (base * rec.hands_left), 5.0) / 5.0`.
     - **D and A**: if `_post_round`, `rec.next_on_deck` is set, and the phase is `round_eval`, `shop` or
       `pack_opening`, then `v[6:10]` becomes the one-hot of `next_on_deck` (`_BOD_INDEX`: None→6, Small→7, Big→8,
       Boss→9). If `after_boss`, `v[130:133] = (1, 0, 0)`.
   - At a run start, `new_episode` gives the record `(hands 0, discards 0, no blind, chips 0)` with `_active = True`.
     So the reset observation already has `v[13] = v[14] = 0` and zeroed blind columns (`:175-182`).
   - The game state comes from `game_state(game)`, an `env_state` crossing (`:202`). `chips` is a float.
     `blind_chips`, `hands_left` and `discards_left` arrive as ints when they are whole numbers below 9e15
     (`rs:jackdaw-py/src/gym.rs:85-99`, `Num`). `StateSummary` holds them all as f64
     (`rs:jackdaw-env/src/reward.rs:10-28`).

**(b) `hide_in_base_obs`** (`scripts/honest_view.py:82-96`). It runs in **every** phase, on every reset and step,
through `_augment_honest`:
- If any card of `any_phase_hand` (the env's per-step `Game.hand` memo, read in every phase) is face down, it copies
  `global` and sets `g[232] = (face-up debuffed count) / (face-up count)`, or 0.0 if there are no face-up cards
  (float64, then float32).
- Otherwise `global` is unchanged.

The Rust encoder divides [232] by the whole hand size instead (`honest_view.py:85-88`).

### 2.3 `hand_summary` (61), run07 and run10 alike

Built by `compute_honest_features(cache, phase, bounds)` (`honest_view.py:126-145`), where
`bounds = score_bounds(cache, phase)` (section 2.4).

- `hand = any_phase_hand(cache)`, the hand in any phase.
- `low = None` if `bounds` is None; otherwise `(need, [(combo, low_total, low_hand_type)])`.
- `view` is the face-up hand cards, adapted, when `low` is not None; otherwise `[]`.
- `f[0:46] = features_from(game.deck, view, low)` (`hand_features.py:137-161`):
  - `f = np.zeros(46, float32)`.
  - **`deck_features`** (`:125-134`) loops over `Game.deck` (the draw pile, all its cards, in list order; one
    `_view("deck")` crossing). For each card, the rank id comes from `RANK_ID[c.rank]` (2..14, ace 14) and the suit
    from `c.suit`:
    - `f[28 + (rid-2)] += 0.25`
    - `f[41 + SUITS.index(s)] += 1/13`, with `SUITS = ["Spades", "Hearts", "Clubs", "Diamonds"]`.
    - Then `f[45] = len(deck) / 52`.
    - Under numpy 2.5.4 (NEP 50), `f[i] += py_float` adds in float32 with the addend first rounded to float32. So
      `f[41+s]` is the float32 sum of `n` copies of `f32(1/13)`, added one at a time (checked: type `numpy.float32`).
      The rank sums are exact (multiples of 0.25). Card order does not change either sum, because all addends are
      equal. `f[45]` is float64 division rounded to float32. A Stone card keeps its rank and suit in the view
      (`rust_view.py:8-9`), so it counts.
  - If `scored` (`low`) is None, the function returns here. So `f[0:28] = 0` outside hand play, or with no blind or
    no hand.
  - `best_per_type`: the maximum low total per hand type, over the combos in their sorted order.
  - `best_score` starts at -1 and `best_type` at "High Card". The **first** combo with a strictly greater score
    wins, so ties keep the earlier combo.
  - `f[0] = min(3.0, best_score / need)`. This is Python int/int true division, correctly rounded, then float32.
  - `f[1] = float(best_score >= need)`.
  - `f[2 + HAND_TYPES.index(best_type)] = 1.0`, with `HAND_TYPES` ordered High Card, Pair, Two Pair, Three of a
    Kind, Straight, Flush, Full House, Four of a Kind, Straight Flush, Five of a Kind, Flush House, Flush Five
    (`:61-62`).
  - `f[14 + idx] = min(3.0, score / need)` for each type in `best_per_type`.
  - `f[26], f[27] = draw_gaps(view)`, each divided by 5 (`hand_combos.py:371-381`):
    - straight gap: `5 - max over lows 1..10 of |{low..low+4} ∩ ranks|`, with the ace also counted as rank 1;
    - flush gap: `5 - max suit count`, floored at 0.
- `f[60] = (face-down cards in hand) / 8`, in every phase.
- If `bounds` is None or empty, the function returns here.
- Otherwise `best_per_type_high` is the maximum high total per type, and `best = max(...)`.
  - `f[46] = min(3.0, best / need)` and `f[47] = float(best >= need)`.
  - `f[48 + idx] = min(3.0, high / need)`.
- `f[1]`, `f[47]` and the one-hot columns are exactly 0 or 1.

Edge case: in hand play with every card face down, `bounds = (need, [])` and `low = (need, [])`. Then
`f[0] = min(3, -1/need)` is **negative**, `f[2] = 1` (High Card), `f[26] = f[27] = 1.0` (`draw_gaps([])` returns
(5, 5)), and `f[46:60] = 0`.

### 2.4 `score_bounds`: the what-if boards behind the summary and the menus

`honest_view.score_bounds(cache, phase)` (`honest_view.py:99-123`):
- It returns None unless `phase == "selecting_hand"`, the hand (memo) is non-empty, and `game.blind` (a
  `_view("blind")` read) is not None.
- `visible` holds the indices of the face-up cards.
- `need = max(1, int(blind.chips) - int(game.chips))`. Both `int()` calls truncate floats.
- If no card is visible, it returns `(need, [])`.
- `scorer = Scorer(cache, view="honest")`. The board hand is the face-up cards in order.
- `tooth = blind.key == "bl_tooth" and not blind.disabled`, and `money = int(game.dollars)`.
- For each combo of `structural_combos(scorer.hand)`, in sorted order:
  - `patch = {"dollars": money - len, "money": money - len}` under The Tooth.
  - `low, high = scorer.bounds(combo, patch)`. The patch is only validated, never applied (`rust_score.py:807-811`).
  - It appends `(tuple(visible[i] for i in combo), int(low.total), int(high.total), str(low.hand_type))`.

**`structural_combos(hand)`** (`hand_combos.py:329-368`) works on adapted cards and reads `base.id`, `base.suit` and
`base.nominal` (2-10 face value; J, Q and K are 10; A is 11).
- Groups by rank are sorted by (-count, -rank).
- Within a group, cards are sorted by -nominal. **The sort is stable, so ties keep the lower hand index.**
- It adds the top 2, 3 and 4 cards of each rank group; every pair of pairs; and each trips plus each pair of another
  rank.
- Straights: the representative of each rank is the first card by -nominal, and the ace also counts as 1. Every
  window low..low+4 for low in 1..10 adds the sorted representatives.
- Flushes: every suit with at least 5 cards adds its top 5 by -nominal.
- `top = sorted(range(n), key=-nominal)`, stable. It adds `(top[0],)` and the sorted `top[:5]`.
- The output is `sorted(set)`, lexicographic over tuples of indices.
- Every tie between equal-nominal cards (10, J, Q, K all have nominal 10) resolves to the lower index. This choice
  changes which cards are scored.

**`Scorer`** (`rust_score.py:501-882`), API route, `view="honest"` (`View("honest", hands_left_extra=0, tooth_precharge=False, drop_face_down=True)`, `:310-314`):
- `seed = take_seed()` gives None in the default copy mode (`BALATRO_SCORE_RNG` unset, `:92-96`, `:138-142`).
- `_init_api` (`:583-617`) applies only when `seed is None` and `phase == "selecting_hand"`. It falls back (returns
  False) if any `g._view("hand")` card has `facing == "back"`. That is flag F2: the face-down case goes to the dict
  route. Otherwise:
  - `frozen = g.clone()` (used only by `_d`, which production never reads) and `board = g.clone()`.
  - No `debug_set_hand`, because `hand is None`. No `debug_set(hands)`, because `extra = 0`.
  - If `board._view("blind").key == "bl_hook"`, it calls `debug_set_blind_disabled(True)` and re-reads the blind.
  - If the key is `bl_final_bell` (Cerulean Bell), it calls `debug_clear_forced_selection()`.
  - `hand_dicts = board._view("hand")`, `jokers = board._view("jokers")`, `live_dollars = int(g._g.dollars)`.
  - `tooth` is read from the board blind.
  - `self.hand = [adapt(d) for d in hand_dicts]`. `adapt` of a dict reads `base.id`, `base.nominal` and `base.suit`
    from the snapshot (`rust_view.py:103-117`).
  - `deterministic = is_static_deterministic(...)`, which is true when no joker (debuffed ones included) is in
    `CHANCE_JOKERS = {j_misprint, j_bloodstone, j_space, j_business, j_reserved_parking, j_8_ball}` and no
    **hand** card (not only the played ones) has center `m_lucky` or `m_glass` (`:248-249`, `:450-454`).
- `bounds(combo)` (`:803-818`):
  - If deterministic, it calls `score(combo)` once on the base board and returns `(s, s)`.
  - Otherwise it uses the low board, a clone of the base with `roll_bound = "low"` built once per Scorer, and the
    high board, a clone with `roll_bound = "high"` (`:619-626`).
- Each play is `_play` (`:685-728`) → `_trial` (`:679-683`): `t = board.clone()`. The honest view applies no money
  edit. Then `t.step(PlayHand(card_indices=combo))` and `s = t.last_score` (a `_view("last_score")` read).
- With `full=False` and `plan=None`, it returns `RsScore(s)` directly: `total`, `chips` and `mult` are floats from
  the JSON, and `hand_type` is a str.
- The trial step is a **real engine step** to the next decision point: it draws replacement cards, and on a clearing
  play it ends the round. Only `last_score` is read. A `NotPortedError` or `IllegalActionError` raised inside that
  step would propagate. Nothing catches it.

**Dict route** (official wheel, or a face-down card): `_init_dict` / `_edited_dict` (`:524-564`):
- `d = g.to_dict()`.
- The board hand is the live hand without its face-down cards. The dropped cards are **deleted**: they go to neither
  hand nor deck.
- `current_round.hands_left += extra`; The Hook's `disabled = True`; Cerulean Bell's `ability.forced_selection = None`
  on every hand card.
- `_board(key, edit)` (`:629-643`) is `g.clone().replace_state(d)` when the phase is unchanged, else
  `Game.from_dict(d)`.
- High board: `probabilities_normal = 1e9` and Misprint `min = max` (`:443-447`).
- Low board: one per `_LowPlan.key` (`:405-441`):
  - `N` is the largest certain constant odds among the reachable `glass` (4), `lucky_mult` (5) and `lucky_money`
    (15), else `1e-300`.
  - Per-joker odds are `N` or `1e308`, and Misprint gets `max = min`.
  - For uncertain Lucky or Glass streams, the stream states come from a search over candidates
    `round((i*0.6180339887498949) % 1, 13)` whose next `n` rolls (`rust_rng.rolls`) all stay at or above the
    threshold. The search is capped at 500,000 candidates and memoized process-wide in `_stream_cache` (`:386-402`).
- After every low play on a non-deterministic board, `_check_rolls` (`:774-792`) runs, using `to_dict` of the
  stepped clone and `rust_rng.count_advances`.
- A clearing play (`chips + total >= blind.chips`) takes the second clone, kept in the round (`:706-709`).
- `rust_rng.py` is the pure-Python LuaJIT TW223 and pseudohash port. Only this route uses it.

### 2.5 `menu`, `menu_high`, `menu_hidden` (A each)

`compute_honest_menus(table, bounds, live_hand(cache), A)` (`honest_view.py:148-164`):
- Three float32 zero arrays. If `bounds` is None, all three stay zero, `menu_hidden` included.
- `hidden_idx` holds the indices of face-down hand cards.
- For `i, fa in enumerate(table[:A])` with `action_type == 0` (PlayHand):
  `slot[tuple(card_target)] = i`, and `hidden[i] = 1` if the combo shares any index with `hidden_idx`.
- For each `(combo, lo, hi, _)` in the bounds: if `combo` has a slot `i`, then `low[i] = min(3.0, lo / need)` and
  `high[i] = min(3.0, hi / need)` (int/int, float64, then float32).
- A slot depends on the **table order**, so the action table (section 3) must be reproduced exactly.

### 2.6 `menu_discard`, `menu_discard_ratio` (run10, A each)

`compute_discard_menu(cache, phase, bounds, table, A, draws=6, memo=self.memo)` (`discard_menu.py:270-305`). Both
arrays stay zero, and no RNG is drawn, unless all of these hold:
- the phase is `selecting_hand`;
- `bounds` is not None and `bounds[1]` is non-empty;
- **`memo.get(0) > 0`**: the stale 42404f6 `discards_left` (section 7). It is None, read as 0, until the episode's
  first PlayHand. After that it holds `game.discards_left` as it stood just before the last PlayHand.
- no hand card is face down;
- `best_s < need`, where `(best, best_s) = max(((combo, lo) ...), key=lo)`. Python's `max` returns the first maximal
  item, in the bounds order;
- `deck = list(game.deck)` is non-empty. This is a **second** `_view("deck")` read in the step.

When the menu proceeds:
- `gs = {"hands_left": max(0, game.hands_left - 1), "discards_left": game.discards_left}`, both live.
- `slots` maps Discard (type 1) combos in `table[:A]` to their index.
- `rng = np.random.default_rng(_state_seed(hand, deck, need, gs))` (`:239-242`):
  - `key = repr(([(rank_id, str(base.suit), ability["name"]) for c in hand], len(deck), need, hands_left, discards_left))`
  - The seed is `zlib.crc32(key.encode())`, an unsigned 32-bit integer.
  - `ability["name"]` comes from `center_name(card.key)` in `centers.json`: "Default Base", "Bonus", "Mult",
    "Wild Card", "Glass Card", "Steel Card", "Stone Card", "Gold Card" or "Lucky Card".
  - Test vector: `([(14, 'Spades', 'Default Base'), (13, 'Hearts', 'Glass Card'), (10, 'Clubs', 'Default Base')], 41, 285, 2, 3)`
    gives crc32 `2714800363`, and `default_rng(2714800363).choice(41, size=2, replace=False)` gives `[7, 28]`.
- For each `keep` in `keep_sets(hand, best)` (`hand_combos.py:384-424`, sorted unique tuples):
  - `disc` is the indices not in `keep`. If it is empty or has no slot, the keep is skipped **without drawing**.
  - `kept = [hand[j] for j in keep]`.
  - Six times:
    - `idx = rng.choice(len(deck), size=min(len(disc), len(deck)), replace=False)`, **unsorted**: the order is the
      sampler's, see 5.2.
    - `s = best_low(cache, kept + [deck[j] for j in idx])`.
    - `hits += s >= need` and `total += min(3.0, s / need)`, accumulated in float64.
  - Then `p[i] = hits / 6` and `ratio[i] = total / 6`, float64 then float32.
- `best_low` (`discard_menu.py:250-260`):
  - It builds `Scorer(cache, hand=cards, view="discard")`, with
    `View("discard", hands_left_extra=0, tooth_precharge=True, drop_face_down=True)`.
  - On the API route that is `board.debug_set_hand([sort_id...])`: kept cards first, then the drawn cards in `idx`
    order. Cards from the deck enter face up, and the hand cards not taken go to the deck's end, so the deck length
    stays the same (`rs:jackdaw-py/src/lib.rs:507-512`). Then the Hook and Bell edits.
  - `structural_combos(scorer.hand)` runs on the **board** hand, so the order (kept then drawn) decides ties.
  - `Scorer.low(combo)` (`rust_score.py:820-826`) uses the base board if deterministic, else the `roll_bound="low"`
    board.
  - `_trial` applies `debug_set(money=live_dollars + len(combo))` under a live The Tooth, which cancels the engine's
    charge.
  - The result is the maximum of `int(total)`.
- `keep_sets` (`hand_combos.py:384-424`):
  - Candidates: `best` itself if it has at least 2 cards; all paired cards; every 4-of-5 straight window (ace also
    as 1, one representative per rank by -nominal); the top 5 by -nominal of every suit with at least 4 cards; and
    `top[:max(3, n-5)]`.
  - A keep that would discard nothing is dropped. One that would discard more than 5 is padded with the highest
    cards not already in it.
  - The result is `sorted(set(out))`.

---

## 3. Action table, flattening and mask

### 3.1 Table: `CompatGymEnv._enumerate_actions(mask, info)` (`compat_env.py:263-325`)

Inputs come from `env_view`'s mask parts, `_action_mask_to_game` (`jd:env/balatro_env.py:273-282`): `type_mask[23]`,
`card_mask[n_hand]`, `entity_masks{type: bool[n]}`, `min_card_select`, `max_card_select` and `forced_card`. The
function also reads `game = info["game"]`, `rng = self._np_rng`, `phase = game.phase` (a crossing) and
`len(game.jokers)` (a `_view("jokers")` read **on every step**). It sets `self.last_mask = mask`.

The type sets come from the spec (`jd:env/gymnasium_wrapper.py:70-92`; `jd:env/balatro_spec.py:70-176`):
- SIMPLE = {2, 3, 4, 5, 6, 7, 19, 20, 21}
- ENTITY_ONLY = {8, 9, 10, 12, 13, 15, 16, 17, 18, 22}
- CARD_ONLY = {0, 1}
- TARGETED = {11: "consumables", 14: "pack_cards"}

For `t` in 0..22, in this order:
- **Edit (a):** `t ∈ {21, 22}` is skipped.
- **Edit (b):** for `t ∈ {15..20}` (idle types), `type_mask` is **ignored**. The entries come from
  `py_idle_entries(phase, len(card_mask), len(game.jokers))` (`:166-177`):
  - In `selecting_hand` with more than one card: 19 and 20 untargeted; 17 for each `e` in 1..n-1; 18 for each `e`
    in 0..n-2.
  - In `selecting_hand` or `shop` with more than one joker: 15 for each `e` in 1..nj-1; 16 for each `e` in 0..nj-2.
- If `type_mask[t]` is false, the type is skipped.
- **Edit (e):** types 9 and 10 are skipped in `round_eval`.
- SIMPLE: one untargeted entry.
- ENTITY_ONLY: one entry per True index of `entity_masks[t]`, ascending.
- CARD_ONLY: `legal_cards = nonzero(card_mask)` (cached for the step).
  `_card_actions(t, None, legal_cards, min, max, rng, forced)` goes to `_unfiltered_card_actions`, which drops the
  forced filter. In `_orig_card_actions` (`:97-104`):
  - `first, stop = _selection_sizes(n, min, max)`, i.e. `upper = min(n, max)`, `lower = min(min, upper)`, giving
    `range(lower, upper+1)` (`jd:env/gymnasium_wrapper.py:100-104`).
  - The combos are `itertools.combinations(legal_cards, k)` for `k` ascending, each lexicographic.
  - If there are more than `CARD_COMBO_BUDGET = 218`, `_subsample` is called: `rng.choice(len, size=218, replace=False)`,
    then `sort()`, then the items in index order (`:67-73`).
  - Up to 8 cards there are at most 218 combos, so no draw. 9 cards give 381 combos, so a draw.
- TARGETED: for each legal entity `e` (ascending):
  - `game._g.consumable_target_info(area, e)`; a `ValueError` skips the entity.
  - If the entity needs targets: `_card_actions(t, e, legal_cards, min_cards, max_cards, rng)`, with the same budget
    and RNG.
  - **Edit (c)** (Aura): otherwise, if `_is_aura(game, area, e)` (a `game.consumables` or `game.pack_cards` view
    read; key `c_aura`), one `(t, e, (i,))` entry for each hand card `i` (memoized `hand_view`) whose `edition is None`.
  - Otherwise one `(t, e)` entry.
- Whole table: if `len > _jw.MAX_ACTIONS` (500 or 640), `_subsample(actions, MAX_ACTIONS, rng)`, sorted.
- The RNG order inside a step is: t=0's draw, t=1's, then each targeting entity, then the whole table. The RNG
  persists across steps and across unseeded resets.

An 8-card hand with no jokers or consumables gives 218 + 218 + 7 + 7 + 1 + 1 = 452 entries.

The Rust engine already has a table builder: `rs:jackdaw-env/src/gym.rs:286-530` (`ActionTable::enumerate_with`),
exposed as `_core._enumerate_actions` and `Game.action_table` (`rs:jackdaw-py/src/lib.rs:298`, `:775-805`). It is
**upstream's** table: a `Xoshiro256` sampler, `const MAX_ACTIONS = 500` and `const CARD_COMBO_BUDGET = 200`
(`gym.rs:14-16`). It has none of edits (a)-(e): types 21 and 22 present, idle types from the Rust mask, no Aura
expansion, sells at round eval. It has no 640 option, no 218 budget and no numpy sampler. The native port must build
the compat table itself.

### 3.2 Base mask and RunWrapper mask

- `CompatGymEnv.action_masks()` (upstream `jd:env/gymnasium_wrapper.py:391-394`) returns
  `_MASK_TABLE[min(len(table), MAX)].copy()`: the first `len(table)` slots are True.
- `RunWrapper.action_masks()` (`balatro_wrappers.py:214-230`) starts from that mask, then:
  - sets every idle-type entry (15..20) to False;
  - if nothing is left, restores the base mask;
  - if `forced = last_mask.forced_card` is not None, sets False on every PlayHand or Discard entry whose
    `card_target` lacks the forced card (Cerulean Bell).
- `HandSummaryWrapper.action_masks` passes through (`hand_features.py:225-226`).
- `info["action_mask"]` is the **base prefix mask**, not this one. MaskablePPO calls `action_masks()`.

---

## 4. Reward and `info`

**Reward** (`balatro_wrappers.py:280-305`; constants at `:170-181`). The base env's reward is computed but ignored.
- `r = -0.02` for every agent step (0 when scripted).
- `+1.0` when the previous phase was `selecting_hand` and the new phase is neither `selecting_hand` nor `game_over`.
- `+1.0 * (ante - max_ante)` when the ante rises.
- A terminal step adds `+10` if won (`_won` or `cache.won`, which is `game_state().won`; the G260-safe
  `run_won`, `rs:jackdaw-env/src/reward.rs:30-36`), else `-1`.
- A truncated step adds `0.0`.
- A dead end gives `r_step` only, with `truncated=True`.
- The reward is returned as a Python float.

**`info` keys:**

| Key | When | Source |
|---|---|---|
| `action_mask` | every step and reset | base prefix mask (`compat_env.py:250`) |
| `not_ported` | engine NotPortedError | `compat_env.py:251-253` |
| `balatro/ante_reached`, `balatro/rounds_beaten`, `balatro/won`, `balatro/refused` | episode end | `compat_env.py:254-259`. `rounds_beaten` counts `Transition.blind_beaten` (hand play to round eval, `jd:env/rewards.py:281-289`) |
| `run/blinds_beaten`, `run/ante`, `run/won`, `run/agent_steps`, `run/action_counts` | terminated or truncated | `balatro_wrappers.py:244-250` |
| `run/dead_end` | `a >= len(table)` | dict with action, table_len, phase, ante, blind_on_deck, blind key, dollars, hand count, hand_size, joker keys, consumable keys, shop count, seed_prefix, episode_count, step_count (`:252-267`) |
| `score/checks`, `score/matches`, `score/mismatch_random`, `score/mismatch_view`, `score/mismatch_unexplained` | every checked play, and the episode end | per-episode counters (`hand_features.py:285-327`) |
| `score/last` | every checked play | `((low, high), actual, ",".join(reasons))` |

The honest check (`hand_features.py:285-304`):
- `actual = int(game.last_score.total)` (a `_view("last_score")` read after the step).
- The check matches when `low <= actual <= high`. Otherwise it counts as `mismatch_view` if there are reasons
  (`the_hook` when the blind is The Hook and not disabled; `hidden` when any hand card is face down) and as
  `mismatch_unexplained` if not.
- `mismatch_random` is never counted in honest mode.
- If `last_score` is None, nothing is recorded.

---

## 5. Randomness in Python, per step

There are exactly four sources.

| Generator | Seeding | Drawn by | Notes |
|---|---|---|---|
| `CompatGymEnv._np_rng` (numpy `Generator(PCG64)`) | `default_rng()` from OS entropy at construction; `default_rng(seed)` at a seeded reset; kept across unseeded resets (`compat_env.py:192`, `:217-218`) | `_subsample` in table building (3.1) | Used only when a type has more than 218 combos or the table exceeds MAX_ACTIONS. Training's unseeded resets make it non-reproducible today |
| discard-menu generator | `default_rng(crc32(repr(state)))`, fresh per decision (`discard_menu.py:290`) | `rng.choice(len(deck), k, replace=False)`, 6 per scored keep | Section 2.6 |
| `rust_score._nopeek_seeds` | `itertools.count()`; only in `BALATRO_SCORE_RNG=independent` | one `take_seed()` per Scorer build | Default copy mode takes none (`rust_score.py:93-96`, `:138-142`). In independent mode every Scorer takes the dict route (`:587`) |
| the engine's own RNG | in the game state | the trial `step` on board clones | Copy mode: a deterministic board scores with the live RNG unadvanced. The bound boards draw nothing for chance rolls (`jd:core/game.py:179-187`); card and pack choices still draw from the clone's RNG (not observed). The live game is never advanced by the wrappers |

Also present but unused: `self._rng = Xoshiro256(seed)` and `gymnasium.Env.np_random` (seeded at reset), and
`random.choice` (only with more than one back or stake).

### 5.1 numpy `default_rng` / PCG64: what the port must copy

`default_rng(int)` passes the integer through numpy's `SeedSequence` (hashmix) into `PCG64` (XSL-RR 128/64). The port
needs **numpy's SeedSequence → PCG64 derivation**, not only PCG64. Test vectors (numpy 2.5.4):

| seed | PCG64 state | inc | first `random_raw()` | `choice(44,3)` twice |
|---|---|---|---|---|
| 0 | `0x1aa1b5345996452d09585eb7a69561e3` | `0x418ddadb3af71a82588133bc447873a9` | `0xa30febcfd9c2825f` | `[27,22,35]`, `[0,3,1]` |
| 100000 | `0x1535f33e960a452d75ca3694f2e68923` | `0x4005b5e99739bed3667c64b34b1d82f5` | `0x203d426f28c01e11` | `[17,6,5]`, `[1,41,36]` |
| 3735928559 | `0x6a54ed6788123dbc9cf550d186e00da0` | `0xe0c9873e597161c40c88aca5b89813bf` | `0x597f5c2921aed90c` | `[43,5,15]`, `[8,40,36]` |

### 5.2 `Generator.choice(n, size=k, replace=False)`, with p None and n ≤ 10000

Every call in this stack has `n ≤ 10000`. The algorithm below was verified bit for bit against numpy: 0 mismatches
over seeds {0, 1, 12345, 4000000000, 2^31+7} × (n, k) ∈ {(9,5), (44,3), (44,5), (381,218), (700,640), (5,5), (2,2),
(10,1), (452,400), (1585,218), (9999,500), (10000,640)} × 3 consecutive calls (`/tmp/nobs_check/floyd.py`).

```
next_u32: buffered. If a high half is pending, return it. Otherwise draw u64 = next64(),
          keep hi = u64 >> 32 pending, and return lo = u64 & 0xFFFFFFFF.
          The buffer persists across calls on the same Generator.
bounded(rng):                       # inclusive [0, rng]; Lemire 32-bit
    if rng == 0: return 0           # no draw
    if rng == 0xFFFFFFFF: return next_u32()
    ex = rng + 1; m = next_u32() * ex (u64); lo = m & 0xFFFFFFFF
    if lo < ex:
        th = (0xFFFFFFFF - rng) % ex
        while lo < th: m = next_u32() * ex; lo = m & 0xFFFFFFFF
    return m >> 32
choice(n, k):                       # Floyd's algorithm, then a shuffle
    out = []; chosen = set()
    for j in n-k .. n-1:
        v = bounded(j); if v in chosen: v = j
        chosen.add(v); out.append(v)
    for i in k-1 down to 1:         # shuffle=True
        jj = bounded(i); swap(out[i], out[jj])
    return out
```

The table subsample then sorts the indices. The discard menu uses the shuffled order as it is.

### 5.3 crc32

`zlib.crc32` is the standard IEEE CRC-32 of the UTF-8 bytes of the `repr` string. Every character is ASCII for these
names. Python's `repr` writes tuples and lists as `(a, b)` and `[x, y]` with `, ` separators, and strings in single
quotes. None of the playing-card names contains a quote.

---

## 6. Python-to-Rust calls per step

Every `Game.<view>` property is one `_g.view(name)` call that returns JSON text. Python then runs `json.loads` and the
recursive `_from_json`, and builds `CardView`s where the view holds cards (`jd:core/game.py:271-337`). Measured costs
are in `score_api/build.md:124-162`: about 20 crossings per step on run07 and 122-137 on run10, and `Game._view` is
61-64% of the step on the API route.

| Layer | Call (`_g.` method) | When |
|---|---|---|
| BalatroEnvironment | `factored_to_engine(t, e, cards)` → JSON | every step |
| | `step(json)`, then `env_state()` (discarded) | every step |
| | `env_view("vanilla", True)` → obs bytes, rows, mask parts, state parts, shop splits | every step and reset (`Game.new` at reset) |
| CompatGymEnv `_enumerate_actions` | `phase`; `view("jokers")` | every non-terminal step and reset |
| | `consumable_target_info(area, e)` | per legal UseConsumable or PickPackCard entity |
| | `view("consumables")` or `view("pack_cards")` (Aura check); `view("hand")` (memo) | per non-targeting entity |
| ObsCompat | `env_state()` | every step and reset |
| | `snapshot()` (`to_dict`) | in hand play after SelectBlind; after SellJoker or UseConsumable once the round was read |
| | `view("hands")` | out of round, when a hand-type indicator is set |
| RunWrapper StateCache | `env_state()` (once per step, lazily) | every step and reset |
| HandSummary, before the step | `view("blind")` (`honest_mismatch_reasons`); `discards_left` (memo, on PlayHand) | on a scored PlayHand |
| HandSummary, after the step | `view("last_score")` | on a checked play |
| `_augment_honest` | `view("hand")` (the env memo, read in **every** phase) | every step |
| | `view("blind")`, `chips`, `dollars` | hand play |
| | `view("deck")` (`compute_honest_features`) | every step, in all phases |
| Honest Scorer (API route) | `phase`; `view("hand")`; `clone()` ×2; `view("blind")` (×2 under The Hook); `debug_set_blind_disabled`; `debug_clear_forced_selection`; `view("hand")`; `view("jokers")`; `dollars` | once per hand-play decision |
| | `clone()` (with `roll_bound` set) for the low and high boards | once each, if not deterministic |
| | per combo, per board: `clone()`, `step(json)`, `view("last_score")` | 1 board (deterministic) or 2 |
| Discard menu (run10) | `hands_left`, `discards_left`, `view("deck")` | when the gates pass |
| | per drawn hand (keeps × 6): a Scorer build as above plus `debug_set_hand(ids)`; per structural combo `clone()`, `debug_set("money", ·)` (The Tooth only), `step`, `view("last_score")` | |
| Dict route instead | `snapshot()`, `replace_state(json)` or `Game.from_snapshot(json)`, and `snapshot()` of stepped clones for the roll checks | official wheel, or a face-down hand |

---

## 7. State that depends on order or carries across steps

- **`CompatGymEnv`**:
  - `_np_rng`: its state and its 32-bit buffer.
  - `_action_table`: the next step's index meaning and the menu slots.
  - `last_mask`: the forced card.
  - `_hand_memo`: cleared at every reset and step.
  - `_episode_max_ante`, `_episode_blinds_beaten`, `not_ported_count`, `hand_reads`.
- **`ObsCompat`**: `_rec` (hands, discards, blind columns, blind chips, chips, next blind on deck, after-boss flag),
  `_active`, `_post_round`, `_last_hand`, `_prev`, `_rr`, `_rr_read`. The H drift and the record depend on the
  previous step's phase, hands and discards. That makes the observation a function of the history, not of the state
  alone.
- **`BalatroEnvironment`**:
  - `_episode_count` sets the unseeded game seed.
  - `_step_count` triggers the 600 cap.
  - `_state` is the next step's `prev_state`.
  - `_free_moves` is inert with no cap.
- **`RunWrapper`**: `_blinds`, `_max_ante`, `_prev_phase`, `_won`, `_last_obs`, `_agent_steps`, `_action_counts`,
  and the `StateCache` (invalidated after every step and reset).
- **`HandSummaryWrapper`**:
  - `_scored`: combo → (low, high), behind the current observation, used by the next step's check.
  - `score_check` counters.
  - **`memo`** (`DiscardsLeftMemo`): None at reset. Each PlayHand stepped through this wrapper writes the live
    `discards_left` read **before** that play. It gates the whole discard menu (2.6). On a fresh episode the menu
    stays zero until the first play, and later rounds see the value from the last play, not the live counter.
- **Module globals**: `rust_score._stream_cache` (a dict-route memo; does not change outputs),
  `rust_score._nopeek_seeds` (independent mode), `_route`, `_rng_mode` and `_guard` (set from the environment at
  import), and the `lru_cache`s in `compat_env` and `jd:gymnasium_wrapper` (pure).
- **`_last_obs` on a dead end**: RunWrapper returns the previous **base** observation, and HandSummaryWrapper
  re-augments it from the unchanged game.

---

## 8. Score-API wheel vs official 0.2.3

| Piece | Official 0.2.3 | Score-API wheel |
|---|---|---|
| Base env, table, mask, ObsCompat, RunWrapper, `hide_in_base_obs`, `deck_features`, the menus' slot logic | same | same |
| Honest Scorer, no face-down card | dict route: `to_dict`, `replace_state`, `_LowPlan` stream search, `_check_rolls`; can raise `BoundsRouteError` | API route: clone, setters, `roll_bound` boards; never raises a bounds error |
| Honest Scorer, face-down card in hand | dict route | dict route (F2) |
| Discard Scorer (`best_low`) | dict route: per Scorer `to_dict` plus a `replace_state` per board | API route: `debug_set_hand`; falls back to the dict route if the setter raises |
| Deterministic-board play | `replace_state` board, then trial clone, `step`, `last_score` | clone board, then trial clone, `step`, `last_score` |
| Selection | `api_available()` false | `api_available()` true and `BALATRO_SCORE_ROUTE != dict` |

Outputs are claimed equal (`rust_score.py:36`; the oracle in `score_api/build.md`), except where the dict route fails
closed.

---

## 9. The other `make_env` variants

| Flag | Stack | Extra work per step |
|---|---|---|
| `hand_features=True` (legacy) | `HandSummaryWrapper(scored_menu=False, honest=False)` | `score_structural` (`hand_features.py:100-115`) builds `Scorer(view="legacy")`: `hands_left + 1` through `debug_set(hands=…)`, Tooth precharge, Hook and Bell edits, face-down cards kept. One `score(combo)` per structural combo, with the live RNG in copy mode, so it **sees the real roll**. `need = max(1, int(blind.chips) - int(game.chips))`. `compute_features` gives 46 values (`f[0:28]` from the scores, `f[28:46]` the deck). The score check uses `mismatch_reasons` (`rust_score.py:900-915`) and counts `mismatch_random` |
| `scored_menu=True` | legacy summary plus `obs["menu"]` (A) | `compute_menu` (`hand_features.py:172-185`): `menu[i] = min(3, score/need)` on PlayHand slots |
| `honest_menu=True` | run07 (this note) | |
| `discard_menu=True` | run10 (requires `honest_menu`, `hand_features.py:202-203`) | |
| `shop_actions=True` | `ShopActionsWrapper` from `scripts/shop_view.py` adds `obs["shop_actions"]` (32, 62) | **Broken on 0.2.3 in this branch.** It reads `self.env.raw_state` (`shop_view.py:127-128`, `:148`), which RunWrapper no longer has (wrapper note 9). `describe` imports `jackdaw.engine.economy.can_afford` and the per-entity encoders `jackdaw.env.observation.encode_*` (`:77-78`); the 0.2.3 package has neither (`jd:engine/` holds only `actions.py` and `data/`). The 0.2.3 version is `scripts/rust_shop_view.py` on branch `jackdaw-rust-upgrade` (Stage 3 step 9). It rebuilds 42404f6's entity encoders in Python and restores `PER_FRAME_FIELDS` (Swashbuckler `mult`, Stencil and Throwback `x_mult`) in the shop rows only (`upgrade:scripts/rust_shop_view.py:12-17`, `:90-106`) |
| `full_combos=False` | legacy budget of 200 | random dropout on every 8-card step, so `_np_rng` draws every step |
| `mask_idle=False` | idle actions stay legal | |

`scripts/train_ppo_baseline.py` can also add `ScriptedShopWrapper` (`--shop`, run08), which is outside the two envs
in scope.

The files this note depends on are byte-identical between this branch and `jackdaw-rust-upgrade` (9594be8), except
`rust_score.py` and `rust_view.py`. On `jackdaw-rust-upgrade`:
- `rust_score.py` lacks the API route.
- `rust_view.py` adds Stage 3's cost and sticker fields to `RsCard`.

---

## 10. Precision checklist for the port

- **float32 storage**: every Python feature value is computed in float64 (Python float) and rounded once to float32
  on assignment. The exception is the `deck_features` suit and rank accumulation, which is in float32 (NEP 50; 2.3).
- **Division**: `score / need` is Python int/int true division, correctly rounded from exact integers. It equals an
  f64 division only while both operands are below 2^53, which holds for Red Deck White Stake through Ante 8. That is
  an assumption to state in the port. `int(total)`, `int(blind.chips)` and `int(game.chips)` truncate f64. An
  infinite or NaN value would raise in Python.
- **Accumulation order**:
  - `discard_menu.total`: float64 sum over 6 draws, in draw order.
  - `best_per_type` and `best_score`: first-maximum semantics over the sorted combo order.
  - `max(..., key=lo)` in the discard menu: the first maximum.
- **libm**: `math.log2`, `math.log1p` (ObsCompat [19], [226]) and `math.log2` in `_log_scale` call the platform libm.
  Rust's `f64::log2` and `ln_1p` should call the same libm on the same machine, but this is not guaranteed across
  macOS and Linux. Run the oracle on both machines.
- **Ties** in `structural_combos` and `keep_sets` depend on Python's stable sort by -nominal and on hand order. In the
  discard boards they depend on the kept-then-drawn order.
