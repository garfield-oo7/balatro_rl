# Piece O: ObsCompat, the [232] fix, RunWrapper reward and info, the score check

10 Nov 2026, Opus 5.5 sub-agent, branch `worktree-agent-a40a446951a1664a5` (reset to `rust-native-obs` 16c23f3). Brief:
`BRIEF_common.md` and the coordinator's piece-O brief. Spec: `../scratch/wrappers.md` sections 1.1-1.2, 2.2, 4, 7.

## Result in one paragraph

`obscompat.rs` reproduces piece O's Python bit for bit on every recorded point. **G1-O** replays the four fx1 files
in order from each reset: 3,688 records (3,588 steps, 100 games), with 0 differences in all 235 `global` columns
(bits), ObsCompat's fields, RunWrapper's fields, the score counters, the reward (bits), term, trunc and the whole
`info`. A second recording by this piece covers branches fx1 does not reach: 447 records from the run07 Python stack
with injected states. It also gives 0 differences, and it covers 70 dead ends, 41 rewrites of [232], the [21] rule in
hand play (141) and at game over (13), and 12 step-cap truncations. Branches not exercised are listed in section 5.

## 1. What was built

| Path | What |
|---|---|
| `native/crates/balatro_native/src/obscompat.rs` | the piece (signatures of `pieces/A.md` section 2), 8 unit tests |
| `native/crates/balatro_native/tests/O_fixtures.rs` | G1-O: the sequential replay over `$NOBS_FX_DIR` with a branch census |
| `tests/test_native_O_ref.py` | (1) pytest: 4 tests that check the Python constants against the values copied into the Rust; (2) CLI: the reference recorder for the branches fx1 does not reach (section 4) |

Interface notes (all inside `obscompat.rs`; no shared file changed):
- The field names follow A.md section 2. The stub's types were changed to Python's: `Record.hands_left` and
  `discards_left` are `i64` (Python ints, `int(st.hands_left)`, then `+=` of ints); `blind_cols` is `[f64; 9]`; slots
  are `Option<Slot>` (Small/Big/Boss, serde); `last_hand: Option<LastHand { cols, blind_chips, on_deck }>`;
  `prev: Option<Prev { phase, hands, discards }>`. `ObsCompat::default()` equals `new_episode()`, as the Python
  constructor. The JSON shape of `state_json` changes accordingly.
- `apply` takes `prev_state` for the frozen signature. The Python never reads it (`obs_compat.py:199-236`).
- `RunWrapperState::dead_end` returns the reward `r_step`. The caller sets `(terminated, truncated) = (False, True)`,
  as `native.rs` already does. `dead_end_record` is public.
- Constants that are public in the Rust: `R_*`, `SCORE_KEYS`, `HAND_BASE`, `BLIND_COLS`, the action types.

## 2. The Python replaced (exactly)

| Python | Rust |
|---|---|
| `obs_compat.py:175-182` `new_episode` | `ObsCompat::new_episode` |
| `:199-236` `apply` (H drift, round-end record, post-round flag, active) | `ObsCompat::apply` |
| `:238-254` `_reroll_rule` ([21]) | `reroll_rule`. It reads `round_resets.temp_reroll_cost`/`reroll_cost` and `current_round.free_rerolls`/`reroll_cost_increase` from the state. `to_dict` writes them with `num()`, which round-trips the f64, so the result equals the `to_dict` read |
| `:256-277` `_rebuild` (classes H, B, C, D, A; [226], [234]) | `rebuild` |
| `:101-114` `base_score_at`, `best_hand_base_score` | same names, exact i128 |
| `:78-86` `_log_scale`, `_finite` | `log_scale`, `finite` |
| `:117-125` `_Record` | `Record` |
| `:144-197` `record_from_fields`, `installed` | **not ported**: the native env never installs a foreign state. `_active` is set only by `new_episode` and the native round end, so the "not active" pass-through cannot occur |
| `honest_view.py:82-96` `hide_in_base_obs` | `hide_in_base_obs`. In every phase: the hand area's `facing == Back`, `debuff`; face-up debuffed / face-up count as int/int true division (0.0 with no face-up card) |
| `honest_view.py:167-176` `honest_mismatch_reasons` | same name. `blind_name(key) == "The Hook"` is `key == "bl_hook"` (the only key with that name in `blinds.json`, pinned by a pytest). `StateCache.hand` is `()` outside hand play, so "hidden" is reported only in `selecting_hand` |
| `balatro_wrappers.py:232-242` `reset`, `:244-250` `_episode_end_info`, `:252-267` `_dead_end_record`, `:269-305` `step` (reward, win, `run/*`) | `RunWrapperState::{reset, before_step, after_step, dead_end}`, `dead_end_record` |
| `hand_features.py:266-283` `_pending_check` | `pending_check` (`_scored` is a dict, so a repeated combo takes its last value: the lookup searches from the end) |
| `hand_features.py:285-304` `_record_check` (honest branch), `:325-327` | `record_check`, `score_counters_info`. `checks += 1` comes before `int(total)`, which can raise; a None `last_score` writes and counts nothing |

