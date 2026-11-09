# Score API: facts (9 Nov 2026, 12:15 SGT)

Opus 5.5 thread on branch `jackdaw-score-api` (from `jackdaw-rust-upgrade` at 6f77ea2). Facts only: nothing was built,
installed or filed. Upstream was read with `git -C ~/personal_projects/jackdaw-balatro show <ref>:<path>` and `gh`
(read-only); that checkout was not switched or modified. Upstream paths are prefixed `up:` and are at `v0.2.3` unless
marked `dev`.

## 1. Where the time goes today (from Stage 2's own measurements)

- Speed table (`stage2/build/notes_11_13.md`, step 13): Linux run07 env 271 steps/s against 1,067 on 42404f6; run10 env
  34.5 against 158. Mac 416 / 1,833 and 52.2 / 276.
- Profile: about 75% of the time is upstream's snapshot codec in `up:jackdaw/core/game.py` (`_from_json` 8.3 s,
  `_to_json` 5.0 s of 23.1 s); `Game.step` is 0.085 s (`notes_11_13.md`, benchmark checklist item 1).
- One decode: `to_dict` 1.26 ms (Rust `snapshot()` 0.57, `json.loads` 0.31, `_from_json` 0.37); `replace_state`
  1.54 ms (`_to_json` 0.53, `json.dumps` 0.25, Rust 0.71) (`notes_11_13.md`, Follow-up 1).
- Per hand-play decision (Follow-up 1 table):
  - run07, deterministic boards: 1 `to_dict` + 1 `replace_state` = 62% of 4.84 ms; the `deck` view 13%;
  - run07, random boards: `_check_rolls`'s post-play `to_dict` 38%, two `replace_state` 21%;
  - run10, deterministic: 12.7 `replace_state` (46%) and 12.7 `to_dict` (39%), one board per drawn hand;
  - run10, random: `_check_rolls` reads 50%.

## 2. Where each edit lives now (`scripts/rust_score.py`)

Every edit below is a change to the snapshot dict, so every board costs one `to_dict` (read once per `Scorer`) and one
`replace_state` per board.

| Edit | Where | What it writes | Needed by |
|---|---|---|---|
| Hand chosen from hand and deck (swap) | `Scorer.__init__`, `rust_score.py:486-494` | `areas.hand` = the given cards in order; `areas.deck` = `deck + kept` minus the taken cards | discard menu (`discard_menu.py:72`, one Scorer per drawn hand) |
| Face-down cards dropped | `rust_score.py:482-485` | `areas.hand` without `facing == "back"` cards; deck unchanged, so they leave the board | honest and discard views |
| `hands_left + 1` | `rust_score.py:495` | `current_round.hands_left` | legacy view (`hand_features.py:99`) |
| The Hook disabled | `rust_score.py:496-498` | `blind.disabled = True` | every view |
| Cerulean Bell forced card cleared | `rust_score.py:499-501` | `ability.forced_selection = None` on hand cards | every view |
| Independent (NOPEEK) RNG | `rust_score.py:503-506` | `rng = {seed, hashed_seed, streams: {}}`, `run.seed` | `nopeek_check` arm only; default is copy mode (`:77`) |
| Tooth pre-charge | `_trial`, `rust_score.py:543-547` | `debug_set(money=live + len(combo))` on the trial clone | legacy and discard views. **Already a clone edit, no codec** |
| Kept in the round | `_kept_in_round`, `rust_score.py:591-604` | `debug_set(chips=-1e300)` or `hands=`; clone edit | `full=True` and random low boards. **Already a clone edit** |
| High luck | `_apply_high`, `rust_score.py:406-410` | `probabilities_normal = 1e9`; Misprint `min = max` | `bounds` |
| Low luck | `_LowPlan`, `_apply_low`, `rust_score.py:368-403` | global N (largest certain code constant, else 1e-300); per-joker odds N or 1e308 (`OWN_ODDS`, `:207-210`); Misprint `max = min`; `lucky_mult` / `lucky_money` / `glass` stream states searched so the next n rolls miss (`stream_state_with_rolls_at_least`, `:352-365`, budget 500,000; n from `lucky_roll_bound`, `:321-346`) | `bounds`, `low` |
| Roll checks | `_check_rolls`, `rust_score.py:634-652` | none; reads `post = t.to_dict()` (`:569, :572`) to count stream advances and refuse a 0.0 roll on an "impossible" 1e308 effect | every low preview on a chance board |
| Effect fields | `_effects`, `_saved`, `_saver`, `rust_score.py:606-632` | none; read from the stepped clone's `to_dict` | `full=True` (gates, not production) |

