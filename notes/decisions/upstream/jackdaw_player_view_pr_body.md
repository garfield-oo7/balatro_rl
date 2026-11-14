PR: https://github.com/TylerFlar/jackdaw-balatro/pull/55 (opened 14 Nov 2026, head f79f675, base dev) — upstream CI all green (lint, lint-rust, Python 3.12/3.13/3.14, Rust Linux/Windows), awaiting maintainer review

Title: Player view: an opt-in observation without card identities the player hasn't seen

## What and why

This follows up #25 / #30, which stopped face-down hand cards from reaching the observation. An honesty audit in an RL project that trains on jackdaw found four more places where encoder v1 reads card fields a player can't see:

1. **Discard pile `global[159:211]`.** Every card in `areas.discard()` sets its suit/rank bit. Under The Wheel, The House, The Mark and The Fish (and the `flipped_cards` challenge rule), a card can be dealt face down and discarded without the player ever seeing it. The histogram still records which card it was.
2. **Draw outs `global[230:232]`.** These count over the exact `areas.deck()`. After a face-down deal, the deck no longer holds the cards that went to the hand face down, so the outs show which suits and ranks those were. (#30 made the draw *targets* use face-up cards only; the deck-side counts stayed exact.)
3. **Stone cards.** A Stone has no visible rank or suit, but its row's columns 0, 1, 2 and 8 encode the base rank, suit, rank chips and face flag. `analyze_draws` (`global[227:229]`) and the outs also count Stone bases, and when only Stones are face up, High Card's pick of the highest card (`is_best_hand_card`, column 13) follows their bases through `get_nominal`. The hand-type analysis already treats a Stone as rankless (`analysis.rs`, `Some(b) if !c.is_stone()`), so the encoder isn't consistent with itself here. Marble Joker and Standard packs make Stones whose base the player never sees.
4. **`times_played` (column 11).** The game shows no per-card play count, and the count tells apart copies that look the same.

An agent trained on these features can in principle use information a human doesn't have. Nothing in the docs says the observation is meant to be full-information, and the existing `TestFaceDownHidesIdentity` contract ("two states a player cannot tell apart encode identically") suggests a player's view is the intent.

## The fix

A new `player_view` setting, **off by default**, so encoder v1's output, the frozen fixtures and trained policies stay exactly as they are:

- Rust: `Encoder::with_player_view(bool)` / `set_player_view`, and `EnvConfig::player_view`.
- Python: `player_view=True` on `BalatroGymnasiumEnv`, `BalatroVectorEnv`, `BalatroEnvironment`, `encode_observation`, `encode_snapshot` and `Game.observation_buffer` (passed through `_core.Game.observation` / `env_view` / `env_step`, `_core.GymEnv`, `_core.VectorEnv` and `_core._encode_observation`).

With it on, the layout is the same and only these features change:

| Leak | Player view |
|---|---|
| 1. Discard pile | 0 for the whole round while the round can deal face down: the boss is The Wheel, The House, The Mark or The Fish (disabled or not, since it may already have dealt face down), or `flipped_cards` is set. In other rounds, Stone cards are left out. |
| 2. Draw outs | Counted over the cards the player can't see: the deck, the face-down hand cards and, in a round that can deal face down, the discard pile. Exchanging a hidden card with an undrawn card leaves that pool the same. Stones count in the pool but never as outs. |
| 3. Stone cards | Row columns 0, 1, 2, 8 are 0; `analyze_draws` skips Stones; High Card gives a Stone nominal 0 when picking the highest card, so among Stones alone the first is marked (any other card still outranks a Stone, as before). Enhancement, edition, seal, debuff and bonus chips stay. |
| 4. `times_played` | Column 11 is 0. |

**Why the discard rule is conservative.** The engine turns every discarded card face down (`AreaId::face_down` covers the discard pile), and the snapshot doesn't record whether the player saw a card before it was discarded. So the encoder can't tell a seen discard from an unseen one. The cost is that the histogram is blank for the whole round under those four bosses, including discards the player did see (e.g. after The House's first hand). The discard pile goes back to the deck at the end of each round (`DiscardToDeck`), so no other round is affected. Tracking seen cards per card in the engine would be exact, but it would touch the engine and the snapshot schema; I kept this PR to the encoder.

**Opt-in or in place?** #30 fixed its leak in place. I made this one opt-in because it changes what some features mean (column 11 on every card that has been played, for one), so turning it on by default would change the affected frozen fixtures and the inputs existing policies were trained on. The default keeps those inputs; the docs suggest recording the setting with a trained policy. If you'd rather make it the default (or call it encoder v2), I'm happy to change that.

## Tests

`tests/env/test_player_view.py` builds pairs of states a player can't tell apart, the same way `TestFaceDownHidesIdentity` does (by editing a snapshot). For each pair, it checks that the player view gives a byte-identical observation (all six arrays, not just the changed features). It also checks that the default encoder tells at least one pair apart, which shows the leak is real:

1. **Discard.** In each face-down round (four bosses, a disabled Wheel, `flipped_cards`), a card moves from the deck to the discard pile, then is exchanged with every undrawn card in turn. There is also an engine-driven version: The Wheel through `force_boss`, a face-down card discarded with `Discard`.
2. **Outs.** In the same rounds, face-down hand cards (positions 0, 4, 7) are exchanged with every undrawn card in turn.
3. **Stone.** A Stone at hand positions 0, 3 and 7, in the deck (checking the outs change by default) and in the discard pile (checking the histogram), each on all 52 bases; and a hand, or a pack, of Stones only, where the first Stone's base runs over all 52 (checking High Card's pick).
4. **`times_played`.** Each hand card played 1 or 5 times.

Plus:

- **Only these features change.** Over 600 random-play states, `player_view=False` equals the default call, and outside Stones and face-down rounds the player view equals encoder v1 with column 11 zeroed.
- **Plumbing.**
  - In an X-ray Vision run, after a discard, `BalatroGymnasiumEnv` and `BalatroVectorEnv` built with `player_view=True` give a blank histogram, and without it a filled one.
  - With a Stone in hand, `BalatroEnvironment` hides its base only in the player view.
- **Rust.** `the_player_view_pads_what_it_encodes`: on 1,500 rollout states, `encode_padded` equals `encode` in the player view, a switched encoder equals a fresh one, and switching back gives the default output.
- **Default unchanged.** No fixture changed (`git diff upstream/dev -- tests/fixtures` is empty), and the existing parity and golden tests pass.

Run on macOS (arm64, Rust 1.98.1, Python 3.13):

- `cargo fmt --all --check` and `cargo clippy --workspace --all-targets --locked -- -D warnings`: clean.
- `cargo xtask codegen --check`: clean.
- `cargo test --workspace --exclude jackdaw-py --locked`: all pass.
- `uv run ruff check .` and `ruff format --check .`: clean.
- `uv run pytest`: 2397 passed, 15 deselected.

## Notes

- The real-game premises come from reading Balatro's Lua (`cardarea.lua`, `card.lua`, `functions/UI_definitions.lua`, `blind.lua`), not from checking a live game screen. For example: the discard pile doesn't show a back-facing card, a Stone shows no rank or suit, and there is no play-count display.
- Out of scope, as in #30: the legality masks and the consumables' `can_use` (column 3) stay exact, so they can still react to a face-down card's hidden fields. The docs name this exception.
- Adding a field to `EnvConfig` breaks Rust code that builds it with a struct literal and no `..Default::default()`. The `CHANGELOG` entry is under Unreleased.

## Checks

- [x] `uv run pytest` and `cargo test` pass
- [x] `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `ruff check .` and `ruff format --check .` are clean
- [x] An engine fix has a regression test citing the Lua lines; refrozen fixtures (if any) are listed above with the reason (no engine change, no fixture refrozen)
- [x] A change of the masks or the action types bumps `ACTION_VERSION` (no mask or action change)
- [x] A change users see has a line under "Unreleased" in CHANGELOG.md