Arithmetic: f64, then one rounding to f32 on the store. Python's `min`/`max` return the first argument unless the
second strictly wins, so `py_min`/`py_max` are used (this matters for NaN and -0.0). `max(bc - chips, 0)` gives the
int 0 when the difference is negative, so that branch takes int/int division. `int(float)` goes through `pyint`.
`math.log2`/`math.log1p` only receive positive finite arguments here, where CPython calls the platform's
`log2`/`log1p`. Rust's `f64::log2`/`ln_1p` call the same libm functions.

## 3. Info: key order and Python types (for the Python wrapper)

- Step `info`, in insertion order: `action_mask`, `not_ported` (when raised), `balatro/ante_reached`,
  `balatro/rounds_beaten`, `balatro/won` (episode end), `run/blinds_beaten`, `run/ante`, `run/won`, `run/agent_steps`,
  `run/action_counts` (episode end), then `score/last` (a checked play) and the five `score/*` counters in
  `SCORE_KEYS` order (a checked play, or the episode end without a pending check).
- Dead end: `run/dead_end` (a dict: action, table_len, phase, ante, blind_on_deck, blind, dollars, hand, hand_size,
  jokers, consumables, shop, seed_prefix, episode_count, step_count), then the five `run/*` keys with `won=False`, then
  the `score/*` counters. **No `action_mask` key.** `blind_on_deck` and `blind` are `str(...)`, so they can be
  `"None"`; `blind` is `""` for a blind without a key.
- **`run/action_counts` is a plain `dict`, not a `Counter`** (`balatro_wrappers.py:249`: `dict(self._action_counts)`;
  pinned by `test_action_counts_info_is_a_plain_dict`). The brief said Counter; the source says dict. It is
  `InfoValue::Map` in first-seen order. The Python wrapper should rebuild a `dict`.
- `score/last` is `InfoValue::Tuple([Tuple([Int low, Int high]), Int actual, Str reasons])`: Python's
  `((low, high), actual, ",".join(reasons))`. The wrapper should rebuild tuples, not lists.
- The recorder's `canon` sorts dict keys, so **no fixture can verify key order**. The order above follows the
  Python code, and the Rust builds it the same way.
- What the fixtures verify about types: dict vs Counter (`canon` keeps `__type__`; fxO checks it). Tuple vs list is
  **not** checked by a fixture: fx1 writes tuples as lists, and the comparison reads both as sequences. The tuple
  typing comes from the source (`hand_features.py:299`). G1-O also asserts that our `score/last` is
  `Tuple(Tuple(Int, Int), Int, Str)` on all 674 checked plays, and that `run/action_counts` is a `Map`.

## 4. Tests and numbers (Mac, release, `q.sh O`, 10 Nov)

| Test | Records / cases | Differences |
|---|---|---|
| unit (`cargo test --lib obscompat`) | 8: HAND_BASE order = `HandType::ALL` names, `base_score_at` incl. levels ≤ 0, `py_min`/`py_max` on NaN/-0.0, `log_scale`, first-seen `action_counts`, `_scored` last-value lookup, `record_check` with no `last_score`, `new_episode` | 0 |
| **G1-O fx1** (`tests/O_fixtures.rs`) | run07_ckpt 1,588, run07_rand_chain 284, run10_ckpt 1,532, run10_rand_chain 284 = **3,688 records, 3,588 steps, 100 games**; 866,680 `global` values | **0** |
| **G1-O fxO** (same test, `NOBS_FX_DIR=~/jru/native_obs/agents/O/fxO`) | `o_ref.jsonl.gz`: 40 games (seeds 785901-785940), **447 records, 407 steps**; 105,045 `global` values | **0** |
| pytest `tests/test_native_O_ref.py` | 4 constant pins | pass |
| the whole crate (`cargo test --release`, fx1) | piece A's tests too | all pass |