What 42404f6 did instead (`scripts/pure_score.py:79-95`): `_BoundRandom` replaces the RNG for the whole `score_hand`
call. Low returns `1 - 2^-52` (the largest roll), high returns `0.0`; a range roll returns its min (low) or max
(high). It never advances a stream. Every chance check is `roll < normal / odds`, so low fires an effect only when it is
certain and high fires it whenever it is possible. No board edit.

Production callers:
- `honest_view.py:96-104`: `Scorer(live, view="honest")`, `bounds(combo, patch)` per combo;
- `discard_menu.py:72-79`: `Scorer(live, hand=..., view="discard")` per drawn hand, `low(combo)` per combo; it reads
  `game.deck` once per decision (`:105`);
- `hand_features.py:99-102`: `Scorer(live, view="legacy")`, `score(combo)` per combo.

`full=True` is used only by the gate tests.

**What Python alone could change (no wheel).** On the honest view without The Hook, Cerulean Bell or a face-down card,
the dict is not edited at all: `hands_left_extra` is 0 and `tooth_precharge` is False (`VIEWS`, `rust_score.py:273-277`).
That base board could be `live.clone()`. `adapt`, `is_static_deterministic` and the Tooth flag could read the `hand`,
`jokers` and `blind` views instead of `to_dict`. This covers the run07 deterministic boards (most of the 62%). It does
not cover random boards (low and high need the luck edits), The Hook, the Bell, or the discard menu's swap boards.

## 3. What the Rust engine has

**RNG** (`up:crates/jackdaw-core/src/rng.rs`):
- `Rng` (`:482-494`): `seed`, `hashed_seed`, `streams`, plus runtime caches `tails`, `tails_known`, `primed` that are
  "not part of the state". `Clone` copies all of them (`:496-517`). `PartialEq` compares only seed, hash and streams
  (`:519-525`).
- `Rng::seed(key)` advances a stream (`:580-599`). `Rng::random(key)` = `Tw223::seeded(self.seed(key)).random()`
  (`:699-702`). `random_range(key, min, max)` likewise (`:704-707`).
- `Tw223::random` returns `[1, 2)` minus one with a 52-bit mantissa (`:122-129`). Its largest value is `1 - 2^-52`,
  the same as 42404f6's `_BOUND_ONE`.
- Element choices and shuffles go through `seed()`, not `random()`: `element_index` (`:727-730`) and `shuffle`
  (`:734-740`).

**Scoring-path chance checks**, all `random(key) < normal / odds` or a range:
- Lucky mult: `card.rs:1004`, `rng.random("lucky_mult") < probabilities_normal / 5.0`;
- Lucky money: `card.rs:1057` (`/ 15.0`);
- Glass: `scoring.rs:602-603`, `random("glass") < probabilities_normal / extra.unwrap_or(4.0)`;
- jokers: `joker/api.rs:145-148`, `roll(key, odds)` = `random(key) < p / odds`. Callers: Space (`batch_b.rs:375`),
  8 Ball (`batch_c.rs:187`), Business (`:262`), Bloodstone (`:315`), Reserved Parking (`:375`), Hallucination
  (`batch_e.rs:61`), Gros Michel and Cavendish (`batch_a.rs:63`);
- Misprint: `batch_b.rs:116`, `random_range("misprint", min, max)`.

Other `random()` calls that can run inside one `PlayHand` step, after scoring, during the draw: The Wheel
(`blind.rs:447-448`, `< normal / 7`) and the `flipped_cards` challenge rule (`blind.rs:463`). They change which drawn
cards are face down. They change no score field.

**`preview_play`** is Python only (`up:jackdaw/core/game.py:334-342`): `clone()`, `step(PlayHand)`, `last_score`.
There is no Rust-side preview and no RNG option.

**`clone`** (`up:crates/jackdaw-py/src/lib.rs:495-498`) is `#[derive(Clone)]` of the whole `Game` (state, runtime,
trace) plus the encoder and mask buffers (`:44-52`). Probe: about 0.02 ms per clone (`notes_11_13.md`).

**`debug_set`** (`up:crates/jackdaw-py/src/lib.rs:448-462`, core `up:crates/jackdaw-core/src/debug.rs:94-110,
246-255`): money, chips, ante, round, hands, discards, written raw. Nothing else.

**Other debug entry points**: `debug_add` (`lib.rs:404-446`), `debug_restock_shop` (`:464-469`), `apply_setup` (setup
ops `force_boss`, `action`, `add`, `set`; `debug.rs:325-381`). The core has `rearrange(area, order)`, a permutation
within one area only (`debug.rs:288-307`), and `Areas::set(id, cards)` (`area.rs:678`), which has no binding.

**`replace_state`** (`up:crates/jackdaw-py/src/lib.rs:154-201`):
- builds a fresh `Game` from the snapshot (`from_snapshot` → `from_state`);
- refuses a different phase;
- keeps the old runtime but recomputes `rt.highlighted`: a card that was forced and is no longer forced leaves the
  highlight (`:166-183`).

`from_state` (`up:crates/jackdaw-core/src/game.rs:178-250`) runs the `perma_debuff` pass and `update_cards()`
(per-frame joker values: Steel Joker, Stone Joker, Cloud 9, Driver's License, Stencil, Swashbuckler, Throwback,
Temperance; `cards.rs:253-332`).

**Blind** (`up:crates/jackdaw-core/src/blind.rs`): `disabled: bool` (`:14`). `active_boss()` returns `""` when
disabled (`:66-70`). The Hook queues `HookDiscard` on play (`:340-343`); its discard picks cards by `rng.seed("hook")`
(`:359-376`). Cerulean Bell sets `forced_selection` and the highlight on draw (`:392-410`).

**Snapshot views** (`lib.rs:244-248`): one section (an area, `blind`, `hands`, `pack`, `tags`, `last_score`) as JSON
text. There is no `rng` view (`notes_11_13.md`, Follow-up 1).

## 4. What is missing

To build every Stage 2 board on a clone, with no copy of the state leaving Rust:

1. **A bound roll mode**: `random()` returning `1 - 2^-52` or `0.0`, and `random_range` returning min or max, without
   advancing streams. This replaces the low and high luck edits, the per-joker odds, Misprint, the `lucky_money` stream
   search and `_check_rolls`.
2. **The blind's `disabled` flag** on a clone (The Hook).
3. **Clearing `forced_selection`** on hand cards on a clone, including the `rt.highlighted` cleanup that
   `replace_state` does.
4. **Setting the hand from the playing cards by sort id** (the discard swap), with the deck order Stage 2 writes and the
   `from_state` passes (`perma_debuff`, `update_cards`).
5. **Not needed for production**: removing face-down cards from the board (hand drop with the deck unchanged), and a
   fresh seed-only RNG (independent mode). These stay on the current route as fallbacks.

## 5. What upstream `dev` has

- Local `upstream/dev` = 06b1ada = the remote's `refs/heads/dev` (`git ls-remote`, 9 Nov). One commit past v0.2.3:
  #44 "Review follow-ups" (`run.rs`, `jackdaw-env/src/pool.rs`, `vector.rs`, `jackdaw-py/src/gym.rs`, workflows, docs).
  It touches nothing in `rng.rs`, `debug.rs`, `blind.rs` or `jackdaw-py/src/lib.rs`'s `Game`, so the patch should
  apply to `dev` unchanged.