Compared per record: `global` all 235 columns (f32 bits) after `apply` and `hide_in_base_obs`; `fx.obs_compat`
(normalised canon: floats by bits, tuples and lists both read as sequences); RunWrapper `rw_*` and `score_check` from
`fx.counters`; the reward (repr parsed, bits); term and trunc; the whole `info` (normalised canon, `action_mask` by its
`arr_hash`). The replay reconstructs the base env's term and trunc from the snapshot (`done or won`; step count ≥ the
cap, or `not_ported`) and `balatro/*` with piece A's `step_info` from the recorded episode stats.

**The fxO recording** (`python tests/test_native_O_ref.py OUT 785901 40 8`; the run07 Python stack on the Mac's
patched wheel, API route; random driver; output in the format of `record_steps.py --fixtures`). It adds three things
to natural play on the live Python stack:
- dead-end probes: `env.step(A + 7)` every 7th step, and after each edit. In Python this call changes no state, and
  the episode continues.
- the D6 Tag at every blind select of odd games: `temp_reroll_cost = 0`, and `free_rerolls = 1` in every third.
- in hand play of even games, face-down and debuffed hand cards via `replace_state`: one face-up debuffed card plus
  two face-down cards, or the whole hand face down. A dead-end probe follows each edit.

Games with `k % 4 < 2` have an 8-step cap. After each edit the stack's caches are cleared (`_hand_memo`,
`StateCache`). These states are injected, not natural. Python computed every reference value on them through the
real wrapper stack.

**Branches exercised** (counts of records or steps; fx1 + fxO):

| Class | fx1 | fxO |
|---|---|---|
| reset (`new_episode`, run-start record rebuilt at blind_select) | 100 | 40 |
| round end: record written (B, C, H) / after a boss (A) | 221 / 82 | 0 |
| D: next on deck written in round_eval / shop / pack_opening | 303 / 900 / 60 | 0 |
| H: round_eval → shop refill skipped | 303 | 0 |
| H: RedeemVoucher skipped | 2 | 0 |
| H: drift applied with a change (a d_size joker) / without change | 2 / 989 | 0 / 41 |
| pack from blind select (skip tag; not post-round) | 4 | 3 |
| [226]/[234] with a hand type set (a pack with a hand) | 19 | 6 |
| [21] fields read after SelectBlind / re-read after SellJoker or UseConsumable | 403 / 3 | 40 / 0 |
| [21] written in hand play / at game_over | **0 / 0** | 141 / 13 |
| [232] rewritten (face-down plus face-up debuffed, or all face down) | **0** (59 face-down records, no debuffed face-up card) | 41 |
| face-down in hand: selecting_hand / game_over | 56 / 3 | 103 / 9 |
| game_over (loss, reward -1.02) | 100 | 28 |
| blind beaten (+1) / blind and ante (+2) | 221 / 82 | 0 |
| pending checks / reasons `hidden` / `the_hook` | 671 / 9 / 4 | 3 / 2 / 0 |
| dead end (`a >= len(table)`) | 0 | 70 (probes) |
| truncation by the step cap | 0 | 12 |
| shop/pack/voucher transitions (every `(prev phase, phase, type)` seen) | 22 kinds, section 4 log | 4 kinds |

Libm coverage: `log2(1 + chips)`, `log1p(base)`, `log1p(bc)` matched on chips 0 to 20,665, blind chips 0 to 16,500
and base 5 to 390 (fx1, out of round). This was on the Mac only. G6 (Linux) is still open.

Provenance: jackdaw `third_party` at cb107f4d17a10c8e098233678f9c6dae4c020a44; rustc 1.98.1; default features (system
allocator); test binary `O_fixtures-a42b691e3600d272` sha256 `cbf70f884ef47d72e93b3832c334014e7a620f16558987f482889174b8b982c1`.
Fixture files (sha256): run07_ckpt `93f3ba8d…d1ee`, run07_rand_chain `7fe283d2…834a`, run10_ckpt `2a649327…ede4`,
run10_rand_chain `4155c20f…7f12`. fxO `o_ref.jsonl.gz` is at `~/jru/native_obs/agents/O/fxO/`. It is
deterministic: two generations give the same decompressed sha256, `8dbe62b3ab05882fd0f8b5c1af2f964b5702aec9537c8a62ded71733b7b2077d`
(the gzip header holds a timestamp, so the compressed hash varies). No `.so`
was built or tested: piece O has no PyO3 surface of its own. The native env runs only once piece E lands.