- Nothing similar exists: no bound or extreme roll, no RNG option on `preview_play`, no blind or area setter
  (`git diff v0.2.3 upstream/dev --stat`; PRs #6-#45 and issues #13-#31 listed with `gh`).
- Open upstream PRs: #45 (the owner's Ectoplasm test PR, not to be touched). The Aura PR is not filed yet.
- What a PR needs (`dev:CONTRIBUTING.md`): target `dev`; `uv run pytest`, `cargo test`, `cargo fmt --all --check`,
  `cargo clippy --workspace --all-targets -- -D warnings`, `ruff check` and `ruff format --check`; a CHANGELOG
  "Unreleased" line for a user-visible change; `ACTION_VERSION` bumped only for action-space changes (this change makes
  none). "Engine changes follow the game" applies to rules; this change adds a debug and analysis entry point next to
  `debug_set`.

## 6. Build requirements

**Linux box: the toolchain is already installed (this corrects the brief).**
- `~/.cargo/bin/rustup` 1.29.2 (dated 31 Oct). `rustup toolchain list` shows `1.98.1-x86_64-unknown-linux-gnu`, the
  version `up:rust-toolchain.toml` pins, with rustfmt and clippy. `cargo` is not on PATH (`~/.cargo/env` adds it).
- An earlier session built jackdaw from source: `~/.cache/jdrust/src` at a9604a6 (0.2.2), editable venv
  `~/.cache/jdvenvs/py-rust022src`, maturin 1.16.0 in the uv cache. `notes/decisions/rust_speed_measurement.md:14-15`
  records `cargo test --release` 30 s and an editable maturin release build 34 s.
- gcc 15.2 present. `uv` 0.13.1 in `~/.local/bin`.
- Not installed: the `llvm-tools` component (`llvm-profdata`), which only a PGO build needs.

**MacBook (`ssh mac`, checked 12:08 SGT)**: arm64, Xcode at `/Applications/Xcode.app` (linker and SDK). No `~/.cargo`,
no `~/.rustup`. `uv` is not on the non-interactive PATH. Needs rustup with the 1.98.1 toolchain, plus maturin (through
`uv` or pip in a build venv).

**What the build is**:
- `up:pyproject.toml`: maturin >= 1.9.4, < 2; abi3 wheel for CPython 3.12+; release profile with fat LTO, one codegen
  unit (`up:Cargo.toml` `[profile.release]`).
- **The official wheels are PGO builds**: Linux x86_64 and macOS arm64 have `pgo: true` (`up:.github/workflows/wheels.yml:44-45`,
  macOS job). A plain local build is not PGO, so its speed differs from the official wheel even with no patch. PGO
  changes code layout only, not results (`dev:scripts/pgo.sh` header). A local PGO build needs `llvm-tools` and network
  for the workload's locked dependencies.
- Official Linux 0.2.3 wheel: sha256 `07d093d1...25a8` (`~/.cache/jdrust/wheel023`, equal to plan section 8). Installed
  build: `{'version': '0.2.3', 'profile': 'release', 'rustc': 'rustc 1.98.1'}` (`_build_info()` in `py-rust023`).

## 7. State of the box and the oracle data

- Linux 12:08 SGT: load 1.36 / 1.74 / 1.61 on 8 cores (shop03 and the Stage 2 build running).
- **The oracle inputs are in `/tmp`**: `/tmp/jru/stage2_testdata`, `stage2_54`, `stage2_678`, `stage2_910`,
  `stage2_1113` (T tapes, C outputs, speed rows) and others. Uptime is 15 h; a reboot would delete them. The tests read
  them through `JRU_S2DATA` and `JRU_S54DATA` (`notes_54.md`, Commands).
- The coordinator branch `jackdaw-rust-upgrade` has moved on to b0b71f0 (decision 18). The oracle has to be recorded
  again at Stage 2's gate commit.
- Seeds for this thread: 780001-789999.