Commands (Mac):
```bash
cd ~/jru/native_obs && export CARGO_TARGET_DIR=~/jru/native_obs/agents/O/target
NOBS_FX_DIR=~/jru/native_obs/data/fx1 ./q.sh O bash -c "cd agents/O/wt/native && cargo test --release --test O_fixtures -- --nocapture"
./q.sh O bash -c "cd agents/O/wt && ../../../venv/bin/python tests/test_native_O_ref.py ../fxO/o_ref.jsonl.gz 785901 40 8"
NOBS_FX_DIR=~/jru/native_obs/agents/O/fxO ./q.sh O bash -c "cd agents/O/wt/native && cargo test --release --test O_fixtures -- --nocapture"
./q.sh O bash -c "cd agents/O/wt && ../../../venv/bin/python -m pytest -q tests/test_native_O_ref.py"
```

## 5. Not exercised (unproven, named)

- **A win**: +10 and `run/won = True`. No recorded game won. `won_now and not terminated` cannot happen, because
  the base env already terminates on `won`.
- **[21] = 0 through `free_rerolls > 0`**: the injected `free_rerolls = 1` is reset at SelectBlind (the engine
  recomputes it from Chaos the Clown at round start). This needs a natural Chaos the Clown with a D6 Tag.
- **[21] re-read that changes the value** after SellJoker or UseConsumable (Chaos sold, Judgement, Hex): 3 re-reads
  in fx1, all with `temp_reroll_cost` unset.
- **Natural [21] writes**: a D6 Tag in natural play. fx1 has none; fxO's are injected.
- **Natural [232] rewrite**: a face-down card together with a face-up debuffed card in natural play. fx1 has 59
  face-down records, but none with a face-up debuffed card, so [232] already matched there. fxO's are injected.
- **A natural dead end**: only probes. They take the same code path, and Python's dead end changes no state.
- **NotPorted** (`not_ported` info, truncation): none recorded.
- **`last_score` None with a pending check, `int(total)` raising, a hand-play blind with no key** (Python's
  `blind_name` would raise; the replay counts the case, and it occurred 0 times).
- **H drift with a change**: only 2 records (fx1). **RedeemVoucher out of round**: 2.
- **ObsCompat "not active"**: unreachable natively (`installed` is not ported).
- **The step cap at 600**: fxO uses an 8-step cap. The comparison `step_count >= max_steps` is the same code.

## 6. Requests

- **Shared-file change for piece A (`fixtures.rs`):** `FxReader::next` calls `json["t"].as_u64().unwrap()` on every
  line. The current `record_steps.py` writes a `{"k": k, "game_seed": ...}` line after every reset record (no `t`),
  so every piece's replay will panic on the first file recorded with today's script. fx1 predates that line, and fxO
  does not write it. Proposed change: skip lines with neither `obs` nor `exc` (or make `t` optional).
  `O_fixtures.rs` already skips them, but only after `FxReader` has parsed the line.
- Shared files: **no change needed**. `native.rs` already calls the hooks in Python's order. Its dead end
  re-augments `last_base` (the previous base `global` after ObsCompat), as RunWrapper's `_last_obs`, and it skips the
  `score/*` copy when a pending check found no `last_score`. Both are correct.
- The Python `NativeEnv` wrapper (piece A/F): rebuild `run/action_counts` as a plain `dict`, `score/last` as nested
  tuples, `run/dead_end` as a dict, and keep the insertion order of section 3.
- Fixtures for the coordinator's G9 list, if natural instances are wanted: (a) a D6 Tag in natural play, with a game
  over in that round; (b) Chaos the Clown at a D6 round, and Chaos sold in hand play; (c) a face-down card together
  with a face-up debuffed card (The Wheel, The House, The Mark or The Fish together with a debuffing effect);
  (d) RedeemVoucher out of round and a d_size joker bought or sold out of round (H drift); (e) a natural dead end;
  (f) a NotPorted step; (g) a win.
